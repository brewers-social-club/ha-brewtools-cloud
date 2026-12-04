import assert from "node:assert/strict";
import test from "node:test";
import {
  ENTITY_ROLES, resolveEntities, stateNumber, boolState, isAvailable,
  temperatureUnit, convertTemperature, numberConstraints,
  buildServiceCall, CardControlError, timerRemaining,
} from "../../custom_components/brewtools_cloud/frontend/brewtools-card-utils.js";

const entity = (entityId, key, device = "device-a", system = "42") => ({
  entity_id: entityId, device_id: device, platform: "brewtools_cloud",
  translation_key: key, unique_id: `${system}_${key}`, disabled_by: null,
});
const state = (value, attributes = {}) => ({ state: value, attributes });
const errorCode = (code) => (error) => error instanceof CardControlError && error.code === code;
const mapping = {
  heater: "switch.custom_heater", pump: "switch.custom_pump",
  heater_mode: "select.custom_mode", target_temperature: "number.custom_target",
  heater_percentage: "number.custom_heat_percent", pump_percentage: "number.custom_pump_percent",
  online: "binary_sensor.custom_online", remote_control_enabled: "binary_sensor.custom_remote",
  active_temperature_sensor: "select.custom_regulation_sensor", operating_state: "sensor.custom_operating_state",
};
const controlStates = () => ({
  [mapping.heater]: state("off"), [mapping.pump]: state("on"),
  [mapping.heater_mode]: state("manual", { options: ["auto", "mash", "manual"] }),
  [mapping.active_temperature_sensor]: state("tank", { options: ["tank", "pump"] }),
  [mapping.operating_state]: state("Manual control", { current_window: 2, active_temperature_source: "tank" }),
  [mapping.target_temperature]: state("68", { min: 10, max: 90, step: 0.1, unit_of_measurement: "°C" }),
  [mapping.heater_percentage]: state("29", { min: 0, max: 100, step: 1, unit_of_measurement: "%" }),
  [mapping.pump_percentage]: state("65", { min: 0, max: 100, step: 1, unit_of_measurement: "%" }),
  [mapping.online]: state("on"), [mapping.remote_control_enabled]: state("on"),
});

test("the role contract keeps reported values distinct from writable settings", () => {
  assert.equal(Object.keys(ENTITY_ROLES).length, 23);
  assert.equal(ENTITY_ROLES.target_temperature.domain, "number");
  assert.equal(ENTITY_ROLES.target_temperature_reading.domain, "sensor");
  assert.equal(ENTITY_ROLES.heater.writable, true);
  assert.equal(ENTITY_ROLES.heater_active.writable, false);
  assert.equal(ENTITY_ROLES.active_temperature_sensor.domain, "select");
  assert.equal(ENTITY_ROLES.active_temperature_sensor.writable, true);
});

test("renamed entities resolve by device and translation key, not French names", () => {
  const entry = entity("number.je_l_ai_renommee", "target_temperature");
  delete entry.unique_id;
  const result = resolveEntities({ hass: { entities: { [entry.entity_id]: entry } } });
  assert.equal(result.selected, "device-a");
  assert.deepEqual(result.mapping, { target_temperature: entry.entity_id });
  assert.equal(result.ambiguous, false);
});

test("full registry supplies missing stable identity without replacing display metadata", () => {
  const entry = entity("sensor.cuve", "tank_temperature");
  delete entry.translation_key;
  const result = resolveEntities({
    hass: { entities: { "sensor.cuve": { entity_id: "sensor.cuve", name: "Whatever" } } },
    registry: [entry],
  });
  assert.deepEqual(result.mapping, { tank_temperature: "sensor.cuve" });
});

test("an obsolete cached registry ID cannot mask an entity renamed in the current states", () => {
  const old = entity("switch.old_name", "heater");
  const renamed = entity("switch.new_name", "heater");
  delete renamed.unique_id;
  const result = resolveEntities({
    hass: {
      entities: { "switch.new_name": renamed },
      states: { "switch.new_name": state("off") },
    },
    registry: [old],
  });
  assert.deepEqual(result.mapping, { heater: "switch.new_name" });
  assert.deepEqual(result.conflicts, []);
  assert.deepEqual(resolveEntities({hass: {states: {}}, registry: [old]}).mapping, {});
});

