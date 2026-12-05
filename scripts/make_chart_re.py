# -*- coding: utf-8 -*-
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
data = json.load(open(BASE / "out/benchmark_re.json", encoding="utf-8"))
meta = data["meta"]
rows = data["rows"]

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>LLM 角色视角三轴竖图 + M0–M4 分档（2026-12-05 · v2.3）</title>
<style>
:root{--bg:#f8fafc;--card:#fff;--ink:#0f172a;--mut:#64748b;--line:#e2e8f0;
--m0:#b45309;--m1:#2563eb;--m2:#0d9488;--m3:#64748b;--ro:#94a3b8}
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
.pt.hl text{font-weight:700;font-size:12.5px}
.pt.hl circle{r:6.2;stroke:#0f172a;stroke-width:2}
.pt.hid text,.pt.hid .ldr{display:none}
.pt.hid.hl text,.pt.hid.hl .ldr{display:inline}
.ldr{stroke-width:0.8;opacity:0.45}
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
.num{text-align:right;font-variant-numeric:tabular-nums}
.badge{display:inline-block;padding:1px 6px;border-radius:5px;font-size:11px;font-weight:600;margin-left:3px}
.t-M0{background:#fef3c7;color:#92400e;border:1px solid #f59e0b}
.t-M1{background:#dbeafe;color:#1e40af;border:1px solid #93c5fd}
.t-M2{background:#ccfbf1;color:#115e59;border:1px solid #5eead4}
.t-M3{background:#f1f5f9;color:#475569;border:1px solid #cbd5e1}
.t-M4{background:#fee2e2;color:#991b1b;border:1px solid #fca5a5}
.t-RO{background:#f8fafc;color:#64748b;border:1px dashed #cbd5e1}
.b-eff{background:#e2e8f0;color:#334155}
.b-low{background:#fef3c7;color:#92400e}
.b-free{background:#dcfce7;color:#166534;border:1px solid #86efac}
.b-shr{background:#fee2e2;color:#991b1b}
</style></head><body><div class="wrap">
<h1>LLM 角色视角三轴竖图 + M0–M4 分档（2026-12-05 · v2.3）</h1>
<div class="sub">逐档瀑布判定与三条竖轴一一对应：①轴切 M0（0.7R+0.3E）｜②轴切 M1（0.3R+0.7E）｜③轴切 M2 / M3 截止线 / M4（纯执行 E）；单源极端分已做温和收缩防虚高。</div>
<div class="refbar" id="refbar"></div>
<div class="legend" id="legend"></div>
<div class="controls">
  <input type="search" id="q" placeholder="搜索模型 / 渠道…">
  <button class="btn on" data-f="dual">仅双池已测（推荐）</button>
  <button class="btn" data-f="all">全部模型（含单池）</button>
  <button class="btn" data-f="free">仅免费池可用</button>
  <button class="btn" data-f="low">仅低思考档</button>
  <span class="sub" style="margin:0 0 0 auto" id="cnt"></span>
</div>

<div class="chart-box">
  <svg id="chart" viewBox="0 0 1380 1200" role="img"></svg>
  <div class="sub" style="margin:8px 0 0">提示：悬停或点击任意模型拉出三轴连线（其余模型全部保持可见）；带 ★ 为免费池可用模型；各轴虚线为对应档位切分线。</div>
</div>

<div class="card">
  <div class="tbl-head">
    <span>完整模型数据表（纯数据 · 点击表头排序）</span>
    <span style="font-weight:400;color:var(--mut)" id="tbl-cnt"></span>
  </div>
  <div style="overflow-x:auto">
    <table>
      <thead><tr>
        <th data-k="rank" class="num">#</th>
        <th data-k="tier">档位</th>
        <th data-k="name">模型</th>
        <th data-k="effort_tags">思考强度</th>
        <th data-k="S_plan" class="num">M0规划 (0.7R+0.3E)</th>
        <th data-k="S_exec" class="num">M1执行 (0.3R+0.7E)</th>
        <th data-k="R" class="num">推理 R</th>
        <th data-k="E" class="num">执行 E</th>
        <th data-k="n_total" class="num">源数(R/E)</th>
        <th data-k="shrink_note">收缩说明</th>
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
const TCOL = { M0: "#b45309", M1: "#2563eb", M2: "#0d9488", M3: "#64748b", M4: "#dc2626", "仅R": "#94a3b8" };

document.getElementById("refbar").innerHTML =
  `<span>切分线：<b>M0 ≥ ${CUTS.M0}</b> · <b>M1 ≥ ${CUTS.M1}</b> · <b>M2 ≥ ${CUTS.M2}</b> · <b>M3截止 ≥ ${CUTS.M3}</b></span>`+
  `<span>分布：M0 <b>${META.tier_counts.M0||0}</b> · M1 <b>${META.tier_counts.M1||0}</b> · M2 <b>${META.tier_counts.M2||0}</b> · M3 <b>${META.tier_counts.M3||0}</b> · M4 <b>${META.tier_counts.M4||0}</b> · 仅R <b>${META.tier_counts["仅R"]||0}</b></span>`;

document.getElementById("legend").innerHTML =
  `<span><i class="dot" style="background:var(--m0)"></i>M0 规划主力</span>`+
  `<span><i class="dot" style="background:var(--m1)"></i>M1 执行主力</span>`+
  `<span><i class="dot" style="background:var(--m2)"></i>M2 细则执行</span>`+
  `<span><i class="dot" style="background:var(--m3)"></i>M3 轻量/兜底</span>`+
  `<span><i class="dot" style="background:#dc2626"></i>M4 非必要不考虑</span>`+
  `<span>★ = 免费池可用</span>`;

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
    { key: "S_plan", label: "① M0 规划视角", sub: "0.70 R + 0.30 E", x: 225, cut: CUTS.M0, cutLbl: "M0 线", cutCol: "#b45309" },
    { key: "S_exec", label: "② M1 执行视角", sub: "0.30 R + 0.70 E", x: 690, cut: CUTS.M1, cutLbl: "M1 线", cutCol: "#2563eb" },
    { key: "E",      label: "③ M2/M3/M4 纯执行视角", sub: "1.00 E",  x: 1155, cut: CUTS.M2, cutLbl: "M2 线", cutCol: "#0d9488", cut2: CUTS.M3, cut2Lbl: "M3 截止线(下为M4)", cut2Col: "#dc2626" },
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

  const linkLayer = el("g", { id: "links" }, svg);
  const posByModel = {};

  AXES.forEach(ax => {
    el("text", { x: ax.x, y: 22, class: "ax-title", fill: ax.cutCol, "text-anchor": "middle" }, svg).textContent = ax.label;
    el("text", { x: ax.x, y: 39, class: "ax-sub", "text-anchor": "middle" }, svg).textContent = ax.sub;
    el("line", { x1: ax.x, y1: TOP, x2: ax.x, y2: BOT, stroke: "#cbd5e1", "stroke-width": 2 }, svg);

    // Draw this axis's dedicated tier cut line
    const cy = py(ax.cut);
    el("line", { x1: ax.x - 165, y1: cy, x2: ax.x + 165, y2: cy, stroke: ax.cutCol, "stroke-width": 1.6, "stroke-dasharray": "5 3", opacity: 0.85 }, svg);
    el("text", { x: ax.x + 168, y: cy + 4, class: "tick", fill: ax.cutCol, "font-weight": "700" }, svg).textContent = `${ax.cutLbl} ${ax.cut.toFixed(3)}`;
    if (ax.cut2 !== undefined) {
      const cy2 = py(ax.cut2);
      el("line", { x1: ax.x - 165, y1: cy2, x2: ax.x + 165, y2: cy2, stroke: ax.cut2Col, "stroke-width": 1.6, "stroke-dasharray": "5 3", opacity: 0.9 }, svg);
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
        const col = TCOL[r.tier] || "#64748b";
        const cls = ["pt", p.hid ? "hid" : ""].filter(Boolean).join(" ");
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
      <span class="k">M0 规划 (0.7R+0.3E)</span> <b>${r.S_plan===""?"—":Number(r.S_plan).toFixed(3)}</b><br>
      <span class="k">M1 执行 (0.3R+0.7E)</span> <b>${r.S_exec===""?"—":Number(r.S_exec).toFixed(3)}</b><br>
      <span class="k">推理 R</span> ${r.R===""?"—":Number(r.R).toFixed(3)} (${r.n_R}源)　<span class="k">执行 E</span> ${r.E===""?"—":Number(r.E).toFixed(3)} (${r.n_E}源)<br>
      ${r.shrink_note ? `<span class="k">收缩</span> ${r.shrink_note}<br>` : ""}
      ${r.free_channels ? `<span class="k">免费渠道</span> ${r.free_channels}<br>` : ""}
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
  document.getElementById("tbl-cnt").textContent = `共 ${sorted.length} 条记录`;
  document.getElementById("tb").innerHTML = sorted.map(r => {
    const tCls = r.tier === "仅R" ? "t-RO" : `t-${r.tier}`;
    const effCls = r.effort === "default" ? "b-eff" : "b-low";
    const shrHtml = r.shrink_note ? `<span class="badge b-shr">${r.shrink_note}</span>` : `<span style="color:#cbd5e1">—</span>`;
    const freeHtml = r.free_channels ? r.free_channels.split(", ").map(x=>`<span class="badge b-free">${x}</span>`).join(" ") : `<span style="color:#cbd5e1">—</span>`;
    return `<tr class="${r.effort!=='default'?'is-low':''}">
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
  document.getElementById("cnt").textContent = `当前筛选：${list.length} / ${ROWS.length} 条`;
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

html = HTML.replace("__META__", json.dumps(meta, ensure_ascii=False)).replace("__ROWS__", json.dumps(rows, ensure_ascii=False))
out = BASE / "out/benchmark_re.html"
out.write_text(html, encoding="utf-8")
print("wrote", out, len(html), "bytes")
