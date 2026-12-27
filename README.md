# Thunderstore MCP

Сервер для чтения публичного [API Thunderstore](https://thunderstore.io/api/docs/) через Python MCP SDK и stdio. Не требует токена, не устанавливает моды и не выполняет запросы на запись.

## Установка и запуск

Нужны Python 3.11+ и [uv](https://docs.astral.sh/uv/). В каталоге проекта:

```sh
uv sync --locked
uv run --no-sync thunderstore-mcp
```

Сервер ожидает сообщения MCP на stdin. Для остановки вручную нажмите Ctrl+C. При обычной работе клиент сам запускает процесс. Вариант без uv: создайте окружение `python3 -m venv .venv`, затем выполните `.venv/bin/python -m pip install .` и `.venv/bin/thunderstore-mcp`.

## Настройка клиента

После установки замените путь на абсолютный путь к исполняемому файлу из окружения. Пример для клиентов с конфигурацией `mcpServers`:

```json
{
  "mcpServers": {
    "thunderstore": {
      "command": "/absolute/path/ThunderstoreMCP/.venv/bin/thunderstore-mcp",
      "args": []
    }
  }
}
```

В Windows используйте `.venv/Scripts/thunderstore-mcp.exe`. Перезапустите клиент и попросите его: «Найди BepInExPack_x86 для atomicrops, покажи версии и прямые зависимости последней версии».

## Инструменты

| Имя | Аргументы | Результат |
| --- | --- | --- |
| `list_communities` | `cursor?` | Сообщества и их `identifier` |
| `list_categories` | `community`, `cursor?` | Названия категорий и `slug` |
| `search_mods` | `community`, `query`, `offset?`, `limit?` | Совпадения по подстроке в полном имени или описании последней версии без учёта регистра |
| `get_package` | `namespace`, `name` | Метаданные, `latest` и `community_listings` |
| `list_versions` | `community`, `namespace`, `name`, `offset?`, `limit?` | Номера версий, даты, загрузки и признак активности в порядке индекса |
| `get_version` | `namespace`, `name`, `version` | Данные конкретного релиза, включая `download_url` |
| `get_dependencies` | `namespace`, `name`, `version?` | Прямые зависимости указанной или последней версии в формате Thunderstore |

`?` означает необязательный параметр. Для `community` используйте `identifier`. Сохраняйте регистр `namespace` и `name` из поиска. Пример аргументов `get_version`:

```json
{"namespace":"BepInEx","name":"BepInExPack_x86","version":"5.4.2100"}
```

## API и ограничения

- Справочники: `GET /api/experimental/community/` и `GET /api/experimental/community/{community}/category/`. Передайте `next_cursor` или `previous_cursor` в `cursor` с теми же параметрами. Поддерживаются ссылки из Swagger (`next`, `previous`) и фактические `pagination.next_link`, `pagination.previous_link`.
- Пакет и релиз: `GET /api/experimental/package/{namespace}/{name}/` и тот же путь с `{version}/` в конце. Поля API передаются как есть, включая встречающиеся значения `-1` для счётчиков. Экспериментальные маршруты могут меняться.
- Поиск и версии: `GET /c/{community}/api/v1/package-listing-index/`, затем gzip-индекс и его части с CDN. Сервер читает части последовательно и фильтрует локально. `offset` начинается с 0, `limit` от 1 до 50 (по умолчанию 10 для поиска, 20 для версий). Передайте `next_offset` как `offset` для продолжения. `null` означает конец страниц. Каждый вызов читает индекс заново: в больших сообществах это может занять время, а при обновлении индекса порядок может измениться.
- Таймаут HTTP — 20 секунд на операцию, общий бюджет вызова — 90 секунд. Лимит ответа на одну часть — 64 МиБ. Разрешены HTTPS-хосты `thunderstore.io` и `ccdn.thunderstore.io`. Ошибки сети, формата и статусы HTTP возвращаются как ошибки инструмента. При 429 учитывайте `Retry-After`, если он передан. Описания модов содержат сторонний текст; рассматривайте его как данные.

## Тесты

```sh
uv run --locked python -m unittest -v
THUNDERSTORE_LIVE=1 uv run --locked python -m unittest -v
```

Первая команда выполняет автономные тесты с `httpx.MockTransport` и запускает сервер дочерним процессом через MCP-клиент. Вторая дополнительно вызывает все семь инструментов через stdio с доступом к Thunderstore и CDN. Для неё нужны доступные сообщества `lethal-company`, `atomicrops` и пакет `BepInExPack_x86`.
