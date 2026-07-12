/**
 * figma_build.js — Airbnb Europe DWH dashboard backgrounds
 *
 * Builds the Figma pages `Foundations`, `Components`, and `Frames` for the eight
 * Power BI background frames. Run as a Figma plugin:
 *
 *   Plugins -> Development -> New plugin -> Figma design -> Empty
 *   replace code.js with this file; manifest editorType: ["figma"]
 *
 * Tokens:   design/tokens.md
 * Rects:    design/figma_handoff.md
 *
 * HARD RULE: this script draws NO data. Cards get a container and a title.
 * Every visual area is left empty for Power BI to overlay. No bars, bubbles,
 * scatter points, maps, numerals, table rows, or slicer values.
 *
 * Idempotent: on re-run it removes only nodes whose names it owns (prefixes in
 * OWNED) and rebuilds them. Anything you added under another name survives.
 */

// ---------------------------------------------------------------- tokens ----

const C = {
  canvas:       '#F9F9F7',
  surface:      '#FFFFFF',
  surfaceMuted: '#F4F3F0',
  ink:          '#1A1A1A',
  inkSecondary: '#52514E',
  inkMuted:     '#898781',
  border:       '#E1E0D9',
  historical:   '#14406F',
  historicalDk: '#0A2B57',
  current:      '#FF5A5F',
  context:      '#6B7A8F',
  amber:        '#EDA100',
  amberTint:    '#FDF5E0',
  seqMin:       '#CDE2FB',
  divCenter:    '#F0EFEC',
  statusGood:   '#0A7D0A',
  statusBad:    '#D03B3B',
};

const CANVAS_W = 1280, CANVAS_H = 720;
const HEADER_H = 64, FOOTER_H = 32, MARGIN = 24, GUTTER = 16;
const RADIUS = 8, CARD_PAD = 16;
const CONTENT_TOP = 88, CONTENT_BOTTOM = 664;

const FONT_REG  = { family: 'Inter', style: 'Regular' };
const FONT_SEMI = { family: 'Inter', style: 'Semi Bold' };

// Subtle elevation for the floating filter panel (a temporary overlay, so it
// reads as lifted above the page). The always-on card chrome stays shadowless.
const SHADOW = {
  type: 'DROP_SHADOW',
  color: { r: 0, g: 0, b: 0, a: 0.12 },
  offset: { x: 0, y: 8 },
  radius: 24,
  spread: 0,
  visible: true,
  blendMode: 'NORMAL',
};

const OWNED = ['frame_', 'overlay_', 'cmp_', 'sty_', 'fnd_'];

/** 12-column grid. Column width 88, pitch 104. */
const gx   = (n) => MARGIN + (n - 1) * 104;
const span = (a, b) => (b - a + 1) * 104 - GUTTER;

// Airbnb "Belo". viewBox 1991.3 x 2143.2 -> aspect 0.9292, NOT square.
const GLYPH_ASPECT = 1991.3 / 2143.2;
const GLYPH_SVG = `<svg viewBox="0 0 1991.3 2143.2" xmlns="http://www.w3.org/2000/svg"><path d="m1851.6 1735.6c-15 111.6-90.1 208.1-195.2 251-51.5 21.4-107.3 27.9-163.1 21.4-53.6-6.4-107.3-23.6-163-55.7-77.2-43-154.5-109.4-244.6-208.1 141.6-173.8 227.4-332.5 259.6-474.1 15-66.5 17.2-126.6 10.7-182.4-8.6-53.6-27.9-103-57.9-145.9-66.5-96.5-178.1-152.3-302.5-152.3s-236 57.9-302.5 152.3c-30 42.9-49.3 92.3-57.9 145.9-8.6 55.8-6.4 118 10.7 182.4 32.2 141.6 120.1 302.5 259.6 476.2-88 98.7-167.3 165.2-244.6 208.1-55.8 32.2-109.4 49.4-163 55.8-55.3 6.2-111.2-1.2-163-21.4-105.1-42.9-180.2-139.5-195.2-251-6.4-53.6-2.1-107.2 19.3-167.3 6.4-21.5 17.2-42.9 27.9-68.6 15-34.3 32.2-70.8 49.3-107.3l2.2-4.3c148-319.7 306.8-645.8 472-963.3l6.4-12.9c17.2-32.1 34.3-66.5 51.5-98.7 17.2-34.3 36.5-66.5 60.1-94.4 45.1-51.5 105.1-79.4 171.6-79.4s126.6 27.9 171.6 79.4c23.6 27.9 42.9 60.1 60.1 94.4 17.2 32.2 34.3 66.5 51.5 98.6l6.5 12.9c163 319.6 321.8 645.7 469.8 965.4v2.1c17.2 34.3 32.2 73 49.3 107.3 10.7 25.8 21.5 47.2 27.9 68.6 17.1 55.9 23.5 109.5 14.9 165.3zm-856-100.9c-115.8-145.9-190.9-283.2-216.7-399-10.7-49.4-12.9-92.3-6.4-130.9 4.3-34.3 17.2-64.4 34.3-90.1 40.8-57.9 109.4-94.4 188.8-94.4s150.2 34.4 188.8 94.4c17.2 25.8 30 55.8 34.3 90.1 6.4 38.6 4.3 83.7-6.4 130.9-25.7 113.7-100.8 251-216.7 399zm967.6-111.5c-10.7-25.7-21.5-53.6-32.2-77.2-17.2-38.6-34.3-75.1-49.4-109.4l-2.1-2.1c-148-321.8-306.8-647.9-474.1-969.7l-6.4-12.9c-17.2-32.2-34.3-66.5-51.5-100.8-21.5-38.6-42.9-79.4-77.2-118-68.7-85.9-167.4-133.1-272.5-133.1-107.3 0-203.8 47.2-274.7 128.7-32.2 38.6-55.8 79.4-77.2 118-17.2 34.3-34.3 68.6-51.5 100.8l-6.4 12.8c-165.2 321.8-326.1 647.9-474.1 969.7l-2.1 4.3c-15 34.3-32.2 70.8-49.4 109.4-11.5 25.4-22.2 51.2-32.2 77.2-27.9 79.4-36.5 154.5-25.8 231.7 23.6 160.9 130.9 296.1 278.9 356.1 55.8 23.6 113.7 34.3 173.8 34.3 17.2 0 38.6-2.1 55.8-4.3 70.8-8.6 143.7-32.1 214.5-72.9 88-49.3 171.6-120.1 266-223.1 94.4 103 180.2 173.8 266 223.1 70.8 40.8 143.7 64.3 214.5 72.9 17.2 2.2 38.6 4.3 55.8 4.3 60.1 0 120.1-10.7 173.8-34.3 150.2-60.1 255.3-197.4 278.9-356.1 17.2-75 8.6-150-19.2-229.4z"/></svg>`;

