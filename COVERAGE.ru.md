[English](COVERAGE.md) · [Русский](COVERAGE.ru.md)

# Покрытие Thunderstore API

Сгенерировано `check_spec.py --write` по `openapi.json`. Каждая строка — реализованный вызов. Условия доступа и локального согласия описаны в [README](README.ru.md#доступ). † — deprecated в Swagger. Реализация маршрута не гарантирует доступ конкретной учётной записи или доступность на сервере.

| Метод и путь | MCP | Доступ | Назначение и ограничения |
|---|---|---|---|
| `POST /api/experimental/auth/complete/{provider}/` | `complete_oauth` | oauth | Завершить OAuth: локальные code, redirect_uri, oauth_secret; сессия только в памяти. |
| `POST /api/experimental/auth/delete/` | `revoke_session` | session | Отозвать текущую сессию. Аккаунт сохраняется. |
| `POST /api/experimental/auth/overwolf/login/` | `login_overwolf` | overwolf | Войти по локальному overwolf_jwt; сессия только в памяти. |
| `GET /api/experimental/auth/validate/` † | `validate_session` | session | Проверить сессию; 401 при истечении. |
| `GET /api/experimental/community/` | `list_communities` | public | Сообщества по cursor. |
| `GET /api/experimental/community/{community}/category/` | `list_categories` | public | Категории по cursor. |
| `GET /api/experimental/current-community/` | `current_community` | public | Сообщество домена thunderstore.io. |
| `GET /api/experimental/current-user/` | `current_user` | user | Профиль, команды, права. |
| `GET /api/experimental/current-user/permissions/team/{team_name}/` | `team_permissions` | user | Права в команде. |
| `GET /api/experimental/current-user/rated-packages/` | `rated_packages` | user | Оценки пользователя; API ограничивает список 500 записями. |
| `GET /api/experimental/frontend/c/{community_identifier}/p/{package_namespace}/{package_name}/` † | `frontend_package` | public | Карточка пакета; возможен 403. |
| `GET /api/experimental/frontend/c/{community_identifier}/packages/` † | `frontend_packages` | public | Страница выдачи с фильтрами из сериализатора; возможен 403. |
| `GET /api/experimental/frontend/frontpage/` † | `frontpage` | public | Данные главной страницы; возможен 403. |
| `POST /api/experimental/frontend/render-markdown/` | `render_markdown` | public | Отправить Markdown для преобразования в HTML. |
| `POST /api/experimental/legacyprofile/create/` | `create_profile` | local | Загрузить файл профиля; ключ в памяти и в локальном файле profile.key. |
| `GET /api/experimental/legacyprofile/get/{key}/` | `get_profile` | local | Локальный profile_key или последняя загрузка; бинарный результат сохраняется локально. |
| `GET /api/experimental/package-index/` | `package_index` | public | Поток NDJSON, локальное окно записей. |
| `POST /api/experimental/package-listing/{id}/approve/` | `approve_listing` | moderator | Одобрить публикацию. |
| `POST /api/experimental/package-listing/{id}/reject/` | `reject_listing` | moderator | Отклонить публикацию с причиной. |
| `POST /api/experimental/package-listing/{id}/report/` | `report_listing` | user | Отправить жалобу. |
| `POST /api/experimental/package-listing/{id}/update/` | `update_listing` | editor | Заменить категории публикации. |
| `GET /api/experimental/package/` † | `list_packages` | public | Глобальный список по cursor. |
| `GET /api/experimental/package/wikis/` | `list_wikis` | public | Обновления вики: передайте cursor времени в after. |
| `GET /api/experimental/package/{namespace}/{name}/` | `get_package` | public | Пакет и последний релиз. |
| `GET /api/experimental/package/{namespace}/{name}/wiki/` | `get_wiki` | public | Оглавление вики. |
| `POST /api/experimental/package/{namespace}/{name}/wiki/` | `upsert_wiki_page` | editor | Создать страницу или обновить по id. |
| `DELETE /api/experimental/package/{namespace}/{name}/wiki/` | `delete_wiki_page` | editor | Удалить страницу вики по id. |
| `GET /api/experimental/package/{namespace}/{name}/{version}/` | `get_version` | public | Данные версии. |
| `GET /api/experimental/package/{namespace}/{name}/{version}/changelog/` | `get_changelog` | public | Журнал изменений. |
| `GET /api/experimental/package/{namespace}/{name}/{version}/readme/` | `get_readme` | public | README версии. |
| `POST /api/experimental/schema/{channel}/` | `update_schema` | channel | Заменить файл схемы в канале. |
| `GET /api/experimental/schema/{channel}/latest/` | `latest_schema` | public | Содержимое схемы в base64 или 304. |
| `GET /api/experimental/submission/poll-async/{submission_id}/` | `poll_submission` | user | Статус своей отправки. |
| `POST /api/experimental/submission/submit-async/` | `submit_async` | publisher | Запустить публикацию по upload_uuid. |
| `POST /api/experimental/submission/submit/` | `submit_package` | publisher | Опубликовать по upload_uuid. |
| `GET /api/experimental/submission/upload/` † | `upload_limits` | user | Максимальный размер архива. |
| `POST /api/experimental/submission/upload/` † | `publish_archive` | publisher | Сразу опубликовать ZIP: multipart file + metadata. |
| `POST /api/experimental/submission/validate/icon/` | `validate_icon` | user | Валидация icon: файл кодируется в base64. |
| `POST /api/experimental/submission/validate/manifest-v1/` | `validate_manifest` | user | Валидация manifest-v1: файл кодируется в base64. |
| `POST /api/experimental/submission/validate/readme/` | `validate_readme` | user | Валидация readme: файл кодируется в base64. |
| `GET /api/experimental/trending/order/{community_id}/` | `trending` | public | Порядок пакетов по популярности. |
| `POST /api/experimental/usermedia/initiate-upload/` | `initiate_upload` | user | Инициализация; подписанные URL только в локальном файле upload.json. Внешний PUT исключён. |
| `POST /api/experimental/usermedia/{uuid}/abort-upload/` | `abort_upload` | user | Отменить свою загрузку. |
| `POST /api/experimental/usermedia/{uuid}/finish-upload/` | `finish_upload` | user | Завершить свою загрузку с ETag частей. |
| `GET /api/experimental/wiki/page/{id}/` | `wiki_page` | public | Содержимое страницы. |
| `POST /api/v1/bot/deprecate-mod/` | `deprecate_mod` | bot | Пометить пакет устаревшим; готовый bot_jwt с package и user, специальные права. |
| `GET /api/v1/current-user/info/` | `v1_current_user` | user | Профиль v1. |
| `GET /api/v1/package-metrics/{namespace}/{name}/` | `package_metrics` | public | Метрики пакета. |
| `GET /api/v1/package-metrics/{namespace}/{name}/{version}/` | `version_metrics` | public | Метрики версии. |
| `GET /api/v1/package/` † | `v1_packages` | public | Поток JSON-массива, локальное окно пакетов. |
| `GET /api/v1/package/{uuid4}/` † | `v1_package` | public | Пакет по UUID. |
| `POST /api/v1/package/{uuid4}/rate/` | `v1_rate` | basic | Изменить оценку: target_state rated/unrated по реализации v1. |
| `GET /c/{community_identifier}/api/v1/package-listing-index/` | `listing_index` | public | Индекс gzip-частей CDN или 304. |
| `GET /c/{community_identifier}/api/v1/package/` † | `community_packages` | public | Поток JSON-массива, локальное окно пакетов. |
| `GET /c/{community_identifier}/api/v1/package/{uuid4}/` † | `community_package` | public | Пакет по UUID. |
| `POST /c/{community_identifier}/api/v1/package/{uuid4}/rate/` | `community_rate` | basic | Изменить оценку: target_state rated/unrated по реализации v1. |
