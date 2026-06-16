"""Configuration paths for ezswitch."""

from __future__ import annotations

import os
from pathlib import Path


ENV_CONFIG_HOME = "EZSWITCH_CONFIG_HOME"
config_home = Path(os.environ.get(ENV_CONFIG_HOME, "~/.config/ezswitch")).expanduser()
user_apps_dir = config_home / "apps"
