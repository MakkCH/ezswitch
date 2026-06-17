"""Configuration paths for ezswitch."""

from __future__ import annotations

import os
import json
from collections.abc import Iterable
from pathlib import Path


ENV_CONFIG_HOME = "EZSWITCH_CONFIG_HOME"
config_home = Path(os.environ.get(ENV_CONFIG_HOME, "~/.config/ezswitch")).expanduser()
user_apps_dir = config_home / "apps"


def initialize(app_names: Iterable[str] = ()) -> None:
    """Create the config directory structure and missing provider files."""

    config_home.mkdir(parents=True, exist_ok=True)
    user_apps_dir.mkdir(parents=True, exist_ok=True)
    for app_name in app_names:
        path = config_home / f"{app_name}.providers.json"
        if path.exists():
            continue
        path.write_text(
            json.dumps(
                {"name": app_name, "active": None, "providers": {}},
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
