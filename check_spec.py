"""Compare a pinned Swagger snapshot and the runtime registry; optionally refresh from upstream."""

import argparse
import json
from collections import Counter
from pathlib import Path

import httpx

from ts_routes import ROUTES

SPEC = Path("openapi.json")
DOC = Path("COVERAGE.md")


def inventory(schema):
    return {
        (method.upper(), path): op
        for path, item in schema["paths"].items()
        for method, op in item.items()
        if method != "parameters" and not method.startswith("x-")
    }


def verify(schema):
    spec = inventory(schema)
    routes = {(r.method, r.path): r for r in ROUTES.values()}
    if len(routes) != len(ROUTES) or routes.keys() != spec.keys():
        raise ValueError(
            f"Missing: {spec.keys() - routes.keys()}; extra: {routes.keys() - spec.keys()}; check duplicates"
        )
    lines = [
        "# Покрытие Thunderstore API",
        "",
        "Сгенерировано `check_spec.py --write` по `openapi.json`. Каждая строка — реализованный вызов. Условия доступа и локального согласия описаны в [README](README.md#доступ). † — deprecated в Swagger. Реализация маршрута не гарантирует доступ конкретной учётной записи или доступность на сервере.",
        "",
        "| Метод и путь | MCP | Доступ | Назначение и ограничения |",
        "|---|---|---|---|",
    ]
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
            f"| `{r.method} {r.path}`{marker} | `{r.name}` | {r.access} | {r.note} |"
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
    doc = verify(schema)
    if args.write:
        DOC.write_text(doc)
    elif DOC.read_text() != doc:
        raise SystemExit("Stale COVERAGE.md")
    print(
        len(schema["paths"]),
        "paths;",
        len(ROUTES),
        "operations;",
        dict(Counter(r.method for r in ROUTES.values())),
    )


if __name__ == "__main__":
    main()
