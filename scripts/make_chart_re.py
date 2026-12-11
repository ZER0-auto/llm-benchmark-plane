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
profiles = data.get("profiles") or {meta.get("public_cap_default", "0.2"): {"meta": meta, "rows": rows}}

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
    dual = [r for r in row_list if r["effort"] == "default" and (r["avail"] == "双池" or r.get("is_new") or (r["avail"] == "仅执行" and r["tier"] != "M4"))]
    # 1120px 宽、动态高度画布：按三轴最大点数自适应，在 GitHub ~830px 栏宽下仍清晰可读
    max_pts = max(
        sum(1 for r in dual if r.get("S_plan") not in ("", None) and float(r["S_plan"]) >= 0),
        sum(1 for r in dual if r.get("S_exec") not in ("", None) and float(r["S_exec"]) >= 0),
        sum(1 for r in dual if r.get("E") not in ("", None) and float(r["E"]) >= 0),
        40,
    )
    W = 1120
    TOP = 88
    H = max(1450, min(2800, int((max_pts / 2) * 16.5) + 170))
    BOT = H - 40
    axes = [
        {"key": "S_plan", "label": "M0 规划决策", "sub": "0.7R + 0.3E", "x": 205,
         "cut": cuts["M0"], "cutLbl": "M0", "cutCol": "#b45309"},
        {"key": "S_exec", "label": "M1 复杂执行", "sub": "0.3R + 0.7E", "x": 560,
         "cut": cuts["M1"], "cutLbl": "M1", "cutCol": "#1d4ed8"},
        {"key": "E", "label": "M2–M4 规范执行", "sub": "1.0E", "x": 915,
         "cut": cuts["M2"], "cutLbl": "M2", "cutCol": "#15803d",
         "cut2": cuts["M3"], "cut2Lbl": "M3", "cut2Col": "#64748b"},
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

    def relax_y(arr, min_gap=14.5, cut_ys=()):
        if not arr:
            return
        arr.sort(key=lambda p: p["y"])
        for p in arr:
            p["ly"] = p["y"]
        for _ in range(80):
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
            # v3.20: cut-line hard barrier - a label never crosses or presses a dashed
            # cut line: keep 7.5px clearance on the side of the underlying point.
            for p in arr:
                for cy_b in cut_ys:
                    if p["y"] < cy_b:
                        if p["ly"] > cy_b - 7.5:
                            p["ly"] = cy_b - 7.5
                            moved = True
                    elif p["ly"] < cy_b + 7.5:
                        p["ly"] = cy_b + 7.5
                        moved = True
            if not moved:
                break
        last_shown_y = -1e9
        for p in arr:
            if p["ly"] - last_shown_y < min_gap - 2.0:
                p["hid"] = True
            else:
                p["hid"] = False
                last_shown_y = p["ly"]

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
        cut_ys = [cy] + ([cy2] if "cut2" in ax else [])
        relax_y(right_side, cut_ys=cut_ys)
        relax_y(left_side, cut_ys=cut_ys)

        for arr, d in ((right_side, 1), (left_side, -1)):
            for p in arr:
                r = p["r"]
                is_new = bool(r.get("is_new"))
                col = "#dc2626" if is_new else TCOL.get(r["tier"], "#475569")
                lx = x + d * 12
                op = "0.55" if (r["tier"] == "M4" and not is_new) else "1"
                parts.append(f'<circle cx="{x}" cy="{p["y"]:.1f}" r="{4.8 if is_new else 4.2}" fill="{col}" stroke="{col}" stroke-width="1" opacity="{op}"/>')
                if not p["hid"]:
                    parts.append(f'<line x1="{x}" y1="{p["y"]:.1f}" x2="{lx - d * 2}" y2="{p["ly"]:.1f}" stroke="{col}" stroke-width="0.8" opacity="0.4"/>')
                    star = "★" if r.get("free_channels") else ""
                    sn = r["name"] if len(r["name"]) <= 15 else r["name"][:14] + "…"
                    lbl = f"{star}{sn} {p['v']:.2f}" if d > 0 else f"{p['v']:.2f} {star}{sn}"
                    anc = "start" if d > 0 else "end"
                    fw = ' font-weight="700"' if is_new else (' font-weight="600"' if r["tier"] in ("M1", "M2") else "")
                    parts.append(f'<text x="{lx}" y="{p["ly"] + 4:.1f}" class="lbl" fill="{col}" opacity="{op}" text-anchor="{anc}"{fw}>{esc(lbl)}</text>')

    parts.append("</svg>")
    return "\n".join(parts)

def sync_readme_cuts(txt, cuts):
    """把 README 顶部分档口径里的切点数值同步为 cuts（3 位小数）；幂等，只动代码段内的阈值。"""
    def fmt(v):
        return f"{v:.3f}"

    def sync_line(line):
        m = re.match(r"^(- \*\*(M[0-4])\*\*（[^`]*`)([^`]*)(`.*)$", line)
        if not m:
            return line
        head, tier, code, tail = m.groups()
        if "≤" in code:  # M3：`<M3> ≤ E < <M2>`
            code = re.sub(r"\d+(?:\.\d+)?(?=\s*≤)", fmt(cuts["M3"]), code)
            code = re.sub(r"(<)\s*\d+(?:\.\d+)?", lambda mm: f"{mm.group(1)} {fmt(cuts['M2'])}", code)
        elif "≥" in code:  # M0/M1/M2：`... ≥ <cut>`
            if tier in ("M0", "M1", "M2"):
                code = re.sub(r"(≥)\s*\d+(?:\.\d+)?", lambda mm: f"{mm.group(1)} {fmt(cuts[tier])}", code)
        elif "<" in code:  # M4：`E < <M3>`
            code = re.sub(r"(<)\s*\d+(?:\.\d+)?", lambda mm: f"{mm.group(1)} {fmt(cuts['M3'])}", code)
        return head + code + tail

    return "\n".join(sync_line(line) for line in txt.split("\n"))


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
            provider_count = ((fc_data.get("summary") or {}).get("providers_total")
                               or len(fc_data.get("providers") or {}))
            lines += [
                "",
                f"### M1 / M2 长任务免费渠道（共 {len(task_m12)} 条 `task` 级，完整 {provider_count} 渠道见 [`out/free_channels.csv`](out/free_channels.csv)）",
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
    txt_new = sync_readme_cuts(txt_new, meta_obj["cuts"])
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
.hdr-row{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:0 0 4px}
h1{font-size:19px;margin:0}
.gh-link{display:inline-flex;align-items:center;gap:4px;font-size:12px;font-weight:500;color:var(--mut);text-decoration:none;background:#fff;border:1px solid var(--line);border-radius:7px;padding:2px 9px;line-height:1.5}
.gh-link:hover{color:var(--ink);border-color:#94a3b8;background:#f8fafc}
.sub{color:var(--mut);font-size:12.5px;margin-bottom:10px}
.refbar{display:flex;gap:14px;flex-wrap:wrap;background:#fff;border:1px solid var(--line);border-radius:10px;padding:9px 14px;margin-bottom:10px;font-size:12px}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:var(--mut);margin-bottom:10px}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px;vertical-align:middle}
.controls{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
input[type=search]{border:1px solid var(--line);border-radius:8px;padding:6px 10px;font-size:12.5px;width:210px;background:#fff;outline:none}
.btn{border:1px solid var(--line);background:#fff;border-radius:8px;padding:5px 11px;font-size:12px;cursor:pointer;color:var(--ink)}
.btn.on{background:#0f172a;color:#fff;border-color:#0f172a}
.ctrl-sep{width:1px;height:20px;background:var(--line);margin:0 2px}
.ctrl-lbl{font-size:12px;color:var(--mut);font-weight:600;white-space:nowrap}
.seg{display:inline-flex;background:#f1f5f9;border:1px solid var(--line);border-radius:8px;padding:2px;gap:2px}
.cap-btn{border:none;background:transparent;border-radius:6px;padding:4px 9px;font-size:12px;cursor:pointer;color:var(--mut);font-weight:500}
.cap-btn:hover{color:var(--ink)}
.cap-btn.on{background:#0f172a;color:#fff;font-weight:600}
.src-tag{display:inline-block;padding:0 5px;border-radius:4px;font-size:10.5px;font-weight:600;margin-right:4px;vertical-align:middle}
.src-pub{background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe}
.src-priv{background:#f8fafc;color:#475569;border:1px solid #cbd5e1}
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
.pt.hl text{font-weight:700;font-size:12.5px;paint-order:stroke;stroke:#fef08a;stroke-width:4px;stroke-linejoin:round}
.pt.hl circle{r:6.0;stroke:#0f172a;stroke-width:1.8}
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
.src-card{margin-top:18px;background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.src-grid{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin-top:10px}
@media(max-width:860px){.src-grid{grid-template-columns:1fr}}
.src-col h3{font-size:12.5px;margin:0 0 8px;color:var(--ink);display:flex;justify-content:space-between}
.src-row{display:flex;align-items:center;gap:8px;padding:4px 0;border-bottom:1px solid #f1f5f9;font-size:12px}
.src-row:last-child{border-bottom:none}
.src-row a{color:var(--ink);text-decoration:none;font-weight:500;flex:1}
.src-row a:hover{color:#1d4ed8;text-decoration:underline}
.src-meta{color:var(--mut);font-variant-numeric:tabular-nums;font-size:11.5px;white-space:nowrap}
.src-foot{margin-top:12px;padding-top:10px;border-top:1px solid var(--line);font-size:11.5px;color:var(--mut);display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.src-foot a{color:#475569;text-decoration:none;background:#f8fafc;border:1px solid var(--line);border-radius:6px;padding:2px 7px}
.src-foot a:hover{border-color:#94a3b8;color:#0f172a}
.page-nav{display:flex;gap:6px;margin:0 0 14px;border-bottom:1px solid var(--line);padding-bottom:9px}
.nav-btn{display:inline-flex;align-items:center;gap:6px;border:1px solid transparent;border-radius:8px;padding:5px 12px;font-size:12.5px;font-weight:600;color:var(--mut);text-decoration:none}
.nav-btn:hover{color:var(--ink);background:#f1f5f9}
.nav-btn.on{color:#fff;background:#0f172a;border-color:#0f172a}
.nav-badge{display:inline-block;min-width:18px;text-align:center;border-radius:9px;padding:0 5px;font-size:10.5px;line-height:16px;background:#e2e8f0;color:#334155;font-variant-numeric:tabular-nums}
.nav-btn.on .nav-badge{background:#38bdf8;color:#082f49}
[hidden]{display:none!important}
.page-title{font-size:16px;margin:2px 0 6px}
.muted{color:var(--mut);font-weight:500}
.free-controls .seg{flex-wrap:wrap}
.fc-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(370px,1fr));gap:12px}
.fc-card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.fc-head{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.fc-head b{font-size:13px}
.fc-head code{font-size:11px;color:var(--mut);background:#f8fafc;border:1px solid var(--line);border-radius:5px;padding:0 5px}
.trust-badge{display:inline-block;border-radius:5px;padding:1px 6px;font-size:10.5px;font-weight:700;letter-spacing:.3px}
.trust-L1{background:#fee2e2;color:#991b1b;border:1px solid #fca5a5}
.trust-L2{background:#ffedd5;color:#9a3412;border:1px solid #fdba74}
.trust-L3{background:#e0f2fe;color:#075985;border:1px solid #7dd3fc}
.trust-L4{background:#f1f5f9;color:#475569;border:1px solid #cbd5e1}
.fc-constraints{font-size:11.5px;color:var(--mut);margin:7px 0 9px;line-height:1.55}
.fc-models{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.fc-model{border:1px solid var(--line);background:#f8fafc;border-radius:7px;padding:2px 7px;font-size:11.5px;cursor:pointer;color:var(--ink);display:inline-flex;align-items:center;gap:5px}
.fc-model:hover{border-color:#94a3b8;background:#fff}
.fc-model .badge{margin-left:0}
.fc-mid{font-size:10.5px;color:var(--mut)}
.fc-elim{margin-top:12px;padding:8px 12px;border:1px dashed var(--line);border-radius:9px;background:#fff;font-size:11.5px;color:var(--mut);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fc-empty{padding:18px;border:1px dashed var(--line);border-radius:10px;color:var(--mut);background:#fff;font-size:12.5px}
@media(max-width:860px){.fc-grid{grid-template-columns:1fr}}
</style></head><body><div class="wrap">
<div class="hdr-row"><h1>LLM 能力分档</h1><a class="gh-link" href="https://github.com/ZER0-auto/llm-benchmark-plane" target="_blank" rel="noopener noreferrer">GitHub 仓库 ↗</a></div>
<nav class="page-nav" id="page-nav">
  <a class="nav-btn on" href="#models" data-page="models">模型能力分档</a>
  <a class="nav-btn" href="#free-channels" data-page="free">免费渠道目录 (L1–L4)<span class="nav-badge" id="free-nav-badge">0</span></a>
</nav>
<div id="page-models" class="page">
<div class="sub" id="subline"></div>
<div class="refbar" id="refbar"></div>
<div class="legend" id="legend"></div>
<div class="controls">
  <input type="search" id="q" placeholder="搜索模型或渠道…">
  <button class="btn on" data-f="dual">主力 + 新模型</button>
  <button class="btn" data-f="all">全部</button>
  <button class="btn" data-f="free">免费可用</button>
  <button class="btn" data-f="low">低思考</button>
  <span class="ctrl-sep"></span>
  <span class="ctrl-lbl">公开榜上限</span>
  <div class="seg" id="pub-cap-seg">
    <button class="cap-btn on" data-cap="0.2">0.2 (默认)</button>
    <button class="cap-btn" data-cap="0.3">0.3</button>
    <button class="cap-btn" data-cap="0.4">0.4</button>
    <button class="cap-btn" data-cap="0.5">0.5</button>
  </div>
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
        <th data-k="S_plan" class="num">M0 规划决策</th>
        <th data-k="S_exec" class="num">M1 复杂执行</th>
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
<div class="src-card" id="sources-card"></div>
</div>

<div id="page-free" class="page" hidden>
  <h2 id="free-channels" class="page-title">免费渠道目录 <span class="muted">L1–L4</span></h2>
  <div class="sub" id="free-subline"></div>
  <div class="controls free-controls">
    <input type="search" id="fq" placeholder="搜索渠道 / 模型…">
    <span class="ctrl-sep"></span>
    <span class="ctrl-lbl">渠道层级</span>
    <div class="seg" id="ftier-seg">
      <button class="cap-btn" data-ftier="l1">仅 L1</button>
      <button class="cap-btn on" data-ftier="l1l2">L1 + L2</button>
      <button class="cap-btn" data-ftier="all">全部 L1–L4</button>
      <button class="cap-btn" data-ftier="l3">L3</button>
      <button class="cap-btn" data-ftier="l4">L4</button>
    </div>
    <span class="ctrl-sep"></span>
    <span class="ctrl-lbl">接入形态</span>
    <div class="seg" id="facc-seg">
      <button class="cap-btn on" data-facc="all">全部</button>
      <button class="cap-btn" data-facc="cli_harness">CLI 底座</button>
      <button class="cap-btn" data-facc="api_key">API Key</button>
    </div>
    <span class="ctrl-sep"></span>
    <span class="ctrl-lbl">免费类型</span>
    <div class="seg" id="ftype-seg">
      <button class="cap-btn on" data-ftype="all">全部</button>
      <button class="cap-btn" data-ftype="daily_reset">每日重置</button>
      <button class="cap-btn" data-ftype="rotating_free">高频轮换</button>
      <button class="cap-btn" data-ftype="daily_checkin">签到积分</button>
      <button class="cap-btn" data-ftype="one_time_trial">一次性赠金</button>
    </div>
    <span class="ctrl-sep"></span>
    <span class="ctrl-lbl">模型档位</span>
    <div class="seg" id="fmtier-seg">
      <button class="cap-btn on" data-fmtier="all">全部</button>
      <button class="cap-btn" data-fmtier="m0m3">M0–M3</button>
      <button class="cap-btn" data-fmtier="m1m2">M1–M2</button>
      <button class="cap-btn" data-fmtier="m1">仅 M1</button>
    </div>
    <span class="sub" style="margin:0 0 0 auto" id="fcnt"></span>
  </div>
  <div id="free-dir"></div>
</div>
<div class="tip" id="tip"></div>
</div>

<script>
const META = __META__;
const PROFILES = __PROFILES__;
const FREE_CHANNELS = __FREE_CHANNELS__;
const TCOL = { M0: "#b45309", M1: "#1d4ed8", M2: "#15803d", M3: "#475569", M4: "#94a3b8", "仅R": "#cbd5e1" };
let activeCap = META.public_cap_default || "0.2";

function curProfile(){
  return PROFILES[activeCap] || Object.values(PROFILES)[0];
}

function updateMetaUI(){
  const pm = curProfile().meta;
  const cuts = pm.cuts;
  const pw = pm.public_weight || { R: 0.2, E: 0.2 };
  const capPct = Math.round((pm.public_cap || Number(activeCap)) * 100);
  document.getElementById("subline").textContent =
    `基准 DeepSeek V4.1 Flash 1017 = 1.000 · R ${META.r_sources.length} 源 / E ${META.e_sources.length} 源 · 公开上限 ${capPct}%（实得 R ${(pw.R*100).toFixed(1)}% / E ${(pw.E*100).toFixed(1)}%）· NRMSE R ${pm.nrmse.R} / E ${pm.nrmse.E} · 更新 ${META.generated_at}`;
  document.getElementById("refbar").innerHTML =
    `<span>分档线：<b>M0 ≥ ${cuts.M0}</b> · <b>M1 ≥ ${cuts.M1}</b> · <b>M2 ≥ ${cuts.M2}</b> · <b>M3 ≥ ${cuts.M3}</b></span>`+
    `<span>数量：M0 <b>${pm.tier_counts.M0||0}</b> · M1 <b>${pm.tier_counts.M1||0}</b> · M2 <b>${pm.tier_counts.M2||0}</b> · M3 <b>${pm.tier_counts.M3||0}</b> · M4 <b>${pm.tier_counts.M4||0}</b> · 仅R <b>${pm.tier_counts["仅R"]||0}</b></span>`;
}

document.getElementById("legend").innerHTML =
  `<span><i class="dot" style="background:var(--m0)"></i>M0 规划决策</span>`+
  `<span><i class="dot" style="background:var(--m1)"></i>M1 复杂执行</span>`+
  `<span><i class="dot" style="background:var(--m2)"></i>M2 规范执行</span>`+
  `<span><i class="dot" style="background:var(--m3)"></i>M3 简单任务</span>`+
  `<span><i class="dot" style="background:var(--m4)"></i>M4 不推荐</span>`+
  `<span><i class="dot" style="background:#dc2626"></i>新模型（14天内发布）</span>`+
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
  return curProfile().rows.filter(r => {
    if(filter === "dual" && r.effort !== "default") return false;
    if(filter === "dual" && r.avail !== "双池" && !r.is_new && !(r.avail === "仅执行" && r.tier !== "M4")) return false;
    if(filter === "low" && r.effort === "default") return false;
    if(filter === "free" && (!r.free_channels || r.tier === "M4")) return false;
    if(query){
      const hay = (r.name + " " + r.key + " " + (r.vendor || "") + " " + r.tier + " " + r.free_channels + " " + r.effort_tags).toLowerCase();
      if(!hay.includes(query)) return false;
    }
    return true;
  });
}

function drawChart(list){
  svg.innerHTML = "";
  const W = 1380, TOP = 62;
  const maxAxisPts = Math.max(
    list.filter(r => r.S_plan !== "" && Number(r.S_plan) >= 0).length,
    list.filter(r => r.S_exec !== "" && Number(r.S_exec) >= 0).length,
    list.filter(r => r.E !== "" && Number(r.E) >= 0).length,
    40
  );
  const H = Math.max(1350, Math.min(3600, Math.ceil((maxAxisPts / 2) * 17.5) + 180));
  const BOT = H - 40;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.style.height = H + "px";
  const CUTS = curProfile().meta.cuts;
  const AXES = [
    { key: "S_plan", label: "M0 规划决策", sub: "0.7R + 0.3E", x: 225, cut: CUTS.M0, cutLbl: "M0", cutCol: "#b45309" },
    { key: "S_exec", label: "M1 复杂执行", sub: "0.3R + 0.7E", x: 690, cut: CUTS.M1, cutLbl: "M1", cutCol: "#1d4ed8" },
    { key: "E",      label: "M2–M4 规范执行", sub: "1.0E",   x: 1155, cut: CUTS.M2, cutLbl: "M2", cutCol: "#15803d", cut2: CUTS.M3, cut2Lbl: "M3", cut2Col: "#64748b" },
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

    function relaxY(arr, minGap, cutYs){
      if(!arr.length) return;
      arr.sort((a, b) => a.y - b.y);
      arr.forEach(p => { p.ly = p.y; });
      for(let pass = 0; pass < 80; pass++){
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
        // v3.20: cut-line hard barrier (7.5px clearance, side of the point).
        arr.forEach(p => {
          (cutYs || []).forEach(cyB => {
            if(p.y < cyB){
              if(p.ly > cyB - 7.5){ p.ly = cyB - 7.5; moved = true; }
            } else if(p.ly < cyB + 7.5){
              p.ly = cyB + 7.5; moved = true;
            }
          });
        });
        if(!moved) break;
      }
      let lastShownY = -1e9;
      for(let i = 0; i < arr.length; i++){
        if(arr[i].ly - lastShownY < minGap - 2){
          arr[i].hid = true;
        } else {
          arr[i].hid = false;
          lastShownY = arr[i].ly;
        }
      }
    }
    const cutYs = ax.cut2 !== undefined ? [py(ax.cut), py(ax.cut2)] : [py(ax.cut)];
    relaxY(rightSide, 14.5, cutYs);
    relaxY(leftSide, 14.5, cutYs);

    const drawSide = (arr, dir) => {
      arr.forEach(p => {
        const r = p.r;
        const isNew = Boolean(r.is_new);
        const col = isNew ? "#dc2626" : (TCOL[r.tier] || "#475569");
        const tTag = isNew ? "t-new" : (r.tier === "仅R" ? "t-ro" : `t-${r.tier.toLowerCase()}`);
        const cls = ["pt", tTag, p.hid ? "hid" : ""].filter(Boolean).join(" ");
        const g = el("g", { class: cls, "data-key": r.key, "data-vendor": r.vendor || "" }, svg);
        const lx = ax.x + dir * 16;
        el("line", { x1: ax.x, y1: p.y, x2: lx - dir * 2, y2: p.ly, class: "ldr", stroke: col }, g);
        el("circle", {
          cx: ax.x, cy: p.y, r: isNew ? 5.2 : 4.5,
          fill: col, stroke: col, "stroke-width": 1,
        }, g);
        const star = r.free_channels ? "★ " : "";
        const shortName = r.name.length > 20 ? r.name.slice(0, 19) + "…" : r.name;
        const label = dir > 0 ? `${star}${shortName} (${p.v.toFixed(2)})` : `(${p.v.toFixed(2)}) ${star}${shortName}`;
        el("text", { x: lx, y: p.ly + 4, fill: col, "font-weight": isNew ? "700" : "", "text-anchor": dir > 0 ? "start" : "end" }, g).textContent = label;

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
    const targetVendor = (r.vendor && r.vendor !== "Other") ? r.vendor : "";
    svg.querySelectorAll(".pt").forEach(el => {
      const isHl = el.dataset.key === r.key || Boolean(targetVendor && el.dataset.vendor === targetVendor);
      el.classList.toggle("hl", isHl);
    });
    linkLayer.innerHTML = "";
    const coords = (posByModel[r.key] || []).sort((a, b) => a.x - b.x);
    if(coords.length >= 2){
      el("polyline", { points: coords.map(c => `${c.x},${c.y}`).join(" "), class: "link-line" }, linkLayer);
    }
    const newBadge = r.is_new ? ` <span style="color:#dc2626;font-weight:700">[NEW · ${r.release_date}]</span>` : (r.release_date ? ` <span class="k">(${r.release_date})</span>` : "");
    const errRStr = r.err_R !== "" && r.err_R !== undefined ? ` ±${Number(r.err_R).toFixed(2)}` : "";
    const errEStr = r.err_E !== "" && r.err_E !== undefined ? ` ±${Number(r.err_E).toFixed(2)}` : "";
    tip.innerHTML = `<b>[${r.tier}] ${r.name}</b>${newBadge} <span class="k">[${r.vendor || "Other"} · ${r.effort_tags} · ${r.avail}]</span><br>
      <span class="k">M0 规划决策</span> <b>${r.S_plan===""?"—":Number(r.S_plan).toFixed(3)}</b>　<span class="k">M1 复杂执行</span> <b>${r.S_exec===""?"—":Number(r.S_exec).toFixed(3)}</b><br>
      <span class="k">误差估计</span> R:${errRStr || " —"} / E:${errEStr || " —"}<br>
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
    const freeHtml = r.free_channels ? r.free_channels.split(", ").map(x=>`<span class="badge b-free fc-link" data-model="${r.name.replace(/"/g, "&quot;")}" title="在免费渠道目录中定位该模型">${x}</span>`).join(" ") : `<span style="color:#cbd5e1">—</span>`;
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
  updateMetaUI();
  renderSources();
  const allRows = curProfile().rows;
  const list = getFiltered();
  document.getElementById("cnt").textContent = `${list.length} / ${allRows.length}`;
  drawChart(list);
  renderTable(list);
}

document.querySelectorAll(".btn[data-f]").forEach(b => b.addEventListener("click", () => {
  document.querySelectorAll(".btn[data-f]").forEach(x => x.classList.remove("on"));
  b.classList.add("on");
  filter = b.dataset.f;
  pinnedKey = null;
  update();
}));
document.querySelectorAll(".cap-btn[data-cap]").forEach(b => b.addEventListener("click", () => {
  document.querySelectorAll(".cap-btn[data-cap]").forEach(x => x.classList.remove("on"));
  b.classList.add("on");
  activeCap = b.dataset.cap;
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
function renderSources(){
  const sm = META.source_meta || {};
  const pm = curProfile().meta;
  const pw = pm.public_weight || { R: 0.2, E: 0.2 };
  const capPct = Math.round((pm.public_cap || Number(activeCap)) * 100);
  function buildCol(title, wObj, relObj, pubShare){
    const items = Object.keys(wObj || {}).sort((a, b) => (wObj[b] || 0) - (wObj[a] || 0));
    const rowsHtml = items.map(sid => {
      const m = sm[sid] || { name: sid, url: "", public: "private" };
      const isPub = m.public === "public";
      const tag = `<span class="src-tag ${isPub ? "src-pub" : "src-priv"}">${isPub ? "公开" : "私有"}</span>`;
      const w = ((wObj[sid] || 0) * 100).toFixed(1) + "%";
      const rel = relObj && relObj[sid] ? `Rel ${relObj[sid].reliability}` : "";
      const n = relObj && relObj[sid] ? `n=${relObj[sid].n_eval}` : "";
      const link = m.url ? `<a href="${m.url}" target="_blank" rel="noopener">${tag}${m.name}</a>` : `<span style="flex:1;font-weight:500">${tag}${m.name}</span>`;
      return `<div class="src-row">${link}<span class="src-meta">${w} · ${rel} · ${n}</span></div>`;
    }).join("");
    return `<div class="src-col"><h3><span>${title}</span><span class="src-meta">${items.length} 源 · 公开 ${(pubShare*100).toFixed(1)}%</span></h3>${rowsHtml}</div>`;
  }
  const elCard = document.getElementById("sources-card");
  if(elCard){
    elCard.innerHTML = `<div style="display:flex;justify-content:space-between;align-items:center"><b style="font-size:13px">评测数据来源与当前校准权重（公开上限 ${capPct}%）</b><span class="src-meta">基准：DeepSeek V4.1 Flash 1017 = 1.000 · 更新：${META.generated_at}</span></div>` +
      `<div class="src-grid">${buildCol("R 推理池", pm.w_R, pm.rel_R, pw.R)}${buildCol("E 执行池", pm.w_E, pm.rel_E, pw.E)}</div>` +
      `<div class="src-foot"><span>免费渠道目录上游：</span>` +
      `<a href="https://github.com/mvalentsev/awesome-free-ai-coding" target="_blank" rel="noopener">awesome-free-ai-coding</a>` +
      `<a href="https://github.com/open-free-llm-api/awesome-freellm-apis" target="_blank" rel="noopener">awesome-freellm-apis</a>` +
      `<a href="https://github.com/ClawLabsAI/free-ai-models" target="_blank" rel="noopener">ClawLabsAI/free-ai-models</a>` +
      `<span>+ 12 家官方公开 /v1/models（NVIDIA · ModelScope · HuggingFace · Chutes · SambaNova · OpenRouter · OpenCode · Kilo · Requesty · Navy · OVH · RouteWay）</span></div>`;
  }
}
/* ===== 免费渠道目录（L1–L4）独立视图 ===== */
const FC_PROVIDERS = FREE_CHANNELS.providers || {};
const FC_ENTRIES = FREE_CHANNELS.entries || [];
const FC_BY_PROVIDER = {};
FC_ENTRIES.forEach(e => { (FC_BY_PROVIDER[e.provider] = FC_BY_PROVIDER[e.provider] || []).push(e); });

const freeState = { tier: "l1l2", access: "all", freeType: "all", modelTier: "all", q: "" };
const ACCESS_LABEL = { api_key: "API Key", cli_harness: "CLI 底座" };
const FREE_TYPE_LABEL = { daily_reset: "每日重置", monthly_credit: "月度额度", daily_checkin: "签到积分", rotating_free: "高频轮换", one_time_trial: "一次性赠金" };
const SCOPE_LABEL = { per_model: "单模型池", per_channel: "渠道共享池", hybrid: "总池+子上限" };
const TIER_GROUP = { l1: ["L1"], l1l2: ["L1", "L2"], all: ["L1", "L2", "L3", "L4"], l3: ["L3"], l4: ["L4"] };

function tierInRange(tier) {
  if (freeState.modelTier === "all") return true;
  if (freeState.modelTier === "m0m3") return ["M0", "M1", "M2", "M3"].includes(tier);
  if (freeState.modelTier === "m1m2") return tier === "M1" || tier === "M2";
  return tier === "M1";
}

function providerKept(pid, cfg) {
  return (FC_BY_PROVIDER[pid] || []).length > 0 || (cfg.trust_tier === "L1" && cfg.access_mode === "cli_harness");
}

function renderFreeDir() {
  const groups = TIER_GROUP[freeState.tier] || TIER_GROUP.l1l2;
  const cards = [], eliminated = [];
  Object.keys(FC_PROVIDERS).sort().forEach(pid => {
    const cfg = FC_PROVIDERS[pid];
    if (!groups.includes(cfg.trust_tier)) return;
    if (freeState.access !== "all" && cfg.access_mode !== freeState.access) return;
    if (freeState.freeType !== "all" && cfg.free_type !== freeState.freeType) return;
    const ents = (FC_BY_PROVIDER[pid] || []).filter(e => tierInRange(e.tier));
    const hay = [pid, cfg.display_name || "", cfg.constraints || "",
                 ...ents.flatMap(e => [e.model_id, e.plane_key, e.display_name])].join(" ").toLowerCase();
    if (freeState.q && !hay.includes(freeState.q)) return;
    if (ents.length === 0 && !(cfg.trust_tier === "L1" && cfg.access_mode === "cli_harness")) {
      eliminated.push(pid); return;
    }
    cards.push({ pid, cfg, ents });
  });

  const keptCount = Object.keys(FC_PROVIDERS).filter(pid => providerKept(pid, FC_PROVIDERS[pid])).length;
  document.getElementById("free-nav-badge").textContent = keptCount;
  document.getElementById("fcnt").textContent = `${cards.length} 家展示 / ${eliminated.length} 家淘汰`;
  document.getElementById("free-subline").textContent =
    `${FC_ENTRIES.length} 条 M0–M3 免费模型映射 · ${keptCount} 家有效渠道 · 基准 ${(FREE_CHANNELS.benchmark_ref || {}).generated_at || "—"} · 数据 ${FREE_CHANNELS.generated_at || "—"}`;

  const cardHtml = cards.map(({ pid, cfg, ents }) => {
    const byPlane = {};
    ents.forEach(e => {
      const rec = byPlane[e.plane_key] = byPlane[e.plane_key] || { tier: e.tier, name: e.display_name, ids: [] };
      if (!rec.ids.includes(e.model_id)) rec.ids.push(e.model_id);
    });
    const tags = Object.keys(byPlane).map(pk => {
      const m = byPlane[pk];
      return `<button class="fc-model" data-model="${m.name.replace(/"/g, "&quot;")}" title="${m.ids.join(" · ")}"><span class="badge t-${m.tier}">${m.tier}</span>${m.name}<span class="fc-mid">${m.ids.length > 1 ? " ×" + m.ids.length : ""}</span></button>`;
    }).join("");
    const empty = ents.length === 0
      ? `<span class="fc-mid">无公开 /v1/models 枚举 · CLI 底座直调，模型清单以客户端为准</span>` : "";
    return `<div class="fc-card" data-provider="${pid}">
      <div class="fc-head">
        <span class="trust-badge trust-${cfg.trust_tier}">${cfg.trust_tier}</span>
        <b>${cfg.display_name || pid}</b>
        <code>${pid}</code>
        <span class="badge b-eff">${ACCESS_LABEL[cfg.access_mode] || cfg.access_mode}</span>
        <span class="badge b-free">${FREE_TYPE_LABEL[cfg.free_type] || cfg.free_type}</span>
        <span class="badge b-shr">${SCOPE_LABEL[cfg.quota_scope] || cfg.quota_scope}</span>
      </div>
      <div class="fc-constraints">${cfg.constraints || ""}</div>
      <div class="fc-models">${tags}${empty}</div>
    </div>`;
  }).join("");

  const elimHtml = eliminated.length
    ? `<div class="fc-elim" title="${eliminated.join(" · ")}"><b>淘汰区</b>（无 M0–M3 免费模型，${eliminated.length} 家）：${eliminated.join(" · ")}</div>`
    : "";
  document.getElementById("free-dir").innerHTML =
    (cardHtml ? `<div class="fc-grid">${cardHtml}</div>` : `<div class="fc-empty">当前筛选下没有渠道。</div>`) + elimHtml;
}

function setFreeTier(tier) {
  freeState.tier = tier;
  document.querySelectorAll("#ftier-seg .cap-btn").forEach(x => x.classList.toggle("on", x.dataset.ftier === tier));
}

document.querySelectorAll("#ftier-seg .cap-btn").forEach(b => b.addEventListener("click", () => {
  setFreeTier(b.dataset.ftier);
  renderFreeDir();
}));
document.querySelectorAll("#facc-seg .cap-btn").forEach(b => b.addEventListener("click", () => {
  document.querySelectorAll("#facc-seg .cap-btn").forEach(x => x.classList.remove("on"));
  b.classList.add("on");
  freeState.access = b.dataset.facc;
  renderFreeDir();
}));
document.querySelectorAll("#ftype-seg .cap-btn").forEach(b => b.addEventListener("click", () => {
  document.querySelectorAll("#ftype-seg .cap-btn").forEach(x => x.classList.remove("on"));
  b.classList.add("on");
  freeState.freeType = b.dataset.ftype;
  renderFreeDir();
}));
document.querySelectorAll("#fmtier-seg .cap-btn").forEach(b => b.addEventListener("click", () => {
  document.querySelectorAll("#fmtier-seg .cap-btn").forEach(x => x.classList.remove("on"));
  b.classList.add("on");
  freeState.modelTier = b.dataset.fmtier;
  renderFreeDir();
}));
document.getElementById("fq").addEventListener("input", e => {
  freeState.q = e.target.value.trim().toLowerCase();
  renderFreeDir();
});
document.getElementById("free-dir").addEventListener("click", e => {
  const b = e.target.closest(".fc-model");
  if (b) gotoModel(b.dataset.model);
});
document.getElementById("tb").addEventListener("click", e => {
  const b = e.target.closest(".fc-link");
  if (!b) return;
  document.getElementById("fq").value = b.dataset.model;
  freeState.q = b.dataset.model.toLowerCase();
  setFreeTier("all");
  location.hash = "#free-channels";
  renderFreeDir();
});

function gotoModel(name) {
  document.getElementById("q").value = name;
  query = name.toLowerCase();
  location.hash = "#models";
  route();
}

const pageModels = document.querySelector("#page-models");
const pageFree = document.querySelector("#page-free");
function route() {
  const isFree = location.hash.replace(/^#/, "").startsWith("free-channels");
  pageModels.hidden = isFree;
  pageFree.hidden = !isFree;
  document.querySelectorAll(".nav-btn").forEach(b => b.classList.toggle("on", (b.dataset.page === "free") === isFree));
  if (isFree) renderFreeDir(); else update();
}
window.addEventListener("hashchange", route);
route();
</script></body></html>
"""

free_payload = {"generated_at": None, "benchmark_ref": {}, "providers": {}, "summary": {}, "entries": []}
fc_path = OUT / "free_channels.json"
if fc_path.exists():
    with open(fc_path, encoding="utf-8") as f:
        fc = json.load(f)
    free_payload = {
        "generated_at": fc.get("generated_at"),
        "benchmark_ref": fc.get("benchmark_ref", {}),
        "providers": fc.get("providers", {}),
        "summary": fc.get("summary", {}),
        # 红线：嵌入式免费渠道目录永不携带 M4（仅保留 M0–M3）
        "entries": [e for e in fc.get("entries", []) if e.get("tier") in ("M0", "M1", "M2", "M3")],
    }

html_str = (
    HTML.replace("__META__", json.dumps(meta, ensure_ascii=False, separators=(",", ":")))
    .replace("__PROFILES__", json.dumps(profiles, ensure_ascii=False, separators=(",", ":")))
    .replace("__FREE_CHANNELS__", json.dumps(free_payload, ensure_ascii=False, separators=(",", ":")))
)
out_html = OUT / "benchmark_re.html"
out_html.write_text(html_str, encoding="utf-8")

svg_str = build_static_svg(meta, rows)
out_svg = OUT / "benchmark_re.svg"
out_svg.write_text(svg_str, encoding="utf-8")

update_readme_tables(meta, rows)

print("wrote", out_html, len(html_str), "bytes")
print("wrote", out_svg, len(svg_str), "bytes")
