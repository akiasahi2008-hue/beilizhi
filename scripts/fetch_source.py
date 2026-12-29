# -*- coding: utf-8 -*-
"""
Wikisource（zh.wikisource.org）の「北里志」を MediaWiki API で取得し、
原文/北里志.wikitext（生のウィキテキスト）、原文/北里志.txt（整形テキスト）、
原文/source_meta.json（取得情報・集計）を保存する。

- 出典: https://zh.wikisource.org/zh-hant/北里志 （CC BY-SA）
- 整形方針:
  - <onlyinclude> の範囲のみを使用（Header テンプレート・__TOC__・{{唐朝作品}} は除外）。
  - 節見出し（==...== / ===...===）は「＝」を外して見出し名だけの1行にする。
  - 段落は Wikisource の空行区切りをそのまま1段落＝1行にする（先頭の全角空白は除く）。
  - 割り注 {{*|（...）}} は囲みの括弧だけを残し、原文どおりインラインに置く。
  - 原文の文字（異体字・人名・地名等）は一切変更しない。

使い方:
  python scripts/fetch_source.py
  python scripts/fetch_source.py --wikitext-file path/to/local.wikitext  # 再取得せずローカルから整形
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

TITLE = "北里志"
API_URL = "https://zh.wikisource.org/w/api.php"
SOURCE_URL = "https://zh.wikisource.org/zh-hant/北里志"
USER_AGENT = "beilizhi-translation/0.1 (local research; contact via github akiasahi2008-hue/beilizhi)"

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "原文"


def fetch_page() -> dict:
    params = {
        "action": "query",
        "prop": "revisions",
        "titles": TITLE,
        "rvslots": "main",
        "rvprop": "content|ids|timestamp|user|comment",
        "redirects": "1",
        "format": "json",
        "formatversion": "2",
    }
    url = API_URL + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    page = data["query"]["pages"][0]
    if page.get("missing"):
        raise RuntimeError(f"Wikisource にページがありません: {TITLE}")
    return page


HEADING_RE = re.compile(r"^={2,}\s*(.*?)\s*={2,}$")
NOTE_RE = re.compile(r"\{\{\*\|(.*?)\}\}", re.S)
TEMPLATE_RE = re.compile(r"\{\{.*?\}\}", re.S)


def clean_wikitext(wikitext: str) -> tuple[list[str], int]:
    """ウィキテキストを 1行＝1見出し/1段落 のプレーンテキスト行に変換する。"""
    m = re.search(r"<onlyinclude>(.*?)</onlyinclude>", wikitext, re.S)
    if not m:
        raise RuntimeError("<onlyinclude> が見つかりません")
    body = m.group(1)

    note_count = len(NOTE_RE.findall(body))
    body = NOTE_RE.sub(lambda mm: mm.group(1), body)  # {{*|（注）}} -> （注）
    leftover = TEMPLATE_RE.findall(body)
    if leftover:
        raise RuntimeError(f"未処理のテンプレートが残っています: {leftover[:3]}")

    lines: list[str] = []
    for raw_line in body.splitlines():
        s = raw_line.strip()  # 行頭の全角空白（U+3000）も含めて除去
        if not s:
            continue
        hm = HEADING_RE.match(s)
        if hm:
            lines.append(hm.group(1).strip())
        else:
            lines.append(s)
    return lines, note_count


def build_stats(raw_wikitext: str, lines: list[str], note_count: int) -> dict:
    # 生ウィキテキスト側で見出しレベルを判定し、整形後の行と順に対応させる。
    m = re.search(r"<onlyinclude>(.*?)</onlyinclude>", raw_wikitext, re.S)
    body = m.group(1)
    body_wo_notes = NOTE_RE.sub(lambda mm: mm.group(1), body)
    raw_items: list[tuple[int, str]] = []  # (heading_level, text)
    for raw_line in body_wo_notes.splitlines():
        s = raw_line.strip()
        if not s:
            continue
        hm = re.match(r"^(={2,})\s*(.*?)\s*\1$", s)
        if hm:
            raw_items.append((len(hm.group(1)), hm.group(2).strip()))
        else:
            raw_items.append((0, s))
    if len(raw_items) != len(lines):
        raise RuntimeError("行対応がずれています")

    sections: list[dict] = []
    current_h2: dict | None = None
    current_sub: dict | None = None
    for (level, _), text in zip(raw_items, lines):
        if level == 2:
            current_h2 = {
                "title": text,
                "headings": [],
                "paragraphs": 0,
                "chars": 0,
                "han_chars": 0,
                "subsections": [],
            }
            sections.append(current_h2)
            current_sub = None
        elif level == 3:
            current_sub = {"title": text, "paragraphs": 0, "chars": 0, "han_chars": 0}
            if current_h2 is None:
                raise RuntimeError(f"h3 が h2 より前にあります: {text}")
            current_h2["headings"].append(text)
            current_h2["subsections"].append(current_sub)
        else:
            if current_h2 is None:
                raise RuntimeError(f"本文が h2 より前にあります: {text[:20]}")
            current_h2["paragraphs"] += 1
            current_h2["chars"] += len(text)
            current_h2["han_chars"] += count_han(text)
            if current_sub is not None:
                current_sub["paragraphs"] += 1
                current_sub["chars"] += len(text)
                current_sub["han_chars"] += count_han(text)

    paras = [ln for (lvl, _), ln in zip(raw_items, lines) if lvl == 0]
    headings = [(lvl, ln) for (lvl, _), ln in zip(raw_items, lines) if lvl > 0]

    return {
        "line_count_total": len(lines),
        "heading_count": len(headings),
        "heading_count_h2": sum(1 for lvl, _ in headings if lvl == 2),
        "heading_count_h3": sum(1 for lvl, _ in headings if lvl == 3),
        "paragraph_count": len(paras),
        "note_count": note_count,
        "body_chars": sum(len(p) for p in paras),
        "body_han_chars": sum(count_han(p) for p in paras),
        "body_other_chars": sum(len(p) - count_han(p) for p in paras),
        "file_chars_without_newlines": sum(len(l) for l in lines),
        "h2_titles": [s["title"] for s in sections],
        "h3_count": sum(len(s["headings"]) for s in sections),
        "sections": sections,
    }


HAN_RE = re.compile(
    r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ffff]"
)


def count_han(text: str) -> int:
    return len(HAN_RE.findall(text))


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--wikitext-file", help="取得済みウィキテキストを再利用する")
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args(argv)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    fetched_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    if args.wikitext_file:
        wikitext = Path(args.wikitext_file).read_text(encoding="utf-8")
        page_meta = {"note": "local wikitext file"}
    else:
        page = fetch_page()
        rev = page["revisions"][0]
        wikitext = rev["slots"]["main"]["content"]
        page_meta = {
            "pageid": page["pageid"],
            "title": page["title"],
            "revid": rev["revid"],
            "rev_timestamp": rev["timestamp"],
            "rev_user": rev.get("user"),
            "rev_comment": rev.get("comment", ""),
            "touched": page.get("touched"),
        }

    lines, note_count = clean_wikitext(wikitext)
    stats = build_stats(wikitext, lines, note_count)

    (out_dir / "北里志.wikitext").write_text(wikitext if wikitext.endswith("\n") else wikitext + "\n", encoding="utf-8", newline="\n")
    (out_dir / "北里志.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    meta = {
        "source_url": SOURCE_URL,
        "api_url": API_URL,
        "fetched_at_utc": fetched_at,
        "license": "CC BY-SA 4.0（Wikisource）",
        **page_meta,
        "format_note": (
            "原文/北里志.txt は <onlyinclude> 内を 1行＝1見出し/1段落 に整形。"
            "見出し記号は除去。割り注 {{*|（...）}} は括弧を残してインライン化。"
        ),
        "stats": stats,
    }
    (out_dir / "source_meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    print(json.dumps({k: stats[k] for k in [
        "line_count_total", "heading_count", "heading_count_h2", "heading_count_h3",
        "paragraph_count", "note_count", "body_chars", "body_han_chars",
        "body_other_chars", "file_chars_without_newlines", "h2_titles",
    ]}, ensure_ascii=False, indent=2))
    for s in stats["sections"]:
        print(f'  [{s["title"]}] headings={len(s["headings"])} paragraphs={s["paragraphs"]} chars={s["chars"]} han={s["han_chars"]}')
        for sub in s["subsections"]:
            print(f'    - {sub["title"]}: paragraphs={sub["paragraphs"]} chars={sub["chars"]} han={sub["han_chars"]}')
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