// --------------------------------------------------------------- helpers ----

function rgb(hex) {
  const h = hex.replace('#', '');
  return {
    r: parseInt(h.slice(0, 2), 16) / 255,
    g: parseInt(h.slice(2, 4), 16) / 255,
    b: parseInt(h.slice(4, 6), 16) / 255,
  };
}
const solid = (hex) => [{ type: 'SOLID', color: rgb(hex) }];

function rect(name, x, y, w, h, opts) {
  const o = opts || {};
  const r = figma.createRectangle();
  r.name = name;
  r.x = x; r.y = y;
  r.resize(w, h);
  r.fills = o.fill ? solid(o.fill) : [];
  if (o.stroke) {
    r.strokes = solid(o.stroke);
    r.strokeWeight = o.strokeWeight || 1;
    r.strokeAlign = 'INSIDE';
  } else {
    r.strokes = [];
  }
  if (o.radius !== undefined) r.cornerRadius = o.radius;
  if (o.constraints) r.constraints = o.constraints;
  return r;
}

function text(name, x, y, chars, opts) {
  const o = opts || {};
  const t = figma.createText();
  t.name = name;
  t.fontName = o.semi ? FONT_SEMI : FONT_REG;
  t.fontSize = o.size || 11;
  t.characters = chars;
  t.fills = solid(o.color || C.ink);
  t.x = x; t.y = y;
  if (o.width) {
    t.textAutoResize = 'HEIGHT';
    t.resize(o.width, t.height);
  } else {
    t.textAutoResize = 'WIDTH_AND_HEIGHT';
  }
  if (o.constraints) t.constraints = o.constraints;
  return t;
}

/** Bare Belo glyph, recoloured to the token coral, height-locked (aspect kept). */
function glyph(x, y, height) {
  const node = figma.createNodeFromSvg(GLYPH_SVG);
  node.name = 'img_Logo';
  node.resize(height * GLYPH_ASPECT, height);
  for (const child of node.findAll((n) => 'fills' in n)) {
    child.fills = solid(C.current);
    if ('strokes' in child) child.strokes = [];
  }
  node.x = x; node.y = y;
  return node;
}

function ensurePage(name) {
  let page = figma.root.children.find((p) => p.name === name);
  if (!page) {
    page = figma.createPage();
    page.name = name;
  }
  return page;
}

/** Remove only nodes this script owns, so hand-made work survives a re-run. */
function clearOwned(page) {
  for (const node of page.children.slice()) {
    if (OWNED.some((p) => node.name.startsWith(p))) node.remove();
  }
}

// ------------------------------------------------------------ foundations ---

async function buildFoundations(page) {
  // getLocalPaintStyles() is deprecated in newer plugin API versions.
  const styles = figma.getLocalPaintStylesAsync
    ? await figma.getLocalPaintStylesAsync()
    : figma.getLocalPaintStyles();
  for (const s of styles) {
    if (s.name.startsWith('sty_')) s.remove();
  }
  const swatches = [
    ['historical', C.historical], ['current', C.current], ['context', C.context],
    ['historical-dark', C.historicalDk], ['warning-amber', C.amber],
    ['status-good', C.statusGood], ['status-bad', C.statusBad],
    ['canvas', C.canvas], ['surface', C.surface], ['border-hairline', C.border],
    ['ink', C.ink], ['ink-secondary', C.inkSecondary], ['ink-muted', C.inkMuted],
  ];

  const frame = figma.createFrame();
  frame.name = 'fnd_Palette';
  frame.resize(1280, 220);
  frame.x = 0; frame.y = 0;
  frame.fills = solid(C.surface);
  frame.appendChild(text('fnd_Title', 24, 20, 'Design tokens — see design/tokens.md', { size: 20, semi: true }));

  swatches.forEach(([label, hex], i) => {
    const style = figma.createPaintStyle();
    style.name = 'sty_' + label;
    style.paints = solid(hex);

    const x = 24 + (i % 7) * 176;
    const y = 64 + Math.floor(i / 7) * 76;
    frame.appendChild(rect('fnd_sw_' + label, x, y, 160, 40, { fill: hex, radius: 6, stroke: C.border }));
    frame.appendChild(text('fnd_lb_' + label, x, y + 44, label + '  ' + hex, { size: 9, color: C.inkMuted }));
  });

  page.appendChild(frame);
}

// ------------------------------------------------------------- components ---

/** Card shell: surface + hairline + title + (hidden) caption. Resize-safe. */
function makeCardComponent(name, defaultTitle) {
  const c = figma.createComponent();
  c.name = name;
  c.resize(400, 200);
  c.fills = [];

  c.appendChild(rect('bg_Card', 0, 0, 400, 200, {
    fill: C.surface, radius: RADIUS, stroke: C.border,
    constraints: { horizontal: 'STRETCH', vertical: 'STRETCH' },
  }));

  const title = text('txt_CardTitle', CARD_PAD, 14, defaultTitle, {
    size: 13, semi: true, color: C.ink,
    constraints: { horizontal: 'MIN', vertical: 'MIN' },
  });
  c.appendChild(title);

  const cap = text('txt_CardCaption', CARD_PAD, 200 - 26, 'caption', {
    size: 10, color: C.inkMuted,
    constraints: { horizontal: 'MIN', vertical: 'MAX' },
  });
  cap.visible = false;
  c.appendChild(cap);

  return c;
}

