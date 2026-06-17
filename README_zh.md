# ezswitch

`ezswitch` 是一个终端 UI，用来切换本机 AI 开发工具的 provider 配置。你可以把
DeepSeek、OpenRouter、团队网关、本地模型服务等配置成 provider，然后用同一个界面
切换给 Codex、Claude Code 或自定义工具使用。

![ezswitch TUI 截图](docs/ezswitch.png)

## 它解决什么

`ezswitch` 把 provider 配置保存在 `~/.config/ezswitch/`，在 Textual 界面里管理、
同步模型、选择模型，并由 app plugin 把当前 provider 写入目标工具自己的配置文件。

内置插件：

- `codex` 写入 `~/.codex/config.toml` 和 `~/.codex/auth.json`。
- `claude` 写入 `~/.claude/settings.json`。

如果目标工具看起来没有安装，`Switch` 按钮会被禁用，并显示 toast 提示。插件通过
`requires_cli` 和 `requires_path` 声明安装检查条件。

## 安装

```sh
uv tool install .
```

这会把 `ezswitch` 安装到 uv 的 tool bin 目录，通常是 `~/.local/bin`。请确认它在
你的 `PATH` 里。

开发时可以直接运行：

```sh
uv run ezswitch
uv run pytest
```

## 初次运行

```sh
ezswitch
```

启动时会自动创建：

```text
~/.config/ezswitch/
~/.config/ezswitch/apps/
~/.config/ezswitch/codex.providers.json
~/.config/ezswitch/claude.providers.json
```

已有 provider 文件不会被初始化流程覆盖。

## Provider 配置

Provider 文件命名为 `{app}.providers.json`。

```json
{
  "name": "codex",
  "active": "8b3f6d7e-4c17-4f7c-8f7a-9bb2d83c9a3d",
  "providers": {
    "8b3f6d7e-4c17-4f7c-8f7a-9bb2d83c9a3d": {
      "name": "openrouter",
      "base_url": "https://openrouter.ai/api/",
      "api_key": "...",
      "model": "anthropic/claude-sonnet-4.5",
      "model_list": [
        "anthropic/claude-sonnet-4.5",
        "openai/gpt-5"
      ],
      "note": "shared fallback provider"
    }
  }
}
```

`Sync` 会尝试 OpenAI 兼容的 models endpoint，并读取 `data[*].id` 写入
`model_list`。例如 `https://openrouter.ai/api/` 会依次尝试：

```text
https://openrouter.ai/v1/models
https://openrouter.ai/api/v1/models
```

在模型列表里选择模型会写回 provider 的 `model` 字段。`Clear` 会清空缓存的模型列表。

## 自定义 App Plugin

用户插件放在 `~/.config/ezswitch/apps/{name}.py`。同名用户插件会覆盖内置插件。

```python
from ezswitch.core.plugins import AppPlugin
from ezswitch.core.editors import JsonEditor


class MyTool(AppPlugin):
    display_name = "My Tool"
    description = "Patch My Tool provider settings"
    requires_cli = ("my-tool",)
    requires_path = ("~/.my-tool",)

    def switch(self, provider):
        config = JsonEditor("~/.my-tool/settings.json")
        config.update("base_url", provider.base_url)
        config.update("api_key", provider.api_key)
        config.update("model", provider.model)
```

如果 `requires_cli` 或 `requires_path` 不满足，插件仍会显示，但不能执行切换。

## 截图

README 使用的图片位于 `docs/ezswitch.png`。当 TUI 布局变化时，使用干净的临时配置
重新生成并替换它即可。
