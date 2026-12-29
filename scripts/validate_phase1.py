# -*- coding: utf-8 -*-
"""
Phase 1（T1-1 / T1-2 / T1-3）の検証スクリプト。
- 原文の段落正本（77行）と行分割（584行）の復元一致
- 行IDの連番・一意性、詩グループの連続性・首数
- 和訳が全行 1 対 1 で存在し、空欄・改行がないこと
- 詩注記が全詩を覆い、行IDが実在すること
- 人物地名用語一覧の参照行IDが実在し、区分件数が統計と一致すること

使い方: python scripts/validate_phase1.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
errors: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        errors.append(msg)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    src = (ROOT / "原文" / "北里志.txt").read_text(encoding="utf-8").splitlines()
    meta = json.loads((ROOT / "原文" / "source_meta.json").read_text(encoding="utf-8"))
    subheads = [sub["title"] for sec in meta["stats"]["sections"] for sub in sec["subsections"]]
    H2 = ("序", "卷上", "卷下", "附錄")
    src_paras = [l for l in src if l not in H2 and l not in subheads]
    src_headings = [l for l in src if l in H2 or l in subheads]

    split = json.loads((ROOT / "原文" / "行対応表.json").read_text(encoding="utf-8"))
    rows = split["rows"]

    check(len(rows) == 584, f"行数が584ではない: {len(rows)}")
    ids = [r["line_id"] for r in rows]
    check(ids == [f"L{i:03d}" for i in range(1, len(rows) + 1)], "line_id が L001.. の連番ではない")
    check(len(set(ids)) == len(ids), "line_id が重複")

    # 分割方針の禁止事項: 行頭が閉じ括弧・句読点のみで始まる行がないか（長い注の復元は除く）
    # 見出しの数と一致
    h = [r["text"] for r in rows if r["kind"] in ("h2", "h3")]
    check(h == src_headings, "見出しの行分割結果が原文の見出し列と一致しない")
    check(len(h) == 23, f"見出し行数が23ではない: {len(h)}")

    # 段落ごとの復元一致
    by_para: dict[int, list[str]] = {}
    for r in rows:
        if r["kind"] in ("h2", "h3"):
            continue
        by_para.setdefault(r["paragraph_no"], []).append(r["text"])
    check(len(by_para) == len(src_paras) == 54, f"段落数が一致しない: {len(by_para)} vs {len(src_paras)}")
    mism = []
    for i, p in enumerate(src_paras, 1):
        if "".join(by_para.get(i, [])) != p:
            mism.append(i)
    check(not mism, f"段落復元の不一致: {mism}")

    # 詩グループ
    poem_ids = [r["poem_id"] for r in rows if r["poem_id"]]
    groups: dict[str, list[str]] = {}
    for r in rows:
        if r["poem_id"]:
            groups.setdefault(r["poem_id"], []).append(r["line_id"])
    check(len(groups) == 35, f"詩の首数が35ではない: {len(groups)}")
    check(sorted(groups) == [f"P{i:02d}" for i in range(1, 36)], "poem_id が P01..P35 の連番ではない")
    for pid, line_ids in groups.items():
        nums = [int(x[1:]) for x in line_ids]
        check(nums == list(range(nums[0], nums[-1] + 1)), f"{pid} の詩行が連続していない")
    check(len(set(poem_ids)) == 35, "同一行に複数の詩番号が付いている")
    kinds = Counter(r["kind"] for r in rows)
    check(dict(kinds) == {"prose": 383, "poem": 178, "h3": 19, "h2": 4}, f"kind 件数が想定と異なる: {dict(kinds)}")
    check(split["stats"]["poem_count"] == 35, "行対応表 stats の poem_count が35ではない")
    check(split["stats"]["total_lines"] == 584, "行対応表 stats の total_lines が584ではない")

    # 和訳
    tr = json.loads((ROOT / "和訳" / "北里志_和訳.json").read_text(encoding="utf-8"))
    trows = tr["rows"]
    check(len(trows) == 584, f"和訳行数が584ではない: {len(trows)}")
    check([x["line_id"] for x in trows] == ids, "和訳の line_id が原文行と一致しない")
    empties = [x["line_id"] for x in trows if not str(x["translation"]).strip()]
    check(not empties, f"空の訳文: {empties[:10]}")
    badnl = [x["line_id"] for x in trows if "\n" in x["translation"] or "\r" in x["translation"]]
    check(not badnl, f"改行を含む訳文: {badnl[:10]}")
    for x, y in zip(rows, trows):
        check(x["text"] == y["original"], f"{x['line_id']} の原文が行対応表と一致しない")
        check(x["line_id"] == y["line_id"] and x["kind"] == y["kind"], f"{x['line_id']} の種別が一致しない")
    # 原文の引用符（詩の「」）が訳文でも同じ行に保たれているか（詩行のみ厳密確認）
    for x in trows:
        if x["kind"] != "poem":
            continue
        o, t = x["original"], x["translation"]
        check(o.startswith("「") == t.startswith("「"), f"{x['line_id']} 詩行の開き「が一致しない")
        check(o.endswith("」") == t.endswith("」"), f"{x['line_id']} 詩行の閉じ」が一致しない")
        check(o.startswith("『") == t.startswith("『"), f"{x['line_id']} 詩行の開き『が一致しない")
        check(o.endswith("』") == t.endswith("』"), f"{x['line_id']} 詩行の閉じ』が一致しない")
    # 章別件数
    ch_order = ("序", "卷上", "卷下", "附錄")
    ch_counts = Counter(x["chapter"] for x in trows)
    check([ch_counts[c] for c in ch_order] == [22, 422, 79, 61], f"章別行数が想定と異なる: {[ch_counts[c] for c in ch_order]}")
    tr_stats = tr["stats"]
    check(tr_stats["poems"] == 35, "和訳 stats の poems が35ではない")
    check(tr_stats["translated_lines"] == 584, "和訳 stats の translated_lines が584ではない")

    # 詩注記
    pn = json.loads((ROOT / "和訳" / "詩注記.json").read_text(encoding="utf-8"))
    check(pn["poem_count"] == 35 and len(pn["poems"]) == 35, "詩注記の首数が35ではない")
    check(sorted(p["poem_id"] for p in pn["poems"]) == sorted(groups), "詩注記の poem_id が行対応表と一致しない")
    idset = set(ids)
    for p in pn["poems"]:
        check(p["line_ids"] == groups[p["poem_id"]], f"{p['poem_id']} の行IDが一致しない")
        check(p["first_line_id"] == p["line_ids"][0] and p["last_line_id"] == p["line_ids"][-1], f"{p['poem_id']} の初終行が一致しない")
        check(all(k in idset for k in p["line_ids"]), f"{p['poem_id']} に未知の行ID")
        for key in ("form", "author", "target", "occasion", "rhyme", "parallelism", "note"):
            check(bool(p.get(key)), f"{p['poem_id']} の {key} が空")

    # 人物・地名・用語
    en = json.loads((ROOT / "解説" / "人物地名用語一覧.json").read_text(encoding="utf-8"))
    for it in en["items"]:
        check(bool(it["refs"]), f"参照行なし: {it['name']}")
        check(all(k in idset for k in it["refs"]), f"{it['name']} に未知の行ID: {[k for k in it['refs'] if k not in idset][:5]}")
        check(bool(it["description"]), f"説明が空: {it['name']}")
        check(bool(it["location"]), f"出典章が空: {it['name']}")
    c2 = Counter(it["category"] for it in en["items"])
    check(en["total"] == len(en["items"]), "一覧 total と items 数が一致しない")
    for k, v in en["counts"].items():
        check(c2[k] == v, f"区分件数が一致しない: {k} {c2[k]} vs {v}")

    print("=== Phase 1 検証 ===")
    print(f"原文段落: {len(src_paras)} / 行分割: {len(rows)}（見出し{h and len(h) or 0}, 散文{kinds['prose']}, 詩行{kinds['poem']}, 詩{len(groups)}首）")
    print(f"原文復元不一致: {len(mism)} 段落")
    print(f"和訳: {len(trows)}行 / 空訳 {len(empties)} / 章別 {[ch_counts[c] for c in ch_order]}")
    print(f"詩注記: {pn['poem_count']}首")
    print(f"人物地名用語: {en['total']}項目 {dict(c2)}")
    print(f"エラー数: {len(errors)}")
    for e in errors:
        print("  ERROR:", e)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
