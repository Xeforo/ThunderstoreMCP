"""Compare a pinned Swagger snapshot and the runtime registry; optionally refresh from upstream."""

import argparse
import json
from collections import Counter
from pathlib import Path

import httpx

from ts_routes import ROUTES

SPEC = Path("openapi.json")
DOC = Path("COVERAGE.md")
DOC_RU = Path("COVERAGE.ru.md")

NOTES = {
    "complete_oauth": "Complete OAuth using local code, redirect_uri and oauth_secret. In-memory session only.",
    "revoke_session": "Revoke the current session. The account is retained.",
    "login_overwolf": "Sign in using local overwolf_jwt. In-memory session only.",
    "validate_session": "Check session validity; 401 on expiry.",
    "list_communities": "List communities by cursor.",
    "list_categories": "List categories by cursor.",
    "current_community": "Community for the thunderstore.io domain.",
    "current_user": "Profile, teams and permissions.",
    "team_permissions": "Permissions in a team.",
    "rated_packages": "User ratings; the API caps this list at 500 entries.",
    "frontend_package": "Package card; may return 403.",
    "frontend_packages": "Paginated results with serializer filters; may return 403.",
    "frontpage": "Front page data; may return 403.",
    "render_markdown": "Send Markdown for HTML rendering.",
    "create_profile": "Upload a profile file. Key kept in memory and local profile.key.",
    "get_profile": "Use local profile_key or latest upload. Binary result saved locally.",
    "package_index": "NDJSON stream, paginated locally.",
    "approve_listing": "Approve a listing.",
    "reject_listing": "Reject a listing with a reason.",
    "report_listing": "Report a listing.",
    "update_listing": "Replace listing categories.",
    "list_packages": "Global package list by cursor.",
    "list_wikis": "Wiki updates: pass the timestamp cursor as after.",
    "get_package": "Package and latest release.",
    "get_wiki": "Wiki table of contents.",
    "upsert_wiki_page": "Create a page or update it by ID.",
    "delete_wiki_page": "Delete a wiki page by ID.",
    "get_version": "Release details.",
    "get_changelog": "Release changelog.",
    "get_readme": "Release README.",
    "update_schema": "Replace the channel schema file.",
    "latest_schema": "Base64 schema contents or 304.",
    "poll_submission": "Status of your submission.",
    "submit_async": "Start publishing by upload_uuid.",
    "submit_package": "Publish by upload_uuid.",
    "upload_limits": "Maximum archive size.",
    "publish_archive": "Publish a ZIP immediately: multipart file + metadata.",
    "validate_icon": "Validate icon: file encoded as base64.",
    "validate_manifest": "Validate manifest-v1: file encoded as base64.",
    "validate_readme": "Validate readme: file encoded as base64.",
    "trending": "Packages in trending order.",
    "initiate_upload": "Initialize upload. Signed URLs only in local upload.json. External PUT excluded.",
    "abort_upload": "Cancel your upload.",
    "finish_upload": "Complete your upload with part ETags.",
    "wiki_page": "Page contents.",
    "deprecate_mod": "Deprecate a package; pre-signed bot_jwt with package and user, special permissions.",
    "v1_current_user": "v1 profile.",
    "package_metrics": "Package metrics.",
    "version_metrics": "Release metrics.",
    "listing_index": "Index of gzip CDN chunks or 304.",
}
for prefix in ("v1_", "community_"):
    NOTES[prefix + "packages"] = "Streaming JSON array, paginated locally."
    NOTES[prefix + "package"] = "Package by UUID."
    NOTES[prefix + "rate"] = (
        "Change rating: target_state rated/unrated per v1 implementation."
    )


def inventory(schema):
    return {
        (method.upper(), path): op
        for path, item in schema["paths"].items()
        for method, op in item.items()
        if method != "parameters" and not method.startswith("x-")
    }


def verify(schema, language="en"):
    spec = inventory(schema)
    routes = {(r.method, r.path): r for r in ROUTES.values()}
    if len(routes) != len(ROUTES) or routes.keys() != spec.keys():
        raise ValueError(
            f"Missing: {spec.keys() - routes.keys()}; extra: {routes.keys() - spec.keys()}; check duplicates"
        )
    if NOTES.keys() != ROUTES.keys() or language not in ("en", "ru"):
        raise ValueError("Missing translation or unknown language")
    ru = language == "ru"
    lines = (
        [
            "[English](COVERAGE.md) · [Русский](COVERAGE.ru.md)",
            "",
            "# Покрытие Thunderstore API",
            "",
            "Сгенерировано `check_spec.py --write` по `openapi.json`. Каждая строка — реализованный вызов. Условия доступа и локального согласия описаны в [README](README.ru.md#доступ). † — deprecated в Swagger. Реализация маршрута не гарантирует доступ конкретной учётной записи или доступность на сервере.",
            "",
            "| Метод и путь | MCP | Доступ | Назначение и ограничения |",
            "|---|---|---|---|",
        ]
        if ru
        else [
            "[English](COVERAGE.md) · [Русский](COVERAGE.ru.md)",
            "",
            "# Thunderstore API coverage",
            "",
            "Generated by `check_spec.py --write` from `openapi.json`. Each row is an implemented call. See [README](README.md#access) for access and local approval requirements. † means deprecated in Swagger. Availability and account permissions depend on the upstream service.",
            "",
            "| Method and path | MCP | Access | Purpose and limitations |",
            "|---|---|---|---|",
        ]
    )
    for pair, op in sorted(spec.items(), key=lambda i: i[0][1]):
        r = routes[pair]
        fields = set(r.signature().parameters)
        for param in schema["paths"][r.path].get("parameters", []) + op.get(
            "parameters", []
        ):
            if (
                param["in"] in ("path", "query")
                and param["name"] not in fields
                and param["name"] != "key"
            ):
                raise ValueError((pair, param))
            if (
                param["in"] == "body"
                and r.body
                and r.name not in ("v1_rate", "community_rate")
            ):
                model = schema["definitions"][param["schema"]["$ref"].split("/")[-1]]
                if set(model["properties"]) != set(r.body.model_fields):
                    raise ValueError((pair, "body drift"))
        marker = " †" if op.get("deprecated") else ""
        lines.append(
            f"| `{r.method} {r.path}`{marker} | `{r.name}` | {r.access} | {r.note if ru else NOTES[r.name]} |"
        )
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    schema = json.loads(SPEC.read_text())
    if args.live:
        upstream = (
            httpx.get(
                "https://thunderstore.io/api/docs/?format=openapi",
                timeout=30,
                trust_env=False,
            )
            .raise_for_status()
            .json()
        )
        verify(upstream)
        if upstream != schema:
            raise SystemExit("Upstream schema changed; review before updating snapshot")
    for path, language in ((DOC, "en"), (DOC_RU, "ru")):
        doc = verify(schema, language)
        if args.write:
            path.write_text(doc, encoding="utf-8")
        elif path.read_text(encoding="utf-8") != doc:
            raise SystemExit(f"Stale {path}")
    print(
        len(schema["paths"]),
        "paths;",
        len(ROUTES),
        "operations;",
        dict(Counter(r.method for r in ROUTES.values())),
    )


if __name__ == "__main__":
    main()
