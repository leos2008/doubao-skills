# -*- coding: utf-8 -*-
"""把筛查清单 / 繁简对照稿 Markdown 合成为带目录页与书签大纲的 PDF。

用法:
    python build_pdf.py <input.md> [input2.md ...] --out <out.pdf> [--title "标题"]

特性:
    - 首页封面 + 目录页（章节标题 + 页码），正文书签大纲可在 PDF 阅读器侧栏跳转。
    - 嵌入中文字体（微软雅黑 / 黑体兜底），支持标题、段落、列表、引用、表格。
    - 仅依赖 pymupdf。

依赖: pymupdf  (python -m pip install pymupdf)
"""
import argparse
import pathlib
import re
import datetime

try:
    import pymupdf
except ImportError:
    raise SystemExit("缺少 pymupdf，请先运行: python -m pip install pymupdf")

# ---- 版面常量 ----
PAGE_W, PAGE_H = 595, 842          # A4, pt
MARGIN = 56
CONTENT_W = PAGE_W - MARGIN * 2
LINE_RATIO = 1.5
FONT_REG = [r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf"]
FONT_BOLD = [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\simhei.ttf"]

SZ = {"h1": 22, "h2": 16, "h3": 13, "body": 10.5, "list": 10.5,
      "table": 9, "quote": 10, "toc": 11}


def first_existing(paths):
    for p in paths:
        if pathlib.Path(p).exists():
            return p
    return paths[0]


def clean_inline(text: str) -> str:
    """剥离 **加粗**、`代码`、链接残留等行内标记，保留文字。"""
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return text.strip()


# ---- Markdown 解析 ----
def parse_md(paths):
    blocks = []
    for path in paths:
        lines = pathlib.Path(path).read_text(encoding="utf-8").splitlines()
        i = 0
        while i < len(lines):
            ln = lines[i].rstrip()
            if not ln.strip():
                i += 1
                continue
            # 表格块
            if ln.lstrip().startswith("|"):
                rows = []
                while i < len(lines) and lines[i].lstrip().startswith("|"):
                    cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                    if not re.fullmatch(r"[\s:\-|]+", "|".join(cells)):  # 跳过分隔行
                        rows.append(cells)
                    i += 1
                if rows:
                    blocks.append({"type": "table", "rows": rows})
                continue
            m = re.match(r"^(#{1,3})\s+(.*)$", ln)
            if m:
                blocks.append({"type": "heading", "level": len(m.group(1)),
                               "text": clean_inline(m.group(2))})
                i += 1
                continue
            if ln.lstrip().startswith(">"):
                blocks.append({"type": "quote", "text": clean_inline(ln.lstrip()[1:])})
                i += 1
                continue
            m = re.match(r"^\s*[-*]\s+(.*)$", ln)
            if m:
                blocks.append({"type": "list", "text": clean_inline(m.group(1))})
                i += 1
                continue
            # 普通段落（合并后续非特殊行）
            para = [clean_inline(ln)]
            i += 1
            while i < len(lines):
                nxt = lines[i].rstrip()
                if (not nxt.strip() or re.match(r"^(#{1,3}\s|>|[-*]\s|\|)", nxt.lstrip())):
                    break
                para.append(clean_inline(nxt))
                i += 1
            blocks.append({"type": "para", "text": " ".join(para)})
    return blocks


# ---- 排版引擎 ----
class Renderer:
    def __init__(self, doc, title):
        self.doc = doc
        self.title = title
        self.page = None
        self.y = 0
        self.toc = []
        self.font_reg = first_existing(FONT_REG)
        self.font_bold = first_existing(FONT_BOLD)
        self.new_page()

    def new_page(self):
        self.page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        self.y = MARGIN

    def ensure_font(self, bold=False):
        f = self.font_bold if bold else self.font_reg
        name = "MSYHB" if bold else "MSYH"
        self.page.insert_font(fontname=name, fontfile=f)
        return name

    def need(self, h):
        if self.y + h > PAGE_H - MARGIN:
            self.new_page()

    @staticmethod
    def _char_w(ch, size):
        return size if ord(ch) > 0x2E7F else size * 0.52

    def wrap(self, text, size, max_w):
        lines, cur, w = [], "", 0.0
        for ch in text:
            cw = self._char_w(ch, size)
            if w + cw > max_w and cur:
                lines.append(cur)
                cur, w = ch, cw
            else:
                cur += ch
                w += cw
        if cur:
            lines.append(cur)
        return lines or [""]

    def text_width(self, text, size):
        return sum(self._char_w(ch, size) for ch in text)

    def heading(self, level, text):
        size = SZ[f"h{level}"]
        self.need(size * LINE_RATIO + 10)
        self.y += 6 if level == 1 else 4
        font = self.ensure_font(bold=True)
        self.toc.append([level, text, self.page.number + 1])
        for line in self.wrap(text, size, CONTENT_W):
            self.need(size * LINE_RATIO)
            self.page.insert_text((MARGIN, self.y + size), line,
                                  fontname=font, fontsize=size, color=(0.17, 0.15, 0.14))
            self.y += size * LINE_RATIO
        self.y += 4

    def para(self, text, size=SZ["body"], bold=False, indent=0, color=(0.29, 0.26, 0.22)):
        font = self.ensure_font(bold=bold)
        for line in self.wrap(text, size, CONTENT_W - indent):
            self.need(size * LINE_RATIO)
            self.page.insert_text((MARGIN + indent, self.y + size), line,
                                  fontname=font, fontsize=size, color=color)
            self.y += size * LINE_RATIO

    def list_item(self, text):
        self.para("• " + text, size=SZ["list"], indent=14)

    def quote(self, text):
        self.para(text, size=SZ["quote"], color=(0.43, 0.40, 0.36))

    def table(self, rows):
        ncol = max(len(r) for r in rows)
        col_w = CONTENT_W / ncol
        size = SZ["table"]
        for ri, row in enumerate(rows):
            row = row + [""] * (ncol - len(row))
            cell_lines = [self.wrap(c, size, col_w - 8) for c in row]
            row_h = max(len(l) for l in cell_lines) * size * LINE_RATIO + 6
            self.need(row_h)
            x = MARGIN
            head = ri == 0
            font = self.ensure_font(bold=head)
            for ci, lines in enumerate(cell_lines):
                yy = self.y
                for ln in lines:
                    self.page.insert_text((x + 4, yy + size), ln, fontname=font,
                                          fontsize=size,
                                          color=(0.17, 0.15, 0.14) if head else (0.29, 0.26, 0.22))
                    yy += size * LINE_RATIO
                x += col_w
            self.y += row_h
            # 表格分隔线
            self.page.draw_line((MARGIN, self.y), (MARGIN + CONTENT_W, self.y),
                                color=(0.92, 0.87, 0.79), width=0.6)

    def render(self, blocks):
        for b in blocks:
            if b["type"] == "heading":
                self.heading(b["level"], b["text"])
            elif b["type"] == "para":
                self.para(b["text"])
            elif b["type"] == "list":
                self.list_item(b["text"])
            elif b["type"] == "quote":
                self.quote(b["text"])
            elif b["type"] == "table":
                self.table(b["rows"])

    # ---- 封面与目录 ----
    def cover(self):
        pg = self.doc.new_page(pno=0, width=PAGE_W, height=PAGE_H)
        pg.insert_font(fontname="MSYHB", fontfile=self.font_bold)
        pg.insert_font(fontname="MSYH", fontfile=self.font_reg)
        yy = PAGE_H * 0.36
        for line in self.wrap(self.title, 26, CONTENT_W):
            pg.insert_text((MARGIN, yy), line, fontname="MSYHB", fontsize=26,
                           color=(0.17, 0.15, 0.14))
            yy += 34
        sub = f"生成于 {datetime.date.today().isoformat()}"
        pg.insert_text((MARGIN, yy + 18), sub, fontname="MSYH", fontsize=11,
                       color=(0.43, 0.40, 0.36))

    def toc_page(self, offset):
        pg = self.doc.new_page(pno=1, width=PAGE_W, height=PAGE_H)
        pg.insert_font(fontname="MSYHB", fontfile=self.font_bold)
        pg.insert_font(fontname="MSYH", fontfile=self.font_reg)
        y = MARGIN
        pg.insert_text((MARGIN, y + 20), "目 录", fontname="MSYHB", fontsize=20,
                       color=(0.17, 0.15, 0.14))
        y += 50
        for level, title, page in self.toc:
            if level > 2:
                continue
            indent = 0 if level == 1 else 18
            size = SZ["toc"]
            pg.insert_text((MARGIN + indent, y + size), title,
                           fontname="MSYHB" if level == 1 else "MSYH", fontsize=size,
                           color=(0.17, 0.15, 0.14))
            pg.insert_text((MARGIN + CONTENT_W - 30, y + size), str(page + offset),
                           fontname="MSYH", fontsize=size, color=(0.29, 0.26, 0.22))
            y += size * LINE_RATIO + 6
            if y > PAGE_H - MARGIN:
                pg = self.doc.new_page(pno=pg.number + 1)
                pg.insert_font(fontname="MSYH", fontfile=self.font_reg)
                y = MARGIN


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="选文筛查报告")
    args = ap.parse_args()

    blocks = parse_md([pathlib.Path(p) for p in args.inputs])
    doc = pymupdf.open()
    r = Renderer(doc, args.title)
    r.render(blocks)

    offset = 2  # 封面 + 目录两页插在正文之前
    r.cover()
    r.toc_page(offset)
    doc.set_toc([[l, t, p + offset] for l, t, p in r.toc])

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.subset_fonts()  # 嵌入字体子集化，避免打包全集中文字体
    doc.save(str(out), garbage=4, deflate=True)
    doc.close()
    print(f"PDF -> {out}（目录条目 {len(r.toc)}）")


if __name__ == "__main__":
    main()
