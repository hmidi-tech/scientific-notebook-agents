/*
 * Scientific Notebook Agents — progress slides for the 2026-12-04 meeting
 * with Antonio Lopardo (EPFL CS-433 ML4Science). Presenter: Mohamed Amine Hmidi.
 *
 * Three editable 16:9 slides, white background, charcoal text, EPFL-inspired
 * red accent. Native diagrams, chart, and tables. No external image APIs.
 *
 * Every number is traced to a repository artifact (see speaker_notes.md and
 * the source references in each slide footer).
 *
 * Build:  node build_slides.js
 * Output: Scientific_Notebook_Agents_Progress.pptx
 */

const pptxgen = require("pptxgenjs");

// ----- palette -------------------------------------------------------------
const INK = "262626"; // dark charcoal text
const MUTE = "6B6B6B"; // muted captions / footers
const RED = "C8102E"; // EPFL-inspired red accent
const REDSOFT = "F6DEE2"; // pale red fill for highlights
const LINE = "D9D9D9"; // light rule / card border
const PANEL = "F4F4F5"; // very light panel fill
const PANEL2 = "ECECEE"; // slightly darker panel
const WHITE = "FFFFFF";
const GREEN = "2E7D32"; // "pass" marker
const AMBER = "B26A00"; // "inconclusive" marker

const HEAD = "Cambria";
const BODY = "Calibri";

const pres = new pptxgen();
pres.defineLayout({ name: "W16x9", width: 13.333, height: 7.5 });
pres.layout = "W16x9";
pres.author = "Mohamed Amine Hmidi";
pres.company = "University of Basel";
pres.title = "Scientific Notebook Agents — progress";

const PW = 13.333;
const MX = 0.62; // left/right margin
const CW = PW - 2 * MX; // content width

// ----- shared helpers ------------------------------------------------------
function title(slide, assertion) {
  slide.addText(assertion, {
    x: MX, y: 0.36, w: CW, h: 0.9,
    fontFace: HEAD, fontSize: 22, bold: true, color: INK,
    align: "left", valign: "top", isTextBox: true, margin: 0,
    lineSpacingMultiple: 1.0,
  });
}

function kicker(slide, text) {
  slide.addText(text.toUpperCase(), {
    x: MX, y: 0.12, w: CW, h: 0.26,
    fontFace: BODY, fontSize: 11, bold: true, color: RED,
    charSpacing: 2, align: "left", valign: "middle", isTextBox: true, margin: 0,
  });
}

function footer(slide, srcText, pageNo) {
  slide.addText(
    [
      { text: "Scientific Notebook Agents · ML4Science · M. A. Hmidi · 4 Dec 2026", options: { color: MUTE } },
      { text: "        ", options: {} },
      { text: srcText, options: { color: MUTE, italic: true } },
    ],
    {
      x: MX, y: 7.1, w: CW - 0.5, h: 0.3,
      fontFace: BODY, fontSize: 8.5, align: "left", valign: "middle",
      isTextBox: true, margin: 0,
    }
  );
  slide.addText(String(pageNo), {
    x: PW - MX - 0.5, y: 7.1, w: 0.5, h: 0.3,
    fontFace: BODY, fontSize: 8.5, color: MUTE, align: "right",
    valign: "middle", isTextBox: true, margin: 0,
  });
}

// Pill-style flow box with a bold header and sublabel.
function flowBox(slide, x, y, w, h, header, sub, opts = {}) {
  const fill = opts.fill || PANEL;
  const bColor = opts.borderColor || LINE;
  const hColor = opts.headerColor || INK;
  slide.addShape(pres.ShapeType.roundRect, {
    x, y, w, h, rectRadius: 0.08,
    fill: { color: fill }, line: { color: bColor, width: opts.borderWidth || 1 },
    shadow: opts.shadow ? { type: "outer", color: "BFBFBF", blur: 4, offset: 2, angle: 90, opacity: 0.4 } : undefined,
  });
  const runs = [{ text: header, options: { fontSize: opts.hSize || 12.5, bold: true, color: hColor, breakLine: true } }];
  if (sub) runs.push({ text: sub, options: { fontSize: 9.5, color: MUTE } });
  slide.addText(runs, {
    x: x + 0.08, y, w: w - 0.16, h,
    fontFace: BODY, align: "center", valign: "middle", isTextBox: true, margin: 2,
    lineSpacingMultiple: 1.0,
  });
}