test("two Brewtools devices require explicit selection and never mix matching suffixes", () => {
  const registry = [entity("switch.a", "heater"), entity("switch.b", "heater", "device-b", "99")];
  const automatic = resolveEntities({ registry });
  assert.equal(automatic.ambiguous, true);
  assert.equal(automatic.selected, null);
  assert.deepEqual(automatic.mapping, {});
  assert.deepEqual(resolveEntities({ registry, deviceId: "device-b" }).mapping, { heater: "switch.b" });
  const absent = resolveEntities({ registry, deviceId: "deleted-device" });
  assert.equal(absent.selected, null);
  assert.deepEqual(absent.mapping, {});
  assert.equal(absent.errors[0].code, "device_not_found");
});

test("other integrations, disabled entities and wrong domains are excluded", () => {
  const foreign = { ...entity("switch.foreign", "heater"), platform: "other" };
  const disabled = { ...entity("switch.disabled", "heater"), disabled_by: "user" };
  const registry = [foreign, disabled, entity("light.wrong_domain", "heater"), entity("switch.valid", "heater")];
  assert.deepEqual(resolveEntities({ registry }).mapping, { heater: "switch.valid" });
});

test("contradictory stable identities and duplicate roles fail closed", () => {
  const conflict = { ...entity("number.conflict", "pump_percentage"), unique_id: "42_heater_percentage" };
  const invalid = resolveEntities({ registry: [conflict] });
  assert.deepEqual(invalid.mapping, {});
  assert.equal(invalid.errors[0].code, "registry_identity_conflict");
  const registry = [entity("switch.a", "heater"), entity("switch.b", "heater")];
  const ambiguousRole = resolveEntities({ registry });
  assert.deepEqual(ambiguousRole.mapping, {});
  assert.equal(ambiguousRole.conflicts[0].role, "heater");
  const resolved = resolveEntities({ registry, overrides: { heater: "switch.b" } });
  assert.deepEqual(resolved.mapping, { heater: "switch.b" });
  assert.deepEqual(resolved.conflicts, []);
});

test("overrides cannot select another device, integration, domain or invented role", () => {
  const registry = [entity("switch.a", "heater"), entity("switch.b", "heater", "device-b", "99")];
  for (const overrides of [{ heater: "switch.b" }, { heater: "script.turn_everything_on" }, { arbitrary: "switch.a" }, []]) {
    const result = resolveEntities({ registry, deviceId: "device-a", overrides });
    assert.deepEqual(result.mapping, {});
    assert.ok(result.errors.length);
  }
});

test("unknown, boolean and nonnumeric values never become numeric zero", () => {
  for (const value of ["", " ", "unknown", "unavailable", true, false, null, undefined, "NaN", "Infinity", "0x10", {}, []]) {
    assert.equal(stateNumber(value), null);
  }
  assert.equal(stateNumber(state("0")), 0);
  assert.equal(stateNumber(state("16.38")), 16.38);
  assert.equal(stateNumber("-2.5e1"), -25);
  assert.equal(boolState(state("unknown")), null);
  assert.equal(boolState(state("off")), false);
  assert.equal(boolState(state("on")), true);
  assert.equal(isAvailable(state("unavailable")), false);
});

test("temperature conversion requires explicit known units", () => {
  assert.equal(temperatureUnit(state("68", { unit_of_measurement: "°C" })), "°C");
  assert.equal(convertTemperature(68, "°C", "°F"), 154.4);
  assert.ok(Math.abs(convertTemperature(154.58, "°F", "°C") - 68.1) < 1e-9);
  assert.equal(convertTemperature(300, "K", "°C"), null);
  assert.equal(convertTemperature("unknown", "°F", "°C"), null);
});

