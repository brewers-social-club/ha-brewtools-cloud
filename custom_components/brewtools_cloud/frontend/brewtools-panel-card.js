/**
 * Brewtools B150 Pro manual panel for Home Assistant.
 * Copyright (c) 2026 Brewers Social Club. MIT License.
 * Device state and writes use Home Assistant's authenticated connection only.
 */
import {
  resolveEntities, stateNumber, boolState, isAvailable, temperatureUnit,
  convertTemperature, numberConstraints, buildServiceCall, timerRemaining,
} from "./brewtools-card-utils.js?v=0.2.3";
import { STYLES } from "./brewtools-panel-styles.js?v=0.2.3";

const VERSION = "0.2.3";
const COMMAND_TIMEOUT_MS = 120000;
const STATE_SYNC_TIMEOUT_MS = 15000;
const FONT_URL = new URL("./assets/teko-latin-600.woff", import.meta.url).href;
if (typeof FontFace !== "undefined" && !Array.from(document.fonts).some(f => f.family === "Brewtools Panel")) {
  const face = new FontFace("Brewtools Panel", "url(" + JSON.stringify(FONT_URL) + ")", {weight: "600", display: "swap"});
  document.fonts.add(face);
  face.load().catch(() => { /* The system condensed font remains usable. */ });
}
const svg = body => '<svg viewBox="0 0 64 64" aria-hidden="true" fill="none" xmlns="http://www.w3.org/2000/svg">' + body + "</svg>";
const ICONS = {
  snow: svg('<g stroke="currentColor" stroke-width="2.7" stroke-linecap="round" stroke-linejoin="round"><path d="M32 5v54M9 18l46 28M9 46l46-28M25 10l7 6 7-6M25 54l7-6 7 6M10 26l9-2-2-9M54 38l-9 2 2 9M17 49l2-9-9-2M47 15l-2 9 9 2"/></g>'),
  mash: svg('<path d="M20 53h24M25 53V36L14 17h36L39 36v17M20 25h24M25 6l4 5m10-5-4 5" stroke="currentColor" stroke-width="3" stroke-linejoin="round"/><path d="M31 19v13" stroke="currentColor" stroke-width="2"/>'),
  timer: svg('<circle cx="32" cy="36" r="20" stroke="currentColor" stroke-width="3"/><path d="M25 7h14M32 7v9M46 15l5 5M32 23v14l9 5" stroke="currentColor" stroke-width="3" stroke-linecap="round"/>'),
  gears: svg('<g fill="currentColor"><path d="M23 7l4 1 1 6 5 3 6-2 3 4-4 5v6l4 5-3 4-6-2-5 3-1 6-5 1-3-5-6-2-5 3-4-4 3-5-1-6-5-3 1-5 6-1 3-5-2-6 4-3 5 4zm0 12a8 8 0 100 16 8 8 0 000-16z"/><path d="M47 30l4 2v4l4 3 4-1 2 4-3 3v5l3 3-2 4-4-1-4 3v4l-4 2-3-3-5-1-3 2-3-3 2-4-1-4-3-3 2-4h4l3-4-1-4 4-2 3 3zm0 11a6 6 0 100 12 6 6 0 000-12z"/></g>'),
  home: svg('<path d="M7 29L32 7l25 22-5 6-5-4v25H18V31l-6 5z" fill="currentColor"/>'),
  heat: svg('<g stroke="currentColor" stroke-width="3" fill="none"><path d="M16 53h32M22 47c12-12-7-17 1-31M32 47c12-12-7-17 1-31M42 47c12-12-7-17 1-31"/></g><path d="M19 18l4-11 4 11M29 18l4-11 4 11M39 18l4-11 4 11" fill="currentColor"/>'),
  pump: svg('<g stroke="currentColor" stroke-width="2.6"><path d="M1 29h15m-15 6h15m33-6h10m-10 6h10"/><circle cx="32" cy="32" r="16"/><path d="M31 20v10l-8 7 7 3 7-10 5 4 5-1M55 25l8 7-8 7" stroke-linejoin="round"/></g>'),
};
const LOGO = '<svg viewBox="0 0 108 84" aria-hidden="true"><path fill="currentColor" d="M36 0h36c22 0 33 11 33 25 0 9-5 16-12 20 9 4 15 11 15 20 0 13-11 19-30 19H0V33h27v18H18v15h58c8 0 12-3 12-8s-4-8-12-8H39V32h31c8 0 12-3 12-8 0-4-4-7-12-7H36z"/></svg>';

