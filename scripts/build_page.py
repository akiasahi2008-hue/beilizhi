# -*- coding: utf-8 -*-
"""
T2-1 / T2-2 / T2-3: 和訳/index.html（北里志 和訳・解説ページ）を生成する。

入力:
  原文/行対応表.json, 和訳/北里志_和訳.json, 和訳/詩注記.json,
  解説/人物地名用語一覧.json, 解説/解説カード.json,
  assets/page.css（長安志 和訳/巻8.html のスタイルから出典明記の上で踏襲）, assets/custom.css
出力:
  和訳/index.html（CSS・JS・詩注記データを内蔵した単一HTML）

使い方: python scripts/build_page.py
"""
from __future__ import annotations

import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "和訳" / "index.html"

SITE_BASE = "https://aki-asahi.com/hobby/史書/北里志/"
CANONICAL = SITE_BASE + "index.html"
OGP_IMAGE = SITE_BASE + "assets/ogp.png"
PORTAL = "../史書.html"
GIS = "../長安志/map/index.html"
CHANGANZHI_VOL8 = "../長安志/和訳/巻8.html"

# 訳文の括弧のうち、原文の割り注に対応しないもの（訳者補足）。
# L362 は原文の反切注「（出甲反）」を訳文が「（酒席の進行役）」と補っており、
# 原文の割り注の翻訳ではないため、訳者補足として扱う。
NOTE_GROUP_OVERRIDES = {"L362": []}


# ---------------------------------------------------------------------------
# 括弧の分類（原文の割り注 ↔ 訳者補足）
# ---------------------------------------------------------------------------
def paren_groups(text: str) -> list[dict]:
    """全角括弧のグループを返す。start/end は text 内の添字（両端含む）。"""
    stack: list[int] = []
    groups: list[dict] = []
    top_idx = -1
    for i, ch in enumerate(text):
        if ch == "（":
            if not stack:
                top_idx += 1
            stack.append(i)
        elif ch == "）":
            if stack:
                s = stack.pop()
                groups.append(
                    {
                        "start": s,
                        "end": i,
                        "depth": len(stack) + 1,
                        "top_idx": top_idx if len(stack) == 0 else None,
                    }
                )
    # top_idx を正しく振り直す（入れ子がある場合、内側の閉じ括弧時点では depth>1）
    top = 0
    opener_to_top: dict[int, int] = {}
    stack = []
    for i, ch in enumerate(text):
        if ch == "（":
            if not stack:
                opener_to_top[i] = top
                top += 1
            stack.append(i)
        elif ch == "）":
            if stack:
                s = stack.pop()
                for g in groups:
                    if g["start"] == s:
                        g["top_idx"] = opener_to_top[s] if g["depth"] == 1 else None
    groups.sort(key=lambda g: (g["start"], g["end"]))
    return groups


def top_groups(groups: list[dict]) -> list[dict]:
    return [g for g in groups if g["depth"] == 1]


def wrap_original_notes(text: str) -> str:
    """原文表示用：トップレベルの割り注を span.orig-note で囲む。"""
    groups = paren_groups(text)
    opens: dict[int, list[str]] = {}
    closes: dict[int, int] = {}
    for g in groups:
        opens.setdefault(g["start"], []).append(g["start"])
        closes[g["end"]] = closes.get(g["end"], 0) + 1
    out: list[str] = []
    for i, ch in enumerate(text):
        if i in opens:
            for _ in sorted(opens[i], key=lambda s: 0):
                out.append('<span class="orig-note" title="原文の割り注">')
        out.append(html.escape(ch, quote=False))
        if i in closes:
            for _ in range(closes[i]):
                out.append("</span>")
    return "".join(out)


def note_top_indices(row: dict) -> set[int]:
    """訳文のトップレベル括弧のうち、原文の割り注の翻訳に対応するものの番号。"""
    lid = row["line_id"]
    if lid in NOTE_GROUP_OVERRIDES:
        return set(NOTE_GROUP_OVERRIDES[lid])
    og = top_groups(paren_groups(row["original"]))
    tg = top_groups(paren_groups(row["translation"]))
    if len(og) == len(tg):
        return set(range(len(tg)))
    return set()


def wrap_translation_parens(row: dict) -> str:
    """訳文表示用：原文の割り注に対応する括弧は span.orig-note、それ以外は span.tr-gloss。"""
    text = row["translation"]
    groups = paren_groups(text)
    if not groups:
        return html.escape(text, quote=False)
    note_top = note_top_indices(row)
    opens: dict[int, list[tuple[int, str, str]]] = {}
    closes: dict[int, list[tuple[int, str]]] = {}
    for g in groups:
        is_note = g["depth"] == 1 and g["top_idx"] in note_top
        if is_note:
            cls, title = "orig-note", "原文の割り注に対応する訳文"
        else:
            cls, title = "tr-gloss", "訳者による補足"
        opens.setdefault(g["start"], []).append((g["depth"], cls, title))
        closes.setdefault(g["end"], []).append((g["depth"], cls))
    out: list[str] = []
    for i, ch in enumerate(text):
        for _depth, cls, title in sorted(opens.get(i, []), key=lambda x: x[0]):
            out.append(f'<span class="{cls}" title="{title}">')
        out.append(html.escape(ch, quote=False))
        for _depth, _cls in sorted(closes.get(i, []), key=lambda x: -x[0]):
            out.append("</span>")
    return "".join(out)


def paren_stats(rows: list[dict]) -> dict:
    orig_note_spans = 0
    trans_note_spans = 0
    trans_gloss_spans = 0
    for row in rows:
        og = top_groups(paren_groups(row["original"]))
        orig_note_spans += len(og)
        tg = top_groups(paren_groups(row["translation"]))
        note_top = note_top_indices(row)
        trans_note_spans += len(note_top & set(range(len(tg))))
        for g in paren_groups(row["translation"]):
            if g["depth"] == 1:
                if g["top_idx"] not in note_top:
                    trans_gloss_spans += 1
            else:
                trans_gloss_spans += 1
    return {
        "orig_note_spans": orig_note_spans,
        "trans_note_spans": trans_note_spans,
        "trans_gloss_spans": trans_gloss_spans,
    }


