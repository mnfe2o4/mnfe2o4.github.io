"""Build the existing article cards and their tables of contents from Markdown."""

import json
import re
from datetime import date
from html import escape
from pathlib import Path

from markdown_it import MarkdownIt


SOURCES = Path(__file__).resolve().parents[1] / "content" / "articles"


def _inline_math(state, silent):
    """Keep TeX out of Markdown's escape, emphasis and HTML parsing rules."""
    if state.src[state.pos] != "$":
        return False
    end = state.src.find("$", state.pos + 1, state.posMax)
    while end != -1 and state.src[end - 1] == "\\":
        end = state.src.find("$", end + 1, state.posMax)
    if end <= state.pos + 1 or "\n" in state.src[state.pos:end]:
        return False
    if not silent:
        token = state.push("text", "", 0)
        token.content = r"\(" + state.src[state.pos + 1:end] + r"\)"
    state.pos = end + 1
    return True


def _display_math(state, start, end, silent):
    def marker(line):
        return state.src[state.bMarks[line] + state.tShift[line]:state.eMarks[line]].strip() == "$$"

    if state.is_code_block(start) or not marker(start):
        return False
    if silent:
        return True
    closing = next((i for i in range(start + 1, end) if marker(i)), None)
    if closing is None:
        raise ValueError(f"未闭合的 $$ 公式，正文第 {start + 1} 行")
    tex = state.getLines(start + 1, closing, state.blkIndent, False)
    token = state.push("html_block", "", 0)
    token.content = f'<p class="math-block">\\[\n{escape(tex)}\n\\]</p>\n'
    state.line = closing + 1
    return True


def _parser(math):
    # The source files are authored in the repo. Raw HTML keeps figure grids
    # and custom captions available without adding a second templating syntax.
    md = MarkdownIt("commonmark", {"html": True}).enable("table")
    if math:
        md.inline.ruler.before("escape", "inline_math", _inline_math)
        md.block.ruler.before("fence", "display_math", _display_math, {"alt": ["paragraph"]})
    md.renderer.rules["table_open"] = lambda *_: '<div class="table-scroll"><table>\n'
    md.renderer.rules["table_close"] = lambda *_: "</table></div>\n"
    return md


def _heading(source, used):
    """Preserve legacy #section-1 links. Optional {#id} pins unnumbered titles."""
    label = re.match(r"^\[([^\]]+)\]\s+", source)
    if label:
        source = source[label.end():]
    pinned = re.search(r"\s+\{#([a-zA-Z][\w-]*)\}$", source)
    if pinned:
        source, anchor = source[:pinned.start()], pinned[1]
        if anchor in used:
            raise ValueError(f"重复章节锚点 #{anchor}")
    else:
        number = re.match(r"^(\d+(?:\.\d+)*)\.?(?:\s|$)", source)
        slug = number[1].replace(".", "-") if number else re.sub(r"[^\w-]+", "-", source).strip("-")
        base = "section-" + (slug or "title")
        anchor = base
        index = 2
        while anchor in used:
            anchor = f"{base}-{index}"
            index += 1
    used.add(anchor)
    return label[1] if label else "章节内容", source, anchor


