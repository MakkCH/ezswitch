"""App plugin discovery and loading."""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Callable
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from types import ModuleType

import ezswitch.core.config as config
from ezswitch.core.provider import Provider

SwitchFunc = Callable[[Provider], None]


@dataclass(frozen=True)
class AppPlugin:
    """Resolved app plugin metadata."""

    name: str
    path: Path
    display_name: str
    description: str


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
            module = load_module(path, f"_ezswitch_meta_{path.stem}")
            apps[path.stem] = AppPlugin(
                name=path.stem,
                path=path,
                display_name=str(getattr(module, "__name__", path.stem)),
                description=str(getattr(module, "__description__", "")),
            )
    return apps


def load_switch(app: AppPlugin) -> SwitchFunc:
    """Load and return an app plugin's ``switch`` function."""

    module = load_module(app.path, f"_ezswitch_app_{app.name}")
    raw_switch = getattr(module, "switch", None)
    if not callable(raw_switch):
        raise AttributeError(f"app plugin must define switch(provider): {app.path}")

    def switch(provider: Provider) -> None:
        raw_switch(provider)

    return switch