// Right-pointing chevron / arrow between stages.
function arrow(slide, x, y, w, color = RED) {
  slide.addShape(pres.ShapeType.rightArrow, {
    x, y: y, w, h: 0.22,
    fill: { color }, line: { type: "none" },
  });
}

/* ========================================================================
 * SLIDE 1 — Architecture / contribution
 * ===================================================================== */
const s1 = pres.addSlide();
s1.background = { color: WHITE };
kicker(s1, "Contribution · Team workflow");
title(s1, "A Notebook-to-Task Factory turns recovered notebooks into reproducible, reference-validated benchmark tasks");

// -- Team pipeline band (three stages: Omar -> me -> Simo) ------------------
const bandY = 1.55;
const bandH = 0.92;
const gap = 0.5;
const teamW = (CW - 2 * gap) / 3;

// Omar (upstream)
flowBox(s1, MX, bandY, teamW, bandH,
  "Omar — Zenodo catalog & notebook recovery",
  "879 historical reproducible notebooks",
  { fill: PANEL, headerColor: INK });
// Me (center, highlighted)
flowBox(s1, MX + teamW + gap, bandY, teamW, bandH,
  "My Notebook-to-Task Factory",
  "source → validated gold task",
  { fill: REDSOFT, borderColor: RED, borderWidth: 1.5, headerColor: RED, shadow: true });
// Simo (downstream)
flowBox(s1, MX + 2 * (teamW + gap), bandY, teamW, bandH,
  "Simo — D3-Gym creation workflow",
  "matched_tasks → evaluated gym tasks",
  { fill: PANEL, headerColor: INK });

// arrows between team stages
arrow(s1, MX + teamW + 0.08, bandY + bandH / 2 - 0.11, gap - 0.16, MUTE);
arrow(s1, MX + 2 * teamW + gap + 0.08, bandY + bandH / 2 - 0.11, gap - 0.16, MUTE);

// label pointing down from my box to the expanded factory
s1.addText("My stage, expanded", {
  x: MX + teamW + gap, y: bandY + bandH + 0.06, w: teamW, h: 0.24,
  fontFace: BODY, fontSize: 10, italic: true, color: RED, align: "center",
  valign: "middle", isTextBox: true, margin: 0,
});

// -- Factory internal pipeline (six stages) ---------------------------------
const facY = 2.98;
const facH = 1.26;
const stages = [
  ["1 · Source acquisition", "pinned files + provenance"],
  ["2 · AST dependency slicing", "isolate the probed computation"],
  ["3 · Deterministic templates\nor LLM synthesis", "recipe for a standalone task"],
  ["4 · Gold program\n+ independent oracle", "exact-rational cross-check"],
  ["5 · Isolated Docker\nvalidation", "2 runs, negative control"],
  ["6 · matched_tasks export", "curator handoff to Simo"],
];
const sGap = 0.26;
const sW = (CW - (stages.length - 1) * sGap) / stages.length;
stages.forEach((st, i) => {
  const x = MX + i * (sW + sGap);
  const isLLM = i === 2;
  flowBox(s1, x, facY, sW, facH, st[0], st[1], {
    fill: isLLM ? REDSOFT : PANEL,
    borderColor: isLLM ? RED : LINE,
    borderWidth: isLLM ? 1.5 : 1,
    headerColor: isLLM ? RED : INK,
    hSize: 11,
  });
  if (i < stages.length - 1) {
    arrow(s1, x + sW + 0.015, facY + facH / 2 - 0.11, sGap - 0.03, RED);
  }
});

