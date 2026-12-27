[English](README.md) · [Русский](README.ru.md) · [Project](../README.md) · [API coverage](../COVERAGE.md)

# Connect Thunderstore MCP

## Install once per host

Run these commands in the repository root with Python 3.11+ and [uv](https://docs.astral.sh/uv/). They work in a POSIX shell and PowerShell. All clients below use this installation. The client starts a fresh stdio process; no background web service or port is needed.

```sh
uv sync --locked
uv run --no-sync python clients/setup_client.py check
uv run --no-sync python clients/setup_client.py live
uv run --no-sync python clients/setup_client.py stdio
```

`check` starts the installed executable, initializes MCP and lists the 27 public tools offline. Optional `live` also calls the public `package_metrics` endpoint. The last command prints a configuration with the correct absolute path. Replace `stdio` with the template name in the table (filename without extension). The helper prints to stdout only; merge the server entry into existing settings, preserving other servers. The checked-in files use a placeholder. Do not copy it literally.

**Universal stdio:** use the name `thunderstore`, the executable below as `command` and a single argument `--public`. No shell, working directory, token or URL required. For clients without a file importer, enter these fields in their local/stdio form. In any client use the common check and trial below.

| Host | Example executable |
|---|---|
| Linux | `/opt/ThunderstoreMCP/.venv/bin/thunderstore-mcp` |
| macOS | `/Applications/ThunderstoreMCP/.venv/bin/thunderstore-mcp` |
| Windows | `C:/Tools/ThunderstoreMCP/.venv/Scripts/thunderstore-mcp.exe` |

Use the real installation path. Do not put shell quotes inside `command`. JSON backslashes require escaping; the helper handles spaces, Unicode and Windows separators. `~` in the table means your home directory (`%USERPROFILE%` on Windows). Run the installation on the machine that starts the process, including WSL, SSH, containers or a remote gateway. A Windows client cannot directly run a Linux virtual environment. Recreate the environment after moving the checkout. Private mode requires POSIX. Client platforms, workspace trust, enterprise policies and model access can restrict MCP.

## Check and trial for every client

After saving, approve only the trusted local command and refresh the client's MCP list. Use the last column to inspect tools. If a UI shows status only, run `check` above for the full server inventory and inspect the client's tool picker or call trace for availability. Client filters can hide tools. In each agent's tool-enabled chat, send:

> Use the thunderstore MCP server to call package_metrics once with namespace BepInEx and name BepInExPack_x86. Show the downloads field. Do not use the shell or web search.

Check for an actual MCP call in the transcript. A numeric `downloads` confirms the read. An agent's text alone does not establish a connection. With a protocol client, use `initialize`, `notifications/initialized`, `tools/list`, then `tools/call` with these parameters:

```json
{"name":"package_metrics","arguments":{"namespace":"BepInEx","name":"BepInExPack_x86"}}
```

## Client configuration and verification

The first column links to official documentation. Files with the same structure share a template. Installation, server launch and the trial above apply to every row.

| Client | Template | Where to merge or register | Inspect after connecting |
|---|---|---|---|
| [OpenCode V2](https://opencode.ai/docs/mcp-servers) | [opencode-v2](opencode-v2.json) | Project `opencode.json` or `~/.config/opencode/opencode.json`; `mcp.servers`, command array, `protocol: legacy` for the SDK's initialize handshake. | `opencode mcp list`, `/mcps`, then ask the agent to list the `thunderstore` tools in Code Mode. Use `/reload` if needed. |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/mcp.md) | [hermes](hermes.yaml) | `~/.hermes/config.yaml` or the active profile's `config.yaml`. `trust: untrusted` requests client approval. | `hermes mcp test thunderstore` lists tools. Start a new session. |
| [Claude Code](https://code.claude.com/docs/en/mcp) | [stdio](stdio.json) | Project `.mcp.json`; trust the project and approve the server. Alternatively `claude mcp add --transport stdio thunderstore -- /absolute/path/to/thunderstore-mcp --public`. | `claude mcp list`, then `/mcp` → thunderstore → tools. |
| [Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers) | [stdio](stdio.json) | Settings → Developer → Edit Config. `claude_desktop_config.json` in `~/Library/Application Support/Claude/` (macOS), `%APPDATA%/Claude/` (Windows) or `~/.config/Claude/` ([Linux beta](https://support.claude.com/en/articles/10065433-install-claude-desktop)). | Fully quit and reopen; Manage connectors → thunderstore → tools. |
| [Codex CLI](https://developers.openai.com/codex/mcp) | [codex](codex.toml) | `~/.codex/config.toml` or trusted project `.codex/config.toml`; alternatively `codex mcp add thunderstore -- /absolute/path/to/thunderstore-mcp --public`. | `codex mcp list` shows registration; `/mcp` in Codex shows the tool inventory. |
| [Cursor](https://cursor.com/docs/mcp) | [stdio](stdio.json) | `.cursor/mcp.json` in the project or `~/.cursor/mcp.json` for builds supporting Cursor settings. | Settings → MCP / Tools & MCP → thunderstore; check enabled tools in Agent mode. |
| [VS Code / GitHub Copilot](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) | [vscode](vscode.json) | Copilot harness: workspace-root `.mcp.json` or Copilot user `mcp-config.json`. For the older Local harness only: [vscode-local](vscode-local.json) in `.vscode/mcp.json` (`servers`). | `MCP: List Servers` → thunderstore → Start; inspect the chat tool picker. Select the corresponding harness. |
| [GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers) | [copilot-cli](copilot-cli.json) | `~/.copilot/mcp-config.json`; `tools: ["*"]` selects the public catalog of the pinned `--public` process. | `/mcp get thunderstore` lists available tools. |
| [Cline](https://docs.cline.bot/mcp/mcp-overview) | [stdio](stdio.json) | Extension: MCP Servers → Configure → Configure MCP Servers. CLI: `~/.cline/data/settings/cline_mcp_settings.json`. | Expand thunderstore in MCP Servers; CLI: `cline mcp`. Keep auto-approval off. |
| [Roo Code](https://roocodeinc.github.io/Roo-Code/features/mcp/using-mcp-in-roo/) | [stdio](stdio.json) | Existing installations only: `.roo/mcp.json` or global `mcp_settings.json` via the MCP panel. [Extension discontinued](https://github.com/RooCodeInc/Roo-Code). | Enable MCP and expand thunderstore in the server panel. No guarantee for forks. |
| [Windsurf Cascade](https://docs.windsurf.com/plugins/cascade/mcp) | [stdio](stdio.json) | Classic editor: `~/.codeium/windsurf/mcp_config.json` (Next: `~/.codeium/windsurf-next/mcp_config.json`). Check the path in Settings; [Devin Desktop](https://docs.devin.ai/desktop/devin-local/customizations) has different scopes. | Refresh Cascade MCP servers, expand thunderstore and check tools. |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-server.md) | [stdio](stdio.json) | `~/.gemini/settings.json` or trusted project `.gemini/settings.json`. Check [license and migration limits](https://github.com/google-gemini/gemini-cli). | `gemini mcp list`, then `/mcp list` in a trusted folder. |
| [Zed](https://zed.dev/docs/ai/mcp) | [zed](zed.json) | User `settings.json` via `zed: open settings file`; merge `context_servers`. | Settings → AI → MCP Servers → green indicator. Check tools in the Agent profile. |
| [OpenClaw](https://docs.openclaw.ai/cli/mcp/registry) | [openclaw](openclaw.json) | `~/.openclaw/openclaw.json` under `mcp.servers` on the host running the agent. Reload the owning process, including a separate Gateway if used. | `openclaw mcp probe thunderstore` lists tools. Test in a direct agent chat. |
| [MCP Inspector CLI](https://github.com/modelcontextprotocol/inspector) | [stdio](stdio.json) | Save the rendered JSON as `servers.json` in a scratch directory. Use CLI mode only; see below. | `tools/list`, then `tools/call`. No chat required. |

### Inspector (tested CLI version, Node.js required)

```sh
npx --yes @modelcontextprotocol/inspector@0.21.2 --cli --config servers.json --server thunderstore --method tools/list
npx --yes @modelcontextprotocol/inspector@0.21.2 --cli --config servers.json --server thunderstore --method tools/call --tool-name package_metrics --tool-arg namespace=BepInEx --tool-arg name=BepInExPack_x86
```

## What was verified

Linux, isolated client homes, no agent credentials or model turns:

- **27 tools and public `package_metrics` call:** Python MCP SDK, TypeScript SDK 1.32.3 and Inspector CLI 0.21.2.
- **27 tools discovered:** Hermes Agent (`mcp test`) and Codex CLI 0.177.4 (stdio app-server `mcpServerStatus/list`).
- **Connected status:** Claude Code 2.1.358 with an isolated user registration and Gemini CLI 0.74.1 in a trusted scratch workspace. Project Claude Code configuration separately showed pending approval as expected. No tool call through either agent.
- **Registration only:** VS Code CLI `--add-mcp` in a temporary profile; no Copilot UI session.
- **Documentation and syntax only:** OpenCode V2, Claude Desktop, Cursor, Copilot harness and CLI, Cline, Roo Code, Windsurf, Zed and OpenClaw. The available OpenCode V2 preview rejected `--standalone` for `mcp list`; the shared service was left untouched. No macOS or Windows runtime tests.

## Boundaries

All templates force `--public`, even when the parent process has private settings. To deliberately use private tools, review [access and one-use approvals](../README.md#access) first. Never share credentials with an agent. A client approval cannot replace the server's local approval. Set tool timeouts above 90 seconds where supported. If startup fails, check the installed executable, workspace trust, permissions and client logs. Keep stdout reserved for MCP.

[ChatGPT custom MCP connections](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) require a remote MCP service reachable through a public HTTPS endpoint or a supported Secure MCP Tunnel, subject to plan and workspace policy. ChatGPT cannot launch this local command directly. A tunnel alone does not convert stdio to HTTP. HTTP-only clients require a separately secured compatible service. This project provides no HTTP endpoint, bridge or tunnel. No inbound access is needed for local use; live queries require outbound HTTPS to Thunderstore.
