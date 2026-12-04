/**
 * Data and service helpers for the Brewtools panel card.
 * Copyright 2026 Brewers Social Club. SPDX-License-Identifier: MIT
 *
 * These functions never call Home Assistant or the device themselves.
 */

const role = (domain, key, writable = false) => Object.freeze({ domain, key, writable });

export const ENTITY_ROLES = Object.freeze({
  tank_temperature: role("sensor", "tank_temperature"),
  pump_temperature: role("sensor", "pump_temperature"),
  return_temperature: role("sensor", "return_temperature"),
  mash_temperature: role("sensor", "mash_temperature"),
  target_temperature_reading: role("sensor", "target_temperature"),
  heater_percentage_reading: role("sensor", "heater_percentage"),
  pump_percentage_reading: role("sensor", "pump_percentage"),
  operating_state: role("sensor", "operating_state"),
  firmware: role("sensor", "firmware"),
  last_seen: role("sensor", "last_seen"),
  recipe: role("sensor", "recipe"),
  online: role("binary_sensor", "online"),
  remote_control_enabled: role("binary_sensor", "remote_control_enabled"),
  heater_active: role("binary_sensor", "heater_active"),
  pump_active: role("binary_sensor", "pump_active"),
  timer_running: role("binary_sensor", "timer_running"),
  target_temperature: role("number", "target_temperature", true),
  heater_percentage: role("number", "heater_percentage", true),
  pump_percentage: role("number", "pump_percentage", true),
  heater: role("switch", "heater", true),
  pump: role("switch", "pump", true),
  heater_mode: role("select", "heater_mode", true),
  active_temperature_sensor: role("select", "active_temperature_sensor", true),
});

const SELECT_OPTIONS = Object.freeze({
  heater_mode: Object.freeze(["auto", "mash", "manual"]),
  active_temperature_sensor: Object.freeze(["tank", "pump"]),
});
const ENTITY_ID = /^[a-z_]+\.[a-z0-9_]+$/;
const NUMBER_TEXT = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
const UNKNOWN_STATES = new Set(["unknown", "unavailable", ""]);
const own = (value, key) => Boolean(value && Object.hasOwn(value, key));
const rawState = (value) => value && typeof value === "object" ? value.state : value;

export function isAvailable(value) {
  const state = rawState(value);
  if (state === undefined || state === null || typeof state === "object") return false;
  if (typeof state === "number") return Number.isFinite(state);
  return !UNKNOWN_STATES.has(String(state).trim().toLowerCase());
}

/** Return a finite number, or null. Empty strings and booleans are not zero. */
export function stateNumber(value) {
  const state = rawState(value);
  if (typeof state === "number") return Number.isFinite(state) ? state : null;
  if (typeof state !== "string" || !NUMBER_TEXT.test(state.trim())) return null;
  const number = Number(state.trim());
  return Number.isFinite(number) ? number : null;
}

/** Home Assistant boolean states are on/off; unknown does not mean off. */
export function boolState(value) {
  const state = rawState(value);
  if (state === true || state === "on") return true;
  if (state === false || state === "off") return false;
  return null;
}

export function temperatureUnit(value) {
  const unit = typeof value === "string" ? value : value?.attributes?.unit_of_measurement;
  return unit === "°C" || unit === "°F" ? unit : null;
}

/** No guessed unit: unknown units or values return null. */
export function convertTemperature(value, fromUnit, toUnit) {
  const number = stateNumber(value);
  const from = temperatureUnit(fromUnit);
  const to = temperatureUnit(toUnit);
  if (number === null || !from || !to) return null;
  if (from === to) return number;
  return from === "°C" ? number * 9 / 5 + 32 : (number - 32) * 5 / 9;
}

function registryEntries(source) {
  if (Array.isArray(source)) return source;
  if (!source || typeof source !== "object") return [];
  return Object.entries(source).flatMap(([entityId, entry]) => {
    if (!entry || typeof entry !== "object") return [];
    if (entry.entity_id !== undefined && entry.entity_id !== entityId) return [];
    return [{ ...entry, entity_id: entityId }];
  });
}

function identifiedRole(entry) {
  const domain = entry.entity_id.split(".", 1)[0];
  const descriptions = Object.entries(ENTITY_ROLES).filter(([, spec]) => spec.domain === domain);
  const translated = descriptions.find(([, spec]) => entry.translation_key === spec.key)?.[0];
  const unique = descriptions.find(([, spec]) => (
    typeof entry.unique_id === "string" &&
    new RegExp(`^\\d+_${spec.key}$`).test(entry.unique_id)
  ))?.[0];
  if (translated && unique && translated !== unique) return { conflict: true };
  return { name: translated ?? unique ?? null };
}

