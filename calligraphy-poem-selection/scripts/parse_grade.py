# -*- coding: utf-8 -*-
"""切分诗题—正文，归类体裁，统计字数/重复字，按情绪规则粗排分级。

用法:
    python parse_grade.py <raw_clean.txt> [--out-dir DIR] [--title "书名"]

产物:
    poems.json            每条: page/author/title/genre/dubious/body/hanzi/level/high/low/repeat
    候选清单-初筛.md      分类 + 高/中/低计数 + 机器初分口径注
"""
import argparse
import collections
import json
import pathlib
import re

PNO = re.compile(r"^\[p(\d+)\]\s*(.*)$")
PUNC = set("，。；？！、：:")
NOTE = re.compile(r"一作[^，。；]*|[（(][^）)]*[）)]|《[^》]*》")
LATIN = re.compile(r"[A-Za-z#&%$*]")

CATEGORIES = ("郊庙歌辞", "舞曲歌辞", "相和歌辞", "琴曲歌辞", "鼓吹曲辞", "横吹曲辞",
              "杂曲歌辞", "清商曲辞", "近代曲辞", "杂歌谣辞", "新乐府辞", "凯乐歌辞")
TITLE_TAIL = ("皇帝", "太子", "皇后", "夫人", "公主", "昭容", "妃", "嫔", "氏", "徽",
              "宗", "王", "公", "卿", "侯", "尹", "令", "君", "生")

# 情绪规则词典：规则粗排用，高优先级须人工复核。
HIGH = set("欣欢乐喜芳嘉晴春山水云月风花松鹤凤清明秀丽悠闲荣翠碧霞荷兰桂竹泉石舟烟光景登临望赏宴酬赠怀古幽柔温淳和朗")
LOW = set("愁悲哀怨泪泣孤独断肠憔悴亡丧葬嗟恨凄凉寂惘离伤叹惨")

YUEZHANG = re.compile(r"乐章")
SEQ_TITLE = re.compile(r"^第[一二三四五六七八九十百千0-9]+$")
HAN = re.compile(r"[一-鿿]")


def norm(t: str) -> str:
    t = t.strip()
    return re.sub(r'[\s!"?·\u3000]+$', "", t).strip()


def strip_note(s: str) -> str:
    return NOTE.sub("", s)


def is_title(t: str) -> bool:
    if not (2 <= len(t) <= 14):
        return False
    if any(c in t for c in PUNC) or "一作" in t or "(" in t or "（" in t:
        return False
    if re.search(r"[0-9]", t) or LATIN.search(t):
        return False
    if t.endswith(TITLE_TAIL) or t.startswith(("卷", "全唐诗")):
        return False
    return True


def is_yuezhang(title: str) -> bool:
    if YUEZHANG.search(title) or SEQ_TITLE.match(title):
        return True
    if len(title) <= 4 and title[-1] in "和顺神俎献飨彻酌":
        return True
    return False


def is_bio_line(t: str, nxt: str) -> bool:
    if not (2 <= len(t) <= 8) or any(c in t for c in PUNC):
        return False
    if t.startswith("同前"):
        return False
    if len(t) == 2 and t[0] == t[1]:
        return False
    if "，" not in nxt:
        return False
    if "诗一首" in nxt or re.search(r"诗\d+首", nxt):
        return True
    if "，字" in nxt or "，讳" in nxt:
        return True
    if nxt[0] in "妃后公主氏嫔君王侯子" and re.search(r"名|字|讳|生|官|封|赠|拜|擢", nxt):
        return True
    return False


def mood(body: str):
    h = sum(body.count(c) for c in HIGH)
    l = sum(body.count(c) for c in LOW)
    if l >= 1:
        level = "低"
    elif h >= 2:
        level = "高"
    else:
        level = "中"
    return level, h, l


