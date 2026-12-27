"""Local consent and credentials. MCP cannot choose a pathname or set credentials."""

import base64
import hashlib
import json
import os
import re
import stat
import time
from pathlib import Path
from uuid import UUID, uuid4


class Denied(Exception):
    pass


def private_read(path, limit):
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb"
    ) as f:
        info = os.fstat(f.fileno())
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
            or info.st_nlink != 1
        ):
            raise Denied("Expected private owner-only regular file")
        data = f.read(limit + 1)
        if len(data) > limit:
            raise Denied("Local file exceeds size limit")
        return data


class Local:
    def __init__(self, root=None):
        self.root = root
        self.config = {}
        self.enabled = set()
        self.session = None
        self.profile = None
        if root is not None:
            if not root.is_absolute() or not hasattr(os, "O_NOFOLLOW"):
                raise Denied("Private mode requires an absolute POSIX directory")
            info = root.lstat()
            if (
                not stat.S_ISDIR(info.st_mode)
                or info.st_uid != os.getuid()
                or info.st_mode & 0o077
            ):
                raise Denied(
                    "Private directory must belong to this user and have mode 0700"
                )
            self.config = json.loads(private_read(root / "settings.json", 1024 * 1024))
            enabled = self.config.get("enabled", [])
            if not isinstance(enabled, list):
                raise Denied("Expected enabled list")
            self.enabled = set(enabled)
            self.session = self.config.get("session")
            self.profile = self.config.get("profile_key")

    @classmethod
    def load(cls):
        directory = os.getenv("THUNDERSTORE_PRIVATE_DIR")
        try:
            return cls(Path(directory) if directory else None)
        except (Denied, TypeError, AttributeError, ValueError, OSError):
            raise Denied(
                "Invalid local Thunderstore configuration or permissions"
            ) from None

    def need(self, key):
        value = self.config.get(key)
        if not isinstance(value, str) or not value:
            raise Denied("Missing local credential: " + key)
        return value

    def auth(self, access):
        if access in ("public", "local", "overwolf", "bot"):
            return {}
        if access == "oauth":
            value = "TS-Secret " + self.need("oauth_secret")
        elif access == "basic":
            raw = self.need("username") + ":" + self.need("password")
            value = "Basic " + base64.b64encode(raw.encode()).decode()
        elif self.session:
            value = "Session " + self.session
        elif access == "session":
            raise Denied("No local session")
        else:
            value = "Bearer " + self.need("token")
        return {"Authorization": value}

    def attachment(self, alias):
        name = self.config.get("files", {}).get(alias)
        if (
            not isinstance(name, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*", name)
            or name in ("settings.json", "approval.json", "profile.key", "upload.json")
        ):
            raise Denied("Unknown file alias")
        return name, private_read(self.root / name, 64 * 1024 * 1024)

    def approve(self, route, args, attachment):
        if route.method == "GET":
            return
        # Rename first: two servers sharing this directory cannot both consume a grant.
        grant = self.root / "approval.json"
        claimed = self.root / (".claimed-" + uuid4().hex)
        try:
            grant.rename(claimed)
        except FileNotFoundError:
            raise Denied("Local one-use approval.json required") from None
        try:
            payload = json.loads(private_read(claimed, 1024 * 1024))
            expected = {"tool": route.name, "arguments": args}
            if attachment:
                expected["sha256"] = hashlib.sha256(attachment[1]).hexdigest()
            expires = payload.pop("expires_at", 0)
            if not time.time() < expires <= time.time() + 600 or json.dumps(
                payload, sort_keys=True
            ) != json.dumps(expected, sort_keys=True):
                raise Denied("Local approval expired or does not match request")
        finally:
            claimed.unlink()

    def store(self, name, data):
        with os.fdopen(
            os.open(self.root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
        ) as f:
            f.write(data)

    def profile_id(self):
        if not self.profile:
            raise Denied("No local profile_key")
        return str(UUID(self.profile))

    def clean(self, data, auth):
        secrets = [
            v for k, v in self.config.items() if isinstance(v, str) and k != "username"
        ]
        secrets.extend(
            [
                self.session,
                self.profile,
                auth.get("Authorization", "").partition(" ")[2],
            ]
        )

        def scrub(value):
            if isinstance(value, dict):
                return {
                    scrub(k): scrub(v)
                    for k, v in value.items()
                    if not re.search(
                        r"password|secret|token|session|cookie|jwt|authorization|upload_urls|signature|api_key|email",
                        k,
                        re.IGNORECASE,
                    )
                }
            if isinstance(value, list):
                return [scrub(v) for v in value]
            if isinstance(value, str):
                if re.search(
                    r"https?://\S+\?|\b(?:Bearer|Basic|Session|TS-Secret)\s+\S+",
                    value,
                    re.IGNORECASE,
                ):
                    return "[redacted]"
                for secret in secrets:
                    if secret:
                        value = value.replace(secret, "[redacted]")
            return value

        return scrub(data)
