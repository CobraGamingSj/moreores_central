import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def markdown(value):
    tick = chr(96)
    text = str(escape(value or ""))
    lines = text.splitlines()
    output = []
    list_type = None
    for line in lines:
        match = re.match(r"^\s*[-*]\s+(.*)$", line)
        kind = "ul"
        if not match:
            match = re.match(r"^\s*\d+\.\s+(.*)$", line)
            kind = "ol"
        if match:
            if list_type != kind:
                if list_type:
                    output.append(f"</{list_type}>")
                output.append(f"<{kind}>")
                list_type = kind
            output.append(f"<li>{match.group(1)}</li>")
            continue
        if list_type:
            output.append(f"</{list_type}>")
            list_type = None
        if not line.strip():
            continue
        code_pattern = re.escape(tick) + r"([^" + re.escape(tick) + r"]+)" + re.escape(tick)
        line = re.sub(code_pattern, r"<code>\1</code>", line)
        line = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", line)
        line = re.sub(r"\*(.+?)\*", r"<em>\1</em>", line)
        heading = re.match(r"^(#{1,3})\s+(.*)$", line)
        if heading:
            level = len(heading.group(1))
            output.append(f"<h{level}>{heading.group(2)}</h{level}>")
        else:
            output.append(f"<p>{line}</p>")
    if list_type:
        output.append(f"</{list_type}>")
    return mark_safe("\n".join(output))