const MARKUP = [
  '<ha-card><div class="instrument" id="instrument" aria-busy="false">',
  '<div class="logo" title="Brewtools — panneau communautaire">' + LOGO + '</div>',
  '<section class="reading"><h2 class="caption">TEMPÉRATURE - <button class="source source-button" id="source-button" data-action="sensor" title="Choisir la sonde de régulation" disabled><span id="source-name">SONDE</span></button></h2>',
  '<button class="temperature-button" data-action="readings" title="Voir les températures"><span class="temperature"><span id="main-value">—</span><span class="unit">°C</span></span></button><span class="regulation-note" id="regulation-note" hidden></span></section>',
  '<section class="target" id="target-box"><h2 class="caption">TEMPÉRATURE CIBLE</h2><button data-action="target" id="target-button" disabled title="Régler la consigne">',
  '<span class="temperature"><span id="target-value">—</span><span class="unit">°C</span></span></button></section>',
  '<section class="auxiliary"><h2 class="caption" id="aux-caption">MINUTERIE</h2><div class="aux-value timer" id="aux-value"><span id="aux-number">—:—</span><span class="small-unit" id="aux-unit">min</span></div></section>',
  '<section class="mode-box"><h2 class="caption">RÉGULATION CHAUFFE</h2><button id="mode-button" class="mode-button" data-action="mode" disabled title="Choisir la régulation"><span id="mode-name">—</span><span class="pid" id="pid">PID</span></button></section>',
  '<button class="side-button cycle" data-action="cycle" id="cycle-button" title="Afficher la température de retour">' + ICONS.snow + '</button>',
  '<button class="side-button settings" data-action="readings" title="Températures et état du B150">' + ICONS.gears + '</button>',
  '<button class="side-button home" data-action="home" title="Revenir à la vue principale du panneau">' + ICONS.home + '</button>',
  '<div class="control-row heater-row"><div class="row-icon">' + ICONS.heat + '</div>',
  '<button class="row-percentage" data-action="heater-value" id="heater-percentage" disabled title="Régler le pourcentage de chauffe">— %</button>',
  '<button class="toggle unknown" id="heater-toggle" data-action="heater-toggle" aria-label="Chauffe" aria-pressed="mixed" disabled></button>',
  '<div class="slider-wrap off" id="heater-slider-wrap" data-adjustable="false"><input class="slider" id="heater-slider" type="range" min="0" max="100" step="1" value="0" aria-label="Puissance de chauffe en pourcentage" disabled><span class="draft" id="heater-draft" hidden></span></div></div>',
  '<div class="control-row pump-row"><div class="row-icon">' + ICONS.pump + '</div>',
  '<button class="row-percentage" data-action="pump-value" id="pump-percentage" disabled title="Régler le pourcentage de pompe">— %</button>',
  '<button class="toggle unknown" id="pump-toggle" data-action="pump-toggle" aria-label="Pompe" aria-pressed="mixed" disabled></button>',
  '<div class="slider-wrap off" id="pump-slider-wrap" data-adjustable="true"><input class="slider" id="pump-slider" type="range" min="0" max="100" step="1" value="0" aria-label="Vitesse de pompe en pourcentage" disabled><span class="draft" id="pump-draft" hidden></span></div></div>',
  '<div class="setup-message" id="setup-message"><strong id="setup-title">BREWTOOLS B150 PRO</strong><span id="setup-detail">Connexion à Home Assistant…</span><select id="device-choice" aria-label="Choisir le B150" hidden></select></div>',
  '<div class="overlay" id="overlay" hidden><div class="dialog" id="dialog" role="dialog" aria-modal="true" aria-labelledby="dialog-title"></div></div>',
  '</div><div class="status-bar" id="status-bar"><div class="status-main"><span class="status-dot" id="status-dot"></span><span class="status-text" id="status-text">Connexion…</span></div><span class="status-right" id="status-right"></span></div>',
  '<div class="error-bar" id="error-bar" role="alert" hidden><span id="error-text"></span><button data-action="dismiss-error" aria-label="Fermer le message">×</button></div>',
  '<div class="loading-overlay" id="loading-overlay" role="status" aria-live="polite" aria-atomic="true" aria-labelledby="loading-title" aria-describedby="loading-detail" tabindex="-1" hidden><div class="loading-panel"><span class="loading-spinner" aria-hidden="true"></span><strong id="loading-title">Mise à jour du B150</strong><span id="loading-detail">Envoi de la commande…</span><small>Le panneau se réactive après réception de l’état confirmé.</small></div></div></ha-card>',
].join("");

const labels = {auto: "AUTO", mash: "EMPÂTAGE", manual: "MANUEL"};
const sensorLabels = {tank: "Cuve (Tank)", pump: "Pompe (Pump)"};
const controlLabels = {heater: "Chauffe", pump: "Pompe", heater_percentage: "Puissance de chauffe", pump_percentage: "Vitesse de pompe", target_temperature: "Température cible", heater_mode: "Régulation", active_temperature_sensor: "Sonde de régulation"};
const readbackRoles = {
  heater: ["heater_active"], pump: ["pump_active"],
  heater_percentage: ["heater_percentage_reading"], pump_percentage: ["pump_percentage_reading"],
  target_temperature: ["target_temperature_reading", "target_temperature"],
  heater_mode: ["heater_mode", "operating_state"],
  active_temperature_sensor: ["active_temperature_sensor", "operating_state"],
};
const errors = {
  control_unavailable: "Commande indisponible. Vérifie le contrôle distant et le mode manuel du B150.",
  missing_control: "Cette commande n’a pas été trouvée pour le B150 sélectionné.",
  invalid_value: "La valeur saisie est hors de la plage autorisée.",
  invalid_constraints: "Les limites de ce réglage ne sont pas disponibles.",
  manual_mode_required: "Le réglage de puissance demande la régulation Manuel.",
  unsupported_control: "Cette commande n’est pas prise en charge.",
};

