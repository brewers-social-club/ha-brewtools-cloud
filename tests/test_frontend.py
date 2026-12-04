"""Test registration of the bundled card without making device commands."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.brewtools_cloud.frontend import (
    CARD_MODULE_URL,
    CARD_PATH,
    CARD_URL,
    DATA_FRONTEND,
    FRONTEND_PATH,
    FRONTEND_URL,
    async_setup_frontend,
)


def _hass_stub(*, with_frontend: bool = True):
    return SimpleNamespace(
        data={},
        config=SimpleNamespace(components={"frontend"} if with_frontend else set()),
        http=SimpleNamespace(async_register_static_paths=AsyncMock()),
    )


async def test_registers_only_public_frontend_directory_and_versioned_module():
    hass = _hass_stub()
    with patch("custom_components.brewtools_cloud.frontend.frontend.add_extra_js_url") as add_module:
        await async_setup_frontend(hass)
    paths = hass.http.async_register_static_paths.await_args.args[0]
    assert len(paths) == 1
    assert paths[0].url_path == FRONTEND_URL
    assert paths[0].path == str(FRONTEND_PATH)
    assert paths[0].cache_headers is True
    assert CARD_PATH.name == "brewtools-panel-card.js"
    assert CARD_PATH.parent.name == "frontend"
    assert CARD_URL == "/brewtools_cloud/brewtools-panel-card.js"
    add_module.assert_called_once_with(hass, CARD_MODULE_URL)
    assert set(hass.data) == {DATA_FRONTEND}


async def test_concurrent_setup_registers_once():
    hass = _hass_stub()
    started = asyncio.Event()
    finish = asyncio.Event()

    async def register(paths):
        started.set()
        await finish.wait()

    hass.http.async_register_static_paths.side_effect = register
    with patch("custom_components.brewtools_cloud.frontend.frontend.add_extra_js_url") as add_module:
        first = asyncio.create_task(async_setup_frontend(hass))
        await started.wait()
        second = asyncio.create_task(async_setup_frontend(hass))
        finish.set()
        await asyncio.gather(first, second)
        await async_setup_frontend(hass)
    hass.http.async_register_static_paths.assert_awaited_once()
    add_module.assert_called_once_with(hass, CARD_MODULE_URL)


async def test_headless_setup_defers_until_frontend_is_ready_once():
    hass = _hass_stub(with_frontend=False)
    with patch("custom_components.brewtools_cloud.frontend.async_when_setup") as when_setup, \
         patch("custom_components.brewtools_cloud.frontend.frontend.add_extra_js_url") as add_module:
        await async_setup_frontend(hass)
        await async_setup_frontend(hass)
        when_setup.assert_called_once()
        assert when_setup.call_args.args[:2] == (hass, "frontend")
        hass.http.async_register_static_paths.assert_not_awaited()
        add_module.assert_not_called()
        hass.config.components.add("frontend")
        ready_callback = when_setup.call_args.args[2]
        await ready_callback(hass, "frontend")
        await async_setup_frontend(hass)
    hass.http.async_register_static_paths.assert_awaited_once()
    add_module.assert_called_once()


async def test_registration_retries_after_static_path_failure():
    hass = _hass_stub()
    hass.http.async_register_static_paths.side_effect = [OSError("test failure"), None]
    with patch("custom_components.brewtools_cloud.frontend.frontend.add_extra_js_url") as add_module:
        with pytest.raises(OSError, match="test failure"):
            await async_setup_frontend(hass)
        add_module.assert_not_called()
        await async_setup_frontend(hass)
    assert hass.http.async_register_static_paths.await_count == 2
    add_module.assert_called_once()


async def test_retry_after_module_failure_keeps_existing_static_route():
    hass = _hass_stub()
    with patch(
        "custom_components.brewtools_cloud.frontend.frontend.add_extra_js_url",
        side_effect=[RuntimeError("test failure"), None],
    ) as add_module:
        with pytest.raises(RuntimeError, match="test failure"):
            await async_setup_frontend(hass)
        await async_setup_frontend(hass)
    hass.http.async_register_static_paths.assert_awaited_once()
    assert add_module.call_count == 2