def parse(rows):
    poems, cur, author, genre = [], None, "", "诗"
    pending_poet = ""
    for i, (pno, t) in enumerate(rows):
        if not t:
            continue
        if t.startswith("全唐诗") or re.fullmatch(r"卷[一二三四五六七八九十百千0-9]+", t):
            continue
        if t in CATEGORIES or "乐章" in t:
            genre = "歌辞乐章"
            continue
        bio_next = rows[i + 1][1] if i + 1 < len(rows) else ""
        if is_bio_line(t, bio_next):
            author = t
            genre = "诗"
            continue
        if genre == "诗" and t.endswith(TITLE_TAIL) and len(t) <= 5 and t != author:
            author = t
            continue
        if t.startswith("同前"):
            pending_poet = t[2:].strip()
            continue
        plain = not any(c in t for c in PUNC) and 2 <= len(t) <= 14
        is_t = is_title(t) or (genre == "歌辞乐章" and plain and not LATIN.search(t))
        if is_t:
            note = "".join(re.findall(r"《[^》]*》", t))
            pure = t
            if pending_poet:
                poet_note, pending_poet = pending_poet, ""
            else:
                poet_note = ""
            dubious = bool(LATIN.search(pure))
            g = "歌辞乐章" if is_yuezhang(pure) else genre
            cur = {"page": pno, "author": author, "poet_note": poet_note, "title": pure,
                   "note": note, "genre": g, "dubious": dubious, "body_lines": []}
            poems.append(cur)
        elif cur is not None:
            cur["body_lines"].append(t)

    out = []
    for p in poems:
        body_raw = " ".join(strip_note(x) for x in p["body_lines"])
        body = re.sub(r"\s+", "", body_raw)
        han = re.findall(HAN, body)
        cnt = collections.Counter(han)
        repeat = {ch: n for ch, n in cnt.items() if n >= 2}
        level, h, l = mood(body)
        out.append({
            "page": p["page"], "author": p["author"], "poet_note": p["poet_note"],
            "title": p["title"], "note": p["note"], "genre": p["genre"], "dubious": p["dubious"],
            "body": body_raw, "hanzi": len(han), "level": level, "high": h, "low": l,
            "repeat": dict(sorted(repeat.items(), key=lambda kv: -kv[1])),
        })
    return out


def write_md(out, book, md_path: pathlib.Path) -> None:
    by = collections.defaultdict(list)
    for x in out:
        by[(x["genre"], x["level"])].append(x)
    for g in by.values():
        g.sort(key=lambda x: (x["hanzi"], x["page"]))

    lines = [f"# 《{book}》 初筛候选清单（机器初分·待人工复核）\n",
             f"共 {len(out)} 条。\n",
             "> 情绪与重复字由规则粗排；高优先级须人工复核；正文已剥除「一作」校注与括号注。\n"]
    for genre, label in (("诗", "文人独立诗作"), ("歌辞乐章", "歌辞乐章（另列一类）")):
        tot = [x for x in out if x["genre"] == genre]
        lines.append(f"\n# {label}（{len(tot)}）\n")
        for lv in ("高", "中", "低"):
            g = by[(genre, lv)]
            lines.append(f"\n## {lv}优先级（{len(g)}）\n")
            for x in g:
                rep = "、".join(f"{k}×{v}" for k, v in list(x["repeat"].items())[:6]) or "—"
                auth = x["author"] or x["poet_note"] or "（待考）"
                flag = " ⚠存疑" if x["dubious"] else ""
                lines.append(f"- **[p{x['page']}] {x['title']}**｜{auth}｜{x['hanzi']}字｜重复字：{rep}{flag}")
    md_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--out-dir", default=".")
    ap.add_argument("--title", default="电子书")
    args = ap.parse_args()

    raw = pathlib.Path(args.raw)
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for ln in raw.read_text(encoding="utf-8").splitlines():
        m = PNO.match(ln)
        if m:
            rows.append((int(m.group(1)), norm(m.group(2))))

    out = parse(rows)
    (out_dir / "poems.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    write_md(out, args.title, out_dir / "候选清单-初筛.md")

    stat = collections.Counter((x["genre"], x["level"]) for x in out)
    print("poems:", len(out))
    for k, v in sorted(stat.items()):
        print(k, v)


if __name__ == "__main__":
    main()
