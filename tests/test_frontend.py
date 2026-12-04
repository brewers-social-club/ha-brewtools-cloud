"""Exercise the card with Home Assistant's actual resource collection and HTTP code."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp.test_utils import TestClient, TestServer
from homeassistant.components.http import HomeAssistantHTTP
from homeassistant.components.http.cors import setup_cors
from homeassistant.components.lovelace import LovelaceData
from homeassistant.components.lovelace.const import LOVELACE_DATA, MODE_STORAGE, MODE_YAML
from homeassistant.components.lovelace.dashboard import LovelaceStorage
from homeassistant.components.lovelace.resources import (
    ResourceStorageCollection,
    ResourceYAMLCollection,
)
from homeassistant.const import EVENT_COMPONENT_LOADED
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_when_setup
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


@pytest.fixture
async def frontend_hass(tmp_path):
    """Use real HA storage without starting unrelated integrations or the cloud client."""
    hass = HomeAssistant(str(tmp_path))
    dashboard = LovelaceStorage(hass, None)
    hass.data[LOVELACE_DATA] = LovelaceData(
        resource_mode=MODE_STORAGE,
        dashboards={None: dashboard},
        resources=ResourceStorageCollection(hass, dashboard),
        yaml_dashboards={},
    )
    hass.config.components.update({"frontend", "http", "lovelace"})
    hass.http = SimpleNamespace(async_register_static_paths=AsyncMock())
    try:
        yield hass
    finally:
        await hass.async_stop(force=True)


async def test_registers_versioned_lovelace_module_after_loading_storage(frontend_hass):
    hass = frontend_hass
    resources = hass.data[LOVELACE_DATA].resources
    assert resources.loaded is False
    await async_setup_frontend(hass)
    assert resources.loaded is True
    assert len(resources.async_items()) == 1
    item = resources.async_items()[0]
    assert item["url"] == CARD_MODULE_URL
    assert item["type"] == "module"
    assert item["id"]
    paths = hass.http.async_register_static_paths.await_args.args[0]
    assert len(paths) == 1
    assert paths[0].url_path == FRONTEND_URL
    assert paths[0].path == str(FRONTEND_PATH)
    assert paths[0].cache_headers is True
    assert CARD_PATH.name == "brewtools-panel-card.js"
    assert CARD_PATH.parent.name == "frontend"
    assert CARD_URL == "/brewtools_cloud/brewtools-panel-card.js"


async def test_updates_only_own_resource_and_preserves_dashboards(frontend_hass):
    hass = frontend_hass
    lovelace = hass.data[LOVELACE_DATA]
    resources = lovelace.resources
    dashboard_config = {"title": "Existing dashboard", "views": [{"cards": []}]}
    await lovelace.dashboards[None].async_save(deepcopy(dashboard_config))
    dashboard_store = Path(hass.config.path(".storage", "lovelace"))
    dashboard_before = dashboard_store.read_bytes()
    unrelated = [
        await resources.async_create_item({"url": url, "res_type": "module"})
        for url in (
            "/hacsfiles/another-card/another-card.js?v=1",
            f"https://example.test{CARD_URL}?v=0.1.0",
            f"//example.test{CARD_URL}?v=0.1.0",
            f"{CARD_URL}.other?v=0.1.0",
            f"{CARD_URL}?v=0.1.0#user-managed",
            "http://[invalid",
        )
    ]
    old = await resources.async_create_item(
        {"url": f"{CARD_URL}?v=0.2.0", "res_type": "js"}
    )
    await resources.async_create_item({"url": CARD_URL, "res_type": "module"})
    await async_setup_frontend(hass)
    assert resources.async_items() == [
        *unrelated,
        {"id": old["id"], "url": CARD_MODULE_URL, "type": "module"},
    ]
    assert await lovelace.dashboards[None].async_load(False) == dashboard_config
    assert dashboard_store.read_bytes() == dashboard_before


async def test_cold_start_loads_existing_resource_and_migrates_workaround(frontend_hass):
    resources = frontend_hass.data[LOVELACE_DATA].resources
    third_party = {"id": "another", "url": "/local/other-card.js", "type": "module"}
    existing = {
        "id": "brewtools",
        "url": f"{CARD_URL}?v=0.2.0-lovelace",
        "type": "module",
    }
    await resources.store.async_save({"items": [third_party, existing]})
    assert resources.loaded is False
    await async_setup_frontend(frontend_hass)
    assert resources.async_items() == [
        third_party,
        {**existing, "url": CARD_MODULE_URL},
    ]


async def test_keeps_current_resource_id_when_removing_own_duplicates(frontend_hass):
    resources = frontend_hass.data[LOVELACE_DATA].resources
    await resources.async_create_item({"url": CARD_URL, "res_type": "module"})
    current = await resources.async_create_item(
        {"url": CARD_MODULE_URL, "res_type": "module"}
    )
    await async_setup_frontend(frontend_hass)
    assert resources.async_items() == [current]


async def test_concurrent_and_repeated_setup_registers_once(frontend_hass):
    hass = frontend_hass
    resources = hass.data[LOVELACE_DATA].resources
    started = asyncio.Event()
    finish = asyncio.Event()

    async def register(paths):
        started.set()
        await finish.wait()

    hass.http.async_register_static_paths.side_effect = register
    with patch.object(
        resources, "async_create_item", wraps=resources.async_create_item
    ) as create:
        first = asyncio.create_task(async_setup_frontend(hass))
        await started.wait()
        second = asyncio.create_task(async_setup_frontend(hass))
        finish.set()
        await asyncio.gather(first, second)
        await async_setup_frontend(hass)
    hass.http.async_register_static_paths.assert_awaited_once()
    create.assert_awaited_once()
    assert len(resources.async_items()) == 1


@pytest.mark.parametrize(
    "setup_order", [("frontend", "lovelace"), ("lovelace", "frontend")]
)
async def test_headless_setup_waits_for_both_components_once(frontend_hass, setup_order):
    hass = frontend_hass
    hass.config.components.clear()
    with patch(
        "custom_components.brewtools_cloud.frontend.async_when_setup",
        wraps=async_when_setup,
    ) as when_setup:
        await async_setup_frontend(hass)
        await async_setup_frontend(hass)
        assert when_setup.call_count == 2
        assert {call.args[1] for call in when_setup.call_args_list} == {
            "frontend", "lovelace"
        }
        hass.http.async_register_static_paths.assert_not_awaited()
        first, second = setup_order
        hass.config.components.add(first)
        hass.bus.async_fire(EVENT_COMPONENT_LOADED, {"component": first})
        await hass.async_block_till_done()
        assert when_setup.call_count == 2
        hass.http.async_register_static_paths.assert_not_awaited()
        hass.config.components.add(second)
        hass.bus.async_fire(EVENT_COMPONENT_LOADED, {"component": second})
        await hass.async_block_till_done()
        await async_setup_frontend(hass)
    hass.http.async_register_static_paths.assert_awaited_once()
    assert len(hass.data[LOVELACE_DATA].resources.async_items()) == 1
    assert not hass.data[DATA_FRONTEND].waiting_for


@pytest.mark.parametrize("card_url", [None, f"{CARD_URL}?v=0.2.0", CARD_MODULE_URL])
async def test_yaml_resources_are_read_only_with_actionable_notice(
    frontend_hass, card_url, caplog
):
    hass = frontend_hass
    items = [{"url": "/local/user-card.js", "type": "module"}]
    if card_url:
        items.append({"url": card_url, "type": "module"})
    original = deepcopy(items)
    lovelace = hass.data[LOVELACE_DATA]
    lovelace.resource_mode = MODE_YAML
    lovelace.resources = ResourceYAMLCollection(items)
    await async_setup_frontend(hass)
    await async_setup_frontend(hass)
    assert lovelace.resources.async_items() == original
    hass.http.async_register_static_paths.assert_awaited_once()
    if card_url == CARD_MODULE_URL:
        assert not caplog.records
    else:
        assert len(caplog.records) == 1
        assert "Lovelace resources use YAML mode" in caplog.text
        assert CARD_MODULE_URL in caplog.text
        assert "type: module" in caplog.text


async def test_registration_retries_after_static_path_failure(frontend_hass):
    hass = frontend_hass
    hass.http.async_register_static_paths.side_effect = [OSError("test failure"), None]
    with pytest.raises(OSError, match="test failure"):
        await async_setup_frontend(hass)
    assert not hass.data[LOVELACE_DATA].resources.async_items()
    await async_setup_frontend(hass)
    assert hass.http.async_register_static_paths.await_count == 2
    assert len(hass.data[LOVELACE_DATA].resources.async_items()) == 1


async def test_resource_failure_can_retry_without_registering_route_twice(frontend_hass):
    hass = frontend_hass
    resources = hass.data[LOVELACE_DATA].resources
    with patch.object(
        resources, "async_create_item", side_effect=RuntimeError("test failure")
    ):
        with pytest.raises(RuntimeError, match="test failure"):
            await async_setup_frontend(hass)
    await async_setup_frontend(hass)
    hass.http.async_register_static_paths.assert_awaited_once()
    assert len(resources.async_items()) == 1


@pytest.mark.usefixtures("socket_enabled")
async def test_actual_ha_http_serves_registered_module_helpers_and_font(frontend_hass):
    """Catch incorrect folder routing and missing release assets with real HTTP GETs."""
    hass = frontend_hass
    hass.http = HomeAssistantHTTP(
        hass,
        ssl_certificate=None,
        ssl_peer_certificate=None,
        ssl_key=None,
        server_host=["127.0.0.1"],
        server_port=0,
        trusted_proxies=[],
        ssl_profile="modern",
    )
    setup_cors(hass.http.app, [])
    await async_setup_frontend(hass)
    resource = hass.data[LOVELACE_DATA].resources.async_items()[0]
    async with TestClient(TestServer(hass.http.app)) as client:
        response = await client.get(resource["url"])
        assert response.status == 200
        assert response.content_type in {"application/javascript", "text/javascript"}
        assert await response.read() == CARD_PATH.read_bytes()
        for relative in (
            "brewtools-card-utils.js",
            "brewtools-panel-styles.js",
            "assets/teko-latin-600.woff",
        ):
            response = await client.get(f"{FRONTEND_URL}/{relative}")
            assert response.status == 200
            assert await response.read() == (FRONTEND_PATH / relative).read_bytes()
        assert (await client.get(f"{FRONTEND_URL}/manifest.json")).status == 404
