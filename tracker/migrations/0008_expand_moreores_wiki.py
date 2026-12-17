from django.db import migrations


def expand_moreores_wiki(apps, schema_editor):
    wiki_page = apps.get_model("tracker", "WikiPage")
    wiki_page.objects.update_or_create(
        slug="about-moreores-plus",
        defaults={
            "title": "About MoreOres+",
            "source_url": "https://modrinth.com/mod/moreores-plus-fabric",
            "display_order": 0,
            "content": """# MoreOres+

![MoreOres+ title image](https://cdn.modrinth.com/data/cached_images/b30033514bd923fd2971945838f4fb4cc6619a0c.png)

MoreOres+ adds lots of new gems, ores, machines, armor, and tools to Minecraft. There is stuff to find while exploring, and machines to use once you bring your gems home.

The mod is available for Fabric and NeoForge. The Minecraft versions depend on the release, so check the [mod page](https://modrinth.com/mod/moreores-plus-fabric) before installing.

## Tier I gems

There are 12 first-tier gems to find:

- Ruby
- Sapphire and Green Sapphire
- Blue, Pink, and Green Garnet
- Kyawthuite
- Topaz and White Topaz
- Peridot
- Jade
- Pyrope

They have regular ore and deepslate ore forms. You can mine the ore, get raw gems, and polish some of them with the Gem Purifier.

## Tier II gems

The Gem Infusion Block uses energy to turn gems into new kinds. These are the Tier II gems listed on the mod page:

- Alexandrite
- Kashmir Sapphire
- Crystallite
- Crimson Garnet
- Radiant Amethyst
- Limestone
- Moonstone
- Quartsidian
- Orange Zircon
- Opal
- Grandidierite
- Red Beryl

Here are the recipes in a simple table. Most use Radiant energy. Quartsidian uses Obsidian instead.

| Gem | Energy | Result |
| --- | --- | --- |
| Ruby | Radiant | Alexandrite |
| Sapphire | Radiant | Kashmir Sapphire |
| Green Sapphire | Radiant | Crystallite |
| Blue Garnet | Radiant | Crimson Garnet |
| Pink Garnet | Radiant | Radiant Amethyst |
| Green Garnet | Radiant | Limestone |
| Kyawthuite | Radiant | Painite |
| White Topaz | Radiant | Moonstone |
| Quartz | Obsidian | Quartsidian |
| Peridot | Radiant | Opal |
| Jade | Radiant | Grandidierite |
| Pyrope | Radiant | Red Beryl |

## Armor and tools

You can make Ruby, Sapphire, and Radiant armor and tools. There are also gemstone armor trims and a Guardian trim. The Ruby Upgrade Smithing Template lets you upgrade Netherite gear.

![Ruby Upgrade Smithing Template recipe](https://cdn.modrinth.com/data/cached_images/456d49fb922f95b6ddc386b7522c4d6c2c657cd8.png)

![Ruby Upgrade Smithing Template duplication recipe](https://cdn.modrinth.com/data/cached_images/5b34e0e1d14e2a4fdf6616745394a088a5fa20b7.png)

The full Radiant armor set gives Health Boost X and Regeneration III while you wear it.

![Radiant Upgrade Smithing Template recipe](https://cdn.modrinth.com/data/cached_images/8ae7d314ca23f22194a96c8a9716978ae6f3a723.png)

![Radiant Upgrade Smithing Template duplication recipe](https://cdn.modrinth.com/data/cached_images/07cf6cdf7f465492555ffbad6f31e9cb9a832a82.png)

## Gem Purifier

Use the Gem Purifier to polish raw gems. It has input and output slots, fuel support, and extra storage. Energy Ingots and Energy Blocks can be used as fuel.

![Gem Purifier crafting recipe](https://cdn.modrinth.com/data/cached_images/310ede3962891fe6a671afa137b9f4c5e7da66a4.png)

There is also a [separate guide for using the Gem Purifier](#gem-purifier).

## Gem Infusion Block

This machine uses Radiant energy to make Tier II gems. The recipe shown on the mod page is:

```text
R E R
I G I
I I I
```

- `R` is Redstone Dust
- `E` is an Energy Ingot or Energy Block
- `G` is a Gem Purifier
- `I` is an Iron Block

It can hold up to 10,000 Radiant Dust particles. Each Radiant Dust gives 2,000 particles. It has separate slots for gems and catalysts, and can use Radiant or Obsidian for infusions.

## Radiant Dust and energy

Radiant Dust powers the Gem Infusion Block. Try using an Energy Ingot on a Radiant Block. It calls lightning, and after four to seven strikes the block breaks and drops Radiant Dust.

## World stuff

MoreOres+ adds gemstone ores, including ores in deepslate, and some new loot to find. Ruby Templates can show up in Jungle Pyramid chests. The Guardian Armor Trim can drop from an Elder Guardian. Village Toolsmith chests can have gems too.

There is also a Jeweller villager. The Gem Purifier is used as their workstation, and they trade gems and other materials.

## Need help?

The [MoreOres+ Discord server](https://discord.gg/2kZwPWk5q) is a good place to ask questions, report problems, and hear about upcoming updates.
""",
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ("tracker", "0007_moreores_overview_wiki"),
    ]

    operations = [
        migrations.RunPython(expand_moreores_wiki, migrations.RunPython.noop),
    ]
