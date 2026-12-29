# -*- coding: utf-8 -*-
"""
分割済み原文（原文/行対応表.json）と各チャンクの和訳 JSON を統合し、
和訳/北里志_和訳.json ・ 和訳/北里志_和訳.txt ・ 和訳/北里志_和訳.md を生成する。

入力の和訳チャンクは -t で指定したディレクトリの chunk1.json 〜 chunk7.json
（{"L001": "訳文", ...} 形式）。全 584 行の line_id が 1 対 1 で揃っていることを
検証し、欠落・余剰・空欄があればエラーで停止する。

使い方:
  python scripts/merge_translation.py -t C:\\Users\\...\\trans
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROWS = json.loads((ROOT / "原文" / "行対応表.json").read_text(encoding="utf-8"))["rows"]
POEMS = json.loads((ROOT / "和訳" / "詩注記.json").read_text(encoding="utf-8"))["poems"]

CHUNKS = 7
CHAPTER_ORDER = ("序", "卷上", "卷下", "附錄")
CHAPTER_LABEL = {"序": "序", "卷上": "卷上（卷上）", "卷下": "卷下", "附錄": "附錄"}


def load_chunks(tdir: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for n in range(1, CHUNKS + 1):
        f = tdir / f"chunk{n}.json"
        data = json.loads(f.read_text(encoding="utf-8-sig"))
        for k, v in data.items():
            if k in out:
                raise RuntimeError(f"重複した line_id: {k}")
            if not isinstance(v, str) or not v.strip():
                raise RuntimeError(f"空の訳文: {k} ({f.name})")
            if "\n" in v or "\r" in v:
                raise RuntimeError(f"改行を含む訳文: {k} ({f.name})")
            out[k] = v
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("-t", "--trans-dir", required=True)
    args = ap.parse_args()
    tdir = Path(args.trans_dir)

    trans = load_chunks(tdir)
    expected = [r["line_id"] for r in ROWS]
    missing = [x for x in expected if x not in trans]
    extra = [x for x in trans if x not in set(expected)]
    if missing or extra:
        raise RuntimeError(f"line_id の不一致: missing={missing[:5]} extra={extra[:5]}")

    poem_by_id = {p["poem_id"]: p for p in POEMS}

    out_rows = []
    for r in ROWS:
        tr = trans[r["line_id"]]
        p = poem_by_id.get(r["poem_id"]) if r["poem_id"] else None
        out_rows.append({
            "line_id": r["line_id"],
            "chapter": r["chapter"],
            "subsection": r["subsection"],
            "paragraph_no": r["paragraph_no"],
            "kind": r["kind"],
            "poem_id": r["poem_id"],
            "note_block": r["note_block"],
            "original": r["text"],
            "translation": tr,
            "split_basis": r["split_basis"],
            "poem_author": (p["author"] if p and r["line_id"] == p["first_line_id"] else ""),
        })

    # 章・小見出しごとの件数
    chapters: "OrderedDict[str, dict]" = OrderedDict()
    for ch in CHAPTER_ORDER:
        cr = [x for x in out_rows if x["chapter"] == ch]
        poem_ids = sorted({x["poem_id"] for x in cr if x["poem_id"]})
        subs: "OrderedDict[str, int]" = OrderedDict()
        for x in cr:
            if x["kind"] == "h3":
                subs[x["original"]] = 0
            elif x["subsection"]:
                subs[x["subsection"]] = subs.get(x["subsection"], 0) + 1
        chapters[ch] = {
            "first_line_id": cr[0]["line_id"] if cr else "",
            "last_line_id": cr[-1]["line_id"] if cr else "",
            "lines": len(cr),
            "prose_lines": sum(1 for x in cr if x["kind"] == "prose"),
            "poem_lines": sum(1 for x in cr if x["kind"] == "poem"),
            "heading_lines": sum(1 for x in cr if x["kind"] in ("h2", "h3")),
            "poems": len(poem_ids),
            "poem_ids": poem_ids,
            "subsections": subs,
        }

    all_poem_lines = [x for x in out_rows if x["kind"] == "poem"]
    stats = {
        "total_lines": len(out_rows),
        "translated_lines": sum(1 for x in out_rows if x["translation"].strip()),
        "original_chars": sum(len(x["original"]) for x in out_rows),
        "translation_chars": sum(len(x["translation"]) for x in out_rows),
        "lines_by_kind": {
            "h2": sum(1 for x in out_rows if x["kind"] == "h2"),
            "h3": sum(1 for x in out_rows if x["kind"] == "h3"),
            "prose": sum(1 for x in out_rows if x["kind"] == "prose"),
            "poem": len(all_poem_lines),
        },
        "poems": len(POEMS),
        "poem_line_ids": {p["poem_id"]: len(p["line_ids"]) for p in POEMS},
        "chapters": {ch: {k: v for k, v in d.items() if k != "subsections"} for ch, d in chapters.items()},
    }
    json_out = {
        "title": "北里志 現代日本語訳（原文1行＝和訳1行）",
        "source": "Wikisource『北里志』revid 1342447（CC BY-SA 4.0）を原文/北里志.txtとして再録",
        "line_count": len(out_rows),
        "stats": stats,
        "rows": out_rows,
    }
    (ROOT / "和訳" / "北里志_和訳.json").write_text(
        json.dumps(json_out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    # テキスト（1行ID＋訳文の鏡写し）
    txt = []
    for x in out_rows:
        if x["kind"] == "h2":
            txt.append(f"\n## {x['translation']}  [{x['line_id']}]")
        elif x["kind"] == "h3":
            txt.append(f"\n### {x['translation']}  [{x['line_id']}]")
        elif x["kind"] == "poem":
            txt.append(f"{x['line_id']} [{x['poem_id']}] {x['translation']}")
        else:
            txt.append(f"{x['line_id']} {x['translation']}")
    (ROOT / "和訳" / "北里志_和訳.txt").write_text("\n".join(txt).lstrip("\n") + "\n", encoding="utf-8", newline="\n")

    # Markdown（章・小見出し・詩注記参照付き）
    md = ["# 『北里志』現代日本語訳", "",
          "原文1行＝和訳1行の鏡写し。行IDは `原文/行対応表.json` に対応する。",
          "詩の作者・贈答関係は `和訳/詩注記.md` を参照。", ""]
    for ch in CHAPTER_ORDER:
        md.append(f"## {ch}  〔{chapters[ch]['first_line_id']}–{chapters[ch]['last_line_id']}／{chapters[ch]['lines']}行〕")
        md.append("")
        cur_sub = None
        for x in out_rows:
            if x["chapter"] != ch:
                continue
            if x["kind"] == "h2":
                continue
            if x["kind"] == "h3":
                cur_sub = x["original"]
                md.append(f"### {x['translation']}  〔{x['line_id']}〕")
                md.append("")
                continue
            if x["kind"] == "poem":
                if x["line_id"] == poem_by_id[x["poem_id"]]["first_line_id"]:
                    p = poem_by_id[x["poem_id"]]
                    md.append(f"<sub>詩 {p['poem_id']}：{p['author']}／{p['target']}（{p['form']}）</sub>")
                md.append(f"{x['line_id']}　{x['translation']}<br>")
                if x["line_id"] == poem_by_id[x["poem_id"]]["last_line_id"]:
                    md.append("")
            else:
                md.append(f"{x['line_id']}　{x['translation']}<br>")
        md.append("")
    (ROOT / "和訳" / "北里志_和訳.md").write_text("\n".join(md), encoding="utf-8", newline="\n")

    print(json.dumps({"total_lines": stats["total_lines"], "translated_lines": stats["translated_lines"],
                      "poems": stats["poems"], "chapters": stats["chapters"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