function makeKpiComponent() {
  const c = figma.createComponent();
  c.name = 'cmp_KPICard';
  c.resize(232, 96);
  c.fills = [];
  // Container only. Power BI's card visual supplies label + value.
  c.appendChild(rect('bg_Card', 0, 0, 232, 96, {
    fill: C.surface, radius: RADIUS, stroke: C.border,
    constraints: { horizontal: 'STRETCH', vertical: 'STRETCH' },
  }));
  return c;
}

function makeButtonComponent(name, glyphChar) {
  const c = figma.createComponent();
  c.name = name;
  c.resize(32, 32);
  c.fills = [];
  c.appendChild(rect('bg_Btn', 0, 0, 32, 32, {
    fill: C.surface, radius: 6, stroke: C.border,
    constraints: { horizontal: 'STRETCH', vertical: 'STRETCH' },
  }));
  const t = text('txt_Glyph', 0, 8, glyphChar, { size: 13, color: C.inkSecondary });
  t.textAlignHorizontal = 'CENTER';
  t.textAutoResize = 'HEIGHT';
  t.resize(32, t.height);
  t.constraints = { horizontal: 'STRETCH', vertical: 'CENTER' };
  c.appendChild(t);
  return c;
}

function makePillComponent(name, label, selected) {
  const c = figma.createComponent();
  c.name = name;
  c.resize(140, 32);
  c.fills = [];
  c.appendChild(rect('bg_Pill', 0, 0, 140, 32, {
    fill: selected ? C.historical : C.surface,
    radius: 16,
    stroke: selected ? undefined : C.border,
    constraints: { horizontal: 'STRETCH', vertical: 'STRETCH' },
  }));
  const t = text('txt_Pill', 0, 8, label, {
    size: 11, semi: selected, color: selected ? C.surface : C.inkSecondary,
  });
  t.textAlignHorizontal = 'CENTER';
  t.textAutoResize = 'HEIGHT';
  t.resize(140, t.height);
  t.constraints = { horizontal: 'STRETCH', vertical: 'CENTER' };
  c.appendChild(t);
  return c;
}

function makeStatusPill(name, label, color) {
  const c = figma.createComponent();
  c.name = name;
  c.resize(88, 24);
  c.fills = [];
  c.appendChild(rect('bg_Status', 0, 0, 88, 24, {
    fill: C.surface, radius: 12, stroke: color,
    constraints: { horizontal: 'STRETCH', vertical: 'STRETCH' },
  }));
  // icon + word, never colour alone
  c.appendChild(text('txt_Status', 10, 5, (label === 'PASS' ? '● ' : '▲ ') + label, {
    size: 10, semi: true, color: color,
  }));
  return c;
}