/**
 * Resolve by integration, device and stable registry identity, never by name.
 *
 * registry is the optional result of config/entity_registry/list. It supplements
 * hass.entities, whose display entries may omit unique_id. A requested unknown
 * device, invalid overrides or several devices without a selection fail closed.
 *
 * Returns { mapping, candidates, selected, ambiguous, conflicts, errors }.
 * candidates contains HA device IDs; mapping maps ENTITY_ROLES keys to entity IDs.
 * conflicts is [{role, entities:[...]}]; errors is [{code, role?, entity_id?}].
 */
export function resolveEntities({ hass, registry, deviceId, overrides } = {}) {
  const merged = new Map();
  for (const entry of [...registryEntries(hass?.entities), ...registryEntries(registry)]) {
    if (!entry || typeof entry !== "object" || !ENTITY_ID.test(entry.entity_id ?? "")) continue;
    const previous = merged.get(entry.entity_id) ?? {};
    merged.set(entry.entity_id, {
      ...previous,
      ...Object.fromEntries(Object.entries(entry).filter(([, value]) => value !== undefined)),
    });
  }

  const errors = [];
  const entries = [];
  for (const entry of merged.values()) {
    if (entry.platform !== "brewtools_cloud" || entry.disabled_by != null) continue;
    if (typeof entry.device_id !== "string" || !entry.device_id) continue;
    // A cached full registry may still contain an old ID after a rename. The
    // current state collection is authoritative for entries actually in use.
    if (hass?.states && typeof hass.states === "object" && !own(hass.states, entry.entity_id)) continue;
    const identity = identifiedRole(entry);
    if (identity.conflict) {
      errors.push({ code: "registry_identity_conflict", entity_id: entry.entity_id });
      continue;
    }
    if (identity.name) entries.push({ ...entry, role: identity.name });
  }

  const candidates = [...new Set(entries.map((entry) => entry.device_id))].sort();
  const explicitDevice = deviceId !== undefined && deviceId !== null && deviceId !== "";
  const selected = explicitDevice
    ? candidates.includes(deviceId) ? deviceId : null
    : candidates.length === 1 ? candidates[0] : null;
  const ambiguous = !explicitDevice && candidates.length > 1;
  const result = { mapping: {}, candidates, selected, ambiguous, conflicts: [], errors };
  if (explicitDevice && !selected) errors.push({ code: "device_not_found" });
  if (!selected) return result;

  const selectedEntries = entries.filter((entry) => entry.device_id === selected);
  for (const name of Object.keys(ENTITY_ROLES)) {
    const matches = selectedEntries.filter((entry) => entry.role === name);
    if (matches.length === 1) result.mapping[name] = matches[0].entity_id;
    else if (matches.length > 1) {
      result.conflicts.push({ role: name, entities: matches.map((entry) => entry.entity_id).sort() });
    }
  }

  if (overrides !== undefined && overrides !== null) {
    if (typeof overrides !== "object" || Array.isArray(overrides)) {
      errors.push({ code: "invalid_overrides" });
      result.mapping = {};
      return result;
    }
    for (const [name, entityId] of Object.entries(overrides)) {
      if (!own(ENTITY_ROLES, name)) {
        errors.push({ code: "unknown_role", role: name });
        continue;
      }
      const match = selectedEntries.find((entry) => entry.entity_id === entityId && entry.role === name);
      if (!match) errors.push({ code: "invalid_override", role: name });
      else {
        result.mapping[name] = entityId;
        result.conflicts = result.conflicts.filter((conflict) => conflict.role !== name);
      }
    }
    if (errors.some((error) => ["unknown_role", "invalid_override"].includes(error.code))) {
      result.mapping = {};
    }
  }
  return result;
}

const close = (left, right) => Math.abs(left - right) <= 1e-7;
const onStep = (value, minimum, step) => close((value - minimum) / step, Math.round((value - minimum) / step));
const rounded = (value) => Number(value.toFixed(8));

/**
 * Bounds for the card's controls. The physical screen remains in Celsius.
 *
 * HA NumberEntity converts its min/max and value to the preferred state unit,
 * but exposes native_step unchanged. For target_temperature we convert min/max
 * back to Celsius and retain that Celsius step. No default metadata is invented.
 */
