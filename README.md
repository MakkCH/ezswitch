# ezswitch

Lightweight, edit-based provider switching for local developer tools, with a
Textual terminal interface for listing, switching, syncing models, and picking
a provider model directly.

## Install

```sh
uv tool install .
```

This installs the `ezswitch` launcher into uv's tool bin directory, typically
`~/.local/bin`. Make sure that directory is on your `PATH`.

## Usage

```sh
ezswitch
```

The launcher opens the Textual interface directly. There is no command parsing
or legacy CLI mode.

Configuration lives in `~/.config/ezswitch/`.

Provider files are JSON objects named `{app}.providers.json`:

```json
{
  "name": "codex",
  "active": "8b3f6d7e-4c17-4f7c-8f7a-9bb2d83c9a3d",
  "providers": {
    "8b3f6d7e-4c17-4f7c-8f7a-9bb2d83c9a3d": {
      "name": "openrouter",
      "base_url": "https://openrouter.ai/api/v1",
      "api_key": "...",
      "model": "openai/gpt-4.1",
      "model_list": [
        "openai/gpt-4.1",
        "openai/o3"
      ],
      "note": "optional human-readable note"
    }
  }
}
```

The UI has three panes:

- `Apps` on the left
- `Providers` in the middle
- `Models` on the right for the currently selected provider

`Sync` fetches `{base_url}/models` and stores the discovered model ids in
`model_list`. Selecting a model in the right pane writes it back into that
provider's `model` field. `Clear` empties the cached `model_list`. `Switch`
applies the currently selected provider as-is.

App plugins live in the package builtin app directory or in `~/.config/ezswitch/apps/`.
Each plugin defines an `AppPlugin` subclass with `display_name`, `description`, and a `switch(provider)` method.
User apps overwrite builtin apps with the same filename.
