# -*- coding: utf-8 -*-
"""
T2-4: 北里志 和訳・解説ページの総合検証スクリプト。

検証項目:
  1. Phase 1 の検証（scripts/validate_phase1.py を再利用）:
     行分割584行・原文照合・和訳584行・詩35首・人物地名用語136項目。
  2. 生成物の整合:
     和訳/index.html が現在の入力データから scripts/build_page.py で再生成した内容と一致すること。
  3. 表示454件の照合:
     index.html の t-row 584行が原文・和訳と1対1に一致し、括弧の種別
     （原文の割り注 .orig-note／訳者補足 .tr-gloss、L362 の例外）が正しいこと。
  4. 確定値・表示件数:
     584行・詩35首・人物地名用語136項目・解説カード26枚・章別行数/詩数・TOC 4章19小見出し。
  5. 解説カード:
     カード26枚の ID 一意・カテゴリ・行参照の実在・根拠/推定バッジ・人物地名用語136項目の重複なし表示。
  6. T2-3 メタ情報:
     title/description/canonical/OGP/Twitter/license meta、OGP画像1200x630、noscript、出典・底本未確定、
     GIS・ポータル・『長安志』へのリンク、単一HTML（外部CSS/JS/画像読み込みなし）。
  7. 旧数値なし:
     公開ページ・解説カード・README に旧件数（人物132〜135・行数583/585・詩数34/36など）が残らないこと。
  8. 公開範囲:
     公開HTMLの href/src が公開許可先のみ。FTP ホワイトリストが index.html と assets/ogp.png のみで、
     宛先が /public_html/hobby/史書/北里志、認証情報の直書きがないこと。TASKS.md の T2 未チェック。

使い方: python scripts/validate.py
"""
from __future__ import annotations

import contextlib
import html as html_mod
import importlib.util
import io
import json
import re
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

errors: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        errors.append(msg)


def strip_tags(s: str) -> str:
    return html_mod.unescape(re.sub(r"<[^>]+>", "", s))