export class BrewtoolsPanelCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: "open"});
    this._aux = 0;
    this._draft = {};
    this._registry = null;
    this._registryRequested = false;
    this._pending = null;
    this._inFlight = null;
    this._preview = false;
    this._error = "";
  }

  setConfig(config) {
    if (!config || typeof config !== "object") throw new Error("Configuration Brewtools invalide.");
    if (config.device_id != null && typeof config.device_id !== "string") throw new Error("device_id doit être un identifiant d’appareil.");
    if (config.primary_sensor != null && !["auto", "tank", "pump"].includes(config.primary_sensor)) throw new Error("primary_sensor : auto, tank ou pump.");
    if (config.entities != null && (typeof config.entities !== "object" || Array.isArray(config.entities))) throw new Error("entities doit être une correspondance d’entités.");
    this._config = {...config, show_status: config.show_status !== false, primary_sensor: config.primary_sensor || "auto"};
    this._selectedDevice = null;
    this._build();
    this._refresh();
  }

  set hass(value) {
    this._hass = value;
    this._refresh();
    this._requestRegistry();
  }
  get hass() { return this._hass; }
  set preview(value) { this._preview = Boolean(value); this._refresh(); }
  get preview() { return this._preview; }

  connectedCallback() {
    this._build();
    this._refresh();
    this._requestRegistry();
    this._clock ??= setInterval(() => this._refresh(), 10000);
  }
  disconnectedCallback() {
    clearInterval(this._clock);
    this._clock = null;
    if (this._pending) this._finishPending(this._pending, "Le suivi de la commande a été interrompu. Vérifie l’état du B150 avant toute nouvelle action.");
  }

  static getConfigElement() { return document.createElement("brewtools-panel-card-editor"); }
  static getStubConfig() { return {type: "custom:brewtools-panel-card", show_status: true}; }
  getCardSize() { return 10; }
  getGridOptions() { return {columns: "full", rows: "auto", min_columns: 12}; }

  _build() {
    if (this._built) return;
    this._built = true;
    const style = document.createElement("style");
    style.textContent = STYLES;
    this.shadowRoot.append(style);
    const container = document.createElement("div");
    container.innerHTML = MARKUP;
    this.shadowRoot.append(...container.childNodes);
    for (const type of ["click", "input", "change", "pointerdown"]) {
      this.shadowRoot.addEventListener(type, event => {
        if (!this._pending) return;
        event.preventDefault();
        event.stopImmediatePropagation();
      }, {capture: true});
    }
    this.shadowRoot.addEventListener("click", event => {
      const button = event.target.closest("button[data-action]");
      if (button && !button.disabled) this._action(button.dataset.action, button);
    });
    this.shadowRoot.addEventListener("keydown", event => this._keyDown(event));
    this._el("device-choice").addEventListener("change", event => {
      if (this._pending) return;
      this._selectedDevice = event.target.value || null;
      this._refresh();
    });
    for (const row of ["heater", "pump"]) {
      const slider = this._el(row + "-slider");
      slider.addEventListener("input", () => {
        if (slider.disabled) return;
        this._draft[row] = Number(slider.value);
        this._paintDraft(row);
      });
      slider.addEventListener("change", () => {
        const value = Number(slider.value);
        delete this._draft[row];
        this._send(row + "_percentage", value);
      });
      slider.addEventListener("pointercancel", () => {
        delete this._draft[row];
        this._refresh();
      });
    }
  }

  _el(id) { return this.shadowRoot.getElementById(id); }
  _text(id, value) { const el = this._el(id); if (el) el.textContent = value; }
  _state(role) { return this._hass?.states?.[this._mapping?.[role]]; }

  async _requestRegistry() {
    if (!this._hass?.callWS || this._registryRequested) return;
    this._registryRequested = true;
    try {
      const registry = await this._hass.callWS({type: "config/entity_registry/list"});
      if (Array.isArray(registry)) this._registry = registry;
      this._refresh();
    } catch {
      // The display registry still works; explicit entity mapping is also supported.
    }
  }

  _connected() { return this._hass?.connected !== false && this._hass?.connection?.connected !== false; }
  _fresh() {
    if (!this._connected()) return false;
    const last = this._state("last_seen");
    if (!last) return true;
    if (!isAvailable(last)) return false;
    const stamp = Date.parse(last.state);
    const age = Date.now() - stamp;
    return Number.isFinite(stamp) && age >= -30000 && age <= 180000;
  }
  _temperature(role) {
    const state = this._state(role);
    if (!this._fresh()) return null;
    return convertTemperature(stateNumber(state), temperatureUnit(state), "°C");
  }
  _mode() {
    const state = this._state("heater_mode");
    if (isAvailable(state) && Object.hasOwn(labels, state.state)) return state.state;
    const fallback = this._state("operating_state")?.attributes?.heater_control_mode;
    return Object.hasOwn(labels, fallback) ? fallback : null;
  }
  _regulationSource() {
    const state = this._state("active_temperature_sensor");
    if (isAvailable(state) && Object.hasOwn(sensorLabels, state.state)) return state.state;
    const source = this._state("operating_state")?.attributes?.active_temperature_source;
    return Object.hasOwn(sensorLabels, source) ? source : null;
  }
  _source() {
    if (this._config?.primary_sensor !== "auto") return this._config.primary_sensor;
    return this._regulationSource();
  }
  _can(role, requestedValue) {
    if (!this._hass || !this._mapping || this._pending || this._inFlight || this._preview || !this._fresh()) return false;
    const state = this._state(role);
    let value;
    if (requestedValue !== undefined) value = requestedValue;
    else if (role === "heater" || role === "pump") value = true;
    else if (role === "heater_mode") value = this._mode() || "auto";
    else if (role === "active_temperature_sensor") value = state?.state;
    else if (role === "target_temperature") {
      const current = this._temperature(role);
      value = current === null ? 68 : Number(current.toFixed(1));
    }
    else value = stateNumber(state) ?? 0;
    try {
      buildServiceCall(role, value, this._hass.states, this._mapping);
      return true;
    } catch { return false; }
  }

  _refresh() {
    if (!this._built || !this._config) return;
    this._el("status-bar").hidden = !this._config.show_status;
    this._paintBusy();
    if (!this._hass) return;
    const resolved = resolveEntities({
      hass: this._hass, registry: this._registry,
      deviceId: this._selectedDevice || this._config.device_id,
      overrides: this._config.entities,
    });
    this._resolved = resolved;
    this._mapping = resolved.mapping;
    const hasData = Object.keys(this._mapping).length > 0;
    const setup = this._el("setup-message");
    setup.hidden = hasData && !resolved.ambiguous;
    if (!setup.hidden) {
      this._text("setup-title", resolved.ambiguous ? "CHOISIR LE B150" : "BREWTOOLS B150 PRO");
      this._text("setup-detail", resolved.ambiguous
        ? "Plusieurs appareils sont disponibles. Sélectionne celui à afficher."
        : "Ajoute l’intégration Brewtools Cloud, puis sélectionne l’appareil dans les options de la carte.");
      const select = this._el("device-choice");
      select.hidden = !resolved.ambiguous;
      const key = resolved.candidates.join("|");
      if (select.dataset.options !== key) {
        select.dataset.options = key;
        select.replaceChildren(new Option("Sélectionner un appareil…", ""));
        for (const id of resolved.candidates) {
          const device = this._hass.devices?.[id];
          select.append(new Option(device?.name_by_user || device?.name || "Brewtools " + id.slice(0, 6), id));
        }
      }
    }
    const source = this._source();
    const regulation = this._regulationSource();
    this._text("source-name", source === "tank" ? "CUVE" : source === "pump" ? "POMPE" : "SONDE");
    const sourceButton = this._el("source-button");
    sourceButton.disabled = !this._can("active_temperature_sensor");
    sourceButton.title = regulation ? "Choisir la sonde de régulation · actuellement : " + sensorLabels[regulation] : "Sonde de régulation inconnue";
    sourceButton.setAttribute("aria-label", sourceButton.title);
    const note = this._el("regulation-note");
    note.hidden = this._config.primary_sensor === "auto" || source === regulation;
    note.textContent = "Régulation : " + (regulation === "tank" ? "cuve" : regulation === "pump" ? "pompe" : "inconnue");
    const actual = source ? this._temperature(source + "_temperature") : null;
    this._text("main-value", actual === null ? "—" : actual.toFixed(1).replace(".", ","));
    const target = this._temperature("target_temperature_reading") ?? this._temperature("target_temperature");
    this._text("target-value", target === null ? "—" : this._formatTarget(target));
    const mode = this._mode();
    this._el("target-box").hidden = mode === "manual";
    this._el("target-button").disabled = !this._can("target_temperature");
    this._text("mode-name", labels[mode] || "—");
    this._el("pid").hidden = mode !== "auto" && mode !== "mash";
    this._el("mode-button").classList.toggle("compact", mode === "mash" || mode === "manual");
    this._el("mode-button").disabled = !this._can("heater_mode");
    this._paintAuxiliary();
    this._paintRow("heater");
    this._paintRow("pump");
    this._paintStatus();
    this._el("error-bar").hidden = !this._error;
    this._text("error-text", this._error);
    if (this._dialogType === "readings") this._paintReadings();
    if (this._dialogType === "sensor") this._paintSensorChoices();
    this._checkPending();
  }

  _formatTarget(value) { return Number.isInteger(value) ? String(value) : value.toFixed(1).replace(".", ","); }
  _paintAuxiliary() {
    const icons = [ICONS.snow, ICONS.mash, ICONS.timer];
    const names = ["Afficher la température de retour", "Afficher la température d’empâtage", "Afficher la minuterie"];
    this._el("cycle-button").innerHTML = icons[this._aux];
    this._el("cycle-button").title = names[this._aux];
    this._el("cycle-button").setAttribute("aria-label", names[this._aux]);
    if (this._aux === 0) {
      const seconds = this._fresh() ? timerRemaining(this._state("timer_running"), this._state("operating_state")) : null;
      this._text("aux-caption", "MINUTERIE");
      this._text("aux-number", seconds === null ? "—:—" : String(Math.floor(seconds / 60)).padStart(2, "0") + ":" + String(seconds % 60).padStart(2, "0"));
      this._text("aux-unit", "min");
      this._el("aux-value").title = "Temps reçu du B150. Réglage de la minuterie sur la cuve.";
    } else {
      const value = this._temperature(this._aux === 1 ? "return_temperature" : "mash_temperature");
      this._text("aux-caption", this._aux === 1 ? "TEMPÉRATURE RETOUR" : "TEMPÉRATURE EMPÂTAGE");
      this._text("aux-number", value === null ? "—" : value.toFixed(1).replace(".", ","));
      this._text("aux-unit", "°C");
      this._el("aux-value").title = value === null ? "Sonde absente ou donnée indisponible" : "Température mesurée";
    }
  }

  _paintDraft(row) {
    const value = this._draft[row];
    const wrap = this._el(row + "-slider-wrap");
    const active = Number.isFinite(value);
    wrap.classList.toggle("dragging", active);
    this._el(row + "-draft").hidden = !active;
    if (active) {
      wrap.style.setProperty("--level", Math.max(0, Math.min(100, value)) + "%");
      this._text(row + "-draft", value + " %");
    }
  }

  _paintRow(row) {
    const percent = this._fresh() ? stateNumber(this._state(row + "_percentage_reading")) : null;
    const on = this._fresh() ? boolState(this._state(row + "_active")) : null;
    this._text(row + "-percentage", percent === null ? "— %" : Math.round(percent) + " %");
    const adjustable = row === "pump" || this._mode() === "manual";
    const toggle = this._el(row + "-toggle");
    toggle.classList.toggle("on", on === true);
    toggle.classList.toggle("unknown", on === null);
    toggle.classList.toggle("pending", this._pending?.role === row);
    toggle.setAttribute("aria-pressed", on === null ? "mixed" : String(on));
    toggle.setAttribute("aria-label", (row === "heater" ? "Chauffe" : "Pompe") + " : " + (on === null ? "état inconnu" : on ? "en marche, appuyer pour arrêter" : "arrêtée, appuyer pour démarrer"));
    toggle.disabled = !this._can(row) || on === null;
    const canAdjust = this._can(row + "_percentage") && adjustable;
    const input = this._el(row + "-slider");
    input.disabled = !canAdjust;
    this._el(row + "-percentage").disabled = !canAdjust;
    const wrap = this._el(row + "-slider-wrap");
    wrap.dataset.adjustable = String(adjustable);
    wrap.classList.toggle("off", on !== true);
    if (!Object.hasOwn(this._draft, row)) {
      input.value = String(percent ?? 0);
      wrap.style.setProperty("--level", Math.max(0, Math.min(100, percent ?? 0)) + "%");
    }
    this._paintDraft(row);
  }

  _paintStatus() {
    const fresh = this._fresh();
    const online = boolState(this._state("online")) === true && fresh;
    const remote = boolState(this._state("remote_control_enabled"));
    const window = this._state("operating_state")?.attributes?.current_window;
    let message = this._config.name || "B150 PRO";
    let warning = false;
    if (this._preview) message = "Aperçu de la carte · commandes inactives";
    else if (this._pending) message = controlLabels[this._pending.role] + " · confirmation du B150…";
    else if (this._inFlight) { message = "Commande toujours en cours · vérifie l’état du B150"; warning = true; }
    else if (!this._connected()) { message = "Connexion à Home Assistant interrompue"; warning = true; }
    else if (!online) { message = fresh ? "B150 hors ligne · commandes indisponibles" : "Données périmées · commandes indisponibles"; warning = true; }
    else if (remote === false) { message = "Commande distante désactivée · à réactiver sur le B150"; warning = true; }
    else if (remote !== true) { message = "Autorisation de commande distante indisponible"; warning = true; }
    else if (window != null && window !== 2) { message += " · ouvrir le mode manuel sur la cuve"; warning = true; }
    else if (!this._can("pump") && !this._can("heater")) { message += " · surveillance"; warning = true; }
    else message += " · mode manuel";
    this._text("status-text", message);
    const dot = this._el("status-dot");
    dot.classList.toggle("online", online && !warning);
    dot.classList.toggle("warning", warning);
    const stamp = Date.parse(this._state("last_seen")?.state);
    this._text("status-right", Number.isFinite(stamp) ? "Reçu à " + new Date(stamp).toLocaleTimeString("fr-FR", {hour: "2-digit", minute: "2-digit", second: "2-digit"}) : "");
  }

  _action(action, button) {
    if (this._pending) return;
    if (action === "cycle") { this._aux = (this._aux + 1) % 3; this._refresh(); }
    else if (action === "home") { this._aux = 0; this._closeDialog(); this._refresh(); }
    else if (action === "readings") this._openReadings(button);
    else if (action === "sensor") this._openSensor(button);
    else if (action === "target") this._openKeypad("target_temperature", button);
    else if (action === "heater-value") this._openKeypad("heater_percentage", button);
    else if (action === "pump-value") this._openKeypad("pump_percentage", button);
    else if (action === "mode") this._openMode(button);
    else if (action === "heater-toggle" || action === "pump-toggle") {
      const row = action.split("-")[0];
      const current = boolState(this._state(row + "_active"));
      if (current !== null) this._send(row, !current);
    } else if (action === "dismiss-error") { this._error = ""; this._refresh(); }
  }

  async _send(role, value) {
    if (this._pending || this._inFlight || this._preview) return;
    let pending;
    try {
      if (!this._fresh()) throw Object.assign(new Error("Données périmées : vérifie la connexion du B150."), {code: "control_unavailable"});
      const call = buildServiceCall(role, value, this._hass?.states || {}, this._mapping || {});
      if (role === "active_temperature_sensor" && value === this._state(role)?.state) {
        this._closeDialog();
        return;
      }
      const keys = new Set([role, ...(readbackRoles[role] || []), "last_seen", "online"]);
      pending = {
        role, value, serviceSucceeded: false,
        deviceId: this._resolved?.selected,
        mapping: Object.fromEntries([...keys].map(key => [key, this._mapping[key]])),
        before: this._readback(role),
        lastSeen: Date.parse(this._state("last_seen")?.state),
        focusTarget: this._dialogType ? this._opener : this.shadowRoot.activeElement,
        timer: null, frame: null,
      };
      pending.alreadyDisplayed = this._readbackMatches(role, pending.before, value);
      this._pending = pending;
      this._inFlight = pending;
      this._error = "";
      this._closeDialog(false);
      this._refresh();
      this._el("loading-overlay").focus({preventScroll: true});
      this._armPending(pending, COMMAND_TIMEOUT_MS,
        "La commande n’a pas été confirmée à temps. Vérifie l’état du B150 avant toute nouvelle action. Aucune commande n’a été renvoyée.");
      await this._hass.callService(call.domain, call.service, call.data);
      if (this._pending === pending) {
        pending.serviceSucceeded = true;
        this._armPending(pending, STATE_SYNC_TIMEOUT_MS,
          "Le B150 a confirmé la commande, mais son état actualisé n’est pas encore affiché. Vérifie la connexion à Home Assistant. Aucune commande n’a été renvoyée.");
      }
    } catch (error) {
      const message = errors[error?.code] || error?.message || "La commande n’a pas pu être confirmée. Vérifie l’état de la cuve.";
      if (pending) this._finishPending(pending, message);
      else this._error = message;
    } finally {
      if (pending && this._inFlight === pending) this._inFlight = null;
      this._refresh();
    }
  }

  _readback(role) {
    if (!this._fresh()) return null;
    if (role === "heater" || role === "pump") return boolState(this._state(role + "_active"));
    if (role === "heater_percentage" || role === "pump_percentage") return stateNumber(this._state(role + "_reading"));
    if (role === "target_temperature") return this._temperature("target_temperature_reading") ?? this._temperature(role);
    if (role === "heater_mode") return this._mode();
    if (role === "active_temperature_sensor") return this._regulationSource();
    return null;
  }

  _readbackMatches(role, actual, desired) {
    if (actual === null || actual === undefined) return false;
    // Match the displayed 0.1°C value, including HA's rounding of Fahrenheit states.
    if (role === "target_temperature") return Number.isFinite(actual) && actual.toFixed(1) === desired.toFixed(1);
    return actual === desired;
  }

  _canConfirm(pending) {
    if (!pending.serviceSucceeded || !this._fresh() || this._resolved?.selected !== pending.deviceId) return false;
    if (Object.entries(pending.mapping).some(([role, id]) => this._mapping?.[role] !== id)) return false;
    if (this._mapping?.online && boolState(this._state("online")) !== true) return false;
    const actual = this._readback(pending.role);
    if (!this._readbackMatches(pending.role, actual, pending.value)) return false;
    // A successful backend pre-read may be a no-op; HA then emits no state change.
    if (pending.alreadyDisplayed) return true;
    if (Number.isFinite(pending.lastSeen)) {
      const received = Date.parse(this._state("last_seen")?.state);
      return Number.isFinite(received) && received > pending.lastSeen;
    }
    // Without a telemetry timestamp, only the relevant displayed value can confirm.
    return actual !== pending.before;
  }

  _armPending(pending, milliseconds, message) {
    clearTimeout(pending.timer);
    pending.timer = setTimeout(() => this._finishPending(pending, message), milliseconds);
  }

  _checkPending() {
    const pending = this._pending;
    if (!pending) return;
    if (!this._connected()) {
      this._finishPending(pending, "Connexion à Home Assistant interrompue pendant la commande. Vérifie l’état du B150 avant toute nouvelle action.");
      return;
    }
    if (!this._canConfirm(pending)) {
      if (pending.frame !== null) cancelAnimationFrame(pending.frame);
      pending.frame = null;
      return;
    }
    if (pending.frame !== null) return;
    // The new readback has been painted by _refresh; release on the next frame.
    pending.frame = requestAnimationFrame(() => {
      pending.frame = null;
      if (this._pending === pending && this._canConfirm(pending)) this._finishPending(pending);
    });
  }

  _finishPending(pending, message = "") {
    if (this._pending !== pending) return;
    clearTimeout(pending.timer);
    if (pending.frame !== null) cancelAnimationFrame(pending.frame);
    const restoreFocus = this.shadowRoot.activeElement === this._el("loading-overlay");
    this._pending = null;
    this._draft = {};
    if (message) this._error = message;
    this._refresh();
    if (restoreFocus && this.isConnected) {
      const target = pending.focusTarget;
      if (target?.isConnected && !target.disabled && !target.closest("[inert]")) target.focus({preventScroll: true});
      else this._el("cycle-button").focus({preventScroll: true});
    }
  }

  _paintBusy() {
    const busy = Boolean(this._pending);
    this._el("loading-overlay").hidden = !busy;
    for (const id of ["instrument", "status-bar", "error-bar"]) this._el(id).inert = busy;
    this._el("instrument").setAttribute("aria-busy", String(busy));
    if (busy) this._text("loading-detail", this._pending.serviceSucceeded
      ? "Confirmation reçue · actualisation de l’écran…"
      : controlLabels[this._pending.role] + " · envoi et confirmation…");
  }

  _openDialog(type, className, body, opener) {
    if (this._pending) return;
    this._dialogType = type;
    this._opener = opener || this.shadowRoot.activeElement;
    const dialog = this._el("dialog");
    dialog.className = "dialog " + className;
    dialog.innerHTML = body;
    this._el("overlay").hidden = false;
    dialog.querySelector(".close-dialog")?.addEventListener("click", () => this._closeDialog());
    requestAnimationFrame(() => (dialog.querySelector("input,button:not(.close-dialog)") || dialog).focus());
  }
  _closeDialog(restoreFocus = true) {
    if (!this._built) return;
    this._el("overlay").hidden = true;
    this._dialogType = null;
    this._padRole = null;
    if (restoreFocus) this._opener?.focus?.();
  }
  _heading(title) {
    return '<div class="dialog-heading"><span id="dialog-title">' + title + '</span><button class="close-dialog" aria-label="Fermer">×</button></div>';
  }

  _openKeypad(role, opener) {
    if (!this._can(role)) return;
    const constraints = numberConstraints(this._state(role), role);
    const value = role === "target_temperature" ? this._temperature(role) : stateNumber(this._state(role));
    this._padRole = role;
    const range = this._formatTarget(constraints.min) + "… " + this._formatTarget(constraints.max) + (role === "target_temperature" ? " °C" : " %");
    const keys = [["7", ""], ["8", ""], ["9", ""], ["⌫", "muted"], ["4", ""], ["5", ""], ["6", ""], ["C", "muted"], ["1", ""], ["2", ""], ["3", ""], ["OK", "enter"], [",", ""], ["0", "zero"]];
    const body = this._heading(range)
      + '<input class="keypad-input" id="keypad-input" aria-label="Valeur du réglage" inputmode="decimal" autocomplete="off">'
      + '<div class="keys">' + keys.map(([label, klass]) => '<button class="key ' + klass + '" data-key="' + label + '">' + label + '</button>').join("") + '</div>'
      + '<div class="pad-error" id="pad-error" role="alert" hidden></div>';
    this._openDialog("keypad", "keypad", body, opener);
    this._padRole = role;
    const input = this._el("keypad-input");
    input.value = value === null ? "" : this._formatTarget(value);
    let replace = true;
    input.addEventListener("input", () => {
      input.value = input.value.replace(".", ",").slice(0, 12);
      replace = false;
      input.setAttribute("aria-invalid", "false");
      this._el("pad-error").hidden = true;
    });
    requestAnimationFrame(() => input.select());
    this._el("dialog").querySelectorAll("[data-key]").forEach(key => key.addEventListener("click", () => {
      const keyValue = key.dataset.key;
      if (keyValue === "OK") return this._submitPad();
      if (keyValue === "C") input.value = "";
      else if (keyValue === "⌫") input.value = input.value.slice(0, -1);
      else {
        if (replace) input.value = "";
        if (!(keyValue === "," && /[.,]/.test(input.value))) input.value = (input.value + keyValue).slice(0, 6);
      }
      replace = false;
      input.setAttribute("aria-invalid", "false");
      this._el("pad-error").hidden = true;
    }));
  }

  _submitPad() {
    if (this._pending || this._inFlight) return;
    const input = this._el("keypad-input");
    const role = this._padRole;
    const raw = input.value.trim().replace(",", ".");
    const value = /^(?:\d+(?:\.\d*)?|\.\d+)$/.test(raw) ? Number(raw) : NaN;
    try {
      buildServiceCall(role, value, this._hass.states, this._mapping);
      this._send(role, value);
    } catch (error) {
      input.setAttribute("aria-invalid", "true");
      this._text("pad-error", errors[error?.code] || "Valeur invalide.");
      this._el("pad-error").hidden = false;
    }
  }

  _openMode(opener) {
    if (!this._can("heater_mode")) return;
    const names = {auto: "AUTO", mash: "EMPÂTAGE", manual: "MANUEL"};
    const descriptions = {auto: "Régulation automatique de la température.", mash: "Régulation avec la limite de puissance d’empâtage.", manual: "Réglage direct de la puissance de chauffe."};
    const body = this._heading("RÉGULATION CHAUFFE") + '<div class="menu-list">'
      + Object.keys(names).map(mode => '<button class="menu-choice ' + (this._mode() === mode ? "active" : "") + '" data-mode="' + mode + '">' + names[mode] + '<small>' + descriptions[mode] + '</small></button>').join("") + '</div>';
    this._openDialog("mode", "menu", body, opener);
    this._el("dialog").querySelectorAll("[data-mode]").forEach(button => button.addEventListener("click", () => this._send("heater_mode", button.dataset.mode)));
  }

  _openSensor(opener) {
    if (!this._can("active_temperature_sensor")) return;
    const descriptions = {tank: "Température mesurée dans la cuve.", pump: "Température mesurée à la pompe."};
    const body = this._heading("Sonde de régulation")
      + '<p class="info-note">En Auto ou Empâtage, la température de cette sonde est comparée à la consigne.</p>'
      + '<div class="menu-list">' + Object.keys(sensorLabels).map(source => '<button class="menu-choice sensor-choice" data-source="' + source + '" aria-pressed="false">' + sensorLabels[source] + '<small>' + descriptions[source] + '</small></button>').join("") + '</div>';
    this._openDialog("sensor", "menu", body, opener);
    this._el("dialog").querySelectorAll("[data-source]").forEach(button => button.addEventListener("click", () => {
      if (!button.disabled) this._send("active_temperature_sensor", button.dataset.source);
    }));
    this._paintSensorChoices();
  }

  _paintSensorChoices() {
    const current = this._state("active_temperature_sensor")?.state;
    this._el("dialog").querySelectorAll("[data-source]").forEach(button => {
      const selected = current === button.dataset.source;
      button.classList.toggle("active", selected);
      button.setAttribute("aria-pressed", String(selected));
      button.disabled = !this._can("active_temperature_sensor", button.dataset.source);
    });
  }

  _openReadings(opener) {
    const cells = [["tank_temperature", "CUVE"], ["pump_temperature", "POMPE"], ["return_temperature", "RETOUR"], ["mash_temperature", "EMPÂTAGE"]];
    const body = this._heading("TEMPÉRATURES & ÉTAT") + '<div class="info-grid">'
      + cells.map(([role, label]) => '<div class="info-cell"><div class="info-label">' + label + '</div><div class="info-value" id="info-' + role + '">—</div></div>').join("")
      + '</div><div class="info-note" id="info-source"></div><div class="info-note" id="info-firmware"></div><div class="info-note" id="info-remote"></div>'
      + '<div class="info-note">La minuterie se règle sur la cuve. Les pourcentages indiquent les réglages, pas une mesure électrique ni un débit.</div>';
    this._openDialog("readings", "menu", body, opener);
    this._paintReadings();
  }
  _paintReadings() {
    for (const role of ["tank_temperature", "pump_temperature", "return_temperature", "mash_temperature"]) {
      const value = this._temperature(role);
      this._text("info-" + role, value === null ? "—" : value.toFixed(1).replace(".", ",") + " °C");
    }
    const source = this._regulationSource();
    this._text("info-source", source === "tank" ? "Sonde de régulation : cuve." : source === "pump" ? "Sonde de régulation : pompe." : "Sonde de régulation non indiquée par le Cloud.");
    const firmware = this._state("firmware");
    this._text("info-firmware", isAvailable(firmware) ? "Version logicielle " + firmware.state : "Version logicielle indisponible");
    const remote = boolState(this._state("remote_control_enabled"));
    this._text("info-remote", remote === true ? "Commande distante activée sur le B150." : remote === false
      ? "Commande distante désactivée : réactive-la sur le B150."
      : "État de la commande distante indisponible.");
  }

  _keyDown(event) {
    if (this._pending) {
      if (event.key !== "Tab") { event.preventDefault(); event.stopPropagation(); }
      return;
    }
    if (this._el("overlay")?.hidden !== false) return;
    if (event.key === "Escape") { event.preventDefault(); this._closeDialog(); return; }
    if (event.key === "Enter" && this._dialogType === "keypad" && event.target.tagName === "INPUT") {
      event.preventDefault();
      this._submitPad();
      return;
    }
    if (event.key !== "Tab") return;
    const items = Array.from(this._el("dialog").querySelectorAll("button:not(:disabled),input:not(:disabled),select:not(:disabled)")).filter(el => !el.hidden && el.offsetParent !== null);
    if (!items.length) return;
    const first = items[0], last = items[items.length - 1], active = this.shadowRoot.activeElement;
    if (event.shiftKey && active === first) { event.preventDefault(); last.focus(); }
    else if (!event.shiftKey && active === last) { event.preventDefault(); first.focus(); }
  }
}