# ---------------------------------------------------------------------------
# ユーティリティ
# ---------------------------------------------------------------------------
def esc(s: str) -> str:
    return html.escape(s, quote=True)


def line_to_idx(line_id: str) -> int:
    return int(line_id[1:]) - 1


def compress_refs(refs: list[str]) -> list[tuple[str, str]]:
    """連続する行IDをまとめる。returns [(label, first_line_id), ...]. 例: L056–L082."""
    nums = sorted({int(x[1:]) for x in refs})
    runs: list[tuple[int, int]] = []
    for n in nums:
        if runs and n == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], n)
        else:
            runs.append((n, n))
    out = []
    for a, b in runs:
        first = f"L{a:03d}"
        if a == b:
            out.append((first, first))
        else:
            out.append((first, f"L{a:03d}–L{b:03d}"))
    return out


def count_span_attrs(text: str, cls: str) -> int:
    return len(re.findall(rf'<span class="{cls}"', text))


# ---------------------------------------------------------------------------
# 読み込み
# ---------------------------------------------------------------------------
def load_data() -> dict:
    d = {}
    d["split"] = json.loads((ROOT / "原文" / "行対応表.json").read_text(encoding="utf-8"))
    d["tr"] = json.loads((ROOT / "和訳" / "北里志_和訳.json").read_text(encoding="utf-8"))
    d["poems"] = json.loads((ROOT / "和訳" / "詩注記.json").read_text(encoding="utf-8"))
    d["entities"] = json.loads((ROOT / "解説" / "人物地名用語一覧.json").read_text(encoding="utf-8"))
    d["cards"] = json.loads((ROOT / "解説" / "解説カード.json").read_text(encoding="utf-8"))
    d["page_css"] = (ROOT / "assets" / "page.css").read_text(encoding="utf-8")
    d["custom_css"] = (ROOT / "assets" / "custom.css").read_text(encoding="utf-8")
    return d


# ---------------------------------------------------------------------------
# 本文（左ペイン）
# ---------------------------------------------------------------------------
def build_toc(rows: list[dict]) -> str:
    chapters: list[dict] = []
    for i, row in enumerate(rows):
        if row["kind"] == "h2":
            chapters.append(
                {
                    "idx": i,
                    "line_id": row["line_id"],
                    "label": row["original"],
                    "subs": [],
                    "start": i,
                }
            )
        elif row["kind"] == "h3" and chapters:
            chapters[-1]["subs"].append((i, row["line_id"], row["original"]))
    for c in chapters:
        nxt = next((x["start"] for x in chapters if x["start"] > c["start"]), len(rows))
        c["end"] = nxt
        c["lines"] = nxt - c["start"]
        c["poems"] = sum(1 for r in rows[c["start"]:nxt] if r["kind"] == "poem" and r["poem_id"] != "")
        # 詩首数は詩グループ数で数える
        pids = []
        for r in rows[c["start"]:nxt]:
            if r["poem_id"] and r["poem_id"] not in pids:
                pids.append(r["poem_id"])
        c["poems"] = len(pids)
    total_subs = sum(len(c["subs"]) for c in chapters)
    parts = [
        f'<details class="toc-details" id="toc" open>',
        f"<summary>章目次（{len(chapters)}章・{total_subs}小見出し）</summary>",
        '<div class="toc-inner">',
        '<ol class="toc-chapters">',
    ]
    for c in chapters:
        parts.append("<li>")
        parts.append('<div class="toc-chapter-row">')
        parts.append(
            f'<a class="toc-chapter-link" href="#row-{c["idx"]}" data-jump-line="{c["line_id"]}">{esc(c["label"])}</a>'
        )
        parts.append(f'<span class="toc-count">{c["lines"]}行・詩{c["poems"]}首</span>')
        parts.append("</div>")
        if c["subs"]:
            parts.append('<ul class="toc-subs">')
            for idx, lid, label in c["subs"]:
                parts.append(
                    f'<li><a class="toc-sub-link" href="#row-{idx}" data-jump-line="{lid}">{esc(label)}</a></li>'
                )
            parts.append("</ul>")
        parts.append("</li>")
    parts.append("</ol>")
    parts.append("</div>")
    parts.append("</details>")
    return "\n".join(parts)


def build_note_blocks(rows: list[dict]) -> dict[int, tuple[str, int, int, str]]:
    """注ブロックの先頭行 index -> (最初のline_id, 最後のline_id, 行数, 表示ラベル)。"""
    blocks: list[tuple[int, int]] = []
    cur = None
    for i, r in enumerate(rows):
        if r["note_block"]:
            if cur is None:
                cur = [i, i]
            else:
                cur[1] = i
        else:
            if cur is not None:
                blocks.append((cur[0], cur[1]))
                cur = None
    if cur is not None:
        blocks.append((cur[0], cur[1]))
    out = {}
    for a, b in blocks:
        out[a] = (rows[a]["line_id"], rows[b]["line_id"], b - a + 1, "原注（割り注）")
    return out