def load_json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")

    # ------------------------------------------------------------------
    # 1. Phase 1 検証を再利用
    # ------------------------------------------------------------------
    import validate_phase1

    class _StdoutBuffer(io.StringIO):
        def reconfigure(self, **kwargs):  # validate_phase1 が呼ぶ stdout.reconfigure を無害化
            return None

    buf = _StdoutBuffer()
    with contextlib.redirect_stdout(buf):
        validate_phase1.main()
    errors.extend(f"[Phase1] {e}" for e in validate_phase1.errors)

    split = load_json("原文/行対応表.json")
    tr = load_json("和訳/北里志_和訳.json")
    pn = load_json("和訳/詩注記.json")
    en = load_json("解説/人物地名用語一覧.json")
    cards_doc = load_json("解説/解説カード.json")
    entities = en["items"]
    poems = pn["poems"]
    rows = tr["rows"]
    all_ids = {r["line_id"] for r in rows}
    id_list = [r["line_id"] for r in rows]

    # ------------------------------------------------------------------
    # 2. 生成物の存在と再生成一致
    # ------------------------------------------------------------------
    for rel in ("和訳/index.html", "解説/解説カード.json", "assets/ogp.png", "assets/page.css", "assets/custom.css", "LICENSE"):
        check((ROOT / rel).is_file(), f"ファイルが存在しない: {rel}")

    import build_page

    data = build_page.load_data()
    expected_html = build_page.build_html(data)
    html_text = (ROOT / "和訳" / "index.html").read_text(encoding="utf-8")
    check(expected_html == html_text, "和訳/index.html が現在の入力データからの再生成結果と一致しない（scripts/build_page.py を再実行）")

    # ------------------------------------------------------------------
    # 3. 行（row）の照合
    # ------------------------------------------------------------------
    markers = list(re.finditer(r'<div id="row-(\d+)" class="t-row', html_text))
    check(len(markers) == 584, f"HTML の t-row が584行ではない: {len(markers)}")
    nav_pos = html_text.find('<div class="nav-bottom">')
    chunks: list[str] = []
    for i, m in enumerate(markers):
        end = markers[i + 1].start() if i + 1 < len(markers) else nav_pos
        chunks.append(html_text[m.start():end])

    check(len(chunks) == len(rows), "row チャンク数が和訳行数と一致しない")
    tr_note_total = 0
    tr_gloss_total = 0
    orig_note_total = 0
    for i, (chunk, row) in enumerate(zip(chunks, rows)):
        lid = row["line_id"]
        m_idx = re.search(r'<div id="row-(\d+)"', chunk)
        check(bool(m_idx) and int(m_idx.group(1)) == i, f"{lid}: row id が行番号と一致しない")
        m_cls = re.search(r'<div id="row-\d+" class="([^"]+)"', chunk)
        classes = m_cls.group(1).split() if m_cls else []
        check(f'id="row-{i}"' in chunk and f'data-row-idx="{i}"' in chunk, f"{lid}: row 属性が不一致")
        check(f'data-line-id="{lid}"' in chunk, f"{lid}: data-line-id が不一致")
        check(f'data-kind="{row["kind"]}"' in chunk, f"{lid}: data-kind が不一致")
        # 行の訳文・原文（タグ除去後）が JSON と完全一致
        mt = re.search(r'<p class="translation-line"[^>]*>(.*?)</p>', chunk, re.S)
        mo = re.search(r'<span class="orig-text">(.*?)</span></div>', chunk, re.S)
        check(bool(mt) and bool(mo), f"{lid}: translation-line または orig-text が見つからない")
        if mt and mo:
            check(strip_tags(mt.group(1)) == row["translation"], f"{lid}: 表示された訳文が和訳JSONと一致しない")
            check(strip_tags(mo.group(1)) == row["original"], f"{lid}: 表示された原文が原文JSONと一致しない")
            # 括弧の被覆: 括弧が必ず span で分類されていること
            exp_orig = build_page.wrap_original_notes(row["original"])
            exp_trans = build_page.wrap_translation_parens(row)
            check(mo.group(1) == exp_orig, f"{lid}: 原文表示の括弧分類が期待値と一致しない")
            check(mt.group(1) == exp_trans, f"{lid}: 訳文表示の括弧分類が期待値と一致しない")
            check(mt.group(1).count("（") == exp_trans.count("（"), f"{lid}: 訳文の開き括弧が未被覆/不一致")
            check(mt.group(1).count("）") == exp_trans.count("）"), f"{lid}: 訳文の閉じ括弧が未被覆/不一致")
            # row 内の原文表示（orig-text）の orig-note 数 = 原文のトップレベル括弧数
            og_cnt = len(build_page.top_groups(build_page.paren_groups(row["original"])))
            check(mo.group(1).count('class="orig-note"') == og_cnt, f"{lid}: 原文の割り注 span 数が括弧グループ数と一致しない")
            orig_note_total += mo.group(1).count('class="orig-note"')
            # 訳文: orig-note / tr-gloss 数
            note_n = mt.group(1).count('class="orig-note"')
            gloss_n = mt.group(1).count('class="tr-gloss"')
            tr_note_total += note_n
            tr_gloss_total += gloss_n
            tg = build_page.paren_groups(row["translation"])
            top_note = build_page.note_top_indices(row)
            exp_note = sum(1 for g in tg if g["depth"] == 1 and g["top_idx"] in top_note)
            exp_gloss = len(tg) - exp_note
            check(note_n == exp_note, f"{lid}: 訳文の原文割り注対応 span 数が期待値と異なる: {note_n} vs {exp_note}")
            check(gloss_n == exp_gloss, f"{lid}: 訳文の訳者補足 span 数が期待値と異なる: {gloss_n} vs {exp_gloss}")
        # 見出し・詩・注ブロックのクラス
        if row["kind"] == "h2":
            check("is-heading" in classes and "is-section-title" in classes, f"{lid}: h2 のクラスが不足")
        elif row["kind"] == "h3":
            check("is-heading" in classes and "is-subheading" in classes, f"{lid}: h3 のクラスが不足")
        elif row["kind"] == "poem":
            check("is-poem" in classes, f"{lid}: poem 行に is-poem がない")
        else:
            check("is-prose" in classes, f"{lid}: prose 行に is-prose がない")
        if row["note_block"]:
            check('data-note-block="1"' in chunk, f"{lid}: note_block 行に data-note-block がない")
            if row["kind"] == "poem":
                # 注ブロック内の詩（P05）は詩ボックスとして表示し、is-note-block は付さない
                check("is-poem" in classes, f"{lid}: 注ブロック内の詩行に is-poem がない")
            else:
                check("is-note-block" in classes, f"{lid}: note_block 行に is-note-block がない")

    check(orig_note_total == 35, f"原文表示の orig-note 総数が35ではない: {orig_note_total}")
    check(tr_note_total == 34, f"訳文の原文割り注対応 span 総数が34ではない: {tr_note_total}")
    check(tr_gloss_total == 48, f"訳文の訳者補足 span 総数が48ではない: {tr_gloss_total}")
    check(html_text.count('class="orig-note"') == orig_note_total + tr_note_total + 1, "HTML全体の orig-note 数が row 合計＋凡例1と一致しない")
    check(html_text.count('class="tr-gloss"') == tr_gloss_total + 1, "HTML全体の tr-gloss 数が row 合計＋凡例1と一致しない")

    # L362 の例外（訳文の括弧は訳者補足、原文の反切注は割り注）
    l362 = chunks[361]
    l362_trans = re.search(r'<p class="translation-line"[^>]*>(.*?)</p>', l362, re.S).group(1)
    l362_orig = re.search(r'<span class="orig-text">(.*?)</span></div>', l362, re.S).group(1)
    check('class="tr-gloss"' in l362_trans and 'class="orig-note"' not in l362_trans, "L362 の訳文括弧が訳者補足として表示されていない")
    check('class="orig-note"' in l362_orig, "L362 の原文の反切注が割り注として表示されていない")
    l034_orig = re.search(r'<span class="orig-text">(.*?)</span></div>', chunks[33], re.S).group(1)
    l034_trans = re.search(r'<p class="translation-line"[^>]*>(.*?)</p>', chunks[33], re.S).group(1)
    check(l034_orig.count('class="orig-note"') == 1 and l034_trans.count('class="orig-note"') == 1 and l034_trans.count('class="tr-gloss"') == 1,
          "L034 の入れ子括弧（原注＋訳者補足）の分類が期待と異なる")

    # ------------------------------------------------------------------
    # 4. 確定値・表示件数
    # ------------------------------------------------------------------
    poem_metas = re.findall(r'<div class="poem-meta" data-poem-meta="(P\d{2})"', html_text)
    check(poem_metas == [f"P{i:02d}" for i in range(1, 36)], f"詩メタ情報が35首の連番でない: {poem_metas[:5]}…")
    poem_items = re.findall(r'<div class="poem-note-item" data-poem-item="(P\d{2})"', html_text)
    check(poem_items == [f"P{i:02d}" for i in range(1, 36)], f"詩一覧が35首の連番でない: {poem_items[:5]}…")
    check(html_text.count('class="poem-note-btn"') == 70, "「詩注記を見る」ボタンが35×2=70個ではない")
    check(sum(c.count('class="note-badge"') for c in chunks) == 6, "注ブロック先頭のバッジが6個ではない")
    check(html_text.count('class="note-badge"') == 7, "注バッジ総数（row 6＋凡例 1）が7ではない")
    check(len(re.findall(r'class="t-row[^"]*\bis-poem\b', html_text)) == 178, "詩行が178行ではない")
    check(len(re.findall(r'class="t-row[^"]*\bis-heading\b', html_text)) == 23, "見出し行が23行ではない")
    # 注ブロック22行のうち詩行4行（P05: L148–L151）は詩ボックス表示のため is-note-block は散文18行に付く
    check(len(re.findall(r'class="t-row[^"]*\bis-note-block\b', html_text)) == 18, "注ブロック（散文）行が18行ではない")
    check(html_text.count('data-note-block="1"') == 22, f"data-note-block 行が22ではない: {html_text.count('data-note-block=\"1\"')}")
    check(html_text.count('class="t-row"') + html_text.count('class="t-row ') == 584, "t-row クラス数が584ではない")

    cards = cards_doc["cards"]
    cat_meta = {c["key"]: c for c in cards_doc["categories"]}
    check(len(cards) == 26, f"解説カードが26枚ではない: {len(cards)}")
    check(len({c["id"] for c in cards}) == len(cards), "解説カード ID が重複")
    comm_card_count = html_text.count('class="comm-card"')
    check(comm_card_count == 26, f"HTML の解説カードが26枚ではない: {comm_card_count}")
    cat_counter_expected = Counter(c["category"] for c in cards)
    check(cat_counter_expected == Counter({"overview": 3, "geography": 6, "institution": 6, "people": 5, "glossary": 3, "poems": 1, "source": 2}),
          f"解説カードのカテゴリ件数が想定と異なる: {dict(cat_counter_expected)}")
    for cat, n in cat_counter_expected.items():
        check(cat in cat_meta, f"カテゴリ定義がない: {cat}")
        check(len(re.findall(rf'class="comm-card" data-cat="{re.escape(cat)}"', html_text)) == n, f"HTML のカテゴリ {cat} のカード数が {n} ではない")
        if cat != "all":
            btn = re.search(rf'<button type="button" class="comm-filter-btn" data-filter="{re.escape(cat)}">([^<]+)</button>', html_text)
            check(bool(btn) and btn.group(1) == cat_meta[cat]["label"], f"絞り込みボタンが不一致: {cat}")
    check('id="comm-filter-count" class="comm-filter-count">表示: 26 / 全 26 枚<' in html_text, "絞り込み件数の初期表示が 26/26 ではない")

    # 人物地名用語136項目（区分別）
    check(en["total"] == 136 and len(entities) == 136, f"人物地名用語が136項目ではない: {en['total']}/{len(entities)}")
    ec = Counter(e["category"] for e in entities)
    check(dict(ec) == {"妓女": 19, "假母・関係者": 6, "客・官人・文人": 46, "住民・その他": 5, "地名・施設": 23, "制度・用語": 37},
          f"人物地名用語の区分件数が想定と異なる: {dict(ec)}")
    entity_cards = re.findall(r'<article class="entity-card" data-entity-cat="([^"]+)" data-entity-name="([^"]*)"', html_text)
    check(len(entity_cards) == 136, f"HTML の entity-card が136枚ではない: {len(entity_cards)}")
    check(Counter(name for _c, name in entity_cards) == Counter(html_mod.escape(e["name"], quote=True) for e in entities),
          "HTML に表示された人物地名用語136項目の集合が一覧JSONと一致しない")
    check(Counter(c for c, _n in entity_cards) == Counter({html_mod.escape(k, quote=True): v for k, v in ec.items()}),
          "HTML の entity-card 区分件数が一覧JSONと一致しない")
    check(html_text.count('data-entity-cat=') == 136, "entity-card 区分属性が136ではない")
    # 区分カードの「収録：N項目」と見出しの件数
    entity_category_cards = [c for c in cards if c.get("entity_category")]
    check(len(entity_category_cards) == 6, f"人物地名用語の区分カードが6枚ではない: {len(entity_category_cards)}")
    for c in entity_category_cards:
        ecat = c["entity_category"]
        n = ec[ecat]
        seg_m = re.search(rf'<section class="comm-card" data-cat="{c["category"]}" data-card-id="{re.escape(c["id"])}"(.*?)</section>', html_text, re.S)
        check(bool(seg_m), f"区分カードがHTMLにない: {c['id']}")
        if seg_m:
            seg = seg_m.group(1)
            check(f"収録：<strong>{n}項目</strong>（区分「{html_mod.escape(ecat, quote=True)}」）" in seg or f"収録：<strong>{n}項目</strong>" in seg,
                  f"区分カード {c['id']} の収録件数が {n} ではない")
            check(seg.count('class="entity-card"') == n, f"区分カード {c['id']} 内の entity-card 数が {n} ではない")
    for expected_title in ("妓女（19人）", "假母・関係者（6人）", "客・官人・文人（46人）", "住民・その他（5人）", "地名・施設（23項目）", "制度・用語（37項目）"):
        check(expected_title in html_text, f"区分カードの見出しに確定件数がない: {expected_title}")

    # 章目次
    toc_m = re.search(r'<details class="toc-details" id="toc" open>(.*?)</details>', html_text, re.S)
    check(bool(toc_m), "章目次が存在しない")
    if toc_m:
        toc = toc_m.group(1)
        check("章目次（4章・19小見出し）" in toc, "章目次の見出し（4章・19小見出し）が不一致")
        for label in ("序", "卷上", "卷下", "附錄"):
            check(f'>{label}</a>' in toc, f"章目次に {label} がない")
        sub_links = re.findall(r'class="toc-sub-link"', toc)
        check(len(sub_links) == 19, f"章目次の小見出しリンクが19ではない: {len(sub_links)}")
        check("22行・詩0首" in toc and "422行・詩28首" in toc and "79行・詩4首" in toc and "61行・詩3首" in toc,
              "章目次の章別行数・詩数が確定値と一致しない")

    # 構成カード（ov-03）の表
    check('<td><strong>序</strong></td><td>22行</td><td>0首</td>' in html_text, "構成表: 序 22行・詩0首が不一致")
    check('<td><strong>卷上</strong></td><td>422行</td><td>28首</td>' in html_text, "構成表: 卷上 422行・詩28首が不一致")
    check('<td><strong>卷下</strong></td><td>79行</td><td>4首</td>' in html_text, "構成表: 卷下 79行・詩4首が不一致")
    check('<td><strong>附錄</strong></td><td>61行</td><td>3首</td>' in html_text, "構成表: 附錄 61行・詩3首が不一致")
    check('<td><strong>合計</strong></td><td>584行</td><td>35首</td>' in html_text, "構成表: 合計 584行・詩35首が不一致")
    check("原文584行・和訳584行／詩35首／人物地名用語136項目" in html_text, "バナーに確定件数（584行・詩35首・136項目）がない")
    check("（全584行・詩35首）" in html_text, "本文ヘッダに全584行・詩35首がない")

    # ------------------------------------------------------------------
    # 5. 解説カードの内容検証
    # ------------------------------------------------------------------
    allowed_cats = set(cat_meta.keys())
    badge_counts = Counter()
    for c in cards:
        cid = c["id"]
        check(c["category"] in allowed_cats and c["category"] != "all", f"{cid}: カテゴリが不正: {c.get('category')}")
        check(bool(c.get("title")) and bool(c.get("badge")), f"{cid}: タイトル/バッジが空")
        body_all = (c.get("body_html") or "") + (c.get("intro_html") or "")
        check(bool(body_all) or bool(c.get("entity_category")) or bool(c.get("poem_list")), f"{cid}: 本文もデータもない")
        if c.get("row_range"):
            rr = c["row_range"]
            check(isinstance(rr, list) and len(rr) == 2 and all(x in all_ids for x in rr) and rr[0] <= rr[1], f"{cid}: row_range が不正: {rr}")
        for lid in re.findall(r"\bL(\d{3})\b", body_all):
            check(f"L{lid}" in all_ids, f"{cid}: 存在しない行参照 L{lid}")
        for f in c.get("foot", []):
            check(f.get("line") in all_ids, f"{cid}: foot の行参照が存在しない: {f}")
            check(bool(f.get("label")), f"{cid}: foot のラベルが空")
        # 根拠・推定バッジ（カード本文に最低1つ）
        found = re.findall(r'class="ev-badge (ev-[a-z]+)"', body_all)
        if c.get("entity_category"):
            # build_page が区分カードへ共通の原文根拠バッジを挿入する
            found = found + ["ev-source"]
        # 出典カード（category=source）は書誌情報とリンクが主なのでバッジ必須にしない
        if c["category"] != "source":
            check(len(found) >= 1, f"{cid}: 根拠/推定バッジ（ev-badge）がない")
        for b in found:
            badge_counts[b] += 1
    check(badge_counts.get("ev-source", 0) > 0, "原文根拠バッジが1つもない")
    check(badge_counts.get("ev-infer", 0) > 0, "推定バッジが1つもない")
    check(badge_counts.get("ev-note", 0) > 0, "未詳・校注バッジが1つもない")
    check(badge_counts.get("ev-other", 0) > 0, "他史料バッジが1つもない")
    # 根拠と推定の両方を扱うカードが存在（概要・地理・制度）
    for cat in ("overview", "geography", "institution"):
        combined = "".join((c.get("body_html") or "") + (c.get("intro_html") or "") for c in cards if c["category"] == cat)
        check("ev-badge ev-source" in combined and ("ev-badge ev-infer" in combined or "ev-badge ev-note" in combined),
              f"カテゴリ {cat} に根拠と推定/校注の区別がない")
    # 一覧136項目の説明が空でない・参照行が実在（Phase1でも検証済み）
    check(all(e["refs"] and all(x in all_ids for x in e["refs"]) for e in entities), "人物地名用語に参照行なし/未知の行IDあり")

    # ------------------------------------------------------------------
    # 6. T2-3 メタ情報・リンク・OGP
    # ------------------------------------------------------------------
    CANONICAL = "https://aki-asahi.com/hobby/史書/北里志/index.html"
    OGP_IMG = "https://aki-asahi.com/hobby/史書/北里志/assets/ogp.png"
    check('<html lang="ja">' in html_text, "html lang=ja がない")
    check("<title>北里志 和訳・解説（唐・孫棨／884年序）</title>" in html_text, "title が不一致")
    check('<meta name="description" content="唐・孫棨『北里志』（884年序）の現代日本語訳と解説。' in html_text, "description がない/不一致")
    check(f'<link rel="canonical" href="{CANONICAL}">' in html_text, "canonical が不一致")
    for prop, val in [
        ("og:type", "article"),
        ("og:title", "北里志 和訳・解説（唐・孫棨／884年序）"),
        ("og:url", CANONICAL),
        ("og:image", OGP_IMG),
        ("og:image:width", "1200"),
        ("og:image:height", "630"),
        ("og:site_name", "史書 和訳・解説"),
        ("og:locale", "ja_JP"),
    ]:
        check(f'<meta property="{prop}" content="{html_mod.escape(val, quote=True)}">' in html_text or f'<meta property="{prop}" content="{val}">' in html_text,
              f"OGP {prop} が不一致")
    check('<meta property="og:description" content="唐・孫棨『北里志』（884年序）' in html_text, "og:description がない")
    for name, val in [
        ("twitter:card", "summary_large_image"),
        ("twitter:title", "北里志 和訳・解説（唐・孫棨／884年序）"),
        ("twitter:image", OGP_IMG),
    ]:
        check(f'<meta name="{name}" content="{val}">' in html_text, f"Twitter {name} が不一致")
    check('<meta name="twitter:description" content="唐・孫棨『北里志』（884年序）' in html_text, "twitter:description がない")
    check('name="license" content="CC BY-SA 4.0（出典: Wikisource『北里志』）"' in html_text, "license meta が不一致")
    check("<noscript>" in html_text and "noscript-banner" in html_text and ".original-inline { display: block !important; }" in html_text,
          "noscript フォールバックがない")
    check("JavaScriptを無効にしています" in html_text, "noscript の案内文がない")
    # OGP 画像
    ogp = ROOT / "assets" / "ogp.png"
    if ogp.is_file():
        head = ogp.read_bytes()[:24]
        check(head[:8] == b"\x89PNG\r\n\x1a\n", "assets/ogp.png が PNG ではない")
        w, h = struct.unpack(">II", head[16:24])
        check((w, h) == (1200, 630), f"assets/ogp.png のサイズが1200x630ではない: {w}x{h}")
        check(ogp.stat().st_size > 10000, f"assets/ogp.png が小さすぎる: {ogp.stat().st_size} bytes")
    # 出典・ライセンス・底本未確定
    src_card = next((c for c in cards if c["id"] == "src-01"), None)
    check(src_card is not None and src_card.get("anchor") == "license", "出典カード（anchor=license）がない")
    check('id="license"' in html_text, "ライセンスへのアンカー #license がない")
    check("CC BY-SA 4.0" in html_text and "zh.wikisource.org/zh-hant/北里志" in html_text, "Wikisource の出典・CC BY-SA 4.0 表記がない")
    check("底本" in html_text and "未確定" in html_text, "底本未確定の明記がない")
    check("別ページ「北里志序」" in html_text and "全唐文" in html_text, "参考ページ（全唐文）の注記がない")
    check((ROOT / "LICENSE").is_file() and "CC BY-SA 4.0" in (ROOT / "LICENSE").read_text(encoding="utf-8"), "LICENSE ファイルに CC BY-SA 4.0 がない")
    check("底本" in (ROOT / "LICENSE").read_text(encoding="utf-8"), "LICENSE ファイルに底本の注記がない")
    # リンク
    check('href="../史書.html"' in html_text, "ポータル（../史書.html）へのリンクがない")
    check(html_text.count('href="../長安志/map/index.html"') >= 2, "唐長安ミクロGIS（../長安志/map/index.html）へのリンクがない")
    check('id="gis-link"' in html_text and 'id="gis-link-card"' in html_text, "GIS リンクの識別子がない")
    check('href="../長安志/和訳/巻8.html"' in html_text, "『長安志』巻八へのリンクがない")
    check("../../史書.html" in html_text and "../../長安志/map/index.html" in html_text, "ローカル(/和訳/)時の相対リンク補正がない")
    check('href="#toc"' in html_text and 'href="#license"' in html_text, "目次/ライセンスへのページ内リンクがない")
    # 単一HTML（外部CSS/JS/画像を読み込まない）
    check(not re.search(r'<script[^>]+\bsrc=', html_text), "外部 script src がある")
    check(not re.search(r'<link[^>]+rel="stylesheet"', html_text), "外部 stylesheet がある")
    check(not re.search(r'<img[^>]+\bsrc=', html_text), "img 外部読み込みがある")
    # style は head の本体CSSと noscript 内フォールバックの2組だけ
    check(html_text.count("<style>") == 2 and html_text.count("</style>") == 2, "style タグが head と noscript の2組ではない")
    css_block = re.search(r"<style>(.*?)</style>", html_text, re.S).group(1)
    check("</style" not in css_block.lower(), "CSS 内に </style が含まれる")
    # 埋め込み詩注記データ
    pj_m = re.search(r'<script type="application/json" id="poem-notes-data">(.*?)</script>', html_text, re.S)
    check(bool(pj_m), "詩注記の埋め込みJSONがない")
    if pj_m:
        pj = json.loads(pj_m.group(1))
        check(pj == poems and len(pj) == 35, "埋め込み詩注記データが詩注記.json（35首）と一致しない")
    # カード構成: 左ペイン・右ペイン・リサイザ・モーダル
    for token in ('id="pane-left"', 'id="pane-right"', 'id="split-resizer"', 'id="poem-modal"', 'id="novel-font-range"',
                  'id="novel-font-minus"', 'id="novel-font-plus"', 'id="btn-sync-toggle"', 'id="year-jump-select"'):
        check(token in html_text, f"ページ部品がない: {token}")
    check(html_text.count('data-mode="left"') >= 1 and html_text.count('data-mode="split"') >= 1 and html_text.count('data-mode="right"') >= 1,
          "表示モード切替ボタンが不足")
    check(html_text.count('data-set-mode="split"') >= 2 and html_text.count('data-set-mode="left"') >= 1 and html_text.count('data-set-mode="right"') >= 1,
          "ペイン側の表示モード戻しボタンが不足")
    check(html_text.count('class="original-inline"') == 584, "original-inline が584行分ない")
    check(html_text.count('class="translation-line"') == 584, "translation-line が584行分ない")
    # data-jump-line 属性はすべて実在の行ID（L + 3桁）であること
    jump_vals = re.findall(r'data-jump-line="([^"]*)"', html_text)
    check(len(jump_vals) > 100, f"data-jump-line ボタンが少なすぎる: {len(jump_vals)}")
    bad_jumps = sorted({v for v in jump_vals if v not in all_ids})
    check(not bad_jumps, f"data-jump-line に不正な行IDがある: {bad_jumps[:10]}")
    check(not re.search(r'data-jump-line="[^"]*[–—]', html_text), "data-jump-line に範囲表記が混入している")

    # ------------------------------------------------------------------
    # 7. 旧数値なし
    # ------------------------------------------------------------------
    scan_texts = {
        "和訳/index.html": html_text,
        "解説/解説カード.json": (ROOT / "解説" / "解説カード.json").read_text(encoding="utf-8"),
        "README.md": (ROOT / "README.md").read_text(encoding="utf-8"),
    }
    # 公開ページ・解説カードにだけ適用する総数表記のルール（README は T0-2 時点の全77行なども併記するため別扱い）
    public_scan = {
        "和訳/index.html": html_text,
        "解説/解説カード.json": (ROOT / "解説" / "解説カード.json").read_text(encoding="utf-8"),
    }
    for name, text in public_scan.items():
        # 人物地名用語の総数は136のみ
        for m in re.finditer(r"人物地名用語\s*(\d+)\s*(?:項目|件)", text):
            if m.group(1) != "136":
                errors.append(f"[旧数値] {name}: 人物地名用語の件数が136以外: '{m.group(0)}'")
        # 人物件数の旧値（130〜135）
        for m in re.finditer(r"(?<![0-9])13[0-5](?:項目|件|人)", text):
            errors.append(f"[旧数値] {name}: 旧件数らしき表記: '{m.group(0)}'")
        # 全行数は584のみ（「全N行」）
        for m in re.finditer(r"全\s*(\d+)\s*行", text):
            if m.group(1) != "584":
                errors.append(f"[旧数値] {name}: 全行数が584以外: '{m.group(0)}'")
        # 原文N行・和訳N行の対は584のみ（「原文1行＝和訳1行」の鏡写し表記は除く）
        for m in re.finditer(r"原文\s*(\d+)\s*行\s*・\s*和訳\s*(\d+)\s*行", text):
            if (m.group(1), m.group(2)) != ("584", "584"):
                errors.append(f"[旧数値] {name}: 原文/和訳の行数が584以外: '{m.group(0)}'")
        # 章数・小見出し数
        for m in re.finditer(r"(\d+)\s*章・\s*(\d+)\s*小見出し", text):
            if (m.group(1), m.group(2)) != ("4", "19"):
                errors.append(f"[旧数値] {name}: 章数/小見出し数が4/19以外: '{m.group(0)}'")
        for m in re.finditer(r"(\d+)\s*小見出し", text):
            if m.group(1) != "19":
                errors.append(f"[旧数値] {name}: 小見出し数が19以外: '{m.group(0)}'")
        for m in re.finditer(r"(?<![0-9])([0-9]+)\s*章・", text):
            if m.group(1) != "4":
                errors.append(f"[旧数値] {name}: 章数が4以外: '{m.group(0)}'")
    # 全スコープ共通: 既知の確定値以外の詩数、旧・行数、旧・人物件数
    for name, text in scan_texts.items():
        # 「引用詩34首」（引用詩34＋街1＝35）の内訳表記は除外
        for m in re.finditer(r"(?<!引用)詩\s*(\d+)\s*首", text):
            if m.group(1) not in {"0", "3", "4", "28", "35"}:
                errors.append(f"[旧数値] {name}: 詩の首数が既知の値以外: '詩{m.group(1)}首'")
        for m in re.finditer(r"(?:全|合計)\s*(\d+)\s*首", text):
            if m.group(1) != "35":
                errors.append(f"[旧数値] {name}: 合計詩数が35以外: '{m.group(0)}'")
        for m in re.finditer(r"(?<![0-9])(?:58[0-3]|58[5-9]|59\d)\s*行", text):
            errors.append(f"[旧数値] {name}: 584以外の全行数らしき表記: '{m.group(0)}'")
        for m in re.finditer(r"人物地名用語\s*(\d+)\s*(?:項目|件)", text):
            if m.group(1) != "136":
                errors.append(f"[旧数値] {name}: 人物地名用語の件数が136以外: '{m.group(0)}'")
        check("133項目" not in text and "133件" not in text, f"[旧数値] {name}: 133項目/133件 が残っている")
    # README の確定値が最新（136項目・584行・35首）を明記
    readme = scan_texts["README.md"]
    check("136項目" in readme, "README に136項目の記載がない")
    check("584行" in readme, "README に584行の記載がない")
    check("35首" in readme, "README に詩35首の記載がない")

    # ------------------------------------------------------------------
    # 8. 公開範囲・FTP ホワイトリスト
    # ------------------------------------------------------------------
    allowed_href_prefixes = (
        "#", "../史書.html", "../長安志/map/index.html", "../長安志/和訳/巻8.html",
        "https://zh.wikisource.org/zh-hant/北里志", "https://creativecommons.org/licenses/by-sa/4.0/",
        "https://aki-asahi.com/hobby/史書/北里志/index.html",  # canonical
    )
    bad_links = []
    for m in re.finditer(r'(?:href|src)="([^"]*)"', html_text):
        url = html_mod.unescape(m.group(1))
        if url.startswith(allowed_href_prefixes):
            continue
        bad_links.append(url)
    check(not bad_links, f"公開HTMLに許可外の href/src がある: {sorted(set(bad_links))[:10]}")
    check("file://" not in html_text and "C:\\" not in html_text and "file:/" not in html_text, "公開HTMLにローカルパス/file URLが含まれる")
    for forbidden in ("scripts/", "原文/北里志", "行対応表.json", "人物地名用語一覧.json", "解説カード.json", "北里志_和訳.json"):
        if re.search(r'(?:href|src)="[^"]*' + re.escape(forbidden), html_text):
            errors.append(f"[公開範囲] 公開HTMLが非公開ファイルを参照: {forbidden}")
    check(".json" not in "".join(bad_links), "公開HTMLに .json へのリンクがある")

    spec = importlib.util.spec_from_file_location("ftp_upload_beilizhi", SCRIPTS / "ftp_upload_beilizhi.py")
    ftp_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ftp_mod)
    check(ftp_mod.REMOTE_ROOT == "/public_html/hobby/史書/北里志", f"FTP 宛先が不一致: {ftp_mod.REMOTE_ROOT}")
    wl = {name: (local, remote) for name, local, remote in ftp_mod.WHITELIST}
    check(set(wl) == {"index.html", "ogp.png"}, f"FTP ホワイトリストが index.html と ogp.png のみではない: {sorted(wl)}")
    for name, (local, remote) in wl.items():
        check(local in ("和訳/index.html", "assets/ogp.png"), f"FTP ホワイトリストのローカルパスが公開物以外: {name} -> {local}")
        check({"index.html": "index.html", "ogp.png": "assets/ogp.png"}.get(name) == remote, f"FTP リモート相対パスが不正: {name} -> {remote}")
        check(".." not in remote and remote.startswith("/") is False, f"FTP リモートパスが不正: {remote}")
        check((ROOT / local).is_file(), f"FTP ホワイトリストのローカルファイルがない: {local}")
    check(set(ftp_mod.DEFAULT_TARGETS) == set(wl), "FTP 既定対象がホワイトリストと一致しない")
    check("src/" not in ftp_mod.REMOTE_ROOT and ".." not in ftp_mod.REMOTE_ROOT, "FTP 宛先に .. が含まれる")
    ftp_src = (SCRIPTS / "ftp_upload_beilizhi.py").read_text(encoding="utf-8")
    check("--dry-run" in ftp_src and "dry_run" in ftp_src and "get_ftp_connection()" in ftp_src, "FTP スクリプトに dry-run 実装がない")
    # 認証情報の直書き・出力がないこと
    check(not re.search(r'FTP_PASS\s*=\s*[\'"][^\'"]+[\'"]', ftp_src), "FTP スクリプトにパスワードの直書きがある")
    check(not re.search(r"print\([^\n]*(?:password|FTP_PASS|FTP_USER|FTP_HOST)\b", ftp_src), "FTP スクリプトが認証情報を出力している")
    check(not re.search(r'FTP_PASS\s*=\s*[\'"][^\'"]+[\'"]', (SCRIPTS / "validate.py").read_text(encoding="utf-8")), "検証スクリプトに認証情報の直書きがある")

    # TASKS.md の T2 は公開指示（Issue #3）を受けてチェック済みであること
    tasks = (ROOT / "TASKS.md").read_text(encoding="utf-8")
    t2_lines = [l for l in tasks.splitlines() if re.match(r"^- \[[ x]\] T2-\d", l)]
    check(len(t2_lines) == 4, f"TASKS.md に T2 行が4つない: {len(t2_lines)}")
    t2_checked = [l for l in t2_lines if l.startswith("- [x]")]
    check(len(t2_checked) == 4, f"TASKS.md の T2-1〜T2-4 がチェック済みではない: {len(t2_checked)}/4")
    t3_lines = [l for l in tasks.splitlines() if re.match(r"^- \[[ x]\] T3-\d", l)]
    check(len(t3_lines) == 3, f"TASKS.md に T3 行が3つない: {len(t3_lines)}")

    # ------------------------------------------------------------------
    # 出力
    # ------------------------------------------------------------------
    print("=== Phase 2 総合検証 ===")
    print(f"row件数: {len(markers)}（詩行178・見出し23・注ブロック22）")
    print(f"括弧表示: 原文 orig-note {orig_note_total} / 訳文 orig-note {tr_note_total} / 訳文 tr-gloss {tr_gloss_total}（+凡例1ずつ）")
    note_btn_count = html_text.count("class=\"poem-note-btn\"")
    print(f"詩: メタ{len(poem_metas)}首・一覧{len(poem_items)}首・注記ボタン{note_btn_count}個")
    print(f"解説カード: {len(cards)}枚 {dict(cat_counter_expected)}")
    print(f"人物地名用語: {en['total']}項目 {dict(ec)}")
    print(f"バッジ: {dict(badge_counts)}")
    print(f"OGP画像: {ogp.stat().st_size if ogp.is_file() else 0:,} bytes / 1200x630")
    print(f"FTPホワイトリスト: {sorted(wl)} -> {ftp_mod.REMOTE_ROOT}")
    print(f"TASKS T2 チェック状態: {len(t2_checked)}/4 checked（公開指示により更新済み）")
    print(f"エラー数: {len(errors)}")
    for e in errors[:60]:
        print("  ERROR:", e)
    if len(errors) > 60:
        print(f"  ... 他 {len(errors) - 60} 件")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
