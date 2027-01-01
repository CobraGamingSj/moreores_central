import importlib
import re

from django.db import migrations


# Keep the original guide as an unpublished copy so edits are never discarded.
SECTIONS = (
    ("Tier I gemstones", "tier-1-gemstones", "Tier I gemstones"),
    ("Gem Purifier", "gem-purifier", "Gem Purifier"),
    ("Tier II gemstones", "tier-2-gemstones", "Tier II gemstones"),
    ("Gem Crystallizer", "gem-crystallizer", "Gem Crystallizer"),
    ("Blocks and energy items", "blocks-and-energy-items", "Blocks and energy items"),
    ("Armor and tools", "armor-and-tools", "Armor and tools"),
    ("Other items and combat", "other-items-and-combat", "Other items and combat"),
    ("Jeweller, loot, and armor trims", "villagers-and-loot", "Villagers, loot, and armor trims"),
    ("Website announcements in game", "website-announcements-in-game", "Website announcements in game"),
)


def split_guide(apps, schema_editor):
    Page = apps.get_model("tracker", "WikiPage")
    pages = Page.objects.using(schema_editor.connection.alias)
    original = pages.filter(slug="moreores-central-guide").first()
    baseline = importlib.import_module("tracker.migrations.0009_publish_moreores_guide").WIKI_CONTENT

    def sections(content):
        parts = re.split(r"(?m)^##[ \t]+([^\r\n]+)\r?$", content)
        return parts[0].strip(), list(zip(parts[1::2], parts[2::2]))

    intro, current = sections(original.content if original else baseline)
    _, defaults = sections(baseline)
    by_heading = {heading.strip().casefold(): body.strip() for heading, body in current}
    default_bodies = {heading.strip().casefold(): body.strip() for heading, body in defaults}
    known = {heading.casefold() for heading, _, _ in SECTIONS}
    extra = [(heading, body.strip()) for heading, body in current if heading.strip().casefold() not in known]

    intro = re.sub(r"^#[ \t]+[^\r\n]+\s*", "", intro).strip()
    for heading, body in extra:
        intro += f"\n\n## {heading}\n\n{body}"
    if intro.strip():
        pages.get_or_create(
            slug="about-moreores",
            defaults={"title": "About MoreOres+", "content": intro.strip(), "display_order": 0, "is_published": True},
        )
    for order, (heading, slug, title) in enumerate(SECTIONS, start=1):
        body = by_heading.get(heading.casefold()) or default_bodies.get(heading.casefold(), "")
        if body:
            body = body.replace(
                "There are more details in the equipment section below.",
                "See the [armor and tools guide](/wiki/armor-and-tools/) for details.",
            ).replace(
                "See the Energy and Redstone sections above.",
                "See the [Gem Purifier guide](/wiki/gem-purifier/) for energy and redstone details.",
            )
            archived = pages.filter(slug=slug, is_published=False).first()
            if archived:
                archived.slug = f"archived-{slug}-{archived.pk}"
                archived.save(using=schema_editor.connection.alias, update_fields=["slug"])
            pages.get_or_create(
                slug=slug,
                defaults={"title": title, "content": body, "display_order": order, "is_published": True},
            )
    if original:
        pages.filter(pk=original.pk).update(is_published=False)


class Migration(migrations.Migration):
    dependencies = [("tracker", "0018_featuresuggestion_post_type_helpticket_helpcomment")]
    operations = [migrations.RunPython(split_guide, migrations.RunPython.noop)]
