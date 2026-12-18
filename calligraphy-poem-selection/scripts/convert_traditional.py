# -*- coding: utf-8 -*-
"""繁简对照：OpenCC(s2t) 转写 + 逐字配对 + 一简多繁歧义核定提示。

用法:
    python convert_traditional.py <poems.json> [--titles "标题1,标题2"] [out.md]

说明:
    - 简体据 PDF 文本层；繁体由 OpenCC 转写。
    - 一简多繁字必须按语境人工核定，脚本只标命中与义项，不替人定字。
    - 不传 --titles 则对全部篇目生成；量大时由调用方传入推荐清单。

依赖: opencc-python-reimplemented  (python -m pip install opencc-python-reimplemented)
"""
import argparse
import json
import pathlib
import re
import sys

try:
    from opencc import OpenCC
except ImportError:
    sys.exit("缺少 opencc-python-reimplemented，请先运行: python -m pip install opencc-python-reimplemented")

HAN = re.compile(r"[一-鿿]")

# 一简多繁歧义表: 简 -> (繁义项, 语境说明, 本篇初判)
AMBIG = {
    "后": ("后 / 後", "后：君王、后妃（皇后、后帝、群后）；後：前后、后面、后代", "群后/后妃义，取「后」"),
    "发": ("發 / 髮", "發：出发、发生、抒发、文章；髮：头发、须发", "视语境"),
    "云": ("雲 / 云", "雲：云彩、云雾；云：言说（如「子曰诗云」）", "唐诗中多为云气义，取「雲」"),
    "里": ("裏 / 里", "裏：里面、内里；里：乡里、里程、邻里", "内里义，取「裏」"),
    "面": ("面 / 麵", "面：面目、方面、表面；麵：面粉、面条", "方面/表面义，取「面」"),
    "松": ("松 / 鬆", "松：松树；鬆：松弛、松软", "松树义，取「松」"),
    "谷": ("谷 / 穀", "谷：山谷；穀：五谷、谷物", "视语境"),
    "帘": ("帘 / 簾", "帘：酒家望旗；簾：门帘、帘幕", "视语境"),
    "罗": ("羅 / 囉", "羅：罗网、罗绮、包罗；囉：囉嗦", "取「羅」"),
    "几": ("几 / 幾", "几：几案；幾：幾何、几个、几乎", "几多义，取「幾」"),
    "卷": ("卷 / 捲", "卷：书卷、卷宗；捲：捲起、席捲", "视语境"),
    "征": ("征 / 徵", "征：征伐、长征、行旅；徵：征召、征候、徵求", "征旆/行旅义，取「征」"),
    "御": ("御 / 禦", "御：驾驭、御用、御驾、君临；禦：抵御、防禦", "君临义，取「御」"),
    "干": ("干 / 乾 / 幹", "干：干犯、干系；乾：干燥、乾枯；幹：树干、才干", "视语境"),
    "须": ("须 / 鬚", "须：必须、须要；鬚：胡须", "视语境"),
    "叶": ("叶 / 葉", "叶：叶韵（协音）；葉：树叶、篇章", "树叶/花叶义，取「葉」"),
    "志": ("志 / 誌", "志：志向、心志；誌：标记、记誌", "视语境"),
    "朱": ("朱 / 硃", "朱：朱红；硃：朱砂", "视语境"),
    "注": ("注 / 註", "注：灌注、注入；註：注释、註解", "视语境"),
    "雕": ("雕 / 琱", "雕：雕刻、雕鹗；琱：玉饰琱琢", "视语境"),
    "斗": ("斗 / 鬥", "斗：斗宿、斗勺、星斗；鬥：争斗、鬥殴", "星斗义，取「斗」"),
    "表": ("表 / 錶", "表：外表、表章；錶：钟表、錶计", "外表义，取「表」"),
    "咸": ("咸 / 鹹", "咸：皆、都；鹹：鹹淡", "视语境"),
    "准": ("准 / 準", "准：准许、批准（古多作準）；準：準则、準确", "视语境"),
}


def pick(poems, titles):
    if not titles:
        return poems
    want = [t.strip() for t in titles.split(",") if t.strip()]
    res = []
    for t in want:
        hit = [x for x in poems if x["title"] == t or x["title"].startswith(t)]
        res.extend(hit[:1])
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("poems")
    ap.add_argument("--titles", default="")
    ap.add_argument("out", nargs="?")
    args = ap.parse_args()

    poems = json.loads(pathlib.Path(args.poems).read_text(encoding="utf-8"))
    sel = pick(poems, args.titles)
    cc = OpenCC("s2t")

    lines = ["# 推荐选稿 繁简对照稿（待核原文）\n",
             "> 简体原文据 PDF 文本层；繁体由 OpenCC(s2t) 转写，**一简多繁字须按语境人工核定**。\n",
             "> 底稿存在 OCR 缺字，定稿前回原 PDF 页面核对。\n"]

    for x in sel:
        auth = x["author"] or x["poet_note"] or "（待考）"
        simp = x["body"].strip()
        trad = cc.convert(simp)
        sp = [c for c in simp if HAN.match(c)]
        tp = [c for c in trad if HAN.match(c)]
        pairs = [(a, b) for a, b in zip(sp, tp) if a != b]
        amb = {ch: AMBIG[ch] for ch in sp if ch in AMBIG}

        lines.append(f"\n## [p{x['page']}] {x['title']}｜{auth}\n")
        lines.append(f"- **简体**：{simp}")
        lines.append(f"- **繁体**：{trad}")
        if pairs:
            diff = "，".join(f"{a}→{b}" for a, b in pairs)
            lines.append(f"- 简繁不同字：{diff}")
        if amb:
            lines.append("- **一简多繁核定**：")
            for ch, (opt, desc, guess) in amb.items():
                lines.append(f"  - `{ch}` → {opt}；{desc}；**初判：{guess}**，定稿复核")
        else:
            lines.append("- 本篇无命中的一简多繁字。")

    out = pathlib.Path(args.out) if args.out else pathlib.Path("繁简对照稿.md")
    out.write_text("\n".join(lines), encoding="utf-8")
    print("对照篇目:", len(sel))
    print(f"trad -> {out}")


if __name__ == "__main__":
    main()
