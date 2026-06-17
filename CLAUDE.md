# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**ezswitch** is a terminal UI (TUI) application for switching provider configurations across local developer tools. It lets users manage API providers (base URL, API key, model, etc.) and switch between them with a keystroke. Built with Python 3.11+ using Textual for the TUI.

## Commands

```bash
# Install as a CLI tool
uv tool install .

# Run directly during development
uv run ezswitch

# Run tests
uv run pytest

# Run a single test file
uv run pytest tests/test_provider.py

# Run a single test by name
uv run pytest tests/test_provider.py::test_name
```

## Architecture

The app follows a plugin-per-app pattern. Each "app" (e.g., Claude Code, Codex) has a plugin that knows how to edit that app's config file when a provider is switched.

### Core Data Flow

1. `core/provider.py` — Loads/saves providers from `~/.config/ezswitch/{app}.providers.json`. Each file is a JSON object with top-level `name`, `active`, and `providers` fields. `active` is a provider UUID, and `providers` is a UUID-keyed object whose values have `name`, `base_url`, `api_key`, `model`, `note`, and arbitrary extra fields (all validated via Pydantic).
2. `core/plugins.py` — Discovers app plugins from `src/ezswitch/apps/` (builtins) and `~/.config/ezswitch/apps/` (user overrides). Each plugin module defines an `AppPlugin` subclass with metadata and a `switch(provider)` method.
3. `core/editors.py` — File format abstractions (JSON, YAML, TOML, INI) used by plugins to patch config files (e.g., `~/.claude/settings.json`).
4. `tui/session.py` — Provider-session state and operations: selected app/provider, persistence, switching, deletion, and model sync.
5. `tui/app.py` — The Textual app coordinator. The rendered workspace has app tabs, a providers pane, and an inspector/model pane. The app routes widget events to the provider session and owns screen/toast coordination.
6. `tui/screens.py` — Modal forms for creating/editing providers and confirming deletions.

### Plugin System

User-defined plugins in `~/.config/ezswitch/apps/` override builtins with matching filenames. A plugin module defines an `AppPlugin` subclass; class attributes provide `display_name` and `description`, and the instance receives `name` and `path` during discovery.

### Config Storage

Provider config objects live at `~/.config/ezswitch/{app_name}.providers.json`. App plugins live at `~/.config/ezswitch/apps/{plugin_name}.py`. The `core/config.py` module manages these paths.
