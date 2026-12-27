"""Print a client snippet or probe the public server. Never edit client settings."""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATES = {
    p.stem: p for p in HERE.iterdir() if p.suffix in {".json", ".toml", ".yaml"}
}
PLACEHOLDER = "/absolute/path/ThunderstoreMCP/.venv/bin/thunderstore-mcp"


def render(template, executable):
    # The placeholder is a double-quoted string in all three syntaxes.
    return (
        TEMPLATES[template]
        .read_text(encoding="utf-8")
        .replace(
            json.dumps(PLACEHOLDER), json.dumps(str(executable), ensure_ascii=False)
        )
    )


async def probe(executable, live):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(command=str(executable), args=["--public"])
    async with (
        asyncio.timeout(120),
        stdio_client(params) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()
        tools = (await session.list_tools()).tools
        if not tools or not all(
            t.annotations and t.annotations.readOnlyHint for t in tools
        ):
            raise RuntimeError("Expected public read tools only")
        print(f"{len(tools)} tools:", ", ".join(sorted(t.name for t in tools)))
        if live:
            result = await session.call_tool(
                "package_metrics", {"namespace": "BepInEx", "name": "BepInExPack_x86"}
            )
            if (
                result.isError
                or not result.structuredContent
                or "downloads" not in result.structuredContent
            ):
                raise RuntimeError("Public package_metrics failed")
            print("package_metrics OK")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=[*sorted(TEMPLATES), "check", "live"])
    options = parser.parse_args()
    launcher = (
        "Scripts/thunderstore-mcp.exe" if os.name == "nt" else "bin/thunderstore-mcp"
    )
    executable = Path(sys.prefix) / launcher
    if not executable.is_file():
        parser.error("Run uv sync --locked and use the Python interpreter in .venv")
    if options.client in TEMPLATES:
        print(render(options.client, executable), end="")
    else:
        asyncio.run(probe(executable, options.client == "live"))


if __name__ == "__main__":
    main()
