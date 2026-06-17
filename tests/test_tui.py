"""Textual app tests."""

from __future__ import annotations

import asyncio
import json

import ezswitch.core.config as config
from ezswitch.core.provider import Provider
import ezswitch.tui.app as tui_app
from ezswitch.tui.app import EzSwitchApp, main
from ezswitch.tui.formatting import provider_row
from ezswitch.tui.screens import (
    DeleteConfirmScreen,
    ProviderFormResult,
    ProviderFormScreen,
)
from textual.widget import Widget
from textual.widgets import Header, Input, ListView, Static, Tab, Tabs, TextArea

FAST_ID = "11111111-1111-4111-8111-111111111111"
SLOW_ID = "22222222-2222-4222-8222-222222222222"


def app_plugin_source(
    class_name: str = "Demo",
    *,
    display_name: str = "Demo",
    body: str = "pass",
) -> str:
    return (
        "from ezswitch.core.plugins import AppPlugin\n\n"
        f"class {class_name}(AppPlugin):\n"
        f"    display_name = {display_name!r}\n\n"
        "    def switch(self, provider):\n"
        f"        {body}\n"
    )


def test_entrypoint_runs_textual_app(monkeypatch) -> None:
    """The installed command enters the Textual app instead of parsing CLI args."""

    called = []

    monkeypatch.setattr(
        EzSwitchApp, "run", lambda self: called.append(type(self).__name__)
    )

    assert main() == 0
    assert called == ["EzSwitchApp"]


