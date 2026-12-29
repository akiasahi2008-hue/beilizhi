# -*- coding: utf-8 -*-
"""
和訳/詩注記.json と 和訳/詩注記.md を生成する。
各詩の作者・贈答関係・形式・押韻・対句・内容メモを poem_id ごとに記録する。

不確実な点（作者の推定、押韻の近似など）は note に「と見られる」「推定」と明記する。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROWS = json.loads((ROOT / "原文" / "行対応表.json").read_text(encoding="utf-8"))["rows"]
OUT_JSON = ROOT / "和訳" / "詩注記.json"
OUT_MD = ROOT / "和訳" / "詩注記.md"

# poem_id: (形式, 作者, 贈答相手・対象, 場面・関係, 押韻, 対句, メモ)
POEMS: dict[str, dict] = {
    "P01": dict(
        form="七言絶句（4句）",
        author="鄭休範（鄭仁表、字・休範）",
        target="天水仙哥（字・絳真）",
        occasion="宴席で席糾を務める天水仙哥に贈った詩（原文明記「嘗在席上贈詩曰」）。",
        rhyme="第1・2・4句末「清・輕・聲」で押韻（平声）。",
        parallelism="絶句。対句の定型はない。",
        note="神仙・天界の比喩で妓女を持ち上げる。原文の「雷和瑟」は Wikisource 本の表記。別系統の文本に「雲和瑟」とする異文があるとされるが、底本未確定のため異同として校注に残す。",
    ),
    "P02": dict(
        form="七言律詩（8句）",
        author="楚兒（字・潤娘）",
        target="鄭光業（字・昌國）",
        occasion="曲江で郭鍛に鞭打たれた翌日、彩箋に書いて光業に送った詩。",
        rhyme="偶数句末「緣・拳・蓮・鞭」で押韻（先韻系）、首句「冤」は隣韻の借用と見られる。",
        parallelism="頷聯（3・4句）「蛾眉欲碎巨靈掌／雞肋難勝子路拳」、頸聯（5・6句）が対句。",
        note="第5句に割り注「（汾陽王有鐵券、免死罪、今則無矣。蓋恐嚇之詞。）」があり、鉄券（免死の特権）を恐嚇に用いたものと原注は説明する。自嘲と諧謔を含む。",
    ),
    "P03": dict(
        form="七言律詩（8句）",
        author="鄭光業（字・昌國）",
        target="楚兒（字・潤娘）",
        occasion="楚兒の詩に、馬上で筆を取って答えた詩。",
        rhyme="偶数句末「緣・拳・蓮・鞭」で押韻（先韻系）、首句「冤」は隣韻の借用と見られる。",
        parallelism="頷聯（3・4句）・頸聯（5・6句）が対句。",
        note="「蒲鞭」は寛大な罰の故事（後漢・劉寛）を踏まえる。楚兒の「鐵券」「金蓮」に語呂を合わせて応えたものと見られる。",
    ),
    "P04": dict(
        form="五言律詩（8句）",
        author="盧嗣業",
        target="狀元・孫偓（字・龍光。孫龍光）",
        occasion="同年の醵罰銭を逃れがちな盧嗣業が、不満を訴えて狀元に贈った詩。",
        rhyme="偶数句末「錢・鈿・饘・年」で押韻（先韻系）。",
        parallelism="頷聯（3・4句）・頸聯（5・6句）が対句。",
        note="「都知」は曲内の妓女の頭目で、鄭舉舉・絳真がこれに当たると原注は言う。原注は「復分錢」など当時の宴席の料金慣行を説明する。",
    ),
    "P05": dict(
        form="七言絶句（4句）",
        author="作中の「狀元」（原文は誰を指すか明示しない。劉文崇と推定する説はありうるが断定しない）",
        target="酒糾・李深之（比較対象として鄭舉舉を称える）",
        occasion="鄭舉舉が病気で酒糾を務められなかった宴で、狀元が李深之を酒糾に迎えた後、微かに笑って吟じた詩（長い割り注の内部）。",
        rhyme="第1・2・4句末「之・疑・知」で押韻（支韻）。",
        parallelism="絶句。対句の定型はない。",
        note="酒糾を務める李深之の様子を諧謔しつつ、「鄭都知（鄭舉舉）」には及ばないと結ぶ。作者の同定は未詳。",
    ),
    "P06": dict(
        form="五言絶句（4句）",
        author="顏令賓",
        target="新第の郎君・舉人（詩を届けさせる相手）",
        occasion="病が重くなった春の暮れ、落花を前に筆を取って詠んだ病中の詩。",
        rhyme="偶数句末「枝・期」で押韻（支韻）。",
        parallelism="絶句。対句の定型はない。",
        note="第1句「氣餘三五喘」は息がわずかしかないことの自嘲的な表現。「相邀無後期」が別れの詩であることを示す。",
    ),
    "P07": dict(
        form="五言律詩（8句）",
        author="不詳（顏令賓の死後に集まった哀挽詞。原文は「得書數篇」とだけ言い、作者を明示しない）",
        target="顏令賓を悼む",
        occasion="卒去後、棺を青門外に運ぶ際に劉駝駝らが歌った哀挽詞四章の第一（原注「一曰」）。",
        rhyme="偶数句末「門・論・盆・痕」で押韻（元韻）。",
        parallelism="頷聯（3・4句）・頸聯（5・6句）が対句。",
        note="「尋仙子」は死を仙界への旅に喩える。「鼓盆」は荘子の故事（妻の死に鼓盆して歌った話）を踏まえ、弔問する者の少なさを問う。",
    ),
    "P08": dict(
        form="五言律詩（8句）",
        author="不詳（哀挽詞四章の第二）",
        target="顏令賓を悼む",
        occasion="哀挽詞四章の第二（原注「二曰」）。",
        rhyme="偶数句末「傷・狂・梁・觴」で押韻（陽韻）。",
        parallelism="頷聯（3・4句）・頸聯（5・6句）が対句。",
        note="孤鸞・独燕は一人残された悲しみの比喩。残春に病を押して飲んだ別れの宴を回想する。",
    ),
    "P09": dict(
        form="五言律詩（8句）",
        author="不詳（哀挽詞四章の第三）",
        target="顏令賓を悼む",
        occasion="哀挽詞四章の第三（原注「三曰」）。",
        rhyme="偶数句末「悲・眉・期・離」で押韻（支韻）。",
        parallelism="頷聯（3・4句）・頸聯（5・6句）が対句。",
        note="「駿奔皆露膽／麏至盡齊眉」は弔問に集まる人々の多さを描く対句と見られる。「宿草」は墳墓に生えた草。",
    ),
    "P10": dict(
        form="五言律詩（8句）",
        author="不詳（哀挽詞四章の第四。後の問答で「宋玉」が劉駝駝を指すと示唆されるが、作者が劉駝駝本人かは原文で明示されない）",
        target="顏令賓を悼む",
        occasion="哀挽詞四章の第四（原注「四曰」）。",
        rhyme="偶数句末「春・人・津・鄰」で押韻（真韻）。",
        parallelism="頷聯（3・4句）・頸聯（5・6句）が対句。",
        note="末句「宋玉在西鄰」は隣に住む劉駝駝（美男子・宋玉に擬す）を暗示すると、後の問答にある。作者を劉駝駝と断定しない。",
    ),
    "P11": dict(
        form="七言絶句（4句）",
        author="同年の小子弟輩（若い受験生ら）",
        target="萊兒（楊妙兒の長妓）",
        occasion="天水光遠の下第を聞き、盛装して掲榜を待つ萊兒を馬の上からからかった詩。",
        rhyme="第1・2・4句末「憑・名・鳴」で押韻（庚・蒸系の通押）。",
        parallelism="絶句。対句の定型はない。",
        note="「一鳴」は「一鳴驚人」（一度の鳴き声で人を驚かす）に掛け、光遠の不合格を皮肉る。",
    ),
    "P12": dict(
        form="七言絶句（4句）",
        author="萊兒",
        target="小子弟輩",
        occasion="小子弟輩の詩に、即座に嘲り返した詩。",
        rhyme="第1・2・4句末「憑・名・鳴」で押韻（庚・蒸系の通押）。",
        parallelism="絶句。対句の定型はない。",
        note="「孝廉持水添瓶子」以下、科挙の不合格を嘲り返す言葉と見られる。原文どおりに訳す。",
    ),
    "P13": dict(
        form="七言律詩（8句）",
        author="天水（姓・天水、名は光遠）",
        target="萊兒",
        occasion="萊兒の部屋に「長句詩」として書き贈った詩。",
        rhyme="第1・2・4・6・8句末「門・孫・鯤・樽・魂」で押韻（元韻）。",
        parallelism="頷聯（3・4句）・頸聯（5・6句）が対句。",
        note="韓壽・謝鯤・江淹ら六朝の故事を重ね、萊兒への思慕と別後の魂の消耗を詠む。",
    ),
    "P14": dict(
        form="七言律詩（8句）",
        author="萊兒",
        target="天水光遠",
        occasion="光遠の贈詩に酬いた詩。",
        rhyme="第1・2・4・6・8句末「門・孫・鯤・樽・魂」で押韻（元韻）。",
        parallelism="頷聯（3・4句）・頸聯（5・6句）が対句。",
        note="「長卿」（司馬相如）と卓王孫の故事を踏まえ、自分を軽んじてほしくない意を寓す。「未化鯤」はまだ大魚に化していない魚、将来の飛躍を待つ身の比喩と見られる。",
    ),
    "P15": dict(
        form="七言絶句（4句）",
        author="趙為山（名・就）",
        target="小潤（字・子美）と崔垂休をからかう",
        occasion="崔垂休が小潤の腿に書いたのを為山が見て贈った詩。",
        rhyme="第2・4句末「如・書」で押韻（魚韻）。",
        parallelism="絶句。対句の定型はない。",
        note="「崔四十」は崔垂休（第四十）。「歐書」は欧陽詢の書風を指し、腿に書いた文字をからかう。",
    ),
    "P16": dict(
        form="七言絶句（4句）",
        author="崔知之（侍郎、名・澹）",
        target="福娘（字・宜之）",
        occasion="筵上で宜之に贈った詩。",
        rhyme="第1・2・4句末「香・裳・郎」で押韻（陽韻）。",
        parallelism="絶句。対句の定型はない。",
        note="宜之を仙女に擬し、蟠桃を盗んだ東方朔（曼倩）に重ねる。",
    ),
    "P17": dict(
        form="七言律詩（8句）",
        author="孫棨（予）",
        target="福娘（字・宜之）",
        occasion="宜之に贈った詩。",
        rhyme="第1・2・4・6・8句末「膚・初・梳・裾・如」で押韻（魚・虞韻系の通押）。",
        parallelism="頷聯（3・4句）・頸聯（5・6句）が対句。",
        note="宜之を西施に比し、実物の方が美しいと結ぶ。",
    ),
    "P18": dict(
        form="七言絶句（4句）",
        author="孫棨（予）",
        target="福娘（宜之）",
        occasion="「三絕句、如其自述」として宜之の口吻で詠んだ三首の第一（原注「其一曰」）。",
        rhyme="第1・2・4句末「朝・椒・搖」で押韻（蕭韻）。",
        parallelism="絶句。対句の定型はない。",
        note="少女の日常（壁・窓の模様替え、指輪、闘草、玉の簪）を描く。",
    ),
    "P19": dict(
        form="七言絶句（4句）",
        author="孫棨（予）",
        target="福娘（宜之）",
        occasion="三絕句の第二（原注「其二曰」）。",
        rhyme="第1・2・4句末「嬌・燒・條」で押韻（蕭韻）。",
        parallelism="絶句。対句の定型はない。",
        note="寒い夜の紅衣・香獣・裙腰の黄金刺繍など、身なりを描く。",
    ),
    "P20": dict(
        form="七言絶句（4句）",
        author="孫棨（予）",
        target="福娘（宜之）",
        occasion="三絕句の第三（原注「其三曰」）。",
        rhyme="第1・2・4句末「粗・呼・無」で押韻（虞韻）。",
        parallelism="絶句。対句の定型はない。",
        note="戯れに「卿卿」と呼び、寒さに耐える肌と白獺の膏を問う、艶笑的な一首。",
    ),
    "P21": dict(
        form="七言絶句（4句）",
        author="福娘（宜之）",
        target="孫棨（予）",
        occasion="予の書き付けの後に、宜之が自ら題した詩。",
        rhyme="第1・2・4句末「人・新・斤」で押韻（真韻）。",
        parallelism="絶句。対句の定型はない。",
        note="相如の賦には及ばないが、黄金一二斤の値はあると自負する。",
    ),
    "P22": dict(
        form="七言絶句（4句）",
        author="宜之",
        target="孫棨（予）",
        occasion="紅箋に書いて泣きながら渡した詩（身請けを願う）。",
        rhyme="第1・2・4句末「圖・夫・無」で押韻（虞韻）。",
        parallelism="絶句。対句の定型はない。",
        note="「覆水」は元に戻らないものの譬え。仙郎（孫棨）の好意を問う。",
    ),
    "P23": dict(
        form="七言絶句（4句）",
        author="孫棨（予）",
        target="宜之",
        occasion="宜之の詩に和して、その紅箋の後ろに題した詩。",
        rhyme="第1・2・4句末「圖・夫・無」で押韻（虞韻）。",
        parallelism="絶句。対句の定型はない。",
        note="「泥中蓮子」は汚れに染まらない蓮の実。家園に移しても無事では済まない、と身請けの難しさを答える。",
    ),
    "P24": dict(
        form="七言絶句（4句）",
        author="宜之",
        target="孫棨（予）",
        occasion="豪家に買い断たれた後、能之が紅巾に包んで届けた詩。",
        rhyme="第1・2・4句末「身・陳・人」で押韻（真韻）。",
        parallelism="絶句。対句の定型はない。",
        note="「泥蓮既沒移栽分」は泥中の蓮が移し植えられた以上、分離を恨むな、という宜之の諦念を示す。",
    ),
    "P25": dict(
        form="七言絶句（4句）",
        author="鄭仁表（右史）",
        target="俞洛真",
        occasion="洛真に常々贈った詩。",
        rhyme="第1・2・4句末「新・神・人」で押韻（真韻）。",
        parallelism="絶句。対句の定型はない。",
        note="席糾としての鮮やかな所作を讃える。",
    ),
    "P26": dict(
        form="七言絶句（4句）",
        author="孫棨（予）",
        target="李文遠（字・渭）をからかう",
        occasion="李文遠が俞洛真を訪れた夜、新月を前に戯れに題した詩。",
        rhyme="第1・2・4句末「仙・前・遷」で押韻（先韻）。",
        parallelism="絶句。対句の定型はない。",
        note="「嫦娥」「桂」は科挙及第と月の桂の故事に掛ける。後に文遠はこの詩を撤去しようとしたが、潼関失守の報に遭遇する。",
    ),
    "P27": dict(
        form="七言絶句（4句）",
        author="進士・李標（李勣の後と自称）",
        target="王蘇蘇",
        occasion="王蘇蘇の家で酒を飲み、窓に題した詩。",
        rhyme="第1・2・4句末「飛・衣・歸」で押韻（微韻）。",
        parallelism="絶句。対句の定型はない。",
        note="阮郎（劉晨・阮肇の故事）に自分を擬し、蘇蘇に留められたい意を寓す。",
    ),
    "P28": dict(
        form="七言絶句（4句）",
        author="王蘇蘇",
        target="李標",
        occasion="李標の詩に甘んじられず、筆を執り継いだ詩。",
        rhyme="第1・2・4句末「飛・衣・歸」で押韻（微韻）。",
        parallelism="絶句。対句の定型はない。",
        note="「青蚨」（銭の異称）で金銭目的の客を諷し、「熱趕郎」と嘲る。",
    ),
    "P29": dict(
        form="七言絶句（4句）",
        author="孫棨（予）",
        target="劉泰娘（北曲の小家の女）",
        occasion="劉泰娘の家の前で、暮雨の中を牛車が帰るのを見て題した詩。",
        rhyme="第1・2・4句末「樗・如・虛」で押韻（魚韻）。",
        parallelism="絶句。対句の定型はない。",
        note="「樗」は役に立たない木の喩え。漢高の咸陽入りに引っ掛け、俊英が奔走しても空しいと諧謔する。",
    ),
    "P30": dict(
        form="七言絶句（4句）",
        author="不詳（曲中の唱えごと）",
        target="張住住・陳小鳳・盛六・鄭九郎を諷す",
        occasion="北曲の王團兒の仮女・小福が鄭九郎に主われ、盛六子と私通して子を生んだ一件を歌った巷間の歌。",
        rhyme="第1・2・4句末「顛・憐・千」で押韻（先韻）。",
        parallelism="絶句。対句の定型はない。",
        note="「張公吃酒李公顛」は張住住と陳小鳳の関係を当てこすり、「舍下雄雞傷一德」以下は佛奴の雄鶏の出来事と小鳳が張家に納めた三千銭を歌うと見られる。",
    ),
    "P31": dict(
        form="七言二句（街の唱えごと）",
        author="不詳（街頭の唱えごと）",
        target="田小福（前曲の売馬）を嘲る",
        occasion="住住がでっち上げた、佛奴の雄鶏の足を田小福が折ったという噂を歌う二句。",
        rhyme="押韻なし（足・拳は韻を踏まない）。",
        parallelism="対句なし。",
        note="住住の頓知で、佛奴の父が田小福を殴ったという筋書きに合わせる。原文は『』で引用される。",
    ),
    "P32": dict(
        form="七言絶句（4句、街の唱えごと）",
        author="不詳（街中の唱えごと）",
        target="龐大を嘲る",
        occasion="佛奴が雄鶏の足を生糸で巻いて街に置き、小鳳の誤解を解こうとした後、街に流れた歌。",
        rhyme="第1・2・4句末「團・乾・纏」は近似音で、厳密な押韻ではない（街謠）。",
        parallelism="絶句。対句の定型はない。",
        note="「荍團」（音翹）はソバの団子。「龐大」は龐佛奴を指すと見られるが、原文は明示しない。",
    ),
    "P33": dict(
        form="七言絶句（4句）",
        author="裴思謙（狀元）",
        target="平康里の妓女たち",
        occasion="及第後、紅箋の名刺を配って平康里に宿り、翌朝賦した詩。",
        rhyme="第1・2・4句末「珰・郎・香」で押韻（陽韻）。",
        parallelism="絶句。対句の定型はない。",
        note="「桂枝香」は科挙及第の象徴。",
    ),
    "P34": dict(
        form="七言絶句（4句）",
        author="楊汝士（尚書、東川節度使）",
        target="營妓たち",
        occasion="子・知溫の及第を祝う家宴で、紅綾一匹を妓女に与えて詠んだ詩。",
        rhyme="第1・2・4句末「春・貧・人」で押韻（真韻）。",
        parallelism="絶句。対句の定型はない。",
        note="「兩頭娘子」は両端の娘子（妓女）を指すと見られる。",
    ),
    "P35": dict(
        form="七言絶句（4句）",
        author="鄭合敬（先輩）",
        target="平康里の妓女（楚兒・潤娘）",
        occasion="及第後、平康里に宿って詠んだ詩。",
        rhyme="第1・2・4句末「行・情・聲」で押韻（庚韻）。",
        parallelism="絶句。対句の定型はない。",
        note="「楚潤」は楚兒（字・潤娘）を指すと見られる。五更に酔い覚めると狀元の呼び声を聞く、及第の得意を詠む。",
    ),
}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    groups: dict[str, list[dict]] = {}
    for r in ROWS:
        if r["poem_id"]:
            groups.setdefault(r["poem_id"], []).append(r)
    if set(groups) != set(POEMS):
        raise RuntimeError(f"poem_id の不一致: {set(groups) ^ set(POEMS)}")

    out_poems = []
    for pid in sorted(groups):
        g = groups[pid]
        first_idx = int(g[0]["line_id"][1:])
        intro = next((r for r in reversed(ROWS[: first_idx - 1]) if r["line_id"] == f"L{first_idx - 1:03d}"), None)
        entry = {
            "poem_id": pid,
            "chapter": g[0]["chapter"],
            "subsection": g[0]["subsection"],
            "paragraph_no": g[0]["paragraph_no"],
            "first_line_id": g[0]["line_id"],
            "last_line_id": g[-1]["line_id"],
            "line_ids": [r["line_id"] for r in g],
            "intro_line_id": intro["line_id"] if intro and intro["kind"] == "prose" else "",
            "intro_text": intro["text"] if intro and intro["kind"] == "prose" else "",
            "text": "".join(r["text"] for r in g),
            **POEMS[pid],
        }
        out_poems.append(entry)

    OUT_JSON.write_text(
        json.dumps({"poem_count": len(out_poems), "poems": out_poems}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n",
    )

    md = ["# 『北里志』詩注記", "", f"全{len(out_poems)}首（Wikisource本の引用韻文を数えたもの。詩・歌謡・街の唱えごとを含む）。", ""]
    for p in out_poems:
        md.append(f"## {p['poem_id']}（{p['chapter']}／{p['subsection']}、{p['first_line_id']}–{p['last_line_id']}）")
        md.append("")
        md.append(f"- **原文**: {p['text']}")
        if p.get("intro_text"):
            md.append(f"- **導入句**（{p['intro_line_id']}）: {p['intro_text']}")
        md.append(f"- **形式**: {p['form']}")
        md.append(f"- **作者**: {p['author']}")
        md.append(f"- **贈答相手・対象**: {p['target']}")
        md.append(f"- **場面・関係**: {p['occasion']}")
        md.append(f"- **押韻**: {p['rhyme']}")
        md.append(f"- **対句**: {p['parallelism']}")
        md.append(f"- **メモ**: {p['note']}")
        md.append("")
    OUT_MD.write_text("\n".join(md), encoding="utf-8", newline="\n")
    print(f"poems={len(out_poems)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
