from django.db import migrations, models


# Frozen guide metadata for databases that have already run the original split.
GUIDES = (
    ("tier-1-gemstones", "tier-1-gemstones", "Tier I Gemstones & Ore Generation",
     "Explore Tier I gemstones and their blocks, with ore generation tables showing vein sizes and Y-level ranges. Alexandrite and Opal are made by crystallizing Ruby and Peridot respectively."),
    ("gem-purifier", "gem-purifier", "Gem Purifier",
     "Learn how to craft and operate the Gem Purifier. See its energy storage and rates, water consumption, and redstone behavior."),
    ("tier-2-gemstones", "tier-2-gemstones", "Tier II Gemstones & Blocks",
     "Discover the Tier II gemstones and their matching blocks. Use the crystallization recipe table to find the ingredients for each gem."),
    ("gem-crystallizer", "gem-crystallizer", "Gem Crystallizer",
     "Learn how to craft the Gem Crystallizer and use Radiant Dust, energy, and redstone to run it. Follow the workflow from purified gems to crystallized gems."),
    ("blocks-and-energy-items", "blocks-and-energy", "Blocks & Energy Items",
     "Explore Energy Ingots, Energy Blocks, Ruby Lamps, and Radiant Blocks. Find their crafting recipes and learn how they power machines or interact with redstone."),
    ("armor-and-tools", "armor-and-tools", "Armor, Tools & Smithing Templates",
     "Compare Ruby, Sapphire, and Radiant equipment and their upgrade paths. Learn how to craft and duplicate smithing templates and see the full Radiant set effects."),
    ("other-items-and-combat", "other-items-and-combat", "Other Items & Combat",
     "Learn how Eclipse Gems, the Radiant Bow, Gem Arrows, and Thunder Striker work. Explore the special effects of Energy Ingots and Energy Blocks."),
    ("villagers-and-loot", "villagers-loot-and-notifications", "Villagers, Loot, Armor Trims & In-Game Announcements",
     "Explore Jeweller trades, chest loot chances, and armor trim templates. Learn how NotificationClient displays community polls and announcements in Minecraft."),
)


def update_guides(apps, schema_editor):
    Page = apps.get_model("tracker", "WikiPage")
    pages = Page.objects.using(schema_editor.connection.alias)
    for old_slug, slug, title, summary in GUIDES:
        page = pages.filter(slug=slug).first()
        old = pages.filter(slug=old_slug).first()
        if page is None:
            page = old
        if page is None:
            # The split migration normally creates all guides. Preserve a
            # published record even if an earlier guide was removed.
            from importlib import import_module
            import re
            baseline = import_module("tracker.migrations.0009_publish_moreores_guide").WIKI_CONTENT
            headings = {
                "tier-1-gemstones": "Tier I gemstones", "gem-purifier": "Gem Purifier",
                "tier-2-gemstones": "Tier II gemstones", "gem-crystallizer": "Gem Crystallizer",
                "blocks-and-energy": "Blocks and energy items", "armor-and-tools": "Armor and tools",
                "other-items-and-combat": "Other items and combat",
                "villagers-loot-and-notifications": "Jeweller, loot, and armor trims",
            }
            parts = re.split(r"(?m)^##[ \t]+([^\r\n]+)\r?$", baseline)
            bodies = dict(zip(parts[1::2], parts[2::2]))
            page = Page(slug=slug, content=bodies[headings[slug]].strip(),
                        display_order=next(i for i, guide in enumerate(GUIDES, 1) if guide[1] == slug))
        page.slug = slug
        page.title = title
        page.summary = summary
        page.is_published = True
        if slug == "tier-1-gemstones" and "/wiki/tier-2-gemstones/" not in page.content:
            page.content += (
                "\n\n### Related crystallized gems\n\n"
                "Alexandrite and Opal are Tier II gems in this guide: crystallize Ruby or Peridot "
                "with Radiant to obtain them. See the [Tier II gemstone recipes](/wiki/tier-2-gemstones/)."
            )
        if slug == "armor-and-tools":
            page.content = page.content.replace(
                "There are more details in the equipment section below.", ""
            )
        if slug == "gem-crystallizer":
            page.content = page.content.replace(
                "See the Energy and Redstone sections above.",
                "See the [Gem Purifier guide](/wiki/gem-purifier/) for energy and redstone details.",
            )
        if slug == "villagers-loot-and-notifications" and "NotificationClient" not in page.content:
            page.content += (
                "\n\n## In-game polls and announcements\n\n"
                "NotificationClient checks Central for published polls and news about every 10 minutes. "
                "It shows clickable titles in Minecraft chat and keeps a local cursor to avoid repeating notices. "
                "No website account is required."
            )
        page.save(using=schema_editor.connection.alias)
        if old and old.pk != page.pk:
            pages.filter(pk=old.pk).update(is_published=False)

    announcements = pages.filter(slug="website-announcements-in-game").first()
    combined = pages.get(slug="villagers-loot-and-notifications")
    if announcements:
        if announcements.content.strip() and announcements.content.strip() not in combined.content:
            combined.content += "\n\n## In-game announcement reference\n\n" + announcements.content.strip()
            combined.save(using=schema_editor.connection.alias, update_fields=["content", "updated_at"])
        pages.filter(pk=announcements.pk).update(is_published=False)
    pages.filter(slug="about-moreores").update(is_published=False)


class Migration(migrations.Migration):
    dependencies = [("tracker", "0019_split_wiki_guide")]
    operations = [
        migrations.AddField(
            model_name="wikipage", name="summary",
            field=models.CharField(max_length=300, blank=True, default=""),
        ),
        migrations.RunPython(update_guides, migrations.RunPython.noop),
    ]