def build_rows_html(rows: list[dict], poems_by_id: dict[str, dict]) -> str:
    note_blocks = build_note_blocks(rows)
    out: list[str] = []
    for i, row in enumerate(rows):
        kind = row["kind"]
        pid = row["poem_id"]
        prev_pid = rows[i - 1]["poem_id"] if i > 0 else ""
        next_pid = rows[i + 1]["poem_id"] if i + 1 < len(rows) else ""
        classes = ["t-row"]
        if kind == "h2":
            classes += ["is-heading", "is-section-title"]
        elif kind == "h3":
            classes += ["is-heading", "is-subheading"]
        elif kind == "poem":
            classes += ["is-poem"]
            if pid and pid != prev_pid:
                classes.append("is-poem-first")
            if pid and pid != next_pid:
                classes.append("is-poem-last")
        else:
            classes.append("is-prose")
            if row["note_block"]:
                classes.append("is-note-block")
        attrs = [
            f'id="row-{i}"',
            f'class="{" ".join(classes)}"',
            f'data-row-idx="{i}"',
            f'data-line-id="{row["line_id"]}"',
            f'data-kind="{kind}"',
            f'data-chapter="{esc(row["chapter"])}"',
        ]
        if row.get("subsection"):
            attrs.append(f'data-subsection="{esc(row["subsection"])}"')
        if pid:
            attrs.append(f'data-poem-id="{pid}"')
        if row["note_block"]:
            attrs.append('data-note-block="1"')

        # 注ブロック先頭のバッジ
        badge_html = ""
        if i in note_blocks and kind != "poem":
            first, last, n, label = note_blocks[i]
            rng = first if first == last else f"{first}–{last}"
            badge_html = (
                f'<div class="note-badge" title="原文の割り注（長い注）の訳文">'
                f"{label} {rng}（{n}行）</div>"
            )

        trans_html = wrap_translation_parens(row)
        orig_html = wrap_original_notes(row["original"])

        # 詩の先頭行にメタ情報を差し込む
        meta_html = ""
        if kind == "poem" and pid and pid != prev_pid:
            p = poems_by_id[pid]
            meta_html = (
                f'<div class="poem-meta" data-poem-meta="{pid}">'
                f'<span class="poem-meta-badge">詩 {pid}</span>'
                f'<span>{esc(p["form"])}</span>'
                f'<span class="poem-meta-sep">｜</span>'
                f'<span class="poem-author">{esc(p["author"])}</span>'
                f'<span class="poem-meta-sep">→</span>'
                f'<span>{esc(p["target"])}</span>'
                f'<button type="button" class="poem-note-btn" data-poem-id="{pid}">詩注記を見る</button>'
                f"</div>"
            )

        out.append(
            f'<div {" ".join(attrs)}>'
            + meta_html
            + badge_html
            + f'<p class="translation-line" tabindex="0">{trans_html}</p>'
            + '<div class="original-inline"><span class="orig-label">原文</span>'
            + f'<span class="orig-text">{orig_html}</span></div>'
            + "</div>"
        )
    return "\n".join(out)


def build_select_options(rows: list[dict]) -> str:
    opts = ['<option value="">章・小見出しへ移動…</option>']
    for i, r in enumerate(rows):
        if r["kind"] == "h2":
            opts.append(f'<option value="{i}">{r["line_id"]}　{esc(r["original"])}</option>')
        elif r["kind"] == "h3":
            opts.append(f'<option value="{i}">　{r["line_id"]}　{esc(r["original"])}</option>')
    return "\n".join(opts)


# ---------------------------------------------------------------------------
# 解説（右ペイン）
# ---------------------------------------------------------------------------
def render_entity_grid(items: list[dict]) -> str:
    parts = ['<div class="entity-grid">']
    for it in items:
        name = esc(it["name"])
        reading = f'<span class="entity-reading">{esc(it["reading"])}</span>' if it.get("reading") else ""
        meta = esc(it.get("location", ""))
        desc = esc(it["description"])
        refs = compress_refs(it["refs"])
        ref_btns = "".join(
            f'<button type="button" class="line-ref" data-jump-line="{first}" title="{esc(label)} の行へ">{esc(label)}</button>'
            for first, label in refs
        )
        parts.append(
            f'<article class="entity-card" data-entity-cat="{esc(it["category"])}" data-entity-name="{esc(it["name"])}">'
            f'<div class="entity-head"><span class="entity-name">{name}{reading}</span></div>'
            f'<div class="entity-meta">{meta}</div>'
            f'<p class="entity-desc">{desc}</p>'
            f'<div class="entity-refs"><span>参照</span>{ref_btns}</div>'
            f"</article>"
        )
    parts.append("</div>")
    return "\n".join(parts)


def render_poem_list(poems: list[dict]) -> str:
    parts = ['<div class="poem-note-list">']
    for p in poems:
        pid = p["poem_id"]
        parts.append(
            f'<div class="poem-note-item" data-poem-item="{pid}">'
            f'<span class="pn-id">{pid}</span>'
            f'<span class="pn-form">{esc(p["form"])}</span>'
            f'<button type="button" class="poem-note-btn" data-poem-id="{pid}">注記を見る</button>'
            f'<button type="button" class="line-ref pn-jump" data-jump-line="{p["first_line_id"]}">{p["first_line_id"]} 本文へ</button>'
            f'<span class="pn-relation"><strong>{esc(p["author"])}</strong> → {esc(p["target"])}</span>'
            f"</div>"
        )
    parts.append("</div>")
    return "\n".join(parts)


def refs_range(entities: list[dict]) -> tuple[int, int] | None:
    nums = [int(x[1:]) for e in entities for x in e["refs"]]
    if not nums:
        return None
    return min(nums) - 1, max(nums) - 1


