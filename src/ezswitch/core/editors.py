"""Config file editors used by app plugins."""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from collections.abc import MutableMapping
from pathlib import Path
from typing import Any

import tomlkit
from ruamel.yaml import YAML


class Editor(ABC):
    """Base class for selector-based config file editors."""

    def __init__(self, path: str | Path) -> None:
        """Create an editor for a filesystem path."""

        self.path = Path(path).expanduser()

    @abstractmethod
    def read(self) -> MutableMapping[str, Any]:
        """Read the document, returning an empty mapping if missing."""

    @abstractmethod
    def write(self, data: MutableMapping[str, Any]) -> None:
        """Write a document to the filesystem."""

    def make_mapping(self) -> MutableMapping[str, Any]:
        """Create a nested mapping for missing selector parents."""

        return {}

    def parse(self, selector: str) -> tuple[str, ...]:
        """Parse a dotted selector string."""

        parts = tuple(part for part in selector.strip(".").split(".") if part)
        if not parts:
            raise ValueError("selector cannot be empty")
        return parts

    def get(self, selector: str) -> Any:
        """Return the value at a dotted selector."""

        data: Any = self.read()
        for part in self.parse(selector):
            if not isinstance(data, MutableMapping) or part not in data:
                return None
            data = data[part]
        return data

    def set(self, selector: str, value: Any) -> bool:
        """Set the value at a dotted selector and persist the file."""

        data = self.read()
        current: Any = data
        parts = self.parse(selector)

        for part in parts[:-1]:
            child = current.get(part)
            if not isinstance(child, MutableMapping):
                child = self.make_mapping()
                current[part] = child
            current = child

        current[parts[-1]] = value
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.write(data)
        return True

    def update(self, selector: str, value: Any) -> bool:
        """Set ``value`` only when it is not ``None``."""

        if value is None:
            return True
        return self.set(selector, value)


class JsonEditor(Editor):
    """Editor for JSON files using the standard library parser and writer."""

    def read(self) -> MutableMapping[str, Any]:
        """Read a JSON object, returning an empty object for missing files."""

        if not self.path.exists():
            return {}
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(data, MutableMapping):
            raise ValueError(f"JSON config must be an object: {self.path}")
        return data

    def write(self, data: MutableMapping[str, Any]) -> None:
        """Write a JSON object with stable indentation."""

        self.path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )


class YamlEditor(Editor):
    """Round-trip editor for YAML files using ruamel.yaml."""

    def __init__(self, path: str | Path) -> None:
        """Create a YAML editor."""

        super().__init__(path)
        self.yaml = YAML(typ="rt")
        self.yaml.preserve_quotes = True

    def read(self) -> MutableMapping[str, Any]:
        """Read a YAML mapping, returning an empty mapping for missing files."""

        if not self.path.exists():
            return {}
        data = self.yaml.load(self.path.read_text(encoding="utf-8")) or {}
        if not isinstance(data, MutableMapping):
            raise ValueError(f"YAML config must be a mapping: {self.path}")
        return data

    def write(self, data: MutableMapping[str, Any]) -> None:
        """Write a YAML mapping while preserving comments and quotes."""

        with self.path.open("w", encoding="utf-8") as file:
            self.yaml.dump(data, file)


class TomlEditor(Editor):
    """Round-trip editor for TOML files using tomlkit."""

    def make_mapping(self) -> MutableMapping[str, Any]:
        """Create a TOML table for missing selector parents."""

        return tomlkit.table()

    def read(self) -> MutableMapping[str, Any]:
        """Read a TOML document, returning an empty document for missing files."""

        if not self.path.exists():
            return tomlkit.document()
        return tomlkit.parse(self.path.read_text(encoding="utf-8"))

    def write(self, data: MutableMapping[str, Any]) -> None:
        """Write a TOML document while preserving existing formatting."""

        self.path.write_text(tomlkit.dumps(data), encoding="utf-8")


def json_editor(path: str | Path) -> JsonEditor:
    """Return a JSON editor for ``path``."""

    return JsonEditor(path)


def yaml_editor(path: str | Path) -> YamlEditor:
    """Return a YAML editor for ``path``."""

    return YamlEditor(path)


def toml_editor(path: str | Path) -> TomlEditor:
    """Return a TOML editor for ``path``."""

    return TomlEditor(path)
