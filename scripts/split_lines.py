# -*- coding: utf-8 -*-
"""
原文/北里志.txt（T0-2 の段落正本・77行）を行分割し、
原文/北里志_行分割.txt・原文/行対応表.csv・原文/行対応表.json を生成する。

分割方針（T1-1）:
- 見出し（Wikisource の h2/h3）は 1 見出し＝1 行。
- 散文は文末記号（。？！）で 1 文＝1 行。ただし括弧内の文末記号では区切らない。
- 長い割り注（22字以上かつ文末記号を含む）だけは独立した注ブロックとして扱い、
  注の内部も同じ規則で分割する（短い注はインラインのまま）。
- 詩（「」または『』で囲まれた韻文、計35首）は句（，。？！）単位で 1 句＝1 行。
  詩中の割り注（（音翹）など）の内部では区切らない。
- 原文の文字は一切変更しない（各行を連結すると段落正本に完全に復元できる）。
- 分割根拠は行対応表の split_basis 列に記録する。

使い方:
  python scripts/split_lines.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_TXT = ROOT / "原文" / "北里志.txt"
OUT_TXT = ROOT / "原文" / "北里志_行分割.txt"
OUT_CSV = ROOT / "原文" / "行対応表.csv"
OUT_JSON = ROOT / "原文" / "行対応表.json"

H2 = ("序", "卷上", "卷下", "附錄")

# 詩・韻文として扱う引用の書き出し（35首。散文の会話・口上は含めない）。
POEM_STARTS = [
    "嚴吹如何下太清",  # 1 鄭休範→天水仙哥
    "應是前生有宿冤",  # 2 楚兒
    "大開眼界莫言冤",  # 3 鄭光業
    "未識都知面",      # 4 盧嗣業
    "南行忽見李深之",  # 5 佚名（注中の詩）
    "氣餘三五喘",      # 6 顏令賓
    "昨日尋仙子",      # 7 哀挽詞一
    "殘春扶病飲",      # 8 哀挽詞二
    "浪意何堪念",      # 9 哀挽詞三
    "奄忽那如此",      # 10 哀挽詞四
    "盡道萊兒口可憑",  # 11 小子弟輩
    "黃口小兒口沒憑",  # 12 萊兒
    "魚鑰獸環斜掩門",  # 13 天水光遠
    "長者車塵每到門",  # 14 萊兒
    "慈恩塔下親泥壁",  # 15 趙為山
    "怪得清風送異香",  # 16 崔知之
    "彩翠仙衣紅玉膚",  # 17 孫棨→宜之
    "移壁回窗費幾朝",  # 18 孫棨 其一
    "寒繡紅衣餉阿嬌",  # 19 孫棨 其二
    "試共卿卿戲語粗",  # 20 孫棨 其三
    "苦把文章邀勸人",  # 21 宜之
    "日日悲傷未有圖",  # 22 宜之
    "韶妙如何有遠圖",  # 23 孫棨
    "久賦恩情慾托身",  # 24 宜之
    "巧制新章拍指新",  # 25 鄭仁表→俞洛真
    "引君來訪洞中仙",  # 26 孫棨
    "春暮花株繞戶飛",  # 27 李標
    "怪得犬驚雞亂飛",  # 28 王蘇蘇
    "尋常凡木最輕樗",  # 29 孫棨
    "張公吃酒李公顛",  # 30 曲中唱
    "莫將龐大作荍",    # 31 街中唱
    "銀缸斜背解鳴珰",  # 32 裴思謙
    "郎君得意及青春",  # 33 楊汝士
    "春來無處不閑行",  # 34 鄭合敬
]

# 詩として扱うもう一つの韻文（『』内の二句、35首目）。
STREET_VERSE = "舍下雄雞失一足，街頭小福拉三拳。"

QUOTE_RE = re.compile(r"「([^「」]*)」|『([^『』]*)』")
NOTE_RE = re.compile(r"（([^（）]*)）")
CLOSERS = "」』）】〕〉》"
TERM = "。？！"


def split_poem_lines(content: str) -> list[str]:
    """詩の内部を句（，。？！）で分割する。括弧内は区切らない。"""
    out: list[str] = []
    cur = ""
    depth = 0
    for ch in content:
        cur += ch
        if ch == "（":
            depth += 1
        elif ch == "）":
            depth = max(0, depth - 1)
        elif ch in "，。？！" and depth == 0:
            out.append(cur)
            cur = ""
    if cur:
        out.append(cur)
    return out


def split_prose(text: str) -> list[str]:
    """散文を文末記号（。？！）で分割する。括弧内は区切らない。"""
    out: list[str] = []
    cur = ""
    i = 0
    depth = 0
    while i < len(text):
        ch = text[i]
        cur += ch
        i += 1
        if ch == "（":
            depth += 1
        elif ch == "）":
            depth = max(0, depth - 1)
        elif ch in TERM and depth == 0:
            while i < len(text) and text[i] in CLOSERS:
                cur += text[i]
                i += 1
            out.append(cur)
            cur = ""
    if cur:
        out.append(cur)
    return out


def split_rich(text: str, in_note: bool = False) -> list[tuple[str, str, bool]]:
    """詩・長い割り注を保護しながら散文を分割する。"""
    poem_all: list[tuple[int, int, str]] = []
    for m in QUOTE_RE.finditer(text):
        inner = m.group(1) if m.group(1) is not None else m.group(2)
        if inner.strip() == STREET_VERSE or any(inner.startswith(s) for s in POEM_STARTS):
            poem_all.append((m.start(), m.end(), "poem"))

    sv = text.find(STREET_VERSE)
    if sv != -1 and not any(a <= sv < b for a, b, _ in poem_all):
        a = sv - 1 if sv > 0 and text[sv - 1] == "『" else sv
        b = sv + len(STREET_VERSE)
        if b < len(text) and text[b] == "』":
            b += 1
        poem_all.append((a, b, "poem"))
    poem_all.sort()

    block_cand: list[tuple[int, int, str]] = []
    for m in NOTE_RE.finditer(text):
        inner = m.group(1)
        if len(m.group(0)) >= 22 and any(c in inner for c in TERM):
            block_cand.append((m.start(), m.end(), "note"))

    events: list[tuple[int, int, str]] = []
    for a, b, t in poem_all:
        if not any(ca <= a < cb for ca, cb, _ in block_cand):
            events.append((a, b, t))
    for a, b, t in block_cand:
        if not any(pa <= a < pb for pa, pb, _ in poem_all):
            events.append((a, b, t))
    events.sort()

    lines: list[tuple[str, str, bool]] = []
    pos = 0
    for a, b, typ in events:
        pre = text[pos:a]
        if pre:
            lines.extend(("prose", x, in_note) for x in split_prose(pre))
        if typ == "poem":
            q = text[a:b]
            inner = q[1:-1]
            pieces = split_poem_lines(inner)
            for k, pc in enumerate(pieces):
                s = (q[0] if k == 0 else "") + pc + (q[-1] if k == len(pieces) - 1 else "")
                lines.append(("poem", s, in_note))
            pos = b
        else:
            inner = text[a + 1 : b - 1]
            j = b
            while j < len(text) and text[j] in "，。、；：？！":
                j += 1
            tailpunct = text[b:j]
            sub = split_rich(inner, in_note=True)
            for si, (k, s, _flag) in enumerate(sub):
                if si == 0:
                    s = "（" + s
                if si == len(sub) - 1:
                    s = s + "）" + tailpunct
                lines.append((k, s, True))
            pos = j
    tail = text[pos:]
    if tail:
        lines.extend(("prose", x, in_note) for x in split_prose(tail))
    if not text:
        lines = [("prose", "", in_note)]
    return lines


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    src_lines = SRC_TXT.read_text(encoding="utf-8").splitlines()
    meta = json.loads((ROOT / "原文" / "source_meta.json").read_text(encoding="utf-8"))
    subheads = [sub["title"] for sec in meta["stats"]["sections"] for sub in sec["subsections"]]

    chapter = None
    subsection = None
    para_no = 0
    raw_rows: list[dict] = []
    paragraphs: dict[int, list[str]] = {}

    for ln in src_lines:
        if ln in H2:
            chapter = ln
            subsection = None
            raw_rows.append({
                "chapter": chapter, "subsection": "", "paragraph_no": "",
                "kind": "h2", "note_block": False, "text": ln,
                "split_basis": "大見出し（Wikisource h2）",
            })
            continue
        if ln in subheads:
            subsection = ln
            raw_rows.append({
                "chapter": chapter, "subsection": subsection, "paragraph_no": "",
                "kind": "h3", "note_block": False, "text": ln,
                "split_basis": "小見出し（Wikisource h3）",
            })
            continue
        para_no += 1
        paragraphs[para_no] = []
        for kind, text, in_note in split_rich(ln):
            if not text.strip():
                continue
            paragraphs[para_no].append(text)
            if kind == "poem":
                basis = "詩の句（，。？！）で分割。括弧内は区切らない" + ("。長い割り注ブロック内" if in_note else "")
            else:
                basis = "文末（。？！）で分割。括弧内は区切らない" + ("。長い割り注ブロック内" if in_note else "。長い割り注は独立行化")
            raw_rows.append({
                "chapter": chapter, "subsection": subsection, "paragraph_no": para_no,
                "kind": kind, "note_block": in_note, "text": text,
                "split_basis": basis,
            })

    # 段落正本との復元照合（行を連結して元の段落に戻るか）
    src_paras = [
        l for l in src_lines
        if l not in H2 and l not in subheads
    ]
    if len(src_paras) != para_no:
        raise RuntimeError("段落数が一致しません")
    for i, p in enumerate(src_paras, 1):
        joined = "".join(paragraphs[i])
        if joined != p:
            raise RuntimeError(f"P{i:02d} の復元が一致しません")

    # 行IDを付与し、詩の連続行に詩番号を振る
    rows: list[dict] = []
    poem_no = 0
    in_poem = False
    for i, r in enumerate(raw_rows, 1):
        line_id = f"L{i:03d}"
        if r["kind"] == "poem":
            if not in_poem:
                poem_no += 1
                in_poem = True
            poem_id = f"P{poem_no:02d}"
        else:
            in_poem = False
            poem_id = ""
        rows.append({"line_id": line_id, "poem_id": poem_id, **r})

    OUT_TXT.write_text("\n".join(r["text"] for r in rows) + "\n", encoding="utf-8", newline="\n")

    fields = ["line_id", "chapter", "subsection", "paragraph_no", "kind", "poem_id", "note_block", "text", "split_basis"]
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if v is None else v) for k, v in r.items()})

    stats = {
        "total_lines": len(rows),
        "heading_lines": sum(1 for r in rows if r["kind"] in ("h2", "h3")),
        "h2": sum(1 for r in rows if r["kind"] == "h2"),
        "h3": sum(1 for r in rows if r["kind"] == "h3"),
        "prose_lines": sum(1 for r in rows if r["kind"] == "prose"),
        "poem_lines": sum(1 for r in rows if r["kind"] == "poem"),
        "poem_count": poem_no,
        "note_block_lines": sum(1 for r in rows if r["note_block"]),
        "source_paragraphs": para_no,
    }
    OUT_JSON.write_text(
        json.dumps({"stats": stats, "rows": rows}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n",
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
