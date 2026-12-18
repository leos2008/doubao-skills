---
name: calligraphy-poem-selection
description: 面向书法投稿选文。上传征稿启事与诗集/电子书 PDF 后，解读征稿口径，抽取并切分诗文底稿，按重复字与情绪双标准规则分级，生成繁简对照与一简多繁核定提示，汇总推荐/备选/剔除清单，最终合成带目录页与书签大纲的 PDF 报告。用于帮选投稿诗文、整理繁简对照稿、按启事口径筛查篇目并导出 PDF；不用于改写原文或替代版权与作者判断。
---

# 书法选文筛查

## 概览

把「征稿启事 → 找书读稿 → 分级筛选 → 繁简标注 → 导出 PDF 报告」这套流程固化为可复用步骤。脚本负责抽取、切分、计数、规则分级、繁简转写与 PDF 合成；口径判断、情绪复核、一简多繁取字由人工（或助手结合语境）完成。

## 前置依赖

```bash
python -m pip install pymupdf opencc-python-reimplemented
```

## 五步流程

### 1. 读题：解读征稿启事
先从启事提取四类约束（口径维度见 `references/selection-criteria.md`）：
- 主题方向与内容导向（倡导的题材、基调）
- 内容要求（准确、连贯、完整、可识读）
- 版权规范（守法、落作者篇名）
- 规格要求（书体、尺寸、件数、字数、用印）

这些约束决定后续筛选题目的取向与长短取舍。

### 2. 读稿：抽取并切分诗文底稿
```bash
python scripts/extract_poems.py <ebook.pdf> [out_raw.txt]
python scripts/parse_grade.py <raw_clean.txt> --out-dir <out_dir> --title "书名"
```
- `extract_poems.py`：PDF 抽文本，清洗页眉/页脚/分隔线，输出行式底稿。
- `parse_grade.py`：切分诗题—正文，归类体裁（文人诗 / 歌辞乐章），统计字数与重复字，按情绪规则分级；输出 `poems.json` 与《候选清单-初筛.md》（含高/中/低计数）。

### 3. 分级：双标准规则粗排
- **重复字统计**：供章法安排与疏密呼应。
- **情绪分级**：高 / 中 / 低三档，规则词典在脚本 `HIGH` / `LOW` 常量中，可按项目调整。
- 规则只做初筛排序：**高优先级篇目须人工复核**，剔除四类与乐章另列口径见 `references/selection-criteria.md`。

### 4. 标注：繁简对照与歧义核定
```bash
python scripts/convert_traditional.py <poems.json> --titles "题名1,题名2" [out.md]
```
- OpenCC `s2t` 转写，逐字配对，命中一简多繁字列出义项与初判。
- 歧义字表与语境取字规则见 `references/traditional-disambiguation.md`；**一简多繁按语境人工核定**，脚本初判不定字。

### 5. 交付：合成带目录 PDF 报告
先按 `assets/checklist-template.md` 组织中间稿：推荐入选 / 备选（小瑕或中性，复核后可上调）/ 剔除说明（四类 + 乐章另列）/ 全量分级统计；繁简对照稿作为附篇。再用 `build_pdf.py` 把清单与对照稿合成一份 PDF：

```bash
python scripts/build_pdf.py <清单.md> [对照稿.md ...] --out <报告.pdf> --title "选文筛查报告"
```

- PDF 含封面、目录页（章节标题 + 页码）与书签大纲，阅读器侧栏可跳转；中文嵌入雅黑 / 黑体兜底。
- 中间稿 `*.md`、`poems.json` 仅作过程底稿，**最终交付物为合成后的 PDF**。
- 需要讲解动画时，再基于清单做竖屏 HTML（五步流程：读题→找书→读稿→分级→标注）。

## 产物约定

| 文件 | 阶段 | 来源脚本 | 内容 |
| ---- | ---- | -------- | ---- |
| `raw_clean.txt` | 中间底稿 | extract_poems.py | 行式抽取底稿，`[p页码] 文本` |
| `poems.json` | 中间底稿 | parse_grade.py | 每条：page/author/title/genre/dubious/body/hanzi/level/high/low/repeat |
| `候选清单-初筛.md` | 中间稿 | parse_grade.py | 分类 + 高/中/低计数 + 机器初分口径注 |
| `繁简对照稿.md` | 中间附篇 | convert_traditional.py | 简体/繁体 + 不同字 + 一简多繁核定提示 |
| **`选文筛查报告.pdf`** | **最终交付** | build_pdf.py | 封面 + 目录页 + 书签大纲，汇总清单与对照稿 |

## 红线

- 机器初分 ≠ 定稿：高优先级与最终入选均须人工复核。
- OCR / 排印层可能缺字、误字、串页；**定稿前回原 PDF 页面核对补全**。
- 歌辞乐章另列一类，不进文人诗候选。
- 一简多繁字按语境人工核定，不照搬单一繁体；存疑标「待核」，回原书与权威笺校本核对。
- 不删改作者与篇名，不冒用自撰身份；版权判断以法律与启事为准。