test("number bounds come from state metadata and the verified device limits", () => {
  assert.deepEqual(numberConstraints(controlStates()[mapping.target_temperature], "target_temperature"), {
    min: 10, max: 90, step: 0.1, unit: "°C", serviceUnit: "°C",
  });
  assert.equal(numberConstraints(state("68"), "target_temperature"), null);
  assert.equal(numberConstraints(state("68", { min: 10, max: 90, step: 0.1, unit_of_measurement: "K" }), "target_temperature"), null);
  assert.equal(numberConstraints(state("20", { min: 0, max: 100, step: 1, unit_of_measurement: "W" }), "heater_percentage"), null);
  assert.deepEqual(numberConstraints(state("20", { min: 20, max: 80, step: 5, unit_of_measurement: "%" }), "pump_percentage"), {
    min: 20, max: 80, step: 5, unit: "%", serviceUnit: "%",
  });
});

test("switch and mode commands use explicit allowlisted services and values", () => {
  const states = controlStates();
  assert.deepEqual(buildServiceCall("heater", true, states, mapping), {
    domain: "switch", service: "turn_on", data: { entity_id: mapping.heater },
  });
  assert.deepEqual(buildServiceCall("pump", false, states, mapping), {
    domain: "switch", service: "turn_off", data: { entity_id: mapping.pump },
  });
  assert.deepEqual(buildServiceCall("heater_mode", "auto", states, mapping), {
    domain: "select", service: "select_option", data: { entity_id: mapping.heater_mode, option: "auto" },
  });
  assert.throws(() => buildServiceCall("heater", "on", states, mapping), errorCode("invalid_value"));
  assert.throws(() => buildServiceCall("heater_mode", "other", states, mapping), errorCode("invalid_value"));
  assert.throws(() => buildServiceCall("heater_active", true, states, mapping), errorCode("unsupported_control"));
  assert.throws(() => buildServiceCall("constructor", true, states, mapping), errorCode("unsupported_control"));
});

test("unavailable controls, missing states and lost authorization prevent all writes", () => {
  for (const unavailable of ["unavailable", "unknown"]) {
    const states = controlStates();
    states[mapping.heater] = state(unavailable);
    assert.throws(() => buildServiceCall("heater", true, states, mapping), errorCode("control_unavailable"));
  }
  const states = controlStates();
  delete states[mapping.heater];
  assert.throws(() => buildServiceCall("heater", true, states, mapping), errorCode("control_unavailable"));
  for (const flag of ["online", "remote_control_enabled"]) {
    for (const value of ["off", "unknown", "unavailable"]) {
      const data = controlStates();
      data[mapping[flag]] = state(value);
      assert.throws(() => buildServiceCall("pump", true, data, mapping), errorCode("control_unavailable"));
    }
  }
});

test("regulation sensor selection accepts only its own options in the manual device window", () => {
  const states = controlStates();
  assert.deepEqual(buildServiceCall("active_temperature_sensor", "pump", states, mapping), {
    domain: "select", service: "select_option",
    data: { entity_id: mapping.active_temperature_sensor, option: "pump" },
  });
  for (const value of ["auto", "manual", "Pump", "pump; heater", 1, true, null]) {
    assert.throws(() => buildServiceCall("active_temperature_sensor", value, states, mapping), errorCode("invalid_value"));
  }
  states[mapping.heater_mode].attributes.options.push("tank");
  assert.throws(() => buildServiceCall("heater_mode", "tank", states, mapping), errorCode("invalid_value"));
  states[mapping.active_temperature_sensor].attributes.options = ["tank"];
  assert.throws(() => buildServiceCall("active_temperature_sensor", "pump", states, mapping), errorCode("invalid_value"));
  for (const value of ["unknown", "unavailable", "other", ""]) {
    const data = controlStates();
    data[mapping.active_temperature_sensor].state = value;
    assert.throws(() => buildServiceCall("active_temperature_sensor", "pump", data, mapping), errorCode("control_unavailable"));
  }
  for (const value of [0, 1, 3, "2", null, undefined]) {
    const data = controlStates();
    data[mapping.operating_state].attributes.current_window = value;
    assert.throws(() => buildServiceCall("active_temperature_sensor", "pump", data, mapping), errorCode("control_unavailable"));
  }
  for (const flag of ["online", "remote_control_enabled"]) {
    const data = controlStates();
    data[mapping[flag]].state = "off";
    assert.throws(() => buildServiceCall("active_temperature_sensor", "pump", data, mapping), errorCode("control_unavailable"));
  }
  const missing = controlStates();
  delete missing[mapping.operating_state];
  assert.throws(() => buildServiceCall("active_temperature_sensor", "pump", missing, mapping), errorCode("control_unavailable"));
});

