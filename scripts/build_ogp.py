# -*- coding: utf-8 -*-
"""
T2-3: OGP / Twitter Card 用の画像（assets/ogp.png、1200x630）を生成する。

- 題名・件数は 和訳/北里志_和訳.json と 解説/人物地名用語一覧.json の確定値から取得する。
- 画像内の全ての文言は本スクリプト内で明示し、外部画像・ロゴは使わない。
- フォントは Windows 標準の游明朝（yumindb.ttf / yumin.ttf）と游ゴシック（YuGothB.ttc）を使う。
  見つからない場合は BIZ-UDMinchoM / msmincho などにフォールバックする。

使い方: python scripts/build_ogp.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "ogp.png"

W, H = 1200, 630

# 配色（ページの羊皮紙・金茶系に合わせる）
BG_TOP = (250, 246, 233)
BG_BOTTOM = (239, 230, 205)
INK = (43, 34, 16)
GOLD = (176, 138, 46)
GOLD_DARK = (107, 80, 16)
GOLD_LIGHT = (217, 201, 158)
MUTED = (107, 88, 50)
WHITE = (255, 253, 245)


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def pick_fonts() -> dict[str, ImageFont.FreeTypeFont]:
    win = Path(r"C:\Windows\Fonts")
    mincho_bold = next(
        (p for p in (win / "yumindb.ttf", win / "BIZ-UDMinchoM.ttc", win / "msmincho.ttc") if p.exists()),
        None,
    )
    mincho = next(
        (p for p in (win / "yumin.ttf", win / "BIZ-UDMinchoM.ttc", win / "msmincho.ttc") if p.exists()),
        None,
    )
    gothic_bold = next(
        (p for p in (win / "YuGothB.ttc", win / "meiryob.ttc", win / "msgothic.ttc") if p.exists()),
        None,
    )
    gothic = next(
        (p for p in (win / "YuGothM.ttc", win / "meiryo.ttc", win / "msgothic.ttc") if p.exists()),
        None,
    )
    if not (mincho_bold and mincho and gothic_bold and gothic):
        raise SystemExit("日本語フォントが見つかりません（游明朝／游ゴシック等が必要）")
    return {
        "mincho_bold": font(str(mincho_bold), 132),
        "mincho_title": font(str(mincho), 46),
        "mincho_sub": font(str(mincho), 27),
        "gothic_label": font(str(gothic_bold), 22),
        "gothic_badge": font(str(gothic_bold), 18),
        "gothic_small": font(str(gothic), 19),
        "gothic_url": font(str(gothic), 19),
    }


def vertical_gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    w, h = size
    img = Image.new("RGB", size, top)
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        for x in range(w):
            px[x, y] = c
    return img


def center_text(draw: ImageDraw.ImageDraw, y: float, text: str, fnt: ImageFont.FreeTypeFont, fill: tuple[int, int, int]) -> float:
    """横中央揃えで描画し、描画後の下端 y を返す。"""
    bbox = draw.textbbox((0, 0), text, font=fnt)
    w = bbox[2] - bbox[0]
    draw.text(((W - w) / 2 - bbox[0], y - bbox[1]), text, font=fnt, fill=fill)
    return y + (bbox[3] - bbox[1])


def rounded_rect(draw: ImageDraw.ImageDraw, xy: tuple[int, int, int, int], radius: int, fill, outline=None, width: int = 1) -> None:
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    tr = json.loads((ROOT / "和訳" / "北里志_和訳.json").read_text(encoding="utf-8"))
    ents = json.loads((ROOT / "解説" / "人物地名用語一覧.json").read_text(encoding="utf-8"))
    line_count = tr["stats"]["total_lines"]
    poem_count = tr["stats"]["poems"]
    entity_count = ents["total"]
    assert line_count == 584 and poem_count == 35 and entity_count == 136

    f = pick_fonts()
    img = vertical_gradient((W, H), BG_TOP, BG_BOTTOM)
    draw = ImageDraw.Draw(img)

    # 外枠（二重線）と内側の飾り罫
    draw.rectangle((22, 22, W - 22, H - 22), outline=GOLD, width=3)
    draw.rectangle((34, 34, W - 34, H - 34), outline=GOLD_LIGHT, width=1)

    # 上部ラベル
    y = 62
    y = center_text(draw, y, "唐・孫棨『北里志』 和訳・解説", f["gothic_label"], GOLD_DARK)
    y += 6
    draw.line((W / 2 - 190, y + 8, W / 2 + 190, y + 8), fill=GOLD_LIGHT, width=1)

    # 大題
    y = 112
    title_box = draw.textbbox((0, 0), "北里志", font=f["mincho_bold"])
    tw = title_box[2] - title_box[0]
    th = title_box[3] - title_box[1]
    draw.text(((W - tw) / 2 - title_box[0], y - title_box[1]), "北里志", font=f["mincho_bold"], fill=INK)
    y = y + th + 26

    # 副題
    y = center_text(draw, y, "平康坊北里の記録 — 884年、乱後の長安に回想された三曲の妓女たち", f["mincho_sub"], INK)
    y += 9
    y = center_text(draw, y, "原文1行＝和訳1行　全584行・詩35首・人物地名用語136項目", f["gothic_small"], MUTED)

    # 特徴バッジ（2段×2個）
    badge_rows = [
        [
            "左：和訳本文（行クリックで原文表示）",
            "右：解説カード（概要・地理・制度・人物・用語）",
        ],
        [
            f"全{line_count}行・詩{poem_count}首・詩注記付き",
            f"人物地名用語{entity_count}項目（根拠と推定を区別）",
        ],
    ]
    gap = 14
    bh = 44
    pad = 14
    rows_top = 392
    row_gap = 12
    for r_i, row in enumerate(badge_rows):
        measured = []
        for label in row:
            bbox = draw.textbbox((0, 0), label, font=f["gothic_badge"])
            measured.append((bbox[2] - bbox[0], bbox[3] - bbox[1], bbox[0], bbox[1], label))
        total_w = sum(m[0] + 2 * pad for m in measured) + gap * (len(measured) - 1)
        bx = (W - total_w) / 2
        by = rows_top + r_i * (bh + row_gap)
        for bw, bh_text, offx, offy, label in measured:
            rounded_rect(draw, (round(bx), by, round(bx + bw + 2 * pad), by + bh), bh // 2, WHITE, GOLD_LIGHT, 1)
            draw.text((bx + pad - offx, by + (bh - bh_text) / 2 - offy), label, font=f["gothic_badge"], fill=GOLD_DARK)
            bx += bw + 2 * pad + gap

    # フッター（URL とライセンス）
    y = 512
    y = center_text(draw, y, "https://aki-asahi.com/hobby/史書/北里志/", f["gothic_url"], GOLD_DARK)
    y += 8
    center_text(draw, y, "出典：Wikisource『北里志』（CC BY-SA 4.0）／唐長安ミクロGISリンク", f["gothic_small"], MUTED)

    # 四隅の飾り
    for cx, cy, dx, dy in ((48, 48, 1, 1), (W - 48, 48, -1, 1), (48, H - 48, 1, -1), (W - 48, H - 48, -1, -1)):
        draw.line((cx, cy, cx + 26 * dx, cy), fill=GOLD, width=2)
        draw.line((cx, cy, cx, cy + 26 * dy), fill=GOLD, width=2)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT, format="PNG", optimize=True)
    print(f"OGP画像: {OUT}（{W}x{H}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
