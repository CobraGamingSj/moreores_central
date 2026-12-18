from django.db import migrations, models


WIKI_CONTENT = """# MoreOres+

MoreOres+ adds gemstones, new ores, machines for working with gems, and some new gear and items. This guide covers the 26.4 version.

## Tier I gemstones

MoreOres+ has 12 mineable Tier I gemstones:

1. Ruby
2. Sapphire
3. Green Sapphire
4. Blue Garnet
5. Pink Garnet
6. Green Garnet
7. Topaz
8. White Topaz
9. Kyawthuite
10. Peridot
11. Jade
12. Pyrope

![Tier I gemstones](/static/tracker/wiki/tier-i-gems.png)

Radiant is a special gem, separate from the 12 Tier I gems. To make it, put a Diamond in the middle and surround it with 8 Ruby Blocks.

### Mining and using the gems

Gem ores generate underground in Overworld biomes. Mining one drops that gem's raw version. Raw gems can be purified with the Gem Purifier. The raw gems can also be smelted or blasted in a furnace into their polished gem form.

### Tier I blocks and uses

Each Tier I gem has a matching block for storage or building. Raw gems also have raw blocks. Nine of the same gem can be packed into its block, and the block can be unpacked again. Many Tier I gems can also be used as armor trim materials.

| Tier I gem | Block |
| --- | --- |
| Ruby | Ruby Block |
| Sapphire | Sapphire Block |
| Green Sapphire | Green Sapphire Block |
| Blue Garnet | Blue Garnet Block |
| Pink Garnet | Pink Garnet Block |
| Green Garnet | Green Garnet Block |
| Topaz | Topaz Block |
| White Topaz | White Topaz Block |
| Kyawthuite | Kyawthuite Block |
| Peridot | Peridot Block |
| Jade | Jade Block |
| Pyrope | Pyrope Block |

Ruby, Sapphire, and Radiant are also used for armor and tools. There are more details in the equipment section below.

### Ore generation

These ores generate underground in Overworld biomes. Each ore has small, medium, and large veins. The tables show how often the game tries to place them, their maximum vein size, and their Y-level range.

The small and large veins use a triangular spread, so they are more likely to appear around the middle of their height range. Medium veins have an even spread from Y -64 to Y -4.

| Gem | Small veins: tries, size, Y-levels | Medium veins: tries, size, Y-levels | Large veins: frequency, size, Y-levels |
| --- | --- | --- | --- |
| Ruby | 5 per chunk; size 1; Y -84 to 12 | 5 per chunk; size 3; Y -64 to -4 | 1 in 6 chunks; size 3; Y -84 to 8 |
| Sapphire | 5 per chunk; size 1; Y -84 to 12 | 5 per chunk; size 4; Y -64 to -4 | 1 in 5 chunks; size 4; Y -84 to 8 |
| Green Sapphire | 5 per chunk; size 2; Y -84 to 12 | 5 per chunk; size 3; Y -64 to -4 | 1 in 6 chunks; size 4; Y -84 to 13 |
| Blue Garnet | 5 per chunk; size 3; Y -84 to 11 | 5 per chunk; size 3; Y -64 to -4 | 1 in 4 chunks; size 4; Y -84 to 6 |
| Pink Garnet | 5 per chunk; size 2; Y -84 to 6 | 5 per chunk; size 3; Y -64 to -4 | 1 in 4 chunks; size 4; Y -84 to 11 |
| Green Garnet | 5 per chunk; size 2; Y -84 to 7 | 5 per chunk; size 4; Y -64 to -4 | 1 in 6 chunks; size 3; Y -84 to 3 |
| Topaz | 5 per chunk; size 2; Y -84 to -12 | 5 per chunk; size 4; Y -64 to -4 | 1 in 5 chunks; size 3; Y -84 to -8 |
| White Topaz | 5 per chunk; size 2; Y -84 to 3 | 5 per chunk; size 3; Y -64 to -4 | 1 in 5 chunks; size 4; Y -84 to 4 |
| Peridot | 5 per chunk; size 3; Y -84 to -2 | 5 per chunk; size 2; Y -64 to -4 | 1 in 3 chunks; size 3; Y -84 to 4 |
| Jade | 5 per chunk; size 2; Y -84 to 9 | 5 per chunk; size 2; Y -64 to -4 | 1 in 4 chunks; size 4; Y -84 to 10 |
| Pyrope | 5 per chunk; size 2; Y -84 to 12 | 6 per chunk; size 3; Y -64 to -4 | 1 in 5 chunks; size 4; Y -84 to 8 |

Kyawthuite uses a separate, rarer setup:

| Ore | Attempts and frequency | Vein size | Y-levels |
| --- | --- | --- | --- |
| Stone Kyawthuite | 2 tries per chunk, each with a 1-in-5 filter | 2 | -32 to 40, triangular spread |
| Deepslate Kyawthuite | 1 try per chunk with a 1-in-5 filter | 2 | -64 to -20, triangular spread |

The tries are placement attempts, not guaranteed ore blocks. A vein's size is its configured maximum, and an attempt can fail if the terrain does not fit.

The regular small and large vein ranges start at Y -84 in the normal Overworld, whose bottom is Y -64. So their configured range starts below the world floor; only the part at or above Y -64 can place blocks in a normal world. The upper Y-level for each gem is shown in the table.

The generation values are set in the mod source; I did not find a separate ore-generation config file in this folder.

## Gem Purifier

The Gem Purifier is a machine for turning raw gems into polished gems. It can also polish raw gem blocks into their matching gem blocks.

To craft it, fill both top rows of the crafting grid with Iron Blocks. Put an Iron Bar in each outside corner of the bottom row and leave the middle slot empty.

![Gem Purifier screen](/static/tracker/wiki/gem-purifier-gui.png)

Put a raw gem in the input slot, then use the machine controls to start the process. The output slot holds the polished gem. The machine needs energy and water to run. A completed gem takes 384 ticks, which is about 19 seconds at normal speed. Stored redstone or a redstone signal speeds it up.

### Energy (both machines)

Both the Gem Purifier and Gem Crystallizer store up to 10,000,000 energy units. They can take Energy Ingots or Energy Blocks in the energy slot. An Energy Ingot adds 1,024 energy per tick and an Energy Block adds 1,536 per tick. A redstone signal next to the machine multiplies that input by 5.

Both machines need at least 128 energy to start. While running, they use 128 energy per tick normally, or 640 with a redstone signal.

Energy is tracked through milestones from 1,000,000 to 10,000,000 in steps of 1,000,000. Each machine removes one Energy Ingot or Energy Block from its input at each milestone.

### Water

Use Water Buckets to fill the tank. The tank holds 10,000 mB (810,000 droplets), so it takes 10 buckets to fill. It adds 1,620 droplets per tick, or 20 mB, and uses 810 droplets per tick, or 10 mB, while polishing. At each 1,000 mB milestone (81,000 droplets), it returns an empty bucket. It needs at least 15 mB (1,215 droplets) of water to start.

### Redstone (both machines)

The redstone store holds up to 10,000 units in both machines. Redstone Dust in the input or a Redstone Torch or other redstone signal beside the machine fills the store. It has milestones every 1,000 units up to 10,000; one Redstone Dust is used at each milestone, so it takes 10 dust to fill the store. Stored redstone is also used while the machine runs and increases progress by 5 per tick instead of 1.

## Tier II gemstones

The 12 Tier II gemstones are Alexandrite, Kashmir Sapphire, Crystallite, Crimson Garnet, Radiant Amethyst, Limestone, Orange Zircon, Moonstone, Opal, Grandidierite, Red Beryl, and Quartsidian. Most are made by putting a Tier I gem and a Radiant gem into the Gem Crystallizer. Quartsidian is made from Quartz and Obsidian in the Crystallizer.

![Tier II gemstones](/static/tracker/wiki/tier-ii-gems.png)

| Tier I ingredient | Input 2 | Tier II result |
| --- | --- | --- |
| Ruby | Radiant | Alexandrite |
| Sapphire | Radiant | Kashmir Sapphire |
| Green Sapphire | Radiant | Crystallite |
| Blue Garnet | Radiant | Crimson Garnet |
| Pink Garnet | Radiant | Radiant Amethyst |
| Green Garnet | Radiant | Limestone |
| Kyawthuite | Radiant | Orange Zircon (formerly Painite) |
| White Topaz | Radiant | Moonstone |
| Peridot | Radiant | Opal |
| Jade | Radiant | Grandidierite |
| Pyrope | Radiant | Red Beryl |
| Quartz | Obsidian | Quartsidian |

### Tier II blocks and uses

Tier II gems can be stored in matching blocks. Many Tier II gemstones can also be used as armor trim materials. Matching Tier I and Tier II blocks can be used in the Gem Crystallizer where a block recipe is available.

## Gem Crystallizer

The Gem Crystallizer turns polished Tier I gems into other gemstones. Its recipe uses a Tier I gem and a Radiant gem. The machine also needs energy and Radiant Dust.

![Gem Crystallizer screen](/static/tracker/wiki/gem-crystallizer-gui.png)

To craft it, put an Energy Ingot or Energy Block in the top middle of the crafting grid, with Redstone Dust in the two top corners. Put the Gem Purifier in the centre. Fill the bottom row and the two middle-side slots with Iron Blocks.

The Crystallizer uses the same energy capacity, input rates, energy milestones and redstone handling as the Gem Purifier. See the Energy and Redstone sections above. Each Radiant Dust added to its dust slot fills 2,000 units, up to a 10,000-unit limit. One dust item is used at each 2,000-unit milestone. It needs at least 15 dust units to start. A normal process takes 300 ticks, or 15 seconds. Redstone makes the process advance faster.

The matching gemstone blocks can also be crystallized into their Tier II block form.

## Blocks and energy items

Most gems have a block form for storage and building. The mod also has raw gem blocks, blocks for the crystallized gems, Radiant Blocks, Energy Blocks, and Ruby Lamps.

Radiant Blocks are made from 9 Radiant gems. An Energy Block is crafted with 8 Radiant gems around a piece of TNT.

To craft a Ruby Lamp, put Redstone Dust in the four corners, Rubies in the four edge slots, and Glowstone in the centre. The lamp lights when it receives a redstone signal.

An Energy Block can be crafted back into 9 Energy Ingots without a specific grid arrangement.

Energy Ingots and Energy Blocks can power the gem machines. Energy Ingots can also be used on a Radiant Block to call lightning. After 4 to 7 strikes, the block breaks and drops 9 Radiant Dust.

## Armor and tools

Ruby and Sapphire each have a full armor set, a Nautilus armor piece, and a set of tools: sword, pickaxe, axe, shovel, hoe, and spear. Radiant has a full armor set, Nautilus armor, and tools: sword, pickaxe, axe, shovel, and hoe.

![Ruby armor and tools](/static/tracker/wiki/ruby-equipment.png)

![Sapphire armor and tools](/static/tracker/wiki/sapphire-equipment.png)

![Radiant armor and tools](/static/tracker/wiki/radiant-equipment.png)

- Ruby gear is made by upgrading Netherite gear with a Ruby Upgrade Smithing Template.
- Sapphire gear is made by placing a Ruby gear piece in the middle of a crafting grid and surrounding it with 8 Sapphires.
- Radiant gear is made by upgrading Sapphire gear with a Radiant Upgrade Smithing Template.

The Ruby Upgrade Smithing Template is crafted with a Netherite Upgrade Template, a Ruby, and 7 Stone. To duplicate it, put the template and Stone together with 7 Ruby.

The Radiant Upgrade Smithing Template is crafted with a Ruby Upgrade Smithing Template, a Sapphire, and 7 Ruby Blocks. To duplicate it, use the Radiant template with a Ruby Block and 7 Sapphire.

The full Radiant armor set gives Health Boost X and Regeneration IV. When all four pieces are worn, it also gives Slow Falling during a fall of 5 blocks or more. The boots take durability while this protection is active.

### Smithing template recipes

![Ruby Upgrade Template crafting recipe](https://cdn.modrinth.com/data/cached_images/456d49fb922f95b6ddc386b7522c4d6c2c657cd8.png)

![Ruby Upgrade Template duplication recipe](https://cdn.modrinth.com/data/cached_images/5b34e0e1d14e2a4fdf6616745394a088a5fa20b7.png)

![Radiant Upgrade Template crafting recipe](https://cdn.modrinth.com/data/cached_images/8ae7d314ca23f22194a96c8a9716978ae6f3a723.png)

![Radiant Upgrade Template duplication recipe](https://cdn.modrinth.com/data/cached_images/07cf6cdf7f465492555ffbad6f31e9cb9a832a82.png)

## Other items and combat

Crystal of Eclipse drops from the very rare Eclipse Gem Ore. It generates in stone between Y -20 and 40, with veins up to 3 blocks; it is set to appear on average once every 8 chunks.

To craft an Eclipse Gem, place the items in this exact arrangement:

| Left | Middle | Right |
| --- | --- | --- |
| Radiant Amethyst | Moonstone | Limestone |
| Quartsidian | Crystal of Eclipse | Alexandrite |
| Orange Zircon | Opal | Grandidierite |

Eclipse Gems are used to craft the Radiant Bow. The bow fires Gem Arrows, which are crafted by putting an Arrow in the centre and surrounding it with crystallized gems.

There is also a Thunder Striker sword enchantment. Its effect calls lightning, with stronger effects at higher levels.

Energy Ingots have a few other effects too. Using one gives Instant Health V, Health Boost V, Resistance V, Night Vision V, Saturation V, and Luck V for 8 minutes, and wears the ingot down. Hitting a mob with one calls lightning, poisons the mob, and gives the attacker nausea. Gem Arrows deal damage and call lightning when they hit a mob; the current code also moves the target upward.

Energy Blocks have special effects as well. Placing one at sea level starts a thunderstorm for 5 minutes. Stepping on one hurts the player or mob and gives them Levitation II and Blindness II for 5 seconds.

## Jeweller, loot, and armor trims

MoreOres+ adds a Jeweller villager with five trade levels. The trades include buying and selling different gemstones, plus some vanilla materials and gems. The Gem Purifier is used as the Jeweller's work block.

The mod adds a Guardian Armor Trim pattern and trim materials for many of its gems. The Guardian template can drop from an Elder Guardian. The Ruby Upgrade and Radiant Upgrade templates are used for gear upgrades, described above.

Jungle Pyramid chests can contain a Ruby Upgrade Template (50% chance, one item). Abandoned Mineshaft chests can contain 1–2 Radiant Upgrade Templates (10% chance). An Elder Guardian can drop a Guardian Armor Trim Template (0.25% chance, one item). Village Toolsmith chests can contain these gems:

| Village Toolsmith chest item | Chance | Count |
| --- | --- | --- |
| Ruby | 5% | 1–2 |
| Radiant | 0.15% | 1–2 |
| Green Garnet | 1.5% | 1–2 |
| Sapphire | 5% | 1–2 |
| Topaz | 5% | 1–2 |
| Pyrope | 0.5% | 1 |

## Website announcements in game

MoreOres+ can check MoreOres+ Central for published polls and news announcements while Minecraft is running. It checks about every 10 minutes and shows the poll or announcement title in chat, with a clickable link to open it. No website account is needed. The client saves a local notification cursor to avoid repeating old notices and to catch up after Minecraft has been closed.

"""


def publish_guide(apps, schema_editor):
    page = apps.get_model("tracker", "WikiPage")
    pages = page.objects.using(schema_editor.connection.alias)
    if pages.filter(slug="moreores-central-guide").exists():
        raise ValueError("A Wiki page with the guide slug already exists.")
    pages.update(is_published=False)
    pages.create(
        slug="moreores-central-guide",
        title="MoreOres+ Guide",
        content=WIKI_CONTENT,
        source_url="",
        display_order=0,
        is_published=True,
    )


def restore_pages(apps, schema_editor):
    page = apps.get_model("tracker", "WikiPage")
    pages = page.objects.using(schema_editor.connection.alias)
    pages.filter(slug="moreores-central-guide").delete()
    pages.update(is_published=True)


class Migration(migrations.Migration):
    dependencies = [("tracker", "0008_expand_moreores_wiki")]

    operations = [
        migrations.AddField(
            model_name="wikipage",
            name="is_published",
            field=models.BooleanField(default=True),
        ),
        migrations.RunPython(publish_guide, restore_pages),
    ]
