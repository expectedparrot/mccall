from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .errors import McCallError

STORE_DIRS = ("role", "posts", "panels", "personas", "studies", "results", "reports")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def slug(value: str) -> str:
    result = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not result:
        raise McCallError("invalid_id", "The value does not produce a usable identifier.")
    return result


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def find_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    for candidate in (current, *current.parents):
        if (candidate / "mccall.json").exists():
            return candidate
    raise McCallError("project_not_found", "No McCall project found.", hint="Run `mccall init PATH`.")


class Store:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.base = self.root / ".mccall"

    @classmethod
    def open(cls, start: Path | None = None) -> "Store":
        return cls(find_root(start))

    def initialize(self, name: str) -> None:
        if (self.root / "mccall.json").exists():
            raise McCallError("already_exists", f"A McCall project already exists at {self.root}.")
        self.root.mkdir(parents=True, exist_ok=True)
        for directory in STORE_DIRS:
            (self.base / directory).mkdir(parents=True, exist_ok=True)
        self.write(self.root / "mccall.json", {
            "schema_version": 1,
            "project_id": slug(name),
            "name": name,
            "created_at": now(),
        })

    @staticmethod
    def write(path: Path, value: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")

    @staticmethod
    def read(path: Path) -> Any:
        if not path.exists():
            raise McCallError("not_found", f"Artifact not found: {path}")
        try:
            return json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            raise McCallError("invalid_json", f"Invalid JSON in {path}: {exc}") from exc

    def records(self, kind: str) -> list[dict[str, Any]]:
        return [self.read(path) for path in sorted((self.base / kind).glob("*.json"))]

    def record(self, kind: str, identifier: str) -> dict[str, Any]:
        return self.read(self.base / kind / f"{identifier}.json")

    def add_record(self, kind: str, identifier: str, value: dict[str, Any]) -> Path:
        path = self.base / kind / f"{identifier}.json"
        if path.exists():
            raise McCallError("already_exists", f"{kind.rstrip('s').title()} `{identifier}` already exists.")
        self.write(path, value)
        return path