export function numberConstraints(state, name) {
  if (!own(ENTITY_ROLES, name) || ENTITY_ROLES[name].domain !== "number") return null;
  const attributes = state?.attributes;
  if (!attributes || typeof attributes !== "object") return null;
  let min = stateNumber(attributes.min);
  let max = stateNumber(attributes.max);
  const step = stateNumber(attributes.step);
  if (min === null || max === null || step === null || step <= 0 || min > max) return null;

  const isTemperature = name === "target_temperature";
  const serviceUnit = isTemperature ? temperatureUnit(state) : attributes.unit_of_measurement;
  if (isTemperature) {
    if (!serviceUnit) return null;
    min = convertTemperature(min, serviceUnit, "°C");
    max = convertTemperature(max, serviceUnit, "°C");
    if (!onStep(step, 0, 0.1) || step < 0.1) return null;
    min = Math.max(10, min);
    max = Math.min(90, max);
  } else {
    if (serviceUnit !== "%" || !Number.isInteger(step)) return null;
    min = Math.max(0, min);
    max = Math.min(100, max);
  }
  if (min > max) return null;
  return { min: rounded(min), max: rounded(max), step, unit: isTemperature ? "°C" : "%", serviceUnit };
}

export class CardControlError extends Error {
  constructor(code) {
    super(code);
    this.name = "CardControlError";
    this.code = code;
  }
}

function mappedState(states, mapping, name) {
  const entityId = own(mapping, name) ? mapping[name] : null;
  return entityId && own(states, entityId) ? states[entityId] : undefined;
}

/**
 * Construct one explicit standard HA service call, or throw CardControlError.
 * target_temperature takes a physical Celsius value, even if HA displays °F.
 * The caller alone decides when to call hass.callService; this helper does not.
 */
export function buildServiceCall(name, value, states, mapping) {
  if (!own(ENTITY_ROLES, name) || !ENTITY_ROLES[name].writable) throw new CardControlError("unsupported_control");
  const spec = ENTITY_ROLES[name];
  const entityId = own(mapping, name) ? mapping[name] : null;
  if (typeof entityId !== "string" || !ENTITY_ID.test(entityId) || !entityId.startsWith(`${spec.domain}.`)) {
    throw new CardControlError("missing_control");
  }
  const state = mappedState(states, mapping, name);
  if (!isAvailable(state)) throw new CardControlError("control_unavailable");
  for (const flag of ["online", "remote_control_enabled"]) {
    if (own(mapping, flag) && boolState(mappedState(states, mapping, flag)) !== true) {
      throw new CardControlError("control_unavailable");
    }
  }

  if (spec.domain === "switch") {
    if (typeof value !== "boolean") throw new CardControlError("invalid_value");
    if (boolState(state) === null) throw new CardControlError("control_unavailable");
    return { domain: "switch", service: value ? "turn_on" : "turn_off", data: { entity_id: entityId } };
  }
  if (spec.domain === "select") {
    const options = SELECT_OPTIONS[name];
    if (name === "active_temperature_sensor") {
      const operating = mappedState(states, mapping, "operating_state");
      if (!options.includes(rawState(state)) || !isAvailable(operating) ||
          operating.attributes?.current_window !== 2) {
        throw new CardControlError("control_unavailable");
      }
    }
    if (typeof value !== "string" || !options.includes(value) ||
        !Array.isArray(state.attributes?.options) || !state.attributes.options.includes(value)) {
      throw new CardControlError("invalid_value");
    }
    return { domain: "select", service: "select_option", data: { entity_id: entityId, option: value } };
  }

  if (typeof value !== "number" || !Number.isFinite(value)) throw new CardControlError("invalid_value");
  if (stateNumber(state) === null) throw new CardControlError("control_unavailable");
  const constraints = numberConstraints(state, name);
  if (!constraints) throw new CardControlError("invalid_constraints");
  if (value < constraints.min - 1e-7 || value > constraints.max + 1e-7 ||
      !onStep(value, constraints.min, constraints.step)) throw new CardControlError("invalid_value");
  if (name === "heater_percentage" && own(mapping, "heater_mode") &&
      rawState(mappedState(states, mapping, "heater_mode")) !== "manual") {
    throw new CardControlError("manual_mode_required");
  }

  // Apply the native device grid as well as the current HA entity constraints.
  if (name === "target_temperature") {
    if (!onStep(value, 10, 0.1)) throw new CardControlError("invalid_value");
    const serviceValue = convertTemperature(value, "°C", constraints.serviceUnit);
    return { domain: "number", service: "set_value", data: { entity_id: entityId, value: rounded(serviceValue) } };
  }
  if (!Number.isInteger(value)) throw new CardControlError("invalid_value");
  return { domain: "number", service: "set_value", data: { entity_id: entityId, value } };
}

/** Reported timer only: never invent a local countdown or a physical command. */
export function timerRemaining(timerState, operatingState) {
  for (const [state, attribute] of [[timerState, "remaining_seconds"], [operatingState, "timer_remaining_seconds"]]) {
    if (!isAvailable(state)) continue;
    const value = stateNumber(state?.attributes?.[attribute]);
    if (value !== null && Number.isSafeInteger(value) && value >= 0) return value;
  }
  return null;
}
