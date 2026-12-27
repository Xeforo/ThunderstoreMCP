[English](README.md) · [Русский](README.ru.md) · [Проект](../README.ru.md) · [Покрытие API](../COVERAGE.ru.md)

# Подключение Thunderstore MCP

## Установка на каждом хосте

Выполните команды из корня репозитория с Python 3.11+ и [uv](https://docs.astral.sh/uv/). Они подходят для POSIX-оболочки и PowerShell. Все клиенты ниже используют эту установку. Клиент сам запускает процесс stdio; фоновый веб-сервис и порт не нужны.

```sh
uv sync --locked
uv run --no-sync python clients/setup_client.py check
uv run --no-sync python clients/setup_client.py live
uv run --no-sync python clients/setup_client.py stdio
```

`check` запускает установленный сервер, инициализирует MCP и выводит 27 публичных инструментов без сети. Необязательный `live` также вызывает публичный `package_metrics`. Последняя команда печатает конфигурацию с правильным абсолютным путём. Вместо `stdio` подставьте имя шаблона из таблицы (файл без расширения). Скрипт только печатает результат в stdout. Добавьте запись в существующие настройки, сохраняя остальные серверы. В файлах репозитория стоит пример пути, который нужно заменить.

**Универсальный stdio:** имя `thunderstore`, в `command` — исполняемый файл ниже, единственный аргумент `--public`. Оболочка, рабочий каталог, токен и URL не требуются. Если клиент не импортирует файлы, заполните эти поля в форме local/stdio. Для любого клиента используйте общую проверку и пробный вызов ниже.

| Хост | Пример исполняемого файла |
|---|---|
| Linux | `/opt/ThunderstoreMCP/.venv/bin/thunderstore-mcp` |
| macOS | `/Applications/ThunderstoreMCP/.venv/bin/thunderstore-mcp` |
| Windows | `C:/Tools/ThunderstoreMCP/.venv/Scripts/thunderstore-mcp.exe` |

Укажите фактический путь установки. Не вставляйте кавычки оболочки внутрь `command`. Обратные слеши в JSON экранируются; скрипт учитывает пробелы, Unicode и разделители Windows. `~` в таблице — домашний каталог (`%USERPROFILE%` в Windows). Устанавливайте сервер там, где запускается процесс, включая WSL, SSH, контейнер или удалённый шлюз. Клиент Windows не запустит виртуальное окружение Linux напрямую. После перемещения проекта пересоздайте окружение. Частный режим требует POSIX. Платформа клиента, доверие к проекту, политики организации и доступ к модели могут ограничивать MCP.

## Проверка и пробный вызов для каждого клиента

После сохранения подтвердите только проверенную локальную команду и обновите список MCP. В последнем столбце указано, где смотреть инструменты. Если интерфейс показывает только состояние, запустите `check` для полного списка сервера и сверьтесь с выбором инструментов или журналом вызовов клиента. Фильтры клиента могут скрывать инструменты. В чате каждого агента с включёнными инструментами отправьте:

> Через MCP-сервер thunderstore один раз вызови package_metrics с namespace BepInEx и name BepInExPack_x86. Покажи поле downloads. Не используй оболочку или веб-поиск.

Проверьте фактический вызов MCP в истории. Числовое поле `downloads` подтверждает чтение. Одного текстового ответа агента для проверки недостаточно. В протокольном клиенте используйте `initialize`, `notifications/initialized`, `tools/list`, затем `tools/call` с параметрами:

```json
{"name":"package_metrics","arguments":{"namespace":"BepInEx","name":"BepInExPack_x86"}}
```

## Настройка и проверка клиентов

В первом столбце ссылки на официальную документацию. Для одинаковых форматов используется общий шаблон. Установка, запуск и пробный вызов выше применяются к каждой строке.

| Клиент | Шаблон | Куда добавить или как зарегистрировать | Где проверить подключение |
|---|---|---|---|
| [OpenCode V2](https://opencode.ai/docs/mcp-servers) | [opencode-v2](opencode-v2.json) | `opencode.json` проекта или `~/.config/opencode/opencode.json`; `mcp.servers`, массив команды, `protocol: legacy` для инициализации SDK. | `opencode mcp list`, `/mcps`, затем попросите агента перечислить инструменты `thunderstore` в Code Mode. При необходимости `/reload`. |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent/blob/main/apps/docs/content/en/user-guide/features/mcp.md) | [hermes](hermes.yaml) | `~/.hermes/config.yaml` или `config.yaml` активного профиля. `trust: untrusted` запрашивает подтверждение клиента. | `hermes mcp test thunderstore` перечисляет инструменты. Начните новый сеанс. |
| [Claude Code](https://code.claude.com/docs/en/mcp) | [stdio](stdio.json) | `.mcp.json` проекта; подтвердите доверие к проекту и серверу. Альтернатива: `claude mcp add --transport stdio thunderstore -- /absolute/path/to/thunderstore-mcp --public`. | `claude mcp list`, затем `/mcp` → thunderstore → инструменты. |
| [Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers) | [stdio](stdio.json) | Settings → Developer → Edit Config. `claude_desktop_config.json` в `~/Library/Application Support/Claude/` (macOS), `%APPDATA%/Claude/` (Windows) или `~/.config/Claude/` ([Linux beta](https://support.claude.com/en/articles/10065433-install-claude-desktop)). | Полностью закройте и запустите заново; Manage connectors → thunderstore → инструменты. |
| [Codex CLI](https://developers.openai.com/codex/mcp) | [codex](codex.toml) | `~/.codex/config.toml` или `.codex/config.toml` доверенного проекта; альтернатива: `codex mcp add thunderstore -- /absolute/path/to/thunderstore-mcp --public`. | `codex mcp list` показывает регистрацию; `/mcp` в Codex — инструменты. |
| [Cursor](https://cursor.com/docs/mcp) | [stdio](stdio.json) | `.cursor/mcp.json` проекта или `~/.cursor/mcp.json` в сборках с настройками Cursor. | Settings → MCP / Tools & MCP → thunderstore; проверьте включённые инструменты в режиме Agent. |
| [VS Code / GitHub Copilot](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) | [vscode](vscode.json) | Среда Copilot: `.mcp.json` в корне проекта или пользовательский `mcp-config.json` Copilot. Только для прежней среды Local: [vscode-local](vscode-local.json) в `.vscode/mcp.json` (`servers`). | `MCP: List Servers` → thunderstore → Start; проверьте выбор инструментов чата. Выберите соответствующую среду. |
| [GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers) | [copilot-cli](copilot-cli.json) | `~/.copilot/mcp-config.json`; `tools: ["*"]` выбирает публичный каталог процесса с обязательным `--public`. | `/mcp get thunderstore` перечисляет инструменты. |
| [Cline](https://docs.cline.bot/mcp/mcp-overview) | [stdio](stdio.json) | Расширение: MCP Servers → Configure → Configure MCP Servers. CLI: `~/.cline/data/settings/cline_mcp_settings.json`. | Раскройте thunderstore в MCP Servers; CLI: `cline mcp`. Оставьте автоподтверждение выключенным. |
| [Roo Code](https://roocodeinc.github.io/Roo-Code/features/mcp/using-mcp-in-roo/) | [stdio](stdio.json) | Только для имеющихся установок: `.roo/mcp.json` или глобальный `mcp_settings.json` через панель MCP. [Поддержка расширения прекращена](https://github.com/RooCodeInc/Roo-Code). | Включите MCP и раскройте thunderstore в панели серверов. Совместимость с форками не гарантируется. |
| [Windsurf Cascade](https://docs.windsurf.com/plugins/cascade/mcp) | [stdio](stdio.json) | Классический редактор: `~/.codeium/windsurf/mcp_config.json` (Next: `~/.codeium/windsurf-next/mcp_config.json`). Проверьте путь в Settings; у [Devin Desktop](https://docs.devin.ai/desktop/devin-local/customizations) другие области настройки. | Обновите список MCP Cascade, раскройте thunderstore и проверьте инструменты. |
| [Gemini CLI](https://github.com/google-gemini/gemini-cli/blob/main/docs/tools/mcp-server.md) | [stdio](stdio.json) | `~/.gemini/settings.json` или `.gemini/settings.json` доверенного проекта. Учитывайте [ограничения лицензии и перехода](https://github.com/google-gemini/gemini-cli). | `gemini mcp list`, затем `/mcp list` в доверенной папке. |
| [Zed](https://zed.dev/docs/ai/mcp) | [zed](zed.json) | Пользовательский `settings.json` через `zed: open settings file`; добавьте запись в `context_servers`. | Settings → AI → MCP Servers → зелёный индикатор. Проверьте инструменты профиля Agent. |
| [OpenClaw](https://docs.openclaw.ai/cli/mcp/registry) | [openclaw](openclaw.json) | `~/.openclaw/openclaw.json`, раздел `mcp.servers` на хосте агента. Перезагрузите процесс, которому принадлежит соединение, включая отдельный Gateway при его использовании. | `openclaw mcp probe thunderstore` перечисляет инструменты. Проверьте в личном чате с агентом. |
| [MCP Inspector CLI](https://github.com/modelcontextprotocol/inspector) | [stdio](stdio.json) | Сохраните полученный JSON как `servers.json` во временной папке. Используйте только режим CLI, см. ниже. | `tools/list`, затем `tools/call`. Чат не нужен. |

### Inspector (проверенная версия CLI, нужен Node.js)

```sh
npx --yes @modelcontextprotocol/inspector@0.21.2 --cli --config servers.json --server thunderstore --method tools/list
npx --yes @modelcontextprotocol/inspector@0.21.2 --cli --config servers.json --server thunderstore --method tools/call --tool-name package_metrics --tool-arg namespace=BepInEx --tool-arg name=BepInExPack_x86
```

## Что проверено

Linux, изолированные домашние каталоги, без учётных данных агентов и запросов к моделям:

- **27 инструментов и публичный вызов `package_metrics`:** Python MCP SDK, TypeScript SDK 1.32.3 и Inspector CLI 0.21.2.
- **Обнаружены 27 инструментов:** Hermes Agent (`mcp test`) и Codex CLI 0.177.4 (stdio app-server `mcpServerStatus/list`).
- **Статус Connected:** Claude Code 2.1.358 с изолированной пользовательской регистрацией и Gemini CLI 0.74.1 в доверенном временном проекте. Отдельно проверено, что проектный конфиг Claude Code ожидает подтверждения. Через этих двух агентов вызовы инструментов не выполнялись.
- **Только регистрация:** VS Code CLI `--add-mcp` во временном профиле; интерфейс Copilot не запускался.
- **Только документация и синтаксис:** OpenCode V2, Claude Desktop, Cursor, среда Copilot и CLI, Cline, Roo Code, Windsurf, Zed и OpenClaw. Доступная предварительная версия OpenCode V2 отклонила `--standalone` для `mcp list`; общий сервис не затрагивался. Запуск на macOS и Windows не проверялся.

## Ограничения

Все шаблоны принудительно включают `--public`, даже если родительский процесс имеет частные настройки. Перед намеренным включением частных инструментов изучите [доступ и одноразовые подтверждения](../README.ru.md#доступ). Не передавайте агенту учётные данные. Подтверждение клиента не заменяет локальное согласие сервера. По возможности установите таймаут инструментов больше 90 секунд. При ошибке запуска проверьте путь к исполняемому файлу, доверие к проекту, разрешения и журналы клиента. Оставьте stdout только для MCP.

[Пользовательские MCP-подключения ChatGPT](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) требуют удалённого MCP-сервиса с публичным HTTPS-адресом или поддерживаемого Secure MCP Tunnel с учётом тарифа и политик организации. ChatGPT не запускает эту локальную команду напрямую. Сам туннель не преобразует stdio в HTTP. Для клиентов только с HTTP нужен отдельный защищённый совместимый сервис. В проекте нет HTTP-сервера, моста или туннеля. Для локального использования входящий доступ не требуется; живые запросы используют исходящий HTTPS к Thunderstore.
