"""Thunderstore tools for MCP clients."""

import argparse
import asyncio
import gzip
import io
import json
import logging
import zlib
from contextlib import asynccontextmanager
from typing import Annotated, Any
from urllib.parse import parse_qs, urlsplit

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from ts_client import checked_blob, register
from ts_local import Denied, Local

ROOT = "https://thunderstore.io"
API = ROOT + "/api/experimental"
MAX_BYTES = 64 * 1024 * 1024
mcp = FastMCP("Thunderstore", log_level="WARNING")
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True)
Slug = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]+$", max_length=128)]
Version = Annotated[str, Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$", max_length=64)]
Cursor = Annotated[str, Field(min_length=1, max_length=2048)]
Offset = Annotated[int, Field(ge=0)]
Limit = Annotated[int, Field(ge=1, le=50)]
Record = dict[str, Any]


class APIError(RuntimeError):
    pass


@asynccontextmanager
async def connection():
    try:
        async with (
            asyncio.timeout(90),
            httpx.AsyncClient(timeout=20, trust_env=False) as client,
        ):
            yield client
    except (TimeoutError, httpx.TimeoutException) as exc:
        raise APIError("Thunderstore request timed out") from exc
    except httpx.HTTPError as exc:
        raise APIError("Thunderstore connection failed") from exc
    except Denied as exc:
        raise APIError(str(exc)) from None
    except (
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        IndexError,
        EOFError,
        gzip.BadGzipFile,
        zlib.error,
    ) as exc:
        raise APIError("Unexpected Thunderstore response format") from exc


async def fetch(client, url, expected, params=None, redirect=False):
    if not isinstance(url, str) or not url.startswith(
        (ROOT + "/", "https://ccdn.thunderstore.io/")
    ):
        raise APIError("Unexpected Thunderstore download host")
    async with client.stream("GET", url, params=params) as response:
        if redirect and response.status_code == 302:
            location = checked_blob("listing_index", response.headers["location"])
        else:
            if not response.is_success:
                retry = response.headers.get("retry-after")
                hint = f"; Retry-After: {retry}" if retry and retry.isdigit() else ""
                raise APIError(f"Thunderstore HTTP {response.status_code}{hint}")
            raw = bytearray()
            async for part in response.aiter_bytes():
                raw.extend(part)
                if len(raw) > MAX_BYTES:
                    raise APIError("Thunderstore response too large")
            if raw.startswith(b"\x1f\x8b"):
                with gzip.GzipFile(fileobj=io.BytesIO(raw)) as blob:
                    raw = blob.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    raise APIError("Thunderstore blob too large")
            data = json.loads(raw)
            if not isinstance(data, expected):
                raise APIError("Unexpected Thunderstore JSON type")
            return data
    return await fetch(client, location, expected)


async def directory(path, cursor):
    async with connection() as client:
        params = {"cursor": cursor} if cursor else None
        data = await fetch(client, API + path, dict, params)
        if not isinstance(data["results"], list):
            raise APIError("Invalid Thunderstore results")
        page = data.get("pagination", {})

        def token(key):
            link = page.get(key + "_link") or data.get(key)
            return parse_qs(urlsplit(link).query)["cursor"][0] if link else None

        return {
            "results": data["results"],
            "next_cursor": token("next"),
            "previous_cursor": token("previous"),
        }


@mcp.tool(annotations=READ)
async def list_communities(cursor: Cursor | None = None) -> Record:
    """List communities. Pass next_cursor as cursor for the next page."""
    return await directory("/community/", cursor)


@mcp.tool(annotations=READ)
async def list_categories(community: Slug, cursor: Cursor | None = None) -> Record:
    """List category names and slugs for a community identifier, with cursor pagination."""
    return await directory(f"/community/{community}/category/", cursor)


async def package(client, namespace, name, version=None):
    url = f"{API}/package/{namespace}/{name}/"
    data = await fetch(client, url + (version + "/" if version else ""), dict)
    release = data if version else data["latest"]
    if not release["version_number"] or not isinstance(release["dependencies"], list):
        raise APIError("Invalid Thunderstore release")
    return data


@mcp.tool(annotations=READ)
async def get_package(namespace: Slug, name: Slug) -> Record:
    """Get package metadata, community listings and the latest release."""
    async with connection() as client:
        return await package(client, namespace, name)


@mcp.tool(annotations=READ)
async def get_version(namespace: Slug, name: Slug, version: Version) -> Record:
    """Get one exact package version (major.minor.patch)."""
    async with connection() as client:
        return await package(client, namespace, name, version)


@mcp.tool(annotations=READ)
async def get_dependencies(
    namespace: Slug, name: Slug, version: Version | None = None
) -> Record:
    """Return direct dependency strings for an exact release or the latest by default."""
    async with connection() as client:
        data = await package(client, namespace, name, version)
        release = data if version else data["latest"]
        return {
            key: release[key] for key in ("full_name", "version_number", "dependencies")
        }


async def listings(client, community):
    index = f"{ROOT}/c/{community}/api/v1/package-listing-index/"
    urls = await fetch(client, index, list, redirect=True)
    for url in urls:
        for item in await fetch(client, checked_blob("listing_index", url), list):
            if not isinstance(item["versions"], list):
                raise APIError("Invalid Thunderstore versions")
            yield item


def paginate(items, offset, limit):
    return {
        "results": items[:limit],
        "next_offset": offset + limit if len(items) > limit else None,
    }


@mcp.tool(annotations=READ)
async def search_mods(
    community: Slug,
    query: Annotated[str, Field(min_length=1, max_length=200)],
    offset: Offset = 0,
    limit: Limit = 10,
) -> Record:
    """Search full name or latest description in one community. Continue with next_offset."""
    term = query.strip().casefold()
    if not term:
        raise ValueError("Query cannot be blank")
    results = []
    skipped = 0
    async with connection() as client:
        async for item in listings(client, community):
            if not item["versions"]:
                continue
            latest = item["versions"][0]
            if (
                term not in item["full_name"].casefold()
                and term not in latest["description"].casefold()
            ):
                continue
            if skipped < offset:
                skipped += 1
                continue
            results.append(
                {
                    "namespace": item["owner"],
                    "name": item["name"],
                    "description": latest["description"],
                    "version": latest["version_number"],
                    "package_url": item["package_url"],
                    "categories": item["categories"],
                    "is_deprecated": item["is_deprecated"],
                    "has_nsfw_content": item["has_nsfw_content"],
                }
            )
            if len(results) > limit:
                break
    return paginate(results, offset, limit)


@mcp.tool(annotations=READ)
async def list_versions(
    community: Slug, namespace: Slug, name: Slug, offset: Offset = 0, limit: Limit = 20
) -> Record:
    """List release summaries in community index order. Continue with next_offset."""
    async with connection() as client:
        async for item in listings(client, community):
            if item["owner"] == namespace and item["name"] == name:
                fields = ("version_number", "date_created", "downloads", "is_active")
                rows = [
                    {key: v[key] for key in fields}
                    for v in item["versions"][offset : offset + limit + 1]
                ]
                return paginate(rows, offset, limit)
    raise APIError("Package not found in community index")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--public",
        action="store_true",
        help="Only register public reads; ignore THUNDERSTORE_PRIVATE_DIR even if inherited.",
    )
    options = parser.parse_args()
    register(mcp, Local() if options.public else Local.load())
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
