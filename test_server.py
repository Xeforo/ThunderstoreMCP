import gzip
import json
import os
import sys
import unittest
from unittest.mock import patch

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import thunderstore_mcp as server
from ts_routes import ROUTES as server_routes


class APITests(unittest.IsolatedAsyncioTestCase):
    def mock(self, handler):
        client = httpx.AsyncClient
        self.enterContext(
            patch.object(
                server.httpx,
                "AsyncClient",
                side_effect=lambda **kw: client(
                    transport=httpx.MockTransport(handler), **kw
                ),
            )
        )

    async def test_directory(self):
        def handle(req):
            if req.url.path == "/api/experimental/community/":
                return httpx.Response(
                    200,
                    json={
                        "results": [],
                        "pagination": {
                            "next_link": "https://thunderstore.io/api/experimental/community/?cursor=a%2Bb%3D"
                        },
                    },
                )
            self.assertEqual(req.url.path, "/api/experimental/community/test/category/")
            self.assertEqual(req.url.params["cursor"], "a+b=")
            return httpx.Response(200, json={"results": [], "previous": "?cursor=y"})

        self.mock(handle)
        token = (await server.list_communities())["next_cursor"]
        self.assertEqual(
            (await server.list_categories("test", token))["previous_cursor"], "y"
        )

    async def test_releases(self):
        def handle(req):
            release = {
                "full_name": "A-B-1.0.0",
                "version_number": "1.0.0",
                "dependencies": ["C-D-1.0.0"],
            }
            if req.url.path == "/api/experimental/package/A/B/":
                return httpx.Response(200, json={"latest": release})
            self.assertEqual(req.url.path, "/api/experimental/package/A/B/1.0.0/")
            return httpx.Response(200, json=release)

        self.mock(handle)
        latest = await server.get_dependencies("A", "B")
        self.assertEqual(latest["dependencies"], ["C-D-1.0.0"])
        self.assertEqual(latest, await server.get_dependencies("A", "B", "1.0.0"))

    async def test_chunks(self):
        cdn = "https://ccdn.thunderstore.io/live/blob-storage/sha256/"

        def handle(req):
            path = req.url.path
            if path == "/c/game/api/v1/package-listing-index/":
                return httpx.Response(302, headers={"location": cdn + "index.blob"})
            if path.endswith("/index.blob"):
                body = [cdn + "A.blob", cdn + "B.blob"]
            else:
                name = path.split("/")[-1].split(".")[0]
                versions = [
                    {
                        "description": "Some mod",
                        "version_number": v,
                        "downloads": 5,
                        "is_active": True,
                        "date_created": "today",
                    }
                    for v in ["2.0.0", "1.0.0"]
                ]
                body = [
                    {
                        "owner": "Team",
                        "name": name,
                        "full_name": "Team-" + name,
                        "versions": versions,
                        "categories": [],
                        "package_url": "url",
                        "is_deprecated": False,
                        "has_nsfw_content": False,
                    }
                ]
            return httpx.Response(200, content=gzip.compress(json.dumps(body).encode()))

        self.mock(handle)
        first = await server.search_mods("game", "MOD", limit=1)
        self.assertEqual(first["next_offset"], 1)
        second = await server.search_mods("game", "team", offset=1, limit=1)
        self.assertEqual(second["results"][0]["name"], "B")
        self.assertIsNone(second["next_offset"])
        versions = await server.list_versions("game", "Team", "B", offset=1)
        self.assertEqual(versions["results"][0]["version_number"], "1.0.0")
        with self.assertRaisesRegex(server.APIError, "not found"):
            await server.list_versions("game", "Team", "C")

    async def test_untrusted_redirect(self):
        self.mock(
            lambda req: httpx.Response(
                302, headers={"location": "https://example.org/"}
            )
        )
        with self.assertRaisesRegex(server.APIError, "host"):
            await server.search_mods("game", "mod")

    async def test_errors(self):
        def handle(req):
            if req.url.params["cursor"] == "slow":
                raise httpx.ReadTimeout("slow")
            return httpx.Response(
                int(req.url.params["cursor"]),
                text="not json",
                headers={"Retry-After": "60"},
            )

        self.mock(handle)
        for token, message in [
            ("slow", "timed out"),
            ("429", "429; Retry-After: 60"),
            ("404", "404"),
            ("503", "503"),
            ("200", "format"),
        ]:
            with (
                self.subTest(token=token),
                self.assertRaisesRegex(server.APIError, message),
            ):
                await server.list_communities(token)


class StdioTests(unittest.IsolatedAsyncioTestCase):
    async def test_client(self):
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "thunderstore_mcp", "--public"],
            env={"THUNDERSTORE_PRIVATE_DIR": "invalid-relative-path"},
        )
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            self.assertEqual(
                {t.name for t in tools},
                {
                    "list_communities",
                    "list_categories",
                    "get_package",
                    "get_version",
                    "get_dependencies",
                    "list_versions",
                    "search_mods",
                }
                | {r.name for r in server_routes.values() if not r.private},
            )
            self.assertTrue(all(t.annotations.readOnlyHint for t in tools))
            invalid = await session.call_tool(
                "search_mods", {"community": "../x", "query": "test"}
            )
            self.assertTrue(invalid.isError)

    @unittest.skipUnless(os.getenv("THUNDERSTORE_LIVE") == "1", "requires network")
    async def test_live(self):
        params = StdioServerParameters(
            command=sys.executable, args=["-m", "thunderstore_mcp", "--public"]
        )
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()

            async def call(tool, **args):
                result = await session.call_tool(tool, args)
                self.assertFalse(result.isError, result.content[0].text[:250])
                return result.structuredContent

            page = await call("list_communities")
            self.assertTrue(page["results"])
            if page["next_cursor"]:
                self.assertNotEqual(
                    page["results"],
                    (await call("list_communities", cursor=page["next_cursor"]))[
                        "results"
                    ],
                )
            self.assertTrue(
                (await call("list_categories", community="lethal-company"))["results"]
            )
            game = "atomicrops"
            self.assertTrue(
                (await call("listing_index", community_identifier=game))["chunks"]
            )
            self.assertTrue(
                (await call("community_packages", community_identifier=game, limit=1))[
                    "results"
                ]
            )
            hits = await call("search_mods", community=game, query="BepInExPack_x86")
            item = hits["results"][0]
            args = {"namespace": item["namespace"], "name": item["name"]}
            data = await call("get_package", **args)
            versions = await call("list_versions", community=game, **args)
            version = versions["results"][0]["version_number"]
            self.assertIn("downloads", await call("package_metrics", **args))
            self.assertIn(
                "downloads", await call("version_metrics", version=version, **args)
            )
            release = await call("get_version", version=version, **args)
            self.assertEqual(release["version_number"], version)
            self.assertEqual(
                data["latest"]["dependencies"],
                (await call("get_dependencies", **args))["dependencies"],
            )