// bracket caption under factory
s1.addShape(pres.ShapeType.line, {
  x: MX, y: facY + facH + 0.14, w: CW, h: 0,
  line: { color: LINE, width: 1 },
});
s1.addText(
  [
    { text: "Every accepted task is fully standalone and gated by an independent numerical oracle.", options: { color: INK } },
  ],
  { x: MX, y: facY + facH + 0.2, w: CW, h: 0.3, fontFace: BODY, fontSize: 11.5,
    align: "center", valign: "middle", isTextBox: true, margin: 0 }
);

// -- Takeaway strip ---------------------------------------------------------
const tkY = 5.46;
const points = [
  ["Reproducible by construction", "A benchmark task is produced only after two isolated Docker runs reproduce the oracle result."],
  ["Rights kept separate", "Data licences are checked independently of code licences; unlicensed inputs never enter a task."],
  ["Design informed by AutoSDT", "Original implementation reusing the AutoSDT selection and slicing sequence; integrates Simo's D3-Gym."],
];
const pGap = 0.4;
const pW = (CW - 2 * pGap) / 3;
points.forEach((p, i) => {
  const x = MX + i * (pW + pGap);
  s1.addShape(pres.ShapeType.roundRect, {
    x, y: tkY, w: pW, h: 1.28, rectRadius: 0.06,
    fill: { color: WHITE }, line: { color: LINE, width: 1 },
  });
  // small red square marker
  s1.addShape(pres.ShapeType.rect, { x: x + 0.18, y: tkY + 0.22, w: 0.14, h: 0.14, fill: { color: RED }, line: { type: "none" } });
  s1.addText(p[0], {
    x: x + 0.42, y: tkY + 0.13, w: pW - 0.6, h: 0.36,
    fontFace: BODY, fontSize: 12.5, bold: true, color: INK, align: "left",
    valign: "middle", isTextBox: true, margin: 0,
  });
  s1.addText(p[1], {
    x: x + 0.18, y: tkY + 0.52, w: pW - 0.36, h: 0.7,
    fontFace: BODY, fontSize: 10.5, color: INK, align: "left",
    valign: "top", isTextBox: true, margin: 0, lineSpacingMultiple: 1.02,
  });
});

footer(s1, "Sources: experiments/zenodo_d3_factory/README.md; docs/STATUS.md; AutoSDT @744a3c7", 1);

/* ========================================================================
 * SLIDE 2 — Results: 27 reference-validated candidates
 * ===================================================================== */
const s2 = pres.addSlide();
s2.background = { color: WHITE };
kicker(s2, "Results · Preliminary evidence");
title(s2, "27 reference-validated candidate tasks, across five batches, each gated by two isolated Docker runs");

// -- Left: cumulative bar chart ---------------------------------------------
const chartX = MX, chartY = 1.62, chartW = 5.35, chartH = 2.7;
s2.addText("Cumulative reference-validated candidates", {
  x: chartX, y: chartY - 0.06, w: chartW, h: 0.3,
  fontFace: BODY, fontSize: 12, bold: true, color: INK, align: "left",
  valign: "middle", isTextBox: true, margin: 0,
});
s2.addChart(
  pres.ChartType.bar,
  [{
    name: "Cumulative candidates",
    labels: ["Pilot", "Batch-01", "Batch-02", "Batch-03", "Batch-04"],
    values: [3, 13, 22, 25, 27],
  }],
  {
    x: chartX, y: chartY + 0.3, w: chartW, h: chartH,
    barDir: "col",
    chartColors: [RED],
    showTitle: false,
    showLegend: false,
    showValue: true,
    dataLabelPosition: "outEnd",
    dataLabelColor: INK,
    dataLabelFontFace: "+mn-lt",
    dataLabelFontSize: 12,
    dataLabelFontBold: true,
    valAxisMinVal: 0,
    valAxisMaxVal: 30,
    valAxisHidden: true,
    valGridLine: { style: "none" },
    catGridLine: { style: "none" },
    catAxisLabelColor: INK,
    catAxisLabelFontFace: "+mn-lt",
    catAxisLabelFontSize: 11,
    catAxisLineShow: true,
    catAxisLineColor: LINE,
    barGapWidthPct: 55,
  }
);
s2.addText("Each step adds the batch delivered since the previous meeting (+10, +9, +3, +2).", {
  x: chartX, y: chartY + 0.3 + chartH + 0.04, w: chartW, h: 0.26,
  fontFace: BODY, fontSize: 9.5, italic: true, color: MUTE, align: "left",
  valign: "top", isTextBox: true, margin: 0,
});

