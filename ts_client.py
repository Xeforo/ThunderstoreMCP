"""Request construction and response handling for the closed tool registry."""

import asyncio
import base64
import json
import re
import zlib
from datetime import UTC, datetime
from email.utils import format_datetime, parsedate_to_datetime
from urllib.parse import parse_qs, urlsplit

import httpx
import ijson
from mcp.types import ToolAnnotations
from pydantic import BaseModel

from ts_local import Denied
from ts_routes import LEGACY, ROUTES

ROOT = "https://thunderstore.io"
MAX_BYTES = 64 * 1024 * 1024
CDN = {
    "listing_index": r"https://ccdn\.thunderstore\.io/live/blob-storage/sha256/[A-Za-z0-9._-]+\.blob",
    "package_index": r"https://cache\.thunderstore\.io/live/cache/api/v1/package/full-index-[0-9T.-]+\.json\.gz",
    "get_profile": r"https://(?:gcdn|ccdn|cdn|mods|profiles)\.thunderstore\.io/(?:live/)?modpacks/legacyprofile/[a-fA-F0-9-]+",
}


def checked_blob(name, url):
    if not isinstance(url, str) or not re.fullmatch(CDN[name], url):
        raise Denied("Unexpected Thunderstore download host or path")
    return url


async def chunks(response):
    # httpx handles Content-Encoding; some cached files instead carry a gzip header directly.
    stream = response.aiter_bytes(chunk_size=65536)
    first = await anext(stream, b"")
    if not first.startswith(b"\x1f\x8b"):
        yield first
        async for part in stream:
            yield part
        return
    decoder = zlib.decompressobj(31)
    block = first
    while block:
        part = decoder.decompress(block, 65536)
        if part:
            yield part
        block = decoder.unconsumed_tail or await anext(stream, b"")
    if not decoder.eof:
        raise ValueError("Incomplete gzip")


class Reader:
    def __init__(self, response):
        self.stream = chunks(response)

    async def read(self, n):
        return await anext(self.stream, b"") if n else b""


async def window(response, offset, limit, ndjson):
    items = []
    rows = ijson.items_async(
        Reader(response),
        "" if ndjson else "item",
        multiple_values=ndjson,
        use_float=True,
    )
    async for row in rows:
        if offset:
            offset -= 1
            continue
        items.append(row)
        if len(items) > limit:
            break
    return items


