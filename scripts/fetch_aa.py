# -*- coding: utf-8 -*-
"""抓 Artificial Analysis 的分项成绩（不使用它的综合指数）。

2026-12 起 AA 把内嵌 RSC 数据拆成了单榜结构：每个评测页只带本榜的 "score"，
不再在 HLE 页面打包全部分项，因此逐个评测页抓取；旧版命名字段仅作兼容回退。
"""
import csv, os, re
from datetime import datetime

from fetchlib import get

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "aa")

EVAL_SOURCES = [
    ("aa_hle", "https://artificialanalysis.ai/evaluations/humanitys-last-exam", "hle"),
    ("aa_lcr", "https://artificialanalysis.ai/evaluations/artificial-analysis-long-context-reasoning", "lcr"),
    ("aa_critpt", "https://artificialanalysis.ai/evaluations/critpt", "critpt"),
    ("aa_scicode", "https://artificialanalysis.ai/evaluations/scicode", "scicode"),
    ("aa_omniscience", "https://artificialanalysis.ai/evaluations/omniscience", "omniscience"),
    ("aa_automation", "https://artificialanalysis.ai/evaluations/automationbench-aa", "automationBenchPartialScore"),
]
ANCHOR = "DeepSeek V4.1 Flash 1214"
_ANCHOR_RE = re.compile(r"deepseek.*v?4[\s._-]*1.*flash.*1214", re.I)

_HEAD_RE = re.compile(r'"slug":"([a-z0-9\-]+)","name":"([^"]+)","shortName"')
_SCORE_RE = re.compile(r'"score":(-?[0-9]+(?:\.[0-9]+)?)')


def is_anchor(row):
    """AA 2026-12 起把基准换成了 1214：slug 仍是 deepseek-v4-1-flash，显示名带 1214。"""
    raw = f"{row.get('model_slug', '')} {row.get('model_name', '')}".replace("-", " ").replace("_", " ")
    return bool(_ANCHOR_RE.search(raw))


def parse_eval_page(page, sid, legacy_field):
    """解析单个评测页：优先新版单榜 "score"，未命中回退旧版命名字段；按 slug 去重保留首条。"""
    u = page.replace('\\"', '"')
    heads = list(_HEAD_RE.finditer(u))
    rows, seen = [], set()
    for i, m in enumerate(heads):
        slug = m.group(1)
        if slug in seen:
            continue
        end = heads[i + 1].start() if i + 1 < len(heads) else len(u)
        chunk = u[m.start():end]
        mm = _SCORE_RE.search(chunk)
        if not mm:
            mm = re.search(r'"%s":(-?[0-9]+(?:\.[0-9]+)?)' % re.escape(legacy_field), chunk)
        if not mm:
            continue
        seen.add(slug)
        rows.append({"source_id": sid, "model_slug": slug,
                     "model_name": m.group(2), "score": float(mm.group(1))})
    return rows


def main():
    rows = []
    for sid, url, legacy_field in EVAL_SOURCES:
        page = get(url, timeout=90)
        part = parse_eval_page(page, sid, legacy_field)
        if not part:
            raise SystemExit(f"{sid}: AA 页面没解析出任何分数（结构变了？），不覆盖现有数据")
        hit = next((r["model_slug"] for r in part if is_anchor(r)), None)
        print(f"{sid}: {len(part)} rows, anchor {'hit: ' + hit if hit else 'MISS (anchor-free RMA)'}")
        rows.extend(part)
    # fail-closed：页面结构一变（或整个榜下架），解析可能"成功"但一行都没有。
    # 那样会把现有的 AA 证据整片冲掉，而且退出码还是 0——周表会把它记成 fresh。
    if not rows:
        raise SystemExit("AA 页面没解析出任何分数（结构变了？），不覆盖现有数据")
    if not any(is_anchor(r) for r in rows):
        raise SystemExit(f"AA 数据里没有任何 {ANCHOR} 基准：无法锚定整体尺度，不覆盖现有数据")

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "aa_rows.csv")
    old = 0
    if os.path.exists(path):
        old = sum(1 for _ in csv.DictReader(open(path, encoding="utf-8-sig")))
    stamp = datetime.now().strftime("%Y-%m-%dT%H:%M")
    for r in rows:
        r["fetched_at"] = stamp          # 活榜没有版本日期，证据日期只能记抓取时刻
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["source_id", "model_slug", "model_name", "score", "fetched_at"])
        w.writeheader(); w.writerows(rows)
    print("wrote", path, len(rows), "rows")
    if old and len(rows) < old * 0.8:
        print(f"  注意：行数从 {old} 掉到 {len(rows)}（>20%），确认是榜单真的瘦了而不是抓取端漏了一半")


if __name__ == "__main__":
    main()
