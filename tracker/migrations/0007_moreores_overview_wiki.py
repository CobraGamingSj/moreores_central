from django.db import migrations


def add_moreores_overview(apps, schema_editor):
    wiki_page = apps.get_model("tracker", "WikiPage")
    wiki_page.objects.get_or_create(
        slug="about-moreores-plus",
        defaults={
            "title": "About MoreOres+",
            "source_url": "https://modrinth.com/mod/moreores-plus-fabric",
            "display_order": 0,
            "content": """# About MoreOres+

MoreOres+ adds new gemstones, ores, machines, armor, and tools to Minecraft.

## Gemstones

You can find 12 Tier I gemstones in the world. Raw gems can be polished with the Gem Purifier. The Gem Infusion Block combines some gems with energy to make stronger Tier II gems.

## Machines and gear

The mod includes the Gem Purifier and Gem Infusion Block. You can also make Ruby, Sapphire, and Radiant armor and tools. Radiant armor gives extra health and regeneration when the full set is worn.

## Exploring

Look for gemstone ores, including ores found in deepslate. You can also meet the Jeweller villager and find some MoreOres+ items in world loot.

MoreOres+ is available for Fabric and NeoForge. Check the mod page for the Minecraft versions supported by each release.
""",
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ("tracker", "0006_newspost_priority_newspost_summary_and_more"),
    ]

    operations = [
        migrations.RunPython(add_moreores_overview, migrations.RunPython.noop),
    ]