def test_textual_app_switches_selected_provider(monkeypatch, tmp_path) -> None:
    """Main app can switch the selected provider."""

    config_home = tmp_path / "config"
    user_apps = config_home / "apps"
    output = tmp_path / "called.txt"
    user_apps.mkdir(parents=True)
    (user_apps / "demo.py").write_text(
        "from pathlib import Path\n"
        + app_plugin_source(
            body=(
                f"Path({str(output)!r}).write_text("
                "f'{provider.name}|{provider.model}', encoding='utf-8')"
            )
        ),
        encoding="utf-8",
    )
    (config_home / "demo.providers.json").write_text(
        json.dumps(
            {
                "name": "demo",
                "active": None,
                "providers": {
                    FAST_ID: {
                        "name": "fast",
                        "base_url": "https://example.com",
                        "api_key": "key",
                        "model_list": ["gpt-4.1", "o3"],
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "config_home", config_home)
    monkeypatch.setattr(config, "user_apps_dir", user_apps)

    async def run_app() -> bool:
        app = EzSwitchApp()
        async with app.run_test() as pilot:
            await app.choose_app("demo")
            await app.choose_provider(FAST_ID)
            await app.choose_model("o3")
            await pilot.pause()
            await app.apply_session_change(app.session.switch_provider())
            return app.session.active_provider_id == FAST_ID

    assert asyncio.run(run_app()) is True
    data = json.loads((config_home / "demo.providers.json").read_text())
    assert output.read_text(encoding="utf-8") == "fast|o3"
    assert data["active"] == FAST_ID
    assert data["providers"][FAST_ID]["model"] == "o3"


def test_textual_app_create_edit_delete_provider(monkeypatch, tmp_path) -> None:
    """Main app persists provider CRUD operations."""

    config_home = tmp_path / "config"
    user_apps = config_home / "apps"
    user_apps.mkdir(parents=True)
    (user_apps / "demo.py").write_text(app_plugin_source(), encoding="utf-8")
    monkeypatch.setattr(config, "config_home", config_home)
    monkeypatch.setattr(config, "user_apps_dir", user_apps)

    async def run_app() -> None:
        app = EzSwitchApp()
        async with app.run_test() as pilot:
            await app.choose_app("demo")
            await app.apply_session_change(
                app.session.save_provider(
                    Provider(
                        name="fast", base_url="https://fast.example", api_key="key"
                    )
                )
            )
            provider_id = app.session.selected_provider_id
            await pilot.pause()
            app.session.editing_provider_id = provider_id
            await app.apply_session_change(
                app.session.save_provider(
                    Provider(
                        name="fast",
                        base_url="https://new.example",
                        api_key="key",
                        note="updated",
                    )
                )
            )
            await pilot.pause()
            await app.delete_selected_provider(True)
            await pilot.pause()

    asyncio.run(run_app())
    assert json.loads((config_home / "demo.providers.json").read_text()) == {
        "name": "demo",
        "active": None,
        "providers": {},
    }


def test_textual_delete_confirm_returns_to_provider_list(monkeypatch, tmp_path) -> None:
    """Delete confirmation closes back to the main list with the next provider selected."""

    config_home = tmp_path / "config"
    user_apps = config_home / "apps"
    user_apps.mkdir(parents=True)
    (user_apps / "demo.py").write_text(app_plugin_source(), encoding="utf-8")
    (config_home / "demo.providers.json").write_text(
        json.dumps(
            {
                "name": "demo",
                "active": FAST_ID,
                "providers": {
                    FAST_ID: {
                        "name": "alpha",
                        "base_url": "https://alpha.example",
                        "api_key": "alpha-key",
                    },
                    SLOW_ID: {
                        "name": "zeta",
                        "base_url": "https://zeta.example",
                        "api_key": "zeta-key",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "config_home", config_home)
    monkeypatch.setattr(config, "user_apps_dir", user_apps)

    async def run_app() -> None:
        app = EzSwitchApp()
        async with app.run_test() as pilot:
            await app.choose_app("demo")
            await app.choose_provider(FAST_ID)
            app.open_delete_confirm()
            await pilot.pause()

            assert isinstance(app.screen, DeleteConfirmScreen)

            app.screen.dismiss(True)
            await pilot.pause()

            providers_list = app.query_one("#providers-list", ListView)
            details = app.query_one("#details", Static)

            assert len(app.screen_stack) == 1
            assert app.focused is providers_list
            assert app.session.selected_provider_id == SLOW_ID
            assert providers_list.highlighted_child is not None
            assert providers_list.highlighted_child.name == SLOW_ID
            assert "zeta" in str(details.visual)
            assert app.session.active_provider_id is None

    asyncio.run(run_app())


def test_textual_delete_last_provider_shows_empty_state(monkeypatch, tmp_path) -> None:
    """Deleting the final provider leaves the main view in an empty state."""

    config_home = tmp_path / "config"
    user_apps = config_home / "apps"
    user_apps.mkdir(parents=True)
    (user_apps / "demo.py").write_text(app_plugin_source(), encoding="utf-8")
    monkeypatch.setattr(config, "config_home", config_home)
    monkeypatch.setattr(config, "user_apps_dir", user_apps)

    async def run_app() -> None:
        app = EzSwitchApp()
        async with app.run_test() as pilot:
            await app.choose_app("demo")
            await app.apply_session_change(
                app.session.save_provider(
                    Provider(
                        name="solo", base_url="https://solo.example", api_key="key"
                    )
                )
            )
            await pilot.pause()

            app.open_delete_confirm()
            await pilot.pause()
            assert isinstance(app.screen, DeleteConfirmScreen)

            app.screen.dismiss(True)
            await pilot.pause()

            providers_list = app.query_one("#providers-list", ListView)
            details = app.query_one("#details", Static)

            assert len(app.screen_stack) == 1
            assert app.focused is providers_list
            assert app.session.selected_provider_id is None
            assert providers_list.highlighted_child is None
            assert (
                str(details.visual)
                == "Select a provider to inspect its endpoint, key, model, and note."
            )

    asyncio.run(run_app())


def test_textual_edit_delete_opens_confirmation(monkeypatch, tmp_path) -> None:
    """The edit form hides delete behind the existing confirmation flow."""

    config_home = tmp_path / "config"
    user_apps = config_home / "apps"
    user_apps.mkdir(parents=True)
    (user_apps / "demo.py").write_text(app_plugin_source(), encoding="utf-8")
    monkeypatch.setattr(config, "config_home", config_home)
    monkeypatch.setattr(config, "user_apps_dir", user_apps)

    async def run_app() -> None:
        app = EzSwitchApp()
        async with app.run_test() as pilot:
            await app.choose_app("demo")
            await app.apply_session_change(
                app.session.save_provider(
                    Provider(
                        name="solo", base_url="https://solo.example", api_key="key"
                    )
                )
            )
            await pilot.pause()

            app.session.editing_provider_id = app.session.selected_provider_id
            await app.handle_provider_form(ProviderFormResult(delete=True))
            await pilot.pause()

            assert isinstance(app.screen, DeleteConfirmScreen)
            assert app.session.editing_provider_id is None

    asyncio.run(run_app())


def test_textual_main_controls_show_delete_and_hide_refresh() -> None:
    """The main view exposes delete again while refresh stays removed."""

    async def run_app() -> None:
        app = EzSwitchApp()
        async with app.run_test():
            assert list(app.query(Header)) == []
            assert list(app.query("#refresh")) == []
            assert list(app.query("#delete")) != []
            assert list(app.query("#create-provider")) != []
            assert list(app.query("#create")) == []
            assert {binding[0] for binding in app.BINDINGS} == {"q"}

    asyncio.run(run_app())


def test_textual_apps_render_as_tabs(monkeypatch, tmp_path) -> None:
    """App selection is exposed through Tabs instead of a dedicated app list."""

    config_home = tmp_path / "config"
    user_apps = config_home / "apps"
    user_apps.mkdir(parents=True)
    (user_apps / "alpha.py").write_text(
        app_plugin_source("Alpha", display_name="Alpha Meta"),
        encoding="utf-8",
    )
    (user_apps / "beta.py").write_text(
        app_plugin_source("Beta", display_name="Beta Meta"),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "config_home", config_home)
    monkeypatch.setattr(config, "user_apps_dir", user_apps)

    async def run_app() -> None:
        app = EzSwitchApp()
        async with app.run_test() as pilot:
            await app.reload_apps()
            await pilot.pause()

            tabs = app.query_one("#app-tabs", Tabs)

            assert tabs.active == "alpha"
            alpha_tab = tabs.get_tab("alpha")
            beta_tab = tabs.get_tab("beta")
            assert isinstance(alpha_tab, Tab)
            assert isinstance(beta_tab, Tab)
            assert alpha_tab.label.plain == "Alpha Meta"
            assert beta_tab.label.plain == "Beta Meta"

            tabs.active = "beta"
            await pilot.pause()
            assert app.session.selected_app_name == "beta"

    asyncio.run(run_app())


def test_textual_switch_button_disabled_for_missing_app(monkeypatch, tmp_path) -> None:
    """Switching is blocked when a plugin declares unmet install requirements."""

    config_home = tmp_path / "config"
    user_apps = config_home / "apps"
    user_apps.mkdir(parents=True)
    (user_apps / "demo.py").write_text(
        "from ezswitch.core.plugins import AppPlugin\n\n"
        "class Demo(AppPlugin):\n"
        "    display_name = 'Demo'\n"
        "    requires_cli = ('missing-ezswitch-test-cli',)\n\n"
        "    def switch(self, provider):\n"
        "        raise AssertionError('switch should be blocked')\n",
        encoding="utf-8",
    )
    (config_home / "demo.providers.json").write_text(
        json.dumps(
            {
                "name": "demo",
                "active": None,
                "providers": {
                    FAST_ID: {
                        "name": "fast",
                        "base_url": "https://example.com",
                        "api_key": "key",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "config_home", config_home)
    monkeypatch.setattr(config, "user_apps_dir", user_apps)

    async def run_app() -> None:
        app = EzSwitchApp()
        statuses = []
        app.set_status = statuses.append
        async with app.run_test(notifications=True) as pilot:
            await app.choose_app("demo")
            await pilot.pause()

            assert app.query_one("#switch").disabled is True

            await app.apply_session_change(app.session.switch_provider())
            await pilot.pause()

            assert app.session.active_provider_id is None
            assert statuses[-1] == "Install Demo before switching."

    asyncio.run(run_app())


def test_textual_sync_and_clear_provider_models(monkeypatch, tmp_path) -> None:
    """Sync and clear update the selected provider's model list and model pane."""

    config_home = tmp_path / "config"
    user_apps = config_home / "apps"
    user_apps.mkdir(parents=True)
    (user_apps / "demo.py").write_text(app_plugin_source(), encoding="utf-8")
    monkeypatch.setattr(config, "config_home", config_home)
    monkeypatch.setattr(config, "user_apps_dir", user_apps)
    monkeypatch.setattr(
        tui_app,
        "fetch_provider_models",
        lambda _provider: ("gpt-4.1", "o3", "gpt-4.1-mini"),
    )

    async def run_app() -> None:
        app = EzSwitchApp()
        async with app.run_test() as pilot:
            await app.choose_app("demo")
            await app.apply_session_change(
                app.session.save_provider(
                    Provider(
                        name="fast", base_url="https://fast.example", api_key="key"
                    )
                )
            )
            await app.sync_models()
            await pilot.pause()

            models_list = app.query_one("#models-list", ListView)
            details = app.query_one("#details", Static)

            assert models_list.highlighted_child is None
            assert "Model" in str(details.visual)

            await app.choose_model("o3")
            await pilot.pause()
            assert app.session.selected_provider() is not None
            assert app.session.selected_provider().model == "o3"
            assert models_list.highlighted_child is not None
            assert models_list.highlighted_child.name == "o3"

            await app.clear_models()
            await pilot.pause()

            assert app.session.selected_provider() is not None
            assert app.session.selected_provider().model == "o3"
            assert models_list.highlighted_child is None

    asyncio.run(run_app())

    data = json.loads((config_home / "demo.providers.json").read_text())
    provider_data = next(iter(data["providers"].values()))
    assert provider_data["name"] == "fast"
    assert provider_data["model_list"] == []
    assert provider_data["model"] == "o3"


def test_textual_model_pane_tracks_provider_model(monkeypatch, tmp_path) -> None:
    """The model pane restores the provider model when it exists in model_list."""

    config_home = tmp_path / "config"
    user_apps = config_home / "apps"
    user_apps.mkdir(parents=True)
    (user_apps / "demo.py").write_text(app_plugin_source(), encoding="utf-8")
    (config_home / "demo.providers.json").write_text(
        json.dumps(
            {
                "name": "demo",
                "active": FAST_ID,
                "providers": {
                    FAST_ID: {
                        "name": "alpha",
                        "base_url": "https://alpha.example",
                        "api_key": "alpha-key",
                        "model": "o3",
                        "model_list": ["gpt-4.1", "o3"],
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "config_home", config_home)
    monkeypatch.setattr(config, "user_apps_dir", user_apps)

    async def run_app() -> None:
        app = EzSwitchApp()
        async with app.run_test() as pilot:
            await app.choose_app("demo")
            await pilot.pause()

            models_list = app.query_one("#models-list", ListView)
            details = app.query_one("#details", Static)

            assert models_list.highlighted_child is not None
            assert models_list.highlighted_child.name == "o3"
            assert "Model" in str(details.visual)
            assert "o3" in str(details.visual)

    asyncio.run(run_app())


def test_selection_refresh_does_not_animate_content_sideways(
    monkeypatch, tmp_path
) -> None:
    """Provider selection refreshes should not slide content horizontally."""

    config_home = tmp_path / "config"
    user_apps = config_home / "apps"
    user_apps.mkdir(parents=True)
    (user_apps / "demo.py").write_text(app_plugin_source(), encoding="utf-8")
    (config_home / "demo.providers.json").write_text(
        json.dumps(
            {
                "name": "demo",
                "active": FAST_ID,
                "providers": {
                    FAST_ID: {
                        "name": "alpha",
                        "base_url": "https://alpha.example",
                        "api_key": "alpha-key",
                    },
                    SLOW_ID: {
                        "name": "zeta",
                        "base_url": "https://zeta.example",
                        "api_key": "zeta-key",
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "config_home", config_home)
    monkeypatch.setattr(config, "user_apps_dir", user_apps)

    horizontal_animations: list[str | None] = []
    original_animate = Widget.animate

    def record_animation(self, attribute, *args, **kwargs):
        if attribute == "offset":
            horizontal_animations.append(self.id)
            return None
        return original_animate(self, attribute, *args, **kwargs)

    monkeypatch.setattr(Widget, "animate", record_animation)

    async def run_app() -> None:
        app = EzSwitchApp()
        async with app.run_test() as pilot:
            await app.choose_app("demo")
            await app.choose_provider(SLOW_ID)
            await app.choose_provider(FAST_ID)
            await pilot.pause()

    asyncio.run(run_app())

    assert horizontal_animations == []


def test_toasts_render_in_top_right_with_more_room() -> None:
    """App toast styling keeps notifications out of the busy lower edge."""

    async def run_app() -> None:
        app = EzSwitchApp()
        async with app.run_test(notifications=True) as pilot:
            app.set_status("hello toast")
            await pilot.pause()

            rack = app.query_one("ToastRack")
            toast = app.query_one("Toast")

            assert rack.styles.dock == "top"
            assert rack.styles.align_horizontal == "right"
            assert rack.styles.align_vertical == "top"
            assert rack.styles.margin.top == 1
            assert rack.styles.margin.right == 2
            assert str(toast.styles.width) == "72"
            assert str(toast.styles.max_width) == "70w"

    asyncio.run(run_app())


def test_status_toast_animates_new_notifications(monkeypatch) -> None:
    """New toasts receive a compact slide-in animation after Textual mounts them."""

    animations: list[tuple[str | None, str]] = []
    original_animate = Widget.animate

    def record_animation(self, attribute, *args, **kwargs):
        animations.append((self.id, attribute))
        return original_animate(self, attribute, *args, **kwargs)

    monkeypatch.setattr(Widget, "animate", record_animation)

    async def run_app() -> None:
        app = EzSwitchApp()
        async with app.run_test(notifications=True) as pilot:
            app.set_status("animated toast")
            await pilot.pause(0.08)

            assert len(app.animated_toast_ids) == 1

    asyncio.run(run_app())

    assert (None, "offset") in animations


def test_textual_form_strips_fields_and_preserves_blank_api_key(
    monkeypatch, tmp_path
) -> None:
    """Edit form strips text fields and keeps the old API key when left blank."""

    monkeypatch.setattr(config, "config_home", tmp_path / "config")
    monkeypatch.setattr(config, "user_apps_dir", tmp_path / "config" / "apps")
    existing = Provider(
        name="fast",
        base_url="https://old.example",
        api_key="old-key",
        model="old-model",
        note="old note",
    )

    async def run_form() -> Provider:
        app = EzSwitchApp()
        screen = ProviderFormScreen("Edit provider", existing)
        async with app.run_test():
            await app.push_screen(screen)
            screen.query_one("#name", Input).value = " fast "
            screen.query_one("#base_url", Input).value = " https://new.example "
            screen.query_one("#api_key", Input).value = "   "
            screen.query_one("#model", Input).value = "  new-model  "
            screen.query_one("#note", TextArea).text = "  updated  "
            return screen.provider()

    provider = asyncio.run(run_form())

    assert provider.name == "fast"
    assert provider.base_url == "https://new.example"
    assert provider.api_key == "old-key"
    assert provider.model == "new-model"
    assert provider.note == "updated"


def test_textual_form_preserves_model_cache_and_advanced_fields(
    monkeypatch, tmp_path
) -> None:
    """Edit form keeps synced models and explicit model-sync config."""

    monkeypatch.setattr(config, "config_home", tmp_path / "config")
    monkeypatch.setattr(config, "user_apps_dir", tmp_path / "config" / "apps")
    existing = Provider(
        name="deepseek",
        base_url="https://api.deepseek.com",
        models_url="https://api.deepseek.com/v1/models",
        api_key="old-key",
        model="deepseek-chat",
        model_list=("deepseek-chat", "deepseek-reasoner"),
    )

    async def run_form() -> Provider:
        app = EzSwitchApp()
        screen = ProviderFormScreen("Edit provider", existing)
        async with app.run_test():
            await app.push_screen(screen)
            screen.query_one("#name", Input).value = "deepseek"
            screen.query_one("#base_url", Input).value = "https://api.deepseek.com"
            screen.query_one("#api_key", Input).value = ""
            return screen.provider()

    provider = asyncio.run(run_form())

    assert provider.models_url == "https://api.deepseek.com/v1/models"
    assert provider.model_list == ("deepseek-chat", "deepseek-reasoner")


def test_provider_display_order_and_row_text() -> None:
    """Provider list order and picker text stay consistent."""

    providers = {
        SLOW_ID: Provider(name="zeta", base_url="https://z.example", api_key="key"),
        FAST_ID: Provider(
            name="alpha",
            base_url="https://a.example",
            api_key="key",
            model="a-model",
            note="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
        ),
    }

    ordered = sorted(providers.values(), key=lambda provider: provider.name.lower())

    assert [provider.name for provider in ordered] == ["alpha", "zeta"]
    assert provider_row(ordered[0]) == (
        "[bold $foreground]alpha[/] [bold $text-warning on $warning-muted] a-model [/]\n"
        "[dim $text-muted]abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ[/]"
    )
    assert provider_row(ordered[1]) == "[bold $foreground]zeta[/]"