test("services reject forged entity domains and malformed IDs", () => {
  for (const entityId of ["script.anything", "switch.x, switch.y", "switch.x\n", "switch.x/../../other"]) {
    assert.throws(() => buildServiceCall("heater", true, controlStates(), { ...mapping, heater: entityId }), errorCode("missing_control"));
  }
});

test("numeric commands enforce finite type, range and grid without rounding invalid input", () => {
  const states = controlStates();
  for (const value of [NaN, Infinity, -Infinity, "50", true, null, -1, 101, 45.5]) {
    assert.throws(() => buildServiceCall("pump_percentage", value, states, mapping), errorCode("invalid_value"));
  }
  assert.deepEqual(buildServiceCall("pump_percentage", 0, states, mapping), {
    domain: "number", service: "set_value", data: { entity_id: mapping.pump_percentage, value: 0 },
  });
  for (const value of [9.9, 90.1, 68.15]) {
    assert.throws(() => buildServiceCall("target_temperature", value, states, mapping), errorCode("invalid_value"));
  }
  states[mapping.pump_percentage].attributes = { min: 20, max: 80, step: 5, unit_of_measurement: "%" };
  assert.throws(() => buildServiceCall("pump_percentage", 21, states, mapping), errorCode("invalid_value"));
  assert.equal(buildServiceCall("pump_percentage", 25, states, mapping).data.value, 25);
});

test("heater percentage remains blocked outside manual heater regulation", () => {
  const states = controlStates();
  states[mapping.heater_mode] = state("auto");
  assert.throws(() => buildServiceCall("heater_percentage", 50, states, mapping), errorCode("manual_mode_required"));
});

test("Celsius setpoints convert to the HA number unit without reinterpreting the user's value", () => {
  const states = controlStates();
  states[mapping.target_temperature] = state("154.4", { min: 50, max: 194, step: 0.1, unit_of_measurement: "°F" });
  assert.deepEqual(numberConstraints(states[mapping.target_temperature], "target_temperature"), {
    min: 10, max: 90, step: 0.1, unit: "°C", serviceUnit: "°F",
  });
  assert.equal(buildServiceCall("target_temperature", 68.1, states, mapping).data.value, 154.58);
  assert.equal(buildServiceCall("target_temperature", 10, states, mapping).data.value, 50);
  assert.equal(buildServiceCall("target_temperature", 90, states, mapping).data.value, 194);
  assert.throws(() => buildServiceCall("target_temperature", 154.4, states, mapping), errorCode("invalid_value"));
});

test("timer readings are actual nonnegative integer reports, never a local estimate", () => {
  assert.equal(timerRemaining(state("on", { remaining_seconds: 90 })), 90);
  assert.equal(timerRemaining(state("off", { remaining_seconds: 0 })), 0);
  assert.equal(timerRemaining(state("off"), state("Manual control", { timer_remaining_seconds: 125 })), 125);
  assert.equal(timerRemaining(state("unavailable", { remaining_seconds: 90 })), null);
  for (const value of [-1, 0.5, Infinity, true, null, ""]) {
    assert.equal(timerRemaining(state("on", { remaining_seconds: value })), null);
  }
});

test("constructing service calls does not mutate states or optimistically change values", () => {
  const states = controlStates();
  const before = structuredClone(states);
  buildServiceCall("heater", true, states, mapping);
  buildServiceCall("pump_percentage", 20, states, mapping);
  buildServiceCall("active_temperature_sensor", "pump", states, mapping);
  assert.deepEqual(states, before);
});