function buildComponents(page) {
  const made = {};
  let cx = 0, cy = 0;
  const place = (node, w, h) => {
    node.x = cx; node.y = cy;
    page.appendChild(node);
    cx += (w || node.width) + 40;
    if (cx > 1600) { cx = 0; cy += (h || node.height) + 60; }
  };

  // 1 header ---------------------------------------------------------------
  const header = figma.createComponent();
  header.name = 'cmp_Header';
  header.resize(CANVAS_W, HEADER_H);
  header.fills = solid(C.surface);
  header.appendChild(rect('rule_HeaderBottom', 0, HEADER_H - 1, CANVAS_W, 1, {
    fill: C.border, constraints: { horizontal: 'STRETCH', vertical: 'MAX' },
  }));
  header.appendChild(glyph(MARGIN, 20, 24));
  header.appendChild(text('txt_PageTitle', 60, 22, 'Page title', { size: 20, semi: true }));
  place(header, CANVAS_W, HEADER_H);
  made.header = header;

  // 2-6 cards --------------------------------------------------------------
  made.kpiCard = makeKpiComponent();          place(made.kpiCard);
  made.chartCard = makeCardComponent('cmp_ChartCard', 'Chart title');  place(made.chartCard);
  made.mapCard   = makeCardComponent('cmp_MapCard',   'Map title');    place(made.mapCard);
  made.tableCard = makeCardComponent('cmp_TableCard', 'Table title');  place(made.tableCard);
  made.textCard  = makeCardComponent('cmp_TextCard',  'Callout title');place(made.textCard);

  // 7 caveat footer --------------------------------------------------------
  const footer = figma.createComponent();
  footer.name = 'cmp_CaveatFooter';
  footer.resize(CANVAS_W, FOOTER_H);
  footer.fills = [];
  footer.appendChild(text('txt_Caveat', MARGIN, 10, 'Caveat text', {
    size: 10, color: C.inkMuted, constraints: { horizontal: 'MIN', vertical: 'CENTER' },
  }));
  place(footer, CANVAS_W, FOOTER_H);
  made.footer = footer;

  // 8 caveat banner --------------------------------------------------------
  const banner = figma.createComponent();
  banner.name = 'cmp_CaveatBanner';
  banner.resize(1232, 56);
  banner.fills = [];
  banner.appendChild(rect('bg_Banner', 0, 0, 1232, 56, {
    fill: C.amberTint, radius: RADIUS, stroke: C.amber,
    constraints: { horizontal: 'STRETCH', vertical: 'STRETCH' },
  }));
  banner.appendChild(text('txt_Banner', CARD_PAD, 12, 'Caveat banner', {
    size: 11, semi: true, color: C.ink, width: 1200,
    constraints: { horizontal: 'STRETCH', vertical: 'CENTER' },
  }));
  place(banner, 1232, 56);
  made.banner = banner;

  // 9 floating filter panel (reference; real overlays drawn on Frames page) -
  // Modern floating drawer, opens near the header-right ☰. Two-column grid,
  // Page-2 full version (720 x 328). Empty slots only — no slicer values.
  const panel = figma.createComponent();
  panel.name = 'cmp_FilterPanel';
  panel.resize(720, 328);
  panel.fills = [];
  const pbg = rect('bg_Panel', 0, 0, 720, 328, {
    fill: C.surface, radius: 12, stroke: C.border,
    constraints: { horizontal: 'STRETCH', vertical: 'STRETCH' },
  });
  pbg.effects = [SHADOW];
  panel.appendChild(pbg);
  panel.appendChild(text('txt_FiltersHeading', 24, 20, 'Filters', { size: 14, semi: true }));
  panel.appendChild(text('txt_FiltersHelper', 24, 42, 'Refine the current page', { size: 10, color: C.inkMuted }));
  panel.appendChild(rect('btn_Close', 672, 16, 32, 32, { fill: C.surface, radius: 8, stroke: C.border }));
  panel.appendChild(text('txt_Close', 683, 25, '✕', { size: 13, color: C.inkSecondary }));
  ['City', 'Room Type', 'Day Type', 'Price Band', 'Distance Band', 'Host Type', 'Include outliers']
    .forEach((label, i) => {
      const key = label.replace(/\s/g, '');
      const fx = (i % 2 === 0) ? 24 : 370;
      const fy = 72 + Math.floor(i / 2) * 64;
      panel.appendChild(text('lbl_' + key, fx, fy, label, { size: 11, color: C.inkSecondary }));
      panel.appendChild(rect('slot_' + key, fx, fy + 20, 300, 34, { fill: C.surface, radius: 8, stroke: C.border }));
      panel.appendChild(text('cx_' + key, fx + 280, fy + 29, '▾', { size: 12, color: C.inkMuted }));
    });
  panel.appendChild(text('txt_ClearFilters', 370, 72 + 3 * 64 + 28, 'Clear filters', { size: 11, color: C.inkSecondary }));
  place(panel, 720, 328);
  made.panel = panel;

  // 10-12 buttons ----------------------------------------------------------
  made.btnFilter = makeButtonComponent('cmp_BtnFilter', '☰'); place(made.btnFilter);
  made.btnClose  = makeButtonComponent('cmp_BtnClose',  '✕'); place(made.btnClose);
  made.btnBack   = makeButtonComponent('cmp_BtnBack',   '←'); place(made.btnBack);

  // 13 tab pill (variant set) ----------------------------------------------
  const pillSel = makePillComponent('State=Selected', 'Economy & Tourism', true);
  const pillUn  = makePillComponent('State=Unselected', 'Location Context', false);
  page.appendChild(pillSel); page.appendChild(pillUn);
  try {
    const set = figma.combineAsVariants([pillSel, pillUn], page);
    set.name = 'cmp_TabPill';
    place(set, 140, 32);
    made.tabPill = set;
  } catch (e) {
    pillSel.name = 'cmp_TabPill_Selected';
    pillUn.name = 'cmp_TabPill_Unselected';
    place(pillSel); place(pillUn);
  }

  // 14 tooltip card --------------------------------------------------------
  const tip = figma.createComponent();
  tip.name = 'cmp_TooltipCard';
  tip.resize(320, 240);
  tip.fills = [];
  tip.appendChild(rect('bg_Tooltip', 0, 0, 320, 240, {
    fill: C.surface, radius: RADIUS, stroke: C.border,
    constraints: { horizontal: 'STRETCH', vertical: 'STRETCH' },
  }));
  place(tip, 320, 240);
  made.tooltip = tip;

  // 15 source / currency chip ----------------------------------------------
  const chip = figma.createComponent();
  chip.name = 'cmp_SourceChip';
  chip.resize(96, 20);
  chip.fills = [];
  chip.appendChild(rect('bg_Chip', 0, 0, 96, 20, {
    fill: C.surfaceMuted, radius: 10, stroke: C.border,
    constraints: { horizontal: 'STRETCH', vertical: 'STRETCH' },
  }));
  chip.appendChild(text('txt_Chip', 8, 4, 'source · EUR', { size: 9, color: C.inkSecondary }));
  place(chip, 96, 20);
  made.chip = chip;

  // 16 status pill (variant set) -------------------------------------------
  const good = makeStatusPill('State=Good', 'PASS', C.statusGood);
  const bad  = makeStatusPill('State=Bad',  'FAIL', C.statusBad);
  page.appendChild(good); page.appendChild(bad);
  try {
    const set = figma.combineAsVariants([good, bad], page);
    set.name = 'cmp_StatusPill';
    place(set, 88, 24);
    made.statusPill = set;
  } catch (e) {
    good.name = 'cmp_StatusPill_Good';
    bad.name = 'cmp_StatusPill_Bad';
    place(good); place(bad);
  }

  // 17 directional badge ----------------------------------------------------
  const badge = figma.createComponent();
  badge.name = 'cmp_DirectionalBadge';
  badge.resize(56, 20);
  badge.fills = [];
  badge.appendChild(rect('bg_Badge', 0, 0, 56, 20, {
    fill: C.surfaceMuted, radius: 4, stroke: C.border,
    constraints: { horizontal: 'STRETCH', vertical: 'STRETCH' },
  }));
  badge.appendChild(text('txt_Badge', 8, 4, '▼ —', { size: 9, color: C.inkSecondary }));
  place(badge, 56, 20);
  made.badge = badge;

  return made;
}

// ----------------------------------------------------------------- frames ---

