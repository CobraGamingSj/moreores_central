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


@register.filter
def markdown(value):
    source = str(escape(value or ""))
    rendered = markdown_library.markdown(
        source,
        extensions=[
            "abbr",
            "attr_list",
            "def_list",
            "footnotes",
            "tables",
            "sane_lists",
            "pymdownx.superfences",
            "pymdownx.tilde",
            "pymdownx.tasklist",
        ],
        output_format="html5",
    )
    cleaned = bleach.clean(
        rendered,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols={"http", "https", "mailto"},
        strip=True,
        strip_comments=True,
    )
    return mark_safe(cleaned)
