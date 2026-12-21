import re

import bleach
import markdown as markdown_library

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()

ALLOWED_TAGS = {
    "a", "abbr", "blockquote", "br", "code", "dd", "del", "div", "dl", "dt",
    "em", "h1", "h2", "h3", "h4", "h5", "h6", "hr", "i", "img", "input", "li",
    "ol", "p", "pre", "s", "strong", "sub", "sup", "table", "tbody", "td",
    "th", "thead", "tr", "ul",
}
ALLOWED_ATTRIBUTES = {
    "*": ["class", "id"],
    "a": ["href", "title"],
    "abbr": ["title"],
    "img": ["src", "alt", "title", "width", "height"],
    "input": ["type", "checked", "disabled"],
    "td": ["align"],
    "th": ["align"],
}
MARKDOWN_EXTENSIONS = [
    "abbr",
    "attr_list",
    "def_list",
    "footnotes",
    "tables",
    "sane_lists",
    "pymdownx.superfences",
    "pymdownx.tilde",
    "pymdownx.tasklist",
]


def _sanitize(rendered, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES):
    return bleach.clean(
        rendered,
        tags=tags,
        attributes=attributes,
        protocols={"http", "https", "mailto"},
        strip=True,
        strip_comments=True,
    )


def _render_markdown(value, toc_prefix=None):
    extensions = list(MARKDOWN_EXTENSIONS)
    extension_configs = {}
    if toc_prefix:
        extensions.append("toc")

        def prefixed_slugify(value, separator):
            slug = re.sub(r"[^\w-]+", separator, value.lower()).strip(separator)
            return f"{toc_prefix}-{slug}" if slug else toc_prefix

        extension_configs["toc"] = {"slugify": prefixed_slugify, "permalink": False}

    renderer = markdown_library.Markdown(
        extensions=extensions,
        extension_configs=extension_configs,
        output_format="html5",
    )
    rendered = renderer.convert(str(escape(value or "")))
    cleaned = _sanitize(rendered)
    toc = ""
    if toc_prefix and renderer.toc:
        toc = _sanitize(
            renderer.toc,
            tags={"div", "ul", "li", "a"},
            attributes={"*": ["class"], "a": ["href", "title"]},
        )
    return mark_safe(cleaned), mark_safe(toc)


@register.filter
def markdown(value):
    rendered, _ = _render_markdown(value)
    return rendered


@register.simple_tag
def wiki_markdown(value, page_id):
    rendered, toc = _render_markdown(value, f"wiki-{page_id}")
    return {"content": rendered, "toc": toc}
