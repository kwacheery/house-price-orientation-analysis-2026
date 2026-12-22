#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 project_report.md 构建成 Word 风格的 PDF。

流程：
  1. Python-Markdown 转 HTML（表格、围栏代码、原始 HTML）；
  2. 注入 Word 风格 CSS：A4、宋体正文、黑体标题、楷体图注、
     正文首行缩进 2 字符、标题/图表分页控制；
  3. 图片内联为 base64，生成自包含 HTML；
  4. Edge/Chrome 无头打印 PDF（不带头尾）；
  5. 从 PDF 文本中计算各标题实际页码，回写 Markdown 目录；
  6. 用 pypdf + fpdf2 在页脚盖页码。

依赖：markdown、pypdf、fpdf2；本机需安装 Edge 或 Chrome。
用法：
    python scripts/build_report_pdf.py
"""

from __future__ import annotations

import base64
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import markdown
from fpdf import FPDF
from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parents[1]
MD_PATH = ROOT / "project_report.md"
OUT_DIR = ROOT / "reports"
HTML_PATH = OUT_DIR / "project_report.html"
RAW_PDF = OUT_DIR / "_project_report_raw.pdf"
PDF_PATH = OUT_DIR / "project_report.pdf"
ROOT_PDF = ROOT / "project_report.pdf"

# 需要在目录中回填页码的一级标题
TOC_LABELS = [
    "摘要",
    "1 引言",
    "2 数据采集与合规",
    "3 数据预处理与特征工程（核心）",
    "4 模型构建与评估",
    "5 可视化展示",
    "6 总结与展望",
    "参考文献",
    "附录",
]

CSS = r"""
@page {
  size: A4;
  margin: 2.54cm 3.17cm;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  font-family: "SimSun", "宋体", "Songti SC", "Droid Sans Fallback", serif;
  font-size: 10.5pt;
  line-height: 1.3;
  color: #000;
  text-align: justify;
}
body > h1:first-child {
  margin-top: 110pt;
}
h1 {
  font-family: "SimHei", "黑体", "Heiti SC", "Droid Sans Fallback", sans-serif;
  font-size: 18pt;
  font-weight: bold;
  text-align: center;
  margin: 0 0 22pt;
  page-break-after: avoid;
}
h2 {
  font-family: "SimHei", "黑体", "Heiti SC", "Droid Sans Fallback", sans-serif;
  font-size: 16pt;
  font-weight: bold;
  margin: 18pt 0 8pt;
  page-break-after: avoid;
}
h3 {
  font-family: "SimHei", "黑体", "Heiti SC", "Droid Sans Fallback", sans-serif;
  font-size: 14pt;
  font-weight: bold;
  margin: 12pt 0 6pt;
  page-break-after: avoid;
}
p {
  margin: 0 0 4pt;
  text-indent: 2em;
  text-align: justify;
}
p.nojustify, li.nojustify {
  text-align: left;
}
p.caption {
  font-family: "KaiTi", "楷体", "Kaiti SC", "LXGW ZhenKai Slab GB", serif;
  font-size: 10pt;
  text-align: center;
  text-indent: 0;
  margin: 3pt 0 6pt;
  page-break-before: avoid;
}
p.caption.table-caption {
  margin: 8pt 0 3pt;
  page-break-before: auto;
  page-break-after: avoid;
}
blockquote {
  margin: 8pt 0;
  padding: 0;
  border: none;
}
blockquote p {
  text-indent: 0;
}
blockquote.title-author {
  margin: 42pt 0 0;
  text-align: center;
}
blockquote.title-author p {
  text-align: center;
  text-indent: 0;
  margin: 0 0 8pt;
  line-height: 2;
}
ul, ol {
  margin: 4pt 0 8pt 0;
  padding-left: 2em;
}
li {
  text-indent: 0;
  margin: 2pt 0;
  text-align: left;
}
table {
  border-collapse: collapse;
  width: 100%;
  margin: 6pt 0 10pt;
  font-size: 10pt;
  page-break-inside: avoid;
}
table.toc {
  width: 100%;
  margin: 12pt 0 0;
  font-size: 12pt;
}
table.toc td {
  border: none;
  padding: 0;
  font-size: 12pt;
  line-height: 2.2;
  vertical-align: bottom;
}
table.toc td.toc-title {
  white-space: nowrap;
}
table.toc td.toc-dots {
  width: 100%;
  padding: 0 4pt;
  vertical-align: baseline;
}
span.toc-leader {
  display: inline-block;
  width: 100%;
  height: 0;
  border-bottom: 1px dotted #555;
}
table.toc td.toc-page {
  text-align: right;
  white-space: nowrap;
  padding-left: 4pt;
}
th, td {
  border: 1px solid #000;
  padding: 2pt 4pt;
  text-indent: 0;
  vertical-align: middle;
}
th {
  background: #f2f2f2;
  font-family: "SimHei", "黑体", "Heiti SC", "Droid Sans Fallback", sans-serif;
  font-weight: normal;
  text-align: center;
}
td { text-align: left; }
img {
  max-width: 100%;
  max-height: 7cm;
  display: block;
  margin: 8pt auto 2pt;
  page-break-after: avoid;
}
code {
  font-family: Consolas, "Courier New", "Maple Mono NL NF CN", monospace;
  font-size: 9.5pt;
  background: #f2f2f2;
  padding: 0 2pt;
}
pre {
  background: #f7f7f7;
  border: 1px solid #ccc;
  padding: 5pt;
  font-size: 8pt;
  line-height: 1.2;
  white-space: pre-wrap;
  page-break-inside: avoid;
}
pre code { background: none; padding: 0; }
strong { font-weight: bold; }
hr { display: none; }
"""

# Linux 下系统没有宋体/黑体/楷体，且 fontconfig 会把它们映射到 Noto CJK，
# 打印后 ToUnicode 会把部分汉字写成康熙部首导致文本无法检索；改用可正常提取的字体。
LINUX_CSS = r"""
body, p, li, td, h1, h2, h3, th {
  font-family: "Droid Sans Fallback", sans-serif;
}
p.caption { font-family: "LXGW ZhenKai Slab GB", serif; }
code, pre { font-family: "Maple Mono NL NF CN", monospace; }
"""


def find_browser() -> str:
    """返回可用的 Chromium 内核浏览器路径。"""
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    for name in ("msedge", "chrome", "google-chrome"):
        found = shutil.which(name)
        if found:
            return found
    raise FileNotFoundError("未找到 Edge 或 Chrome，无法打印 PDF")


def inline_images(html: str) -> str:
    """把 <img src="相对路径"> 替换为 base64 内联，保证 HTML 自包含。"""

    def repl(match: re.Match[str]) -> str:
        tag = match.group(0)
        src_match = re.search(r'src="([^"]+)"', tag)
        if not src_match:
            return tag
        src = src_match.group(1)
        if src.startswith("data:"):
            return tag
        asset = (ROOT / src).resolve()
        if not asset.exists():
            return tag
        mime = "image/png" if asset.suffix.lower() == ".png" else "image/jpeg"
        encoded = base64.b64encode(asset.read_bytes()).decode("ascii")
        return tag.replace(src, f"data:{mime};base64,{encoded}")

    return re.sub(r"<img\b[^>]*>", repl, html)


TOC_ITEM = re.compile(r"<li>(.+?) …+ (\d+)</li>")


def _toc_table(match: re.Match[str]) -> str:
    """把目录列表转成“标题 + 点线 + 右对齐页码”的表格。"""
    rows = []
    for item in TOC_ITEM.finditer(match.group(0)):
        label = item.group(1).strip()
        page = item.group(2)
        rows.append(
            f'<tr><td class="toc-title">{label}</td>'
            f'<td class="toc-dots"><span class="toc-leader"></span></td>'
            f'<td class="toc-page">{page}</td></tr>'
        )
    return '<table class="toc">' + "".join(rows) + "</table>"


CAPTION = re.compile(r"<p><strong>((?:图|表)\s*\d+)")


def _caption(match: re.Match[str]) -> str:
    """图注在图表下方，表题在表格上方，分两类控制分页。"""
    kind = "table-caption" if match.group(1).startswith("表") else "figure-caption"
    return f'<p class="caption {kind}"><strong>{match.group(1)}'


CODE_HEAVY = re.compile(r"<(p|li)>(.*?)</\1>", re.S)


def _nojustify(match: re.Match[str]) -> str:
    """代码片段多的段落改成左对齐，避免两端对齐拉开大空隙。"""
    tag, inner = match.group(1), match.group(2)
    if inner.count("<code>") >= 2:
        return f'<{tag} class="nojustify">{inner}</{tag}>'
    return match.group(0)


def postprocess(html: str) -> str:
    """补充图注、目录、封面作者块的 class，供 CSS 精确控制。"""
    # 图注 / 表注：**图 1** ... 或 **图 7 标题** ...
    html = CAPTION.sub(_caption, html)
    # 目录列表 -> 点线表格
    html = re.sub(r"(<h2>目录</h2>\s*)<ul>", r'\1<ul class="toc">', html)
    html = re.sub(r'<ul class="toc">.*?</ul>', _toc_table, html, flags=re.S)
    # 代码密集段落左对齐
    html = CODE_HEAVY.sub(_nojustify, html)
    # 封面作者块（第一个 blockquote）
    html = html.replace("<blockquote>", '<blockquote class="title-author">', 1)
    return html


def render_html(md_text: str) -> str:
    body = markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "sane_lists"],
        output_format="html5",
    )
    body = inline_images(body)
    body = postprocess(body)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="zh-CN"><head><meta charset="utf-8">'
        "<title>城市房价预测与朝向溢价分析——课程项目报告</title>"
        f"<style>{CSS}{'' if sys.platform == 'win32' else LINUX_CSS}</style>"
        f"</head><body>\n{body}\n</body></html>\n"
    )


def print_pdf(html_path: Path, pdf_path: Path, browser: str) -> None:
    if pdf_path.exists():
        pdf_path.unlink()
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--virtual-time-budget=15000",
        f"--print-to-pdf={pdf_path}",
        html_path.as_uri(),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not pdf_path.exists():
        raise RuntimeError("浏览器没有生成 PDF")


def page_texts(pdf_path: Path) -> list[str]:
    reader = PdfReader(str(pdf_path))
    return [page.extract_text() or "" for page in reader.pages]


def find_page_map(texts: list[str]) -> dict[str, int]:
    """从正文页（跳过封面与目录）中定位一级标题的实际页码。"""
    normalized = [re.sub(r"\s+", "", text) for text in texts]
    result: dict[str, int] = {}
    for label in TOC_LABELS:
        needle = re.sub(r"\s+", "", label)
        for index in range(2, len(normalized)):
            if needle in normalized[index]:
                result[label] = index + 1
                break
    return result


TOC_LINE = re.compile(r"^(- (.+?) …+ )(\d+)\s*$")


def update_toc(md_text: str, page_map: dict[str, int]) -> tuple[str, bool]:
    """按实际页码回写 Markdown 目录，返回 (新文本, 是否变化)。"""
    changed = False
    lines = []
    for line in md_text.splitlines():
        match = TOC_LINE.match(line)
        if match:
            label = match.group(2).strip()
            if label in page_map and int(match.group(3)) != page_map[label]:
                line = match.group(1) + str(page_map[label])
                changed = True
        lines.append(line)
    new_text = "\n".join(lines)
    if md_text.endswith("\n"):
        new_text += "\n"
    return new_text, changed


def stamp_page_numbers(raw_pdf: Path, out_pdf: Path) -> None:
    """在除封面外的每页页脚居中盖 '- N -' 页码。"""
    writer = PdfWriter(clone_from=str(raw_pdf))
    with tempfile.TemporaryDirectory() as tmp:
        for index, page in enumerate(writer.pages):
            if index > 0:
                width = float(page.mediabox.width) * 25.4 / 72.0
                height = float(page.mediabox.height) * 25.4 / 72.0
                overlay_path = Path(tmp) / f"overlay-{index}.pdf"
                overlay = FPDF(unit="mm", format=(width, height))
                overlay.set_margins(0, 0, 0)
                overlay.set_auto_page_break(False)
                overlay.add_page()
                overlay.set_font("Helvetica", size=9)
                overlay.set_text_color(90, 90, 90)
                overlay.set_y(-16)
                overlay.cell(0, 10, f"- {index + 1} -", align="C")
                overlay.output(str(overlay_path))
                page.merge_page(PdfReader(str(overlay_path)).pages[0])
    writer.add_metadata(
        {
            "/Title": "城市房价预测与朝向溢价分析——课程项目报告",
            "/Author": "蒙品华",
            "/Subject": "《数据预处理》课程项目报告",
        }
    )
    with open(out_pdf, "wb") as handle:
        writer.write(handle)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    md_text = MD_PATH.read_text(encoding="utf-8")
    browser = find_browser()

    HTML_PATH.write_text(render_html(md_text), encoding="utf-8")
    print_pdf(HTML_PATH, RAW_PDF, browser)

    page_map = find_page_map(page_texts(RAW_PDF))
    print("实际页码：", page_map)

    new_md, changed = update_toc(md_text, page_map)
    if changed:
        MD_PATH.write_text(new_md, encoding="utf-8")
        HTML_PATH.write_text(render_html(new_md), encoding="utf-8")
        print_pdf(HTML_PATH, RAW_PDF, browser)

    stamp_page_numbers(RAW_PDF, PDF_PATH)
    shutil.copyfile(PDF_PATH, ROOT_PDF)
    RAW_PDF.unlink(missing_ok=True)

    pages = len(PdfReader(str(PDF_PATH)).pages)
    print(f"已生成：{PDF_PATH}（{pages} 页）")
    print(f"已复制：{ROOT_PDF}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
