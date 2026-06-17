"""App plugin discovery and loading."""

from __future__ import annotations

import importlib.util
import shutil
import sys
from importlib import resources
from pathlib import Path
from types import ModuleType
from typing import ClassVar

import ezswitch.core.config as config
from ezswitch.core.provider import Provider


class AppPlugin:
    """Base class for app integrations discovered from plugin modules."""

    display_name: ClassVar[str] = ""
    description: ClassVar[str] = ""
    requires_cli: ClassVar[tuple[str, ...]] = ()
    requires_path: ClassVar[tuple[str, ...]] = ()

    def __init__(self, name: str, path: Path) -> None:
        self.name, self.path = name, path

    def switch(self, provider: Provider) -> None:
        """Apply a provider to the target app."""

        raise NotImplementedError

    @property
    def is_install(self) -> bool:
        """Return whether the target app appears to be installed locally."""

        return all(shutil.which(command) for command in self.requires_cli) and all(
            Path(path).expanduser().exists() for path in self.requires_path
        )


def load_module(path: Path, module_name: str) -> ModuleType:
    """Load a Python module from a plugin file path."""

    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load app plugin: {path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def discover_apps() -> dict[str, AppPlugin]:
    """Discover app plugins by name, with user apps overwriting builtin apps."""

    config.initialize()
    apps: dict[str, AppPlugin] = {}
    for directory in (
        Path(str(resources.files("ezswitch.apps"))),
        config.user_apps_dir,
    ):
        if not directory.exists():
            continue
        for path in sorted(directory.glob("*.py")):
            if path.name.startswith("_"):
                continue
            before = set(AppPlugin.__subclasses__())
            load_module(path, f"_ezswitch_meta_{path.stem}")
            plugin_class = next(iter(set(AppPlugin.__subclasses__()) - before))
            apps[path.stem] = plugin_class(path.stem, path)
    return apps