def render_cards(data: dict) -> tuple[str, list[dict]]:
    cards_data = data["cards"]["cards"]
    cat_meta = {c["key"]: c for c in data["cards"]["categories"]}
    entities = data["entities"]["items"]
    poems = data["poems"]["poems"]
    by_cat: dict[str, list[dict]] = {}
    for e in entities:
        by_cat.setdefault(e["category"], []).append(e)

    card_meta_out = []
    parts: list[str] = []
    for c in cards_data:
        cat = c["category"]
        css = cat_meta[cat]["css"]
        body_parts: list[str] = []
        range_str = ""
        range_lids = c.get("row_range")
        if range_lids:
            a, b = line_to_idx(range_lids[0]), line_to_idx(range_lids[1])
            range_str = f"{a}-{b}"
        extra_attrs = ""
        if c.get("anchor"):
            extra_attrs += f' id="{esc(c["anchor"])}"'
        if range_str:
            extra_attrs += f' data-row-range="{range_str}"'

        if c.get("entity_category"):
            ecat = c["entity_category"]
            items = by_cat.get(ecat, [])
            if c.get("intro_html"):
                body_parts.append(c["intro_html"])
            body_parts.append(f'<p class="entity-count-line">収録：<strong>{len(items)}項目</strong>（区分「{esc(ecat)}」）</p>')
            body_parts.append(
                '<p class="entity-evidence"><span class="ev-badge ev-source">原文根拠</span> '
                "各項目の説明は「参照」の行（『北里志』本文）に基づく。同定・読み方に推定を含む場合は、"
                "説明文中で「と見られる」「か」などと明記している。</p>"
            )
            body_parts.append(render_entity_grid(items))
            rng = refs_range(items)
            if rng and not range_str:
                extra_attrs += f' data-row-range="{rng[0]}-{rng[1]}"'
        else:
            if c.get("intro_html"):
                body_parts.append(c["intro_html"])
            if c.get("body_html"):
                body_parts.append(c["body_html"])
            if c.get("poem_list"):
                body_parts.append(render_poem_list(poems))

        foot_html = ""
        if c.get("foot"):
            btns = "".join(
                f'<button type="button" class="jump-text-btn" data-jump-line="{esc(f["line"])}">{esc(f["label"])} ↗</button>'
                for f in c["foot"]
            )
            foot_html = f'<div class="comm-card-foot">{btns}</div>'

        parts.append(
            f'<section class="comm-card" data-cat="{cat}" data-card-id="{esc(c["id"])}"{extra_attrs}>'
            f'<div class="comm-card-head"><span class="comm-cat-badge {css}">{esc(c["badge"])}</span>'
            f'<h3 class="comm-card-title">{esc(c["title"])}</h3></div>'
            f'<div class="comm-card-body">{"".join(body_parts)}</div>'
            f"{foot_html}</section>"
        )
        card_meta_out.append(
            {
                "id": c["id"],
                "category": cat,
                "title": c["title"],
                "range": extra_attrs.split('data-row-range="')[1].split('"')[0] if 'data-row-range="' in extra_attrs else "",
            }
        )
    return "\n".join(parts), card_meta_out