// -- Right-top: funnel stat callouts (2x2) ----------------------------------
const funX = chartX + chartW + 0.55;
const funW = CW - (chartW + 0.55);
const stats = [
  ["879", "historical reproducible\nnotebooks in Omar's catalog"],
  ["400", "exploratory license\nmatches"],
  ["125", "acquired sources in the\nPhase 2/3 state"],
  ["27", "reference-validated\ncandidate artifacts"],
];
const scGapX = 0.3, scGapY = 0.26;
const scW = (funW - scGapX) / 2;
const scH = 0.98;
const funY = 1.62;
stats.forEach((st, i) => {
  const col = i % 2, row = Math.floor(i / 2);
  const x = funX + col * (scW + scGapX);
  const y = funY + row * (scH + scGapY);
  const hot = i === 3;
  s2.addShape(pres.ShapeType.roundRect, {
    x, y, w: scW, h: scH, rectRadius: 0.06,
    fill: { color: hot ? REDSOFT : PANEL },
    line: { color: hot ? RED : LINE, width: hot ? 1.5 : 1 },
  });
  s2.addText(st[0], {
    x: x + 0.14, y: y + 0.06, w: 1.35, h: scH - 0.12,
    fontFace: HEAD, fontSize: 30, bold: true, color: hot ? RED : INK,
    align: "left", valign: "middle", isTextBox: true, margin: 0,
  });
  s2.addText(st[1], {
    x: x + 1.45, y: y + 0.06, w: scW - 1.55, h: scH - 0.12,
    fontFace: BODY, fontSize: 9.5, color: INK, align: "left",
    valign: "middle", isTextBox: true, margin: 0, lineSpacingMultiple: 0.98,
  });
});

// validation note under stat grid
const valNoteY = funY + 2 * scH + scGapY + 0.08;
s2.addShape(pres.ShapeType.line, { x: funX, y: valNoteY, w: funW, h: 0, line: { color: LINE, width: 1 } });
s2.addText(
  [
    { text: "Validation per accepted reference:  ", options: { bold: true, color: INK } },
    { text: "two isolated Docker runs, an independent exact-rational numerical check, and a rejected SYNTHETIC negative control.", options: { color: INK } },
  ],
  { x: funX, y: valNoteY + 0.08, w: funW, h: 0.62,
    fontFace: BODY, fontSize: 10.5, align: "left", valign: "top",
    isTextBox: true, margin: 0, lineSpacingMultiple: 1.0 }
);

// -- Bottom: paired recovery table ------------------------------------------
const tblY = 5.18;
s2.addText(
  [
    { text: "Paired recovery probe", options: { bold: true, color: INK } },
    { text: "   — preliminary evidence from three selected cases, not a population-level recovery estimate", options: { italic: true, color: MUTE } },
  ],
  { x: MX, y: tblY, w: CW, h: 0.28, fontFace: BODY, fontSize: 11, align: "left",
    valign: "middle", isTextBox: true, margin: 0 }
);

