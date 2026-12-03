(function (global) {
  'use strict';

  var STYLE_ID = 'gs-drilldown-style';
  var CANVAS_ID = 'gsSupplyEcharts';
  var AMAP_CANVAS_ID = 'gsDrillAmap';
  var DEFAULT_SEA_NAMES = ['渤海海域', '黄海海域', '东海海域', '南海海域'];

  var TRUCK_ICON_PATH =
    'path://M2 6h12v9H2V6zm13 3h4l3 3v3h-7V9zm-9.5 8.5a2 2 0 1 1 0-4 2 2 0 0 1 0 4zm12 0a2 2 0 1 1 0-4 2 2 0 0 1 0 4z';

  var STYLE_CSS = [
    '.gs-dd-canvas {',
    '  position: absolute;',
    '  inset: 0;',
    '  width: 100%;',
    '  height: 100%;',
    '  z-index: 3;',
    '  opacity: 1;',
    '  transition: opacity .35s ease, transform .35s cubic-bezier(.2, .7, .2, 1);',
    '}',
    '.gs-dd-canvas.gs-dd-is-hidden {',
    '  opacity: 0;',
    '  pointer-events: none;',
    '  visibility: hidden;',
    '}',
    '.gs-dd-canvas.gs-dd-is-transitioning {',
    '  opacity: .55;',
    '  transform: scale(1.012);',
    '}',
    '.gs-dd-amap {',
    '  position: absolute;',
    '  inset: 0;',
    '  width: 100%;',
    '  height: 100%;',
    '  z-index: 3;',
    '  background: var(--bg);',
    '  opacity: 1;',
    '  transition: opacity .32s ease;',
    '}',
    '.gs-dd-amap.gs-dd-is-hidden {',
    '  opacity: 0;',
    '  pointer-events: none;',
    '  visibility: hidden;',
    '}',
    '.gs-dd-amap .amap-logo, .gs-dd-amap .amap-copyright {',
    '  opacity: 0.45 !important;',
    '  transform: scale(0.85);',
    '  transform-origin: left bottom;',
    '}',
    '.gs-dd-amap-tip {',
    '  position: fixed;',
    '  left: 0;',
    '  top: 0;',
    '  z-index: 45;',
    '  pointer-events: none;',
    '  display: none;',
    '  will-change: transform;',
    '  padding: 10px 12px;',
    '  border-radius: 10px;',
    '  background: rgba(15, 23, 42, 0.95);',
    '  border: 1px solid rgba(248, 250, 252, 0.16);',
    '  color: #f8fafc;',
    '  box-shadow: 0 12px 28px rgba(0, 0, 0, .28);',
    '  font-size: 12px;',
    '  line-height: 1.5;',
    '}',
    '.gs-dd-amap-pulse {',
    '  position: relative;',
    '  width: 22px;',
    '  height: 22px;',
    '  border-radius: 50%;',
    '  background: #dc2626;',
    '  border: 2px solid #ffffff;',
    '  color: #ffffff;',
    '  font-size: 12px;',
    '  font-weight: 800;',
    '  display: flex;',
    '  align-items: center;',
    '  justify-content: center;',
    '  box-shadow: 0 2px 8px rgba(220, 38, 38, .45);',
    '  cursor: pointer;',
    '}',
    '.gs-dd-amap-pulse::after {',
    '  content: "";',
    '  position: absolute;',
    '  inset: -6px;',
    '  border-radius: 50%;',
    '  border: 2px solid rgba(220, 38, 38, .65);',
    '  animation: gsDdPulseRing 1.8s ease-out infinite;',
    '}',
    '@keyframes gsDdPulseRing {',
    '  0% { transform: scale(.75); opacity: .9; }',
    '  100% { transform: scale(1.7); opacity: 0; }',
    '}',
    '.gs-dd-amap-wh {',
    '  display: inline-flex;',
    '  align-items: center;',
    '  gap: 5px;',
    '  white-space: nowrap;',
    '  cursor: pointer;',
    '}',
    '.gs-dd-amap-wh-dot {',
    '  width: 11px;',
    '  height: 11px;',
    '  border-radius: 50%;',
    '  border: 2px solid #ffffff;',
    '  box-shadow: 0 2px 6px rgba(15, 23, 42, .32);',
    '  flex: none;',
    '}',
    '.gs-dd-amap-wh-lbl {',
    '  padding: 2px 6px;',
    '  border-radius: 5px;',
    '  background: rgba(255, 255, 255, .9);',
    '  border: 1px solid rgba(45, 91, 99, .22);',
    '  color: #0f172a;',
    '  font-size: 10.5px;',
    '  font-weight: 600;',
    '  box-shadow: 0 2px 6px rgba(15, 23, 42, .12);',
    '}',
    '[data-theme="night"] .gs-dd-amap-wh-lbl {',
    '  background: rgba(15, 23, 42, .88);',
    '  border-color: rgba(100, 200, 255, .3);',
    '  color: #e2e8f0;',
    '}',
    '.gs-dd-amap-station {',
    '  display: inline-flex;',
    '  align-items: center;',
    '  gap: 3px;',
    '  white-space: nowrap;',
    '  pointer-events: none;',
    '}',
    '.gs-dd-amap-station i {',
    '  width: 6px;',
    '  height: 6px;',
    '  border-radius: 50%;',
    '  background: #ffffff;',
    '  border: 1.6px solid #334155;',
    '  flex: none;',
    '}',
    '.gs-dd-amap-station span {',
    '  padding: 0 4px;',
    '  border-radius: 3px;',
    '  background: rgba(255, 255, 255, .82);',
    '  color: #334155;',
    '  font-size: 10px;',
    '  font-weight: 500;',
    '}',
    '[data-theme="night"] .gs-dd-amap-station span {',
    '  background: rgba(15, 23, 42, .75);',
    '  color: #cbd5e1;',
    '}',
    '.gs-dd-leg-traffic {',
    '  display: inline-block;',
    '  width: 16px;',
    '  height: 3px;',
    '  border-radius: 2px;',
    '  background: linear-gradient(90deg, #10b981 0 33%, #f59e0b 33% 66%, #dc2626 66% 100%);',
    '  flex: none;',
    '}',
    '.gs-dd-breadcrumb {',
    '  position: fixed;',
    '  top: 76px;',
    '  left: 26px;',
    '  z-index: 22;',
    '  display: inline-flex;',
    '  align-items: center;',
    '  gap: 6px;',
    '  max-width: min(440px, calc(100vw - 380px));',
    '  padding: 7px 12px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 11px;',
    '  background: var(--surface);',
    '  color: var(--text);',
    '  box-shadow: var(--shadow), inset 0 1px 0 var(--glass-highlight);',
    '  backdrop-filter: blur(16px) saturate(1.3);',
    '  -webkit-backdrop-filter: blur(16px) saturate(1.3);',
    '  font-size: 12px;',
    '  line-height: 1.2;',
    '  transition: opacity .28s ease, transform .28s ease;',
    '}',
    '.gs-dd-breadcrumb.gs-dd-is-hidden {',
    '  opacity: 0;',
    '  pointer-events: none;',
    '  transform: translateY(-6px);',
    '}',
    '.gs-dd-crumb-btn {',
    '  display: inline-flex;',
    '  align-items: center;',
    '  gap: 4px;',
    '  padding: 3px 7px;',
    '  border: 0;',
    '  border-radius: 6px;',
    '  background: transparent;',
    '  color: var(--muted);',
    '  font-size: 12px;',
    '  cursor: pointer;',
    '  white-space: nowrap;',
    '  transition: background .18s ease, color .18s ease;',
    '}',
    '.gs-dd-crumb-btn:hover {',
    '  background: var(--accent-soft);',
    '  color: var(--title);',
    '}',
    '.gs-dd-crumb-btn.gs-dd-is-current {',
    '  color: var(--title);',
    '  font-weight: 600;',
    '  cursor: default;',
    '  background: var(--accent-softer);',
    '}',
    '.gs-dd-crumb-sep {',
    '  color: var(--muted-2);',
    '  user-select: none;',
    '  font-size: 12px;',
    '}',
    '.gs-dd-crumb-badge {',
    '  display: inline-flex;',
    '  align-items: center;',
    '  gap: 5px;',
    '  margin-left: 4px;',
    '  padding: 2px 8px;',
    '  border-radius: 999px;',
    '  font-size: 10.5px;',
    '  font-weight: 600;',
    '  white-space: nowrap;',
    '}',
    '.gs-dd-crumb-badge.gs-dd-badge-risk {',
    '  background: rgba(220, 38, 38, .15);',
    '  color: #dc2626;',
    '  border: 1px solid rgba(220, 38, 38, .35);',
    '}',
    '[data-theme="night"] .gs-dd-crumb-badge.gs-dd-badge-risk {',
    '  color: #fca5a5;',
    '  background: rgba(220, 38, 38, .24);',
    '  border-color: rgba(248, 113, 113, .45);',
    '}',
    '.gs-dd-crumb-badge.gs-dd-badge-weather {',
    '  background: var(--accent-soft);',
    '  color: var(--accent);',
    '  border: 1px solid var(--line-strong);',
    '}',
    '.gs-dd-pulse-dot {',
    '  width: 6px;',
    '  height: 6px;',
    '  border-radius: 50%;',
    '  background: #dc2626;',
    '  box-shadow: 0 0 0 0 rgba(220, 38, 38, .6);',
    '  animation: gsDdPulse 1.6s infinite;',
    '}',
    '@keyframes gsDdPulse {',
    '  0% { box-shadow: 0 0 0 0 rgba(220, 38, 38, .65); }',
    '  70% { box-shadow: 0 0 0 6px rgba(220, 38, 38, 0); }',
    '  100% { box-shadow: 0 0 0 0 rgba(220, 38, 38, 0); }',
    '}',

    '.gs-dd-card {',
    '  position: fixed;',
    '  left: 26px;',
    '  top: 128px;',
    '  width: 300px;',
    '  max-height: calc(100vh - 214px);',
    '  z-index: 22;',
    '  display: flex;',
    '  flex-direction: column;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 14px;',
    '  background: var(--surface);',
    '  color: var(--text);',
    '  box-shadow: var(--shadow-deep), inset 0 1px 0 var(--glass-highlight);',
    '  backdrop-filter: blur(18px) saturate(1.32);',
    '  -webkit-backdrop-filter: blur(18px) saturate(1.32);',
    '  overflow: hidden;',
    '  opacity: 0;',
    '  transform: translateX(-20px);',
    '  pointer-events: none;',
    '  transition: opacity .28s ease, transform .3s cubic-bezier(.2, .7, .2, 1);',
    '}',
    '.gs-dd-card.gs-dd-is-open {',
    '  opacity: 1;',
    '  transform: translateX(0);',
    '  pointer-events: auto;',
    '}',
    '.gs-dd-card-head {',
    '  display: flex;',
    '  align-items: flex-start;',
    '  justify-content: space-between;',
    '  gap: 10px;',
    '  padding: 14px 14px 11px;',
    '  border-bottom: 1px solid var(--line);',
    '  background: var(--surface-2);',
    '}',
    '.gs-dd-card-title {',
    '  margin: 0;',
    '  color: var(--title);',
    '  font-family: "Source Han Serif SC", "Noto Serif SC", "Songti SC", serif;',
    '  font-size: 16px;',
    '  font-weight: 600;',
    '  letter-spacing: .04em;',
    '  line-height: 1.25;',
    '}',
    '.gs-dd-card-sub {',
    '  display: inline-flex;',
    '  align-items: center;',
    '  gap: 6px;',
    '  margin-top: 4px;',
    '  color: var(--muted);',
    '  font-size: 11px;',
    '}',
    '.gs-dd-level-tag {',
    '  padding: 1px 6px;',
    '  border-radius: 4px;',
    '  background: var(--accent-soft);',
    '  color: var(--accent);',
    '  font-size: 10px;',
    '  font-weight: 600;',
    '}',
    '.gs-dd-card-close {',
    '  flex: none;',
    '  width: 26px;',
    '  height: 26px;',
    '  border: 1px solid var(--line);',
    '  border-radius: 7px;',
    '  background: transparent;',
    '  color: var(--muted);',
    '  font-size: 15px;',
    '  line-height: 1;',
    '  cursor: pointer;',
    '  display: grid;',
    '  place-items: center;',
    '  transition: background .18s ease, color .18s ease, border-color .18s ease;',
    '}',
    '.gs-dd-card-close:hover {',
    '  background: var(--accent-soft);',
    '  color: var(--title);',
    '  border-color: var(--accent);',
    '}',
    '.gs-dd-card-body {',
    '  padding: 12px 14px 14px;',
    '  overflow-y: auto;',
    '  display: flex;',
    '  flex-direction: column;',
    '  gap: 11px;',
    '}',
    '.gs-dd-card-body::-webkit-scrollbar { width: 5px; }',
    '.gs-dd-card-body::-webkit-scrollbar-thumb {',
    '  background: var(--line-strong);',
    '  border-radius: 4px;',
    '}',
    '.gs-dd-kpi-grid {',
    '  display: grid;',
    '  grid-template-columns: repeat(3, 1fr);',
    '  gap: 7px;',
    '}',
    '.gs-dd-kpi {',
    '  padding: 8px 8px 7px;',
    '  border: 1px solid var(--line);',
    '  border-radius: 9px;',
    '  background: var(--surface-strong);',
    '  text-align: center;',
    '}',
    '.gs-dd-kpi-label {',
    '  display: block;',
    '  color: var(--muted);',
    '  font-size: 10px;',
    '  letter-spacing: .02em;',
    '}',
    '.gs-dd-kpi-val {',
    '  display: block;',
    '  margin-top: 3px;',
    '  color: var(--title);',
    '  font-size: 15px;',
    '  font-weight: 700;',
    '  font-variant-numeric: tabular-nums;',
    '}',
    '.gs-dd-kpi-val.gs-dd-warn { color: #dc2626; }',
    '[data-theme="night"] .gs-dd-kpi-val.gs-dd-warn { color: #f87171; }',
    '.gs-dd-cap-bar {',
    '  height: 5px;',
    '  margin-top: 2px;',
    '  border-radius: 5px;',
    '  background: var(--line);',
    '  overflow: hidden;',
    '}',
    '.gs-dd-cap-fill {',
    '  height: 100%;',
    '  border-radius: 5px;',
    '  background: linear-gradient(90deg, var(--accent), var(--accent-strong));',
    '  transition: width .35s ease;',
    '}',
    '.gs-dd-cap-meta {',
    '  display: flex;',
    '  justify-content: space-between;',
    '  font-size: 10.5px;',
    '  color: var(--muted);',
    '  margin-bottom: 4px;',
    '}',
    '.gs-dd-risk-box {',
    '  padding: 9px 10px;',
    '  border-radius: 9px;',
    '  border: 1px solid rgba(220, 38, 38, .38);',
    '  background: rgba(239, 68, 68, .12);',
    '  font-size: 11.5px;',
    '  line-height: 1.45;',
    '}',
    '.gs-dd-risk-head {',
    '  display: flex;',
    '  align-items: center;',
    '  justify-content: space-between;',
    '  gap: 6px;',
    '  font-weight: 600;',
    '  color: #dc2626;',
    '  margin-bottom: 4px;',
    '}',
    '[data-theme="night"] .gs-dd-risk-head { color: #fca5a5; }',
    '.gs-dd-risk-desc {',
    '  margin: 0;',
    '  color: var(--text);',
    '  font-size: 11px;',
    '}',
    '.gs-dd-safe-box {',
    '  padding: 8px 10px;',
    '  border-radius: 9px;',
    '  border: 1px solid var(--line);',
    '  background: var(--accent-softer);',
    '  color: var(--muted);',
    '  font-size: 11px;',
    '  display: flex;',
    '  align-items: center;',
    '  gap: 7px;',
    '}',
    '.gs-dd-safe-dot {',
    '  width: 7px;',
    '  height: 7px;',
    '  border-radius: 50%;',
    '  background: #10b981;',
    '  flex: none;',
    '}',
    '.gs-dd-sec-title {',
    '  display: flex;',
    '  align-items: center;',
    '  justify-content: space-between;',
    '  font-size: 11px;',
    '  font-weight: 600;',
    '  color: var(--muted);',
    '  letter-spacing: .04em;',
    '  margin-bottom: 5px;',
    '}',
    '.gs-dd-wh-list {',
    '  display: flex;',
    '  flex-direction: column;',
    '  gap: 6px;',
    '  max-height: 146px;',
    '  overflow-y: auto;',
    '}',
    '.gs-dd-wh-item {',
    '  padding: 7px 9px;',
    '  border: 1px solid var(--line);',
    '  border-radius: 8px;',
    '  background: var(--surface-strong);',
    '  font-size: 11.5px;',
    '}',
    '.gs-dd-wh-top {',
    '  display: flex;',
    '  align-items: center;',
    '  justify-content: space-between;',
    '  gap: 6px;',
    '}',
    '.gs-dd-wh-name {',
    '  font-weight: 600;',
    '  color: var(--title);',
    '  overflow: hidden;',
    '  text-overflow: ellipsis;',
    '  white-space: nowrap;',
    '}',
    '.gs-dd-wh-meta {',
    '  margin-top: 3px;',
    '  display: flex;',
    '  justify-content: space-between;',
    '  font-size: 10.5px;',
    '  color: var(--muted);',
    '}',
    '.gs-dd-pill-alert {',
    '  flex: none;',
    '  padding: 1px 5px;',
    '  border-radius: 4px;',
    '  background: rgba(220, 38, 38, .15);',
    '  color: #dc2626;',
    '  font-size: 10px;',
    '  font-weight: 600;',
    '}',
    '[data-theme="night"] .gs-dd-pill-alert { color: #fca5a5; }',
    '.gs-dd-actions {',
    '  display: flex;',
    '  flex-direction: column;',
    '  gap: 7px;',
    '  padding-top: 4px;',
    '  border-top: 1px solid var(--line);',
    '}',
    '.gs-dd-btn-primary {',
    '  width: 100%;',
    '  padding: 9px 12px;',
    '  border: 1px solid var(--accent);',
    '  border-radius: 9px;',
    '  background: var(--accent);',
    '  color: var(--on-accent);',
    '  font-size: 12px;',
    '  font-weight: 600;',
    '  letter-spacing: .03em;',
    '  cursor: pointer;',
    '  transition: transform .18s ease, opacity .18s ease, box-shadow .18s ease;',
    '}',
    '.gs-dd-btn-primary:hover {',
    '  transform: translateY(-1px);',
    '  box-shadow: 0 8px 20px var(--accent-soft);',
    '}',
    '.gs-dd-sim-row {',
    '  display: grid;',
    '  grid-template-columns: 1fr 1fr;',
    '  gap: 6px;',
    '}',
    '.gs-dd-btn-sim {',
    '  padding: 6px 8px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 8px;',
    '  background: var(--surface-strong);',
    '  color: var(--text);',
    '  font-size: 11px;',
    '  cursor: pointer;',
    '  transition: border-color .18s ease, background .18s ease, color .18s ease;',
    '}',
    '.gs-dd-btn-sim:hover {',
    '  border-color: var(--accent);',
    '  background: var(--accent-soft);',
    '}',
    '.gs-dd-btn-sim.gs-dd-btn-danger {',
    '  border-color: rgba(220, 38, 38, .35);',
    '  color: #dc2626;',
    '}',
    '[data-theme="night"] .gs-dd-btn-sim.gs-dd-btn-danger { color: #fca5a5; }',
    '.gs-dd-btn-sim.gs-dd-btn-danger:hover {',
    '  background: rgba(220, 38, 38, .16);',
    '  border-color: #dc2626;',
    '}',
    '.gs-dd-btn-sim:disabled { opacity: .55; cursor: wait; }',

    '.gs-dd-legend {',
    '  position: fixed;',
    '  left: 50%;',
    '  bottom: 22px;',
    '  transform: translateX(-50%);',
    '  z-index: 18;',
    '  display: inline-flex;',
    '  align-items: center;',
    '  gap: 6px;',
    '  padding: 5px 10px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 999px;',
    '  background: var(--surface);',
    '  color: var(--text);',
    '  box-shadow: var(--shadow), inset 0 1px 0 var(--glass-highlight);',
    '  backdrop-filter: blur(14px) saturate(1.25);',
    '  -webkit-backdrop-filter: blur(14px) saturate(1.25);',
    '  font-size: 11px;',
    '  white-space: nowrap;',
    '  transition: opacity .25s ease, transform .25s ease;',
    '}',
    '.gs-dd-legend.gs-dd-is-hidden {',
    '  opacity: 0;',
    '  pointer-events: none;',
    '  transform: translate(-50%, 10px);',
    '}',
    '.gs-dd-leg-btn {',
    '  display: inline-flex;',
    '  align-items: center;',
    '  gap: 5px;',
    '  padding: 4px 9px;',
    '  border: 1px solid transparent;',
    '  border-radius: 999px;',
    '  background: transparent;',
    '  color: var(--muted);',
    '  font-size: 11px;',
    '  font-weight: 500;',
    '  cursor: pointer;',
    '  user-select: none;',
    '  transition: all .18s ease;',
    '}',
    '.gs-dd-leg-btn:hover {',
    '  background: var(--accent-softer);',
    '  color: var(--title);',
    '}',
    '.gs-dd-leg-btn.gs-dd-is-on {',
    '  background: var(--surface-strong);',
    '  border-color: var(--line-strong);',
    '  color: var(--title);',
    '  font-weight: 600;',
    '  box-shadow: 0 1px 4px rgba(15, 23, 42, .06);',
    '}',
    '.gs-dd-leg-btn.gs-dd-is-off {',
    '  opacity: .42;',
    '  filter: grayscale(0.85);',
    '  color: var(--muted-2);',
    '}',
    '.gs-dd-leg-line {',
    '  display: inline-block;',
    '  width: 18px;',
    '  height: 2.5px;',
    '  border-radius: 2px;',
    '  flex: none;',
    '}',
    '.gs-dd-leg-line.gs-dd-sea {',
    '  height: 2px;',
    '  background: repeating-linear-gradient(90deg, #0284c7 0 4px, transparent 4px 7px);',
    '}',
    '[data-theme="night"] .gs-dd-leg-line.gs-dd-sea {',
    '  background: repeating-linear-gradient(90deg, #38bdf8 0 4px, transparent 4px 7px);',
    '}',
    '.gs-dd-leg-line.gs-dd-rail {',
    '  height: 3.5px;',
    '  border-radius: 1px;',
    '  background: repeating-linear-gradient(90deg, #334155 0 4px, #ffffff 4px 8px);',
    '  box-shadow: inset 0 0 0 0.8px #334155;',
    '}',
    '[data-theme="night"] .gs-dd-leg-line.gs-dd-rail {',
    '  background: repeating-linear-gradient(90deg, #64748b 0 4px, #f8fafc 4px 8px);',
    '  box-shadow: inset 0 0 0 0.8px #64748b;',
    '}',
    '.gs-dd-leg-line.gs-dd-road { height: 2px; background: #d97706; }',
    '.gs-dd-leg-line.gs-dd-transfer { height: 2.5px; background: #10b981; }',
    '.gs-dd-leg-line.gs-dd-blocked { background: #dc2626; height: 2.5px; }',
    '.gs-dd-leg-swatch {',
    '  width: 11px;',
    '  height: 11px;',
    '  border-radius: 3px;',
    '  background: rgba(239, 68, 68, .15);',
    '  border: 1.5px solid rgba(220, 38, 38, .75);',
    '  flex: none;',
    '}',
    '.gs-dd-leg-sep {',
    '  width: 1px;',
    '  height: 14px;',
    '  margin: 0 2px;',
    '  background: var(--line-strong);',
    '}',
    '.gs-dd-leg-cta {',
    '  padding: 3px 10px;',
    '  border: 1px solid var(--accent);',
    '  border-radius: 999px;',
    '  background: var(--accent-soft);',
    '  color: var(--title);',
    '  font-size: 11px;',
    '  font-weight: 600;',
    '  cursor: pointer;',
    '  transition: background .18s ease, color .18s ease;',
    '}',
    '.gs-dd-leg-cta:hover {',
    '  background: var(--accent);',
    '  color: var(--on-accent);',
    '}',
    '.gs-dd-toast {',
    '  position: fixed;',
    '  top: 84px;',
    '  left: 50%;',
    '  transform: translate(-50%, -10px);',
    '  z-index: 40;',
    '  padding: 8px 16px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 10px;',
    '  background: var(--surface-strong);',
    '  color: var(--title);',
    '  box-shadow: var(--shadow-deep);',
    '  font-size: 12px;',
    '  opacity: 0;',
    '  pointer-events: none;',
    '  transition: opacity .22s ease, transform .22s ease;',
    '}',
    '.gs-dd-toast.gs-dd-is-show {',
    '  opacity: 1;',
    '  transform: translate(-50%, 0);',
    '}',
    '/* 顶部居中极简路线筛选浮层 */',
    '.gs-dd-filter {',
    '  position: fixed;',
    '  top: 74px;',
    '  left: 50%;',
    '  transform: translateX(-50%);',
    '  z-index: 25;',
    '  width: 390px;',
    '  max-width: calc(100vw - 320px);',
    '  font-size: 12px;',
    '  transition: opacity .22s ease;',
    '}',
    '.gs-dd-filter.gs-dd-is-hidden { opacity: 0; pointer-events: none; }',
    '.gs-dd-filter-bar {',
    '  display: flex;',
    '  align-items: center;',
    '  gap: 6px;',
    '  padding: 5px 8px 5px 11px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 999px;',
    '  background: var(--surface);',
    '  box-shadow: var(--shadow), inset 0 1px 0 var(--glass-highlight);',
    '  backdrop-filter: blur(16px) saturate(1.3);',
    '  -webkit-backdrop-filter: blur(16px) saturate(1.3);',
    '}',
    '.gs-dd-filter-input {',
    '  flex: 1;',
    '  min-width: 0;',
    '  border: none;',
    '  outline: none;',
    '  background: transparent;',
    '  color: var(--title);',
    '  font-size: 12px;',
    '}',
    '.gs-dd-filter-input::placeholder { color: var(--muted); }',
    '.gs-dd-filter-chip {',
    '  flex: none;',
    '  padding: 2px 8px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 999px;',
    '  background: var(--surface-2);',
    '  color: var(--text);',
    '  font-size: 10.5px;',
    '  font-weight: 500;',
    '  cursor: pointer;',
    '  white-space: nowrap;',
    '  transition: background .16s ease, border-color .16s ease, color .16s ease;',
    '}',
    '.gs-dd-filter-chip:hover { border-color: var(--accent); color: var(--title); }',
    '.gs-dd-filter-chip.gs-dd-is-active {',
    '  background: var(--accent-soft);',
    '  border-color: var(--accent);',
    '  color: var(--title);',
    '  font-weight: 600;',
    '}',
    '.gs-dd-filter-drop {',
    '  margin-top: 6px;',
    '  padding: 9px 10px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 12px;',
    '  background: var(--surface-strong);',
    '  box-shadow: var(--shadow-deep);',
    '  backdrop-filter: blur(18px) saturate(1.3);',
    '  -webkit-backdrop-filter: blur(18px) saturate(1.3);',
    '  display: none;',
    '  flex-direction: column;',
    '  gap: 8px;',
    '}',
    '.gs-dd-filter.gs-dd-is-open .gs-dd-filter-drop { display: flex; }',
    '.gs-dd-filter-presets {',
    '  display: flex;',
    '  flex-wrap: wrap;',
    '  gap: 5px;',
    '}',
    '.gs-dd-filter-list {',
    '  max-height: 230px;',
    '  overflow-y: auto;',
    '  display: flex;',
    '  flex-direction: column;',
    '  gap: 5px;',
    '}',
    '.gs-dd-filter-item {',
    '  display: flex;',
    '  align-items: flex-start;',
    '  justify-content: space-between;',
    '  gap: 8px;',
    '  padding: 7px 9px;',
    '  border: 1px solid var(--line);',
    '  border-radius: 8px;',
    '  background: var(--surface);',
    '  cursor: pointer;',
    '  text-align: left;',
    '  transition: border-color .16s ease, background .16s ease;',
    '}',
    '.gs-dd-filter-item:hover { border-color: var(--accent); background: var(--accent-softer); }',
    '.gs-dd-filter-item.gs-dd-is-focused { border-color: var(--accent); background: var(--accent-soft); }',
    '.gs-dd-filter-item-title { font-size: 11.5px; font-weight: 600; color: var(--title); line-height: 1.35; }',
    '.gs-dd-filter-item-sub { font-size: 10.5px; color: var(--muted); margin-top: 2px; line-height: 1.35; }',
    '.gs-dd-filter-tag {',
    '  flex: none;',
    '  padding: 1px 6px;',
    '  border-radius: 4px;',
    '  font-size: 10px;',
    '  font-weight: 600;',
    '  white-space: nowrap;',
    '}',
    '.gs-dd-filter-tag.is-transfer { background: rgba(16, 185, 129, .16); color: #059669; }',
    '[data-theme="night"] .gs-dd-filter-tag.is-transfer { color: #6ee7b7; }',
    '.gs-dd-filter-tag.is-blocked { background: rgba(220, 38, 38, .16); color: #dc2626; }',
    '[data-theme="night"] .gs-dd-filter-tag.is-blocked { color: #fca5a5; }',
    '.gs-dd-filter-tag.is-normal { background: var(--surface-2); color: var(--muted); }',
    '.gs-dd-filter-focus-banner {',
    '  display: flex;',
    '  align-items: center;',
    '  justify-content: space-between;',
    '  gap: 6px;',
    '  padding: 5px 8px;',
    '  border-radius: 7px;',
    '  background: var(--accent-soft);',
    '  color: var(--title);',
    '  font-size: 11px;',
    '}',
    'body:has(#workWindow.is-open) .gs-dd-breadcrumb,',
    'body:has(#workWindow.is-open) .gs-dd-filter,',
    'body:has(#workWindow.is-open) .gs-dd-legend,',
    'body:has(#workWindow.is-open) .gs-dd-card {',
    '  opacity: 0 !important;',
    '  pointer-events: none !important;',
    '}',
    '@media (max-width: 960px) {',
    '  .gs-dd-legend { display: none; }',
    '  .gs-dd-filter { display: none; }',
    '  .gs-dd-card { width: 270px; }',
    '}'
  ].join('\n');

  function injectStyle() {
    if (document.getElementById(STYLE_ID)) return;
    var style = document.createElement('style');
    style.id = STYLE_ID;
    style.textContent = STYLE_CSS;
    document.head.appendChild(style);
  }

  function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function getSeaNames() {
    if (global.GrainShieldGeo && Array.isArray(global.GrainShieldGeo.SEA_NAMES) && global.GrainShieldGeo.SEA_NAMES.length) {
      return global.GrainShieldGeo.SEA_NAMES;
    }
    return DEFAULT_SEA_NAMES;
  }

  function isSeaName(name) {
    if (!name) return false;
    var list = getSeaNames();
    return list.indexOf(name) !== -1 || /海域$/.test(name);
  }

  function parseCoords(raw) {
    var coords = raw;
    if (typeof raw === 'string') {
      try {
        coords = JSON.parse(raw);
      } catch (e) {
        return [];
      }
    }
    if (!Array.isArray(coords)) return [];
    var out = [];
    for (var i = 0; i < coords.length; i++) {
      var pt = coords[i];
      if (Array.isArray(pt) && pt.length >= 2) {
        var lng = Number(pt[0]);
        var lat = Number(pt[1]);
        if (isFinite(lng) && isFinite(lat)) {
          out.push([lng, lat]);
        }
      }
    }
    return out;
  }

  function normalizeArray(val) {
    if (Array.isArray(val)) return val;
    if (typeof val === 'string' && val.trim()) {
      try {
        var parsed = JSON.parse(val);
        if (Array.isArray(parsed)) return parsed;
      } catch (e) {
        return val.split(/[,，、;；]/).map(function (s) { return s.trim(); }).filter(Boolean);
      }
    }
    return [];
  }

  function formatTons(num) {
    var n = Number(num) || 0;
    if (n >= 10000) {
      return (n / 10000).toFixed(2) + ' 万吨';
    }
    return Math.round(n).toLocaleString('zh-CN') + ' 吨';
  }

  var RAIL_HUB_NODES = [
    { name: '哈尔滨', coord: [126.3084, 45.3761] },
    { name: '长春', coord: [125.3235, 43.8171] },
    { name: '沈阳', coord: [123.4315, 41.8057] },
    { name: '通辽', coord: [122.2631, 43.6174] },
    { name: '营口', coord: [122.1326, 40.2660] },
    { name: '锦州', coord: [121.1270, 41.1068] },
    { name: '秦皇岛', coord: [119.5996, 39.9354] },
    { name: '北京', coord: [116.4074, 39.9042] },
    { name: '天津', coord: [117.2010, 39.0842] },
    { name: '石家庄', coord: [114.5149, 38.0428] },
    { name: '济南', coord: [117.1201, 36.6512] },
    { name: '郑州', coord: [114.0185, 34.7186] },
    { name: '徐州', coord: [117.2841, 34.2058] },
    { name: '连云港', coord: [119.2216, 34.5967] },
    { name: '西安', coord: [108.9398, 34.3416] },
    { name: '兰州', coord: [103.8343, 36.0611] },
    { name: '南京', coord: [118.7969, 32.0603] },
    { name: '上海', coord: [121.6220, 31.3470] },
    { name: '武汉', coord: [114.3054, 30.5931] },
    { name: '长沙', coord: [112.9388, 28.2282] },
    { name: '广州', coord: [113.2644, 23.1291] }
  ];

  // 大宗货运铁路编组站与货场节点（用于省级/市级高德掩膜视图标注，非高铁客运站）
  var FINE_RAIL_STATIONS = [
    { name: '安阳货场', coord: [114.3422, 36.0987] },
    { name: '新乡货场', coord: [113.8682, 35.3026] },
    { name: '郑州北(编组)', coord: [113.6581, 34.7458] },
    { name: '中牟货场', coord: [114.0185, 34.7186] },
    { name: '许昌货场', coord: [113.8350, 34.0226] },
    { name: '漯河货场', coord: [114.0365, 33.5758] },
    { name: '驻马店货场', coord: [114.0247, 32.9801] },
    { name: '信阳货场', coord: [114.0750, 32.1268] },
    { name: '三门峡货场', coord: [111.1965, 34.7770] },
    { name: '洛阳东(货)', coord: [112.4357, 34.6873] },
    { name: '商丘南(货)', coord: [115.6563, 34.4396] },
    { name: '双城粮运站', coord: [126.3084, 45.3761] },
    { name: '长春北(编组)', coord: [125.3235, 43.8171] },
    { name: '苏家屯(编组)', coord: [123.4315, 41.8057] },
    { name: '通辽东(货)', coord: [122.2631, 43.6174] },
    { name: '鲅鱼圈港站', coord: [122.1326, 40.2660] },
    { name: '广州南沙港站', coord: [113.6632, 22.6590] }
  ];

  // WGS84 -> GCJ-02 精准坐标转换（确保 GeoJSON 与火车站/粮库坐标严格贴合高德真实路网）
  function outOfChina(lng, lat) {
    return lng < 72.004 || lng > 137.8347 || lat < 0.8293 || lat > 55.8271;
  }
  function transformLat(x, y) {
    var ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * Math.sqrt(Math.abs(x));
    ret += ((20.0 * Math.sin(6.0 * x * Math.PI) + 20.0 * Math.sin(2.0 * x * Math.PI)) * 2.0) / 3.0;
    ret += ((20.0 * Math.sin(y * Math.PI) + 40.0 * Math.sin((y / 3.0) * Math.PI)) * 2.0) / 3.0;
    ret += ((160.0 * Math.sin((y / 12.0) * Math.PI) + 320 * Math.sin((y * Math.PI) / 30.0)) * 2.0) / 3.0;
    return ret;
  }
  function transformLng(x, y) {
    var ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * Math.sqrt(Math.abs(x));
    ret += ((20.0 * Math.sin(6.0 * x * Math.PI) + 20.0 * Math.sin(2.0 * x * Math.PI)) * 2.0) / 3.0;
    ret += ((20.0 * Math.sin(x * Math.PI) + 40.0 * Math.sin((x / 3.0) * Math.PI)) * 2.0) / 3.0;
    ret += ((150.0 * Math.sin((x / 12.0) * Math.PI) + 300.0 * Math.sin((x / 30.0) * Math.PI)) * 2.0) / 3.0;
    return ret;
  }
  function wgs84ToGcj02(lng, lat) {
    if (outOfChina(lng, lat)) return [lng, lat];
    var a = 6378245.0;
    var ee = 0.00669342162296594323;
    var dLat = transformLat(lng - 105.0, lat - 35.0);
    var dLng = transformLng(lng - 105.0, lat - 35.0);
    var radLat = (lat / 180.0) * Math.PI;
    var magic = Math.sin(radLat);
    magic = 1 - ee * magic * magic;
    var sqrtMagic = Math.sqrt(magic);
    dLat = (dLat * 180.0) / (((a * (1 - ee)) / (magic * sqrtMagic)) * Math.PI);
    dLng = (dLng * 180.0) / ((a / sqrtMagic) * Math.cos(radLat) * Math.PI);
    return [Number((lng + dLng).toFixed(6)), Number((lat + dLat).toFixed(6))];
  }
  function convertRingToGcj02(ring) {
    var out = [];
    for (var i = 0; i < ring.length; i++) {
      var pt = ring[i];
      if (Array.isArray(pt) && pt.length >= 2) {
        out.push(wgs84ToGcj02(Number(pt[0]), Number(pt[1])));
      }
    }
    return out;
  }

  var REGION_ANCHOR_COORDS = {
    '东海海域': [123.3, 28.8],
    '东海北部': [123.3, 30.8],
    '东海南部': [122.1, 26.6],
    '渤海海域': [120.2, 39.1],
    '黄海海域': [123.2, 35.4],
    '南海海域': [115.2, 20.6],
    '河南省': [114.0185, 34.7186],
    '郑州市': [114.0185, 34.7186],
    '中牟县': [114.0185, 34.7186],
    '黑龙江省': [126.3084, 45.3761],
    '哈尔滨市': [126.3084, 45.3761],
    '双城区': [126.3084, 45.3761]
  };

  function normalizeMode(mode) {
    var raw = String(mode || '').trim();
    var m = raw.toUpperCase();
    if (raw.indexOf('海') !== -1 || m === 'SEA' || m === 'MARITIME' || m === 'SHIP') return 'SEA';
    if (raw.indexOf('公') !== -1 || m === 'ROAD' || m === 'HIGHWAY') return 'ROAD';
    if (raw.indexOf('铁') !== -1 || m === 'RAIL' || m === 'RAILWAY') return 'RAIL';
    return 'RAIL';
  }

  function smoothSeaCoords(coords, curveness) {
    if (!Array.isArray(coords) || coords.length < 3) return coords || [];
    var bend = typeof curveness === 'number' ? curveness : 0.18;
    // Catmull-Rom / 二次微弧平滑，确保航线柔顺沿海岸绕行、弧度受控在 0.15~0.25 且不飞出边界
    var result = [coords[0]];
    for (var i = 0; i < coords.length - 1; i++) {
      var p0 = coords[Math.max(0, i - 1)];
      var p1 = coords[i];
      var p2 = coords[i + 1];
      var p3 = coords[Math.min(coords.length - 1, i + 2)];
      var steps = 4;
      for (var s = 1; s <= steps; s++) {
        var t = s / steps;
        var t2 = t * t;
        var t3 = t2 * t;
        var alpha = bend * 2.4;
        var x = 0.5 * (
          (2 * p1[0]) +
          (-p0[0] + p2[0]) * t * (1 + alpha * 0.25) +
          (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
          (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3
        );
        var y = 0.5 * (
          (2 * p1[1]) +
          (-p0[1] + p2[1]) * t * (1 + alpha * 0.25) +
          (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
          (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3
        );
        // 安全护栏：防止极端拐点插值越出两相邻点包围盒 + 0.35°
        var minX = Math.min(p1[0], p2[0]) - 0.35;
        var maxX = Math.max(p1[0], p2[0]) + 0.35;
        var minY = Math.min(p1[1], p2[1]) - 0.35;
        var maxY = Math.max(p1[1], p2[1]) + 0.35;
        x = Math.max(minX, Math.min(maxX, x));
        y = Math.max(minY, Math.min(maxY, y));
        result.push([Number(x.toFixed(4)), Number(y.toFixed(4))]);
      }
    }
    return result;
  }

  function modeLabel(mode) {
    var norm = normalizeMode(mode);
    if (norm === 'SEA') return '散粮海运航线';
    if (norm === 'RAIL') return '货运铁路干线';
    if (norm === 'ROAD') return '高级国道干线';
    return mode || '货运干线';
  }

  function levelLabel(level) {
    if (level === 'province') return '省级行政区';
    if (level === 'city') return '地级市';
    if (level === 'sea') return '战略海域';
    return '全国海陆态势';
  }

  function getAuthHeaders() {
    var headers = { 'Accept': 'application/json' };
    try {
      var token = localStorage.getItem('gs_access_token');
      if (token) headers['Authorization'] = 'Bearer ' + token;
    } catch (e) {}
    return headers;
  }

  function detectTheme(customGetter) {
    if (typeof customGetter === 'function') {
      try {
        var t = customGetter();
        if (t === 'day' || t === 'night') return t;
      } catch (e) {}
    }
    var attr = document.documentElement.getAttribute('data-theme');
    return attr === 'night' ? 'night' : 'day';
  }

  function getPalette(theme) {
    var night = theme === 'night';
    return {
      isNight: night,
      landFill: night ? '#123348' : '#d6eae3',
      landHover: night ? '#1b4d6b' : '#b7dcd0',
      landBorder: night ? 'rgba(100, 200, 255, 0.28)' : 'rgba(45, 91, 99, 0.42)',
      landLabel: night ? '#cbd5e1' : '#1e3a42',
      seaFill: night ? 'rgba(56, 189, 248, 0.11)' : 'rgba(56, 189, 248, 0.08)',
      seaHover: night ? 'rgba(56, 189, 248, 0.22)' : 'rgba(56, 189, 248, 0.16)',
      seaBorder: night ? 'rgba(56, 189, 248, 0.42)' : 'rgba(56, 189, 248, 0.36)',
      seaLabel: night ? '#7dd3fc' : '#0369a1',
      riskFill: 'rgba(239, 68, 68, 0.15)',
      riskHover: 'rgba(239, 68, 68, 0.24)',
      riskBorder: night ? 'rgba(248, 113, 113, 0.85)' : 'rgba(220, 38, 38, 0.72)',
      routeSea: night ? '#38bdf8' : '#0284c7',
      routeRail: night ? '#64748b' : '#334155',
      routeRailTie: '#ffffff',
      routeRoad: night ? '#f59e0b' : '#d97706',
      routeTransfer: night ? '#34d399' : '#059669',
      routeTransferPending: night ? '#6ee7b7' : '#10b981',
      routeBlocked: '#dc2626',
      warehouseColor: night ? '#64ffc8' : '#1f464d',
      warehousePortColor: night ? '#38bdf8' : '#0369a1',
      warehouseWarnColor: '#dc2626',
      vehicleColor: night ? '#fbbf24' : '#b45309',
      tooltipBg: night ? 'rgba(8, 13, 24, 0.96)' : 'rgba(15, 23, 42, 0.95)',
      tooltipBorder: night ? 'rgba(100, 200, 255, 0.28)' : 'rgba(248, 250, 252, 0.18)',
      tooltipText: '#f8fafc',
      tooltipMuted: 'rgba(248, 250, 252, 0.68)'
    };
  }

  // Module state
  var state = {
    initialized: false,
    visible: true,
    weatherMode: false,
    theme: 'day',
    level: 'national',
    region: '全国',
    focusedSubRegion: null,
    stack: [{ level: 'national', region: '全国' }],
    mapData: null,
    currentGeo: null,
    seaPorts: [],
    hasActiveRisk: false,
    cardOpen: false,
    busy: false,
    layers: {
      transfer: true,
      blocked: true,
      sea: false,
      rail: false,
      road: false,
      weather: true
    },
    filter: {
      keyword: '',
      preset: 'default',
      open: false,
      searchItems: null,
      searchMeta: null,
      focusedRoute: null
    },
    engine: 'echarts'
  };

  var optsRef = {};
  var chart = null;
  var canvasEl = null;
  var amapEl = null;
  var amapMap = null;
  var amapOverlays = [];
  var amapTipEl = null;
  var amapTipRaf = 0;
  var amapTipPendingEv = null;
  var amapScriptPromise = null;
  var DIRECT_MUNICIPALITIES = ['北京市', '天津市', '上海市', '重庆市', '香港特别行政区', '澳门特别行政区', '台湾省'];
  var amapRenderToken = 0;
  var chinaGeoCache = null;
  var provinceGeoCache = {};
  var breadcrumbEl = null;
  var cardEl = null;
  var legendEl = null;
  var filterEl = null;
  var filterTimer = null;
  var toastEl = null;
  var toastTimer = null;
  var registeredMaps = {};
  var themeObserver = null;
  var resizeHandler = null;
  var reqSeq = 0;

  function showToast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add('gs-dd-is-show');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () {
      if (toastEl) toastEl.classList.remove('gs-dd-is-show');
    }, 2600);
  }

  function ensureShellDom() {
    if (!breadcrumbEl) {
      breadcrumbEl = document.createElement('nav');
      breadcrumbEl.className = 'gs-dd-breadcrumb';
      breadcrumbEl.setAttribute('aria-label', '地图下钻导航');
      document.body.appendChild(breadcrumbEl);
    }
    if (!cardEl) {
      cardEl = document.createElement('aside');
      cardEl.className = 'gs-dd-card';
      cardEl.setAttribute('aria-label', '区域详情卡片');
      document.body.appendChild(cardEl);
    }
    if (!legendEl) {
      legendEl = document.createElement('div');
      legendEl.className = 'gs-dd-legend';
      legendEl.setAttribute('role', 'toolbar');
      legendEl.setAttribute('aria-label', '货运图层切换开关');
      legendEl.innerHTML = [
        '<button type="button" class="gs-dd-leg-btn gs-dd-is-on" data-gs-dd-layer="transfer" aria-pressed="true" title="点击显示/隐藏当前待执行与运输中调拨单路线"><i class="gs-dd-leg-line gs-dd-transfer"></i>在途调拨</button>',
        '<button type="button" class="gs-dd-leg-btn gs-dd-is-on" data-gs-dd-layer="blocked" aria-pressed="true" title="点击显示/隐藏受阻路段与脉冲告警"><i class="gs-dd-leg-line gs-dd-blocked"></i>受阻路段</button>',
        '<button type="button" class="gs-dd-leg-btn gs-dd-is-off" data-gs-dd-layer="sea" aria-pressed="false" title="点击按需显示/隐藏散粮海运干线"><i class="gs-dd-leg-line gs-dd-sea"></i>海运</button>',
        '<button type="button" class="gs-dd-leg-btn gs-dd-is-off" data-gs-dd-layer="rail" aria-pressed="false" title="点击按需显示/隐藏货运铁路干线与编组枢纽"><i class="gs-dd-leg-line gs-dd-rail"></i>货运铁路</button>',
        '<button type="button" class="gs-dd-leg-btn gs-dd-is-off" data-gs-dd-layer="road" aria-pressed="false" title="点击按需显示/隐藏高级国道货运干线(G107/G102/G310/G104)"><i class="gs-dd-leg-line gs-dd-road"></i>高级国道</button>',
        '<button type="button" class="gs-dd-leg-btn gs-dd-is-on" data-gs-dd-layer="weather" aria-pressed="true" title="点击显示/隐藏气象预警区域染色"><i class="gs-dd-leg-swatch"></i>气象预警区</button>',
        '<span class="gs-dd-leg-sep"></span>',
        '<button type="button" class="gs-dd-leg-cta" data-gs-dd-action="open-planner">高德精细规划</button>'
      ].join('');
      legendEl.addEventListener('click', function (ev) {
        var plannerBtn = ev.target && ev.target.closest ? ev.target.closest('[data-gs-dd-action="open-planner"]') : null;
        if (plannerBtn) {
          openPlannerForCurrent();
          return;
        }
        var layerBtn = ev.target && ev.target.closest ? ev.target.closest('[data-gs-dd-layer]') : null;
        if (layerBtn) {
          var key = layerBtn.getAttribute('data-gs-dd-layer');
          if (key && Object.prototype.hasOwnProperty.call(state.layers, key)) {
            state.layers[key] = !state.layers[key];
            syncLegendButtons();
            rerenderCurrentView();
          }
        }
      });
      document.body.appendChild(legendEl);
    }
    if (!filterEl) {
      filterEl = document.createElement('div');
      filterEl.className = 'gs-dd-filter';
      filterEl.innerHTML = [
        '<div class="gs-dd-filter-bar">',
        '  <input type="text" class="gs-dd-filter-input" id="gsDdFilterInput" placeholder="筛选路线：如 武汉 / 郑州 武汉 / G107 / TR..." autocomplete="off">',
        '  <button type="button" class="gs-dd-filter-chip" id="gsDdFilterToggle">路线筛选</button>',
        '  <button type="button" class="gs-dd-filter-chip" id="gsDdFilterClear" hidden>清空</button>',
        '</div>',
        '<div class="gs-dd-filter-drop" id="gsDdFilterDrop">',
        '  <div class="gs-dd-filter-presets" id="gsDdFilterPresets"></div>',
        '  <div id="gsDdFilterFocusBanner"></div>',
        '  <div class="gs-dd-filter-list" id="gsDdFilterList"></div>',
        '</div>'
      ].join('');
      document.body.appendChild(filterEl);
      bindFilterEvents();
    }
    if (!amapTipEl) {
      amapTipEl = document.createElement('div');
      amapTipEl.className = 'gs-dd-amap-tip';
      document.body.appendChild(amapTipEl);
    }
    if (!toastEl) {
      toastEl = document.createElement('div');
      toastEl.className = 'gs-dd-toast';
      toastEl.setAttribute('role', 'status');
      document.body.appendChild(toastEl);
    }
  }

  function getCurrentUserInfo() {
    try {
      var raw = localStorage.getItem('gs_current_user');
      return raw ? JSON.parse(raw) : null;
    } catch (e) {
      return null;
    }
  }

  function getUserAnchorWarehouseId() {
    var u = getCurrentUserInfo();
    if (u && u.role === 'wh' && u.warehouse_id !== null && u.warehouse_id !== undefined) {
      return Number(u.warehouse_id);
    }
    return null;
  }

  function syncLegendButtons() {
    if (!legendEl) return;
    var btns = legendEl.querySelectorAll('[data-gs-dd-layer]');
    for (var i = 0; i < btns.length; i++) {
      var b = btns[i];
      var key = b.getAttribute('data-gs-dd-layer');
      var on = !!state.layers[key];
      b.classList.toggle('gs-dd-is-on', on);
      b.classList.toggle('gs-dd-is-off', !on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    }
  }

  function bindFilterEvents() {
    if (!filterEl) return;
    var input = filterEl.querySelector('#gsDdFilterInput');
    var toggleBtn = filterEl.querySelector('#gsDdFilterToggle');
    var clearBtn = filterEl.querySelector('#gsDdFilterClear');

    if (toggleBtn) {
      toggleBtn.addEventListener('click', function () {
        state.filter.open = !state.filter.open;
        renderFilterPanel();
      });
    }
    if (clearBtn) {
      clearBtn.addEventListener('click', function () {
        clearRouteFilter();
      });
    }
    if (input) {
      input.addEventListener('focus', function () {
        state.filter.open = true;
        renderFilterPanel();
      });
      input.addEventListener('input', function () {
        var val = input.value.trim();
        state.filter.keyword = val;
        state.filter.focusedRoute = null;
        if (filterTimer) clearTimeout(filterTimer);
        if (!val) {
          state.filter.searchItems = null;
          state.filter.searchMeta = null;
          renderFilterPanel();
          rerenderCurrentView();
          return;
        }
        filterTimer = setTimeout(function () {
          runBackendRouteSearch(val);
        }, 220);
      });
      input.addEventListener('keydown', function (ev) {
        if (ev.key === 'Enter') {
          ev.preventDefault();
          var val = input.value.trim();
          state.filter.keyword = val;
          state.filter.open = true;
          if (val) runBackendRouteSearch(val);
        } else if (ev.key === 'Escape') {
          state.filter.open = false;
          renderFilterPanel();
        }
      });
    }

    document.addEventListener('click', function (ev) {
      if (!filterEl || !state.filter.open) return;
      if (filterEl.contains(ev.target)) return;
      state.filter.open = false;
      renderFilterPanel();
    });
  }

  function runBackendRouteSearch(keyword) {
    var kw = String(keyword || '').trim();
    if (!kw) {
      state.filter.searchItems = null;
      state.filter.searchMeta = null;
      renderFilterPanel();
      rerenderCurrentView();
      return Promise.resolve();
    }
    var params = new URLSearchParams();
    params.set('keyword', kw);
    var anchorWhId = getUserAnchorWarehouseId();
    if (anchorWhId) params.set('from_warehouse_id', String(anchorWhId));
    return fetch('/api/v1/supply/routes/search?' + params.toString(), {
      method: 'GET',
      headers: getAuthHeaders()
    })
      .then(function (r) { return r.json(); })
      .then(function (res) {
        if (res && res.code === 200 && res.data) {
          state.filter.searchItems = Array.isArray(res.data.items) ? res.data.items : [];
          state.filter.searchMeta = res.data;
        } else {
          state.filter.searchItems = [];
          state.filter.searchMeta = null;
        }
        renderFilterPanel();
        rerenderCurrentView();
      })
      .catch(function () {
        state.filter.searchItems = null;
        renderFilterPanel();
      });
  }

  function clearRouteFilter() {
    state.filter.keyword = '';
    state.filter.preset = 'default';
    state.filter.searchItems = null;
    state.filter.searchMeta = null;
    state.filter.focusedRoute = null;
    state.layers.transfer = true;
    state.layers.blocked = true;
    state.layers.sea = false;
    state.layers.rail = false;
    state.layers.road = false;
    if (filterEl) {
      var input = filterEl.querySelector('#gsDdFilterInput');
      if (input) input.value = '';
    }
    syncLegendButtons();
    renderFilterPanel();
    rerenderCurrentView();
  }

  function applyFilterPreset(presetKey) {
    state.filter.preset = presetKey;
    state.filter.focusedRoute = null;
    if (presetKey === 'default') {
      state.layers.transfer = true;
      state.layers.blocked = true;
      state.layers.sea = false;
      state.layers.rail = false;
      state.layers.road = false;
    } else if (presetKey === 'transfers') {
      state.layers.transfer = true;
      state.layers.blocked = true;
      state.layers.sea = false;
      state.layers.rail = false;
      state.layers.road = false;
    } else if (presetKey === 'blocked') {
      state.layers.transfer = false;
      state.layers.blocked = true;
      state.layers.sea = false;
      state.layers.rail = false;
      state.layers.road = false;
    } else if (presetKey === 'all') {
      state.layers.transfer = true;
      state.layers.blocked = true;
      state.layers.sea = true;
      state.layers.rail = true;
      state.layers.road = true;
    } else if (presetKey === 'my_wh') {
      state.layers.transfer = true;
      state.layers.blocked = true;
      state.layers.sea = true;
      state.layers.rail = true;
      state.layers.road = true;
    }
    syncLegendButtons();
    renderFilterPanel();
    rerenderCurrentView();
  }

  function getActiveRouteList() {
    if (state.filter.focusedRoute) {
      return [state.filter.focusedRoute];
    }
    if (state.filter.keyword && Array.isArray(state.filter.searchItems)) {
      return state.filter.searchItems;
    }
    var raw = (state.mapData && Array.isArray(state.mapData.routes)) ? state.mapData.routes : [];
    var preset = state.filter.preset || 'default';
    if (preset === 'transfers') {
      return raw.filter(function (r) { return r && r.is_transfer_order; });
    }
    if (preset === 'blocked') {
      return raw.filter(function (r) { return r && String(r.status || '').toUpperCase() === 'BLOCKED'; });
    }
    if (preset === 'my_wh') {
      var myWhId = getUserAnchorWarehouseId();
      if (myWhId) {
        return raw.filter(function (r) {
          if (!r) return false;
          if (r.is_transfer_order) {
            return Number(r.from_warehouse_id) === myWhId || Number(r.to_warehouse_id) === myWhId;
          }
          // 同步保留途经本仓所在城市的干线
          var myWh = ((state.mapData && state.mapData.warehouses) || []).filter(function (w) { return Number(w.id) === myWhId; })[0];
          if (!myWh) return false;
          var hay = String(r.pass_regions || '') + ' ' + String(r.start_node || '') + ' ' + String(r.end_node || '');
          return hay.indexOf(myWh.name) !== -1 || (myWh.address && hay.indexOf(myWh.address.slice(0, 2)) !== -1);
        });
      }
    }
    return raw;
  }

  function renderFilterPanel() {
    if (!filterEl) return;
    filterEl.classList.toggle('gs-dd-is-open', !!state.filter.open);
    var toggleBtn = filterEl.querySelector('#gsDdFilterToggle');
    var clearBtn = filterEl.querySelector('#gsDdFilterClear');
    var presetsEl = filterEl.querySelector('#gsDdFilterPresets');
    var focusBannerEl = filterEl.querySelector('#gsDdFilterFocusBanner');
    var listEl = filterEl.querySelector('#gsDdFilterList');

    var activeList = getActiveRouteList();
    var hasFilter = !!(state.filter.keyword || state.filter.focusedRoute || state.filter.preset !== 'default');
    if (clearBtn) clearBtn.hidden = !hasFilter;
    if (toggleBtn) {
      toggleBtn.classList.toggle('gs-dd-is-active', hasFilter || state.filter.open);
      toggleBtn.textContent = state.filter.focusedRoute
        ? '已聚焦 1 条'
        : (state.filter.keyword ? ('命中 ' + activeList.length + ' 条') : ('路线筛选 (' + activeList.length + ')'));
    }

    var myWhId = getUserAnchorWarehouseId();
    if (presetsEl) {
      var presets = [
        { k: 'default', label: '精简(调拨+受阻)' },
        { k: 'transfers', label: '仅在途调拨' },
        { k: 'blocked', label: '仅受阻路段' },
        { k: 'all', label: '全部海陆干线' }
      ];
      if (myWhId) {
        presets.splice(1, 0, { k: 'my_wh', label: '本仓关联' });
      }
      presetsEl.innerHTML = presets.map(function (pr) {
        var on = state.filter.preset === pr.k && !state.filter.keyword && !state.filter.focusedRoute;
        return '<button type="button" class="gs-dd-filter-chip' + (on ? ' gs-dd-is-active' : '') + '" data-gs-preset="' + pr.k + '">' + pr.label + '</button>';
      }).join('');
      var pBtns = presetsEl.querySelectorAll('[data-gs-preset]');
      for (var i = 0; i < pBtns.length; i++) {
        pBtns[i].addEventListener('click', function () {
          state.filter.keyword = '';
          state.filter.searchItems = null;
          var inp = filterEl.querySelector('#gsDdFilterInput');
          if (inp) inp.value = '';
          applyFilterPreset(this.getAttribute('data-gs-preset'));
        });
      }
    }

    if (focusBannerEl) {
      if (state.filter.focusedRoute) {
        focusBannerEl.innerHTML =
          '<div class="gs-dd-filter-focus-banner">' +
            '<span>聚焦：<b>' + escapeHtml(state.filter.focusedRoute.route_name) + '</b></span>' +
            '<button type="button" class="gs-dd-filter-chip" id="gsDdUnfocusBtn">取消聚焦</button>' +
          '</div>';
        var unBtn = focusBannerEl.querySelector('#gsDdUnfocusBtn');
        if (unBtn) {
          unBtn.addEventListener('click', function () {
            state.filter.focusedRoute = null;
            renderFilterPanel();
            rerenderCurrentView();
          });
        }
      } else if (state.filter.searchMeta && state.filter.searchMeta.is_pair_query) {
        var oLbl = (state.filter.searchMeta.origin && state.filter.searchMeta.origin.label) || '';
        var dLbl = (state.filter.searchMeta.destination && state.filter.searchMeta.destination.label) || '';
        focusBannerEl.innerHTML =
          '<div class="gs-dd-filter-focus-banner">' +
            '<span>精准匹配：<b>' + escapeHtml(oLbl + ' → ' + dLbl) + '</b>（共 ' + activeList.length + ' 条）</span>' +
          '</div>';
      } else {
        focusBannerEl.innerHTML = '';
      }
    }

    if (listEl) {
      var listPool = state.filter.focusedRoute
        ? (Array.isArray(state.filter.searchItems) ? state.filter.searchItems : ((state.mapData && state.mapData.routes) || []))
        : activeList;
      if (!listPool.length) {
        listEl.innerHTML = '<div style="padding:12px;text-align:center;color:var(--muted);font-size:11px;">暂无匹配路线，试试输入「武汉」「郑州 武汉」「G107」</div>';
      } else {
        listEl.innerHTML = listPool.slice(0, 20).map(function (rt, idx) {
          var isFocused = state.filter.focusedRoute && state.filter.focusedRoute.id === rt.id;
          var isTr = !!rt.is_transfer_order;
          var isBlk = String(rt.status || '').toUpperCase() === 'BLOCKED';
          var tagCls = isBlk ? 'is-blocked' : (isTr ? 'is-transfer' : 'is-normal');
          var tagTxt = isBlk ? (rt.blocked_segment_summary ? rt.blocked_segment_summary.replace(/^该干线/, '') : '局部受阻') : (isTr ? (rt.order_status || '调拨中') : modeLabel(rt.mode).replace('干线', ''));
          var sub = (isTr ? (escapeHtml(rt.grain_type || '') + ' ' + escapeHtml(rt.quantity || '') + '吨 · ') : '') +
            escapeHtml(modeLabel(rt.mode).replace('干线', '')) +
            (rt.base_hours ? (' · 约 ' + escapeHtml(rt.base_hours) + 'h') : '');
          return '<button type="button" class="gs-dd-filter-item' + (isFocused ? ' gs-dd-is-focused' : '') + '" data-gs-route-idx="' + idx + '">' +
            '<div style="min-width:0;flex:1;">' +
              '<div class="gs-dd-filter-item-title">' + escapeHtml(rt.route_name) + '</div>' +
              '<div class="gs-dd-filter-item-sub">' + sub + '</div>' +
            '</div>' +
            '<span class="gs-dd-filter-tag ' + tagCls + '">' + escapeHtml(tagTxt) + '</span>' +
          '</button>';
        }).join('');
        var items = listEl.querySelectorAll('[data-gs-route-idx]');
        for (var j = 0; j < items.length; j++) {
          items[j].addEventListener('click', function () {
            var idx = Number(this.getAttribute('data-gs-route-idx'));
            var picked = listPool[idx];
            if (!picked) return;
            state.filter.focusedRoute = (state.filter.focusedRoute && state.filter.focusedRoute.id === picked.id) ? null : picked;
            renderFilterPanel();
            rerenderCurrentView();
          });
        }
      }
    }
  }

  function openPlannerForCurrent(extra) {
    var payload = Object.assign({
      region: state.focusedSubRegion || state.region,
      level: state.level
    }, extra || {});
    if (typeof optsRef.onOpenPlanner === 'function') {
      optsRef.onOpenPlanner(payload);
      return;
    }
    if (global.GrainShieldAmapPlanner && typeof global.GrainShieldAmapPlanner.open === 'function') {
      global.GrainShieldAmapPlanner.open(payload);
    } else {
      showToast('高德精细规划模块尚未加载');
    }
  }

  function renderBreadcrumb() {
    if (!breadcrumbEl) return;
    if (!state.visible) {
      breadcrumbEl.classList.add('gs-dd-is-hidden');
      return;
    }
    breadcrumbEl.classList.remove('gs-dd-is-hidden');

    var html = [];
    for (var i = 0; i < state.stack.length; i++) {
      var item = state.stack[i];
      var isLast = i === state.stack.length - 1;
      if (i > 0) {
        html.push('<span class="gs-dd-crumb-sep" aria-hidden="true">›</span>');
      }
      html.push(
        '<button type="button" class="gs-dd-crumb-btn' + (isLast ? ' gs-dd-is-current' : '') + '" data-crumb-idx="' + i + '">' +
          escapeHtml(item.region) +
        '</button>'
      );
    }

    var activeRisks = getActiveRisks();
    if (activeRisks.length > 0) {
      html.push(
        '<span class="gs-dd-crumb-badge gs-dd-badge-risk">' +
          '<i class="gs-dd-pulse-dot"></i>' +
          '气象预警 ' + activeRisks.length +
        '</span>'
      );
    } else if (state.weatherMode) {
      html.push('<span class="gs-dd-crumb-badge gs-dd-badge-weather">气象叠加已开启</span>');
    }

    breadcrumbEl.innerHTML = html.join('');
    var btns = breadcrumbEl.querySelectorAll('.gs-dd-crumb-btn');
    for (var j = 0; j < btns.length; j++) {
      btns[j].addEventListener('click', function () {
        var idx = Number(this.getAttribute('data-crumb-idx'));
        if (isNaN(idx) || idx >= state.stack.length - 1) return;
        var target = state.stack[idx];
        state.stack = state.stack.slice(0, idx + 1);
        state.focusedSubRegion = null;
        if (target.level === 'national') {
          state.cardOpen = false;
        }
        loadAndRender(target.level, target.region, false);
      });
    }
  }

  function getActiveRisks() {
    var risks = (state.mapData && Array.isArray(state.mapData.risks)) ? state.mapData.risks : [];
    return risks.filter(function (r) {
      return r && (r.is_active === true || r.is_active === 1 || r.is_active === '1');
    });
  }

  function findRiskForName(name) {
    if (!name || !state.mapData || !Array.isArray(state.mapData.risks)) return null;
    var risks = state.mapData.risks;
    for (var i = 0; i < risks.length; i++) {
      var r = risks[i];
      if (!r) continue;
      if (r.region_name === name) return r;
    }
    return null;
  }

  function findActiveRiskForName(name) {
    var r = findRiskForName(name);
    if (r && (r.is_active === true || r.is_active === 1)) return r;
    return null;
  }

  function findBlockedRoutesForRegion(regionName) {
    var routes = (state.mapData && Array.isArray(state.mapData.routes)) ? state.mapData.routes : [];
    return routes.filter(function (rt) {
      if (!rt || String(rt.status || '').toUpperCase() !== 'BLOCKED') return false;
      if (!regionName || regionName === '全国') return true;
      var affected = normalizeArray(rt.affected_regions);
      var pass = normalizeArray(rt.pass_regions);
      return affected.indexOf(regionName) !== -1 || pass.indexOf(regionName) !== -1 ||
        String(rt.risk_source || '').indexOf(regionName) !== -1;
    });
  }

  function renderDetailCard() {
    if (!cardEl) return;
    if (!state.visible || !state.cardOpen || !state.mapData) {
      cardEl.classList.remove('gs-dd-is-open');
      return;
    }

    var focusName = state.focusedSubRegion || state.region;
    var warehouses = Array.isArray(state.mapData.warehouses) ? state.mapData.warehouses : [];
    var routes = Array.isArray(state.mapData.routes) ? state.mapData.routes : [];
    var summary = state.mapData.summary || {};

    var totalStock = 0;
    var totalCap = 0;
    var totalAlerts = 0;
    for (var i = 0; i < warehouses.length; i++) {
      totalStock += Number(warehouses[i].total_stock) || 0;
      totalCap += Number(warehouses[i].capacity) || 0;
      totalAlerts += Number(warehouses[i].pending_alerts) || 0;
    }
    if (summary.total_stock !== undefined && totalStock === 0) totalStock = Number(summary.total_stock) || 0;
    if (summary.total_capacity !== undefined && totalCap === 0) totalCap = Number(summary.total_capacity) || 0;
    if (summary.pending_alerts !== undefined && totalAlerts === 0) totalAlerts = Number(summary.pending_alerts) || 0;

    var pct = totalCap > 0 ? Math.min(100, Math.round((totalStock / totalCap) * 100)) : 0;

    var activeRisks = getActiveRisks();
    var focusedRisk = state.focusedSubRegion ? findActiveRiskForName(state.focusedSubRegion) : null;
    var displayRisks = focusedRisk ? [focusedRisk] : activeRisks;
    var blockedRoutes = findBlockedRoutesForRegion(state.focusedSubRegion || (state.level === 'national' ? '' : state.region));

    var riskHtml = '';
    if (displayRisks.length > 0) {
      var r0 = displayRisks[0];
      riskHtml = [
        '<div class="gs-dd-risk-box">',
        '  <div class="gs-dd-risk-head">',
        '    <span>' + escapeHtml(r0.region_name) + ' · ' + escapeHtml(r0.risk_type || '气象') + escapeHtml(r0.risk_level || '') + '色预警</span>',
        '    <span>受阻 ' + blockedRoutes.length + ' 条</span>',
        '  </div>',
        '  <p class="gs-dd-risk-desc">' + escapeHtml(r0.risk_desc || '气象异常预警中，请及时切换避险线路。') + '</p>',
        '</div>'
      ].join('');
    } else {
      riskHtml = [
        '<div class="gs-dd-safe-box">',
        '  <i class="gs-dd-safe-dot"></i>',
        '  <span>当前区域气象态势平稳，干线运力畅通</span>',
        '</div>'
      ].join('');
    }

    var whHtml = '';
    if (warehouses.length > 0) {
      var items = warehouses.slice(0, 8).map(function (w) {
        var wStock = Number(w.total_stock) || 0;
        var wCap = Number(w.capacity) || 0;
        var wPct = wCap > 0 ? Math.round((wStock / wCap) * 100) : 0;
        var wBar = Math.min(100, Math.max(wPct > 0 ? 3 : 0, wPct));
        var wBarColor = wPct > 100 ? '#dc2626' : (wPct >= 85 ? '#d97706' : 'var(--accent)');
        var alertBadge = (Number(w.pending_alerts) || 0) > 0
          ? '<span class="gs-dd-pill-alert">告警 ' + Number(w.pending_alerts) + '</span>'
          : '<span style="font-size:10.5px;font-weight:700;color:' + wBarColor + ';">' + (wPct > 100 ? '超额' : (wPct + '%')) + '</span>';
        return [
          '<div class="gs-dd-wh-item">',
          '  <div class="gs-dd-wh-top">',
          '    <span class="gs-dd-wh-name" title="' + escapeHtml(w.name) + '">' + escapeHtml(w.name) + '</span>',
          alertBadge,
          '  </div>',
          '  <div class="gs-dd-cap-bar" style="height:4px;margin:5px 0 4px;"><div class="gs-dd-cap-fill" style="width:' + wBar + '%;background:' + wBarColor + ';"></div></div>',
          '  <div class="gs-dd-wh-meta">',
          '    <span>单库库存 ' + escapeHtml(formatTons(wStock)) + '</span>',
          '    <span>单库库容 ' + escapeHtml(formatTons(wCap)) + '</span>',
          '  </div>',
          '</div>'
        ].join('');
      });
      whHtml = [
        '<div>',
        '  <div class="gs-dd-sec-title"><span>区域枢纽粮仓</span><span>' + warehouses.length + ' 座</span></div>',
        '  <div class="gs-dd-wh-list">' + items.join('') + '</div>',
        '</div>'
      ].join('');
    } else {
      whHtml = [
        '<div>',
        '  <div class="gs-dd-sec-title"><span>区域枢纽粮仓</span><span>0 座</span></div>',
        '  <div class="gs-dd-wh-item" style="color:var(--muted);">当前区划暂无直属接入粮库，可查看途经干线或返回上级。</div>',
        '</div>'
      ].join('');
    }

    var routeBadge = '';
    if (blockedRoutes.length > 0) {
      routeBadge = [
        '<div>',
        '  <div class="gs-dd-sec-title"><span>受阻关联干线</span><span style="color:#dc2626;">' + blockedRoutes.length + ' 条阻断</span></div>',
        '  <div class="gs-dd-wh-list">',
        blockedRoutes.slice(0, 3).map(function (rt) {
          return [
            '<div class="gs-dd-wh-item" style="border-color:rgba(220,38,38,.35);">',
            '  <div class="gs-dd-wh-top">',
            '    <span class="gs-dd-wh-name">' + escapeHtml(rt.route_name) + '</span>',
            '    <span class="gs-dd-pill-alert">阻断</span>',
            '  </div>',
            '  <div class="gs-dd-wh-meta">',
            '    <span>' + escapeHtml(rt.capacity_impact || '运力受限') + '</span>',
            '  </div>',
            '</div>'
          ].join('');
        }).join(''),
        '  </div>',
        '</div>'
      ].join('');
    }

    var isSimActive = activeRisks.length > 0;
    var simLeftScenario = (state.level === 'sea' || focusName.indexOf('海') !== -1) ? 'east_sea_typhoon' : 'harbin_rainstorm';
    var simLeftLabel = simLeftScenario === 'east_sea_typhoon' ? '模拟东海台风' : '模拟产区暴雨';

    cardEl.innerHTML = [
      '<div class="gs-dd-card-head">',
      '  <div>',
      '    <h3 class="gs-dd-card-title">' + escapeHtml(focusName) + '</h3>',
      '    <div class="gs-dd-card-sub">',
      '      <span class="gs-dd-level-tag">' + escapeHtml(state.focusedSubRegion ? '下钻聚焦区域' : levelLabel(state.level)) + '</span>',
      '      <span>干线 ' + routes.length + ' 条</span>',
      '    </div>',
      '  </div>',
      '  <button type="button" class="gs-dd-card-close" data-gs-dd-close aria-label="关闭区域卡片">×</button>',
      '</div>',
      '<div class="gs-dd-card-body">',
      riskHtml,
      '  <div class="gs-dd-kpi-grid">',
      '    <div class="gs-dd-kpi"><span class="gs-dd-kpi-label">粮仓数</span><b class="gs-dd-kpi-val">' + warehouses.length + '</b></div>',
      '    <div class="gs-dd-kpi"><span class="gs-dd-kpi-label">库容占用</span><b class="gs-dd-kpi-val">' + pct + '%</b></div>',
      '    <div class="gs-dd-kpi"><span class="gs-dd-kpi-label">待处理告警</span><b class="gs-dd-kpi-val' + (totalAlerts > 0 ? ' gs-dd-warn' : '') + '">' + totalAlerts + '</b></div>',
      '  </div>',
      '  <div>',
      '    <div class="gs-dd-cap-meta"><span>总库存 ' + escapeHtml(formatTons(totalStock)) + '</span><span>总库容 ' + escapeHtml(formatTons(totalCap)) + '</span></div>',
      '    <div class="gs-dd-cap-bar"><div class="gs-dd-cap-fill" style="width:' + pct + '%;"></div></div>',
      '  </div>',
      whHtml,
      routeBadge,
      '  <div class="gs-dd-actions">',
      '    <button type="button" class="gs-dd-btn-primary" data-gs-dd-planner>进入高德精细规划</button>',
      '    <div class="gs-dd-sim-row">',
      '      <button type="button" class="gs-dd-btn-sim gs-dd-btn-danger" data-gs-dd-sim="' + simLeftScenario + '">' + simLeftLabel + '</button>',
      '      <button type="button" class="gs-dd-btn-sim" data-gs-dd-sim="reset"' + (isSimActive ? '' : ' title="恢复全部模拟风险"') + '>恢复常态</button>',
      '    </div>',
      '  </div>',
      '</div>'
    ].join('');

    cardEl.classList.add('gs-dd-is-open');

    var closeBtn = cardEl.querySelector('[data-gs-dd-close]');
    if (closeBtn) {
      closeBtn.addEventListener('click', function () {
        state.cardOpen = false;
        cardEl.classList.remove('gs-dd-is-open');
      });
    }
    var plannerBtn = cardEl.querySelector('[data-gs-dd-planner]');
    if (plannerBtn) {
      plannerBtn.addEventListener('click', function () {
        openPlannerForCurrent();
      });
    }
    var simBtns = cardEl.querySelectorAll('[data-gs-dd-sim]');
    for (var s = 0; s < simBtns.length; s++) {
      simBtns[s].addEventListener('click', function () {
        var sc = this.getAttribute('data-gs-dd-sim');
        triggerSimulateRisk(sc, sc !== 'reset', this);
      });
    }
  }

  function triggerSimulateRisk(scenario, active, btnEl) {
    if (btnEl) btnEl.disabled = true;
    fetch('/api/v1/supply/simulate-risk', {
      method: 'POST',
      headers: Object.assign({ 'Content-Type': 'application/json' }, getAuthHeaders()),
      body: JSON.stringify({ scenario: scenario, active: active })
    })
      .then(function (r) { return r.json(); })
      .then(function (res) {
        if (res && res.code === 200) {
          if (active) {
            state.weatherMode = true;
          }
          showToast(res.msg || (active ? '气象风险模拟已激活' : '模拟风险已解除'));
          global.dispatchEvent(new CustomEvent('gs:supply-risk-changed', { detail: res.data || {} }));
          return refresh();
        }
        showToast((res && res.msg) || '模拟接口调用失败');
      })
      .catch(function () {
        showToast('模拟接口请求异常，请检查后端服务');
      })
      .finally(function () {
        if (btnEl) btnEl.disabled = false;
      });
  }

  function buildTooltipHtml(params) {
    if (!params) return '';
    var data = params.data || {};
    var seriesName = params.seriesName || '';
    var p = getPalette(state.theme);

    // 1. Route tooltip (sea / rail / road / transfer / blocked, 支持多段式局部区段提示)
    if (
      seriesName === 'supply_routes' ||
      seriesName === 'sea_routes' ||
      seriesName === 'rail_base' ||
      seriesName === 'rail_ties' ||
      seriesName === 'road_routes' ||
      seriesName === 'transfer_routes' ||
      seriesName === 'blocked_routes'
    ) {
      var rt = data.route || {};
      var seg = data.segment || null;
      var isSegBlocked = seg ? (String(seg.status || '').toUpperCase() === 'BLOCKED') : (seriesName === 'blocked_routes' || String(rt.status || '').toUpperCase() === 'BLOCKED');
      var isTransfer = !!rt.is_transfer_order;
      var statusBadge = isSegBlocked
        ? '<span style="padding:1px 7px;border-radius:4px;background:rgba(220,38,38,.25);color:#fca5a5;font-weight:600;font-size:11px;">区段阻断</span>'
        : (isTransfer
            ? '<span style="padding:1px 7px;border-radius:4px;background:rgba(16,185,129,.22);color:#6ee7b7;font-weight:600;font-size:11px;">' + escapeHtml(rt.order_status || '调拨在途') + '</span>'
            : '<span style="padding:1px 7px;border-radius:4px;background:rgba(16,185,129,.22);color:#6ee7b7;font-weight:600;font-size:11px;">当前区段畅通</span>');
      var segRangeText = (seg && seg.from_label && seg.to_label) ? ('（' + seg.from_label + ' — ' + seg.to_label + '）') : '';
      var lines = [
        '<div style="min-width:235px;max-width:335px;white-space:normal;line-height:1.5;font-size:12px;">',
        '  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px;">',
        '    <b style="font-size:13.5px;color:#fff;">' + escapeHtml(rt.route_name || params.name) + '</b>',
        statusBadge,
        '  </div>',
        '  <div style="color:' + p.tooltipMuted + ';font-size:11px;margin-bottom:5px;">' +
          escapeHtml(modeLabel(rt.mode)) + escapeHtml(segRangeText) +
          (rt.base_hours ? (' · 预计 ' + escapeHtml(rt.base_hours) + 'h') : '') +
        '  </div>',
        '  <div style="color:' + p.tooltipMuted + ';font-size:11px;margin-bottom:5px;">' +
          escapeHtml(rt.start_node || '') + ' → ' + escapeHtml(rt.end_node || '') +
        '  </div>'
      ];
      if (isTransfer) {
        lines.push(
          '<div style="color:#6ee7b7;font-size:11px;margin-bottom:5px;">' +
            '调拨批次：<b>' + escapeHtml(rt.batch_no || '') + '</b> · ' +
            escapeHtml(rt.grain_type || '') + ' ' + escapeHtml(rt.quantity || '') + ' 吨' +
            (rt.corridor_name ? (' · 依托 ' + escapeHtml(rt.corridor_name)) : '') +
          '</div>'
        );
      }
      if (isSegBlocked) {
        var affected = normalizeArray((seg && seg.affected_regions && seg.affected_regions.length) ? seg.affected_regions : rt.affected_regions).join('、');
        lines.push('<div style="border-top:1px solid ' + p.tooltipBorder + ';padding-top:6px;margin-top:4px;">');
        lines.push('  <div style="color:#fca5a5;margin-bottom:3px;"><b>风险来源：</b>' + escapeHtml((seg && seg.risk_source) || rt.risk_source || '区域极端气象预警') + '</div>');
        if (affected) {
          lines.push('  <div style="color:#fecaca;margin-bottom:3px;"><b>受阻区段：</b>' + escapeHtml(affected) + '</div>');
        }
        lines.push('  <div style="color:#fde68a;margin-bottom:3px;"><b>影响运力：</b>' + escapeHtml(rt.capacity_impact || '受灾区段运力受限') + '</div>');
        lines.push('  <div style="color:#6ee7b7;"><b>替代建议：</b>' + escapeHtml(rt.alternative_advice || '建议切换周边畅通干线绕行避险') + '</div>');
        lines.push('</div>');
      } else {
        var passList = normalizeArray(rt.pass_regions).slice(0, 6).join(' → ');
        lines.push('<div style="border-top:1px solid ' + p.tooltipBorder + ';padding-top:6px;margin-top:4px;color:' + p.tooltipMuted + ';font-size:11px;">');
        if (rt.blocked_segment_summary) {
          lines.push('  <div style="color:#fbbf24;margin-bottom:4px;font-weight:600;">⚠ 干线提示：' + escapeHtml((seg && seg.route_risk_notice) || rt.blocked_segment_summary) + '</div>');
        }
        if (passList) {
          lines.push('  <div>途经：' + escapeHtml(passList) + '</div>');
        }
        lines.push('  <div>当前区段状态：运行平稳，无气象阻断</div>');
        lines.push('</div>');
      }
      lines.push('</div>');
      return lines.join('');
    }

    // 1b. Blocked warning icon tooltip
    if (seriesName === 'blocked_warn_markers') {
      var warnRoutes = Array.isArray(data.routes) ? data.routes : [];
      var wFirst = warnRoutes[0] || {};
      var routeNamesHtml = warnRoutes.map(function (r) {
        return '<div style="color:#fecaca;font-size:11px;">• ' + escapeHtml(r.route_name) + '</div>';
      }).join('');
      return [
        '<div style="min-width:230px;max-width:320px;white-space:normal;line-height:1.5;font-size:12px;">',
        '  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:5px;">',
        '    <b style="font-size:13.5px;color:#fca5a5;">⚠ 受灾阻断预警点 · ' + escapeHtml(data.regionName || params.name) + '</b>',
        '    <span style="padding:1px 6px;border-radius:4px;background:rgba(220,38,38,.28);color:#fecaca;font-size:10.5px;">' + warnRoutes.length + '条受阻</span>',
        '  </div>',
        '  <div style="color:#fca5a5;margin-bottom:4px;"><b>风险来源：</b>' + escapeHtml(wFirst.risk_source || '区域极端气象预警') + '</div>',
        routeNamesHtml,
        wFirst.capacity_impact ? '<div style="color:#fde68a;font-size:11px;margin-top:4px;"><b>影响运力：</b>' + escapeHtml(wFirst.capacity_impact) + '</div>' : '',
        wFirst.alternative_advice ? '<div style="color:#6ee7b7;font-size:11px;margin-top:3px;"><b>替代建议：</b>' + escapeHtml(wFirst.alternative_advice) + '</div>' : '',
        '</div>'
      ].join('');
    }

    // 1c. Rail hub tooltip
    if (seriesName === 'rail_hubs') {
      return [
        '<div style="min-width:155px;line-height:1.5;font-size:12px;">',
        '  <b style="color:#f8fafc;">铁路枢纽 · ' + escapeHtml(params.name) + '</b>',
        '  <div style="color:' + p.tooltipMuted + ';font-size:11px;margin-top:3px;">北粮南运铁路编组与中转节点</div>',
        '</div>'
      ].join('');
    }

    // 2. Warehouse / Port tooltip
    if (seriesName === 'warehouses' || seriesName === 'sea_ports') {
      var wh = data.warehouse || {};
      if (seriesName === 'sea_ports' && !wh.id) {
        return [
          '<div style="min-width:170px;line-height:1.5;font-size:12px;">',
          '  <b style="font-size:13px;color:#7dd3fc;">' + escapeHtml(data.name || params.name) + '</b>',
          '  <div style="color:' + p.tooltipMuted + ';font-size:11px;margin-top:3px;">沿海枢纽港口 · ' + escapeHtml(data.subSea || data.sea || '') + '</div>',
          '</div>'
        ].join('');
      }
      var alerts = Number(wh.pending_alerts) || 0;
      var wStockNum = Number(wh.total_stock) || 0;
      var wCapNum = Number(wh.capacity) || 0;
      var wPctNum = wCapNum > 0 ? Math.round((wStockNum / wCapNum) * 100) : 0;
      var wBarNum = Math.min(100, Math.max(wPctNum > 0 ? 3 : 0, wPctNum));
      var wPctColor = wPctNum > 100 ? '#f87171' : (wPctNum >= 85 ? '#fbbf24' : '#6ee7b7');
      var stockText = formatTons(wStockNum);
      var capText = formatTons(wCapNum);
      var stockLines = '';
      if (Array.isArray(wh.stocks) && wh.stocks.length > 0) {
        stockLines = '<div style="margin-top:5px;color:' + p.tooltipMuted + ';font-size:11px;">' +
          wh.stocks.map(function (st) {
            return escapeHtml(st.grain_type) + ' ' + escapeHtml(formatTons(st.quantity));
          }).join(' / ') +
        '</div>';
      }
      return [
        '<div style="min-width:220px;max-width:305px;white-space:normal;line-height:1.5;font-size:12px;">',
        '  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">',
        '    <b style="font-size:13px;color:#fff;">' + escapeHtml(wh.name || params.name) + '</b>',
        alerts > 0 ? '<span style="padding:1px 6px;border-radius:4px;background:rgba(220,38,38,.25);color:#fca5a5;font-size:10.5px;">告警 ' + alerts + '</span>' : '',
        '  </div>',
        wh.address ? '<div style="color:' + p.tooltipMuted + ';font-size:11px;margin-top:2px;">' + escapeHtml(wh.address) + '</div>' : '',
        '  <div style="border-top:1px solid ' + p.tooltipBorder + ';margin-top:6px;padding-top:6px;">',
        '    <div style="display:flex;justify-content:space-between;align-items:center;font-size:11.5px;margin-bottom:4px;">',
        '      <span>单库库容占用</span>',
        '      <b style="color:' + wPctColor + ';">' + (wPctNum > 100 ? '超额 (>100%)' : (wPctNum + '%')) + '</b>',
        '    </div>',
        '    <div style="height:5px;border-radius:4px;background:rgba(255,255,255,.14);overflow:hidden;margin-bottom:5px;">',
        '      <div style="height:100%;width:' + wBarNum + '%;background:' + wPctColor + ';"></div>',
        '    </div>',
        '    <div style="display:flex;justify-content:space-between;font-size:11px;color:' + p.tooltipMuted + ';">',
        '      <span>库存：<b style="color:#fff;">' + escapeHtml(stockText) + '</b></span>',
        '      <span>库容：' + escapeHtml(capText) + '</span>',
        '    </div>',
        '  </div>',
        stockLines,
        '</div>'
      ].join('');
    }

    // 3. Vehicle tooltip
    if (seriesName === 'vehicles') {
      var v = data.vehicle || {};
      return [
        '<div style="min-width:170px;line-height:1.5;font-size:12px;">',
        '  <b style="color:#fde68a;">在途车辆 · ' + escapeHtml(v.plate_number || params.name) + '</b>',
        '  <div style="color:' + p.tooltipMuted + ';font-size:11px;margin-top:3px;">状态：' + escapeHtml(v.driving_status || '行驶中') + '</div>',
        v.order_id ? '  <div style="color:' + p.tooltipMuted + ';font-size:11px;">关联调拨单：#' + escapeHtml(v.order_id) + '</div>' : '',
        '</div>'
      ].join('');
    }

    // 4. Region / Sea / City / County polygon tooltip
    var name = params.name || '';
    var risk = findActiveRiskForName(name);
    var blocked = findBlockedRoutesForRegion(name);
    var regionIsSea = isSeaName(name) || state.level === 'sea';
    var tag = regionIsSea ? '战略海域' : (state.level === 'national' ? '省级行政区' : (state.level === 'province' ? '地级市' : '区县'));

    var out = [
      '<div style="min-width:205px;max-width:305px;white-space:normal;line-height:1.5;font-size:12px;">',
      '  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">',
      '    <b style="font-size:14px;color:#fff;">' + escapeHtml(name) + '</b>',
      '    <span style="padding:1px 6px;border-radius:4px;background:rgba(255,255,255,.1);color:' + p.tooltipMuted + ';font-size:10px;">' + tag + '</span>',
      '  </div>'
    ];

    if (risk) {
      out.push('<div style="border-top:1px solid ' + p.tooltipBorder + ';margin-top:6px;padding-top:6px;">');
      out.push('  <div style="color:#fca5a5;font-weight:600;margin-bottom:3px;">⚠ ' + escapeHtml(risk.risk_type || '气象') + escapeHtml(risk.risk_level || '') + '色预警</div>');
      out.push('  <div style="color:#f8fafc;font-size:11.5px;margin-bottom:4px;">' + escapeHtml(risk.risk_desc || '气象高危预警生效中') + '</div>');
      if (blocked.length > 0) {
        var b0 = blocked[0];
        out.push('  <div style="color:#fde68a;font-size:11px;">受阻干线：' + escapeHtml(b0.route_name) + (blocked.length > 1 ? (' 等 ' + blocked.length + ' 条') : '') + '</div>');
        if (b0.capacity_impact) {
          out.push('  <div style="color:#fecaca;font-size:11px;">影响运力：' + escapeHtml(b0.capacity_impact) + '</div>');
        }
        if (b0.alternative_advice) {
          out.push('  <div style="color:#6ee7b7;font-size:11px;">替代建议：' + escapeHtml(b0.alternative_advice) + '</div>');
        }
      }
      out.push('</div>');
    } else {
      out.push('<div style="color:' + p.tooltipMuted + ';font-size:11px;margin-top:5px;">气象状态：常态畅通</div>');
    }

    if (state.level === 'national' || state.level === 'province') {
      out.push('<div style="color:#7dd3fc;font-size:10.5px;margin-top:6px;opacity:.9;">点击下钻查看' + (regionIsSea ? '子海区与港口航线' : '精细区划与路网') + ' →</div>');
    } else {
      out.push('<div style="color:#7dd3fc;font-size:10.5px;margin-top:6px;opacity:.9;">点击查看左侧区域详情卡片</div>');
    }
    out.push('</div>');
    return out.join('');
  }

  function buildEchartsOption(mapName) {
    var p = getPalette(state.theme);
    var apiData = state.mapData || {};
    var routes = Array.isArray(apiData.routes) ? apiData.routes : [];
    var warehouses = Array.isArray(apiData.warehouses) ? apiData.warehouses : [];
    var vehicles = Array.isArray(apiData.vehicles) ? apiData.vehicles : [];
    var features = (state.currentGeo && Array.isArray(state.currentGeo.features)) ? state.currentGeo.features : [];

    var activeRisks = getActiveRisks();
    var showRiskOverlay = state.layers.weather && (state.weatherMode || activeRisks.length > 0);
    var activeRiskMap = {};
    for (var r = 0; r < activeRisks.length; r++) {
      activeRiskMap[activeRisks[r].region_name] = activeRisks[r];
    }

    var regions = [];
    var mapSeriesData = [];

    for (var i = 0; i < features.length; i++) {
      var props = (features[i] && features[i].properties) || {};
      var fName = props.name;
      if (!fName) continue;

      var isSea = state.level === 'sea' || props.regionType === 'SEA' || isSeaName(fName);
      var hasRisk = showRiskOverlay && !!activeRiskMap[fName];

      var areaColor = isSea ? p.seaFill : p.landFill;
      var hoverColor = isSea ? p.seaHover : p.landHover;
      var borderColor = isSea ? p.seaBorder : p.landBorder;
      var borderWidth = isSea ? 1.0 : 0.85;
      var borderType = isSea ? [4, 4] : 'solid';

      if (hasRisk) {
        areaColor = p.riskFill;
        hoverColor = p.riskHover;
        borderColor = p.riskBorder;
        borderWidth = 1.6;
        borderType = 'solid';
      }

      regions.push({
        name: fName,
        itemStyle: {
          areaColor: areaColor,
          borderColor: borderColor,
          borderWidth: borderWidth,
          borderType: borderType
        },
        label: {
          show: isSea || state.level !== 'national',
          color: hasRisk ? (p.isNight ? '#fecaca' : '#b91c1c') : (isSea ? p.seaLabel : p.landLabel),
          fontSize: isSea ? 11 : (state.level === 'city' ? 11 : 10.5),
          fontWeight: (isSea || hasRisk) ? 600 : 400
        },
        emphasis: {
          itemStyle: {
            areaColor: hoverColor,
            borderColor: hasRisk ? '#dc2626' : (isSea ? p.routeSea : p.routeRail),
            borderWidth: hasRisk ? 2.0 : 1.4
          },
          label: {
            show: true,
            color: hasRisk ? '#dc2626' : (p.isNight ? '#ffffff' : '#0f172a'),
            fontWeight: 600
          }
        }
      });

      mapSeriesData.push({
        name: fName,
        value: hasRisk ? 100 : (isSea ? 20 : 0)
      });
    }

    var seaLines = [];
    var railBaseLines = [];
    var railTieLines = [];
    var roadLines = [];
    var transferLines = [];
    var blockedLines = [];
    var warnBucket = {};
    var activeRailCoords = [];

    var effectiveRoutes = getActiveRouteList();
    var forceShowMatched = !!(state.filter.focusedRoute || state.filter.keyword || state.filter.preset === 'my_wh');

    for (var k = 0; k < effectiveRoutes.length; k++) {
      var rt = effectiveRoutes[k];
      if (!rt) continue;
      var normMode = normalizeMode(rt.mode);
      var isTransfer = !!rt.is_transfer_order;
      var segList = (Array.isArray(rt.segments) && rt.segments.length > 0)
        ? rt.segments
        : [{
            segment_index: 0,
            status: String(rt.status || '').toUpperCase() === 'BLOCKED' ? 'BLOCKED' : 'NORMAL',
            path_coords: parseCoords(rt.path_coords),
            from_label: '',
            to_label: '',
            affected_regions: normalizeArray(rt.affected_regions),
            risk_source: rt.risk_source,
            route_risk_notice: rt.blocked_segment_summary || ''
          }];

      for (var si = 0; si < segList.length; si++) {
        var seg = segList[si];
        var rawSegCoords = parseCoords(seg.path_coords);
        if (rawSegCoords.length < 2) continue;

        var segCoords = normMode === 'SEA' ? smoothSeaCoords(rawSegCoords, 0.18) : rawSegCoords;
        var segBlocked = String(seg.status || '').toUpperCase() === 'BLOCKED';

        if (segBlocked) {
          // 仅将受灾区段标红，未受灾段保持正常；受阻段在 blocked 开关开启或搜索聚焦时显示
          if (state.layers.blocked || forceShowMatched) {
            blockedLines.push({
              name: rt.route_name || ('受阻区段 #' + rt.id),
              coords: segCoords,
              route: rt,
              segment: seg,
              lineStyle: {
                color: p.routeBlocked,
                width: isTransfer ? 3.0 : 2.6,
                type: normMode === 'SEA' ? [6, 4] : 'solid',
                opacity: 0.96,
                shadowBlur: 0
              }
            });

            var aff = normalizeArray(seg.affected_regions && seg.affected_regions.length ? seg.affected_regions : rt.affected_regions);
            var anchorName = aff[0] || rt.route_name;
            var anchorCoord = null;
            for (var a = 0; a < aff.length; a++) {
              if (REGION_ANCHOR_COORDS[aff[a]]) {
                anchorName = aff[a];
                anchorCoord = REGION_ANCHOR_COORDS[aff[a]];
                break;
              }
            }
            if (!anchorCoord) {
              anchorCoord = segCoords[Math.floor(segCoords.length / 2)];
            }
            if (!warnBucket[anchorName]) {
              warnBucket[anchorName] = {
                name: anchorName,
                regionName: anchorName,
                value: [anchorCoord[0], anchorCoord[1], 1],
                routes: []
              };
            }
            var existsInBucket = false;
            for (var eb = 0; eb < warnBucket[anchorName].routes.length; eb++) {
              if (warnBucket[anchorName].routes[eb].id === rt.id) { existsInBucket = true; break; }
            }
            if (!existsInBucket) warnBucket[anchorName].routes.push(rt);
          }
          continue;
        }

        // 未受灾正常区段渲染
        if (isTransfer) {
          if (state.layers.transfer || forceShowMatched) {
            var isTransit = rt.order_status === '运输中';
            transferLines.push({
              name: rt.route_name,
              coords: segCoords,
              route: rt,
              segment: seg,
              lineStyle: {
                color: isTransit ? p.routeTransfer : p.routeTransferPending,
                width: isTransit ? 2.6 : 2.0,
                type: isTransit ? 'solid' : [6, 4],
                opacity: 0.94,
                shadowBlur: 0
              }
            });
          }
          continue;
        }

        if (normMode === 'SEA') {
          if (state.layers.sea || forceShowMatched) {
            seaLines.push({
              name: rt.route_name || ('散粮海运航线 #' + rt.id),
              coords: segCoords,
              route: rt,
              segment: seg,
              lineStyle: {
                color: p.routeSea,
                width: 1.8,
                type: [5, 4],
                opacity: 0.9,
                shadowBlur: 0
              }
            });
          }
        } else if (normMode === 'ROAD') {
          if (state.layers.road || forceShowMatched) {
            roadLines.push({
              name: rt.route_name || ('高级国道干线 #' + rt.id),
              coords: segCoords,
              route: rt,
              segment: seg,
              lineStyle: {
                color: p.routeRoad,
                width: 1.6,
                type: 'solid',
                opacity: 0.88,
                shadowBlur: 0
              }
            });
          }
        } else if (state.layers.rail || forceShowMatched) {
          railBaseLines.push({
            name: rt.route_name || ('货运铁路干线 #' + rt.id),
            coords: segCoords,
            route: rt,
            segment: seg,
            lineStyle: {
              color: p.routeRail,
              width: 3.0,
              type: 'solid',
              opacity: 0.94,
              shadowBlur: 0
            }
          });
          railTieLines.push({
            name: rt.route_name || ('货运铁路干线 #' + rt.id),
            coords: segCoords,
            route: rt,
            segment: seg,
            lineStyle: {
              color: p.routeRailTie,
              width: 1.5,
              type: [6, 6],
              opacity: 0.96,
              shadowBlur: 0
            }
          });
          for (var cIdx = 0; cIdx < rawSegCoords.length; cIdx++) {
            activeRailCoords.push(rawSegCoords[cIdx]);
          }
        }
      }
    }

    // 匹配在可见铁路上的主要铁路枢纽站点圆点与城市标签
    var railHubPoints = [];
    if ((state.layers.rail || forceShowMatched) && railBaseLines.length > 0) {
      var allRailRef = activeRailCoords.slice();
      for (var h = 0; h < RAIL_HUB_NODES.length; h++) {
        var hub = RAIL_HUB_NODES[h];
        var matched = false;
        for (var rc = 0; rc < allRailRef.length; rc++) {
          if (Math.abs(allRailRef[rc][0] - hub.coord[0]) < 0.65 && Math.abs(allRailRef[rc][1] - hub.coord[1]) < 0.65) {
            matched = true;
            break;
          }
        }
        if (matched) {
          railHubPoints.push({
            name: hub.name,
            value: [hub.coord[0], hub.coord[1], 1]
          });
        }
      }
    }

    var warnMarkers = [];
    Object.keys(warnBucket).forEach(function (wk) {
      warnMarkers.push(warnBucket[wk]);
    });

    var whPoints = [];
    var whCoordSet = {};
    for (var w = 0; w < warehouses.length; w++) {
      var wh = warehouses[w];
      if (!wh) continue;
      var wLng = Number(wh.lng);
      var wLat = Number(wh.lat);
      // 过滤越出中国陆海边界的异常测试经纬度
      if (!isFinite(wLng) || !isFinite(wLat) || wLng < 72 || wLng > 136 || wLat < 14 || wLat > 54) continue;
      whCoordSet[wLng.toFixed(2) + ',' + wLat.toFixed(2)] = true;
      var hasAlert = (Number(wh.pending_alerts) || 0) > 0;
      var isPort = String(wh.name || '').indexOf('港') !== -1 || String(wh.type || '').indexOf('港') !== -1;
      whPoints.push({
        name: wh.name,
        value: [wLng, wLat, Number(wh.total_stock) || 0],
        warehouse: wh,
        symbolSize: isPort ? 10 : 8.5,
        itemStyle: {
          color: hasAlert ? p.warehouseWarnColor : (isPort ? p.warehousePortColor : p.warehouseColor),
          borderColor: p.isNight ? '#0a0e1a' : '#ffffff',
          borderWidth: 1.6
        }
      });
    }

    var portPoints = [];
    if (state.level === 'sea' && Array.isArray(state.seaPorts)) {
      for (var sp = 0; sp < state.seaPorts.length; sp++) {
        var port = state.seaPorts[sp];
        if (!port || !Array.isArray(port.coord) || port.coord.length < 2) continue;
        var pLng = Number(port.coord[0]);
        var pLat = Number(port.coord[1]);
        if (!isFinite(pLng) || !isFinite(pLat)) continue;
        if (whCoordSet[pLng.toFixed(2) + ',' + pLat.toFixed(2)]) continue;
        portPoints.push({
          name: port.name,
          value: [pLng, pLat, 1],
          sea: port.sea,
          subSea: port.sub_sea,
          symbolSize: 8.5,
          itemStyle: {
            color: p.routeSea,
            borderColor: '#ffffff',
            borderWidth: 1.4
          }
        });
      }
    }

    var vehiclePoints = [];
    for (var v = 0; v < vehicles.length; v++) {
      var veh = vehicles[v];
      if (!veh) continue;
      var vLng = Number(veh.lng);
      var vLat = Number(veh.lat);
      if (!isFinite(vLng) || !isFinite(vLat) || vLng < 72 || vLng > 136 || vLat < 14 || vLat > 54) continue;
      vehiclePoints.push({
        name: veh.plate_number || ('车辆#' + veh.id),
        value: [vLng, vLat, 1],
        vehicle: veh
      });
    }

    return {
      backgroundColor: 'transparent',
      animationDuration: 420,
      animationDurationUpdate: 460,
      animationEasingUpdate: 'cubicOut',
      tooltip: {
        trigger: 'item',
        confine: true,
        backgroundColor: p.tooltipBg,
        borderColor: p.tooltipBorder,
        borderWidth: 1,
        padding: [11, 13],
        textStyle: {
          color: p.tooltipText,
          fontSize: 12
        },
        extraCssText: 'border-radius:12px;box-shadow:0 16px 42px rgba(0,0,0,.35);backdrop-filter:blur(12px);',
        formatter: buildTooltipHtml
      },
      geo: {
        map: mapName,
        roam: true,
        zoom: state.level === 'national' ? 1.06 : 1.04,
        layoutCenter: ['50%', '50.5%'],
        layoutSize: state.level === 'national' ? '85%' : '78%',
        scaleLimit: { min: 0.65, max: 12 },
        selectedMode: false,
        itemStyle: {
          areaColor: p.landFill,
          borderColor: p.landBorder,
          borderWidth: 0.85
        },
        emphasis: {
          itemStyle: {
            areaColor: p.landHover
          },
          label: {
            show: true,
            color: p.isNight ? '#ffffff' : '#0f172a'
          }
        },
        regions: regions
      },
      series: [
        {
          name: 'region_layer',
          type: 'map',
          geoIndex: 0,
          selectedMode: false,
          zlevel: 0,
          z: 1,
          data: mapSeriesData
        },
        {
          name: 'sea_routes',
          type: 'lines',
          coordinateSystem: 'geo',
          polyline: true,
          zlevel: 0,
          z: 3,
          silent: false,
          emphasis: {
            lineStyle: { width: 2.6, opacity: 1 }
          },
          data: seaLines
        },
        {
          name: 'rail_base',
          type: 'lines',
          coordinateSystem: 'geo',
          polyline: true,
          zlevel: 0,
          z: 3,
          emphasis: {
            lineStyle: { width: 3.8, opacity: 1 }
          },
          data: railBaseLines
        },
        {
          name: 'rail_ties',
          type: 'lines',
          coordinateSystem: 'geo',
          polyline: true,
          zlevel: 0,
          z: 4,
          emphasis: {
            lineStyle: { width: 2.0, opacity: 1 }
          },
          data: railTieLines
        },
        {
          name: 'road_routes',
          type: 'lines',
          coordinateSystem: 'geo',
          polyline: true,
          zlevel: 0,
          z: 4,
          emphasis: {
            lineStyle: { width: 2.4, opacity: 1 }
          },
          data: roadLines
        },
        {
          name: 'transfer_routes',
          type: 'lines',
          coordinateSystem: 'geo',
          polyline: true,
          zlevel: 1,
          z: 6,
          effect: {
            show: transferLines.length > 0,
            period: 4.4,
            trailLength: 0,
            symbol: 'arrow',
            symbolSize: 5.5,
            color: p.routeTransfer
          },
          emphasis: {
            lineStyle: { width: 3.4, opacity: 1 }
          },
          data: transferLines
        },
        {
          name: 'rail_hubs',
          type: 'scatter',
          coordinateSystem: 'geo',
          zlevel: 0,
          z: 5,
          symbol: 'circle',
          symbolSize: 5,
          itemStyle: {
            color: p.isNight ? '#0f172a' : '#ffffff',
            borderColor: p.routeRail,
            borderWidth: 1.5
          },
          label: {
            show: state.level === 'national' || state.level === 'province',
            position: 'right',
            distance: 4,
            formatter: '{b}',
            color: p.isNight ? 'rgba(226,232,240,0.82)' : 'rgba(51,65,85,0.88)',
            fontSize: 9.5,
            fontWeight: 500,
            backgroundColor: p.isNight ? 'rgba(10,14,26,0.55)' : 'rgba(255,255,255,0.72)',
            padding: [1, 3],
            borderRadius: 3
          },
          data: railHubPoints
        },
        {
          name: 'warehouses',
          type: 'scatter',
          coordinateSystem: 'geo',
          zlevel: 0,
          z: 6,
          label: {
            show: state.level !== 'national',
            position: 'right',
            distance: 6,
            formatter: function (pr) {
              var nm = pr.name || '';
              return nm.length > 10 ? nm.slice(0, 10) + '…' : nm;
            },
            color: p.isNight ? '#e2e8f0' : '#0f172a',
            fontSize: 10.5,
            backgroundColor: p.isNight ? 'rgba(10,14,26,.72)' : 'rgba(255,255,255,.82)',
            padding: [2, 5],
            borderRadius: 4
          },
          data: whPoints
        },
        {
          name: 'sea_ports',
          type: 'scatter',
          coordinateSystem: 'geo',
          zlevel: 0,
          z: 6,
          symbol: 'diamond',
          label: {
            show: state.level === 'sea',
            position: 'right',
            distance: 5,
            formatter: '{b}',
            color: p.seaLabel,
            fontSize: 10.5,
            backgroundColor: p.isNight ? 'rgba(10,14,26,.72)' : 'rgba(255,255,255,.82)',
            padding: [2, 5],
            borderRadius: 4
          },
          data: portPoints
        },
        {
          name: 'blocked_routes',
          type: 'lines',
          coordinateSystem: 'geo',
          polyline: true,
          zlevel: 1,
          z: 7,
          effect: {
            show: blockedLines.length > 0,
            period: 3.6,
            trailLength: 0,
            symbol: 'arrow',
            symbolSize: 5.5,
            color: '#dc2626'
          },
          emphasis: {
            lineStyle: { width: 3.4, color: '#ef4444', shadowBlur: 0 }
          },
          data: blockedLines
        },
        {
          name: 'blocked_warn_markers',
          type: 'effectScatter',
          coordinateSystem: 'geo',
          zlevel: 1,
          z: 8,
          showEffectOn: 'render',
          rippleEffect: {
            brushType: 'stroke',
            scale: 3.0,
            period: 2.8
          },
          symbol: 'circle',
          symbolSize: 12,
          itemStyle: {
            color: '#dc2626',
            borderColor: '#ffffff',
            borderWidth: 1.6
          },
          label: {
            show: true,
            position: 'inside',
            formatter: '!',
            color: '#ffffff',
            fontSize: 10,
            fontWeight: 700
          },
          data: warnMarkers
        }
      ]
    };
  }

  // =========================================================================
  // 高德 JS API 2.0 省/市级掩膜路网引擎（一级全国/海域继续由 ECharts 渲染）
  // =========================================================================
  function resolveAmapKey() {
    var k = String(global.GS_AMAP_KEY || '').trim();
    if (!k || k.indexOf('[你的') !== -1 || k.indexOf('YOUR_') !== -1 || k.indexOf('PLACEHOLDER') !== -1) {
      return '';
    }
    return k;
  }

  function resolveAmapSecurityCode() {
    var sec = String(global.GS_AMAP_SECURITY_CODE || '').trim();
    if (!sec || sec.indexOf('[你的') !== -1 || sec.indexOf('YOUR_') !== -1) return '';
    return sec;
  }

  function loadAmapSdk() {
    if (global.AMap && typeof global.AMap.Map === 'function') {
      return Promise.resolve(global.AMap);
    }
    var key = resolveAmapKey();
    if (!key) {
      return Promise.reject(new Error('AMAP_KEY_MISSING'));
    }
    if (amapScriptPromise) return amapScriptPromise;

    amapScriptPromise = new Promise(function (resolve, reject) {
      var sec = resolveAmapSecurityCode();
      if (sec) {
        global._AMapSecurityConfig = { securityJsCode: sec };
      }
      var script = document.createElement('script');
      script.type = 'text/javascript';
      script.async = true;
      script.src = 'https://webapi.amap.com/maps?v=2.0&key=' + encodeURIComponent(key) + '&plugin=AMap.DistrictSearch';
      var timer = setTimeout(function () {
        amapScriptPromise = null;
        reject(new Error('AMAP_LOAD_TIMEOUT'));
      }, 7000);
      script.onload = function () {
        clearTimeout(timer);
        if (global.AMap && typeof global.AMap.Map === 'function') {
          resolve(global.AMap);
        } else {
          amapScriptPromise = null;
          reject(new Error('AMAP_GLOBAL_MISSING'));
        }
      };
      script.onerror = function () {
        clearTimeout(timer);
        amapScriptPromise = null;
        reject(new Error('AMAP_LOAD_ERROR'));
      };
      document.head.appendChild(script);
    });
    return amapScriptPromise;
  }

  function showAmapTip(html, ev) {
    if (!amapTipEl || !html) return;
    amapTipEl.innerHTML = html;
    amapTipEl.style.display = 'block';
    positionAmapTip(ev);
  }

  function flushAmapTipPos() {
    amapTipRaf = 0;
    var ev = amapTipPendingEv;
    amapTipPendingEv = null;
    if (!amapTipEl || amapTipEl.style.display === 'none' || !ev) return;
    var orig = ev.originEvent || ev.originalEvent || ev;
    var cx = (orig && typeof orig.clientX === 'number') ? orig.clientX : (global.innerWidth / 2);
    var cy = (orig && typeof orig.clientY === 'number') ? orig.clientY : (global.innerHeight / 2);
    var pad = 14;
    var w = amapTipEl.offsetWidth || 250;
    var h = amapTipEl.offsetHeight || 105;
    var left = cx + 16;
    var top = cy + 16;
    if (left + w > global.innerWidth - pad) left = cx - w - 16;
    if (top + h > global.innerHeight - pad) top = cy - h - 16;
    amapTipEl.style.transform = 'translate3d(' + Math.max(pad, Math.round(left)) + 'px,' + Math.max(pad, Math.round(top)) + 'px,0)';
  }

  function positionAmapTip(ev) {
    if (!amapTipEl || amapTipEl.style.display === 'none') return;
    amapTipPendingEv = ev;
    if (!amapTipRaf) {
      amapTipRaf = global.requestAnimationFrame ? global.requestAnimationFrame(flushAmapTipPos) : (flushAmapTipPos(), 0);
    }
  }

  function hideAmapTip() {
    if (amapTipRaf && global.cancelAnimationFrame) {
      global.cancelAnimationFrame(amapTipRaf);
      amapTipRaf = 0;
    }
    amapTipPendingEv = null;
    if (amapTipEl) amapTipEl.style.display = 'none';
  }

  function extractRingsFromFeature(feat) {
    var rings = [];
    if (!feat || !feat.geometry) return rings;
    var g = feat.geometry;
    if (g.type === 'Polygon' && Array.isArray(g.coordinates) && g.coordinates[0]) {
      rings.push(g.coordinates[0]);
    } else if (g.type === 'MultiPolygon' && Array.isArray(g.coordinates)) {
      for (var i = 0; i < g.coordinates.length; i++) {
        if (g.coordinates[i] && g.coordinates[i][0]) {
          rings.push(g.coordinates[i][0]);
        }
      }
    }
    return rings;
  }

  function computeBboxWgs(geoJson) {
    var minLng = 999, maxLng = -999, minLat = 999, maxLat = -999;
    var features = (geoJson && Array.isArray(geoJson.features)) ? geoJson.features : [];
    for (var i = 0; i < features.length; i++) {
      var rings = extractRingsFromFeature(features[i]);
      for (var r = 0; r < rings.length; r++) {
        var ring = rings[r];
        for (var j = 0; j < ring.length; j++) {
          var lng = Number(ring[j][0]);
          var lat = Number(ring[j][1]);
          if (lng < minLng) minLng = lng;
          if (lng > maxLng) maxLng = lng;
          if (lat < minLat) minLat = lat;
          if (lat > maxLat) maxLat = lat;
        }
      }
    }
    if (minLng > maxLng) return { minLng: 110, maxLng: 117, minLat: 31, maxLat: 37 };
    return { minLng: minLng, maxLng: maxLng, minLat: minLat, maxLat: maxLat };
  }

  function pointInRing(pt, ring) {
    var x = pt[0], y = pt[1], inside = false;
    for (var i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      var xi = ring[i][0], yi = ring[i][1];
      var xj = ring[j][0], yj = ring[j][1];
      var intersect = ((yi > y) !== (yj > y)) && (x < ((xj - xi) * (y - yi)) / (yj - yi + 1e-12) + xi);
      if (intersect) inside = !inside;
    }
    return inside;
  }

  function getOuterRingsGcjForRegion(level, region, geoJson) {
    // 返回区域纯净外轮廓环（DataV 与 china_with_sea.json 本身均为 GCJ-02，直接原样使用，零二次偏移）
    var rawRings = [];
    if (level === 'province' && chinaGeoCache && Array.isArray(chinaGeoCache.features)) {
      for (var i = 0; i < chinaGeoCache.features.length; i++) {
        var f = chinaGeoCache.features[i];
        if (f && f.properties && f.properties.name === region) {
          rawRings = extractRingsFromFeature(f);
          break;
        }
      }
    }
    // 市级优先从已缓存的省级 GeoJSON 提取该市单一真实外环，避免把内部区县界全描成粗外框
    if (level === 'city' && !rawRings.length) {
      var provKeys = Object.keys(provinceGeoCache);
      for (var pk = 0; pk < provKeys.length; pk++) {
        var pGeo = provinceGeoCache[provKeys[pk]];
        var pFeats = (pGeo && Array.isArray(pGeo.features)) ? pGeo.features : [];
        for (var pf = 0; pf < pFeats.length; pf++) {
          if (pFeats[pf] && pFeats[pf].properties && pFeats[pf].properties.name === region) {
            rawRings = extractRingsFromFeature(pFeats[pf]);
            break;
          }
        }
        if (rawRings.length) break;
      }
    }
    // 兜底：若直接跳转市级未缓存省界，则取当前 GeoJSON 全部子区环并集
    if (!rawRings.length && geoJson && Array.isArray(geoJson.features)) {
      for (var k = 0; k < geoJson.features.length; k++) {
        var subRings = extractRingsFromFeature(geoJson.features[k]);
        for (var s = 0; s < subRings.length; s++) {
          rawRings.push(subRings[s]);
        }
      }
    }
    var out = [];
    for (var m = 0; m < rawRings.length; m++) {
      var ring = rawRings[m];
      if (Array.isArray(ring) && ring.length >= 3) {
        out.push(ring);
      }
    }
    return out;
  }

  function getMaskRingsForRegion(level, region, geoJson) {
    // 转为高德 mask 要求的 [[[lng,lat], ...]] 三维 GCJ-02 结构（不再重复偏移）
    var rings = getOuterRingsGcjForRegion(level, region, geoJson);
    var mask = [];
    for (var m = 0; m < rings.length; m++) {
      mask.push([rings[m]]);
    }
    return mask;
  }

  function clipPolylineToRings(coords, rawRings) {
    // 严格按省/市边界多边形裁剪折线，与边界求交插值，杜绝线路拖出高德掩膜外的纯白背景
    if (!Array.isArray(coords) || coords.length < 2 || !Array.isArray(rawRings) || !rawRings.length) {
      return coords || [];
    }
    function isInsideAny(pt) {
      for (var r = 0; r < rawRings.length; r++) {
        if (pointInRing(pt, rawRings[r])) return true;
      }
      return false;
    }
    function findBoundaryPt(inPt, outPt) {
      var lo = 0, hi = 1;
      for (var iter = 0; iter < 12; iter++) {
        var mid = (lo + hi) / 2;
        var mp = [inPt[0] + (outPt[0] - inPt[0]) * mid, inPt[1] + (outPt[1] - inPt[1]) * mid];
        if (isInsideAny(mp)) lo = mid;
        else hi = mid;
      }
      return [
        Number((inPt[0] + (outPt[0] - inPt[0]) * lo).toFixed(6)),
        Number((inPt[1] + (outPt[1] - inPt[1]) * lo).toFixed(6))
      ];
    }

    var clipped = [];
    var prevInside = isInsideAny(coords[0]);
    if (prevInside) clipped.push(coords[0]);

    for (var i = 1; i < coords.length; i++) {
      var prev = coords[i - 1];
      var cur = coords[i];
      var curInside = isInsideAny(cur);
      if (prevInside && curInside) {
        clipped.push(cur);
      } else if (prevInside && !curInside) {
        clipped.push(findBoundaryPt(prev, cur));
      } else if (!prevInside && curInside) {
        clipped.push(findBoundaryPt(cur, prev));
        clipped.push(cur);
      }
      prevInside = curInside;
    }
    return clipped.length >= 2 ? clipped : [];
  }

  function clipCoordsToBbox(coords, bbox, padDeg) {
    if (!Array.isArray(coords) || coords.length < 2) return [];
    var pad = typeof padDeg === 'number' ? padDeg : 0.75;
    var minLng = bbox.minLng - pad;
    var maxLng = bbox.maxLng + pad;
    var minLat = bbox.minLat - pad;
    var maxLat = bbox.maxLat + pad;
    var firstIdx = -1;
    var lastIdx = -1;
    for (var i = 0; i < coords.length; i++) {
      var lng = coords[i][0];
      var lat = coords[i][1];
      if (lng >= minLng && lng <= maxLng && lat >= minLat && lat <= maxLat) {
        if (firstIdx === -1) firstIdx = i;
        lastIdx = i;
      }
    }
    if (firstIdx === -1) return coords;
    var s = Math.max(0, firstIdx - 1);
    var e = Math.min(coords.length - 1, lastIdx + 1);
    return coords.slice(s, e + 1);
  }

  function splitAffectedSegment(coords, route, activeRiskFeatures) {
    // 仅将穿行受灾区段（如郑州-许昌段/荥阳-中牟-开封段）标红，前后正常段保持原铁轨/公路样式
    if (!Array.isArray(coords) || coords.length < 2) {
      return { normalSegs: [], blockedSeg: [] };
    }
    var hitFlags = [];
    var affNames = normalizeArray(route.affected_regions);
    var anchorCoords = [];
    for (var a = 0; a < affNames.length; a++) {
      if (REGION_ANCHOR_COORDS[affNames[a]]) {
        anchorCoords.push(REGION_ANCHOR_COORDS[affNames[a]]);
      }
    }

    for (var i = 0; i < coords.length; i++) {
      var pt = coords[i];
      var hit = false;
      // 优先用具体受灾市/县多边形精确命中
      for (var f = 0; f < activeRiskFeatures.length; f++) {
        var rings = extractRingsFromFeature(activeRiskFeatures[f]);
        for (var r = 0; r < rings.length; r++) {
          if (pointInRing(pt, rings[r])) {
            hit = true;
            break;
          }
        }
        if (hit) break;
      }
      // 兜底：距受灾核心锚点 0.65° 范围内视为受灾区段
      if (!hit && anchorCoords.length > 0) {
        for (var ac = 0; ac < anchorCoords.length; ac++) {
          if (Math.hypot(pt[0] - anchorCoords[ac][0], pt[1] - anchorCoords[ac][1]) <= 0.65) {
            hit = true;
            break;
          }
        }
      }
      hitFlags.push(hit);
    }

    var firstHit = -1;
    var lastHit = -1;
    for (var h = 0; h < hitFlags.length; h++) {
      if (hitFlags[h]) {
        if (firstHit === -1) firstHit = h;
        lastHit = h;
      }
    }

    // 若整段都在受灾区内（例如市级下钻或未精确命中），退化为中段或全段受阻
    if (firstHit === -1) {
      if (coords.length <= 3) {
        return { normalSegs: [], blockedSeg: coords };
      }
      var mid = Math.floor(coords.length / 2);
      firstHit = Math.max(0, mid - 1);
      lastHit = Math.min(coords.length - 1, mid + 1);
    } else {
      // 向受灾点相邻一站平滑延展，清晰体现“郑州-许昌”等受阻区间
      if (firstHit === lastHit) {
        lastHit = Math.min(coords.length - 1, lastHit + 1);
        if (firstHit === lastHit && firstHit > 0) firstHit -= 1;
      } else {
        lastHit = Math.min(coords.length - 1, lastHit + 1);
      }
    }

    var blockedSeg = coords.slice(firstHit, lastHit + 1);
    var normalSegs = [];
    if (firstHit >= 1) normalSegs.push(coords.slice(0, firstHit + 1));
    if (lastHit < coords.length - 1) normalSegs.push(coords.slice(lastHit));
    return { normalSegs: normalSegs, blockedSeg: blockedSeg };
  }

  function clearAmapOverlays() {
    hideAmapTip();
    if (amapMap && amapOverlays.length) {
      try { amapMap.remove(amapOverlays); } catch (e) {}
    }
    amapOverlays = [];
  }

  function destroyAmapInstance() {
    clearAmapOverlays();
    if (amapMap) {
      try { amapMap.destroy(); } catch (e) {}
      amapMap = null;
    }
  }

  function renderAmapDrillView(level, region, geoJson) {
    var myToken = ++amapRenderToken;
    var AMap = global.AMap;
    if (!AMap || !amapEl) return;

    var p = getPalette(state.theme);
    var bbox = computeBboxWgs(geoJson);
    var centerGcj = [(bbox.minLng + bbox.maxLng) / 2, (bbox.minLat + bbox.maxLat) / 2];
    var mask = getMaskRingsForRegion(level, region, geoJson);
    var mapStyle = p.isNight ? 'amap://styles/darkblue' : 'amap://styles/whitesmoke';

    // 单实例复用高德 WebGL 地图，通过 setMask 无缝切换省/市掩膜，避免销毁重建卡顿
    if (!amapMap) {
      amapMap = new AMap.Map(amapEl, {
        mask: mask.length ? mask : undefined,
        center: centerGcj,
        zoom: level === 'city' ? 9 : 7,
        zooms: [5, 15],
        viewMode: '2D',
        mapStyle: mapStyle,
        features: ['bg', 'road', 'point'],
        showLabel: true,
        dragEnable: true,
        zoomEnable: true,
        animateEnable: true
      });
      amapMap.on('movestart', hideAmapTip);
      amapMap.on('zoomstart', hideAmapTip);
    } else {
      clearAmapOverlays();
      try {
        amapMap.setMapStyle(mapStyle);
        if (mask.length && typeof amapMap.setMask === 'function') {
          amapMap.setMask(mask);
        } else {
          // 某些旧内核不支持 setMask 时回退重建
          destroyAmapInstance();
          amapMap = new AMap.Map(amapEl, {
            mask: mask.length ? mask : undefined,
            center: centerGcj,
            zoom: level === 'city' ? 9 : 7,
            zooms: [5, 15],
            viewMode: '2D',
            mapStyle: mapStyle,
            features: ['bg', 'road', 'point'],
            showLabel: true,
            dragEnable: true,
            zoomEnable: true
          });
          amapMap.on('movestart', hideAmapTip);
          amapMap.on('zoomstart', hideAmapTip);
        }
      } catch (e) {
        destroyAmapInstance();
        amapMap = new AMap.Map(amapEl, {
          mask: mask.length ? mask : undefined,
          center: centerGcj,
          zoom: level === 'city' ? 9 : 7,
          zooms: [5, 15],
          viewMode: '2D',
          mapStyle: mapStyle,
          features: ['bg', 'road', 'point'],
          showLabel: true,
          dragEnable: true,
          zoomEnable: true
        });
        amapMap.on('movestart', hideAmapTip);
        amapMap.on('zoomstart', hideAmapTip);
      }
    }

    // 若本地无 mask，异步兜底用 AMap.DistrictSearch 获取真实边界掩膜
    if (!mask.length && AMap.DistrictSearch) {
      try {
        var ds = new AMap.DistrictSearch({ extensions: 'all', subdistrict: 0 });
        ds.search(region, function (st, res) {
          if (myToken !== amapRenderToken || !amapMap) return;
          if (st === 'complete' && res && res.districtList && res.districtList[0] && res.districtList[0].boundaries) {
            var bList = res.districtList[0].boundaries;
            var dsMask = bList.map(function (b) { return [b]; });
            try { amapMap.setMask(dsMask); } catch (e) {}
          }
        });
      } catch (e) {}
    }

    drawAmapOverlays(level, region, geoJson, bbox, myToken);

    try {
      var bounds = new AMap.Bounds([bbox.minLng, bbox.minLat], [bbox.maxLng, bbox.maxLat]);
      amapMap.setBounds(bounds, true, [84, 56, 84, 326]);
    } catch (e) {}
  }

  function drawAmapOverlays(level, region, geoJson, bbox, myToken) {
    if (!amapMap || !global.AMap) return;
    var AMap = global.AMap;
    var p = getPalette(state.theme);
    var apiData = state.mapData || {};
    var routes = Array.isArray(apiData.routes) ? apiData.routes : [];
    var warehouses = Array.isArray(apiData.warehouses) ? apiData.warehouses : [];
    var vehicles = Array.isArray(apiData.vehicles) ? apiData.vehicles : [];
    var features = (geoJson && Array.isArray(geoJson.features)) ? geoJson.features : [];

    clearAmapOverlays();

    var activeRisks = getActiveRisks();
    var showRiskOverlay = state.layers.weather && (state.weatherMode || activeRisks.length > 0);
    var activeRiskMap = {};
    for (var r = 0; r < activeRisks.length; r++) {
      activeRiskMap[activeRisks[r].region_name] = activeRisks[r];
    }

    // 1. 省内各市 / 市内各区县浅色真实行政边界多边形（GCJ-02 原样绘制，受灾区标极浅红，点击市级可继续下钻）
    var isDirectMuni = DIRECT_MUNICIPALITIES.indexOf(region) !== -1;
    var activeRiskFeatures = [];
    for (var i = 0; i < features.length; i++) {
      var feat = features[i];
      var fName = feat && feat.properties ? feat.properties.name : '';
      if (!fName) continue;
      var hasRisk = showRiskOverlay && !!activeRiskMap[fName];
      if (activeRiskMap[fName]) activeRiskFeatures.push(feat);

      var rings = extractRingsFromFeature(feat);
      for (var ri = 0; ri < rings.length; ri++) {
        var gcjPath = rings[ri];
        if (!Array.isArray(gcjPath) || gcjPath.length < 3) continue;
        (function (subName, subHasRisk) {
          var canDrillDown = (level === 'province' && !isDirectMuni);
          var poly = new AMap.Polygon({
            path: gcjPath,
            fillColor: subHasRisk ? '#ef4444' : (p.isNight ? '#38bdf8' : '#2d5b63'),
            fillOpacity: subHasRisk ? 0.15 : 0.02,
            strokeColor: subHasRisk ? '#dc2626' : (p.isNight ? 'rgba(100,200,255,0.45)' : 'rgba(45,91,99,0.42)'),
            strokeWeight: subHasRisk ? 1.8 : 1.0,
            strokeStyle: subHasRisk ? 'solid' : 'dashed',
            strokeDasharray: subHasRisk ? null : [4, 4],
            zIndex: subHasRisk ? 24 : 18,
            cursor: canDrillDown ? 'pointer' : 'default'
          });
          poly.on('mouseover', function (ev) {
            poly.setOptions({ fillOpacity: subHasRisk ? 0.24 : 0.08, strokeWeight: subHasRisk ? 2.2 : 1.5 });
            showAmapTip(buildTooltipHtml({ seriesName: 'region_layer', name: subName, data: {} }), ev);
          });
          poly.on('mousemove', positionAmapTip);
          poly.on('mouseout', function () {
            poly.setOptions({ fillOpacity: subHasRisk ? 0.15 : 0.02, strokeWeight: subHasRisk ? 1.8 : 1.0 });
            hideAmapTip();
          });
          poly.on('click', function () {
            hideAmapTip();
            if (canDrillDown) {
              state.focusedSubRegion = null;
              state.cardOpen = true;
              loadAndRender('city', subName, true);
            } else {
              state.focusedSubRegion = subName;
              state.cardOpen = true;
              renderDetailCard();
            }
          });
          amapMap.add(poly);
          amapOverlays.push(poly);
        })(fName, hasRisk);
      }
    }

    // 1b. 外轮廓柔和描边（仅描当前省/市纯净外缘，不把内部区县边描粗）并用于严格裁剪线与车辆
    var outerRingsGcj = getOuterRingsGcjForRegion(level, region, geoJson);
    function pointInMaskGcj(lng, lat) {
      for (var mr = 0; mr < outerRingsGcj.length; mr++) {
        if (pointInRing([lng, lat], outerRingsGcj[mr])) return true;
      }
      return false;
    }

    for (var om = 0; om < outerRingsGcj.length; om++) {
      var borderLine = new AMap.Polyline({
        path: outerRingsGcj[om],
        strokeColor: p.isNight ? 'rgba(100,200,255,0.72)' : 'rgba(45,91,99,0.62)',
        strokeWeight: 2.0,
        strokeOpacity: 0.9,
        zIndex: 26,
        bubble: true
      });
      amapMap.add(borderLine);
      amapOverlays.push(borderLine);
    }

    // 2. 绘制铁路双层铁轨、公路真实高速轨迹与局部受灾区段 3.5px 锐利深红高亮
    var warnBucket = {};
    var activeRailPtsWgs = [];

    function addRailDualLine(wgsSeg, routeObj, segObj) {
      if (!wgsSeg || wgsSeg.length < 2) return;
      var gcjSeg = wgsSeg.map(function (c) { return wgs84ToGcj02(c[0], c[1]); });
      var baseLine = new AMap.Polyline({
        path: gcjSeg,
        strokeColor: p.routeRail,
        strokeWeight: 3.0,
        strokeOpacity: 0.94,
        lineJoin: 'round',
        lineCap: 'round',
        zIndex: 40,
        cursor: 'pointer'
      });
      var tieLine = new AMap.Polyline({
        path: gcjSeg,
        strokeColor: '#ffffff',
        strokeWeight: 1.5,
        strokeOpacity: 0.96,
        strokeStyle: 'dashed',
        strokeDasharray: [6, 6],
        lineJoin: 'round',
        zIndex: 41,
        cursor: 'pointer'
      });
      var tipHtml = buildTooltipHtml({ seriesName: 'rail_base', name: routeObj.route_name, data: { route: routeObj, segment: segObj || null } });
      [baseLine, tieLine].forEach(function (pl) {
        pl.on('mouseover', function (ev) { showAmapTip(tipHtml, ev); });
        pl.on('mousemove', positionAmapTip);
        pl.on('mouseout', hideAmapTip);
      });
      amapMap.add([baseLine, tieLine]);
      amapOverlays.push(baseLine, tieLine);
    }

    function addBlockedSharpLine(gcjSeg, routeObj, isSea, segObj) {
      if (!gcjSeg || gcjSeg.length < 2) return;
      var redLine = new AMap.Polyline({
        path: gcjSeg,
        strokeColor: '#dc2626',
        strokeWeight: 3.5,
        strokeOpacity: 0.96,
        strokeStyle: isSea ? 'dashed' : 'solid',
        strokeDasharray: isSea ? [6, 4] : null,
        showDir: true,
        lineJoin: 'round',
        lineCap: 'round',
        zIndex: 55,
        cursor: 'pointer'
      });
      var dashFlow = new AMap.Polyline({
        path: gcjSeg,
        strokeColor: '#fecaca',
        strokeWeight: 1.2,
        strokeOpacity: 0.85,
        strokeStyle: 'dashed',
        strokeDasharray: [5, 9],
        zIndex: 56,
        cursor: 'pointer'
      });
      var tipHtml = buildTooltipHtml({ seriesName: 'blocked_routes', name: routeObj.route_name, data: { route: routeObj, segment: segObj || null } });
      [redLine, dashFlow].forEach(function (pl) {
        pl.on('mouseover', function (ev) {
          redLine.setOptions({ strokeWeight: 4.5, strokeColor: '#b91c1c' });
          showAmapTip(tipHtml, ev);
        });
        pl.on('mousemove', positionAmapTip);
        pl.on('mouseout', function () {
          redLine.setOptions({ strokeWeight: 3.5, strokeColor: '#dc2626' });
          hideAmapTip();
        });
      });
      amapMap.add([redLine, dashFlow]);
      amapOverlays.push(redLine, dashFlow);
    }

    function addRoadLine(gcjSeg, routeObj, isBlocked, segObj) {
      if (!gcjSeg || gcjSeg.length < 2) return;
      if (isBlocked) {
        addBlockedSharpLine(gcjSeg, routeObj, false, segObj);
        return;
      }
      var roadPl = new AMap.Polyline({
        path: gcjSeg,
        strokeColor: p.routeRoad,
        strokeWeight: 2.0,
        strokeOpacity: 0.9,
        showDir: true,
        lineJoin: 'round',
        lineCap: 'round',
        zIndex: 42,
        cursor: 'pointer'
      });
      var tipHtml = buildTooltipHtml({ seriesName: 'road_routes', name: routeObj.route_name, data: { route: routeObj, segment: segObj || null } });
      roadPl.on('mouseover', function (ev) { showAmapTip(tipHtml, ev); });
      roadPl.on('mousemove', positionAmapTip);
      roadPl.on('mouseout', hideAmapTip);
      amapMap.add(roadPl);
      amapOverlays.push(roadPl);
    }

    function addTransferLine(gcjSeg, routeObj, segObj) {
      if (!gcjSeg || gcjSeg.length < 2) return;
      var isTransit = routeObj.order_status === '运输中';
      var trPl = new AMap.Polyline({
        path: gcjSeg,
        strokeColor: isTransit ? p.routeTransfer : p.routeTransferPending,
        strokeWeight: isTransit ? 3.2 : 2.4,
        strokeOpacity: 0.95,
        strokeStyle: isTransit ? 'solid' : 'dashed',
        strokeDasharray: isTransit ? null : [6, 4],
        showDir: true,
        lineJoin: 'round',
        lineCap: 'round',
        zIndex: 48,
        cursor: 'pointer'
      });
      var tipHtml = buildTooltipHtml({ seriesName: 'transfer_routes', name: routeObj.route_name, data: { route: routeObj, segment: segObj || null } });
      trPl.on('mouseover', function (ev) { showAmapTip(tipHtml, ev); });
      trPl.on('mousemove', positionAmapTip);
      trPl.on('mouseout', hideAmapTip);
      amapMap.add(trPl);
      amapOverlays.push(trPl);
    }

    var effectiveAmapRoutes = getActiveRouteList();
    var forceShowAmap = !!(state.filter.focusedRoute || state.filter.keyword || state.filter.preset === 'my_wh');

    for (var k = 0; k < effectiveAmapRoutes.length; k++) {
      var rt = effectiveAmapRoutes[k];
      if (!rt) continue;
      var normMode = normalizeMode(rt.mode);
      var isTransfer = !!rt.is_transfer_order;
      var segList = (Array.isArray(rt.segments) && rt.segments.length > 0)
        ? rt.segments
        : [{
            segment_index: 0,
            status: String(rt.status || '').toUpperCase() === 'BLOCKED' ? 'BLOCKED' : 'NORMAL',
            path_coords: parseCoords(rt.path_coords),
            from_label: '',
            to_label: '',
            affected_regions: normalizeArray(rt.affected_regions),
            risk_source: rt.risk_source,
            route_risk_notice: rt.blocked_segment_summary || ''
          }];

      for (var si = 0; si < segList.length; si++) {
        var seg = segList[si];
        var fullSegWgs = parseCoords(seg.path_coords);
        if (fullSegWgs.length < 2) continue;

        var clippedWgs = outerRingsGcj.length
          ? clipPolylineToRings(fullSegWgs, outerRingsGcj)
          : clipCoordsToBbox(fullSegWgs, bbox, 0.25);
        if (clippedWgs.length < 2) continue;

        var segBlocked = String(seg.status || '').toUpperCase() === 'BLOCKED';
        if (normMode === 'RAIL' && (state.layers.rail || forceShowAmap || segBlocked)) {
          for (var ap = 0; ap < clippedWgs.length; ap++) activeRailPtsWgs.push(clippedWgs[ap]);
        }

        if (segBlocked) {
          if (state.layers.blocked || forceShowAmap) {
            var blkGcj = (normMode === 'SEA' ? smoothSeaCoords(clippedWgs, 0.18) : clippedWgs).map(function (c) {
              return wgs84ToGcj02(c[0], c[1]);
            });
            addBlockedSharpLine(blkGcj, rt, normMode === 'SEA', seg);

            var aff = normalizeArray((seg.affected_regions && seg.affected_regions.length) ? seg.affected_regions : rt.affected_regions);
            var anchorName = aff[0] || region;
            var anchorWgs = null;
            for (var aIdx = 0; aIdx < aff.length; aIdx++) {
              if (REGION_ANCHOR_COORDS[aff[aIdx]]) {
                anchorName = aff[aIdx];
                anchorWgs = REGION_ANCHOR_COORDS[aff[aIdx]];
                break;
              }
            }
            if (!anchorWgs) anchorWgs = clippedWgs[Math.floor(clippedWgs.length / 2)];
            if (!warnBucket[anchorName]) {
              warnBucket[anchorName] = { regionName: anchorName, wgs: anchorWgs, routes: [] };
            }
            warnBucket[anchorName].routes.push(rt);
          }
          continue;
        }

        // 未受灾正常区段
        if (isTransfer) {
          if (state.layers.transfer || forceShowAmap) {
            var trGcj = clippedWgs.map(function (c) { return wgs84ToGcj02(c[0], c[1]); });
            addTransferLine(trGcj, rt, seg);
          }
          continue;
        }

        if (normMode === 'SEA') {
          if (state.layers.sea || forceShowAmap) {
            var seaNormGcj = smoothSeaCoords(clippedWgs, 0.18).map(function (c) { return wgs84ToGcj02(c[0], c[1]); });
            var seaPl = new AMap.Polyline({
              path: seaNormGcj,
              strokeColor: p.routeSea,
              strokeWeight: 2.0,
              strokeStyle: 'dashed',
              strokeDasharray: [5, 4],
              strokeOpacity: 0.9,
              zIndex: 38
            });
            amapMap.add(seaPl);
            amapOverlays.push(seaPl);
          }
        } else if (normMode === 'ROAD') {
          if (state.layers.road || forceShowAmap) {
            var roadGcj = clippedWgs.map(function (c) { return wgs84ToGcj02(c[0], c[1]); });
            addRoadLine(roadGcj, rt, false, seg);
          }
        } else if (state.layers.rail || forceShowAmap) {
          addRailDualLine(clippedWgs, rt, seg);
        }
      }
    }

    // 3. 沿线货运铁路编组站/货场：采用 WebGL 矢量 CircleMarker + 轻量文字，零重排卡顿
    if (state.layers.rail && activeRailPtsWgs.length > 0) {
      for (var st = 0; st < FINE_RAIL_STATIONS.length; st++) {
        var stObj = FINE_RAIL_STATIONS[st];
        if (
          stObj.coord[0] < bbox.minLng - 0.3 || stObj.coord[0] > bbox.maxLng + 0.3 ||
          stObj.coord[1] < bbox.minLat - 0.3 || stObj.coord[1] > bbox.maxLat + 0.3
        ) continue;
        var nearRail = false;
        for (var rp = 0; rp < activeRailPtsWgs.length; rp++) {
          if (Math.hypot(activeRailPtsWgs[rp][0] - stObj.coord[0], activeRailPtsWgs[rp][1] - stObj.coord[1]) < 0.25) {
            nearRail = true;
            break;
          }
        }
        if (!nearRail) continue;
        var stGcj = wgs84ToGcj02(stObj.coord[0], stObj.coord[1]);
        if (outerRingsGcj.length && !pointInMaskGcj(stGcj[0], stGcj[1])) continue;
        var stDot = new AMap.CircleMarker({
          center: stGcj,
          radius: 4,
          fillColor: '#ffffff',
          fillOpacity: 1,
          strokeColor: '#334155',
          strokeWeight: 1.8,
          zIndex: 52
        });
        var stText = new AMap.Text({
          text: stObj.name,
          position: stGcj,
          anchor: 'middle-left',
          offset: new AMap.Pixel(7, 0),
          zIndex: 52,
          style: {
            'padding': '1px 4px',
            'border-radius': '3px',
            'border': 'none',
            'background-color': p.isNight ? 'rgba(15,23,42,0.78)' : 'rgba(255,255,255,0.82)',
            'color': p.isNight ? '#cbd5e1' : '#334155',
            'font-size': '10px',
            'font-weight': '500',
            'pointer-events': 'none'
          }
        });
        amapMap.add([stDot, stText]);
        amapOverlays.push(stDot, stText);
      }
    }

    // 4. 粮库节点 Marker
    for (var w = 0; w < warehouses.length; w++) {
      var wh = warehouses[w];
      if (!wh) continue;
      var wLng = Number(wh.lng);
      var wLat = Number(wh.lat);
      if (!isFinite(wLng) || !isFinite(wLat) || wLng < 72 || wLng > 136 || wLat < 14 || wLat > 54) continue;
      var whGcj = wgs84ToGcj02(wLng, wLat);
      var hasAlert = (Number(wh.pending_alerts) || 0) > 0;
      var dotColor = hasAlert ? '#dc2626' : p.warehouseColor;
      var shortWh = String(wh.name || '').length > 10 ? String(wh.name).slice(0, 10) + '…' : String(wh.name || '');
      (function (whObj) {
        var whMarker = new AMap.Marker({
          position: whGcj,
          content:
            '<div class="gs-dd-amap-wh">' +
              '<i class="gs-dd-amap-wh-dot" style="background:' + dotColor + ';"></i>' +
              '<span class="gs-dd-amap-wh-lbl">' + escapeHtml(shortWh) + '</span>' +
            '</div>',
          offset: new AMap.Pixel(-6, -10),
          zIndex: 62
        });
        var whTip = buildTooltipHtml({ seriesName: 'warehouses', name: whObj.name, data: { warehouse: whObj } });
        whMarker.on('mouseover', function (ev) { showAmapTip(whTip, ev); });
        whMarker.on('mousemove', positionAmapTip);
        whMarker.on('mouseout', hideAmapTip);
        whMarker.on('click', function () {
          state.cardOpen = true;
          renderDetailCard();
        });
        amapMap.add(whMarker);
        amapOverlays.push(whMarker);
      })(wh);
    }

    // 5. 受灾区段红色脉冲警告图标（严格约束在当前省/市掩膜内部，避免外省源头飘出掩膜外）
    if (state.layers.blocked) {
      Object.keys(warnBucket).forEach(function (wk) {
        var item = warnBucket[wk];
        var wGcj = wgs84ToGcj02(item.wgs[0], item.wgs[1]);
        if (outerRingsGcj.length && !pointInMaskGcj(wGcj[0], wGcj[1])) return;
        var wMarker = new AMap.Marker({
          position: wGcj,
          content: '<div class="gs-dd-amap-pulse" title="受灾阻断告警">!</div>',
          offset: new AMap.Pixel(-11, -11),
          zIndex: 70
        });
        var wTip = buildTooltipHtml({
          seriesName: 'blocked_warn_markers',
          name: item.regionName,
          data: { regionName: item.regionName, routes: item.routes }
        });
        wMarker.on('mouseover', function (ev) { showAmapTip(wTip, ev); });
        wMarker.on('mousemove', positionAmapTip);
        wMarker.on('mouseout', hideAmapTip);
        amapMap.add(wMarker);
        amapOverlays.push(wMarker);
      });
    }
  }

  function switchEngineView(engine) {
    state.engine = engine;
    if (!state.visible) return;
    if (engine === 'amap') {
      if (canvasEl) canvasEl.classList.add('gs-dd-is-hidden');
      if (amapEl) amapEl.classList.remove('gs-dd-is-hidden');
    } else {
      hideAmapTip();
      if (amapEl) amapEl.classList.add('gs-dd-is-hidden');
      if (canvasEl) canvasEl.classList.remove('gs-dd-is-hidden');
      if (chart) {
        try { chart.resize(); } catch (e) {}
      }
    }
  }

  function rerenderCurrentView() {
    if (!state.currentGeo) return;
    if (state.engine === 'amap' && amapMap) {
      var bbox = computeBboxWgs(state.currentGeo);
      drawAmapOverlays(state.level, state.region, state.currentGeo, bbox, ++amapRenderToken);
      return;
    }
    if (chart) {
      var mapName = 'gs_' + state.level + '_' + state.region;
      chart.setOption(buildEchartsOption(mapName), { notMerge: true });
    }
  }

  function fetchMapData(level, region) {
    var url = '/api/v1/supply/map-data?level=' + encodeURIComponent(level) + '&region=' + encodeURIComponent(region || '');
    return fetch(url, { headers: getAuthHeaders() })
      .then(function (resp) {
        if (!resp.ok) throw new Error('HTTP ' + resp.status);
        return resp.json();
      })
      .then(function (json) {
        if (json && json.code === 200 && json.data) return json.data;
        return { level: level, region: region, warehouses: [], vehicles: [], routes: [], risks: [], summary: {} };
      })
      .catch(function () {
        return { level: level, region: region, warehouses: [], vehicles: [], routes: [], risks: [], summary: {} };
      });
  }

  function fetchGeoForLevel(level, region) {
    var geoLoader = global.GrainShieldGeo;
    if (!geoLoader) {
      if (level === 'national') {
        return fetch('/static/geo/china_with_sea.json')
          .then(function (r) { return r.json(); })
          .then(function (g) { return { geoJson: g, ports: [] }; });
      }
      return Promise.reject(new Error('GrainShieldGeo 未加载'));
    }
    if (level === 'national') {
      return geoLoader.loadChinaWithSea().then(function (g) {
        return { geoJson: g, ports: [] };
      });
    }
    if (level === 'sea') {
      return geoLoader.loadSeaZones(region).then(function (res) {
        return {
          geoJson: res && res.geoJson ? res.geoJson : res,
          ports: (res && Array.isArray(res.ports)) ? res.ports : []
        };
      });
    }
    return geoLoader.loadRegionGeo(region, level).then(function (g) {
      return { geoJson: g, ports: [] };
    });
  }

  function loadAndRender(level, region, pushToStack) {
    if (!chart) return Promise.resolve();
    var mySeq = ++reqSeq;
    state.busy = true;
    if (canvasEl) canvasEl.classList.add('gs-dd-is-transitioning');

    return Promise.all([
      fetchGeoForLevel(level, region),
      fetchMapData(level, region)
    ])
      .then(function (results) {
        if (mySeq !== reqSeq) return;
        var geoPack = results[0];
        var apiData = results[1];
        if (!geoPack || !geoPack.geoJson || !Array.isArray(geoPack.geoJson.features) || geoPack.geoJson.features.length === 0) {
          throw new Error('暂无「' + region + '」的下钻地理边界数据');
        }

        if (level === 'national') {
          chinaGeoCache = geoPack.geoJson;
        } else if (level === 'province') {
          provinceGeoCache[region] = geoPack.geoJson;
        }

        state.level = level;
        state.region = region;
        state.currentGeo = geoPack.geoJson;
        state.seaPorts = geoPack.ports || [];
        state.mapData = apiData;

        var activeRisks = getActiveRisks();
        state.hasActiveRisk = activeRisks.length > 0;
        if (state.hasActiveRisk && !state.weatherMode) {
          state.weatherMode = true;
        }

        if (pushToStack) {
          var last = state.stack[state.stack.length - 1];
          if (!last || last.level !== level || last.region !== region) {
            state.stack.push({ level: level, region: region });
          }
        }

        var useAmap = (level === 'province' || level === 'city') && !!resolveAmapKey();

        function renderFallbackEcharts() {
          // 仅隐藏高德容器、保留单实例以便再次下钻秒开
          switchEngineView('echarts');
          var mapName = 'gs_' + level + '_' + region;
          if (!registeredMaps[mapName]) {
            global.echarts.registerMap(mapName, geoPack.geoJson);
            registeredMaps[mapName] = true;
          }
          var option = buildEchartsOption(mapName);
          chart.setOption(option, { notMerge: true });
        }

        var renderPromise = Promise.resolve();
        if (useAmap) {
          renderPromise = loadAmapSdk()
            .then(function () {
              if (mySeq !== reqSeq) return;
              switchEngineView('amap');
              renderAmapDrillView(level, region, geoPack.geoJson);
            })
            .catch(function () {
              if (mySeq !== reqSeq) return;
              renderFallbackEcharts();
            });
        } else {
          renderFallbackEcharts();
        }

        return renderPromise.then(function () {
          if (mySeq !== reqSeq) return;
          renderBreadcrumb();
          renderDetailCard();
          renderFilterPanel();

          if (typeof optsRef.onLevelChange === 'function') {
            try {
              optsRef.onLevelChange({
                level: state.level,
                region: state.region,
                stack: state.stack.slice(),
                hasActiveRisk: state.hasActiveRisk,
                engine: state.engine
              });
            } catch (e) {}
          }
        });
      })
      .catch(function (err) {
        if (mySeq !== reqSeq) return;
        showToast((err && err.message) ? err.message : ('无法加载 ' + region + ' 地图数据'));
      })
      .finally(function () {
        if (mySeq === reqSeq) {
          state.busy = false;
          if (canvasEl) canvasEl.classList.remove('gs-dd-is-transitioning');
        }
      });
  }

  function handleChartClick(params) {
    if (!params) return;

    // Clicking a blocked or normal route opens detail card & highlights info
    if (params.seriesName === 'blocked_routes' || params.seriesName === 'supply_routes') {
      state.cardOpen = true;
      renderDetailCard();
      return;
    }

    if (params.seriesName === 'warehouses') {
      state.cardOpen = true;
      renderDetailCard();
      return;
    }

    // Clicking a geographic region polygon
    if (params.seriesName === 'region_layer' || params.componentType === 'geo') {
      var name = params.name;
      if (!name) return;

      if (state.level === 'national') {
        var nextLevel = isSeaName(name) ? 'sea' : 'province';
        state.focusedSubRegion = null;
        state.cardOpen = true;
        loadAndRender(nextLevel, name, true);
        return;
      }

      if (state.level === 'province') {
        state.focusedSubRegion = null;
        state.cardOpen = true;
        loadAndRender('city', name, true);
        return;
      }

      // On city or sea level, focus the clicked county / sub-sea in detail card
      state.focusedSubRegion = name;
      state.cardOpen = true;
      renderDetailCard();
    }
  }

  function applyVisibility() {
    var hidden = !state.visible;
    if (hidden) {
      if (canvasEl) canvasEl.classList.add('gs-dd-is-hidden');
      if (amapEl) amapEl.classList.add('gs-dd-is-hidden');
      hideAmapTip();
    } else {
      switchEngineView(state.engine || 'echarts');
    }
    if (breadcrumbEl) breadcrumbEl.classList.toggle('gs-dd-is-hidden', hidden);
    if (legendEl) legendEl.classList.toggle('gs-dd-is-hidden', hidden);
    if (filterEl) filterEl.classList.toggle('gs-dd-is-hidden', hidden);
    if (cardEl) {
      if (hidden || !state.cardOpen) {
        cardEl.classList.remove('gs-dd-is-open');
      } else {
        cardEl.classList.add('gs-dd-is-open');
      }
    }
  }

  function init(options) {
    optsRef = options || {};
    injectStyle();
    ensureShellDom();

    state.theme = detectTheme(optsRef.getTheme);

    if (!global.echarts) {
      if (global.console && console.warn) {
        console.warn('[GrainShieldDrilldown] window.echarts 未加载，已安全降级跳过初始化');
      }
      state.visible = false;
      applyVisibility();
      return false;
    }

    var host = optsRef.mapWrapEl || optsRef.containerEl || document.getElementById('mapWrap');
    if (!host) {
      if (global.console && console.warn) {
        console.warn('[GrainShieldDrilldown] 未找到地图容器元素');
      }
      return false;
    }

    var existing = document.getElementById(CANVAS_ID);
    if (existing && existing.parentNode) {
      existing.parentNode.removeChild(existing);
    }
    canvasEl = document.createElement('div');
    canvasEl.id = CANVAS_ID;
    canvasEl.className = 'gs-dd-canvas';
    host.appendChild(canvasEl);

    var existingAmap = document.getElementById(AMAP_CANVAS_ID);
    if (existingAmap && existingAmap.parentNode) {
      existingAmap.parentNode.removeChild(existingAmap);
    }
    amapEl = document.createElement('div');
    amapEl.id = AMAP_CANVAS_ID;
    amapEl.className = 'gs-dd-amap gs-dd-is-hidden';
    host.appendChild(amapEl);

    if (chart) {
      try { chart.dispose(); } catch (e) {}
    }
    chart = global.echarts.init(canvasEl, null, { renderer: 'canvas' });
    chart.on('click', handleChartClick);

    if (!resizeHandler) {
      resizeHandler = function () {
        if (chart && state.visible) {
          try { chart.resize(); } catch (e) {}
        }
      };
      global.addEventListener('resize', resizeHandler);
    }

    if (!themeObserver && typeof MutationObserver !== 'undefined') {
      themeObserver = new MutationObserver(function () {
        var nextTheme = detectTheme(optsRef.getTheme);
        if (nextTheme !== state.theme) {
          setTheme(nextTheme);
        }
      });
      themeObserver.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ['data-theme']
      });
    }

    state.initialized = true;
    state.visible = true;
    state.stack = [{ level: 'national', region: '全国' }];
    state.cardOpen = false;
    state.focusedSubRegion = null;
    if (!global.__gsDdTransferListenerBound) {
      global.__gsDdTransferListenerBound = true;
      global.addEventListener('gs:transfer-changed', function () {
        refresh();
      });
      global.addEventListener('gs:auth-changed', function () {
        if (!getUserAnchorWarehouseId() && state.filter.preset === 'my_wh') {
          state.filter.preset = 'default';
        }
        renderFilterPanel();
        rerenderCurrentView();
      });
    }
    applyVisibility();
    loadAndRender('national', '全国', false);
    return true;
  }

  function setWeatherMode(enabled) {
    state.weatherMode = !!enabled;
    if (enabled) {
      state.layers.weather = true;
      syncLegendButtons();
    }
    rerenderCurrentView();
    renderBreadcrumb();
    renderDetailCard();
  }

  function setTheme(theme) {
    var next = theme === 'night' ? 'night' : 'day';
    state.theme = next;
    if (state.engine === 'amap' && amapMap) {
      try {
        amapMap.setMapStyle(next === 'night' ? 'amap://styles/darkblue' : 'amap://styles/whitesmoke');
      } catch (e) {}
    }
    rerenderCurrentView();
  }

  function setVisible(visible) {
    state.visible = !!visible;
    applyVisibility();
  }

  function refresh() {
    if (!state.initialized || !chart) return Promise.resolve();
    return fetchMapData(state.level, state.region).then(function (apiData) {
      state.mapData = apiData;
      var activeRisks = getActiveRisks();
      state.hasActiveRisk = activeRisks.length > 0;
      if (state.hasActiveRisk) {
        state.weatherMode = true;
      }
      if (state.filter.focusedRoute) {
        var found = (apiData.routes || []).filter(function (r) {
          return r && r.id === state.filter.focusedRoute.id;
        })[0];
        state.filter.focusedRoute = found || null;
      }
      if (state.filter.keyword) {
        return runBackendRouteSearch(state.filter.keyword);
      }
      rerenderCurrentView();
      renderBreadcrumb();
      renderDetailCard();
      renderFilterPanel();
    });
  }

  function focusTransferOrder(orderId) {
    var oid = Number(orderId);
    if (!oid) return Promise.resolve();
    state.layers.transfer = true;
    state.layers.blocked = true;
    syncLegendButtons();
    var ensureData = state.level !== 'national'
      ? drillTo('national', '全国')
      : refresh();
    return Promise.resolve(ensureData).then(function () {
      var list = (state.mapData && state.mapData.routes) || [];
      var target = list.filter(function (r) {
        return r && r.is_transfer_order && Number(r.order_id) === oid;
      })[0];
      if (target) {
        state.filter.keyword = target.batch_no || '';
        state.filter.focusedRoute = target;
        state.filter.open = false;
        if (filterEl) {
          var inp = filterEl.querySelector('#gsDdFilterInput');
          if (inp) inp.value = target.batch_no || '';
        }
        renderFilterPanel();
        rerenderCurrentView();
        showToast('已在地图定位调拨路线：' + target.route_name);
      } else {
        showToast('该调拨单已结束或无有效地图路线');
      }
    });
  }

  function searchRoutes(keyword) {
    var kw = String(keyword || '').trim();
    state.filter.keyword = kw;
    state.filter.focusedRoute = null;
    state.filter.open = true;
    if (filterEl) {
      var inp = filterEl.querySelector('#gsDdFilterInput');
      if (inp) inp.value = kw;
    }
    return runBackendRouteSearch(kw);
  }

  function drillTo(level, region) {
    var targetLevel = level || 'national';
    var targetRegion = region || '全国';
    state.focusedSubRegion = null;

    if (targetLevel === 'national') {
      state.stack = [{ level: 'national', region: '全国' }];
      state.cardOpen = false;
      return loadAndRender('national', '全国', false);
    }

    state.cardOpen = true;
    if (targetLevel === 'province' || targetLevel === 'sea') {
      state.stack = [
        { level: 'national', region: '全国' },
        { level: targetLevel, region: targetRegion }
      ];
      return loadAndRender(targetLevel, targetRegion, false);
    }

    // city level: preserve province parent if already on province, else attach under national
    if (state.stack.length >= 2 && state.stack[1].level === 'province') {
      state.stack = [state.stack[0], state.stack[1], { level: 'city', region: targetRegion }];
    } else {
      state.stack = [
        { level: 'national', region: '全国' },
        { level: 'city', region: targetRegion }
      ];
    }
    return loadAndRender('city', targetRegion, false);
  }

  function backToNational() {
    return drillTo('national', '全国');
  }

  function getState() {
    return {
      initialized: state.initialized,
      visible: state.visible,
      weatherMode: state.weatherMode,
      theme: state.theme,
      level: state.level,
      region: state.region,
      focusedSubRegion: state.focusedSubRegion,
      hasActiveRisk: state.hasActiveRisk,
      stack: state.stack.slice()
    };
  }

  global.GrainShieldDrilldown = {
    init: init,
    setWeatherMode: setWeatherMode,
    setTheme: setTheme,
    setVisible: setVisible,
    refresh: refresh,
    drillTo: drillTo,
    backToNational: backToNational,
    focusTransferOrder: focusTransferOrder,
    searchRoutes: searchRoutes,
    clearFilter: clearRouteFilter,
    getState: getState
  };
})(window);