# ---------------------------------------------------------------------------
# JavaScript
# ---------------------------------------------------------------------------
MAIN_JS = r"""
(function() {
  function init() {
    var body = document.body;

    // ---- 公開配置とローカル（和訳/ 配下）で相対リンクを補正 ----
    function setHref(id, href) {
      var el = document.getElementById(id);
      if (el) el.setAttribute('href', href);
    }
    try {
      if (decodeURIComponent(window.location.pathname).indexOf('/和訳/') !== -1) {
        setHref('portal-back-link', '../../史書.html');
        setHref('portal-link-card', '../../史書.html');
        setHref('gis-link', '../../長安志/map/index.html');
        setHref('gis-link-card', '../../長安志/map/index.html');
        setHref('gis-link-card2', '../../長安志/map/index.html');
        setHref('gis-link-bottom', '../../長安志/map/index.html');
        setHref('changanzhi-link', '../../長安志/和訳/巻8.html');
      }
    } catch (e) {}

    // ---- 行クリックで原文表示 ----
    var rows = Array.prototype.slice.call(document.querySelectorAll('.t-row'));
    rows.forEach(function(row) {
      var p = row.querySelector('.translation-line');
      var box = row.querySelector('.original-inline');
      if (!p || !box) return;
      p.addEventListener('click', function(e) {
        if (e.target && e.target.closest && e.target.closest('a, button')) return;
        var open = box.classList.contains('is-open');
        document.querySelectorAll('.original-inline.is-open').forEach(function(x) { x.classList.remove('is-open'); });
        document.querySelectorAll('.translation-line.is-active').forEach(function(x) { x.classList.remove('is-active'); });
        if (!open) {
          box.classList.add('is-open');
          p.classList.add('is-active');
        }
      });
      p.addEventListener('keydown', function(e) {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          p.click();
        }
      });
    });

    // ---- 文字サイズ ----
    var range = document.getElementById('novel-font-range');
    var minus = document.getElementById('novel-font-minus');
    var plus = document.getElementById('novel-font-plus');
    if (range && minus && plus) {
      var FONT_KEY = 'novelHtmlFontPct';
      var MIN = 80, MAX = 140, STEP = 5;
      var applyFont = function(pct) {
        pct = Math.round(pct / STEP) * STEP;
        if (pct < MIN) pct = MIN;
        if (pct > MAX) pct = MAX;
        range.value = String(pct);
        document.documentElement.style.fontSize = pct + '%';
        try { localStorage.setItem(FONT_KEY, String(pct)); } catch (e) {}
      };
      var savedFont = parseInt(localStorage.getItem(FONT_KEY), 10);
      applyFont((!isNaN(savedFont) && savedFont >= MIN && savedFont <= MAX) ? savedFont : 100);
      range.addEventListener('input', function() { applyFont(parseInt(range.value, 10)); });
      minus.addEventListener('click', function() { applyFont(parseInt(range.value, 10) - STEP); });
      plus.addEventListener('click', function() { applyFont(parseInt(range.value, 10) + STEP); });
    }

    // ---- 表示モード（左右分割・本文のみ・解説のみ） ----
    var modeBtns = document.querySelectorAll('[data-mode]');
    var paneLeft = document.getElementById('pane-left');
    var paneRight = document.getElementById('pane-right');
    var paneLeftBody = paneLeft ? paneLeft.querySelector('.pane-body') : null;
    var paneRightBody = paneRight ? paneRight.querySelector('.pane-body') : null;
    var resizer = document.getElementById('split-resizer');
    var workspace = document.querySelector('.split-workspace');
    var syncBtn = document.getElementById('btn-sync-toggle');
    var jumpSelect = document.getElementById('year-jump-select');
    var MODE_KEY = 'beilizhiViewMode';
    var currentMode = 'split';
    var syncEnabled = true;

    function setViewMode(mode) {
      if (mode !== 'left' && mode !== 'split' && mode !== 'right') mode = 'split';
      currentMode = mode;
      body.classList.remove('mode-left', 'mode-split', 'mode-right');
      body.classList.add('mode-' + mode);
      modeBtns.forEach(function(btn) {
        var m = btn.getAttribute('data-mode');
        var active = (m === mode);
        btn.classList.toggle('is-active', active);
        btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      try { localStorage.setItem(MODE_KEY, mode); } catch (e) {}
    }
    modeBtns.forEach(function(btn) {
      btn.addEventListener('click', function() { setViewMode(btn.getAttribute('data-mode')); });
    });
    document.querySelectorAll('[data-set-mode]').forEach(function(btn) {
      btn.addEventListener('click', function() { setViewMode(btn.getAttribute('data-set-mode')); });
    });
    try {
      var savedMode = localStorage.getItem(MODE_KEY);
      setViewMode((savedMode === 'left' || savedMode === 'split' || savedMode === 'right') ? savedMode : 'split');
    } catch (e) { setViewMode('split'); }

    if (resizer && paneLeft && workspace) {
      var dragging = false;
      resizer.addEventListener('mousedown', function(e) {
        if (currentMode !== 'split') return;
        dragging = true;
        resizer.classList.add('is-dragging');
        e.preventDefault();
      });
      document.addEventListener('mousemove', function(e) {
        if (!dragging) return;
        var rect = workspace.getBoundingClientRect();
        if (rect.width <= 0) return;
        var pct = ((e.clientX - rect.left) / rect.width) * 100;
        if (pct < 25) pct = 25;
        if (pct > 75) pct = 75;
        paneLeft.style.flex = '0 0 ' + pct.toFixed(2) + '%';
      });
      document.addEventListener('mouseup', function() {
        if (!dragging) return;
        dragging = false;
        resizer.classList.remove('is-dragging');
      });
      resizer.addEventListener('dblclick', function() {
        paneLeft.style.flex = '0 0 50%';
      });
    }

    if (syncBtn) {
      syncBtn.addEventListener('click', function() {
        syncEnabled = !syncEnabled;
        syncBtn.classList.toggle('is-on', syncEnabled);
        syncBtn.setAttribute('aria-pressed', syncEnabled ? 'true' : 'false');
        syncBtn.textContent = syncEnabled ? '追従ON' : '追従OFF';
      });
    }

    // ---- 解説カテゴリの絞り込み ----
    var filterBtns = Array.prototype.slice.call(document.querySelectorAll('.comm-filter-btn'));
    var cards = Array.prototype.slice.call(document.querySelectorAll('.comm-card'));
    var countEl = document.getElementById('comm-filter-count');
    var totalCards = cards.length;
    var activeFilter = 'all';
    var catCounts = {};
    cards.forEach(function(c) {
      var cat = c.getAttribute('data-cat') || 'other';
      catCounts[cat] = (catCounts[cat] || 0) + 1;
    });
    filterBtns.forEach(function(btn) {
      var f = btn.getAttribute('data-filter');
      var baseLabel = btn.getAttribute('data-label') || btn.textContent;
      btn.setAttribute('data-label', baseLabel);
      var n = (f === 'all') ? totalCards : (catCounts[f] || 0);
      btn.textContent = baseLabel + ' (' + n + ')';
    });
    function applyFilter(cat) {
      activeFilter = cat;
      var visible = 0;
      cards.forEach(function(card) {
        var match = (cat === 'all') || (card.getAttribute('data-cat') === cat);
        card.classList.toggle('is-hidden', !match);
        if (match) visible += 1;
      });
      filterBtns.forEach(function(btn) {
        btn.classList.toggle('is-active', btn.getAttribute('data-filter') === cat);
      });
      if (countEl) {
        var suffix = (activeFilter === 'all') ? '' : '（' + (catCounts[cat] || 0) + '件を表示）';
        countEl.textContent = '表示: ' + visible + ' / 全 ' + totalCards + ' 枚' + suffix;
      }
    }
    filterBtns.forEach(function(btn) {
      btn.addEventListener('click', function() {
        applyFilter(btn.getAttribute('data-filter') || 'all');
      });
    });
    applyFilter('all');

    // ---- 行・解説へのジャンプ ----
    function lineToIdx(lid) {
      if (!lid || lid.charAt(0) !== 'L') return NaN;
      return parseInt(lid.slice(1), 10) - 1;
    }
    function jumpToRow(idxStr) {
      if (idxStr === null || idxStr === undefined || idxStr === '') return;
      var idx = parseInt(idxStr, 10);
      if (isNaN(idx) || idx < 0) return;
      if (currentMode === 'right') setViewMode('split');
      var target = document.getElementById('row-' + idx) ||
                   document.querySelector('.t-row[data-row-idx="' + idx + '"]');
      if (!target) return;
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
      document.querySelectorAll('.t-row.is-jump-highlight').forEach(function(el) {
        el.classList.remove('is-jump-highlight');
      });
      void target.offsetWidth;
      target.classList.add('is-jump-highlight');
      setTimeout(function() { target.classList.remove('is-jump-highlight'); }, 2200);
      try { history.replaceState(null, '', '#row-' + idx); } catch (e) {}
    }
    document.addEventListener('click', function(e) {
      var lineBtn = e.target && e.target.closest ? e.target.closest('[data-jump-line]') : null;
      if (lineBtn) {
        e.preventDefault();
        if (overlay && overlay.classList.contains('is-visible')) closePoem();
        jumpToRow(String(lineToIdx(lineBtn.getAttribute('data-jump-line'))));
        return;
      }
      var jumpBtn = e.target && e.target.closest ? e.target.closest('[data-jump-row]') : null;
      if (jumpBtn) {
        e.preventDefault();
        jumpToRow(jumpBtn.getAttribute('data-jump-row'));
      }
    });
    if (jumpSelect) {
      jumpSelect.addEventListener('change', function() {
        var v = jumpSelect.value;
        if (v !== '') {
          jumpToRow(v);
          jumpSelect.selectedIndex = 0;
        }
      });
    }

    // 本文行クリック → 右の解説カードへ追従
    if (paneLeftBody) {
      paneLeftBody.addEventListener('click', function(e) {
        if (!syncEnabled || currentMode !== 'split') return;
        var rowEl = e.target && e.target.closest ? e.target.closest('.t-row') : null;
        if (!rowEl) return;
        var idx = parseInt(rowEl.getAttribute('data-row-idx'), 10);
        if (isNaN(idx)) return;
        var matched = null;
        for (var i = 0; i < cards.length; i++) {
          var rng = cards[i].getAttribute('data-row-range');
          if (!rng) continue;
          var parts = rng.split('-');
          if (parts.length !== 2) continue;
          var s = parseInt(parts[0], 10), en = parseInt(parts[1], 10);
          if (!isNaN(s) && !isNaN(en) && idx >= s && idx <= en) { matched = cards[i]; break; }
        }
        if (matched) {
          if (matched.classList.contains('is-hidden') && activeFilter !== 'all') applyFilter('all');
          cards.forEach(function(c) { c.classList.remove('is-synced'); });
          matched.classList.add('is-synced');
          if (paneRightBody) matched.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        }
      });
    }

    // ---- 詩注記モーダル ----
    var poems = [];
    try {
      var pdata = document.getElementById('poem-notes-data');
      poems = JSON.parse(pdata ? pdata.textContent : '[]');
    } catch (e) { poems = []; }
    var poemsById = {};
    poems.forEach(function(p) { poemsById[p.poem_id] = p; });
    var overlay = document.getElementById('poem-modal');
    var modalTitle = document.getElementById('poem-modal-title');
    var modalBody = document.getElementById('poem-modal-body');
    var modalClose = document.getElementById('poem-modal-close');
    var lastFocus = null;

    function makeEl(tag, cls, text) {
      var el = document.createElement(tag);
      if (cls) el.className = cls;
      if (text !== undefined && text !== null) el.textContent = text;
      return el;
    }
    function openPoem(pid) {
      var p = poemsById[pid];
      if (!p || !overlay) return;
      lastFocus = document.activeElement;
      modalTitle.textContent = '詩注記 ' + p.poem_id + '（' + p.chapter + (p.subsection ? '／' + p.subsection : '') + '）';
      modalBody.textContent = '';
      modalBody.appendChild(makeEl('div', 'poem-modal-original', p.text));
      var dl = document.createElement('dl');
      [['形式', p.form], ['作者', p.author], ['相手・対象', p.target], ['場面', p.occasion],
       ['押韻', p.rhyme], ['対句', p.parallelism], ['注記', p.note]].forEach(function(pair) {
        dl.appendChild(makeEl('dt', '', pair[0]));
        dl.appendChild(makeEl('dd', '', pair[1]));
      });
      modalBody.appendChild(dl);
      var actions = makeEl('div', 'poem-modal-actions');
      var jump = makeEl('button', 'jump-text-btn', p.first_line_id + ' の本文へ ↗');
      jump.type = 'button';
      jump.setAttribute('data-jump-line', p.first_line_id);
      var close = makeEl('button', 'jump-text-btn', '閉じる');
      close.type = 'button';
      close.addEventListener('click', closePoem);
      actions.appendChild(jump);
      actions.appendChild(close);
      modalBody.appendChild(actions);
      overlay.classList.add('is-visible');
      overlay.removeAttribute('hidden');
      if (modalClose) modalClose.focus();
    }
    function closePoem() {
      if (!overlay) return;
      overlay.classList.remove('is-visible');
      overlay.setAttribute('hidden', '');
      if (lastFocus && lastFocus.focus) {
        try { lastFocus.focus(); } catch (e) {}
      }
    }
    document.addEventListener('click', function(e) {
      var btn = e.target && e.target.closest ? e.target.closest('.poem-note-btn') : null;
      if (btn) {
        e.preventDefault();
        openPoem(btn.getAttribute('data-poem-id'));
        return;
      }
      if (overlay && e.target === overlay) closePoem();
    });
    if (modalClose) modalClose.addEventListener('click', closePoem);
    document.addEventListener('keydown', function(e) {
      if (e.key === 'Escape' && overlay && overlay.classList.contains('is-visible')) closePoem();
    });
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
"""

