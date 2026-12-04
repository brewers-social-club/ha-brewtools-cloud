"""Opt-in, isolated browser checks for the Brewtools panel.

Run with a Python environment containing Playwright and its Chromium headless
shell installed::

    python tests/frontend/browser_checks.py

The tests start their own loopback server and a disposable browser context.
Every Home Assistant service is mocked, and external HTTP requests are blocked.
The filename intentionally keeps this optional suite out of ordinary pytest
collection; the Home Assistant test environment does not require Playwright.
"""

from __future__ import annotations

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import os
import unittest
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[2]
HTML = b"""<!doctype html><meta charset="utf-8"><title>Brewtools isolated test</title>
<style>body{margin:0}brewtools-panel-card{display:block;width:1000px}</style>
<script type="module" src="/custom_components/brewtools_cloud/frontend/brewtools-panel-card.js"></script>
"""


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        """Keep successful HTTP requests out of test output."""

    def do_GET(self):
        if urlsplit(self.path).path == "/__panel_test__.html":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(HTML)))
            self.end_headers()
            self.wfile.write(HTML)
            return
        super().do_GET()


FIXTURE = r"""() => {
  const states = {}, registry = [], map = {}, calls = [], pending = [];
  const add = (role, domain, key, value, attributes = {}) => {
    const id = domain + '.renamed_' + role;
    map[role] = id;
    states[id] = {entity_id: id, state: value, attributes};
    registry.push({entity_id: id, device_id: 'test-device', platform: 'brewtools_cloud',
      translation_key: key, unique_id: '42_' + key, disabled_by: null});
  };
  for (const [name, value] of [['tank', '65.1'], ['pump', '64.8'], ['return', '35.2'], ['mash', 'unknown']]) {
    add(name + '_temperature', 'sensor', name + '_temperature', value, {unit_of_measurement: '°C'});
  }
  add('target_temperature_reading', 'sensor', 'target_temperature', '68', {unit_of_measurement: '°C'});
  add('heater_percentage_reading', 'sensor', 'heater_percentage', '29', {unit_of_measurement: '%'});
  add('pump_percentage_reading', 'sensor', 'pump_percentage', '65', {unit_of_measurement: '%'});
  add('operating_state', 'sensor', 'operating_state', 'Manual control', {
    active_temperature_source: 'tank', heater_control_mode: 'auto', current_window: 2,
    timer_remaining_seconds: 120,
  });
  add('firmware', 'sensor', 'firmware', 'V2.2.1');
  add('last_seen', 'sensor', 'last_seen', new Date().toISOString());
  add('recipe', 'sensor', 'recipe', 'unknown');
  for (const [name, value] of [['online', 'on'], ['remote_control_enabled', 'on'], ['heater_active', 'off'], ['pump_active', 'on'], ['timer_running', 'on']]) {
    add(name, 'binary_sensor', name, value, name === 'timer_running' ? {remaining_seconds: 120} : {});
  }
  add('target_temperature', 'number', 'target_temperature', '68', {min: 10, max: 90, step: 0.1, unit_of_measurement: '°C'});
  add('heater_percentage', 'number', 'heater_percentage', 'unavailable', {min: 0, max: 100, step: 1, unit_of_measurement: '%'});
  add('pump_percentage', 'number', 'pump_percentage', '65', {min: 0, max: 100, step: 1, unit_of_measurement: '%'});
  add('heater', 'switch', 'heater', 'off');
  add('pump', 'switch', 'pump', 'on');
  add('heater_mode', 'select', 'heater_mode', 'auto', {options: ['auto', 'mash', 'manual']});
  add('active_temperature_sensor', 'select', 'active_temperature_sensor', 'tank', {options: ['tank', 'pump']});
  const hass = {
    connected: true,
    states,
    entities: Object.fromEntries(registry.map(e => [e.entity_id, e])),
    devices: {'test-device': {id: 'test-device', name: 'Test B150'}},
    callWS: async () => registry,
    callService: (domain, service, data) => {
      calls.push({domain, service, data: structuredClone(data)});
      return new Promise((resolve, reject) => pending.push({resolve, reject}));
    },
  };
  const card = document.createElement('brewtools-panel-card');
  card.setConfig({type: 'custom:brewtools-panel-card'});
  card.hass = hass;
  document.body.append(card);
  window.panelTest = {
    card, hass, map, states, calls, pending,
    sync: () => { card.hass = hass; },
    set: (role, value, attributes) => {
      states[map[role]] = {...states[map[role]], state: value,
        attributes: attributes ? {...states[map[role]].attributes, ...attributes} : states[map[role]].attributes};
      card.hass = hass;
    },
    resolve: () => pending.shift().resolve(),
    reject: (message) => pending.shift().reject(new Error(message)),
  };
}"""


class PanelBrowserChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(ROOT)))
        cls.server_thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server_thread.join, timeout=2)
        cls.addClassCleanup(cls.server.shutdown)
        cls.base_url = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        launch_options = {"headless": True}
        if executable := os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH"):
            launch_options["executable_path"] = executable
        cls.browser = cls.playwright.chromium.launch(**launch_options)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.context = self.browser.new_context(viewport={"width": 1200, "height": 900})
        self.external_requests = []

        def network(route):
            if urlsplit(route.request.url).hostname != "127.0.0.1":
                self.external_requests.append(route.request.url)
                route.abort()
            else:
                route.continue_()

        self.context.route("**/*", network)
        self.page = self.context.new_page()
        self.page_errors = []
        self.page.on("pageerror", lambda error: self.page_errors.append(str(error)))
        self.page.goto(self.base_url + "/__panel_test__.html")
        self.page.wait_for_function("customElements.get('brewtools-panel-card') !== undefined")
        self.page.evaluate(FIXTURE)
        self.page.wait_for_function("document.querySelector('brewtools-panel-card').shadowRoot.getElementById('setup-message').hidden")

    def tearDown(self):
        self.context.close()
        self.assertEqual(self.page_errors, [])
        self.assertEqual(self.external_requests, [])

    def control(self, identifier):
        return self.page.locator(f"brewtools-panel-card #{identifier}")

    def calls(self):
        return self.page.evaluate("panelTest.calls")

    def screenshot(self, name):
        if screenshot_dir := os.environ.get("PANEL_SCREENSHOT_DIR"):
            destination = Path(screenshot_dir)
            destination.mkdir(parents=True, exist_ok=True)
            self.page.evaluate("document.fonts.ready")
            self.page.locator("brewtools-panel-card").screenshot(
                path=str(destination / f"brewtools-panel-{name}.png"),
                animations="disabled",
            )

    def test_initialization_and_setters_never_issue_commands(self):
        duplicate = self.page.evaluate("""async () => {
          const initialCard = customElements.get('brewtools-panel-card');
          const initialEditor = customElements.get('brewtools-panel-card-editor');
          await import('/custom_components/brewtools_cloud/frontend/brewtools-panel-card.js?v=0.2.2');
          panelTest.card.hass = panelTest.hass;
          panelTest.card.setConfig({type:'custom:brewtools-panel-card', name:'B150 test'});
          panelTest.card.preview = true;
          panelTest.card.preview = false;
          panelTest.card.hass = panelTest.hass;
          return {
            sameCard: customElements.get('brewtools-panel-card') === initialCard,
            sameEditor: customElements.get('brewtools-panel-card-editor') === initialEditor,
            pickerEntries: window.customCards.filter(card => card.type === 'brewtools-panel-card').length,
          };
        }""")
        self.assertEqual(duplicate, {"sameCard": True, "sameEditor": True, "pickerEntries": 1})
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.control("main-value").inner_text(), "65,1")

    def test_preview_blocks_both_ui_and_direct_submission(self):
        self.page.evaluate("panelTest.card.preview = true")
        self.assertTrue(self.control("heater-toggle").is_disabled())
        self.assertTrue(self.control("pump-slider").is_disabled())
        self.assertTrue(self.control("source-button").is_disabled())
        self.page.evaluate("() => { void panelTest.card._send('heater', true); }")
        self.page.evaluate("() => { void panelTest.card._send('active_temperature_sensor', 'pump'); }")
        self.assertEqual(self.calls(), [])

    def test_one_toggle_call_and_no_optimistic_state(self):
        self.control("heater-toggle").click()
        self.assertEqual(self.calls(), [{"domain": "switch", "service": "turn_on", "data": {"entity_id": "switch.renamed_heater"}}])
        self.assertTrue(self.control("heater-toggle").is_disabled())
        self.assertNotIn("on", self.control("heater-toggle").get_attribute("class").split())
        self.page.evaluate("() => { void panelTest.card._send('heater', true); }")
        self.assertEqual(len(self.calls()), 1)
        self.page.evaluate("panelTest.resolve()")
        self.page.wait_for_function("panelTest.card._pending === null")
        self.assertNotIn("on", self.control("heater-toggle").get_attribute("class").split())
        self.page.evaluate("panelTest.set('heater_active', 'on'); panelTest.set('heater', 'on')")
        self.assertIn("on", self.control("heater-toggle").get_attribute("class").split())

    def test_slider_input_is_only_a_draft_until_change(self):
        self.control("pump-slider").evaluate("el => { el.value = '85'; el.dispatchEvent(new Event('input',{bubbles:true})); }")
        self.assertEqual(self.calls(), [])
        self.assertEqual(self.control("pump-draft").inner_text(), "85 %")
        self.assertEqual(self.control("pump-percentage").inner_text(), "65 %")
        self.control("pump-slider").evaluate("el => el.dispatchEvent(new Event('change',{bubbles:true}))")
        self.assertEqual(self.calls(), [{"domain": "number", "service": "set_value", "data": {"entity_id": "number.renamed_pump_percentage", "value": 85}}])
        self.assertEqual(self.control("pump-percentage").inner_text(), "65 %")

    def test_stale_data_and_unavailable_controls_block_writes(self):
        self.page.evaluate("panelTest.set('last_seen', new Date(Date.now() - 181000).toISOString())")
        self.assertTrue(self.control("heater-toggle").is_disabled())
        self.assertTrue(self.control("pump-slider").is_disabled())
        self.assertTrue(self.control("source-button").is_disabled())
        self.page.evaluate("() => { void panelTest.card._send('pump_percentage', 20); }")
        self.page.evaluate("() => { void panelTest.card._send('active_temperature_sensor', 'pump'); }")
        self.assertEqual(self.calls(), [])
        self.page.evaluate("panelTest.set('last_seen', new Date().toISOString()); panelTest.set('pump_percentage', 'unavailable')")
        self.assertTrue(self.control("pump-slider").is_disabled())
        self.page.evaluate("() => { void panelTest.card._send('pump_percentage', 20); }")
        self.page.evaluate("panelTest.set('active_temperature_sensor', 'unavailable')")
        self.assertTrue(self.control("source-button").is_disabled())
        self.page.evaluate("() => { void panelTest.card._send('active_temperature_sensor', 'pump'); }")
        self.assertEqual(self.calls(), [])

    def test_disconnected_home_assistant_blocks_submission(self):
        self.page.evaluate("panelTest.hass.connected = false; panelTest.sync()")
        self.assertTrue(self.control("heater-toggle").is_disabled())
        self.assertTrue(self.control("pump-slider").is_disabled())
        self.assertTrue(self.control("source-button").is_disabled())
        self.page.evaluate("() => { void panelTest.card._send('heater', true); }")
        self.page.evaluate("() => { void panelTest.card._send('active_temperature_sensor', 'pump'); }")
        self.assertEqual(self.calls(), [])

    def test_manual_regulation_hides_setpoint_and_exposes_manual_heat_slider(self):
        self.assertTrue(self.control("target-box").is_visible())
        self.assertTrue(self.control("heater-slider").is_disabled())
        self.page.evaluate("""() => {
          panelTest.set('heater_mode','manual');
          panelTest.set('operating_state','Manual control',{heater_control_mode:'manual'});
          panelTest.set('heater_percentage','29');
        }""")
        self.assertTrue(self.control("target-box").is_hidden())
        self.assertFalse(self.control("heater-slider").is_disabled())
        self.assertEqual(self.calls(), [])

    def test_command_error_is_visible_without_replaying_or_predicting_output(self):
        self.control("heater-toggle").click()
        self.page.evaluate("panelTest.reject('Confirmation absente — vérifier la cuve')")
        self.page.wait_for_function("panelTest.card._pending === null")
        self.assertEqual(len(self.calls()), 1)
        self.assertIn("Confirmation absente", self.control("error-text").inner_text())
        self.assertTrue(self.control("error-bar").is_visible())
        self.assertNotIn("on", self.control("heater-toggle").get_attribute("class").split())

    def test_keypad_preserves_typed_input_before_a_touch_key(self):
        self.control("pump-percentage").click()
        self.control("keypad-input").fill("5")
        self.page.locator('brewtools-panel-card [data-key="0"]').click()
        self.assertEqual(self.control("keypad-input").input_value(), "50")
        self.assertEqual(self.calls(), [])

    def test_keypad_rejects_negative_exponent_and_out_of_range_values(self):
        self.control("pump-percentage").click()
        for value in ["-10", "1e2", "101", "30.5", ""]:
            with self.subTest(value=value):
                self.control("keypad-input").fill(value)
                self.page.locator('brewtools-panel-card [data-key="OK"]').click()
                self.assertEqual(self.calls(), [])
                self.assertEqual(self.control("keypad-input").get_attribute("aria-invalid"), "true")

    def test_celsius_keypad_converts_service_to_a_fahrenheit_entity(self):
        self.page.evaluate("panelTest.set('target_temperature', '154.4', {min:50,max:194,step:0.1,unit_of_measurement:'°F'})")
        self.control("target-button").click()
        self.control("keypad-input").fill("68,1")
        self.assertEqual(self.control("keypad-input").input_value(), "68,1")
        self.control("keypad-input").fill("68.1")
        self.assertEqual(self.control("keypad-input").input_value(), "68,1")
        self.page.locator('brewtools-panel-card [data-key=","]').click()
        self.assertEqual(self.control("keypad-input").input_value(), "68,1")
        self.control("keypad-input").fill("68")
        self.page.locator('brewtools-panel-card [data-key=","]').click()
        self.page.locator('brewtools-panel-card [data-key="1"]').click()
        self.assertEqual(self.control("keypad-input").input_value(), "68,1")
        self.page.locator('brewtools-panel-card [data-key="OK"]').click()
        self.assertEqual(self.calls(), [{"domain": "number", "service": "set_value", "data": {"entity_id": "number.renamed_target_temperature", "value": 154.58}}])
        self.assertEqual(self.control("target-value").inner_text(), "68")

    def test_display_preferences_and_auxiliary_cycle_do_not_change_regulation(self):
        self.page.evaluate("panelTest.set('active_temperature_sensor','pump'); panelTest.set('operating_state','Manual control',{active_temperature_source:'pump'})")
        self.assertEqual(self.control("source-name").inner_text(), "POMPE")
        self.assertEqual(self.control("main-value").inner_text(), "64,8")
        self.control("cycle-button").click()
        self.assertEqual(self.control("aux-number").inner_text(), "35,2")
        self.control("cycle-button").click()
        self.assertEqual(self.control("aux-number").inner_text(), "—")
        self.page.evaluate("panelTest.card.setConfig({type:'custom:brewtools-panel-card',primary_sensor:'tank',show_status:false})")
        self.assertEqual(self.control("source-name").inner_text(), "CUVE")
        self.assertEqual(self.control("main-value").inner_text(), "65,1")
        self.assertEqual(self.control("regulation-note").inner_text(), "Régulation : pompe")
        self.assertTrue(self.control("regulation-note").is_visible())
        self.assertEqual(self.calls(), [])

    def test_regulation_sensor_choice_waits_for_confirmed_state_and_preserves_display_preference(self):
        self.page.evaluate("panelTest.card.setConfig({type:'custom:brewtools-panel-card',primary_sensor:'tank'})")
        self.control("source-button").click()
        self.assertEqual(self.control("dialog-title").text_content(), "Sonde de régulation")
        tank = self.page.locator('brewtools-panel-card [data-source="tank"]')
        pump = self.page.locator('brewtools-panel-card [data-source="pump"]')
        self.assertIn("Cuve (Tank)", tank.inner_text())
        self.assertIn("Pompe (Pump)", pump.inner_text())
        self.assertEqual(tank.get_attribute("aria-pressed"), "true")
        self.assertEqual(self.calls(), [])
        self.screenshot("regulation-dialog")
        tank.click()
        self.assertTrue(self.control("overlay").is_hidden())
        self.assertEqual(self.calls(), [])
        self.control("source-button").click()
        pump.click()
        self.assertEqual(self.calls(), [{"domain": "select", "service": "select_option", "data": {"entity_id": "select.renamed_active_temperature_sensor", "option": "pump"}}])
        self.assertEqual(self.control("source-name").inner_text(), "CUVE")
        self.assertTrue(self.control("regulation-note").is_hidden())
        self.assertTrue(self.control("source-button").is_disabled())
        self.page.evaluate("() => { void panelTest.card._send('active_temperature_sensor','pump'); }")
        self.assertEqual(len(self.calls()), 1)
        self.page.evaluate("panelTest.resolve()")
        self.page.wait_for_function("panelTest.card._pending === null")
        self.assertTrue(self.control("regulation-note").is_hidden())
        self.page.evaluate("panelTest.set('active_temperature_sensor','pump'); panelTest.set('operating_state','Manual control',{active_temperature_source:'pump'})")
        self.assertEqual(self.page.evaluate("panelTest.card._config.primary_sensor"), "tank")
        self.assertEqual(self.control("source-name").inner_text(), "CUVE")
        self.assertEqual(self.control("main-value").inner_text(), "65,1")
        self.assertEqual(self.control("regulation-note").inner_text(), "Régulation : pompe")
        self.assertTrue(self.control("regulation-note").is_visible())
        self.screenshot("regulation-display-override")
        self.page.evaluate("panelTest.card.setConfig({type:'custom:brewtools-panel-card',primary_sensor:'auto'})")
        self.assertEqual(self.control("source-name").inner_text(), "POMPE")
        self.assertEqual(self.control("main-value").inner_text(), "64,8")
        self.screenshot("regulation-pump")
        self.control("source-button").click()
        self.assertEqual(pump.get_attribute("aria-pressed"), "true")
        pump.click()
        self.assertEqual(len(self.calls()), 1)
        self.page.locator('brewtools-panel-card .temperature-button').click()
        self.assertEqual(self.control("dialog-title").text_content(), "TEMPÉRATURES & ÉTAT")
        self.assertEqual(len(self.calls()), 1)

    def test_unknown_regulation_source_or_nonmanual_device_window_blocks_selection(self):
        self.control("source-button").click()
        self.page.evaluate("panelTest.set('active_temperature_sensor','unknown')")
        self.assertTrue(self.control("source-button").is_disabled())
        for source in ("tank", "pump"):
            self.assertTrue(self.page.locator(f'brewtools-panel-card [data-source="{source}"]').is_disabled())
        self.page.evaluate("() => { void panelTest.card._send('active_temperature_sensor','pump'); }")
        self.assertEqual(self.calls(), [])
        self.page.evaluate("panelTest.set('active_temperature_sensor','tank'); panelTest.set('operating_state','Other window',{current_window:3})")
        self.assertTrue(self.control("source-button").is_disabled())
        self.page.evaluate("() => { void panelTest.card._send('active_temperature_sensor','pump'); }")
        self.assertEqual(self.calls(), [])

    def test_responsive_views_and_optional_screenshots(self):
        """Produce review artifacts from the actual card, when requested."""
        self.page.evaluate("document.fonts.ready")
        for label, width, viewport in [
            ("desktop", 1100, {"width": 1200, "height": 900}),
            ("mobile", 360, {"width": 390, "height": 844}),
        ]:
            self.page.set_viewport_size(viewport)
            self.page.locator("brewtools-panel-card").evaluate("(el, width) => el.style.width = width + 'px'", width)
            self.assertTrue(self.control("main-value").is_visible())
            self.assertTrue(self.control("pump-toggle").is_visible())
            self.screenshot(label)
        self.assertEqual(self.calls(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