/** Instance of a card component, sized and titled. Optional caption. */
function card(comp, name, x, y, w, h, title, caption) {
  const inst = comp.createInstance();
  inst.name = name;
  inst.x = x; inst.y = y;
  inst.resize(w, h);
  const t = inst.findOne((n) => n.type === 'TEXT' && n.name === 'txt_CardTitle');
  if (t) t.characters = title || '';
  const cp = inst.findOne((n) => n.type === 'TEXT' && n.name === 'txt_CardCaption');
  if (cp) {
    if (caption) { cp.characters = caption; cp.visible = true; }
    else cp.visible = false;
  }
  return inst;
}

const NAV = ['Overview', 'Historical', 'Current EUR', 'City Context', 'Comparison', 'Audit'];

/** Header group: glyph, title, right-aligned nav ending at x=1208, filter button. */
function buildHeader(frame, title, activeNav, opts) {
  const o = opts || {};
  const g = [];
  g.push(rect('bg_Header', 0, 0, CANVAS_W, HEADER_H, { fill: C.surface }));
  g.push(rect('rule_HeaderBottom', 0, HEADER_H - 1, CANVAS_W, 1, { fill: C.border }));

  if (o.backButton) {
    g.push(rect('btn_Back', MARGIN, 16, 32, 32, { fill: C.surface, radius: 6, stroke: C.border }));
    g.push(text('txt_BackGlyph', MARGIN + 11, 24, '←', { size: 13, color: C.inkSecondary }));
    g.push(text('txt_CityTitle', 68, 22, title, { size: 20, semi: true }));
  } else {
    g.push(glyph(MARGIN, 20, 24));
    g.push(text('txt_PageTitle', 60, 22, title, { size: 20, semi: true }));
  }

  if (activeNav !== null && activeNav !== undefined) {
    const nodes = NAV.map((label, i) =>
      text('txt_Nav_' + label.replace(/\s/g, ''), 0, 24, label, {
        size: 12, semi: i === activeNav,
        color: i === activeNav ? C.ink : C.inkSecondary,
      })
    );
    let total = nodes.reduce((s, n) => s + n.width, 0) + 20 * (nodes.length - 1);
    let x = 1208 - total;
    nodes.forEach((n, i) => {
      n.x = x;
      if (i === activeNav) {
        g.push(rect('rule_NavActive', x, 44, n.width, 2, { fill: C.ink }));
      }
      x += n.width + 20;
      g.push(n);
    });
    g.push(rect('btn_Filter', 1224, 16, 32, 32, { fill: C.surface, radius: 6, stroke: C.border }));
    g.push(text('txt_FilterGlyph', 1233, 24, '☰', { size: 13, color: C.inkSecondary }));
  }

  g.forEach((n) => frame.appendChild(n));
  const group = figma.group(g, frame);
  group.name = 'grp_Header';
  return group;
}

function buildFooter(frame, caveat) {
  const nodes = [
    rect('bg_Footer', 0, CANVAS_H - FOOTER_H, CANVAS_W, FOOTER_H, { fill: C.canvas }),
    text('txt_Caveat', MARGIN, CANVAS_H - FOOTER_H + 10, caveat, {
      size: 10, color: C.inkMuted, width: CANVAS_W - 2 * MARGIN,
    }),
  ];
  nodes.forEach((n) => frame.appendChild(n));
  const group = figma.group(nodes, frame);
  group.name = 'grp_Footer';
  return group;
}

function newFrame(name, w, h, fill) {
  const f = figma.createFrame();
  f.name = name;
  f.resize(w, h);
  f.fills = fill ? solid(fill) : [];
  f.clipsContent = true;
  return f;
}

function groupContent(frame, nodes, groupName) {
  if (!nodes.length) return null;
  nodes.forEach((n) => frame.appendChild(n));
  const g = figma.group(nodes, frame);
  g.name = groupName || 'grp_Content';
  return g;
}

/**
 * Transparent floating filter-panel overlay — never baked into a page
 * background. Drawn in LOCAL coordinates (origin 0,0); the Power BI placement
 * (absolute x,y on the 1280×720 canvas) lives in design/figma_handoff.md.
 *
 *   layout 'grid2'  — Page 2, two columns, 720×328, 7 slicer slots + Clear.
 *   layout 'single' — Pages 1/3/4/5, one wide City field, 360×180.
 *
 * Empty slot boxes and labels only. No slicer values, ever — Power BI drops the
 * real slicers on top of these boxes.
 */
function buildFilterOverlay(page, name, w, h, slots, layout) {
  const f = newFrame(name, w, h, null);

  const surface = rect('bg_Panel', 0, 0, w, h, {
    fill: C.surface, radius: 12, stroke: C.border,
  });
  surface.effects = [SHADOW];
  f.appendChild(surface);

  // header: title + helper + close button top-right (32×32 at w-48, 16)
  f.appendChild(text('txt_FiltersHeading', 24, 20, 'Filters', { size: 14, semi: true }));
  f.appendChild(text('txt_FiltersHelper', 24, 42, 'Refine the current page', { size: 10, color: C.inkMuted }));
  f.appendChild(rect('btn_Close', w - 48, 16, 32, 32, { fill: C.surface, radius: 8, stroke: C.border }));
  f.appendChild(text('txt_CloseGlyph', w - 48 + 11, 16 + 9, '✕', { size: 13, color: C.inkSecondary }));

  const FIELD_H = 34, PITCH = 64, START_Y = 72;

  function fieldSlot(label, fx, fy, fw) {
    const key = label.replace(/\s/g, '');
    f.appendChild(text('lbl_' + key, fx, fy, label, { size: 11, color: C.inkSecondary }));
    // empty slot — no values, ever
    f.appendChild(rect('slot_' + key, fx, fy + 20, fw, FIELD_H, { fill: C.surface, radius: 8, stroke: C.border }));
    // dropdown caret placeholder (UI chrome only, signals a real slicer sits here)
    f.appendChild(text('cx_' + key, fx + fw - 20, fy + 20 + 9, '▾', { size: 12, color: C.inkMuted }));
  }

  if (layout === 'grid2') {
    const colL = 24, colR = 370, fw = 300;
    slots.forEach((label, i) => {
      const fx = (i % 2 === 0) ? colL : colR;
      const fy = START_Y + Math.floor(i / 2) * PITCH;
      fieldSlot(label, fx, fy, fw);
    });
    // trailing cell (row 3, right column) → Clear-filters text button
    const n = slots.length;
    const cx = (n % 2 === 0) ? colL : colR;
    const cy = START_Y + Math.floor(n / 2) * PITCH + 28;
    f.appendChild(text('txt_ClearFilters', cx, cy, 'Clear filters', { size: 11, color: C.inkSecondary }));
  } else {
    fieldSlot(slots[0], 24, START_Y, w - 48);
    f.appendChild(text('txt_ClearFilters', 24, h - 32, 'Clear filters', { size: 11, color: C.inkMuted }));
  }

  page.appendChild(f);
  return f;
}