DUAL_LINK_JS = r"""
(function() {
  try {
    if (decodeURIComponent(window.location.pathname).indexOf('/和訳/') !== -1) {
      var map = {
        'portal-back-link': '../../史書.html',
        'portal-link-card': '../../史書.html',
        'gis-link': '../../長安志/map/index.html',
        'gis-link-card': '../../長安志/map/index.html',
        'gis-link-card2': '../../長安志/map/index.html',
        'gis-link-bottom': '../../長安志/map/index.html',
        'changanzhi-link': '../../長安志/和訳/巻8.html'
      };
      Object.keys(map).forEach(function(id) {
        var el = document.getElementById(id);
        if (el) el.setAttribute('href', map[id]);
      });
    }
  } catch (e) {}
})();
"""


# ---------------------------------------------------------------------------
# ページ全体
# ---------------------------------------------------------------------------
def build_html(data: dict) -> str:
    rows = data["tr"]["rows"]
    assert len(rows) == 584, len(rows)
    poems = data["poems"]["poems"]
    poems_by_id = {p["poem_id"]: p for p in poems}
    entities = data["entities"]["items"]
    cards_doc = data["cards"]
    total_cards = len(cards_doc["cards"])
    total_entities = len(entities)
    poem_count = len(poems)
    line_count = len(rows)
    pstats = paren_stats(rows)

    toc_html = build_toc(rows)
    rows_html = build_rows_html(rows, poems_by_id)
    select_opts = build_select_options(rows)
    cards_html, card_meta = render_cards(data)

    filter_btns = ['<button type="button" class="comm-filter-btn is-active" data-filter="all">すべて</button>']
    for c in cards_doc["categories"]:
        if c["key"] == "all":
            continue
        filter_btns.append(
            f'<button type="button" class="comm-filter-btn" data-filter="{c["key"]}">{c["label"]}</button>'
        )
    filter_html = "\n".join(filter_btns)

    banner = cards_doc["banner"]
    banner_html = (
        '<div class="comm-intro-banner">'
        f'<div class="comm-intro-banner-badge">{esc(banner["badge"])}</div>'
        f'<h2 class="comm-intro-banner-title">{esc(banner["title"])}</h2>'
        f'<p class="comm-intro-banner-desc">{esc(banner["desc"])}</p>'
        '<div class="banner-legend">'
        '<span class="legend-item"><span class="ev-badge ev-source">原文根拠</span>『北里志』本文に明記</span>'
        '<span class="legend-item"><span class="ev-badge ev-other">他史料</span>『長安志』など外部史料・書誌情報</span>'
        '<span class="legend-item"><span class="ev-badge ev-infer">推定</span>本文から直接確定しない推定・通説</span>'
        '<span class="legend-item"><span class="ev-badge ev-note">未詳・校注</span>句読・異同・同定が未確定</span>'
        '</div>'
        '</div>'
    )

    poem_json = json.dumps(poems, ensure_ascii=False, separators=(",", ":"))
    poem_json = poem_json.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

    title = "北里志 和訳・解説（唐・孫棨／884年序）"
    desc = (
        "唐・孫棨『北里志』（884年序）の現代日本語訳と解説。平康坊北里の三曲に住む妓女・假母・客の記録を"
        f"原文1行＝和訳1行で示し、原文{line_count}行・詩{poem_count}首・人物地名用語{total_entities}項目を収録。"
    )

    css = data["page_css"] + "\n/* === 北里志 追加スタイル === */\n" + data["custom_css"]
    # style 要素内に </style> が現れないことを確認
    assert "</style" not in css.lower()

    head = f"""<!DOCTYPE html>
<html lang="ja">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(title)}</title>
    <meta name="description" content="{esc(desc)}">
    <meta name="license" content="CC BY-SA 4.0（出典: Wikisource『北里志』）">
    <link rel="canonical" href="{CANONICAL}">
    <meta property="og:type" content="article">
    <meta property="og:title" content="{esc(title)}">
    <meta property="og:description" content="{esc(desc)}">
    <meta property="og:url" content="{CANONICAL}">
    <meta property="og:image" content="{OGP_IMAGE}">
    <meta property="og:image:width" content="1200">
    <meta property="og:image:height" content="630">
    <meta property="og:site_name" content="史書 和訳・解説">
    <meta property="og:locale" content="ja_JP">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="{esc(title)}">
    <meta name="twitter:description" content="{esc(desc)}">
    <meta name="twitter:image" content="{OGP_IMAGE}">
    <style>
{css}
    </style>
</head>
<body class="has-commentary mode-split">
<noscript>
    <style>
        .original-inline {{ display: block !important; }}
        .comm-filter-bar {{ display: none; }}
        .poem-note-btn {{ display: none; }}
    </style>
    <div class="noscript-banner">JavaScriptを無効にしています。和訳本文・原文・解説はすべてHTMLに含まれており読めます。原文は各行の下に常時表示しています。行クリックでの開閉・文字サイズ調整・詩注記のポップアップはご利用いただけません。</div>
</noscript>
    <header class="app-header">
        <div class="header-main">
            <div class="header-title-block">
                <div class="header-kicker">唐・孫棨『北里志』 和訳・解説</div>
                <div class="header-title-row">
                    <h1 class="header-book-title">北里志 和訳・解説</h1>
                    <span class="header-period-badge">唐（884年序）平康坊北里の記録</span>
                </div>
            </div>
            <div class="view-mode-group" role="group" aria-label="表示レイアウト切替">
                <button type="button" id="btn-mode-left" class="view-mode-btn" data-mode="left" aria-pressed="false" title="左ページ（本文）だけを表示">
                    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x="2" y="2.5" width="12" height="11" rx="1.5"/><line x1="4.5" y1="6" x2="11.5" y2="6"/><line x1="4.5" y1="8.5" x2="11.5" y2="8.5"/><line x1="4.5" y1="11" x2="9" y2="11"/></svg>
                    <span>本文のみ</span>
                </button>
                <button type="button" id="btn-mode-split" class="view-mode-btn is-active" data-mode="split" aria-pressed="true" title="左右分割（本文と解説を並べて表示）">
                    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x="1.5" y="2.5" width="13" height="11" rx="1.5"/><line x1="8" y1="2.5" x2="8" y2="13.5"/><line x1="3.5" y1="6" x2="6" y2="6"/><line x1="3.5" y1="8.5" x2="6" y2="8.5"/><line x1="10" y1="6" x2="12.5" y2="6"/><line x1="10" y1="8.5" x2="12.5" y2="8.5"/></svg>
                    <span>左右分割</span>
                </button>
                <button type="button" id="btn-mode-right" class="view-mode-btn" data-mode="right" aria-pressed="false" title="右ページ（解説ページ）だけを表示">
                    <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><rect x="2" y="2.5" width="12" height="11" rx="1.5"/><circle cx="5.2" cy="6" r="1" fill="currentColor" stroke="none"/><line x1="7.5" y1="6" x2="12" y2="6"/><circle cx="5.2" cy="9" r="1" fill="currentColor" stroke="none"/><line x1="7.5" y1="9" x2="12" y2="9"/><line x1="4.5" y1="11.5" x2="11" y2="11.5"/></svg>
                    <span>解説のみ</span>
                </button>
            </div>
        </div>
        <div class="header-sub">
            <div class="breadcrumb"><a id="portal-back-link" href="{PORTAL}">← 史書ポータルへ戻る</a> ｜ <a href="#toc">章目次</a> ｜ <a id="gis-link" href="{GIS}" target="_blank" rel="noopener">唐長安ミクロGIS（平康坊）↗</a> ｜ <a href="#license">出典・ライセンス</a></div>
            <div aria-label="文字サイズ" class="header-font-tools" role="toolbar">
                <span class="font-toolbar-label">文字サイズ</span>
                <button aria-label="文字を小さく" id="novel-font-minus" type="button">A−</button>
                <input aria-label="文字サイズのスライダー" id="novel-font-range" max="140" min="80" step="5" type="range" value="100"/>
                <button aria-label="文字を大きく" id="novel-font-plus" type="button">A＋</button>
            </div>
        </div>
    </header>
    <main class="split-workspace">
        <section id="pane-left" class="split-pane pane-left" aria-label="本文（和訳）">
            <div class="pane-header">
                <span class="pane-title">本文（和訳・行クリックで原文表示）</span>
                <div class="pane-controls">
                    <select id="year-jump-select" class="pane-select" aria-label="章・小見出しへ移動">
{select_opts}
                    </select>
                    <button type="button" class="pane-mini-btn only-in-split" data-set-mode="left" title="本文だけを大きく表示">本文のみ</button>
                    <button type="button" class="pane-mini-btn only-in-single" data-set-mode="split" title="左右分割に戻す">左右分割に戻す</button>
                </div>
            </div>
            <div class="pane-body">
                <div class="container-inner">
                    <div class="work-header">
                        <p class="work-kicker">唐・孫棨 撰／中和4年（884）序／全1巻</p>
                        <h1>北里志</h1>
                        <h2 class="chapter-title">平康坊北里の記録——原文1行＝和訳1行（全{line_count}行・詩{poem_count}首）</h2>
                        {toc_html}
                        <div class="display-legend">
                            <div class="legend-row">
                                <span class="legend-item"><span class="orig-note">茶色の括弧</span>＝原文の割り注に対応する訳文</span>
                                <span class="legend-item"><span class="tr-gloss">青色の括弧</span>＝訳者による補足</span>
                                <span class="legend-item"><span class="note-badge" style="margin:0">原注</span>＝長い割り注のまとまり</span>
                            </div>
                            <div>行をクリックすると原文が開きます。詩は詩として表示し、作者・贈答相手・形式と「詩注記を見る」を添えています。</div>
                        </div>
                    </div>
{rows_html}
                    <div class="nav-bottom"><a href="#toc">↑ 章目次へ</a><a id="gis-link-bottom" href="{GIS}" target="_blank" rel="noopener">唐長安ミクロGISへ ↗</a><a href="#license">出典・ライセンス</a></div>
                    <div class="footer">※ 本資料はAIによる翻訳を含みます。正確な内容については原文をご参照ください。<br>
出典：Wikisource『北里志』（CC BY-SA 4.0）／底本（版本）は未確定です。詳細は右の解説「<a href="#license">出典・ライセンス・底本</a>」をご覧ください。</div>
                </div>
            </div>
        </section>
        <div id="split-resizer" class="split-resizer" role="separator" aria-orientation="vertical" aria-label="左右パネルの幅を調整" title="ドラッグで幅を調整（ダブルクリックで50:50に戻す）"></div>
        <section id="pane-right" class="split-pane pane-right" aria-label="初学者向け解説">
            <div class="pane-header">
                <span class="pane-title">解説（概要・地理・制度・人物・用語・詩・出典）</span>
                <div class="pane-controls">
                    <button type="button" id="btn-sync-toggle" class="pane-mini-btn is-on" aria-pressed="true" title="本文の行をクリックしたときに該当する解説へ自動スクロール">追従ON</button>
                    <button type="button" class="pane-mini-btn only-in-split" data-set-mode="right" title="解説だけを大きく表示">解説のみ</button>
                    <button type="button" class="pane-mini-btn only-in-single" data-set-mode="split" title="左右分割に戻す">左右分割に戻す</button>
                    <button type="button" class="pane-mini-btn" data-set-mode="left" title="本文のみ表示に戻す">× 本文のみに戻す</button>
                </div>
            </div>
            <div class="comm-filter-bar" role="region" aria-label="解説カテゴリ絞り込み">
                <div class="comm-filter-pills">
{filter_html}
                </div>
                <div id="comm-filter-count" class="comm-filter-count">表示: {total_cards} / 全 {total_cards} 枚</div>
            </div>
            <div class="pane-body">
                <div class="commentary-inner">
{banner_html}
{cards_html}
                </div>
            </div>
        </section>
    </main>
    <div class="poem-modal-overlay" id="poem-modal" role="dialog" aria-modal="true" aria-labelledby="poem-modal-title" hidden>
        <div class="poem-modal">
            <div class="poem-modal-head">
                <h3 class="poem-modal-title" id="poem-modal-title">詩注記</h3>
                <button type="button" class="poem-modal-close" id="poem-modal-close" aria-label="閉じる">×</button>
            </div>
            <div class="poem-modal-body" id="poem-modal-body"></div>
        </div>
    </div>
    <script type="application/json" id="poem-notes-data">{poem_json}</script>
    <script>
{MAIN_JS}
    </script>
    <script>
{DUAL_LINK_JS}
    </script>
</body>
</html>
"""
    return head


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    data = load_data()
    html_text = build_html(data)
    OUT.write_text(html_text, encoding="utf-8", newline="\n")
    rows = data["tr"]["rows"]
    ps = paren_stats(rows)
    print(f"生成: {OUT}（{len(html_text):,} 文字）")
    print(f"行: {len(rows)} / 詩: {len(data['poems']['poems'])} / 解説カード: {len(data['cards']['cards'])} / 人物地名用語: {len(data['entities']['items'])}")
    print(f"括弧: 原文の割り注 {ps['orig_note_spans']} グループ（原文表示）、訳文の割り注対応 {ps['trans_note_spans']} グループ、訳者補足 {ps['trans_gloss_spans']} グループ")
    print("HTML内 span 件数:", "orig-note", count_span_attrs(html_text, "orig-note"), "/ tr-gloss", count_span_attrs(html_text, "tr-gloss"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