def render_body(source, math=True):
    md = _parser(math)
    env = {}
    tokens = md.parse(source, env)
    used = {"main-content"}
    cards, toc = [], []
    section, heading, start = None, "", 0
    for index, token in enumerate(tokens):
        if token.type in {"bullet_list_open", "ordered_list_open"}:
            token.attrSet("class", "feature-list")
        if token.type == "inline":
            for child in token.children or []:
                if child.type == "link_open" and child.attrGet("href").startswith(("https:", "http:")):
                    child.attrSet("target", "_blank")
                    child.attrSet("rel", "noreferrer")
        if token.type != "heading_open" or token.level:
            continue
        if token.tag == "h1":
            raise ValueError("标题由元数据 title 提供，正文请从 ## 开始")

        inline = tokens[index + 1]
        label, title, anchor = _heading(inline.content, used)
        inline.children = md.parseInline(title, env)[0].children
        # No nested links in the TOC, even for Markdown links in a heading.
        caption = escape("".join(t.content for t in inline.children if t.type in {"text", "code_inline"}))
        if anchor != "intro":
            toc.append(f'<li class="toc-{token.tag}"><a href="#{anchor}">{caption}</a></li>')
        if token.tag == "h2":
            if index > start or heading:
                cards.append((section, heading, tokens[start:index]))
            section = anchor
            heading = (
                '<div class="section-heading">'
                f'<p class="section-label">{escape(label)}</p>'
                f'<h2>{md.renderInline(title, env)}</h2></div>\n'
            )
            start = index + 3  # heading_open, inline, heading_close
        else:
            token.attrSet("id", anchor)
    cards.append((section, heading, tokens[start:]))

    contents = ""
    if len(toc) > 1:
        contents = (
            '<details class="article-toc"><summary>文章目录</summary>'
            '<nav aria-label="文章目录"><ul>\n' + "\n".join(toc) + "\n</ul></nav></details>\n"
        )
    body = ['<article class="article-shell">']
    for i, (section, heading, parts) in enumerate(cards):
        attr = f' id="{section}"' if section else ""
        content = md.renderer.render(parts, md.options, env)
        if i == 0:
            content = content + contents if section in (None, "intro") else contents + content
        body.append(f'<section class="card"{attr}>\n{heading}{content}</section>')
    body.append(
        '<section class="card"><div class="section-heading">'
        '<p class="section-label">回到首页</p><h2>继续浏览其他内容</h2></div>'
        '<p><a class="text-link" href="../index.html">返回首页</a></p></section>\n</article>'
    )
    return "\n".join(body)


def _article(path):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", path.stem):
        raise ValueError("文件名仅使用小写英文字母、数字、下划线和连字符")
    source = path.read_text(encoding="utf-8-sig")
    header = re.match(r"---\n(.*?)\n---\n(.+)\Z", source, re.DOTALL)
    if not header or not header[2].strip():
        raise ValueError("需要以两行 --- 围住 JSON 元数据，随后写正文")
    meta = json.loads(header[1])
    if not isinstance(meta, dict):
        raise ValueError("元数据必须为 JSON 对象")
    for key in ("title", "category", "date", "description"):
        if not isinstance(meta.get(key), str) or not meta[key].strip():
            raise ValueError(f"缺少 {key} 或格式错误")
    if date.fromisoformat(meta["date"]).isoformat() != meta["date"]:
        raise ValueError("日期需为 YYYY-MM-DD")
    meta.setdefault("math", False)
    meta.setdefault("order", 0)
    meta.setdefault("tags", [])
    if type(meta["math"]) is not bool or type(meta["order"]) is not int:
        raise ValueError("math 需为布尔值，order 需为整数")
    if not isinstance(meta["tags"], list) or not all(isinstance(t, str) and t.strip() for t in meta["tags"]):
        raise ValueError("tags 需为字符串数组")
    defaults = {
        "card_title": meta["title"], "meta_description": meta["description"],
        "intro": meta["description"], "status": "已发布", "eyebrow": meta["category"],
    }
    for key, value in defaults.items():
        if not isinstance(meta.setdefault(key, value), str):
            raise ValueError(f"{key} 需为字符串")
    return {**meta, "slug": path.stem, "body": render_body(header[2], meta["math"])}


def load_articles(directory=SOURCES):
    """Return published sources in homepage order, newest first for equal order."""
    articles = []
    for path in sorted(directory.glob("*.md")):
        try:
            articles.append(_article(path))
        except ValueError as exc:
            raise ValueError(f"{path.name}: {exc}") from exc
    articles.sort(key=lambda item: item["date"], reverse=True)
    articles.sort(key=lambda item: item["order"])
    return articles
