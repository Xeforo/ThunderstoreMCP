[English](README.md) · [Русский](README.ru.md)

# Thunderstore MCP

Access the [Thunderstore API](https://thunderstore.io/api/docs/) over stdio using the Python MCP SDK. The default configuration exposes 27 public read tools without credentials. Enabling every operation individually gives 59 tools: 56 API calls plus `search_mods`, `list_versions` and `get_dependencies`.

**[Connect agents and clients](clients/README.md)** · [Configuration templates](clients/) · [Methods, permissions and limitations](COVERAGE.md) · [Swagger snapshot](openapi.json) · [Live specification](https://thunderstore.io/api/docs/?format=openapi)

| Scope | GET | POST | DELETE | Total |
|---|---:|---:|---:|---:|
| `/api/experimental/` | 24 | 20 | 1 | 45 |
| `/api/v1/` | 5 | 2 | 0 | 7 |
| `/c/{community_identifier}/api/v1/` | 3 | 1 | 0 | 4 |
| Total (53 paths) | 32 | 23 | 1 | 56 |

## Install and run

Use Python 3.11+ and [uv](https://docs.astral.sh/uv/). From the repository root:

```sh
uv sync --locked
uv run --no-sync thunderstore-mcp --public
```

The server waits for MCP messages on stdin. Press Ctrl+C to stop a manual run. Normally the client starts the process. Without uv, run `python3 -m venv .venv`, `.venv/bin/python -m pip install .` and `.venv/bin/thunderstore-mcp`.

## Client configuration

Replace the path with the absolute path to the installed executable. For clients using `mcpServers`:

```json
{
  "mcpServers": {
    "thunderstore": {
      "command": "/absolute/path/ThunderstoreMCP/.venv/bin/thunderstore-mcp",
      "args": ["--public"]
    }
  }
}
```

On Windows use `.venv/Scripts/thunderstore-mcp.exe`. Refresh the client's server list and ask: “Find BepInExPack_x86 for atomicrops and show its versions and direct dependencies for the latest release.” `--public` ignores even an inherited `THUNDERSTORE_PRIVATE_DIR`. Remove it only when deliberately configuring private access below. See the [client guide](clients/README.md) for OpenCode, Hermes, Claude, Codex, editors, other clients and launch checks.

## Compatible search and read tools

| Name | Arguments | Result |
|---|---|---|
| `list_communities` | `cursor?` | Communities and their `identifier` |
| `list_categories` | `community`, `cursor?` | Category names and `slug` values |
| `search_mods` | `community`, `query`, `offset?`, `limit?` | Case-insensitive substring matches in full names or latest descriptions |
| `get_package` | `namespace`, `name` | Metadata, `latest` and `community_listings` |
| `list_versions` | `community`, `namespace`, `name`, `offset?`, `limit?` | Version numbers, dates, downloads and active status in index order |
| `get_version` | `namespace`, `name`, `version` | Release details including `download_url` |
| `get_dependencies` | `namespace`, `name`, `version?` | Direct dependency strings for the specified or latest version |

`?` means optional. Use the `identifier` for `community`. Preserve the case of `namespace` and `name` from search results. Example `get_version` arguments:

```json
{"namespace":"BepInEx","name":"BepInExPack_x86","version":"5.4.2100"}
```

## Access

Private calls and all POST/DELETE tools are hidden by default. They require POSIX, an owner-only directory (`0700`) and `settings.json` (`0600`), both owned by the server user. Keep the directory out of reach of the model, agent shell and other MCP tools. If your client can execute commands as the server user, isolate it under a different account. Private GET calls can disclose profile and team information; use only trusted clients.

1. Create a dedicated directory outside the repository and the client's file access scope. Set **only its absolute path** in the server entry's `env`: `{"THUNDERSTORE_PRIVATE_DIR":"/absolute/private/directory"}`. Keep secrets out of arguments, client settings, chats and environment variables.
2. Create `settings.json` locally. Minimal credential-free example: `{"enabled":["render_markdown"]}`. List only the individual tool names you need from the coverage table. There is no wildcard. Restart the server to apply changes.
3. Each enabled tool requires `confirm` equal to its exact name. POST and DELETE also require the one-use local approval below.

The access column describes local requirements and expected Thunderstore privileges. Swagger declares Basic globally and warns that the schema is incomplete. Actual authorization depends on the route and role.

| Access | `settings.json` fields and restrictions |
|---|---|
| `public` | No authorization header. POST still requires approval. |
| `local` | Profile: `profile_key` (UUID) or the last key created in memory. No authorization header. |
| `user` | `session` (Session) or service account `token` (Bearer). Active session takes precedence. |
| `editor`, `moderator`, `publisher`, `channel` | As for `user`, plus permission to edit packages, moderate a community, publish for a team or update a channel, respectively. |
| `session` | Session only, including one obtained at login. `auth/delete/` revokes the session. OpenAPI has no account deletion route. Remove revoked credentials from settings. |
| `oauth` | Trusted client `oauth_secret` (TS-Secret), `code` and `redirect_uri` from a login initiated outside MCP. Pass `provider` as a tool argument. |
| `overwolf` | `overwolf_jwt`. Both login flows keep the returned session in process memory only. |
| `basic` | `username` and `password` for Basic on v1 rating routes. |
| `bot` | Pre-signed `bot_jwt` with `kid`, package and user data. Verify its target locally before approval. Bot and Discord user permissions required. |

### One-use approval

Every POST, including rendering, validation and login, and every DELETE requires a new `approval.json` in the private directory. The owner should review the tool, active account, target and arguments manually. Example for `render_markdown` (replace `0` with an integer Unix timestamp in seconds 1–10 minutes in the future):

```json
{"tool":"render_markdown","arguments":{"body":{"markdown":"# Example"}},"expires_at":0}
```

Matching MCP arguments:

```json
{"body":{"markdown":"# Example"},"confirm":"render_markdown"}
```

`arguments` contains all typed arguments except `confirm` and local secrets. Use canonical UUIDs. For files add a top-level `sha256` with the hexadecimal SHA-256 digest of the actual file. Use mode `0600`. The server claims the approval atomically and consumes it even on mismatch or network failure. Check state before retrying, especially after a publishing timeout. Wait for the previous call to finish before creating another approval.

### Files, publishing and responses

- Allow files in settings, e.g. `"files":{"archive":"release.zip","icon":"icon.png"}`. Pass an alias (`archive` or `icon`) as `file`. Use regular files up to 64 MiB in that directory, mode `0600`, no links. Review contents before sending them to Thunderstore. `validate_manifest` also needs `namespace`. Validators receive base64, profiles and schemas receive binary bodies.
- `publish_archive` **publishes immediately**. `body` contains `author_name`, `communities`, `has_nsfw_content` and optional `categories`. The server sends multipart `file` and JSON `metadata`. `submit_package` and `submit_async` also require `upload_uuid` and allow `community_categories`. Check asynchronous progress with `poll_submission`.
- `initiate_upload` stores the response with signed links only in `upload.json` (0600). Transfer parts to object storage outside this MCP server. External PUT is outside Swagger and blocked. `finish_upload` accepts `body.parts` with `ETag` and `PartNumber`; `abort_upload` cancels the upload. The single-call alternative `publish_archive` is deprecated upstream.
- `create_profile` saves the key to `profile.key`; `get_profile` saves data to `profile.bin`. Move outputs to a secure location before repeating a call. Existing files are never overwritten. Private responses filter secret fields and signed links. API error bodies are withheld.
- Inspect parameters and constraints via MCP `tools/list`. Request fields are nested under `body`. JSON objects are returned directly, arrays under `results`, empty successes under `status`. Ratings take `body.target_state` (`rated`/`unrated`). This field, frontend filters, multipart and login mechanisms were checked against [Thunderstore source](https://github.com/thunderstore-io/Thunderstore/tree/19c0473b4bfe34625700ced42c05a7e060375cba/django/thunderstore) to supplement incomplete Swagger descriptions. The deployed API may differ.

## API and limitations

- Directories: `GET /api/experimental/community/` and `GET /api/experimental/community/{community}/category/`. Pass `next_cursor` or `previous_cursor` as `cursor` with the same filters. Both Swagger links (`next`, `previous`) and actual `pagination.next_link`, `pagination.previous_link` are supported.
- Package and release: `GET /api/experimental/package/{namespace}/{name}/` and the same path with `{version}/` appended. Fields are passed through, including occasional `-1` counts. Experimental routes may change.
- Search and versions use `GET /c/{community}/api/v1/package-listing-index/` followed by the gzip index and sequential CDN chunks, filtered locally. `offset` starts at 0; `limit` is 1–50 (default 10 for search, 20 for versions). Pass `next_offset` as `offset`; `null` ends pagination. Each call rereads the index. Large communities may be slow and updates can change ordering.
- `list_packages` uses `cursor`, `list_wikis` uses `after` from the returned `cursor`, and `frontend_packages` uses `page` starting at 1. `package_index` streams NDJSON; `v1_packages` and `community_packages` stream arrays with `offset`/`limit`. Each page starts reading at the beginning. `listing_index` only supports the `ccdn.thunderstore.io` mirror; `if_modified_since` uses ISO 8601. Unknown mirrors and paths are rejected.
- Requests follow a fixed registry. Only Thunderstore HTTPS and checked index/profile CDN paths are allowed. Credentials stay off the CDN. Automatic redirects, system proxies and automatic retries are disabled. HTTP timeout: 20 seconds per operation (60 for `package_index` reads), 90 seconds total network budget per call. Buffered response limit: 64 MiB. Respect `Retry-After` seconds on 429. Treat mod content, HTML and wiki pages as untrusted data.

## Tests

```sh
uv run --locked python -m unittest -v
THUNDERSTORE_LIVE=1 uv run --locked python -m unittest -v
uv run --locked python check_spec.py --live
uvx ruff check *.py clients
uvx ruff format --check *.py clients
```

Offline tests use `httpx.MockTransport`, an in-memory MCP client and a stdio subprocess. Authentication and writes use mocks and fictitious data only. `THUNDERSTORE_LIVE=1` adds public GETs over stdio for `lethal-company`, `atomicrops` and `BepInExPack_x86`. In PowerShell set `$env:THUNDERSTORE_LIVE='1'` before running tests. `check_spec.py` compares the registry against the snapshot and both tables. `--live` also checks the entire upstream schema; `--write` regenerates both tables after manual review. The live schema never controls routing.