def prepare(route, args, local):
    params = dict(args)
    headers = local.auth(route.access)
    if "key" in route.keys:
        params["key"] = local.profile_id()
    segments = {key: str(params.pop(key)) for key in route.keys}
    if not all(
        re.fullmatch(r"[A-Za-z0-9_-]+", v)
        or (k == "channel" and re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*", v))
        or (k == "version" and re.fullmatch(r"\d+\.\d+\.\d+", v))
        for k, v in segments.items()
    ):
        raise Denied("Invalid path parameter")
    url = ROOT + route.path.format(**segments)
    body = params.pop("body", {})
    file = local.attachment(params.pop("file")) if "file" in params else None
    if "if_modified_since" in params:
        dt = datetime.fromisoformat(params.pop("if_modified_since"))
        headers["If-Modified-Since"] = format_datetime(
            dt.replace(tzinfo=dt.tzinfo or UTC).astimezone(UTC), usegmt=True
        )
    req = {"headers": headers}
    name = route.name
    output = {
        "create_profile": "profile.key",
        "get_profile": "profile.bin",
        "initiate_upload": "upload.json",
    }.get(name)
    if output and (local.root / output).exists():
        raise FileExistsError
    if name == "complete_oauth":
        body = {key: local.need(key) for key in ("code", "redirect_uri")}
    elif name == "login_overwolf":
        body = {"jwt": local.need("overwolf_jwt")}
    if name == "deprecate_mod":
        headers["Content-Type"] = "application/jwt"
        req["content"] = local.need("bot_jwt").encode()
    elif name == "publish_archive":
        req.update(
            files={"file": (*file, "application/zip")},
            data={"metadata": json.dumps(body)},
        )
    elif file and name.startswith("validate_"):
        field = name.removeprefix("validate_") + "_data"
        req["json"] = {**params, field: base64.b64encode(file[1]).decode()}
    elif file:
        headers["Content-Type"] = "application/octet-stream"
        req["content"] = file[1]
    elif route.method == "GET":
        req["params"] = {
            k: v for k, v in params.items() if k not in ("offset", "limit")
        }
    elif name != "revoke_session":
        req["json"] = body
    local.approve(route, args, file)
    return url, req


async def decode(response, route, args, local):
    name = route.name
    status = response.status_code
    if status == 304 and "if_modified_since" in route.options:
        return {"status": 304, "not_modified": True}
    if not 200 <= status < 300:
        retry = response.headers.get("Retry-After", "")
        hint = f"; Retry-After: {retry}" if re.fullmatch(r"\d{1,9}", retry) else ""
        raise Denied(f"Thunderstore HTTP {status}{hint}")
    if name == "revoke_session":
        local.session = None
        return {"status": status}
    if route.options == "page":
        offset, limit = args["offset"], args["limit"]
        items = await window(response, offset, limit, name == "package_index")
        return {
            "results": items[:limit],
            "next_offset": offset + limit if len(items) > limit else None,
        }
    raw = bytearray()
    stream = (
        response.aiter_bytes()
        if name in ("get_profile", "latest_schema")
        else chunks(response)
    )
    async for part in stream:
        raw.extend(part)
        if len(raw) > MAX_BYTES:
            raise Denied("Thunderstore response too large")
    if name == "get_profile":
        local.store("profile.bin", raw)
        return {"saved": "profile.bin", "bytes": len(raw)}
    if name == "latest_schema":
        return {"base64": base64.b64encode(raw).decode()}
    if name == "validate_session":
        return {"valid": True}
    data = json.loads(raw) if raw else {"status": status}
    if name in ("complete_oauth", "login_overwolf"):
        if not isinstance(data["session_id"], str) or not data["session_id"]:
            raise ValueError("No session")
        local.session = data["session_id"]
        return {"authenticated": True}
    if name == "initiate_upload":
        local.store("upload.json", raw)
        return {
            "user_media": data["user_media"],
            "parts": len(data["upload_urls"]),
            "saved": "upload.json",
        }
    if name == "create_profile":
        local.profile = data["key"]
        local.store("profile.key", local.profile_id().encode())
        return {"saved": "profile.key"}
    if name == "listing_index":
        return {"chunks": [checked_blob(name, url) for url in data]}
    if name == "list_packages":
        for key in ("next", "previous"):
            link = data.get("pagination", {}).get(key + "_link") or data.get(key)
            data[key + "_cursor"] = (
                parse_qs(urlsplit(link).query)["cursor"][0] if link else None
            )
    return data if isinstance(data, dict) else {"results": data}


async def invoke(route, arguments, local):
    try:
        if route.private and (
            route.name not in local.enabled
            or arguments.pop("confirm", None) != route.name
        ):
            raise Denied("Explicit local permission and confirmation required")
        args = {k: v for k, v in arguments.items() if v is not None}
        for k, v in args.items():
            if isinstance(v, BaseModel):
                args[k] = v.model_dump(mode="json", exclude_unset=True)
            elif isinstance(v, datetime):
                args[k] = v.isoformat()
            elif k in route.keys:
                args[k] = str(v) if not isinstance(v, int) else v
        url, req = prepare(route, args, local)
        async with (
            asyncio.timeout(90),
            httpx.AsyncClient(
                timeout=httpx.Timeout(
                    20, read=60 if route.name == "package_index" else 20
                ),
                trust_env=False,
                follow_redirects=False,
            ) as client,
        ):
            async with client.stream(route.method, url, **req) as response:
                if route.name in CDN and response.status_code == 302:
                    location = checked_blob(route.name, response.headers["location"])
                    modified = response.headers.get("Last-Modified")
                else:
                    data = await decode(response, route, args, local)
                    return local.clean(data, req["headers"]) if route.private else data
            client.cookies.clear()
            async with client.stream("GET", location) as blob:
                result = await decode(blob, route, args, local)
                if route.name == "listing_index" and modified:
                    result["last_modified"] = parsedate_to_datetime(
                        modified
                    ).isoformat()
                return result
    except Denied:
        raise
    except (TimeoutError, httpx.TimeoutException):
        raise Denied("Thunderstore timeout; verify state before retrying") from None
    except FileExistsError:
        raise Denied("Local output already exists; move it before calling") from None
    except Exception:  # noqa: BLE001 - prevent SDK errors from leaking credentials
        # Never forward HTTP exceptions, Pydantic values or remote error bodies.
        raise Denied(
            "Invalid local input, network error or unexpected Thunderstore response"
        ) from None


def register(mcp, local):
    def bind(route):
        async def tool(**kwargs):
            return await invoke(route, kwargs, local)

        tool.__name__ = route.name
        tool.__signature__ = route.signature()
        description = route.note
        if route.private:
            description += f" Requires local permission and confirm={route.name}."
        if route.method != "GET":
            description += (
                " Requires one-use local approval. Do not retry automatically."
            )
        mcp.add_tool(
            tool,
            description=description,
            annotations=ToolAnnotations(
                readOnlyHint=route.method == "GET",
                destructiveHint=route.method != "GET",
                openWorldHint=True,
            ),
        )

    for route in ROUTES.values():
        if route.name not in LEGACY and (
            not route.private or route.name in local.enabled
        ):
            bind(route)
