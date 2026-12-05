# -*- coding: utf-8 -*-
import html as html_lib
import json
import math
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "out"
OUT.mkdir(exist_ok=True)

with open(OUT / "benchmark_re.json", encoding="utf-8") as f:
    data = json.load(f)
meta = data["meta"]
rows = data["rows"]

# 视觉层级配色：
# - M0 琥珀棕（与下方间距大，保持沉稳）
# - M1 深皇家蓝 vs M2 深森林绿（主力常用档，高对比强区分）
# - M3 中石板灰（可读但不抢 M1/M2 风头）
# - M4 浅灰（弱化存在感，非必要不考虑）
TCOL = {
    "M0": "#b45309",
    "M1": "#1d4ed8",
    "M2": "#15803d",
    "M3": "#475569",
    "M4": "#94a3b8",
    "仅R": "#cbd5e1",
}

def build_static_svg(meta_obj, row_list):
    """生成适配 GitHub README (~830px 栏宽) 的清晰静态三轴矢量图 out/benchmark_re.svg。"""
    cuts = meta_obj["cuts"]
    dual = [r for r in row_list if r["avail"] == "双池"]
    # 980px 画布在 GitHub 830px 栏宽下缩放约 0.85x，12.5px 字号实显 ~10.6px，清晰可读
    W, H, TOP, BOT = 980, 1180, 88, 1135
    axes = [
        {"key": "S_plan", "label": "M0 规划", "sub": "0.7R + 0.3E", "x": 185,
         "cut": cuts["M0"], "cutLbl": "M0", "cutCol": "#b45309"},
        {"key": "S_exec", "label": "M1 执行", "sub": "0.3R + 0.7E", "x": 495,
         "cut": cuts["M1"], "cutLbl": "M1", "cutCol": "#1d4ed8"},
        {"key": "E", "label": "M2–M4 纯执行", "sub": "1.0E", "x": 805,
         "cut": cuts["M2"], "cutLbl": "M2", "cutCol": "#15803d",
         "cut2": cuts["M3"], "cut2Lbl": "M3 截止", "cut2Col": "#64748b"},
    ]
    vals = []
    for r in dual:
        for ax in axes:
            v = r.get(ax["key"])
            if v not in ("", None) and float(v) >= 0:
                vals.append(float(v))
    ymin = 0.0
    ymax = max(1.6, math.ceil((max(vals) if vals else 1.6) * 10) / 10 + 0.05)

    def py(v):
        return BOT - ((v - ymin) / (ymax - ymin)) * (BOT - TOP)

    def relax_y(arr, min_gap=16.5):
        if not arr:
            return
        arr.sort(key=lambda p: p["y"])
        for p in arr:
            p["ly"] = p["y"]
        for _ in range(35):
            moved = False
            for i in range(1, len(arr)):
                diff = arr[i]["ly"] - arr[i - 1]["ly"]
                if diff < min_gap:
                    push = (min_gap - diff) / 2.0
                    arr[i - 1]["ly"] -= push
                    arr[i]["ly"] += push
                    moved = True
            for p in arr:
                p["ly"] = max(TOP + 6, min(BOT - 4, p["ly"]))
            if not moved:
                break
        for i in range(1, len(arr)):
            if arr[i]["ly"] - arr[i - 1]["ly"] < min_gap - 2:
                arr[i]["hid"] = True

    esc = html_lib.escape
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        '<style>'
        'text{font-family:-apple-system,"Segoe UI","Noto Sans SC",sans-serif}'
        '.title{font-size:16px;font-weight:700;fill:#0f172a}'
        '.sub{font-size:12px;fill:#64748b}'
        '.ax-t{font-size:14.5px;font-weight:700}'
        '.ax-s{font-size:11.5px;fill:#64748b}'
        '.tk{font-size:11.5px;fill:#94a3b8}'
        '.lbl{font-size:12px}'
        '</style>',
        f'<rect width="{W}" height="{H}" rx="10" fill="#ffffff" stroke="#e2e8f0"/>',
        f'<text x="20" y="28" class="title">LLM 能力分档（{esc(str(meta_obj.get("generated_at", "")))}）</text>',
        f'<text x="20" y="47" class="sub">基准 DeepSeek V4.1 Flash 1017 = 1.000 · '
        f'M0 {meta_obj["tier_counts"].get("M0",0)} / M1 {meta_obj["tier_counts"].get("M1",0)} / '
        f'M2 {meta_obj["tier_counts"].get("M2",0)} / M3 {meta_obj["tier_counts"].get("M3",0)} / '
        f'M4 {meta_obj["tier_counts"].get("M4",0)} · ★ 免费可用</text>',
    ]

    v = 0.0
    while v <= ymax + 1e-6:
        y = py(v)
        parts.append(f'<line x1="38" y1="{y:.1f}" x2="{W - 14}" y2="{y:.1f}" stroke="#eef2f6" stroke-width="1"/>')
        parts.append(f'<text x="33" y="{y + 4:.1f}" class="tk" text-anchor="end">{v:.1f}</text>')
        v = round(v + 0.2, 1)

    for ax in axes:
        x = ax["x"]
        parts.append(f'<text x="{x}" y="66" class="ax-t" fill="{ax["cutCol"]}" text-anchor="middle">{esc(ax["label"])}</text>')
        parts.append(f'<text x="{x}" y="81" class="ax-s" text-anchor="middle">{esc(ax["sub"])}</text>')
        parts.append(f'<line x1="{x}" y1="{TOP}" x2="{x}" y2="{BOT}" stroke="#cbd5e1" stroke-width="2"/>')

        cy = py(ax["cut"])
        parts.append(f'<line x1="{x - 125}" y1="{cy:.1f}" x2="{x + 125}" y2="{cy:.1f}" stroke="{ax["cutCol"]}" stroke-width="1.6" stroke-dasharray="5 3" opacity="0.85"/>')
        parts.append(f'<text x="{x + 128}" y="{cy + 4:.1f}" class="tk" fill="{ax["cutCol"]}" font-weight="700">{esc(ax["cutLbl"])} {ax["cut"]:.2f}</text>')

        if "cut2" in ax:
            cy2 = py(ax["cut2"])
            parts.append(f'<line x1="{x - 125}" y1="{cy2:.1f}" x2="{x + 125}" y2="{cy2:.1f}" stroke="{ax["cut2Col"]}" stroke-width="1.5" stroke-dasharray="5 3" opacity="0.8"/>')
            parts.append(f'<text x="{x + 128}" y="{cy2 + 4:.1f}" class="tk" fill="{ax["cut2Col"]}" font-weight="700">{esc(ax["cut2Lbl"])} {ax["cut2"]:.2f}</text>')

        pts = []
        for r in dual:
            raw = r.get(ax["key"])
            if raw in ("", None):
                continue
            val = float(raw)
            if val < ymin:
                continue
            pts.append({"r": r, "v": val, "y": py(val), "hid": False})
        pts.sort(key=lambda p: -p["v"])
        right_side = [p for i, p in enumerate(pts) if i % 2 == 0]
        left_side = [p for i, p in enumerate(pts) if i % 2 == 1]
        relax_y(right_side)
        relax_y(left_side)

        for arr, d in ((right_side, 1), (left_side, -1)):
            for p in arr:
                r = p["r"]
                col = TCOL.get(r["tier"], "#475569")
                lx = x + d * 12
                op = "0.55" if r["tier"] == "M4" else "1"
                parts.append(f'<circle cx="{x}" cy="{p["y"]:.1f}" r="4.2" fill="{col}" stroke="{col}" stroke-width="1" opacity="{op}"/>')
                if not p["hid"]:
                    parts.append(f'<line x1="{x}" y1="{p["y"]:.1f}" x2="{lx - d * 2}" y2="{p["ly"]:.1f}" stroke="{col}" stroke-width="0.8" opacity="0.4"/>')
                    star = "★" if r.get("free_channels") else ""
                    sn = r["name"] if len(r["name"]) <= 15 else r["name"][:14] + "…"
                    lbl = f"{star}{sn} {p['v']:.2f}" if d > 0 else f"{p['v']:.2f} {star}{sn}"
                    anc = "start" if d > 0 else "end"
                    fw = ' font-weight="600"' if r["tier"] in ("M1", "M2") else ""
                    parts.append(f'<text x="{lx}" y="{p["ly"] + 4:.1f}" class="lbl" fill="{col}" opacity="{op}" text-anchor="{anc}"{fw}>{esc(lbl)}</text>')

    parts.append("</svg>")
    return "\n".join(parts)