const tRows = [
  [
    { text: "Notebook", options: { bold: true, color: WHITE, fill: { color: INK }, align: "left" } },
    { text: "Full notebook", options: { bold: true, color: WHITE, fill: { color: INK }, align: "left" } },
    { text: "Dependency slice", options: { bold: true, color: WHITE, fill: { color: INK }, align: "left" } },
    { text: "Outcome", options: { bold: true, color: WHITE, fill: { color: INK }, align: "left" } },
  ],
  [
    { text: "22642 — elbow forces", options: {} },
    { text: "Fails (missing sympy)", options: { color: RED } },
    { text: "Passes · 300 values match oracle", options: { color: GREEN } },
    { text: "Recovered", options: { bold: true, color: GREEN } },
  ],
  [
    { text: "22662 — 3D pendulum", options: { fill: { color: PANEL } } },
    { text: "Fails (missing IPython)", options: { color: RED, fill: { color: PANEL } } },
    { text: "Passes · 15 values match oracle", options: { color: GREEN, fill: { color: PANEL } } },
    { text: "Recovered", options: { bold: true, color: GREEN, fill: { color: PANEL } } },
  ],
  [
    { text: "19519 — CSDL join", options: {} },
    { text: "Fails (missing pandas)", options: { color: RED } },
    { text: "Fails (missing pandas)", options: { color: RED } },
    { text: "Inconclusive", options: { bold: true, color: AMBER } },
  ],
];
s2.addTable(tRows, {
  x: MX, y: tblY + 0.32, w: CW,
  colW: [2.9, 3.0, 4.2, CW - 2.9 - 3.0 - 4.2],
  rowH: [0.3, 0.33, 0.33, 0.33],
  fontFace: BODY, fontSize: 10.5, color: INK,
  valign: "middle", align: "left",
  border: { type: "solid", color: LINE, pt: 0.5 },
  margin: [2, 4, 2, 6],
});

footer(s2, "Sources: docs/ZENODO_FACTORY_MEASUREMENTS.md §1,§4; batch-04/README.md; docs/STATUS.md; pilot 4083 four-stage D3-Gym demo + reviewed evaluator (8/8 controls)", 2);

/* ========================================================================
 * SLIDE 3 — Real LLM-assisted synthesis (batch-04)
 * ===================================================================== */
const s3 = pres.addSlide();
s3.background = { color: WHITE };
kicker(s3, "Proof of concept · Hybrid LLM synthesis");
title(s3, "A real LLM-assisted synthesis is demonstrated, with the factory still gating every validated result");

// -- Pipeline flow (notebook 5859 -> batch-04) ------------------------------
const p3Y = 1.55, p3H = 0.84;
const p3 = [
  ["Notebook 5859", "fingeRNAt TSV, 10,369 rows"],
  ["Python ModelBackend", "context: cells + schema"],
  ["Codex CLI", "gpt-6.2-sol · medium"],
  ["Structured proposals", "model's scientific choices"],
  ["Deterministic recipe engine", "pinned input + oracle"],
  ["Independent oracle + Docker", "2 runs each"],
  ["batch-04", "2 validated artifacts"],
];
const p3Gap = 0.16;
const p3W = (CW - (p3.length - 1) * p3Gap) / p3.length;
p3.forEach((st, i) => {
  const x = MX + i * (p3W + p3Gap);
  const hot = i === 2;
  flowBox(s3, x, p3Y, p3W, p3H, st[0], st[1], {
    fill: hot ? REDSOFT : PANEL,
    borderColor: hot ? RED : LINE,
    borderWidth: hot ? 1.5 : 1,
    headerColor: hot ? RED : INK,
    hSize: 10.5,
  });
  if (i < p3.length - 1) arrow(s3, x + p3W + 0.005, p3Y + p3H / 2 - 0.11, p3Gap - 0.01, RED);
});

