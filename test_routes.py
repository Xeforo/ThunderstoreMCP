import gzip
import hashlib
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session

import check_spec
from ts_client import register
from ts_local import Denied, Local
from ts_routes import LEGACY, ROUTES

ID = "11111111-2222-4333-8444-555555555555"
SAMPLE = b"fixture"
MARKER = "fixture-credential-not-for-output"
UPLOAD = {"author_name": "A", "communities": ["game"], "has_nsfw_content": False}
BODIES = {
    "render_markdown": {"markdown": "# test"},
    "approve_listing": {},
    "reject_listing": {"rejection_reason": "reason"},
    "report_listing": {"reason": "Spam"},
    "update_listing": {"categories": ["mods"]},
    "upsert_wiki_page": {"title": "t", "markdown_content": "m"},
    "delete_wiki_page": {"id": "22"},
    "submit_package": {**UPLOAD, "upload_uuid": ID},
    "submit_async": {**UPLOAD, "upload_uuid": ID},
    "publish_archive": UPLOAD,
    "initiate_upload": {"filename": "file.zip", "file_size_bytes": 7},
    "finish_upload": {"parts": [{"PartNumber": 1, "ETag": "example"}]},
    "v1_rate": {"target_state": "rated"},
    "community_rate": {"target_state": "unrated"},
}


def sample(route):
    args = {
        k: {"uuid": ID, "uuid4": ID, "id": 1, "version": "1.0.0"}.get(k, "demo")
        for k in route.keys
        if k != "key"
    }
    if route.name in BODIES:
        args["body"] = BODIES[route.name]
    if "file" in route.options:
        args["file"] = "fixture"
    if route.name == "validate_manifest":
        args["namespace"] = "demo"
    return args


class RouteTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.root = Path(
            self.enterContext(tempfile.TemporaryDirectory(dir="."))
        ).resolve()
        self.write(
            "settings.json",
            {
                "enabled": list(ROUTES),
                "files": {"fixture": "sample.bin"},
                "token": MARKER,
                "session": MARKER,
                "profile_key": ID,
                "oauth_secret": MARKER,
                "code": MARKER,
                "redirect_uri": "https://example.invalid",
                "overwolf_jwt": MARKER,
                "bot_jwt": MARKER,
                "username": "fixture",
                "password": MARKER,
            },
        )
        self.write("sample.bin", SAMPLE)
        self.local = Local(self.root)
        self.server = FastMCP("test", log_level="WARNING")
        register(self.server, self.local)
        self.requests = []
        self.respond = lambda req: httpx.Response(200, json={"ok": True})
        client = httpx.AsyncClient

        def capture(req):
            self.requests.append(req)
            return self.respond(req)

        self.enterContext(
            patch(
                "ts_client.httpx.AsyncClient",
                side_effect=lambda **kw: client(
                    transport=httpx.MockTransport(capture), **kw
                ),
            )
        )

    def write(self, name, data):
        path = self.root / name
        path.touch(mode=0o600)
        path.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())

    def approve(self, name, args, ttl=60):
        approval = {
            "tool": name,
            "expires_at": int(time.time()) + ttl,
            "arguments": args,
        }
        if "file" in args:
            approval["sha256"] = hashlib.sha256(SAMPLE).hexdigest()
        self.write("approval.json", approval)

    def test_inventory(self):
        schema = json.loads(check_spec.SPEC.read_text())
        self.assertEqual(check_spec.verify(schema), check_spec.DOC.read_text())
        schema["paths"]["/changed/"] = {"put": {}}
        with self.assertRaises(ValueError):
            check_spec.verify(schema)

    async def test_all_new_routes_via_mcp(self):
        async with create_connected_server_and_client_session(self.server) as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            self.assertEqual(set(tools), set(ROUTES) - LEGACY)
            for name, tool in tools.items():
                route = ROUTES[name]
                self.assertEqual(tool.annotations.readOnlyHint, route.method == "GET")
                args = sample(route)
                if route.method != "GET":
                    self.approve(name, args)
                self.local.session = MARKER
                self.respond = lambda req, name=name, route=route: httpx.Response(
                    200,
                    json={
                        "complete_oauth": {"session_id": MARKER},
                        "login_overwolf": {"session_id": MARKER},
                        "listing_index": [],
                        "package_index": {"name": "one"},
                        "v1_packages": [],
                        "community_packages": [],
                        "create_profile": {"key": ID},
                        "initiate_upload": {
                            "upload_urls": [
                                {"url": "https://example.invalid/?s=" + MARKER}
                            ],
                            "user_media": {"uuid": ID},
                        },
                    }.get(
                        name,
                        {"echo": MARKER, "token": "hidden"}
                        if route.private
                        else {"ok": True},
                    ),
                )
                self.requests.clear()
                result = await client.call_tool(
                    name, {**args, **({"confirm": name} if route.private else {})}
                )
                self.assertFalse(result.isError, (name, result.content))
                self.assertNotIn(MARKER, str(result), name)
                self.assertEqual(len(self.requests), 1, name)
                req = self.requests[0]
                self.assertEqual(req.method, route.method)
                self.assertEqual(req.url.host, "thunderstore.io")
                self.assertEqual(req.url.path, route.path.format(key=ID, **args))
                if route.access in ("public", "local", "bot", "overwolf"):
                    self.assertNotIn("Authorization", req.headers)
                else:
                    auth = {"basic": "Basic", "oauth": "TS-Secret"}.get(
                        route.access, "Session"
                    )
                    self.assertTrue(req.headers["Authorization"].startswith(auth + " "))
                if name == "publish_archive":
                    self.assertIn(b'name="metadata"', req.content)
                    self.assertIn(b'name="file"', req.content)
                    self.assertIn(SAMPLE, req.content)
                elif name in BODIES:
                    self.assertEqual(json.loads(req.content), BODIES[name])
                elif name == "deprecate_mod":
                    self.assertEqual(req.headers["content-type"], "application/jwt")
                    self.assertEqual(req.content, MARKER.encode())
                elif name in ("create_profile", "update_schema"):
                    self.assertEqual(req.content, SAMPLE)
                elif name.startswith("validate_") and name != "validate_session":
                    self.assertIn(b"Zml4dHVyZQ==", req.content)
                elif name == "complete_oauth":
                    self.assertEqual(json.loads(req.content)["code"], MARKER)
                elif name == "login_overwolf":
                    self.assertEqual(json.loads(req.content)["jwt"], MARKER)
                elif name == "revoke_session":
                    self.assertIsNone(self.local.session)

    async def test_approval_and_replay(self):
        name = "delete_wiki_page"
        args = sample(ROUTES[name])
        call = {**args, "confirm": name}
        async with create_connected_server_and_client_session(self.server) as client:
            self.assertTrue((await client.call_tool(name, args)).isError)
            self.assertTrue((await client.call_tool(name, call)).isError)
            self.approve(name, args, -1)
            self.assertTrue((await client.call_tool(name, call)).isError)
            self.approve(name, args)
            self.assertTrue(
                (await client.call_tool(name, {**call, "name": "different"})).isError
            )
            self.assertFalse(self.requests)
            self.approve(name, args)
            self.respond = lambda req: httpx.Response(204)
            self.assertFalse((await client.call_tool(name, call)).isError)
            self.assertTrue((await client.call_tool(name, call)).isError)
            self.assertEqual(len(self.requests), 1)

    async def test_changed_file(self):
        self.approve("validate_icon", {"file": "fixture"})
        self.write("sample.bin", b"changed")
        async with create_connected_server_and_client_session(self.server) as client:
            result = await client.call_tool(
                "validate_icon", {"file": "fixture", "confirm": "validate_icon"}
            )
            self.assertTrue(result.isError)
            self.assertFalse(self.requests)

    async def test_login_session_and_redaction(self):
        self.local.session = None
        self.approve("login_overwolf", {})
        session_id = "fixture-new-session"
        self.respond = lambda req: httpx.Response(200, json={"session_id": session_id})
        async with create_connected_server_and_client_session(self.server) as client:
            login = await client.call_tool(
                "login_overwolf", {"confirm": "login_overwolf"}
            )
            self.assertEqual(login.structuredContent, {"authenticated": True})
            self.respond = lambda req: httpx.Response(
                200,
                json={
                    "echo": [session_id, MARKER],
                    "credentials": {"access_token": "sensitive"},
                    "link": "https://example.invalid/?signature=sensitive",
                },
            )
            profile = await client.call_tool(
                "current_user", {"confirm": "current_user"}
            )
            self.assertFalse(profile.isError)
            self.assertEqual(
                self.requests[-1].headers["Authorization"], "Session " + session_id
            )
            for value in (session_id, MARKER, "sensitive"):
                self.assertNotIn(value, str(profile))

    async def test_index_redirect(self):
        def handler(req):
            if req.url.host == "thunderstore.io":
                return httpx.Response(
                    302,
                    headers={
                        "Location": "https://cache.thunderstore.io/live/cache/api/v1/package/full-index-2026-12-27T130353.6517500000.json.gz"
                    },
                )
            return httpx.Response(200, content=gzip.compress(b'{"n":1}\n{"n":2}\n'))

        self.respond = handler
        async with create_connected_server_and_client_session(self.server) as client:
            response = await client.call_tool("package_index", {"limit": 1})
            self.assertEqual(
                response.structuredContent, {"results": [{"n": 1}], "next_offset": 1}
            )
            self.assertNotIn("Authorization", self.requests[-1].headers)
            self.respond = lambda req: httpx.Response(
                302,
                headers={
                    "Location": "https://thunderstore.io/api/experimental/current-user/"
                },
            )
            self.assertTrue((await client.call_tool("package_index", {})).isError)
            self.assertEqual(len(self.requests), 3)

    def test_permissions(self):
        (self.root / "settings.json").chmod(0o644)
        with self.assertRaises(Denied):
            Local(self.root)
        self.local.config["files"]["fixture"] = "../other"
        with self.assertRaises(Denied):
            self.local.attachment("fixture")

    async def test_private_errors_and_redirects(self):
        self.local.session = None
        async with create_connected_server_and_client_session(self.server) as client:
            for status in (302, 401, 403, 429, 500):
                self.respond = lambda req, status=status: httpx.Response(
                    status,
                    headers={
                        "Location": "https://example.invalid",
                        "Retry-After": MARKER,
                    },
                    text=MARKER,
                )
                result = await client.call_tool(
                    "current_user", {"confirm": "current_user"}
                )
                self.assertTrue(result.isError)
                self.assertNotIn(MARKER, str(result))
                self.assertEqual(
                    self.requests[-1].headers["Authorization"], "Bearer " + MARKER
                )
            self.assertEqual(len(self.requests), 5)
            self.assertTrue(
                (
                    await client.call_tool("get_wiki", {"namespace": "..", "name": "x"})
                ).isError
            )
            self.assertEqual(len(self.requests), 5)

    async def test_streams_and_filters(self):
        async with create_connected_server_and_client_session(self.server) as client:
            rows = [{"n": i} for i in range(4)]
            for name, data in [
                ("package_index", "\n".join(map(json.dumps, rows))),
                ("v1_packages", json.dumps(rows)),
            ]:
                self.respond = lambda req, data=data: httpx.Response(
                    200, content=gzip.compress(data.encode())
                )
                result = await client.call_tool(name, {"offset": 1, "limit": 2})
                self.assertEqual(
                    result.structuredContent, {"results": rows[1:3], "next_offset": 3}
                )
            self.respond = lambda req: httpx.Response(304)
            result = await client.call_tool(
                "listing_index",
                {
                    "community_identifier": "game",
                    "if_modified_since": "2026-01-01T00:00:00Z",
                },
            )
            self.assertTrue(result.structuredContent["not_modified"])
            self.assertIn("If-Modified-Since", self.requests[-1].headers)
            self.respond = lambda req: httpx.Response(200, json={})
            await client.call_tool(
                "frontend_packages",
                {
                    "community_identifier": "game",
                    "included_categories": ["a", "b"],
                    "page": 2,
                },
            )
            self.assertEqual(
                self.requests[-1].url.params.get_list("included_categories"), ["a", "b"]
            )