class BrewtoolsPanelCardEditor extends HTMLElement {
  constructor() { super(); this.attachShadow({mode: "open"}); }
  setConfig(config) { this._config = {...config}; this._render(); }
  set hass(value) { this._hass = value; this._render(); }
  _render() {
    if (!this._config || !this._hass) return;
    const resolved = resolveEntities({hass: this._hass});
    const oldFocus = this.shadowRoot.activeElement?.id;
    this.shadowRoot.innerHTML = '<style>:host{display:block;color:var(--primary-text-color);font:14px/1.5 system-ui}label{display:block;margin:16px 0 6px}select,input[type=text]{box-sizing:border-box;width:100%;padding:12px;border:1px solid var(--divider-color,#aaa);border-radius:8px;color:var(--primary-text-color);background:var(--card-background-color,#fff);font:inherit}p{color:var(--secondary-text-color);font-size:13px}.check{display:flex;align-items:center;gap:8px}.check input{width:18px;height:18px}</style>'
      + '<p>Panneau manuel du B150 Pro, en français. Si un seul appareil Brewtools est présent, il est sélectionné automatiquement.</p>'
      + '<label for="device">Appareil Brewtools</label><select id="device"><option value="">Détection automatique</option></select>'
      + '<label for="name">Nom affiché</label><input id="name" type="text" placeholder="B150 PRO">'
      + '<label for="source">Température principale</label><select id="source"><option value="auto">Sonde de régulation du B150</option><option value="tank">Afficher la cuve</option><option value="pump">Afficher la pompe</option></select>'
      + '<p>Ce choix modifie seulement l’affichage. Il ne change pas la sonde de régulation sur la cuve.</p>'
      + '<label class="check"><input id="status" type="checkbox"> Afficher la barre d’état sous l’écran</label>';
    const device = this.shadowRoot.getElementById("device");
    const candidates = new Set(resolved.candidates);
    if (this._config.device_id) candidates.add(this._config.device_id);
    for (const id of candidates) {
      const info = this._hass.devices?.[id];
      device.append(new Option(info?.name_by_user || info?.name || "Brewtools " + id.slice(0, 6), id));
    }
    device.value = this._config.device_id || "";
    const name = this.shadowRoot.getElementById("name");
    name.value = this._config.name || "";
    const source = this.shadowRoot.getElementById("source");
    source.value = this._config.primary_sensor || "auto";
    const status = this.shadowRoot.getElementById("status");
    status.checked = this._config.show_status !== false;
    device.addEventListener("change", () => this._change("device_id", device.value || undefined));
    name.addEventListener("change", () => this._change("name", name.value.trim() || undefined));
    source.addEventListener("change", () => this._change("primary_sensor", source.value));
    status.addEventListener("change", () => this._change("show_status", status.checked));
    if (oldFocus) this.shadowRoot.getElementById(oldFocus)?.focus();
  }
  _change(key, value) {
    const config = {...this._config, [key]: value};
    if (value === undefined) delete config[key];
    this._config = config;
    this.dispatchEvent(new CustomEvent("config-changed", {detail: {config}, bubbles: true, composed: true}));
  }
}
if (!customElements.get("brewtools-panel-card")) customElements.define("brewtools-panel-card", BrewtoolsPanelCard);
if (!customElements.get("brewtools-panel-card-editor")) customElements.define("brewtools-panel-card-editor", BrewtoolsPanelCardEditor);
window.customCards = window.customCards || [];
if (!window.customCards.some(card => card.type === "brewtools-panel-card")) {
  window.customCards.push({
    type: "brewtools-panel-card", name: "Brewtools B150 Pro",
    description: "Écran de pilotage manuel du B150 Pro, en français.",
    preview: true,
    documentationURL: "https://github.com/brewers-social-club/ha-brewtools-cloud/blob/main/docs/DASHBOARD.md",
  });
}
console.info("Brewtools Panel " + VERSION + " · Brewers Social Club");