// -- Left column: what happened (stat callouts + facts) ---------------------
const colY = 2.68;
const leftW = 6.0;
// three big stats row
const bs = [
  ["1", "successful inference\n(~10 s wall time)"],
  ["5", "recorded attempts\nacross phases"],
  ["108", "numerical comparisons\n(4 Docker runs)"],
];
const bsGap = 0.28;
const bsW = (leftW - 2 * bsGap) / 3;
bs.forEach((b, i) => {
  const x = MX + i * (bsW + bsGap);
  s3.addShape(pres.ShapeType.roundRect, { x, y: colY, w: bsW, h: 1.08, rectRadius: 0.06, fill: { color: PANEL }, line: { color: LINE, width: 1 } });
  s3.addText(b[0], { x, y: colY + 0.08, w: bsW, h: 0.5, fontFace: HEAD, fontSize: 28, bold: true, color: RED, align: "center", valign: "middle", isTextBox: true, margin: 0 });
  s3.addText(b[1], { x: x + 0.08, y: colY + 0.56, w: bsW - 0.16, h: 0.48, fontFace: BODY, fontSize: 9.5, color: INK, align: "center", valign: "top", isTextBox: true, margin: 0, lineSpacingMultiple: 0.95 });
});

// facts list
const fY = colY + 1.28;
s3.addText(
  [
    { text: "Real Codex call via existing ChatGPT authentication; no paid API.", options: { bullet: { code: "2022" }, breakLine: true } },
    { text: "2 validated artifacts = one distinct scientific computation family.", options: { bullet: { code: "2022" }, breakLine: true } },
    { text: "RNA–ligand contact distance grouped by interaction type (9 groups).", options: { bullet: { code: "2022" }, breakLine: true } },
    { text: "Model's scientific choices preserved; factory applied plumbing + one cosmetic instruction fix.", options: { bullet: { code: "2022" } } },
  ],
  { x: MX, y: fY, w: leftW, h: 1.5, fontFace: BODY, fontSize: 11, color: INK,
    align: "left", valign: "top", isTextBox: true, margin: 0, paraSpaceAfter: 6,
    lineSpacingMultiple: 1.0 }
);

// status line
s3.addShape(pres.ShapeType.roundRect, { x: MX, y: fY + 1.56, w: leftW, h: 0.62, rectRadius: 0.06, fill: { color: REDSOFT }, line: { color: RED, width: 1 } });
s3.addText(
  [
    { text: "Status:  ", options: { bold: true, color: RED } },
    { text: "a working hybrid LLM-assisted synthesis proof of concept — not yet fully intervention-free production.", options: { color: INK } },
  ],
  { x: MX + 0.14, y: fY + 1.56, w: leftW - 0.28, h: 0.62, fontFace: BODY, fontSize: 10.5,
    align: "left", valign: "middle", isTextBox: true, margin: 0, lineSpacingMultiple: 1.0 }
);

// -- Right column: next experiments + limitations ---------------------------
const rightX = MX + leftW + 0.5;
const rightW = CW - leftW - 0.5;

s3.addText("Next experiments", {
  x: rightX, y: colY, w: rightW, h: 0.3, fontFace: BODY, fontSize: 13, bold: true, color: INK,
  align: "left", valign: "middle", isTextBox: true, margin: 0,
});
const nexts = [
  "Scale synthesis across diverse, rights-cleared notebooks; measure conversion yield.",
  "Run Simo's Qwen / GLM D3-Gym creation experiments with evaluator controls.",
  "Evaluate independent blinded solvers and quantify reliability.",
];
const nY = colY + 0.36;
nexts.forEach((t, i) => {
  const y = nY + i * 0.62;
  s3.addShape(pres.ShapeType.ellipse, { x: rightX, y: y + 0.02, w: 0.34, h: 0.34, fill: { color: RED }, line: { type: "none" } });
  s3.addText(String(i + 1), { x: rightX, y: y + 0.02, w: 0.34, h: 0.34, fontFace: BODY, fontSize: 13, bold: true, color: WHITE, align: "center", valign: "middle", isTextBox: true, margin: 0 });
  s3.addText(t, { x: rightX + 0.46, y: y - 0.04, w: rightW - 0.46, h: 0.58, fontFace: BODY, fontSize: 11, color: INK, align: "left", valign: "middle", isTextBox: true, margin: 0, lineSpacingMultiple: 1.0 });
});

