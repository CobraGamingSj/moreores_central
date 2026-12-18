from django import template

register = template.Library()


@register.inclusion_tag("tracker/author_avatar.html")
def author_avatar(account, name):
    return {"account": account, "name": name or "Guest"}