def update_readme_tables(meta_obj, row_list):
    """自动更新 README.md 中 <!-- AUTO-TABLE-START --> 与 <!-- AUTO-TABLE-END --> 之间的速查表。"""
    readme_path = BASE / "README.md"
    if not readme_path.exists():
        return
    txt = readme_path.read_text(encoding="utf-8")
    start_tag, end_tag = "<!-- AUTO-TABLE-START -->", "<!-- AUTO-TABLE-END -->"
    if start_tag not in txt or end_tag not in txt:
        return

    lines = [
        start_tag,
        "",
        "### M0 / M1 速查表",
        "",
        "| 档位 | 模型 | M0 规划 | M1 执行 | R | E | 免费渠道 |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for r in row_list:
        if r["tier"] not in ("M0", "M1"):
            continue
        fc = r["free_channels"] or "—"
        sp = f"{r['S_plan']:.3f}" if r["S_plan"] != "" else "—"
        se = f"{r['S_exec']:.3f}" if r["S_exec"] != "" else "—"
        rv = f"{r['R']:.3f}" if r["R"] != "" else "—"
        ev = f"{r['E']:.3f}" if r["E"] != "" else "—"
        lines.append(f"| **{r['tier']}** | {r['name']} | {sp} | {se} | {rv} | {ev} | {fc} |")

    fc_path = OUT / "free_channels.json"
    if fc_path.exists():
        with open(fc_path, encoding="utf-8") as f:
            fc_data = json.load(f)
        task_m12 = [e for e in fc_data.get("entries", []) if e["tier"] in ("M1", "M2") and e["capacity"] == "task"]
        if task_m12:
            lines += [
                "",
                f"### M1 / M2 长任务免费渠道（共 {len(task_m12)} 条 `task` 级，完整 86 渠道见 [`out/free_channels.csv`](out/free_channels.csv)）",
                "",
                "| 档位 | 模型 | 渠道 | Model ID | 执行 E |",
                "| --- | --- | --- | --- | ---: |",
            ]
            for e in task_m12[:20]:
                ev = f"{e['E']:.3f}" if e["E"] != "" else "—"
                lines.append(f"| **{e['tier']}** | {e['display_name']} | `{e['provider']}` | `{e['model_id']}` | {ev} |")

    lines += ["", end_tag]
    new_block = "\n".join(lines)
    txt_new = re.sub(re.escape(start_tag) + r".*?" + re.escape(end_tag), new_block, txt, flags=re.S)
    readme_path.write_text(txt_new, encoding="utf-8")

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>LLM Benchmark Plane</title>
<style>
:root{--bg:#f8fafc;--card:#fff;--ink:#0f172a;--mut:#64748b;--line:#e2e8f0;
--m0:#b45309;--m1:#1d4ed8;--m2:#15803d;--m3:#475569;--m4:#94a3b8;--ro:#cbd5e1}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:13.5px/1.5 -apple-system,"Segoe UI","Noto Sans SC",system-ui,sans-serif}
.wrap{max-width:1440px;margin:0 auto;padding:20px 20px 60px}
h1{font-size:19px;margin:0 0 4px}
.sub{color:var(--mut);font-size:12.5px;margin-bottom:10px}
.refbar{display:flex;gap:14px;flex-wrap:wrap;background:#fff;border:1px solid var(--line);border-radius:10px;padding:9px 14px;margin-bottom:10px;font-size:12px}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:var(--mut);margin-bottom:10px}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px;vertical-align:middle}
.controls{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
input[type=search]{border:1px solid var(--line);border-radius:8px;padding:6px 10px;font-size:12.5px;width:210px;background:#fff;outline:none}
.btn{border:1px solid var(--line);background:#fff;border-radius:8px;padding:5px 11px;font-size:12px;cursor:pointer;color:var(--ink)}
.btn.on{background:#0f172a;color:#fff;border-color:#0f172a}
.chart-box{background:#fff;border:1px solid var(--line);border-radius:12px;padding:12px 14px 16px;margin-bottom:18px;overflow-x:auto}
svg{width:100%;height:auto;display:block;min-width:1120px}
.ax-title{font-size:13.5px;font-weight:700}
.ax-sub{font-size:11px;fill:#64748b}
.tick{font-size:11px;fill:#94a3b8;font-variant-numeric:tabular-nums}
.pt{cursor:pointer}
.pt text{font-size:11.5px;font-variant-numeric:tabular-nums}
.pt.t-m1 text,.pt.t-m2 text{font-weight:600}
.pt.t-m4{opacity:0.55}
.pt.hl{opacity:1}
.pt.hl text{font-weight:700;font-size:12.5px}
.pt.hl circle{r:6.2;stroke:#0f172a;stroke-width:2}
.pt.hid text,.pt.hid .ldr{display:none}
.pt.hid.hl text,.pt.hid.hl .ldr{display:inline}
.ldr{stroke-width:0.8;opacity:0.42}
.link-line{fill:none;stroke:#0f172a;stroke-width:2;stroke-dasharray:4 3;pointer-events:none}
.tip{position:fixed;pointer-events:none;background:#0f172a;color:#fff;padding:10px 13px;border-radius:9px;
font-size:12px;line-height:1.55;opacity:0;transition:opacity .1s;z-index:20;box-shadow:0 8px 24px rgba(0,0,0,.22);max-width:360px}
.tip .k{color:#94a3b8}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;overflow:hidden}
.tbl-head{display:flex;justify-content:space-between;align-items:center;padding:10px 14px;border-bottom:1px solid var(--line);background:#f8fafc;font-size:12.5px;font-weight:600}
table{border-collapse:collapse;width:100%;font-size:12.5px}
th{background:#f1f5f9;color:var(--mut);font-weight:600;font-size:11.5px;padding:8px 10px;text-align:left;border-bottom:1px solid var(--line);cursor:pointer;user-select:none;white-space:nowrap}
th:hover{color:var(--ink)}
td{padding:6px 10px;border-bottom:1px solid #f1f5f9;vertical-align:middle;white-space:nowrap}
tr:hover{background:#f8fafc}
tr.is-low{background:#fffbeb}
tr.is-m4{color:#94a3b8}
.num{text-align:right;font-variant-numeric:tabular-nums}
.badge{display:inline-block;padding:1px 6px;border-radius:5px;font-size:11px;font-weight:600;margin-left:3px}
.t-M0{background:#fef3c7;color:#92400e;border:1px solid #f59e0b}
.t-M1{background:#dbeafe;color:#1e3a8a;border:1px solid #60a5fa}
.t-M2{background:#dcfce7;color:#166534;border:1px solid #4ade80}
.t-M3{background:#e2e8f0;color:#334155;border:1px solid #94a3b8}
.t-M4{background:#f8fafc;color:#94a3b8;border:1px solid #e2e8f0}
.t-RO{background:#f8fafc;color:#94a3b8;border:1px dashed #cbd5e1}
.b-eff{background:#e2e8f0;color:#334155}
.b-low{background:#fef3c7;color:#92400e}
.b-free{background:#f3e8ff;color:#6b21a8;border:1px solid #d8b4fe}
.b-shr{background:#f1f5f9;color:#475569}
</style></head><body><div class="wrap">
<h1>LLM 能力分档</h1>
<div class="sub" id="subline"></div>
<div class="refbar" id="refbar"></div>
<div class="legend" id="legend"></div>
<div class="controls">
  <input type="search" id="q" placeholder="搜索模型或渠道…">
  <button class="btn on" data-f="dual">双池</button>
  <button class="btn" data-f="all">全部</button>
  <button class="btn" data-f="free">免费可用</button>
  <button class="btn" data-f="low">低思考</button>
  <span class="sub" style="margin:0 0 0 auto" id="cnt"></span>
</div>

<div class="chart-box">
  <svg id="chart" viewBox="0 0 1380 1200" role="img"></svg>
</div>

<div class="card">
  <div class="tbl-head">
    <span>模型列表</span>
    <span style="font-weight:400;color:var(--mut)" id="tbl-cnt"></span>
  </div>
  <div style="overflow-x:auto">
    <table>
      <thead><tr>
        <th data-k="rank" class="num">#</th>
        <th data-k="tier">档位</th>
        <th data-k="name">模型</th>
        <th data-k="effort_tags">思考</th>
        <th data-k="S_plan" class="num">M0 规划</th>
        <th data-k="S_exec" class="num">M1 执行</th>
        <th data-k="R" class="num">R</th>
        <th data-k="E" class="num">E</th>
        <th data-k="n_total" class="num">源数(R/E)</th>
        <th data-k="shrink_note">备注</th>
        <th data-k="free_channels">免费渠道</th>
      </tr></thead>
      <tbody id="tb"></tbody>
    </table>
  </div>
</div>
<div class="tip" id="tip"></div>
</div>

<script>
const META = __META__;
const ROWS = __ROWS__;
const CUTS = META.cuts;
const TCOL = { M0: "#b45309", M1: "#1d4ed8", M2: "#15803d", M3: "#475569", M4: "#94a3b8", "仅R": "#cbd5e1" };

document.getElementById("subline").textContent =
  `基准 DeepSeek V4.1 Flash 1017 = 1.000 · R ${META.r_sources.length} 源 / E ${META.e_sources.length} 源 · 更新 ${META.generated_at} · 悬停或点击高亮三轴连线`;

document.getElementById("refbar").innerHTML =
  `<span>分档线：<b>M0 ≥ ${CUTS.M0}</b> · <b>M1 ≥ ${CUTS.M1}</b> · <b>M2 ≥ ${CUTS.M2}</b> · <b>M3 截止 ≥ ${CUTS.M3}</b></span>`+
  `<span>数量：M0 <b>${META.tier_counts.M0||0}</b> · M1 <b>${META.tier_counts.M1||0}</b> · M2 <b>${META.tier_counts.M2||0}</b> · M3 <b>${META.tier_counts.M3||0}</b> · M4 <b>${META.tier_counts.M4||0}</b> · 仅R <b>${META.tier_counts["仅R"]||0}</b></span>`;

document.getElementById("legend").innerHTML =
  `<span><i class="dot" style="background:var(--m0)"></i>M0 规划</span>`+
  `<span><i class="dot" style="background:var(--m1)"></i>M1 执行</span>`+
  `<span><i class="dot" style="background:var(--m2)"></i>M2 细则执行</span>`+
  `<span><i class="dot" style="background:var(--m3)"></i>M3 轻量</span>`+
  `<span><i class="dot" style="background:var(--m4)"></i>M4 不推荐</span>`+
  `<span>★ 免费可用</span>`;

let filter = "dual", query = "", sortKey = "rank", sortAsc = true, pinnedKey = null;
const NS = "http://www.w3.org/2000/svg";
const svg = document.getElementById("chart"), tip = document.getElementById("tip");

function el(n, a={}, p){
  const e = document.createElementNS(NS, n);
  for(const k in a) e.setAttribute(k, a[k]);
  if(p) p.appendChild(e);
  return e;
}

function getFiltered(){
  return ROWS.filter(r => {
    if(filter === "dual" && r.avail !== "双池") return false;
    if(filter === "low" && r.effort === "default") return false;
    if(filter === "free" && !r.free_channels) return false;
    if(query){
      const hay = (r.name + " " + r.key + " " + r.tier + " " + r.free_channels + " " + r.effort_tags).toLowerCase();
      if(!hay.includes(query)) return false;
    }
    return true;
  });
}

function drawChart(list){
  svg.innerHTML = "";
  const W = 1380, H = 1200, TOP = 62, BOT = 1160;
  const AXES = [
    { key: "S_plan", label: "M0 规划", sub: "0.7R + 0.3E", x: 225, cut: CUTS.M0, cutLbl: "M0", cutCol: "#b45309" },
    { key: "S_exec", label: "M1 执行", sub: "0.3R + 0.7E", x: 690, cut: CUTS.M1, cutLbl: "M1", cutCol: "#1d4ed8" },
    { key: "E",      label: "M2–M4 纯执行", sub: "1.0E",   x: 1155, cut: CUTS.M2, cutLbl: "M2", cutCol: "#15803d", cut2: CUTS.M3, cut2Lbl: "M3 截止", cut2Col: "#64748b" },
  ];

  const vals = [];
  list.forEach(r => AXES.forEach(ax => {
    const v = r[ax.key];
    if(v !== "" && v !== null && !isNaN(Number(v)) && Number(v) >= 0) vals.push(Number(v));
  }));
  const YMIN = 0.0;
  const YMAX = Math.max(1.6, Math.ceil((vals.length ? Math.max(...vals) : 1.6) * 10) / 10 + 0.05);
  const py = v => BOT - ((v - YMIN) / (YMAX - YMIN)) * (BOT - TOP);

  for(let v = 0; v <= YMAX + 1e-6; v = Math.round((v + 0.2) * 10) / 10){
    const y = py(v);
    el("line", { x1: 42, y1: y, x2: W - 20, y2: y, stroke: "#eef2f6", "stroke-width": 1 }, svg);
    el("text", { x: 36, y: y + 4, class: "tick", "text-anchor": "end" }, svg).textContent = v.toFixed(1);
  }

  const linkLayer = el("g", {}, svg);
  const posByModel = {};

  AXES.forEach(ax => {
    el("text", { x: ax.x, y: 22, class: "ax-title", fill: ax.cutCol, "text-anchor": "middle" }, svg).textContent = ax.label;
    el("text", { x: ax.x, y: 39, class: "ax-sub", "text-anchor": "middle" }, svg).textContent = ax.sub;
    el("line", { x1: ax.x, y1: TOP, x2: ax.x, y2: BOT, stroke: "#cbd5e1", "stroke-width": 2 }, svg);

    const cy = py(ax.cut);
    el("line", { x1: ax.x - 165, y1: cy, x2: ax.x + 165, y2: cy, stroke: ax.cutCol, "stroke-width": 1.6, "stroke-dasharray": "5 3", opacity: 0.85 }, svg);
    el("text", { x: ax.x + 168, y: cy + 4, class: "tick", fill: ax.cutCol, "font-weight": "700" }, svg).textContent = `${ax.cutLbl} ${ax.cut.toFixed(3)}`;
    if (ax.cut2 !== undefined) {
      const cy2 = py(ax.cut2);
      el("line", { x1: ax.x - 165, y1: cy2, x2: ax.x + 165, y2: cy2, stroke: ax.cut2Col, "stroke-width": 1.5, "stroke-dasharray": "5 3", opacity: 0.8 }, svg);
      el("text", { x: ax.x + 168, y: cy2 + 4, class: "tick", fill: ax.cut2Col, "font-weight": "700" }, svg).textContent = `${ax.cut2Lbl} ${ax.cut2.toFixed(3)}`;
    }

    const pts = [];
    list.forEach(r => {
      const raw = r[ax.key];
      if(raw === "" || raw === null || raw === undefined) return;
      const v = Number(raw);
      if(isNaN(v) || v < YMIN) return;
      pts.push({ r, v, y: py(v) });
      posByModel[r.key] = posByModel[r.key] || [];
      posByModel[r.key].push({ x: ax.x, y: py(v) });
    });
    pts.sort((a, b) => b.v - a.v);

    const leftSide = [], rightSide = [];
    pts.forEach((p, i) => (i % 2 === 0 ? rightSide : leftSide).push(p));

    function relaxY(arr, minGap){
      if(!arr.length) return;
      arr.sort((a, b) => a.y - b.y);
      arr.forEach(p => { p.ly = p.y; });
      for(let pass = 0; pass < 35; pass++){
        let moved = false;
        for(let i = 1; i < arr.length; i++){
          const diff = arr[i].ly - arr[i - 1].ly;
          if(diff < minGap){
            const push = (minGap - diff) / 2;
            arr[i - 1].ly -= push;
            arr[i].ly += push;
            moved = true;
          }
        }
        arr.forEach(p => { p.ly = Math.max(TOP + 6, Math.min(BOT - 4, p.ly)); });
        if(!moved) break;
      }
      for(let i = 1; i < arr.length; i++){
        if(arr[i].ly - arr[i - 1].ly < minGap - 2) arr[i].hid = true;
      }
    }
    relaxY(rightSide, 15.5);
    relaxY(leftSide, 15.5);

    const drawSide = (arr, dir) => {
      arr.forEach(p => {
        const r = p.r;
        const col = TCOL[r.tier] || "#475569";
        const tTag = r.tier === "仅R" ? "t-ro" : `t-${r.tier.toLowerCase()}`;
        const cls = ["pt", tTag, p.hid ? "hid" : ""].filter(Boolean).join(" ");
        const g = el("g", { class: cls, "data-key": r.key }, svg);
        const lx = ax.x + dir * 16;
        el("line", { x1: ax.x, y1: p.y, x2: lx - dir * 2, y2: p.ly, class: "ldr", stroke: col }, g);
        el("circle", {
          cx: ax.x, cy: p.y, r: 4.6,
          fill: r.avail !== "双池" ? "#fff" : col,
          stroke: col, "stroke-width": r.avail !== "双池" ? 1.8 : 1,
        }, g);
        const star = r.free_channels ? "★ " : "";
        const shortName = r.name.length > 20 ? r.name.slice(0, 19) + "…" : r.name;
        const label = dir > 0 ? `${star}${shortName} (${p.v.toFixed(2)})` : `(${p.v.toFixed(2)}) ${star}${shortName}`;
        el("text", { x: lx, y: p.ly + 4, fill: col, "text-anchor": dir > 0 ? "start" : "end" }, g).textContent = label;

        g.addEventListener("mouseenter", e => highlightModel(r, e));
        g.addEventListener("mousemove", e => moveTip(e));
        g.addEventListener("mouseleave", () => { if(!pinnedKey) clearHighlight(); });
        g.addEventListener("click", () => {
          if(pinnedKey === r.key){ pinnedKey = null; clearHighlight(); }
          else { pinnedKey = r.key; highlightModel(r); }
        });
      });
    };
    drawSide(rightSide, 1);
    drawSide(leftSide, -1);
  });

  function highlightModel(r, e){
    svg.querySelectorAll(".pt").forEach(el => {
      el.classList.toggle("hl", el.dataset.key === r.key);
    });
    linkLayer.innerHTML = "";
    const coords = (posByModel[r.key] || []).sort((a, b) => a.x - b.x);
    if(coords.length >= 2){
      el("polyline", { points: coords.map(c => `${c.x},${c.y}`).join(" "), class: "link-line" }, linkLayer);
    }
    tip.innerHTML = `<b>[${r.tier}] ${r.name}</b> <span class="k">[${r.effort_tags} · ${r.avail}]</span><br>
      <span class="k">M0 规划</span> <b>${r.S_plan===""?"—":Number(r.S_plan).toFixed(3)}</b>　<span class="k">M1 执行</span> <b>${r.S_exec===""?"—":Number(r.S_exec).toFixed(3)}</b><br>
      <span class="k">R</span> ${r.R===""?"—":Number(r.R).toFixed(3)} (${r.n_R})　<span class="k">E</span> ${r.E===""?"—":Number(r.E).toFixed(3)} (${r.n_E})<br>
      ${r.shrink_note ? `<span class="k">备注</span> ${r.shrink_note}<br>` : ""}
      ${r.free_channels ? `<span class="k">免费</span> ${r.free_channels}<br>` : ""}
      ${r.sources_R ? `<span class="k">R 源</span> ${r.sources_R}<br>` : ""}
      ${r.sources_E ? `<span class="k">E 源</span> ${r.sources_E}` : ""}`;
    tip.style.opacity = 1;
    if(e) moveTip(e);
  }
  function clearHighlight(){
    svg.querySelectorAll(".pt").forEach(el => { el.classList.remove("hl"); });
    linkLayer.innerHTML = "";
    tip.style.opacity = 0;
  }
}

function moveTip(e){
  const pad = 14; let x = e.clientX + pad, y = e.clientY + pad;
  const rect = tip.getBoundingClientRect();
  if(x + rect.width > innerWidth - 8) x = e.clientX - rect.width - pad;
  if(y + rect.height > innerHeight - 8) y = e.clientY - rect.height - pad;
  tip.style.left = x + "px"; tip.style.top = y + "px";
}

function renderTable(list){
  const tOrd = { M0: 0, M1: 1, M2: 2, M3: 3, M4: 4, "仅R": 5 };
  const sorted = list.slice().sort((a, b) => {
    let va = a[sortKey], vb = b[sortKey];
    if(sortKey === "tier") return sortAsc ? (tOrd[va]-tOrd[vb]) : (tOrd[vb]-tOrd[va]);
    const numKeys = new Set(["rank","S_plan","S_exec","R","E","n_total"]);
    if(numKeys.has(sortKey)){
      va = (va === "" || va == null) ? -999 : Number(va);
      vb = (vb === "" || vb == null) ? -999 : Number(vb);
      return sortAsc ? va - vb : vb - va;
    }
    return sortAsc ? String(va).localeCompare(String(vb)) : String(vb).localeCompare(String(va));
  });
  document.getElementById("tbl-cnt").textContent = `${sorted.length} 条`;
  document.getElementById("tb").innerHTML = sorted.map(r => {
    const tCls = r.tier === "仅R" ? "t-RO" : `t-${r.tier}`;
    const effCls = r.effort === "default" ? "b-eff" : "b-low";
    const rowCls = [r.effort !== "default" ? "is-low" : "", r.tier === "M4" ? "is-m4" : ""].filter(Boolean).join(" ");
    const shrHtml = r.shrink_note ? `<span class="badge b-shr">${r.shrink_note}</span>` : `<span style="color:#cbd5e1">—</span>`;
    const freeHtml = r.free_channels ? r.free_channels.split(", ").map(x=>`<span class="badge b-free">${x}</span>`).join(" ") : `<span style="color:#cbd5e1">—</span>`;
    return `<tr class="${rowCls}">
      <td class="num" style="color:var(--mut)">${r.rank}</td>
      <td><span class="badge ${tCls}">${r.tier}</span></td>
      <td><b>${r.name}</b></td>
      <td><span class="badge ${effCls}">${r.effort_tags}</span></td>
      <td class="num" style="color:var(--m0)"><b>${r.S_plan===""?"—":Number(r.S_plan).toFixed(3)}</b></td>
      <td class="num" style="color:var(--m1)"><b>${r.S_exec===""?"—":Number(r.S_exec).toFixed(3)}</b></td>
      <td class="num">${r.R===""?"—":Number(r.R).toFixed(3)}</td>
      <td class="num" style="color:var(--m2)">${r.E===""?"—":Number(r.E).toFixed(3)}</td>
      <td class="num">${r.n_total} <span style="color:var(--mut)">(${r.n_R}/${r.n_E})</span></td>
      <td>${shrHtml}</td>
      <td>${freeHtml}</td>
    </tr>`;
  }).join("");
}

function update(){
  const list = getFiltered();
  document.getElementById("cnt").textContent = `${list.length} / ${ROWS.length}`;
  drawChart(list);
  renderTable(list);
}

document.querySelectorAll(".btn").forEach(b => b.addEventListener("click", () => {
  document.querySelectorAll(".btn").forEach(x => x.classList.remove("on"));
  b.classList.add("on");
  filter = b.dataset.f;
  pinnedKey = null;
  update();
}));
document.getElementById("q").addEventListener("input", e => { query = e.target.value.trim().toLowerCase(); update(); });
document.querySelectorAll("th[data-k]").forEach(th => th.addEventListener("click", () => {
  const k = th.dataset.k;
  if(sortKey === k) sortAsc = !sortAsc;
  else { sortKey = k; sortAsc = (k === "rank" || k === "name" || k === "tier"); }
  renderTable(getFiltered());
}));
update();
</script></body></html>
"""

html_str = HTML.replace("__META__", json.dumps(meta, ensure_ascii=False)).replace("__ROWS__", json.dumps(rows, ensure_ascii=False))
out_html = OUT / "benchmark_re.html"
out_html.write_text(html_str, encoding="utf-8")

svg_str = build_static_svg(meta, rows)
out_svg = OUT / "benchmark_re.svg"
out_svg.write_text(svg_str, encoding="utf-8")

update_readme_tables(meta, rows)

print("wrote", out_html, len(html_str), "bytes")
print("wrote", out_svg, len(svg_str), "bytes")
