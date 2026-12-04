export const STYLES = `
:host{display:block;--bt-blue:#19a9e0;--bt-green:#72ff85;--bt-white:#f5f7f5;--bt-font:"Brewtools Panel","Arial Narrow",sans-serif;color:var(--bt-white)}
*{box-sizing:border-box}
button,input,select{font:inherit}
button{color:inherit;-webkit-tap-highlight-color:transparent;touch-action:manipulation}
button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #e8ba57;outline-offset:3px}
button:disabled{cursor:not-allowed}
[hidden]{display:none!important}
ha-card{display:block;position:relative;overflow:hidden;border:0;border-radius:12px;background:#1a1b1e;box-shadow:0 12px 40px #0005}
.instrument{container-type:inline-size;width:100%;position:relative;overflow:hidden;isolation:isolate;aspect-ratio:5/3;background:radial-gradient(ellipse at 65% 70%,#50515366,transparent 70%),repeating-linear-gradient(0deg,#ffffff06 0,#ffffff06 1px,#00000008 1px,#00000008 2px,#ffffff02 2px,#ffffff02 4px),linear-gradient(105deg,#17191a 0%,#2d2e30 35%,#2a2a2d 63%,#212224 100%);font-family:var(--bt-font);font-weight:600;user-select:none;-webkit-user-select:none}
.instrument:before{content:"";position:absolute;inset:0;pointer-events:none;background:radial-gradient(ellipse at center,transparent 40%,#0003 100%);z-index:0}
.instrument button{border:0;background:none;padding:0;cursor:pointer}
.instrument button:disabled{cursor:not-allowed}
.logo{position:absolute;left:1.75%;top:4.7%;width:12.9%;height:17.2%;color:white;filter:drop-shadow(0 1px 1px #fff3)}
.logo svg{width:100%;height:100%}
.reading{position:absolute;left:17.6%;top:3%;width:43.1%;height:34%;text-align:left}
.caption{margin:0;font:600 4.2cqw/1 var(--bt-font);text-transform:uppercase;white-space:nowrap;letter-spacing:-.07cqw}
.source{color:var(--bt-blue)}
.source-button{position:relative;z-index:1;white-space:nowrap;vertical-align:baseline}
.source-button:after{content:"";display:inline-block;width:.27em;height:.27em;border-right:.065em solid currentColor;border-bottom:.065em solid currentColor;transform:rotate(45deg);margin-left:.22em;vertical-align:.23em}
.source-button:disabled{color:#6e8793}
.regulation-note{position:absolute;right:0;bottom:-.2cqw;font:600 2.4cqw/1 var(--bt-font);color:#bfced7;white-space:nowrap;pointer-events:none}
.temperature-button{position:absolute;left:0;top:21%;width:100%;height:83%;text-align:left;color:var(--bt-white)}
.temperature{display:inline-flex;align-items:baseline;gap:1.0cqw;font-size:19.2cqw;line-height:1;letter-spacing:-.65cqw;white-space:nowrap;font-variant-numeric:tabular-nums}
.temperature .unit{letter-spacing:-.2cqw;font-size:.95em}
.target{position:absolute;left:62.6%;top:3%;width:35%;height:34%;text-align:left}
.target .caption{font-size:4.05cqw}
.target button{position:absolute;left:0;top:21%;text-align:left;width:100%;height:83%;color:var(--bt-blue)}
.target button:disabled{color:#6e8793}
.target .temperature{font-size:19.1cqw}
.auxiliary{position:absolute;left:17.6%;top:39.1%;width:43%;height:25%;text-align:left}
.auxiliary .caption{font-size:4.1cqw}
.aux-value{display:flex;align-items:baseline;gap:1.2cqw;font:600 13.9cqw/1 var(--bt-font);letter-spacing:-.25cqw;white-space:nowrap;font-variant-numeric:tabular-nums}
.aux-value .small-unit{font-size:.46em;letter-spacing:0}
.aux-value.timer{color:var(--bt-white)}
.aux-value .small-unit{color:var(--bt-white)}
.mode-box{position:absolute;left:62.6%;top:38.2%;width:35%;height:25%}
.mode-box .caption{font-size:4.15cqw}
.mode-button{display:flex;align-items:flex-start!important;justify-content:flex-start;gap:.45cqw;width:100%;text-align:left;color:var(--bt-blue);font:600 13.6cqw/1 var(--bt-font);letter-spacing:-.15cqw}
.mode-button.compact{font-size:11.2cqw}
.mode-button .pid{font:600 4.6cqw/1 var(--bt-font);margin-top:.7cqw;letter-spacing:0}
.mode-button:disabled{color:#6e8793}
.side-button{position:absolute;left:3.1%;width:10.4%;aspect-ratio:1;border:2px solid #f4f4f3!important;border-radius:50%!important;background:#ffffff0b!important;box-shadow:0 0 2px #fff9,inset 0 0 2px #fff4;display:grid;place-items:center}
.side-button svg{width:63%;height:63%;pointer-events:none}
.side-button:hover{background:#ffffff1a!important}
.side-button:active{background:#ffffff28!important}
.cycle{top:36%}.settings{top:57.5%}.home{top:79.4%}
.control-row{position:absolute;left:17.4%;width:80.6%;height:13%;display:flex;align-items:center}
.heater-row{top:65.3%}.pump-row{top:83.3%}
.row-icon{position:absolute;left:0;width:10%;height:100%;display:grid;place-items:center}
.row-icon svg{width:89%;height:94%}
.row-percentage{position:absolute;left:12%;width:10.1%;text-align:right;font:600 4.5cqw/1 var(--bt-font);letter-spacing:-.08cqw;white-space:nowrap}
.row-percentage:disabled{color:var(--bt-white)}
.toggle{position:absolute;left:23.6%;width:9.1%;aspect-ratio:1;border:1.5px solid #e5e9e3!important;border-radius:50%!important;background:#ffffff04!important;box-shadow:0 0 2px #fff5}
.toggle.on{background:#69da78!important;box-shadow:0 0 .6cqw #89ff88aa,inset 0 0 .25cqw #d9ffdb99}
.toggle.unknown{background:repeating-linear-gradient(135deg,#8884,#8884 3px,transparent 3px,transparent 6px)!important}
.toggle:disabled{opacity:.68}
.toggle.pending:after{content:"";position:absolute;inset:20%;border:2px solid transparent;border-top-color:#fff;border-radius:50%;animation:spin .85s linear infinite}
.slider-wrap{position:absolute;left:37.5%;width:62.5%;height:100%;display:flex;align-items:center;--level:0%;--fill:#8aff98;--glow:#68ff6880}
.slider-wrap.off{--fill:#7b8587;--glow:transparent}
.slider-wrap.dragging{--fill:var(--bt-blue);--glow:#19a9e044}
.slider{appearance:none;-webkit-appearance:none;width:100%;height:8cqw;margin:0;padding:0;background:transparent;cursor:pointer;touch-action:pan-y}
.slider::-webkit-slider-runnable-track{height:3.05cqw;border-radius:1.6cqw;border:1px solid #64666d;background:linear-gradient(to right,var(--fill) 0%,var(--fill) var(--level),#20212a var(--level),#20212a 100%);box-shadow:0 0 1.5cqw var(--glow),inset 0 1px .45cqw #0009}
.slider::-moz-range-track{height:3.05cqw;border-radius:1.6cqw;border:1px solid #64666d;background:linear-gradient(to right,var(--fill) 0%,var(--fill) var(--level),#20212a var(--level),#20212a 100%);box-shadow:0 0 1.5cqw var(--glow),inset 0 1px .45cqw #0009}
.slider::-webkit-slider-thumb{appearance:none;-webkit-appearance:none;width:6.55cqw;height:6.55cqw;margin-top:-1.85cqw;border-radius:50%;border:1px solid #c7c7cd;background:conic-gradient(from 25deg,#f8f8fc,#b9bbc4 65deg,#fcfcff 125deg,#d2d3db 175deg,#fafaff 225deg,#b9bac6 280deg,#fff 330deg,#f8f8fc);box-shadow:0 .25cqw .45cqw #0009;position:relative}
.slider::-moz-range-thumb{width:6.55cqw;height:6.55cqw;border-radius:50%;border:1px solid #c7c7cd;background:conic-gradient(from 25deg,#f8f8fc,#b9bbc4 65deg,#fcfcff 125deg,#d2d3db 175deg,#fafaff 225deg,#b9bac6 280deg,#fff 330deg,#f8f8fc);box-shadow:0 .25cqw .45cqw #0009}
.slider-wrap[data-adjustable=false] .slider::-webkit-slider-thumb{opacity:0}
.slider-wrap[data-adjustable=false] .slider::-moz-range-thumb{opacity:0}
.slider:disabled{cursor:default}
.slider:disabled::-webkit-slider-thumb{filter:grayscale(1)}
.draft{position:absolute;top:-2cqw;left:0;right:0;text-align:center;font:600 3.2cqw/1 var(--bt-font);color:var(--bt-blue);pointer-events:none}
.status-bar{display:flex;gap:12px;align-items:center;justify-content:space-between;padding:11px 16px;font:12px/1.35 system-ui,sans-serif;background:#191c20;color:#a8b1b8;border-top:1px solid #ffffff0b;min-height:40px}
.status-main{display:flex;align-items:center;gap:8px;min-width:0}
.status-text{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.status-dot{width:6px;height:6px;border-radius:50%;background:#68717c;flex-shrink:0}
.status-dot.online{background:#72d980;box-shadow:0 0 8px #72d98044}
.status-dot.warning{background:#eeb958}
.status-right{white-space:nowrap;color:#727d86;font-size:11px}
.error-bar{display:flex;justify-content:space-between;align-items:center;gap:14px;padding:12px 16px;background:#44272b;color:#ffd9dd;font:13px/1.4 system-ui,sans-serif}
.error-bar button{padding:5px 9px;border:0;background:transparent;color:inherit;cursor:pointer;font-size:20px}
.setup-message{position:absolute;inset:0;z-index:5;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;background:#171b20eb;padding:8%;font:15px/1.5 system-ui,sans-serif;backdrop-filter:blur(4px)}
.setup-message strong{font:600 36px/1.15 var(--bt-font);margin-bottom:12px}
.setup-message select{margin-top:16px;max-width:100%;padding:12px;border-radius:6px;border:1px solid #67737a;background:#20272f;color:white;font:14px system-ui}
.overlay{position:absolute;inset:0;z-index:20;background:#020607b8;display:flex;align-items:center;justify-content:center;padding:3%;backdrop-filter:blur(1px)}
.dialog{position:relative;max-height:100%;overflow:auto;background:#29292d;border:1px solid #85878c;box-shadow:0 12px 42px #0008;color:#f5f6f7;font-family:var(--bt-font)}
.dialog-heading{display:flex;align-items:center;justify-content:center;text-align:center;min-height:4.7cqw;padding:.6cqw 4cqw;font:600 3.6cqw/1 var(--bt-font);text-transform:uppercase;position:relative}
.close-dialog{position:absolute;right:.8cqw;top:.7cqw;border:0;background:none;color:white;width:3.3cqw;height:3.3cqw;border-radius:50%;font:600 3.2cqw/1 system-ui;cursor:pointer}
.keypad{width:38.8%;padding:1cqw;overflow:visible}
.keypad .dialog-heading{margin-top:-.6cqw}
.keypad-input{width:100%;display:block;background:#050505;color:white;border:0;border-bottom:2px solid var(--bt-blue);border-radius:0;padding:.3cqw 1.5cqw;height:8.1cqw;font:600 6.7cqw/1 var(--bt-font);text-align:left;outline-offset:0}
.keypad-input[aria-invalid=true]{border-bottom-color:#ff5b6c}
.keys{display:grid;grid-template-columns:repeat(4,1fr);grid-template-rows:repeat(4,8.35cqw);gap:1cqw;margin-top:1.2cqw}
.key{border:0;background:linear-gradient(130deg,#53545a,#4c4d51);color:white;border-radius:.2cqw;font:600 4.7cqw/1 var(--bt-font);padding:0;cursor:pointer}
.key:hover{background:#62646b}.key:active{background:#73757e}
.key.enter{grid-column:4;grid-row:3/5;background:var(--bt-blue);font-size:5.7cqw;color:#15232b}
.key.zero{grid-column:2/4}
.key.muted{background:#686970;font-size:3.8cqw}
.key:disabled{opacity:.45}
.pad-error{position:absolute;left:0;top:100%;width:100%;background:#4b2229;font:12px/1.4 system-ui,sans-serif;color:#ffdce0;text-align:center;padding:7px}
.menu{width:62%;padding:1cqw 2.2cqw 2cqw}
.menu-list{display:grid;gap:1.15cqw;margin-top:1.5cqw}
.menu-choice{padding:1.3cqw 2cqw;background:#404349;border:1px solid #5b5f67;color:var(--bt-blue);font:600 5cqw/1.15 var(--bt-font);text-align:left;border-radius:.4cqw;cursor:pointer}
.menu-choice.active{background:#214354;border-color:#1b9ed0}
.instrument .sensor-choice{padding:1.3cqw 2cqw;background:#404349;border:1px solid #5b5f67}
.instrument .sensor-choice.active{background:#214354;border-color:#1b9ed0}
.sensor-choice:disabled{opacity:.5}
.menu-choice small{display:block;color:#acb9c3;font:12px/1.4 system-ui,sans-serif;margin-top:5px}
.info-grid{display:grid;grid-template-columns:1fr 1fr;gap:1.2cqw;padding:1.8cqw 0}
.info-cell{background:#202327;border:1px solid #474c54;border-radius:.4cqw;padding:1.2cqw 1.6cqw}
.info-label{font:11px/1.4 system-ui,sans-serif;letter-spacing:.04em;text-transform:uppercase;color:#b1bbc4}
.info-value{font:600 6cqw/1.1 var(--bt-font);margin-top:.5cqw;white-space:nowrap}
.info-note{font:12px/1.5 system-ui,sans-serif;color:#bdc6ce;margin:1cqw 0}
.local-button{border:1px solid #606b75;background:#343d46;color:#d4e5ef;border-radius:4px;padding:10px 12px;font:13px/1.25 system-ui,sans-serif;cursor:pointer}
.local-button.blue{background:#0d658e;border-color:#2198cf;color:white}
.loading-overlay{position:absolute;inset:0;z-index:30;display:grid;place-items:center;background:#060b12b8;backdrop-filter:blur(2px);cursor:wait;outline:0}
.loading-panel{display:grid;justify-items:center;gap:14px;width:min(420px,86%);padding:30px 28px;border:1px solid #337187;border-radius:16px;background:linear-gradient(145deg,#172932f5,#131b24f5);box-shadow:0 18px 60px #0008;text-align:center;font:14px/1.5 system-ui,sans-serif;color:#d0dde6}
.loading-panel strong{font:600 36px/1.05 var(--bt-font);color:#f5f7f5}
.loading-panel small{font-size:12px;color:#8da8b9}
.loading-spinner{display:block;width:60px;height:60px;border:4px solid #36b9e326;border-top-color:var(--bt-blue);border-right-color:#8ddfff;border-radius:50%;animation:spin .85s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
@media(max-width:500px){ha-card{border-radius:7px}.status-bar{font-size:11px;padding:8px 10px;gap:6px}.status-right{display:none}.side-button{border-width:1px!important}.toggle{border-width:1px!important}.menu{width:86%}.menu .dialog-heading{font-size:5cqw;min-height:8cqw}.menu-choice{font-size:6cqw}.info-label{font-size:9px}.info-note{font-size:10px}.close-dialog{min-width:22px;min-height:22px;font-size:19px;top:0;right:0}.keypad{width:48%}.keys{grid-template-rows:repeat(4,9.3cqw)}.keypad .dialog-heading{font-size:4cqw;min-height:5.5cqw}.keypad-input{height:9cqw}.key{font-size:5.6cqw}.loading-panel{gap:8px;padding:14px 18px;font-size:11px;border-radius:10px}.loading-panel strong{font-size:25px}.loading-panel small{font-size:10px}.loading-spinner{width:34px;height:34px;border-width:3px}}
`;
