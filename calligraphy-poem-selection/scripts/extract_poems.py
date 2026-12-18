# -*- coding: utf-8 -*-
"""从电子书 PDF 抽取文本，清洗页眉/页脚/分隔线，输出行式底稿。

用法:
    python extract_poems.py <ebook.pdf> [out_raw.txt]

产物: 每行 `[p页码] 文本`，供 parse_grade.py 切分。
依赖: pymupdf  (pip install pymupdf)
"""
import re
import sys
import pathlib

try:
    import fitz  # pymupdf
except ImportError:
    sys.exit("缺少 pymupdf，请先运行: python -m pip install pymupdf")

# 页眉/页脚/分隔线规则；不同书可按需要在调用前覆盖这三个正则。
HEADER = re.compile(r"全唐诗\s*卷?\s*[二三四五六七八九十百千0-9]*")
SEP = re.compile(r"[—–\-—=]{6,}")
FOOT = re.compile(r"Green Apple Data Center")
NOISE = re.compile(r"^[!\"#\$%\^&\*\(\)\[\]\{\}~`;：:，。、？！\s]+")


def clean_line(line: str) -> str:
    line = line.strip()
    if not line or FOOT.search(line) or SEP.search(line):
        return ""
    if HEADER.search(line) and len(line) < 30:
        return ""
    line = NOISE.sub("", line)
    return re.sub(r"\s+", " ", line).strip()


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("用法: python extract_poems.py <ebook.pdf> [out_raw.txt]")

    src = pathlib.Path(sys.argv[1])
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_name("raw_clean.txt")

    doc = fitz.open(str(src))
    lines = []
    for pno, page in enumerate(doc, start=1):
        raw = page.get_text("text", sort=True)
        for ln in raw.splitlines():
            c = clean_line(ln)
            if c:
                lines.append(f"[p{pno}] {c}")

    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"pages: {doc.page_count}  lines: {len(lines)}  chars: {sum(len(x) for x in lines)}")
    print(f"raw -> {out}")


if __name__ == "__main__":
    main()