function buildFrames(page, cmp) {
  const P = (i) => ({ x: i * 1360, y: 0 });
  const frames = [];

  // NOTE: the P0 landing/Home background is NOT built here — it is produced by
  // the HTML pipeline in design/landing/landing_page.html (see figma_handoff).

  // ---- P1 Executive Overview -------------------------------------------
  {
    const f = newFrame('frame_P1_Executive_Overview', CANVAS_W, CANVAS_H, C.canvas);
    Object.assign(f, P(0));
    buildHeader(f, 'Executive Overview', 0);
    const body = [];
    ['Listings', 'Cities', 'HistMedian', 'CurrentMedian', 'CurrentSample'].forEach((n, i) => {
      const inst = cmp.kpiCard.createInstance();
      inst.name = 'card_KPI_' + n;
      inst.x = 24 + i * 250; inst.y = 88;
      inst.resize(232, 96);
      body.push(inst);
    });
    body.push(card(cmp.mapCard, 'card_Map_HistListingsByCity', 24, 200, 504, 252,
      'Historical listings by city — 2021',
      'Bubble size = 2021 listing count · 10-city Kaggle sample'));
    body.push(card(cmp.chartCard, 'card_Chart_MedianByCity', 544, 200, 712, 252,
      'Median €/night by city — 2021 vs current'));
    body.push(card(cmp.tableCard, 'card_Table_DirectionalSignal', 24, 468, 1232, 196,
      'City directional signal',
      'Top 5 by absolute Δ€ — all 10 cities on Page 5'));
    groupContent(f, body);
    buildFooter(f, 'Historical = Kaggle 2021 EUR. Current = Airbnb EUR sample scraped 2026-07-04, city-level directional only — no listing matching.');
    frames.push(f);
  }

  // ---- P2 Historical Airbnb Market --------------------------------------
  {
    const f = newFrame('frame_P2_Historical_Market', CANVAS_W, CANVAS_H, C.canvas);
    Object.assign(f, P(1));
    buildHeader(f, 'Historical Airbnb Market', 1);
    const body = [
      card(cmp.textCard,  'card_Slicer_PriceMetric',        856, 88,  400, 44,  'Price metric'),
      card(cmp.chartCard, 'card_Chart_MetricByCity',         24, 148, 608, 200, 'Selected metric by city'),
      card(cmp.chartCard, 'card_Chart_WeekdayWeekend',      648, 148, 608, 200, 'Weekday vs weekend by city'),
      card(cmp.chartCard, 'card_Chart_MetricByRoomType',     24, 364, 400, 140, 'Selected metric by room type'),
      card(cmp.chartCard, 'card_Chart_ListingCountByBand',  440, 364, 400, 140, 'Listing count by price band'),
      card(cmp.chartCard, 'card_Chart_PriceVsSatisfaction', 856, 364, 400, 140, 'Price vs satisfaction'),
      card(cmp.chartCard, 'card_Chart_DistMetroHeat',        24, 520, 608, 144, 'Median €/night by distance × metro band'),
      card(cmp.chartCard, 'card_Chart_ByHostProfile',       648, 520, 608, 144, 'Median €/night by host profile'),
    ];
    groupContent(f, body);
    buildFooter(f, 'Kaggle 2021 EUR snapshot — no dates, no temporal analysis. Outliers flagged, never removed; medians are preferred for headlines.');
    frames.push(f);
  }

  // ---- P3 Current EUR Market Sample -------------------------------------
  {
    const f = newFrame('frame_P3_Current_EUR_Sample', CANVAS_W, CANVAS_H, C.canvas);
    Object.assign(f, P(2));
    buildHeader(f, 'Current EUR Market Sample', 2);
    const body = [];
    ['ScrapeDate', 'StayWindow', 'GuestsNights', 'PageCeiling', 'SampleCount'].forEach((n, i) => {
      const inst = cmp.kpiCard.createInstance();
      inst.name = 'card_KPI_' + n;
      inst.x = 24 + i * 250; inst.y = 88;
      inst.resize(232, 96);
      body.push(inst);
    });
    body.push(card(cmp.chartCard, 'card_Chart_MedianDisplayedByCity', 24, 200, 712, 252, 'Median displayed €/night by city'));
    body.push(card(cmp.chartCard, 'card_Chart_SampleSizeByCity',     752, 200, 504, 252, 'Sample size by city'));
    body.push(card(cmp.textCard,  'card_Text_CollectionMethod',       24, 468, 1232, 196, 'Collection method'));
    groupContent(f, body);
    buildFooter(f, 'Sample-based: displayed search prices, one future stay window, first ≤15 result pages per city. Not bookings, not the full market.');
    frames.push(f);
  }

  // ---- P4 City Context (base bg carries NO content cards) ----------------
  {
    const f = newFrame('frame_P4_City_Context', CANVAS_W, CANVAS_H, C.canvas);
    Object.assign(f, P(3));
    buildHeader(f, 'City Context & Enrichment', 3);
    // Tab pills are real Power BI buttons — deliberately NOT drawn here.
    buildFooter(f, 'Sources and fetch dates per DimDatasetSnapshot. Units differ across sources — never compare EUR/inhabitant with USD/capita directly.');
    frames.push(f);

    // Tab A overlay — transparent, sits at (24, 88) in Power BI
    const a = newFrame('overlay_P4_TabA_Cards', 1232, 576, null);
    a.x = P(3).x; a.y = 800;
    [
      card(cmp.tableCard, 'card_Table_CityContextValues',   0,   0, 712, 200, 'City context values with source/currency'),
      card(cmp.textCard,  'card_Text_ReadBeforeComparing', 728,  0, 504, 200, 'Read this before comparing'),
      card(cmp.chartCard, 'card_Chart_Population',           0, 216, 296, 280, 'Population'),
      card(cmp.chartCard, 'card_Chart_Density',            312, 216, 296, 280, 'Density'),
      card(cmp.chartCard, 'card_Chart_TourismNights',      624, 216, 296, 280, 'Tourism nights'),
      card(cmp.chartCard, 'card_Chart_Arrivals',           936, 216, 296, 280, 'International arrivals'),
      card(cmp.textCard,  'card_Text_SourceFooter',          0, 512, 1232, 64, 'Sources'),
    ].forEach((n) => a.appendChild(n));
    const ga = figma.group(a.children.slice(), a);
    ga.name = 'grp_EconomyTourism';
    page.appendChild(a);
    frames.push(a);

    // Tab B overlay
    const b = newFrame('overlay_P4_TabB_Cards', 1232, 576, null);
    b.x = P(3).x; b.y = 1440;
    const bKpis = ['IACoverage', 'SuperhostShare', 'EntireHomeShare', 'PriceIndex'].map((n, i) => {
      const inst = cmp.kpiCard.createInstance();
      inst.name = 'card_KPI_' + n;
      inst.x = i * 312; inst.y = 0;
      inst.resize(296, 96);
      return inst;
    });
    [
      ...bKpis,
      card(cmp.chartCard, 'card_Chart_IndexVsHistMedian',  0, 112, 712, 248, 'IA price index vs historical median €/night'),
      card(cmp.chartCard, 'card_Chart_MedianIARating',   728, 112, 504, 248, 'Median IA rating by city'),
      card(cmp.chartCard, 'card_Chart_SupportingSignal',   0, 376, 1232, 112, 'Location context supporting signal'),
      card(cmp.textCard,  'card_Text_IACaveatFooter',      0, 504, 1232, 72, 'IA context caveat'),
    ].forEach((n) => b.appendChild(n));
    const gb = figma.group(b.children.slice(), b);
    gb.name = 'grp_LocationContext';
    page.appendChild(b);
    frames.push(b);
  }

  // ---- P5 Comparison ------------------------------------------------------
  {
    const f = newFrame('frame_P5_Comparison', CANVAS_W, CANVAS_H, C.canvas);
    Object.assign(f, P(4));
    buildHeader(f, 'Historical vs Current EUR Comparison', 4);

    const banner = cmp.banner.createInstance();
    banner.name = 'banner_Caveat';
    banner.x = 24; banner.y = 88;
    banner.resize(1232, 56);
    const bt = banner.findOne((n) => n.type === 'TEXT' && n.name === 'txt_Banner');
    if (bt) bt.characters = 'City-level directional only. Kaggle 2021 EUR vs Airbnb EUR sample scraped 2026-07-04 — different listings, not inflation-adjusted, no same-listing matching.';

    const body = [
      banner,
      card(cmp.chartCard, 'card_Chart_MedianComparison', 24, 160, 712, 268, 'Median €/night: 2021 vs current, by city'),
      card(cmp.chartCard, 'card_Chart_RankOrder',       752, 160, 504, 268, 'Rank order 2021 vs now'),
      card(cmp.tableCard, 'card_Table_PerCityDeltas',    24, 444, 920, 220, 'Per-city deltas'),
      card(cmp.textCard,  'card_Text_SampleSizeNote',   960, 444, 296, 220, 'Sample size note'),
    ];
    groupContent(f, body);
    buildFooter(f, 'Both sides EUR. Still 2021 vs 2026-07, different listings, not inflation-adjusted, no same-listing matching.');
    frames.push(f);
  }

  // ---- P6 Audit (no slicer panel) ----------------------------------------
  {
    const f = newFrame('frame_P6_Audit', CANVAS_W, CANVAS_H, C.canvas);
    Object.assign(f, P(5));
    buildHeader(f, 'Data Quality / Audit', 5);
    const body = [];
    for (let i = 0; i < 6; i++) {
      const inst = cmp.kpiCard.createInstance();
      inst.name = 'card_KPI_Status_' + (i + 1);
      inst.x = 24 + i * 208; inst.y = 88;
      inst.resize(192, 88);
      body.push(inst);
    }
    body.push(card(cmp.tableCard, 'card_Table_RowCountAudit', 24, 192, 712, 200, 'Row count audit'));
    body.push(card(cmp.chartCard, 'card_KPI_Outliers',       752, 192, 504, 200, 'Outliers'));
    ['IARowsOK', 'IAInsufficient', 'IACoverage'].forEach((n, i) => {
      const inst = cmp.kpiCard.createInstance();
      inst.name = 'card_KPI_' + n;
      inst.x = 24; inst.y = 408 + i * 54;
      inst.resize(400, 44);
      body.push(inst);
    });
    body.push(card(cmp.chartCard, 'card_Chart_CityCoverageMatrix',  440, 408, 400, 152, 'City × coverage status'));
    body.push(card(cmp.tableCard, 'card_Table_ContextCoverageAudit', 856, 408, 400, 152, 'Context coverage audit'));
    body.push(card(cmp.textCard,  'card_Text_AuditNotes',            24, 576, 1232, 88, 'Audit notes'));
    groupContent(f, body);
    buildFooter(f, 'Quality gates run at every phase. Airbnb® is a trademark of Airbnb, Inc.; independent educational project, not affiliated with Airbnb.');
    frames.push(f);
  }

  // ---- P7 City Detail (hidden drill-through) ------------------------------
  {
    const f = newFrame('frame_P7_City_Detail_Hidden', CANVAS_W, CANVAS_H, C.canvas);
    Object.assign(f, P(6));
    buildHeader(f, 'City Detail', null, { backButton: true });
    const body = [];
    for (let i = 0; i < 6; i++) {
      const inst = cmp.kpiCard.createInstance();
      inst.name = 'card_KPI_Detail_' + (i + 1);
      inst.x = 24 + i * 208; inst.y = 88;
      inst.resize(192, 96);
      body.push(inst);
    }
    body.push(card(cmp.chartCard, 'card_Chart_Historical',             24, 200, 400, 180, 'Historical'));
    body.push(card(cmp.chartCard, 'card_Chart_CurrentEUR',            440, 200, 400, 180, 'Current EUR'));
    body.push(card(cmp.chartCard, 'card_Chart_DirectionalComparison', 856, 200, 400, 180, 'Directional comparison'));
    body.push(card(cmp.textCard,  'card_Text_CityContextStrip',        24, 396, 1232, 96, 'City context'));
    body.push(card(cmp.chartCard, 'card_KPI_IAContextRow',             24, 508, 712, 156, 'IA location context'));
    body.push(card(cmp.chartCard, 'card_Chart_TopNeighbourhoods',     752, 508, 296, 156, 'Top neighbourhoods'));
    body.push(card(cmp.tableCard, 'card_Table_IACompact',            1064, 508, 192, 156, 'Coverage'));
    groupContent(f, body);
    buildFooter(f, 'City-level directional only. Context values describe today’s market near this city’s 2021 locations, not the 2021 listings.');
    frames.push(f);
  }

  // ---- Tooltip ------------------------------------------------------------
  {
    const f = newFrame('frame_TT_City_Tooltip_Hidden', 320, 240, C.surface);
    f.x = P(7).x; f.y = 0;
    f.cornerRadius = RADIUS;
    f.strokes = solid(C.border);
    f.strokeWeight = 1;
    f.appendChild(text('txt_CityTitle', 16, 14, 'City name', { size: 12, semi: true }));
    f.appendChild(rect('slot_HistMedian',      16, 44, 136, 44, { fill: C.surface, radius: 6, stroke: C.border }));
    f.appendChild(rect('slot_CurrentMedian',  168, 44, 136, 44, { fill: C.surface, radius: 6, stroke: C.border }));
    f.appendChild(rect('slot_ListingCount',    16, 96, 136, 36, { fill: C.surface, radius: 6, stroke: C.border }));
    f.appendChild(rect('slot_SampleCount',    168, 96, 136, 36, { fill: C.surface, radius: 6, stroke: C.border }));
    f.appendChild(rect('slot_GDPSource',           16, 140, 288, 16, { fill: C.surfaceMuted, radius: 4 }));
    f.appendChild(rect('slot_PriceSignalSource',   16, 160, 288, 16, { fill: C.surfaceMuted, radius: 4 }));
    f.appendChild(rect('slot_IAContext',           16, 180, 288, 16, { fill: C.surfaceMuted, radius: 4 }));
    f.appendChild(text('txt_Footnote', 16, 204,
      'Hist = Kaggle 2021 (€/night = realSum/2) · Current = EUR sample 2026-07-04 · directional only',
      { size: 9, color: C.inkMuted, width: 288 }));
    page.appendChild(f);
    frames.push(f);
  }

  // ---- Floating filter-panel overlays (Pages 1-5; P6/P7 have none) --------
  // Page 2 gets the full two-column 720×328 drawer; single-City pages get the
  // compact 360×180 drawer. Both open near the header-right ☰ (absolute PBI
  // placement is in design/figma_handoff.md; here they are just parked for
  // export, laid out left-to-right below the frames).
  const panelSlots = {
    1: ['City'],
    2: ['City', 'Room Type', 'Day Type', 'Price Band', 'Distance Band', 'Host Type', 'Include outliers'],
    3: ['City'],
    4: ['City'],
    5: ['City'],
  };
  let parkX = 0;
  Object.keys(panelSlots).forEach((n) => {
    const isP2 = n === '2';
    const w = isP2 ? 720 : 360;
    const h = isP2 ? 328 : 180;
    const layout = isP2 ? 'grid2' : 'single';
    const fr = buildFilterOverlay(page, 'overlay_P' + n + '_FilterPanel', w, h, panelSlots[n], layout);
    fr.x = parkX; fr.y = 2100;
    parkX += w + 40;
  });

  frames.forEach((f) => { if (f.parent !== page) page.appendChild(f); });
}

// -------------------------------------------------------------------- main --

async function main() {
  await figma.loadFontAsync(FONT_REG);
  await figma.loadFontAsync(FONT_SEMI);

  const foundations = ensurePage('Foundations');
  const components  = ensurePage('Components');
  const frames      = ensurePage('Frames');

  [foundations, components, frames].forEach(clearOwned);

  buildFoundations(foundations);
  const cmp = buildComponents(components);
  buildFrames(frames, cmp);

  figma.currentPage = frames;
  figma.viewport.scrollAndZoomIntoView(frames.children);
  figma.closePlugin('Built Foundations, Components, and 8 frames. No data drawn. (P0 landing is HTML-produced.)');
}

main().catch((err) => {
  figma.closePlugin('figma_build.js failed: ' + err.message);
});
