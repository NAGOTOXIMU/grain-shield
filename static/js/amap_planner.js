(function (global) {
  'use strict';

  // =========================================================================
  // 高德地图 JS API 2.0 密钥配置（填入有效 Key 即可自动切换至高德实时瓦片底图）
  // =========================================================================
  var AMAP_KEY = global.GS_AMAP_KEY || 'b0053ae304e6231c1e146a1a80c93d4f';
  var AMAP_SECURITY_CODE = global.GS_AMAP_SECURITY_CODE || '[你的安全密钥]';

  var STYLE_ID = 'gs-amap-style';
  var MODAL_ID = 'gsAmapPlannerModal';
  var DEFAULT_SEA_NAMES = ['渤海海域', '黄海海域', '东海海域', '南海海域'];

  var FALLBACK_WAREHOUSES = [
    { id: 3, name: '松嫩哈尔滨三号国家储备库', address: '黑龙江省哈尔滨市双城区', lng: 126.3084, lat: 45.3761 },
    { id: 10, name: '内蒙古通辽科尔沁粮食储备库', address: '内蒙古自治区通辽市科尔沁区', lng: 122.2631, lat: 43.6174 },
    { id: 11, name: '辽宁营口港鲅鱼圈粮食中转库', address: '辽宁省营口市鲅鱼圈区', lng: 122.1326, lat: 40.2660 },
    { id: 1, name: '郑州国家粮食储备中心库', address: '河南省郑州市中牟县', lng: 114.0185, lat: 34.7186 },
    { id: 2, name: '合肥江淮国家粮食储备库', address: '安徽省合肥市', lng: 117.2272, lat: 31.8206 },
    { id: 12, name: '上海外高桥港粮食枢纽库', address: '上海市浦东新区外高桥港区', lng: 121.6220, lat: 31.3470 },
    { id: 13, name: '广州南沙港国家粮食储备枢纽', address: '广东省广州市南沙区', lng: 113.6632, lat: 22.6590 }
  ];

  var PRESET_CORRIDORS = [
    { label: '哈尔滨 → 广州南沙港', sub: '北粮南运主干链', start: '哈尔滨', end: '广州南沙港', fromId: 3, toId: 13 },
    { label: '营口港 → 上海外高桥港', sub: '渤海-东海近海航线', start: '营口港', end: '上海外高桥港', fromId: 11, toId: 12 },
    { label: '内蒙古通辽 → 广州南沙港', sub: '东北产区集港南调', start: '通辽', end: '广州南沙港', fromId: 10, toId: 13 }
  ];

  var STYLE_CSS = [
    '.gs-ap-overlay {',
    '  position: fixed;',
    '  inset: 0;',
    '  z-index: 120;',
    '  display: flex;',
    '  align-items: center;',
    '  justify-content: center;',
    '  padding: 18px;',
    '  background: var(--overlay);',
    '  backdrop-filter: blur(10px);',
    '  -webkit-backdrop-filter: blur(10px);',
    '  opacity: 0;',
    '  visibility: hidden;',
    '  pointer-events: none;',
    '  transition: opacity .26s ease, visibility .26s ease;',
    '}',
    '.gs-ap-overlay.gs-ap-is-open {',
    '  opacity: 1;',
    '  visibility: visible;',
    '  pointer-events: auto;',
    '}',
    '.gs-ap-shell {',
    '  width: 100%;',
    '  height: 100%;',
    '  max-width: 1600px;',
    '  max-height: 940px;',
    '  display: flex;',
    '  flex-direction: column;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 16px;',
    '  background: var(--bg);',
    '  color: var(--text);',
    '  box-shadow: var(--shadow-deep);',
    '  overflow: hidden;',
    '  transform: translateY(10px) scale(.985);',
    '  transition: transform .28s cubic-bezier(.2, .7, .2, 1);',
    '}',
    '.gs-ap-overlay.gs-ap-is-open .gs-ap-shell {',
    '  transform: translateY(0) scale(1);',
    '}',
    '.gs-ap-header {',
    '  flex: none;',
    '  display: flex;',
    '  align-items: center;',
    '  justify-content: space-between;',
    '  gap: 14px;',
    '  padding: 12px 18px;',
    '  border-bottom: 1px solid var(--line);',
    '  background: var(--surface-strong);',
    '}',
    '.gs-ap-head-left {',
    '  display: flex;',
    '  align-items: center;',
    '  gap: 10px;',
    '  min-width: 0;',
    '}',
    '.gs-ap-brand-dot {',
    '  width: 10px;',
    '  height: 10px;',
    '  border-radius: 50%;',
    '  background: var(--accent);',
    '  box-shadow: 0 0 0 4px var(--accent-soft);',
    '  flex: none;',
    '}',
    '.gs-ap-title {',
    '  margin: 0;',
    '  color: var(--title);',
    '  font-family: "Source Han Serif SC", "Noto Serif SC", "Songti SC", serif;',
    '  font-size: 17px;',
    '  font-weight: 600;',
    '  letter-spacing: .06em;',
    '  white-space: nowrap;',
    '}',
    '.gs-ap-mode-pill {',
    '  padding: 3px 9px;',
    '  border-radius: 999px;',
    '  border: 1px solid var(--line-strong);',
    '  background: var(--accent-softer);',
    '  color: var(--accent);',
    '  font-size: 11px;',
    '  font-weight: 600;',
    '  white-space: nowrap;',
    '}',
    '.gs-ap-risk-pill {',
    '  display: inline-flex;',
    '  align-items: center;',
    '  gap: 6px;',
    '  padding: 3px 10px;',
    '  border-radius: 999px;',
    '  border: 1px solid rgba(220, 38, 38, .4);',
    '  background: rgba(220, 38, 38, .14);',
    '  color: #dc2626;',
    '  font-size: 11px;',
    '  font-weight: 600;',
    '  white-space: nowrap;',
    '}',
    '[data-theme="night"] .gs-ap-risk-pill { color: #fca5a5; }',
    '.gs-ap-risk-pill.gs-ap-safe {',
    '  border-color: rgba(16, 185, 129, .35);',
    '  background: rgba(16, 185, 129, .12);',
    '  color: #059669;',
    '}',
    '[data-theme="night"] .gs-ap-risk-pill.gs-ap-safe { color: #6ee7b7; }',
    '.gs-ap-close {',
    '  width: 32px;',
    '  height: 32px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 9px;',
    '  background: var(--surface);',
    '  color: var(--text);',
    '  font-size: 18px;',
    '  line-height: 1;',
    '  cursor: pointer;',
    '  display: grid;',
    '  place-items: center;',
    '  transition: background .18s ease, border-color .18s ease, color .18s ease;',
    '}',
    '.gs-ap-close:hover {',
    '  border-color: var(--accent);',
    '  background: var(--accent-soft);',
    '  color: var(--title);',
    '}',
    '.gs-ap-notice {',
    '  flex: none;',
    '  display: flex;',
    '  align-items: center;',
    '  justify-content: space-between;',
    '  gap: 10px;',
    '  padding: 7px 18px;',
    '  border-bottom: 1px solid var(--line);',
    '  background: var(--accent-softer);',
    '  color: var(--muted);',
    '  font-size: 11.5px;',
    '}',
    '.gs-ap-notice strong { color: var(--title); font-weight: 600; }',
    '.gs-ap-body {',
    '  flex: 1;',
    '  min-height: 0;',
    '  display: grid;',
    '  grid-template-columns: 266px minmax(0, 1fr) 364px;',
    '}',
    '.gs-ap-col-left,',
    '.gs-ap-col-right {',
    '  min-height: 0;',
    '  overflow-y: auto;',
    '  padding: 14px;',
    '  background: var(--surface-strong);',
    '  display: flex;',
    '  flex-direction: column;',
    '  gap: 14px;',
    '}',
    '.gs-ap-col-left { border-right: 1px solid var(--line); }',
    '.gs-ap-col-right { border-left: 1px solid var(--line); }',
    '.gs-ap-col-left::-webkit-scrollbar,',
    '.gs-ap-col-right::-webkit-scrollbar { width: 5px; }',
    '.gs-ap-col-left::-webkit-scrollbar-thumb,',
    '.gs-ap-col-right::-webkit-scrollbar-thumb {',
    '  background: var(--line-strong);',
    '  border-radius: 4px;',
    '}',
    '.gs-ap-section {',
    '  padding: 12px;',
    '  border: 1px solid var(--line);',
    '  border-radius: 11px;',
    '  background: var(--surface);',
    '}',
    '.gs-ap-sec-head {',
    '  display: flex;',
    '  align-items: center;',
    '  justify-content: space-between;',
    '  margin-bottom: 10px;',
    '  font-size: 12px;',
    '  font-weight: 600;',
    '  color: var(--title);',
    '  letter-spacing: .04em;',
    '}',
    '.gs-ap-sec-sub {',
    '  font-size: 10.5px;',
    '  font-weight: 400;',
    '  color: var(--muted);',
    '}',
    '.gs-ap-layer-list {',
    '  display: flex;',
    '  flex-direction: column;',
    '  gap: 8px;',
    '}',
    '.gs-ap-check {',
    '  display: flex;',
    '  align-items: center;',
    '  justify-content: space-between;',
    '  gap: 8px;',
    '  padding: 6px 8px;',
    '  border: 1px solid var(--line);',
    '  border-radius: 8px;',
    '  background: var(--surface-strong);',
    '  font-size: 12px;',
    '  cursor: pointer;',
    '  user-select: none;',
    '  transition: border-color .18s ease;',
    '}',
    '.gs-ap-check:hover { border-color: var(--accent); }',
    '.gs-ap-check-left {',
    '  display: inline-flex;',
    '  align-items: center;',
    '  gap: 8px;',
    '}',
    '.gs-ap-check input {',
    '  accent-color: var(--accent);',
    '  width: 14px;',
    '  height: 14px;',
    '  margin: 0;',
    '  cursor: pointer;',
    '}',
    '.gs-ap-swatch {',
    '  width: 14px;',
    '  height: 4px;',
    '  border-radius: 2px;',
    '  flex: none;',
    '}',
    '.gs-ap-swatch.gs-ap-sw-wh { width: 9px; height: 9px; border-radius: 50%; background: var(--accent); }',
    '.gs-ap-swatch.gs-ap-sw-rail { background: #0f766e; }',
    '[data-theme="night"] .gs-ap-swatch.gs-ap-sw-rail { background: #2dd4bf; }',
    '.gs-ap-swatch.gs-ap-sw-sea { background: #0284c7; }',
    '[data-theme="night"] .gs-ap-swatch.gs-ap-sw-sea { background: #38bdf8; }',
    '.gs-ap-swatch.gs-ap-sw-road { background: #d97706; }',
    '.gs-ap-swatch.gs-ap-sw-risk { width: 12px; height: 10px; background: rgba(239,68,68,.18); border: 1.5px solid #dc2626; }',

    '.gs-ap-sim-stack {',
    '  display: flex;',
    '  flex-direction: column;',
    '  gap: 8px;',
    '}',
    '.gs-ap-btn {',
    '  width: 100%;',
    '  padding: 9px 11px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 9px;',
    '  background: var(--surface-strong);',
    '  color: var(--text);',
    '  font-size: 12px;',
    '  font-weight: 500;',
    '  cursor: pointer;',
    '  text-align: left;',
    '  display: flex;',
    '  align-items: center;',
    '  justify-content: space-between;',
    '  gap: 8px;',
    '  transition: transform .15s ease, border-color .18s ease, background .18s ease;',
    '}',
    '.gs-ap-btn:hover { border-color: var(--accent); background: var(--accent-soft); }',
    '.gs-ap-btn:disabled { opacity: .55; cursor: wait; }',
    '.gs-ap-btn.gs-ap-btn-danger {',
    '  border-color: rgba(220, 38, 38, .38);',
    '  color: #dc2626;',
    '  background: rgba(239, 68, 68, .08);',
    '}',
    '[data-theme="night"] .gs-ap-btn.gs-ap-btn-danger { color: #fca5a5; background: rgba(220, 38, 38, .15); }',
    '.gs-ap-btn.gs-ap-btn-danger:hover {',
    '  border-color: #dc2626;',
    '  background: rgba(220, 38, 38, .18);',
    '}',
    '.gs-ap-btn.gs-ap-btn-primary {',
    '  justify-content: center;',
    '  text-align: center;',
    '  border-color: var(--accent);',
    '  background: var(--accent);',
    '  color: var(--on-accent);',
    '  font-weight: 600;',
    '}',
    '.gs-ap-btn.gs-ap-btn-primary:hover { opacity: .94; transform: translateY(-1px); }',
    '.gs-ap-btn.gs-ap-btn-emerald {',
    '  justify-content: center;',
    '  text-align: center;',
    '  border-color: #059669;',
    '  background: #10b981;',
    '  color: #ffffff;',
    '  font-weight: 600;',
    '  padding: 11px 14px;',
    '  font-size: 13px;',
    '}',
    '.gs-ap-btn.gs-ap-btn-emerald:hover { background: #059669; transform: translateY(-1px); }',
    '.gs-ap-sim-status {',
    '  margin-top: 8px;',
    '  padding: 8px 9px;',
    '  border-radius: 8px;',
    '  border: 1px dashed var(--line-strong);',
    '  font-size: 11px;',
    '  line-height: 1.45;',
    '  color: var(--muted);',
    '}',
    '.gs-ap-preset-btn {',
    '  width: 100%;',
    '  padding: 7px 9px;',
    '  border: 1px solid var(--line);',
    '  border-radius: 8px;',
    '  background: var(--surface-strong);',
    '  color: var(--text);',
    '  text-align: left;',
    '  cursor: pointer;',
    '  transition: border-color .18s ease, background .18s ease;',
    '}',
    '.gs-ap-preset-btn:hover { border-color: var(--accent); background: var(--accent-softer); }',
    '.gs-ap-preset-btn b { display: block; font-size: 11.5px; color: var(--title); }',
    '.gs-ap-preset-btn small { display: block; margin-top: 2px; font-size: 10.5px; color: var(--muted); }',

    '.gs-ap-stage {',
    '  position: relative;',
    '  min-height: 0;',
    '  background: radial-gradient(ellipse 65% 65% at 50% 50%, var(--bg-2), var(--bg-3));',
    '  overflow: hidden;',
    '}',
    '.gs-ap-map-host {',
    '  position: absolute;',
    '  inset: 0;',
    '  width: 100%;',
    '  height: 100%;',
    '}',
    '.gs-ap-svg {',
    '  display: block;',
    '  width: 100%;',
    '  height: 100%;',
    '  cursor: grab;',
    '  user-select: none;',
    '}',
    '.gs-ap-svg.gs-ap-is-panning { cursor: grabbing; }',
    '@keyframes gsApDashFlow {',
    '  to { stroke-dashoffset: -32; }',
    '}',
    '.gs-ap-route-flow {',
    '  stroke-dasharray: 9 7;',
    '  animation: gsApDashFlow 1.25s linear infinite;',
    '}',
    '.gs-ap-route-rec-flow {',
    '  stroke-dasharray: 10 6;',
    '  animation: gsApDashFlow 1.05s linear infinite;',
    '}',
    '.gs-ap-map-controls {',
    '  position: absolute;',
    '  top: 14px;',
    '  right: 14px;',
    '  z-index: 8;',
    '  display: flex;',
    '  flex-direction: column;',
    '  gap: 6px;',
    '}',
    '.gs-ap-zoom-btn {',
    '  width: 32px;',
    '  height: 32px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 8px;',
    '  background: var(--surface-strong);',
    '  color: var(--title);',
    '  font-size: 14px;',
    '  font-weight: 600;',
    '  cursor: pointer;',
    '  box-shadow: var(--shadow);',
    '  display: grid;',
    '  place-items: center;',
    '}',
    '.gs-ap-zoom-btn:hover { border-color: var(--accent); background: var(--accent-soft); }',
    '.gs-ap-stage-legend {',
    '  position: absolute;',
    '  left: 14px;',
    '  bottom: 14px;',
    '  z-index: 8;',
    '  display: inline-flex;',
    '  flex-wrap: wrap;',
    '  align-items: center;',
    '  gap: 10px;',
    '  padding: 7px 12px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 10px;',
    '  background: var(--surface);',
    '  backdrop-filter: blur(12px);',
    '  font-size: 11px;',
    '  color: var(--text);',
    '}',
    '.gs-ap-stage-leg-item {',
    '  display: inline-flex;',
    '  align-items: center;',
    '  gap: 5px;',
    '}',
    '.gs-ap-stage-line {',
    '  width: 16px;',
    '  height: 3px;',
    '  border-radius: 2px;',
    '}',
    '.gs-ap-tooltip {',
    '  position: absolute;',
    '  z-index: 12;',
    '  max-width: 280px;',
    '  padding: 9px 12px;',
    '  border: 1px solid var(--tooltip-line);',
    '  border-radius: 10px;',
    '  background: var(--tooltip-bg);',
    '  color: var(--tooltip-text);',
    '  font-size: 11.5px;',
    '  line-height: 1.48;',
    '  box-shadow: 0 14px 36px rgba(0, 0, 0, .34);',
    '  pointer-events: none;',
    '  opacity: 0;',
    '  transition: opacity .14s ease;',
    '}',
    '.gs-ap-tooltip.gs-ap-show { opacity: 1; }',

    '.gs-ap-form-grid {',
    '  display: grid;',
    '  grid-template-columns: 1fr 1fr;',
    '  gap: 8px;',
    '}',
    '.gs-ap-field {',
    '  display: flex;',
    '  flex-direction: column;',
    '  gap: 4px;',
    '}',
    '.gs-ap-field.gs-ap-span-2 { grid-column: 1 / -1; }',
    '.gs-ap-field label {',
    '  font-size: 11px;',
    '  color: var(--muted);',
    '}',
    '.gs-ap-input,',
    '.gs-ap-select {',
    '  width: 100%;',
    '  padding: 7px 9px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 8px;',
    '  background: var(--surface-strong);',
    '  color: var(--text);',
    '  font-size: 12px;',
    '  outline: none;',
    '}',
    '.gs-ap-input:focus,',
    '.gs-ap-select:focus { border-color: var(--accent); }',

    '.gs-ap-plan-card {',
    '  padding: 11px 12px;',
    '  border: 1px solid var(--line-strong);',
    '  border-radius: 10px;',
    '  background: var(--surface-strong);',
    '  font-size: 12px;',
    '  line-height: 1.5;',
    '}',
    '.gs-ap-plan-card.gs-ap-plan-blocked {',
    '  border-color: rgba(220, 38, 38, .55);',
    '  background: rgba(239, 68, 68, .08);',
    '}',
    '.gs-ap-plan-card.gs-ap-plan-recommended {',
    '  border-color: rgba(16, 185, 129, .65);',
    '  background: rgba(16, 185, 129, .09);',
    '}',
    '.gs-ap-plan-head {',
    '  display: flex;',
    '  align-items: center;',
    '  justify-content: space-between;',
    '  gap: 8px;',
    '  margin-bottom: 5px;',
    '}',
    '.gs-ap-plan-tag {',
    '  padding: 2px 7px;',
    '  border-radius: 5px;',
    '  font-size: 10.5px;',
    '  font-weight: 600;',
    '}',
    '.gs-ap-tag-red { background: rgba(220, 38, 38, .18); color: #dc2626; }',
    '[data-theme="night"] .gs-ap-tag-red { color: #fca5a5; }',
    '.gs-ap-tag-green { background: rgba(16, 185, 129, .2); color: #059669; }',
    '[data-theme="night"] .gs-ap-tag-green { color: #6ee7b7; }',
    '.gs-ap-tag-blue { background: var(--accent-soft); color: var(--accent); }',
    '.gs-ap-plan-name {',
    '  font-weight: 600;',
    '  color: var(--title);',
    '  font-size: 13px;',
    '  margin-bottom: 4px;',
    '}',
    '.gs-ap-plan-metrics {',
    '  display: flex;',
    '  flex-wrap: wrap;',
    '  gap: 8px 12px;',
    '  font-size: 11.5px;',
    '  color: var(--muted);',
    '  margin-bottom: 5px;',
    '}',
    '.gs-ap-plan-metrics b { color: var(--title); }',
    '.gs-ap-plan-warn {',
    '  padding: 6px 8px;',
    '  border-radius: 7px;',
    '  background: rgba(220, 38, 38, .12);',
    '  color: #dc2626;',
    '  font-size: 11px;',
    '}',
    '[data-theme="night"] .gs-ap-plan-warn { color: #fecaca; }',
    '.gs-ap-plan-reason {',
    '  padding: 6px 8px;',
    '  border-radius: 7px;',
    '  background: rgba(16, 185, 129, .12);',
    '  color: #047857;',
    '  font-size: 11px;',
    '}',
    '[data-theme="night"] .gs-ap-plan-reason { color: #a7f3d0; }',

    '.gs-ap-receipt {',
    '  padding: 11px 12px;',
    '  border-radius: 10px;',
    '  font-size: 11.5px;',
    '  line-height: 1.55;',
    '}',
    '.gs-ap-receipt.gs-ap-receipt-ok {',
    '  border: 1px solid rgba(16, 185, 129, .55);',
    '  background: rgba(16, 185, 129, .11);',
    '}',
    '.gs-ap-receipt.gs-ap-receipt-warn {',
    '  border: 1px solid rgba(217, 119, 6, .55);',
    '  background: rgba(245, 158, 11, .11);',
    '}',
    '.gs-ap-receipt.gs-ap-receipt-err {',
    '  border: 1px solid rgba(220, 38, 38, .5);',
    '  background: rgba(239, 68, 68, .11);',
    '}',
    '.gs-ap-receipt-title {',
    '  font-weight: 600;',
    '  font-size: 12.5px;',
    '  color: var(--title);',
    '  margin-bottom: 4px;',
    '}',
    '.gs-ap-login-btn {',
    '  margin-top: 8px;',
    '  padding: 6px 12px;',
    '  border: 1px solid var(--accent);',
    '  border-radius: 7px;',
    '  background: var(--accent);',
    '  color: var(--on-accent);',
    '  font-size: 11.5px;',
    '  font-weight: 600;',
    '  cursor: pointer;',
    '}',
    '@media (max-width: 1120px) {',
    '  .gs-ap-body { grid-template-columns: 230px minmax(0, 1fr) 310px; }',
    '}',
    '@media (max-width: 860px) {',
    '  .gs-ap-body { grid-template-columns: 1fr; grid-template-rows: auto 340px auto; overflow-y: auto; }',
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

  function resolveAmapKey() {
    return (global.GS_AMAP_KEY || AMAP_KEY || '').trim();
  }

  function resolveSecurityCode() {
    return (global.GS_AMAP_SECURITY_CODE || AMAP_SECURITY_CODE || '').trim();
  }

  function isValidAmapKey() {
    var k = resolveAmapKey();
    if (!k) return false;
    if (k.indexOf('[你的') !== -1 || k.indexOf('YOUR_') !== -1 || k.indexOf('PLACEHOLDER') !== -1) return false;
    return k.length >= 16;
  }

  function isNightTheme() {
    return document.documentElement.getAttribute('data-theme') === 'night';
  }

  function isSeaName(name) {
    var list = (global.GrainShieldGeo && Array.isArray(global.GrainShieldGeo.SEA_NAMES))
      ? global.GrainShieldGeo.SEA_NAMES
      : DEFAULT_SEA_NAMES;
    return list.indexOf(name) !== -1 || /海域$/.test(name || '');
  }

  function parseCoords(raw) {
    var coords = raw;
    if (typeof raw === 'string') {
      try { coords = JSON.parse(raw); } catch (e) { return []; }
    }
    if (!Array.isArray(coords)) return [];
    var out = [];
    for (var i = 0; i < coords.length; i++) {
      var pt = coords[i];
      if (Array.isArray(pt) && pt.length >= 2) {
        var lng = Number(pt[0]);
        var lat = Number(pt[1]);
        if (isFinite(lng) && isFinite(lat)) out.push([lng, lat]);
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

  function modeLabel(mode) {
    var m = String(mode || '').toUpperCase();
    if (m === 'SEA' || m === 'MARITIME') return '海运航线';
    if (m === 'RAIL' || m === 'RAILWAY') return '铁路干线';
    if (m === 'ROAD' || m === 'HIGHWAY') return '公路干线';
    if (m === 'INTERMODAL') return '海铁联运';
    return mode || '多式联运';
  }

  function getAuthToken() {
    try { return localStorage.getItem('gs_access_token') || ''; } catch (e) { return ''; }
  }

  function getCurrentUser() {
    try {
      var raw = localStorage.getItem('gs_current_user');
      return raw ? JSON.parse(raw) : null;
    } catch (e) {
      return null;
    }
  }

  function authHeaders(withJson) {
    var h = { 'Accept': 'application/json' };
    if (withJson) h['Content-Type'] = 'application/json';
    var token = getAuthToken();
    if (token) h['Authorization'] = 'Bearer ' + token;
    return h;
  }

  // Planner module state
  var state = {
    open: false,
    engine: 'vector', // 'amap' | 'vector'
    amapReady: false,
    amapFailed: false,
    layers: {
      warehouses: true,
      transfers: true,
      rail: false,
      seaRoutes: false,
      road: false,
      riskZones: true
    },
    routeSearch: {
      keyword: '',
      items: [],
      meta: null,
      pickedRoute: null
    },
    geoData: null,
    mapData: { warehouses: FALLBACK_WAREHOUSES.slice(), routes: [], risks: [], vehicles: [] },
    planData: null,
    warehouses: FALLBACK_WAREHOUSES.slice(),
    form: {
      start: '哈尔滨',
      end: '广州南沙港',
      from_warehouse_id: 3,
      to_warehouse_id: 13,
      grain_type: '玉米',
      quantity: 1500,
      transport_mode: '自动匹配'
    },
    receipt: null, // { type: 'ok'|'warn'|'err', title, lines, showLoginBtn }
    busySim: false,
    busyPlan: false,
    busyOrder: false,
    view: {
      scale: 1,
      tx: 0,
      ty: 0
    }
  };

  var overlayEl = null;
  var amapInstance = null;
  var amapOverlays = [];
  var amapScriptPromise = null;
  var escHandler = null;
  var themeObserver = null;
  var panState = { active: false, startX: 0, startY: 0, origTx: 0, origTy: 0 };

  // Projection constants for offline SVG vector map (Mercator fitted to China + 4 seas)
  var PROJ = {
    lonMin: 72,
    lonMax: 136,
    latMin: 12,
    latMax: 54.5,
    width: 1000,
    height: 720,
    padX: 38,
    padY: 28
  };

  function mercY(lat) {
    var rad = (Math.max(-85, Math.min(85, lat)) * Math.PI) / 180;
    return Math.log(Math.tan(Math.PI / 4 + rad / 2));
  }

  var MERC_Y_MIN = mercY(PROJ.latMin);
  var MERC_Y_MAX = mercY(PROJ.latMax);

  function projectLonLat(lng, lat) {
    var xNorm = (lng - PROJ.lonMin) / (PROJ.lonMax - PROJ.lonMin);
    var yNorm = (MERC_Y_MAX - mercY(lat)) / (MERC_Y_MAX - MERC_Y_MIN);
    var availW = PROJ.width - PROJ.padX * 2;
    var availH = PROJ.height - PROJ.padY * 2;
    // preserve visual aspect ratio cleanly
    var x = PROJ.padX + xNorm * availW;
    var y = PROJ.padY + yNorm * availH;
    return [Number(x.toFixed(2)), Number(y.toFixed(2))];
  }

  function ringToPath(ring) {
    if (!Array.isArray(ring) || ring.length < 2) return '';
    var parts = [];
    for (var i = 0; i < ring.length; i++) {
      var pt = ring[i];
      if (!Array.isArray(pt) || pt.length < 2) continue;
      var p = projectLonLat(Number(pt[0]), Number(pt[1]));
      parts.push((i === 0 ? 'M' : 'L') + p[0] + ',' + p[1]);
    }
    return parts.length ? (parts.join(' ') + ' Z') : '';
  }

  function geometryToSvgPath(geometry) {
    if (!geometry) return '';
    var type = geometry.type;
    var coords = geometry.coordinates;
    if (!coords) return '';
    var out = [];
    if (type === 'Polygon') {
      for (var i = 0; i < coords.length; i++) {
        var d = ringToPath(coords[i]);
        if (d) out.push(d);
      }
    } else if (type === 'MultiPolygon') {
      for (var j = 0; j < coords.length; j++) {
        var poly = coords[j];
        if (!Array.isArray(poly)) continue;
        for (var k = 0; k < poly.length; k++) {
          var pd = ringToPath(poly[k]);
          if (pd) out.push(pd);
        }
      }
    }
    return out.join(' ');
  }

  function coordsToPolylinePath(coords) {
    var pts = parseCoords(coords);
    if (pts.length < 2) return '';
    var parts = [];
    for (var i = 0; i < pts.length; i++) {
      var p = projectLonLat(pts[i][0], pts[i][1]);
      parts.push((i === 0 ? 'M' : 'L') + p[0] + ',' + p[1]);
    }
    return parts.join(' ');
  }

  function loadChinaGeo() {
    if (state.geoData) return Promise.resolve(state.geoData);
    var promise;
    if (global.GrainShieldGeo && typeof global.GrainShieldGeo.loadChinaWithSea === 'function') {
      promise = global.GrainShieldGeo.loadChinaWithSea();
    } else {
      promise = fetch('/static/geo/china_with_sea.json').then(function (r) { return r.json(); });
    }
    return promise
      .then(function (geo) {
        state.geoData = geo;
        return geo;
      })
      .catch(function () {
        return null;
      });
  }

  function loadAmapScript() {
    if (global.AMap && typeof global.AMap.Map === 'function') {
      return Promise.resolve(global.AMap);
    }
    if (!isValidAmapKey()) {
      return Promise.reject(new Error('AMAP_KEY_PLACEHOLDER'));
    }
    if (amapScriptPromise) return amapScriptPromise;

    amapScriptPromise = new Promise(function (resolve, reject) {
      var sec = resolveSecurityCode();
      if (sec && sec.indexOf('[你的') === -1) {
        global._AMapSecurityConfig = { securityJsCode: sec };
      }
      var script = document.createElement('script');
      script.type = 'text/javascript';
      script.async = true;
      script.src = 'https://webapi.amap.com/maps?v=2.0&key=' + encodeURIComponent(resolveAmapKey());
      var timer = setTimeout(function () {
        reject(new Error('AMAP_TIMEOUT'));
      }, 6500);
      script.onload = function () {
        clearTimeout(timer);
        if (global.AMap && typeof global.AMap.Map === 'function') {
          resolve(global.AMap);
        } else {
          reject(new Error('AMAP_UNAVAILABLE'));
        }
      };
      script.onerror = function () {
        clearTimeout(timer);
        reject(new Error('AMAP_LOAD_ERROR'));
      };
      document.head.appendChild(script);
    });
    return amapScriptPromise;
  }

  function ensureModalDom() {
    if (overlayEl) return;
    overlayEl = document.createElement('div');
    overlayEl.id = MODAL_ID;
    overlayEl.className = 'gs-ap-overlay';
    overlayEl.setAttribute('role', 'dialog');
    overlayEl.setAttribute('aria-modal', 'true');
    overlayEl.setAttribute('aria-label', '供应链路径与海域规划台');

    overlayEl.innerHTML = [
      '<div class="gs-ap-shell">',
      '  <header class="gs-ap-header">',
      '    <div class="gs-ap-head-left">',
      '      <span class="gs-ap-brand-dot" aria-hidden="true"></span>',
      '      <h2 class="gs-ap-title">供应链路径与海域规划台</h2>',
      '      <span class="gs-ap-mode-pill" id="gsApModePill">高精度矢量离线视图</span>',
      '      <span class="gs-ap-risk-pill gs-ap-safe" id="gsApRiskPill">海陆干线常态畅通</span>',
      '    </div>',
      '    <button type="button" class="gs-ap-close" id="gsApCloseBtn" aria-label="关闭规划台">×</button>',
      '  </header>',
      '  <div class="gs-ap-notice" id="gsApNotice" hidden>',
      '    <span>当前未配置高德 Key，已自动切换为<strong>高精度矢量离线规划视图</strong>；在 <code>amap_planner.js</code> 或 <code>window.GS_AMAP_KEY</code> 填入高德 Key 即可启用在线瓦片。</span>',
      '  </div>',
      '  <div class="gs-ap-body">',
      '    <aside class="gs-ap-col-left">',
      '      <div class="gs-ap-section">',
      '        <div class="gs-ap-sec-head"><span>路线与目的地检索</span><span class="gs-ap-sec-sub" id="gsApSearchAnchor">双向/本仓锚点</span></div>',
      '        <div style="display:flex;gap:6px;margin-bottom:8px;">',
      '          <input class="gs-ap-input" id="gsApRouteSearchInput" placeholder="如：武汉 / 郑州 武汉 / G107" style="flex:1;min-width:0;">',
      '          <button type="button" class="gs-ap-btn" id="gsApRouteSearchClear" style="width:auto;padding:5px 8px;" hidden>清空</button>',
      '        </div>',
      '        <div id="gsApRouteSearchList" style="display:flex;flex-direction:column;gap:6px;max-height:175px;overflow-y:auto;"></div>',
      '      </div>',
      '      <div class="gs-ap-section">',
      '        <div class="gs-ap-sec-head"><span>地图图层控制</span><span class="gs-ap-sec-sub">按需显隐</span></div>',
      '        <div class="gs-ap-layer-list" id="gsApLayerList">',
      '          <label class="gs-ap-check"><span class="gs-ap-check-left"><input type="checkbox" data-layer="warehouses" checked>粮库节点</span><i class="gs-ap-swatch gs-ap-sw-wh"></i></label>',
      '          <label class="gs-ap-check"><span class="gs-ap-check-left"><input type="checkbox" data-layer="transfers" checked>在途调拨路线</span><i class="gs-ap-swatch" style="background:#10b981;"></i></label>',
      '          <label class="gs-ap-check"><span class="gs-ap-check-left"><input type="checkbox" data-layer="rail">货运铁路干线</span><i class="gs-ap-swatch gs-ap-sw-rail"></i></label>',
      '          <label class="gs-ap-check"><span class="gs-ap-check-left"><input type="checkbox" data-layer="seaRoutes">散粮海运航线</span><i class="gs-ap-swatch gs-ap-sw-sea"></i></label>',
      '          <label class="gs-ap-check"><span class="gs-ap-check-left"><input type="checkbox" data-layer="road">高级国道干线</span><i class="gs-ap-swatch gs-ap-sw-road"></i></label>',
      '          <label class="gs-ap-check"><span class="gs-ap-check-left"><input type="checkbox" data-layer="riskZones" checked>气象与海域风险区</span><i class="gs-ap-swatch gs-ap-sw-risk"></i></label>',
      '        </div>',
      '      </div>',
      '      <div class="gs-ap-section">',
      '        <div class="gs-ap-sec-head"><span>一键气象风险演练</span><span class="gs-ap-sec-sub">联动主屏</span></div>',
      '        <div class="gs-ap-sim-stack">',
      '          <button type="button" class="gs-ap-btn gs-ap-btn-danger" data-sim-scenario="east_sea_typhoon" data-sim-active="true"><span>一键模拟东海台风</span><span>12级</span></button>',
      '          <button type="button" class="gs-ap-btn gs-ap-btn-danger" data-sim-scenario="harbin_rainstorm" data-sim-active="true"><span>一键模拟产区县级暴雨</span><span>双城</span></button>',
      '          <button type="button" class="gs-ap-btn" data-sim-scenario="reset" data-sim-active="false"><span>解除模拟风险</span><span>复位</span></button>',
      '        </div>',
      '        <div class="gs-ap-sim-status" id="gsApSimStatus">当前无激活模拟灾害，所有海运与铁路干线处于常态运行。</div>',
      '      </div>',
      '      <div class="gs-ap-section">',
      '        <div class="gs-ap-sec-head"><span>北粮南运示范链路</span><span class="gs-ap-sec-sub">快速载入</span></div>',
      '        <div class="gs-ap-sim-stack" id="gsApPresets"></div>',
      '      </div>',
      '    </aside>',
      '    <main class="gs-ap-stage" id="gsApStage">',
      '      <div class="gs-ap-map-host" id="gsApAmapHost" hidden></div>',
      '      <div class="gs-ap-map-host" id="gsApVectorHost"></div>',
      '      <div class="gs-ap-map-controls" id="gsApZoomCtrls">',
      '        <button type="button" class="gs-ap-zoom-btn" data-zoom="in" title="放大">+</button>',
      '        <button type="button" class="gs-ap-zoom-btn" data-zoom="out" title="缩小">−</button>',
      '        <button type="button" class="gs-ap-zoom-btn" data-zoom="reset" title="重置视图">⌖</button>',
      '      </div>',
      '      <div class="gs-ap-stage-legend">',
      '        <span class="gs-ap-stage-leg-item"><i class="gs-ap-stage-line" style="background:#dc2626;"></i>受阻/原方案</span>',
      '        <span class="gs-ap-stage-leg-item"><i class="gs-ap-stage-line" style="background:#10b981;"></i>避险替代方案</span>',
      '        <span class="gs-ap-stage-leg-item"><i class="gs-ap-stage-line" style="background:#0284c7;"></i>海运干线</span>',
      '        <span class="gs-ap-stage-leg-item"><i class="gs-ap-stage-line" style="background:#0f766e;"></i>铁路干线</span>',
      '      </div>',
      '      <div class="gs-ap-tooltip" id="gsApTooltip"></div>',
      '    </main>',
      '    <aside class="gs-ap-col-right">',
      '      <div class="gs-ap-section">',
      '        <div class="gs-ap-sec-head"><span>调拨起点与运量配置</span><span class="gs-ap-sec-sub">动态避险</span></div>',
      '        <div class="gs-ap-form-grid">',
      '          <div class="gs-ap-field gs-ap-span-2">',
      '            <label for="gsApFromSelect">调出起点（产区/集港粮库）</label>',
      '            <select class="gs-ap-select" id="gsApFromSelect"></select>',
      '          </div>',
      '          <div class="gs-ap-field gs-ap-span-2">',
      '            <label for="gsApToSelect">调入终点（销区/港口枢纽）</label>',
      '            <select class="gs-ap-select" id="gsApToSelect"></select>',
      '          </div>',
      '          <div class="gs-ap-field">',
      '            <label for="gsApGrainSelect">粮食品种</label>',
      '            <select class="gs-ap-select" id="gsApGrainSelect">',
      '              <option value="玉米">玉米</option>',
      '              <option value="小麦">小麦</option>',
      '              <option value="稻谷">稻谷</option>',
      '              <option value="大豆">大豆</option>',
      '            </select>',
      '          </div>',
      '          <div class="gs-ap-field">',
      '            <label for="gsApQtyInput">调拨数量（吨）</label>',
      '            <input class="gs-ap-input" id="gsApQtyInput" type="number" min="10" step="50" value="1500">',
      '          </div>',
      '          <div class="gs-ap-field gs-ap-span-2">',
      '            <label for="gsApModeSelect">运输方式（可选）</label>',
      '            <select class="gs-ap-select" id="gsApModeSelect">',
      '              <option value="自动匹配">自动匹配（按干线最优）</option>',
      '              <option value="铁路">货运铁路</option>',
      '              <option value="海运">海运</option>',
      '              <option value="公路">高级国道</option>',
      '            </select>',
      '          </div>',
      '        </div>',
      '        <div style="margin-top:10px;">',
      '          <button type="button" class="gs-ap-btn gs-ap-btn-primary" id="gsApCalcBtn">重新计算路径与避险对比</button>',
      '        </div>',
      '      </div>',
      '      <div class="gs-ap-section">',
      '        <div class="gs-ap-sec-head"><span>路径规划与避险对比</span><span class="gs-ap-sec-sub" id="gsApPlanMeta">实时评估</span></div>',
      '        <div id="gsApPlanCompare" style="display:flex;flex-direction:column;gap:9px;"></div>',
      '      </div>',
      '      <div style="display:flex;flex-direction:column;gap:9px;">',
      '        <button type="button" class="gs-ap-btn gs-ap-btn-emerald" id="gsApOrderBtn">采纳方案并生成调拨单</button>',
      '        <div id="gsApReceiptWrap"></div>',
      '      </div>',
      '    </aside>',
      '  </div>',
      '</div>'
    ].join('');

    document.body.appendChild(overlayEl);
    bindEvents();
    renderPresets();
    populateWarehouseSelects();
  }

  function bindEvents() {
    var closeBtn = overlayEl.querySelector('#gsApCloseBtn');
    if (closeBtn) closeBtn.addEventListener('click', close);

    overlayEl.addEventListener('click', function (ev) {
      if (ev.target === overlayEl) close();
    });

    // Layer checkboxes
    var layerInputs = overlayEl.querySelectorAll('#gsApLayerList input[data-layer]');
    for (var i = 0; i < layerInputs.length; i++) {
      layerInputs[i].addEventListener('change', function () {
        var key = this.getAttribute('data-layer');
        state.layers[key] = !!this.checked;
        renderActiveMap();
      });
    }

    // Route & destination search
    var routeSearchInput = overlayEl.querySelector('#gsApRouteSearchInput');
    var routeSearchClear = overlayEl.querySelector('#gsApRouteSearchClear');
    var rsTimer = null;
    if (routeSearchInput) {
      routeSearchInput.addEventListener('input', function () {
        var kw = routeSearchInput.value.trim();
        state.routeSearch.keyword = kw;
        state.routeSearch.pickedRoute = null;
        if (routeSearchClear) routeSearchClear.hidden = !kw;
        if (rsTimer) clearTimeout(rsTimer);
        if (!kw) {
          state.routeSearch.items = [];
          state.routeSearch.meta = null;
          renderRouteSearchResults();
          renderActiveMap();
          return;
        }
        rsTimer = setTimeout(function () {
          runPlannerRouteSearch(kw);
        }, 220);
      });
      routeSearchInput.addEventListener('keydown', function (ev) {
        if (ev.key === 'Enter') {
          ev.preventDefault();
          var kw = routeSearchInput.value.trim();
          if (kw) runPlannerRouteSearch(kw);
        }
      });
    }
    if (routeSearchClear) {
      routeSearchClear.addEventListener('click', function () {
        state.routeSearch.keyword = '';
        state.routeSearch.items = [];
        state.routeSearch.meta = null;
        state.routeSearch.pickedRoute = null;
        if (routeSearchInput) routeSearchInput.value = '';
        routeSearchClear.hidden = true;
        renderRouteSearchResults();
        renderActiveMap();
      });
    }

    // Simulation buttons
    var simBtns = overlayEl.querySelectorAll('[data-sim-scenario]');
    for (var s = 0; s < simBtns.length; s++) {
      simBtns[s].addEventListener('click', function () {
        var sc = this.getAttribute('data-sim-scenario');
        var act = this.getAttribute('data-sim-active') === 'true';
        simulateRisk(sc, act);
      });
    }

    // Zoom buttons
    var zoomBtns = overlayEl.querySelectorAll('[data-zoom]');
    for (var z = 0; z < zoomBtns.length; z++) {
      zoomBtns[z].addEventListener('click', function () {
        var action = this.getAttribute('data-zoom');
        if (state.engine === 'amap' && amapInstance) {
          if (action === 'in') amapInstance.zoomIn();
          else if (action === 'out') amapInstance.zoomOut();
          else amapInstance.setZoomAndCenter(4.6, [117.5, 34.5]);
        } else {
          if (action === 'in') state.view.scale = Math.min(4.5, state.view.scale * 1.24);
          else if (action === 'out') state.view.scale = Math.max(0.75, state.view.scale / 1.24);
          else { state.view.scale = 1; state.view.tx = 0; state.view.ty = 0; }
          applySvgTransform();
        }
      });
    }

    // Form actions
    var calcBtn = overlayEl.querySelector('#gsApCalcBtn');
    if (calcBtn) {
      calcBtn.addEventListener('click', function () {
        syncFormFromDom();
        state.receipt = null;
        renderReceipt();
        fetchPlan();
      });
    }

    var fromSel = overlayEl.querySelector('#gsApFromSelect');
    var toSel = overlayEl.querySelector('#gsApToSelect');
    var grainSel = overlayEl.querySelector('#gsApGrainSelect');
    if (fromSel) fromSel.addEventListener('change', function () { syncFormFromDom(); fetchPlan(); });
    if (toSel) toSel.addEventListener('change', function () { syncFormFromDom(); fetchPlan(); });
    if (grainSel) grainSel.addEventListener('change', function () { syncFormFromDom(); fetchPlan(); });

    var orderBtn = overlayEl.querySelector('#gsApOrderBtn');
    if (orderBtn) {
      orderBtn.addEventListener('click', submitTransferOrder);
    }

    if (!escHandler) {
      escHandler = function (ev) {
        if (ev.key === 'Escape' && state.open) close();
      };
      document.addEventListener('keydown', escHandler);
    }

    if (!themeObserver && typeof MutationObserver !== 'undefined') {
      themeObserver = new MutationObserver(function () {
        if (!state.open) return;
        if (state.engine === 'amap' && amapInstance) {
          try {
            amapInstance.setMapStyle(isNightTheme() ? 'amap://styles/darkblue' : 'amap://styles/whitesmoke');
          } catch (e) {}
        } else {
          renderVectorMap();
        }
      });
      themeObserver.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ['data-theme']
      });
    }
  }

  function renderPresets() {
    if (!overlayEl) return;
    var box = overlayEl.querySelector('#gsApPresets');
    if (!box) return;
    box.innerHTML = PRESET_CORRIDORS.map(function (item, idx) {
      return [
        '<button type="button" class="gs-ap-preset-btn" data-preset-idx="' + idx + '">',
        '  <b>' + escapeHtml(item.label) + '</b>',
        '  <small>' + escapeHtml(item.sub) + '</small>',
        '</button>'
      ].join('');
    }).join('');
    var btns = box.querySelectorAll('[data-preset-idx]');
    for (var i = 0; i < btns.length; i++) {
      btns[i].addEventListener('click', function () {
        var idx = Number(this.getAttribute('data-preset-idx'));
        var preset = PRESET_CORRIDORS[idx];
        if (!preset) return;
        state.form.start = preset.start;
        state.form.end = preset.end;
        state.form.from_warehouse_id = preset.fromId;
        state.form.to_warehouse_id = preset.toId;
        state.receipt = null;
        renderReceipt();
        populateWarehouseSelects();
        fetchPlan();
      });
    }
  }

  function populateWarehouseSelects() {
    if (!overlayEl) return;
    var fromSel = overlayEl.querySelector('#gsApFromSelect');
    var toSel = overlayEl.querySelector('#gsApToSelect');
    var grainSel = overlayEl.querySelector('#gsApGrainSelect');
    var qtyInput = overlayEl.querySelector('#gsApQtyInput');
    if (!fromSel || !toSel) return;

    var list = (Array.isArray(state.warehouses) && state.warehouses.length)
      ? state.warehouses
      : FALLBACK_WAREHOUSES;

    var optsHtml = list.map(function (w) {
      return '<option value="' + escapeHtml(w.id) + '" data-name="' + escapeHtml(w.name) + '">' + escapeHtml(w.name) + '</option>';
    }).join('');

    fromSel.innerHTML = optsHtml;
    toSel.innerHTML = optsHtml;

    if (state.form.from_warehouse_id) {
      fromSel.value = String(state.form.from_warehouse_id);
    }
    if (!fromSel.value && list.length > 0) {
      fromSel.value = String(list[0].id);
      state.form.from_warehouse_id = list[0].id;
    }

    if (state.form.to_warehouse_id) {
      toSel.value = String(state.form.to_warehouse_id);
    }
    if (!toSel.value && list.length > 1) {
      toSel.value = String(list[list.length - 1].id);
      state.form.to_warehouse_id = list[list.length - 1].id;
    }

    if (grainSel && state.form.grain_type) grainSel.value = state.form.grain_type;
    if (qtyInput && state.form.quantity) qtyInput.value = String(state.form.quantity);
  }

  function syncFormFromDom() {
    if (!overlayEl) return;
    var fromSel = overlayEl.querySelector('#gsApFromSelect');
    var toSel = overlayEl.querySelector('#gsApToSelect');
    var grainSel = overlayEl.querySelector('#gsApGrainSelect');
    var qtyInput = overlayEl.querySelector('#gsApQtyInput');

    if (fromSel && fromSel.selectedOptions && fromSel.selectedOptions[0]) {
      state.form.from_warehouse_id = Number(fromSel.value) || null;
      state.form.start = fromSel.selectedOptions[0].getAttribute('data-name') || fromSel.selectedOptions[0].textContent;
    }
    if (toSel && toSel.selectedOptions && toSel.selectedOptions[0]) {
      state.form.to_warehouse_id = Number(toSel.value) || null;
      state.form.end = toSel.selectedOptions[0].getAttribute('data-name') || toSel.selectedOptions[0].textContent;
    }
    if (grainSel) state.form.grain_type = grainSel.value || '玉米';
    if (qtyInput) state.form.quantity = Math.max(1, Number(qtyInput.value) || 1500);
    var modeSel = overlayEl.querySelector('#gsApModeSelect');
    if (modeSel) state.form.transport_mode = modeSel.value || '自动匹配';
  }

  function runPlannerRouteSearch(keyword) {
    var kw = String(keyword || '').trim();
    if (!kw) return Promise.resolve();
    var params = new URLSearchParams();
    params.set('keyword', kw);
    var u = getCurrentUser();
    if (u && u.role === 'wh' && u.warehouse_id) {
      params.set('from_warehouse_id', String(u.warehouse_id));
    }
    return fetch('/api/v1/supply/routes/search?' + params.toString(), {
      headers: authHeaders(false)
    })
      .then(function (r) { return r.json(); })
      .then(function (json) {
        if (json && json.code === 200 && json.data) {
          state.routeSearch.items = Array.isArray(json.data.items) ? json.data.items : [];
          state.routeSearch.meta = json.data;
        } else {
          state.routeSearch.items = [];
          state.routeSearch.meta = null;
        }
        renderRouteSearchResults();
        renderActiveMap();
      })
      .catch(function () {
        state.routeSearch.items = [];
        renderRouteSearchResults();
      });
  }

  function renderRouteSearchResults() {
    if (!overlayEl) return;
    var anchorEl = overlayEl.querySelector('#gsApSearchAnchor');
    var listEl = overlayEl.querySelector('#gsApRouteSearchList');
    var u = getCurrentUser();
    if (anchorEl) {
      if (state.routeSearch.meta && state.routeSearch.meta.anchor && state.routeSearch.meta.anchor.label) {
        anchorEl.textContent = '本仓锚点：' + state.routeSearch.meta.anchor.label;
      } else if (u && u.role === 'wh' && u.warehouse_id) {
        anchorEl.textContent = '本仓锚点 #' + u.warehouse_id;
      } else {
        anchorEl.textContent = '支持双端/城市检索';
      }
    }
    if (!listEl) return;
    if (!state.routeSearch.keyword) {
      listEl.innerHTML = '<div style="font-size:11px;color:var(--muted);line-height:1.45;">输入目的地（如「武汉」）或起止地（如「郑州 武汉」）即可筛出对应货运铁路、高级国道与在途调拨路线。</div>';
      return;
    }
    var items = state.routeSearch.items || [];
    if (!items.length) {
      listEl.innerHTML = '<div style="font-size:11px;color:var(--muted);">未匹配到相关路线，请尝试输入城市简称或粮库名。</div>';
      return;
    }
    listEl.innerHTML = items.slice(0, 8).map(function (it, idx) {
      var isPicked = state.routeSearch.pickedRoute && state.routeSearch.pickedRoute.id === it.id;
      var isBlk = String(it.status || '').toUpperCase() === 'BLOCKED';
      var badge = isBlk ? '局部受阻' : (it.is_transfer_order ? (it.order_status || '调拨单') : '畅通');
      var badgeColor = isBlk ? '#dc2626' : '#059669';
      return '<button type="button" class="gs-ap-btn" data-ap-search-idx="' + idx + '" style="flex-direction:column;align-items:flex-start;gap:2px;padding:7px 9px;' + (isPicked ? 'border-color:var(--accent);background:var(--accent-soft);' : '') + '">' +
        '<div style="width:100%;display:flex;justify-content:space-between;gap:6px;font-size:11.5px;font-weight:600;color:var(--title);text-align:left;">' +
          '<span>' + escapeHtml(it.route_name) + '</span>' +
          '<span style="color:' + badgeColor + ';font-size:10px;white-space:nowrap;">' + escapeHtml(badge) + '</span>' +
        '</div>' +
        '<div style="font-size:10.5px;color:var(--muted);">' + escapeHtml(it.mode || '铁路') + (it.base_hours ? (' · 约 ' + escapeHtml(it.base_hours) + 'h') : '') + '</div>' +
      '</button>';
    }).join('');
    var btns = listEl.querySelectorAll('[data-ap-search-idx]');
    for (var i = 0; i < btns.length; i++) {
      btns[i].addEventListener('click', function () {
        var idx = Number(this.getAttribute('data-ap-search-idx'));
        var picked = items[idx];
        if (!picked) return;
        state.routeSearch.pickedRoute = picked;
        if (picked.from_warehouse_id) state.form.from_warehouse_id = Number(picked.from_warehouse_id);
        if (picked.to_warehouse_id) state.form.to_warehouse_id = Number(picked.to_warehouse_id);
        if (picked.start_node) state.form.start = picked.start_node;
        if (picked.end_node) state.form.end = picked.end_node;
        if (picked.mode) state.form.transport_mode = picked.mode;
        populateWarehouseSelects();
        var modeSel = overlayEl.querySelector('#gsApModeSelect');
        if (modeSel && picked.mode) modeSel.value = picked.mode;
        renderRouteSearchResults();
        renderActiveMap();
        if (picked.from_warehouse_id && picked.to_warehouse_id && picked.from_warehouse_id !== picked.to_warehouse_id) {
          fetchPlan();
        }
      });
    }
  }

  function getActiveRisks() {
    var risks = (state.mapData && Array.isArray(state.mapData.risks)) ? state.mapData.risks : [];
    return risks.filter(function (r) {
      return r && (r.is_active === true || r.is_active === 1 || r.is_active === '1');
    });
  }

  function updateHeaderStatus() {
    if (!overlayEl) return;
    var modePill = overlayEl.querySelector('#gsApModePill');
    var notice = overlayEl.querySelector('#gsApNotice');
    var riskPill = overlayEl.querySelector('#gsApRiskPill');
    var simStatus = overlayEl.querySelector('#gsApSimStatus');

    if (modePill) {
      modePill.textContent = state.engine === 'amap' ? '高德 JS API 2.0 实时地图' : '高精度矢量离线规划视图';
    }
    if (notice) {
      notice.hidden = state.engine === 'amap';
    }

    var activeRisks = getActiveRisks();
    var routes = (state.mapData && Array.isArray(state.mapData.routes)) ? state.mapData.routes : [];
    var blockedCount = routes.filter(function (rt) {
      return rt && String(rt.status || '').toUpperCase() === 'BLOCKED';
    }).length;

    if (riskPill) {
      if (activeRisks.length > 0) {
        riskPill.classList.remove('gs-ap-safe');
        riskPill.textContent = '预警激活 ' + activeRisks.length + ' 处 · 受阻干线 ' + blockedCount + ' 条';
      } else {
        riskPill.classList.add('gs-ap-safe');
        riskPill.textContent = '海陆干线常态畅通';
      }
    }

    if (simStatus) {
      if (activeRisks.length > 0) {
        var names = activeRisks.map(function (r) { return r.region_name; }).slice(0, 4).join('、');
        simStatus.innerHTML = '<strong style="color:#dc2626;">风险联动生效中：</strong>' + escapeHtml(names) +
          '（共阻断 <b>' + blockedCount + '</b> 条海陆干线，右侧已自动生成避险路径）';
      } else {
        simStatus.textContent = '当前无激活模拟灾害，所有海运与铁路干线处于常态运行。';
      }
    }
  }

  function renderPlanComparison() {
    if (!overlayEl) return;
    var box = overlayEl.querySelector('#gsApPlanCompare');
    var meta = overlayEl.querySelector('#gsApPlanMeta');
    if (!box) return;

    if (state.busyPlan) {
      box.innerHTML = '<div class="gs-ap-plan-card" style="color:var(--muted);">正在结合海陆实时气象风险计算最优避险路径…</div>';
      return;
    }

    var plan = state.planData;
    if (!plan) {
      box.innerHTML = '<div class="gs-ap-plan-card" style="color:var(--muted);">请选择起点与终点后点击计算路径。</div>';
      return;
    }

    var orig = plan.original_plan;
    var rec = plan.recommended_plan;
    var hasRisk = !!plan.has_active_risk;

    if (meta) {
      meta.textContent = hasRisk ? '已触发动态避险切换' : '常态最优方案';
    }

    var cards = [];
    if (orig) {
      var origBlocked = String(orig.status || '').toUpperCase() === 'BLOCKED' || !!orig.risk_warning;
      var affected = normalizeArray(orig.affected_regions).join('、');
      var delayHours = Math.max(0, (Number(orig.estimated_hours) || 0) - (Number(orig.base_hours) || 0));
      cards.push([
        '<div class="gs-ap-plan-card' + (origBlocked ? ' gs-ap-plan-blocked' : '') + '">',
        '  <div class="gs-ap-plan-head">',
        '    <span class="gs-ap-plan-tag ' + (origBlocked ? 'gs-ap-tag-red' : 'gs-ap-tag-blue') + '">原规划路线</span>',
        '    <span class="gs-ap-plan-tag ' + (origBlocked ? 'gs-ap-tag-red' : 'gs-ap-tag-green') + '">' + (origBlocked ? '受阻停航/延误' : '常态畅通') + '</span>',
        '  </div>',
        '  <div class="gs-ap-plan-name">' + escapeHtml(orig.name || '原海铁联运方案') + '</div>',
        '  <div class="gs-ap-plan-metrics">',
        '    <span>方式：<b>' + escapeHtml(modeLabel(orig.mode)) + '</b></span>',
        '    <span>基准：<b>' + escapeHtml(orig.base_hours || '--') + 'h</b></span>',
        '    <span>预计：<b>' + escapeHtml(orig.estimated_hours || orig.base_hours || '--') + 'h</b>' + (delayHours > 0 ? (' (+' + delayHours + 'h延误)') : '') + '</span>',
        '  </div>',
        origBlocked ? (
          '<div class="gs-ap-plan-warn">' +
            '<b>风险来源：</b>' + escapeHtml(orig.risk_warning || '途经气象高危预警区，运力受阻') +
            (affected ? ('<br><b>受阻区段：</b>' + escapeHtml(affected)) : '') +
          '</div>'
        ) : '',
        '</div>'
      ].join(''));
    }

    if (rec) {
      var saved = Number(rec.hours_saved) || 0;
      cards.push([
        '<div class="gs-ap-plan-card gs-ap-plan-recommended">',
        '  <div class="gs-ap-plan-head">',
        '    <span class="gs-ap-plan-tag gs-ap-tag-green">避险推荐方案</span>',
        saved > 0 ? ('<span class="gs-ap-plan-tag gs-ap-tag-green">节省 ' + escapeHtml(saved) + ' 小时</span>') : '<span class="gs-ap-plan-tag gs-ap-tag-green">推荐采纳</span>',
        '  </div>',
        '  <div class="gs-ap-plan-name">' + escapeHtml(rec.name || '陆路铁路避险方案') + '</div>',
        '  <div class="gs-ap-plan-metrics">',
        '    <span>方式：<b>' + escapeHtml(modeLabel(rec.mode)) + '</b></span>',
        '    <span>预计耗时：<b>' + escapeHtml(rec.estimated_hours || rec.base_hours || '--') + 'h</b></span>',
        '    <span>状态：<b>畅通可发</b></span>',
        '  </div>',
        '  <div class="gs-ap-plan-reason"><b>避险依据：</b>' + escapeHtml(rec.reason || '自动绕开受灾预警区段，保障北粮南运按期交付。') + '</div>',
        '</div>'
      ].join(''));
    }

    box.innerHTML = cards.join('') || '<div class="gs-ap-plan-card" style="color:var(--muted);">暂无匹配规划方案</div>';
  }

  function renderReceipt() {
    if (!overlayEl) return;
    var wrap = overlayEl.querySelector('#gsApReceiptWrap');
    if (!wrap) return;
    var rec = state.receipt;
    if (!rec) {
      wrap.innerHTML = '';
      return;
    }
    var cls = rec.type === 'ok' ? 'gs-ap-receipt-ok' : (rec.type === 'warn' ? 'gs-ap-receipt-warn' : 'gs-ap-receipt-err');
    var linesHtml = (rec.lines || []).map(function (ln) {
      return '<div>' + ln + '</div>';
    }).join('');
    var loginBtnHtml = rec.showLoginBtn
      ? '<button type="button" class="gs-ap-login-btn" id="gsApGoLoginBtn">前往登录（切换全局调度员）</button>'
      : '';
    wrap.innerHTML = [
      '<div class="gs-ap-receipt ' + cls + '">',
      '  <div class="gs-ap-receipt-title">' + escapeHtml(rec.title) + '</div>',
      linesHtml,
      loginBtnHtml,
      '</div>'
    ].join('');

    var goLogin = wrap.querySelector('#gsApGoLoginBtn');
    if (goLogin) {
      goLogin.addEventListener('click', function () {
        close();
        openMainSidebarLogin();
      });
    }
  }

  function openMainSidebarLogin() {
    var sidebarPanel = document.getElementById('sidebarPanel');
    var sidebarBtn = document.getElementById('sidebarBtn');
    var isHidden = sidebarPanel && (sidebarPanel.getAttribute('aria-hidden') === 'true' || !sidebarPanel.classList.contains('is-open'));
    if (sidebarBtn && isHidden) {
      sidebarBtn.click();
    }
    setTimeout(function () {
      var loginAccount = document.getElementById('loginAccount');
      var loginCard = document.getElementById('loginCard');
      var loginHint = document.getElementById('loginHint');
      if (loginHint) {
        loginHint.textContent = '下发应急调拨单需全局调度员账号：dispatch / dispatch123';
      }
      if (loginCard) {
        loginCard.classList.remove('is-error');
        void loginCard.offsetWidth;
        loginCard.classList.add('is-error');
      }
      if (loginAccount && !loginAccount.closest('[hidden]')) {
        loginAccount.focus();
      }
    }, 120);
  }

  // =========================================================================
  // Offline Interactive SVG Vector Map Renderer
  // =========================================================================
  function showTooltip(ev, html) {
    if (!overlayEl) return;
    var tip = overlayEl.querySelector('#gsApTooltip');
    var stage = overlayEl.querySelector('#gsApStage');
    if (!tip || !stage) return;
    tip.innerHTML = html;
    tip.classList.add('gs-ap-show');
    positionTooltip(ev);
  }

  function positionTooltip(ev) {
    if (!overlayEl || !ev) return;
    var tip = overlayEl.querySelector('#gsApTooltip');
    var stage = overlayEl.querySelector('#gsApStage');
    if (!tip || !stage || !tip.classList.contains('gs-ap-show')) return;
    var rect = stage.getBoundingClientRect();
    var x = ev.clientX - rect.left + 14;
    var y = ev.clientY - rect.top + 14;
    if (x + tip.offsetWidth + 12 > rect.width) x = Math.max(8, x - tip.offsetWidth - 28);
    if (y + tip.offsetHeight + 12 > rect.height) y = Math.max(8, y - tip.offsetHeight - 28);
    tip.style.left = x + 'px';
    tip.style.top = y + 'px';
  }

  function hideTooltip() {
    if (!overlayEl) return;
    var tip = overlayEl.querySelector('#gsApTooltip');
    if (tip) tip.classList.remove('gs-ap-show');
  }

  function applySvgTransform() {
    if (!overlayEl) return;
    var g = overlayEl.querySelector('#gsApViewport');
    if (!g) return;
    var cx = PROJ.width / 2;
    var cy = PROJ.height / 2;
    var s = state.view.scale;
    var tx = state.view.tx;
    var ty = state.view.ty;
    g.setAttribute('transform', 'translate(' + (cx + tx) + ',' + (cy + ty) + ') scale(' + s + ') translate(' + (-cx) + ',' + (-cy) + ')');
  }

  function renderVectorMap() {
    if (!overlayEl) return;
    var host = overlayEl.querySelector('#gsApVectorHost');
    var amapHost = overlayEl.querySelector('#gsApAmapHost');
    if (!host) return;
    if (amapHost) amapHost.hidden = true;
    host.hidden = false;

    var night = isNightTheme();
    var landFill = night ? '#122f44' : '#d8ece5';
    var landStroke = night ? 'rgba(100,200,255,.26)' : 'rgba(45,91,99,.36)';
    var seaFill = night ? 'rgba(14,116,144,.22)' : 'rgba(14,116,144,.12)';
    var seaStroke = night ? 'rgba(56,189,248,.48)' : 'rgba(14,116,144,.48)';
    var riskFill = 'rgba(239, 68, 68, 0.17)';
    var riskStroke = '#dc2626';

    var activeRisks = getActiveRisks();
    var activeRiskByName = {};
    for (var r = 0; r < activeRisks.length; r++) {
      activeRiskByName[activeRisks[r].region_name] = activeRisks[r];
    }

    var features = (state.geoData && Array.isArray(state.geoData.features)) ? state.geoData.features : [];
    var landPaths = [];
    var seaPaths = [];

    for (var i = 0; i < features.length; i++) {
      var f = features[i];
      if (!f || !f.geometry) continue;
      var props = f.properties || {};
      var name = props.name || '';
      var isSea = props.regionType === 'SEA' || isSeaName(name);
      var risk = activeRiskByName[name];
      var d = geometryToSvgPath(f.geometry);
      if (!d) continue;

      if (isSea) {
        if (!state.layers.riskZones) continue;
        var fill = risk ? riskFill : seaFill;
        var stroke = risk ? riskStroke : seaStroke;
        var sw = risk ? 2 : 1.1;
        var dash = risk ? 'none' : '5 4';
        var cp = Array.isArray(props.cp) && props.cp.length >= 2 ? projectLonLat(props.cp[0], props.cp[1]) : null;
        seaPaths.push(
          '<path d="' + d + '" fill="' + fill + '" stroke="' + stroke + '" stroke-width="' + sw + '" stroke-dasharray="' + dash + '" vector-effect="non-scaling-stroke" data-tip-type="region" data-tip-name="' + escapeHtml(name) + '" style="cursor:pointer;transition:fill .25s ease;" />'
        );
        if (cp) {
          seaPaths.push(
            '<text x="' + cp[0] + '" y="' + cp[1] + '" text-anchor="middle" fill="' + (risk ? '#dc2626' : (night ? '#7dd3fc' : '#0e7490')) + '" font-size="11" font-weight="600" style="pointer-events:none;">' +
              escapeHtml(name) + (risk ? ' ⚠' : '') +
            '</text>'
          );
        }
      } else {
        var lFill = (state.layers.riskZones && risk) ? riskFill : landFill;
        var lStroke = (state.layers.riskZones && risk) ? riskStroke : landStroke;
        var lSw = (state.layers.riskZones && risk) ? 1.7 : 0.85;
        landPaths.push(
          '<path d="' + d + '" fill="' + lFill + '" stroke="' + lStroke + '" stroke-width="' + lSw + '" vector-effect="non-scaling-stroke" data-tip-type="region" data-tip-name="' + escapeHtml(name) + '" />'
        );
      }
    }

    // Background network & transfer routes (支持中英文 mode、逐段局部标红与选中高亮)
    function normVecMode(raw) {
      var s = String(raw || '').trim();
      var u = s.toUpperCase();
      if (s.indexOf('海') !== -1 || u === 'SEA') return 'SEA';
      if (s.indexOf('公') !== -1 || u === 'ROAD' || u === 'HIGHWAY') return 'ROAD';
      return 'RAIL';
    }
    var routes = (state.mapData && Array.isArray(state.mapData.routes)) ? state.mapData.routes : [];
    var routeSvg = [];
    for (var k = 0; k < routes.length; k++) {
      var rt = routes[k];
      if (!rt) continue;
      var mode = normVecMode(rt.mode);
      var isTr = !!rt.is_transfer_order;
      var segs = (Array.isArray(rt.segments) && rt.segments.length)
        ? rt.segments
        : [{ status: rt.status, path_coords: rt.path_coords }];

      for (var sIdx = 0; sIdx < segs.length; sIdx++) {
        var seg = segs[sIdx];
        var rd = coordsToPolylinePath(seg.path_coords);
        if (!rd) continue;
        var segBlocked = String(seg.status || '').toUpperCase() === 'BLOCKED';
        if (!segBlocked) {
          if (isTr && !state.layers.transfers) continue;
          if (!isTr && mode === 'SEA' && !state.layers.seaRoutes) continue;
          if (!isTr && mode === 'RAIL' && !state.layers.rail) continue;
          if (!isTr && mode === 'ROAD' && !state.layers.road) continue;
        }
        var rColor = segBlocked
          ? '#dc2626'
          : (isTr ? '#10b981' : (mode === 'SEA' ? (night ? '#38bdf8' : '#0284c7') : (mode === 'ROAD' ? '#d97706' : (night ? '#94a3b8' : '#334155'))));
        var rWidth = segBlocked ? 2.8 : (isTr ? 2.4 : 1.6);
        var rOpacity = segBlocked ? 0.92 : (isTr ? 0.88 : 0.65);
        var rDash = mode === 'SEA' ? '5 4' : (isTr && rt.order_status !== '运输中' ? '6 4' : 'none');
        routeSvg.push(
          '<path d="' + rd + '" fill="none" stroke="' + rColor + '" stroke-width="' + rWidth + '" stroke-opacity="' + rOpacity + '" stroke-dasharray="' + rDash + '" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" data-tip-type="route" data-route-idx="' + k + '" style="cursor:pointer;" />'
        );
      }
    }
    if (state.routeSearch && state.routeSearch.pickedRoute) {
      var pr = state.routeSearch.pickedRoute;
      var pSegs = (Array.isArray(pr.segments) && pr.segments.length) ? pr.segments : [{ status: pr.status, path_coords: pr.path_coords }];
      for (var ps = 0; ps < pSegs.length; ps++) {
        var pPath = coordsToPolylinePath(pSegs[ps].path_coords);
        if (!pPath) continue;
        var pBlk = String(pSegs[ps].status || '').toUpperCase() === 'BLOCKED';
        routeSvg.push(
          '<path d="' + pPath + '" fill="none" stroke="' + (pBlk ? '#dc2626' : '#0ea5e9') + '" stroke-width="4.2" stroke-opacity="0.95" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" />'
        );
      }
    }

    // Highlighted Original Plan vs Recommended Plan
    var planSvg = [];
    if (state.planData) {
      var orig = state.planData.original_plan;
      var rec = state.planData.recommended_plan;
      if (orig) {
        var origPath = coordsToPolylinePath(orig.path_coords);
        if (origPath) {
          var origBlocked = String(orig.status || '').toUpperCase() === 'BLOCKED' || !!orig.risk_warning;
          var origColor = origBlocked ? '#dc2626' : '#0284c7';
          planSvg.push(
            '<path d="' + origPath + '" fill="none" stroke="' + origColor + '" stroke-width="6.5" stroke-opacity="0.22" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" />'
          );
          planSvg.push(
            '<path d="' + origPath + '" class="gs-ap-route-flow" fill="none" stroke="' + origColor + '" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" data-tip-type="plan" data-plan-kind="original" style="cursor:pointer;" />'
          );
        }
      }
      if (rec) {
        var recPath = coordsToPolylinePath(rec.path_coords);
        if (recPath) {
          planSvg.push(
            '<path d="' + recPath + '" fill="none" stroke="#10b981" stroke-width="8" stroke-opacity="0.24" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" />'
          );
          planSvg.push(
            '<path d="' + recPath + '" class="gs-ap-route-rec-flow" fill="none" stroke="#10b981" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" data-tip-type="plan" data-plan-kind="recommended" style="cursor:pointer;" />'
          );
        }
      }
    }

    // Warehouse markers
    var whSvg = [];
    if (state.layers.warehouses) {
      var whList = (state.mapData && Array.isArray(state.mapData.warehouses) && state.mapData.warehouses.length)
        ? state.mapData.warehouses
        : state.warehouses;
      for (var w = 0; w < whList.length; w++) {
        var wh = whList[w];
        if (!wh) continue;
        var lng = Number(wh.lng);
        var lat = Number(wh.lat);
        if (!isFinite(lng) || !isFinite(lat) || lng < 72 || lng > 136 || lat < 16 || lat > 55) continue;
        var pt = projectLonLat(lng, lat);
        var isStart = Number(wh.id) === Number(state.form.from_warehouse_id);
        var isEnd = Number(wh.id) === Number(state.form.to_warehouse_id);
        var dotColor = isStart ? '#f59e0b' : (isEnd ? '#10b981' : (night ? '#64ffc8' : '#2d5b63'));
        var rSize = (isStart || isEnd) ? 6.5 : 4.5;
        var shortName = String(wh.name || '').replace(/国家粮食储备|粮食储备|中转库|储备枢纽/g, '');
        if (shortName.length > 9) shortName = shortName.slice(0, 9);
        whSvg.push(
          '<g data-tip-type="warehouse" data-wh-idx="' + w + '" style="cursor:pointer;">' +
            ((isStart || isEnd) ? '<circle cx="' + pt[0] + '" cy="' + pt[1] + '" r="11" fill="' + dotColor + '" fill-opacity="0.22" />' : '') +
            '<circle cx="' + pt[0] + '" cy="' + pt[1] + '" r="' + rSize + '" fill="' + dotColor + '" stroke="' + (night ? '#0a0e1a' : '#ffffff') + '" stroke-width="1.6" />' +
            '<text x="' + (pt[0] + 9) + '" y="' + (pt[1] + 4) + '" fill="' + (night ? '#e2e8f0' : '#0f172a') + '" font-size="10.5" font-weight="' + ((isStart || isEnd) ? '700' : '500') + '">' +
              escapeHtml(isStart ? ('起·' + shortName) : (isEnd ? ('终·' + shortName) : shortName)) +
            '</text>' +
          '</g>'
        );
      }
    }

    host.innerHTML = [
      '<svg class="gs-ap-svg" id="gsApSvgCanvas" viewBox="0 0 ' + PROJ.width + ' ' + PROJ.height + '" preserveAspectRatio="xMidYMid meet">',
      '  <g id="gsApViewport">',
      '    <g id="gsApLandLayer">' + landPaths.join('') + '</g>',
      '    <g id="gsApSeaLayer">' + seaPaths.join('') + '</g>',
      '    <g id="gsApRouteLayer">' + routeSvg.join('') + '</g>',
      '    <g id="gsApPlanLayer">' + planSvg.join('') + '</g>',
      '    <g id="gsApWhLayer">' + whSvg.join('') + '</g>',
      '  </g>',
      '</svg>'
    ].join('');

    applySvgTransform();
    bindSvgInteractions(host);
  }

  function bindSvgInteractions(host) {
    var svg = host.querySelector('#gsApSvgCanvas');
    if (!svg) return;

    svg.addEventListener('wheel', function (ev) {
      ev.preventDefault();
      var factor = ev.deltaY < 0 ? 1.15 : (1 / 1.15);
      state.view.scale = Math.max(0.75, Math.min(4.8, state.view.scale * factor));
      applySvgTransform();
    }, { passive: false });

    svg.addEventListener('mousedown', function (ev) {
      panState.active = true;
      panState.startX = ev.clientX;
      panState.startY = ev.clientY;
      panState.origTx = state.view.tx;
      panState.origTy = state.view.ty;
      svg.classList.add('gs-ap-is-panning');
    });

    svg.addEventListener('mousemove', function (ev) {
      if (panState.active) {
        var rect = svg.getBoundingClientRect();
        var ratio = PROJ.width / Math.max(1, rect.width);
        state.view.tx = panState.origTx + (ev.clientX - panState.startX) * ratio;
        state.view.ty = panState.origTy + (ev.clientY - panState.startY) * ratio;
        applySvgTransform();
        return;
      }

      var target = ev.target && ev.target.closest ? ev.target.closest('[data-tip-type]') : null;
      if (!target) {
        hideTooltip();
        return;
      }
      var tipType = target.getAttribute('data-tip-type');
      var html = buildVectorTooltipHtml(tipType, target);
      if (html) showTooltip(ev, html);
      else hideTooltip();
    });

    svg.addEventListener('mouseup', function () {
      panState.active = false;
      svg.classList.remove('gs-ap-is-panning');
    });

    svg.addEventListener('mouseleave', function () {
      panState.active = false;
      svg.classList.remove('gs-ap-is-panning');
      hideTooltip();
    });
  }

  function buildVectorTooltipHtml(tipType, target) {
    if (tipType === 'region') {
      var name = target.getAttribute('data-tip-name') || '';
      var activeRisks = getActiveRisks();
      var risk = null;
      for (var i = 0; i < activeRisks.length; i++) {
        if (activeRisks[i].region_name === name) { risk = activeRisks[i]; break; }
      }
      if (risk) {
        return '<b>' + escapeHtml(name) + '</b><br><span style="color:#fca5a5;">⚠ ' +
          escapeHtml(risk.risk_type || '气象') + escapeHtml(risk.risk_level || '') + '色预警</span><br>' +
          escapeHtml(risk.risk_desc || '气象异常预警中');
      }
      return '<b>' + escapeHtml(name) + '</b><br><span style="opacity:.75;">当前气象常态畅通</span>';
    }

    if (tipType === 'route') {
      var idx = Number(target.getAttribute('data-route-idx'));
      var rt = state.mapData && state.mapData.routes && state.mapData.routes[idx];
      if (!rt) return '';
      var isBlocked = String(rt.status || '').toUpperCase() === 'BLOCKED';
      var out = '<b>' + escapeHtml(rt.route_name) + '</b> (' + escapeHtml(modeLabel(rt.mode)) + ')<br>' +
        '状态：' + (isBlocked ? '<span style="color:#fca5a5;font-weight:600;">阻断停运</span>' : '<span style="color:#6ee7b7;">畅通</span>');
      if (isBlocked) {
        out += '<br>风险来源：' + escapeHtml(rt.risk_source || '极端气象预警');
        if (rt.alternative_advice) out += '<br>替代建议：' + escapeHtml(rt.alternative_advice);
      }
      return out;
    }

    if (tipType === 'plan' && state.planData) {
      var kind = target.getAttribute('data-plan-kind');
      var pl = kind === 'recommended' ? state.planData.recommended_plan : state.planData.original_plan;
      if (!pl) return '';
      if (kind === 'recommended') {
        return '<b style="color:#6ee7b7;">避险推荐：' + escapeHtml(pl.name) + '</b><br>' +
          '方式：' + escapeHtml(modeLabel(pl.mode)) + ' · 预计 ' + escapeHtml(pl.estimated_hours || pl.base_hours) + 'h<br>' +
          escapeHtml(pl.reason || '');
      }
      return '<b style="color:#fca5a5;">原规划：' + escapeHtml(pl.name) + '</b><br>' +
        '方式：' + escapeHtml(modeLabel(pl.mode)) + ' · 预计 ' + escapeHtml(pl.estimated_hours || pl.base_hours) + 'h' +
        (pl.risk_warning ? ('<br>' + escapeHtml(pl.risk_warning)) : '');
    }

    if (tipType === 'warehouse') {
      var wIdx = Number(target.getAttribute('data-wh-idx'));
      var whList = (state.mapData && state.mapData.warehouses && state.mapData.warehouses.length)
        ? state.mapData.warehouses
        : state.warehouses;
      var wh = whList[wIdx];
      if (!wh) return '';
      return '<b>' + escapeHtml(wh.name) + '</b>' +
        (wh.address ? ('<br><span style="opacity:.75;">' + escapeHtml(wh.address) + '</span>') : '') +
        (wh.total_stock !== undefined ? ('<br>库存：' + Math.round(Number(wh.total_stock) || 0).toLocaleString('zh-CN') + ' 吨') : '');
    }
    return '';
  }

  // =========================================================================
  // AMap JS API 2.0 Renderer (when valid AMAP_KEY is provided)
  // =========================================================================
  function clearAmapOverlays() {
    if (amapInstance && amapOverlays.length) {
      try { amapInstance.remove(amapOverlays); } catch (e) {}
    }
    amapOverlays = [];
  }

  function renderAmapLayers() {
    if (!amapInstance || !global.AMap) return;
    clearAmapOverlays();

    var AMap = global.AMap;
    var activeRisks = getActiveRisks();
    var activeRiskByName = {};
    for (var r = 0; r < activeRisks.length; r++) {
      activeRiskByName[activeRisks[r].region_name] = activeRisks[r];
    }

    // 1. Sea & land risk polygons
    if (state.layers.riskZones && state.geoData && Array.isArray(state.geoData.features)) {
      var features = state.geoData.features;
      for (var i = 0; i < features.length; i++) {
        var f = features[i];
        var props = (f && f.properties) || {};
        var name = props.name || '';
        var isSea = props.regionType === 'SEA' || isSeaName(name);
        var risk = activeRiskByName[name];
        if (!isSea && !risk) continue;
        var geom = f.geometry;
        if (!geom || !geom.coordinates) continue;
        var rings = geom.type === 'Polygon' ? [geom.coordinates[0]] : (
          geom.type === 'MultiPolygon' ? geom.coordinates.map(function (p) { return p[0]; }) : []
        );
        for (var rg = 0; rg < rings.length; rg++) {
          if (!Array.isArray(rings[rg]) || rings[rg].length < 3) continue;
          var poly = new AMap.Polygon({
            path: rings[rg],
            fillColor: risk ? '#ef4444' : '#0284c7',
            fillOpacity: risk ? 0.18 : 0.10,
            strokeColor: risk ? '#dc2626' : '#0ea5e9',
            strokeWeight: risk ? 2 : 1.2,
            strokeStyle: risk ? 'solid' : 'dashed'
          });
          amapOverlays.push(poly);
        }
      }
    }

    // 2. Network & transfer routes (支持逐段局部标红与中文运输方式)
    function normApMode(raw) {
      var s = String(raw || '').trim();
      var u = s.toUpperCase();
      if (s.indexOf('海') !== -1 || u === 'SEA') return 'SEA';
      if (s.indexOf('公') !== -1 || u === 'ROAD' || u === 'HIGHWAY') return 'ROAD';
      return 'RAIL';
    }
    var routes = (state.mapData && Array.isArray(state.mapData.routes)) ? state.mapData.routes : [];
    for (var k = 0; k < routes.length; k++) {
      var rt = routes[k];
      var mode = normApMode(rt.mode);
      var isTr = !!rt.is_transfer_order;
      var segs = (Array.isArray(rt.segments) && rt.segments.length)
        ? rt.segments
        : [{ status: rt.status, path_coords: rt.path_coords }];

      for (var sIdx = 0; sIdx < segs.length; sIdx++) {
        var seg = segs[sIdx];
        var pts = parseCoords(seg.path_coords);
        if (pts.length < 2) continue;
        var segBlocked = String(seg.status || '').toUpperCase() === 'BLOCKED';
        if (!segBlocked) {
          if (isTr && !state.layers.transfers) continue;
          if (!isTr && mode === 'SEA' && !state.layers.seaRoutes) continue;
          if (!isTr && mode === 'RAIL' && !state.layers.rail) continue;
          if (!isTr && mode === 'ROAD' && !state.layers.road) continue;
        }
        var strokeColor = segBlocked
          ? '#dc2626'
          : (isTr ? '#10b981' : (mode === 'SEA' ? '#0284c7' : (mode === 'ROAD' ? '#d97706' : '#334155')));
        var line = new AMap.Polyline({
          path: pts,
          strokeColor: strokeColor,
          strokeWeight: segBlocked ? 3.5 : (isTr ? 3.0 : 2.2),
          strokeOpacity: segBlocked ? 0.94 : (isTr ? 0.9 : 0.72),
          strokeStyle: mode === 'SEA' ? 'dashed' : 'solid'
        });
        amapOverlays.push(line);
      }
    }

    // 2b. Highlight picked route from search list
    if (state.routeSearch && state.routeSearch.pickedRoute) {
      var pr = state.routeSearch.pickedRoute;
      var pSegs = (Array.isArray(pr.segments) && pr.segments.length)
        ? pr.segments
        : [{ status: pr.status, path_coords: pr.path_coords }];
      for (var ps = 0; ps < pSegs.length; ps++) {
        var pPts = parseCoords(pSegs[ps].path_coords);
        if (pPts.length < 2) continue;
        var pBlk = String(pSegs[ps].status || '').toUpperCase() === 'BLOCKED';
        amapOverlays.push(new AMap.Polyline({
          path: pPts,
          strokeColor: pBlk ? '#dc2626' : '#0ea5e9',
          strokeWeight: 5.5,
          strokeOpacity: 0.96,
          showDir: true
        }));
      }
    }

    // 3. Original & Recommended plan highlights
    if (state.planData) {
      var orig = state.planData.original_plan;
      var rec = state.planData.recommended_plan;
      if (orig) {
        var oPts = parseCoords(orig.path_coords);
        if (oPts.length >= 2) {
          var oBlocked = String(orig.status || '').toUpperCase() === 'BLOCKED' || !!orig.risk_warning;
          amapOverlays.push(new AMap.Polyline({
            path: oPts,
            strokeColor: oBlocked ? '#dc2626' : '#0284c7',
            strokeWeight: 5,
            strokeOpacity: 0.9,
            strokeStyle: 'dashed'
          }));
        }
      }
      if (rec) {
        var rPts = parseCoords(rec.path_coords);
        if (rPts.length >= 2) {
          amapOverlays.push(new AMap.Polyline({
            path: rPts,
            strokeColor: '#10b981',
            strokeWeight: 5.5,
            strokeOpacity: 0.96
          }));
        }
      }
    }

    // 4. Warehouses
    if (state.layers.warehouses) {
      var whList = (state.mapData && state.mapData.warehouses && state.mapData.warehouses.length)
        ? state.mapData.warehouses
        : state.warehouses;
      for (var w = 0; w < whList.length; w++) {
        var wh = whList[w];
        var lng = Number(wh.lng);
        var lat = Number(wh.lat);
        if (!isFinite(lng) || !isFinite(lat) || lng < 72 || lng > 136 || lat < 16 || lat > 55) continue;
        var marker = new AMap.Marker({
          position: [lng, lat],
          title: wh.name,
          label: {
            content: '<div style="padding:2px 6px;border-radius:4px;font-size:11px;background:rgba(15,23,42,.85);color:#fff;">' + escapeHtml(wh.name) + '</div>',
            direction: 'right'
          }
        });
        amapOverlays.push(marker);
      }
    }

    if (amapOverlays.length) {
      amapInstance.add(amapOverlays);
    }
  }

  function initMapEngine() {
    var amapHost = overlayEl.querySelector('#gsApAmapHost');
    var vectorHost = overlayEl.querySelector('#gsApVectorHost');

    if (isValidAmapKey() && !state.amapFailed) {
      return loadAmapScript()
        .then(function (AMap) {
          state.engine = 'amap';
          state.amapReady = true;
          if (vectorHost) vectorHost.hidden = true;
          if (amapHost) amapHost.hidden = false;
          if (!amapInstance) {
            amapInstance = new AMap.Map(amapHost, {
              zoom: 4.6,
              center: [117.5, 34.5],
              mapStyle: isNightTheme() ? 'amap://styles/darkblue' : 'amap://styles/whitesmoke',
              viewMode: '2D'
            });
          }
          updateHeaderStatus();
          renderAmapLayers();
        })
        .catch(function () {
          state.amapFailed = true;
          state.engine = 'vector';
          updateHeaderStatus();
          renderVectorMap();
        });
    }

    state.engine = 'vector';
    updateHeaderStatus();
    renderVectorMap();
    return Promise.resolve();
  }

  function renderActiveMap() {
    if (state.engine === 'amap' && amapInstance) {
      renderAmapLayers();
    } else {
      renderVectorMap();
    }
  }

  // =========================================================================
  // Backend API Calls
  // =========================================================================
  function fetchMapData() {
    return fetch('/api/v1/supply/map-data?level=national&region=' + encodeURIComponent('全国'), {
      headers: authHeaders(false)
    })
      .then(function (r) { return r.json(); })
      .then(function (json) {
        if (json && json.code === 200 && json.data) {
          state.mapData = json.data;
          if (Array.isArray(json.data.warehouses) && json.data.warehouses.length) {
            state.warehouses = json.data.warehouses;
            populateWarehouseSelects();
          }
        }
        updateHeaderStatus();
        renderActiveMap();
      })
      .catch(function () {
        updateHeaderStatus();
        renderActiveMap();
      });
  }

  function fetchPlan() {
    state.busyPlan = true;
    renderPlanComparison();

    var payload = {
      start: state.form.start,
      end: state.form.end,
      from_warehouse_id: state.form.from_warehouse_id,
      to_warehouse_id: state.form.to_warehouse_id,
      grain_type: state.form.grain_type,
      quantity: state.form.quantity
    };

    return fetch('/api/v1/supply/plan', {
      method: 'POST',
      headers: authHeaders(true),
      body: JSON.stringify(payload)
    })
      .then(function (r) { return r.json(); })
      .then(function (json) {
        if (json && json.code === 200 && json.data) {
          state.planData = json.data;
          if (json.data.from_warehouse_id) state.form.from_warehouse_id = json.data.from_warehouse_id;
          if (json.data.to_warehouse_id) state.form.to_warehouse_id = json.data.to_warehouse_id;
          if (Array.isArray(json.data.warehouses) && json.data.warehouses.length) {
            state.warehouses = json.data.warehouses;
            populateWarehouseSelects();
          }
        }
      })
      .catch(function () {
        state.planData = null;
      })
      .finally(function () {
        state.busyPlan = false;
        renderPlanComparison();
        renderActiveMap();
      });
  }

  function simulateRisk(scenario, active) {
    if (state.busySim) return Promise.resolve();
    state.busySim = true;
    var simBtns = overlayEl ? overlayEl.querySelectorAll('[data-sim-scenario]') : [];
    for (var i = 0; i < simBtns.length; i++) simBtns[i].disabled = true;

    var body = {
      scenario: scenario || 'reset',
      active: active !== undefined ? !!active : (scenario !== 'reset')
    };

    return fetch('/api/v1/supply/simulate-risk', {
      method: 'POST',
      headers: authHeaders(true),
      body: JSON.stringify(body)
    })
      .then(function (r) { return r.json(); })
      .then(function (json) {
        if (json && json.code === 200) {
          global.dispatchEvent(new CustomEvent('gs:supply-risk-changed', { detail: json.data || {} }));
          if (global.GrainShieldDrilldown && typeof global.GrainShieldDrilldown.refresh === 'function') {
            global.GrainShieldDrilldown.refresh();
          }
        }
        return Promise.all([fetchMapData(), fetchPlan()]);
      })
      .catch(function () {
        return Promise.all([fetchMapData(), fetchPlan()]);
      })
      .finally(function () {
        state.busySim = false;
        for (var j = 0; j < simBtns.length; j++) simBtns[j].disabled = false;
      });
  }

  function findWarehouseName(id, fallback) {
    var list = state.warehouses || FALLBACK_WAREHOUSES;
    for (var i = 0; i < list.length; i++) {
      if (Number(list[i].id) === Number(id)) return list[i].name;
    }
    return fallback || ('粮库 #' + id);
  }

  function submitTransferOrder() {
    if (state.busyOrder) return;
    syncFormFromDom();

    var fromId = (state.planData && state.planData.from_warehouse_id) || state.form.from_warehouse_id;
    var toId = (state.planData && state.planData.to_warehouse_id) || state.form.to_warehouse_id;
    var grainType = state.form.grain_type || '玉米';
    var quantity = Number(state.form.quantity) || 1500;

    if (!fromId || !toId) {
      state.receipt = {
        type: 'err',
        title: '无法生成调拨单',
        lines: ['请先选择有效的调出起点粮库和调入终点粮库。']
      };
      renderReceipt();
      return;
    }
    if (Number(fromId) === Number(toId)) {
      state.receipt = {
        type: 'err',
        title: '起止粮库不能相同',
        lines: ['请选择不同的调出与调入粮库后再提交调拨单。']
      };
      renderReceipt();
      return;
    }

    var token = getAuthToken();
    var user = getCurrentUser();
    if (!token) {
      state.receipt = {
        type: 'warn',
        title: '需要全局调度员登录授权',
        lines: [
          '生成正式应急调拨单需要以 <b>全局调度员</b> 身份登录。',
          '演示账号：<b>dispatch</b> / 密码：<b>dispatch123</b>'
        ],
        showLoginBtn: true
      };
      renderReceipt();
      return;
    }

    state.busyOrder = true;
    var btn = overlayEl && overlayEl.querySelector('#gsApOrderBtn');
    if (btn) {
      btn.disabled = true;
      btn.textContent = '正在下发应急调拨单…';
    }

    fetch('/api/v1/transfers', {
      method: 'POST',
      headers: authHeaders(true),
      body: JSON.stringify({
        from_warehouse_id: Number(fromId),
        to_warehouse_id: Number(toId),
        grain_type: grainType,
        quantity: quantity,
        transport_mode: state.form.transport_mode || '自动匹配'
      })
    })
      .then(function (resp) {
        return resp.json().then(function (json) {
          return { httpStatus: resp.status, json: json };
        });
      })
      .then(function (pack) {
        var code = (pack.json && pack.json.code) || pack.httpStatus;
        if (code === 200 && pack.json && pack.json.data) {
          var d = pack.json.data;
          var orderNo = d.order_no || ('TR' + String(d.id || '0').padStart(6, '0'));
          var fromName = d.from_warehouse_name || findWarehouseName(fromId, state.form.start);
          var toName = d.to_warehouse_name || findWarehouseName(toId, state.form.end);
          var adoptedName = (state.planData && state.planData.recommended_plan && state.planData.recommended_plan.name) || '推荐避险路线';

          state.receipt = {
            type: 'ok',
            title: '应急调拨单已生成 · ' + orderNo,
            lines: [
              '调出粮库：<b>' + escapeHtml(fromName) + '</b>',
              '调入粮库：<b>' + escapeHtml(toName) + '</b>',
              '调拨物资：<b>' + escapeHtml(d.grain_type || grainType) + ' ' + escapeHtml(d.quantity || quantity) + ' 吨</b>',
              '采用方案：<b>' + escapeHtml(adoptedName) + '</b>'
            ]
          };
          renderReceipt();
          global.dispatchEvent(new CustomEvent('gs:transfer-created', { detail: d }));
          global.dispatchEvent(new CustomEvent('gs:transfer-changed', { detail: d }));
          if (global.GrainShieldDrilldown && typeof global.GrainShieldDrilldown.refresh === 'function') {
            global.GrainShieldDrilldown.refresh();
          }
          fetchMapData();
          return;
        }

        if (pack.httpStatus === 401 || pack.httpStatus === 403 || code === 401 || code === 403) {
          var currentRoleText = user && user.role ? ('当前已登录角色为 <b>' + escapeHtml(user.role) + '</b>，') : '';
          state.receipt = {
            type: 'warn',
            title: '当前账号无调拨下发权限',
            lines: [
              currentRoleText + '应急调拨单仅限 <b>全局调度员 (dispatch)</b> 下发。',
              '请切换登录账号：<b>dispatch / dispatch123</b> 后重试。'
            ],
            showLoginBtn: true
          };
          renderReceipt();
          return;
        }

        state.receipt = {
          type: 'err',
          title: '调拨单创建未通过',
          lines: [escapeHtml((pack.json && pack.json.msg) || '请检查调出粮库库存或参数后重试。')]
        };
        renderReceipt();
      })
      .catch(function () {
        state.receipt = {
          type: 'err',
          title: '请求异常',
          lines: ['无法连接调拨下单服务，请确认后端运行正常。']
        };
        renderReceipt();
      })
      .finally(function () {
        state.busyOrder = false;
        if (btn) {
          btn.disabled = false;
          btn.textContent = '采纳方案并生成调拨单';
        }
      });
  }

  function applyOpenOptions(options) {
    var opts = options || {};
    var reg = opts.region || '';

    if (opts.from_warehouse_id) state.form.from_warehouse_id = Number(opts.from_warehouse_id);
    if (opts.to_warehouse_id) state.form.to_warehouse_id = Number(opts.to_warehouse_id);
    if (opts.start) state.form.start = opts.start;
    if (opts.end) state.form.end = opts.end;
    if (opts.grain_type) state.form.grain_type = opts.grain_type;
    if (opts.quantity) state.form.quantity = Number(opts.quantity) || 1500;

    // Context-aware corridor selection when opened from a specific region card
    if (!opts.from_warehouse_id && !opts.to_warehouse_id && reg) {
      if (reg.indexOf('东海') !== -1 || reg.indexOf('上海') !== -1) {
        state.form.from_warehouse_id = 11;
        state.form.to_warehouse_id = 12;
        state.form.start = '营口港';
        state.form.end = '上海外高桥港';
      } else if (reg.indexOf('内蒙古') !== -1 || reg.indexOf('通辽') !== -1) {
        state.form.from_warehouse_id = 10;
        state.form.to_warehouse_id = 13;
        state.form.start = '通辽';
        state.form.end = '广州南沙港';
      } else {
        state.form.from_warehouse_id = 3;
        state.form.to_warehouse_id = 13;
        state.form.start = '哈尔滨';
        state.form.end = '广州南沙港';
      }
    }
  }

  function open(options) {
    injectStyle();
    ensureModalDom();
    applyOpenOptions(options);
    state.receipt = null;
    state.open = true;

    populateWarehouseSelects();
    renderReceipt();
    renderRouteSearchResults();
    overlayEl.classList.add('gs-ap-is-open');

    loadChinaGeo()
      .then(function () { return initMapEngine(); })
      .then(function () { return Promise.all([fetchMapData(), fetchPlan()]); });
  }

  function close() {
    state.open = false;
    if (overlayEl) {
      overlayEl.classList.remove('gs-ap-is-open');
    }
    hideTooltip();
  }

  function isOpen() {
    return !!state.open;
  }

  global.GrainShieldAmapPlanner = {
    open: open,
    close: close,
    isOpen: isOpen,
    simulateRisk: simulateRisk
  };
})(window);
