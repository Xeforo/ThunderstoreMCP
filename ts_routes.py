"""Closed route registry. No server URLs or methods come from MCP or downloaded schemas."""

import inspect
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Slug = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]+$", max_length=128)]
Version = Annotated[str, Field(pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$", max_length=64)]
Text = Annotated[str, Field(min_length=1)]
Positive = Annotated[int, Field(gt=0)]
PageSize = Annotated[int, Field(ge=1, le=50)]
Markdown = Annotated[str, Field(min_length=1, max_length=100000)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Render(Body):
    markdown: Markdown


class Approve(Body):
    internal_notes: str | None = None


class Reject(Approve):
    rejection_reason: Text


class Report(Body):
    version: int | None = None
    reason: Literal[
        "Spam",
        "Malware",
        "Reupload",
        "CopyrightOrLicense",
        "WrongCommunity",
        "WrongCategories",
        "Other",
    ]
    description: Annotated[str, Field(max_length=12288)] | None = None


class Categories(Body):
    categories: list[Slug]


class WikiPage(Body):
    id: Text | None = None
    title: Annotated[str, Field(min_length=1, max_length=512)]
    markdown_content: Markdown


class DeletePage(Body):
    id: Text


class Upload(Body):
    author_name: Slug
    communities: Annotated[list[Slug], Field(min_length=1)]
    has_nsfw_content: bool
    categories: list[Slug] | None = None


class Submit(Upload):
    upload_uuid: UUID
    community_categories: dict[Slug, list[Slug]] | None = None


class Initiate(Body):
    filename: Text
    file_size_bytes: Positive


class Part(Body):
    ETag: Text
    PartNumber: Positive


class Finish(Body):
    parts: list[Part]


class Rating(Body):
    target_state: Literal["rated", "unrated"]


@dataclass(frozen=True)
class Route:
    name: str
    method: str
    path: str
    access: str
    note: str
    body: type[Body] | None = None
    options: str = ""

    @property
    def private(self):
        return self.method != "GET" or self.access != "public"

    @property
    def keys(self):
        return re.findall(r"\{(\w+)\}", self.path)

    def signature(self):
        params = []

        def add(key, kind, default=inspect.Parameter.empty):
            params.append(
                inspect.Parameter(
                    key,
                    inspect.Parameter.KEYWORD_ONLY,
                    annotation=kind,
                    default=default,
                )
            )

        for key in self.keys:
            if key != "key":
                add(
                    key,
                    {
                        "id": Positive,
                        "uuid": UUID,
                        "uuid4": UUID,
                        "version": Version,
                        "channel": Annotated[
                            str,
                            Field(
                                pattern=r"^[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*$",
                                max_length=128,
                            ),
                        ],
                    }.get(key, Slug),
                )
        if self.body:
            add("body", self.body)
        for option in self.options.split():
            if option == "page":
                add("offset", Annotated[int, Field(ge=0)], 0)
                add("limit", PageSize, 10)
            elif option == "filters":
                add("page", Positive, 1)
                add("q", str | None, None)
                add("section", Slug | None, None)
                add(
                    "ordering",
                    Literal["last-updated", "most-downloaded", "newest", "top-rated"],
                    "last-updated",
                )
                for arg in ("deprecated", "nsfw"):
                    add(arg, bool, False)
                for arg in ("excluded_categories", "included_categories"):
                    add(arg, list[Slug] | None, None)
            elif option in ("after", "if_modified_since"):
                add(option, datetime | None, None)
            elif option == "cdn":
                add(option, Literal["ccdn.thunderstore.io"] | None, None)
            elif option == "cursor":
                add(
                    option,
                    Annotated[str, Field(min_length=1, max_length=2048)] | None,
                    None,
                )
            else:
                add(option, Slug)
        if self.private:
            add("confirm", Literal[self.name])
        return inspect.Signature(params, return_annotation=dict[str, object])


ROUTES: dict[str, Route] = {}
LEGACY = {"list_communities", "list_categories", "get_package", "get_version"}


def route(name, method, path, access, note, body=None, options=""):
    if not path.startswith("/"):
        path = "/api/experimental/" + path
    ROUTES[name] = Route(name, method, path, access, note, body, options)


def read(name, path, note, options="", access="public"):
    route(name, "GET", path, access, note, options=options)


def post(name, path, access, note, body=None, options=""):
    route(name, "POST", path, access, note, body, options)


post(
    "complete_oauth",
    "auth/complete/{provider}/",
    "oauth",
    "Завершить OAuth: локальные code, redirect_uri, oauth_secret; сессия только в памяти.",
)
post(
    "revoke_session",
    "auth/delete/",
    "session",
    "Отозвать текущую сессию. Аккаунт сохраняется.",
)
post(
    "login_overwolf",
    "auth/overwolf/login/",
    "overwolf",
    "Войти по локальному overwolf_jwt; сессия только в памяти.",
)
read(
    "validate_session",
    "auth/validate/",
    "Проверить сессию; 401 при истечении.",
    access="session",
)
read("list_communities", "community/", "Сообщества по cursor.", "cursor")
read(
    "list_categories",
    "community/{community}/category/",
    "Категории по cursor.",
    "cursor",
)
read("current_community", "current-community/", "Сообщество домена thunderstore.io.")
read("current_user", "current-user/", "Профиль, команды, права.", access="user")
read(
    "team_permissions",
    "current-user/permissions/team/{team_name}/",
    "Права в команде.",
    access="user",
)
read(
    "rated_packages",
    "current-user/rated-packages/",
    "Оценки пользователя; API ограничивает список 500 записями.",
    access="user",
)
front = "frontend/c/{community_identifier}/"
read(
    "frontend_package",
    front + "p/{package_namespace}/{package_name}/",
    "Карточка пакета; возможен 403.",
)
read(
    "frontend_packages",
    front + "packages/",
    "Страница выдачи с фильтрами из сериализатора; возможен 403.",
    "filters",
)
read("frontpage", "frontend/frontpage/", "Данные главной страницы; возможен 403.")
post(
    "render_markdown",
    "frontend/render-markdown/",
    "public",
    "Отправить Markdown для преобразования в HTML.",
    Render,
)
post(
    "create_profile",
    "legacyprofile/create/",
    "local",
    "Загрузить файл профиля; ключ в памяти и в локальном файле profile.key.",
    options="file",
)
read(
    "get_profile",
    "legacyprofile/get/{key}/",
    "Локальный profile_key или последняя загрузка; бинарный результат сохраняется локально.",
    access="local",
)
read("package_index", "package-index/", "Поток NDJSON, локальное окно записей.", "page")
listing = "package-listing/{id}/"
post(
    "approve_listing",
    listing + "approve/",
    "moderator",
    "Одобрить публикацию.",
    Approve,
)
post(
    "reject_listing",
    listing + "reject/",
    "moderator",
    "Отклонить публикацию с причиной.",
    Reject,
)
post("report_listing", listing + "report/", "user", "Отправить жалобу.", Report)
post(
    "update_listing",
    listing + "update/",
    "editor",
    "Заменить категории публикации.",
    Categories,
)
read("list_packages", "package/", "Глобальный список по cursor.", "cursor")
read(
    "list_wikis",
    "package/wikis/",
    "Обновления вики: передайте cursor времени в after.",
    "after",
)
pkg = "package/{namespace}/{name}/"
read("get_package", pkg, "Пакет и последний релиз.")
read("get_wiki", pkg + "wiki/", "Оглавление вики.")
post(
    "upsert_wiki_page",
    pkg + "wiki/",
    "editor",
    "Создать страницу или обновить по id.",
    WikiPage,
)
route(
    "delete_wiki_page",
    "DELETE",
    pkg + "wiki/",
    "editor",
    "Удалить страницу вики по id.",
    DeletePage,
)
read("get_version", pkg + "{version}/", "Данные версии.")
read("get_changelog", pkg + "{version}/changelog/", "Журнал изменений.")
read("get_readme", pkg + "{version}/readme/", "README версии.")
post(
    "update_schema",
    "schema/{channel}/",
    "channel",
    "Заменить файл схемы в канале.",
    options="file",
)
read(
    "latest_schema",
    "schema/{channel}/latest/",
    "Содержимое схемы в base64 или 304.",
    "if_modified_since",
)
read(
    "poll_submission",
    "submission/poll-async/{submission_id}/",
    "Статус своей отправки.",
    access="user",
)
post(
    "submit_async",
    "submission/submit-async/",
    "publisher",
    "Запустить публикацию по upload_uuid.",
    Submit,
)
post(
    "submit_package",
    "submission/submit/",
    "publisher",
    "Опубликовать по upload_uuid.",
    Submit,
)
read(
    "upload_limits", "submission/upload/", "Максимальный размер архива.", access="user"
)
post(
    "publish_archive",
    "submission/upload/",
    "publisher",
    "Сразу опубликовать ZIP: multipart file + metadata.",
    Upload,
    "file",
)
for kind in ("icon", "manifest-v1", "readme"):
    post(
        "validate_" + kind.split("-")[0],
        f"submission/validate/{kind}/",
        "user",
        f"Валидация {kind}: файл кодируется в base64.",
        options="file namespace" if kind == "manifest-v1" else "file",
    )
read("trending", "trending/order/{community_id}/", "Порядок пакетов по популярности.")
post(
    "initiate_upload",
    "usermedia/initiate-upload/",
    "user",
    "Инициализация; подписанные URL только в локальном файле upload.json. Внешний PUT исключён.",
    Initiate,
)
post(
    "abort_upload", "usermedia/{uuid}/abort-upload/", "user", "Отменить свою загрузку."
)
post(
    "finish_upload",
    "usermedia/{uuid}/finish-upload/",
    "user",
    "Завершить свою загрузку с ETag частей.",
    Finish,
)
read("wiki_page", "wiki/page/{id}/", "Содержимое страницы.")
post(
    "deprecate_mod",
    "/api/v1/bot/deprecate-mod/",
    "bot",
    "Пометить пакет устаревшим; готовый bot_jwt с package и user, специальные права.",
)
read("v1_current_user", "/api/v1/current-user/info/", "Профиль v1.", access="user")
metrics = "/api/v1/package-metrics/{namespace}/{name}/"
read("package_metrics", metrics, "Метрики пакета.")
read("version_metrics", metrics + "{version}/", "Метрики версии.")
community = "/c/{community_identifier}"
read(
    "listing_index",
    community + "/api/v1/package-listing-index/",
    "Индекс gzip-частей CDN или 304.",
    "cdn if_modified_since",
)
for prefix, root in [("v1_", ""), ("community_", community)]:
    base = root + "/api/v1/package/"
    read(
        prefix + "packages", base, "Поток JSON-массива, локальное окно пакетов.", "page"
    )
    read(prefix + "package", base + "{uuid4}/", "Пакет по UUID.")
    post(
        prefix + "rate",
        base + "{uuid4}/rate/",
        "basic",
        "Изменить оценку: target_state rated/unrated по реализации v1.",
        Rating,
    )