const limY = nY + 3 * 0.62 + 0.1;
s3.addShape(pres.ShapeType.line, { x: rightX, y: limY, w: rightW, h: 0, line: { color: LINE, width: 1 } });
s3.addText(
  [
    { text: "Main limitations:  ", options: { bold: true, color: INK } },
    { text: "dataset eligibility, task diversity, model quota, an unverified isolation boundary, and incomplete downstream evaluation.", options: { color: INK } },
  ],
  { x: rightX, y: limY + 0.1, w: rightW, h: 0.9, fontFace: BODY, fontSize: 10.5,
    align: "left", valign: "top", isTextBox: true, margin: 0, lineSpacingMultiple: 1.05 }
);

footer(s3, "Sources: docs/ZENODO_FACTORY_MEASUREMENTS.md §3,§5,§7; experiments/zenodo_d3_factory/production-batch-04.json; batch-04/README.md", 3);

// ----- speaker notes (also exported separately to speaker_notes.md) --------
s1.addNotes("Our team turns public scientific notebooks into reproducible benchmark tasks. Omar recovers notebooks from the Zenodo catalog; I convert them into standalone, reference-validated tasks; Simo turns those into D3-Gym tasks. My factory acquires a source with its provenance, slices the AST to isolate the computation being probed, builds a recipe either deterministically or by LLM synthesis, then attaches a standalone gold program and an independent oracle. Every task is validated in two isolated Docker runs before it is exported as matched_tasks. The design reuses the AutoSDT selection and slicing sequence but is an original implementation, and it feeds directly into Simo's D3-Gym workflow.");
s2.addNotes("These are the measured results. From Omar's 879 reproducible notebooks and 400 exploratory license matches, we acquired 125 sources and produced 27 reference-validated candidate artifacts across five batches: three in the pilot, then ten, nine, three and two. Each accepted reference runs twice in network-disabled Docker, matches an independent exact-rational oracle, and rejects a synthetic negative control. The table shows a small paired probe: for notebooks 22642 and 22662 the full notebook fails on a missing dependency it never reaches, while the dependency slice runs and matches the oracle — 300 and 15 values. For 19519 both arms fail on missing pandas, so it is inconclusive. This is preliminary evidence from three selected cases, not a recovery rate. Separately, the pilot already demonstrated the full four-stage D3-Gym creation on task 4083 with a reviewed evaluator. I am not claiming all 27 are fully evaluated benchmark tasks.");
s3.addNotes("This batch is the first produced by a real unattended model. For a previously unprocessed notebook, 5859, the context — cells and dataset schema, but no gold or oracle — went to a Python ModelBackend and then to the Codex CLI using our existing ChatGPT authentication, model gpt-6.2-sol at medium reasoning. One call succeeded in about ten seconds; across phases there were five recorded attempts, including failures. The model chose to summarize RNA–ligand contact distance grouped by interaction type, producing two artifacts that are one distinct scientific computation family. We preserved the model's scientific choices and only added mechanical plumbing plus one cosmetic instruction fix. Four Docker runs and 108 numerical comparisons gated the result. So this is a working hybrid proof of concept, not yet intervention-free production. Next: scale across diverse rights-cleared notebooks and measure yield; run Simo's Qwen and GLM creation experiments with evaluator controls; and evaluate blinded solvers for reliability. The main limitations are dataset eligibility, task diversity, model quota, an unverified isolation boundary, and incomplete downstream evaluation.");

pres.writeFile({ fileName: "Scientific_Notebook_Agents_Progress.pptx" }).then((fn) => {
  console.log("Wrote " + fn);
});
