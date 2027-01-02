"""The packs the heroes of the wild kingdom are dealt in (the user's design draft, section 6, 2026-12-15): a base pack
and five expansions of nine heroes each.  A hero belongs to one pack.  The heroes are named by their ids, as the draft
asks (stable ``hero_id`` and ``pack_id``); the order the draft numbers them in is kept in the comment of each pack, for
the data lists the heroes in the order they were written, which is another one.

The set-up page offers the packs as keys beside the choice of the pool (宝可梦): a game is laid out from the heroes of
the packs that are on (``data/modes.py``: a pool of heroes is written ``wild+B00+E01``).  The skills and the common rules
are registered whatever packs are on -- 袋龙 grants 轻身, 雪米 is given 天恩, though 摔角鹰人 and 波克基斯 are not at the table.

One pack is of cards and not of heroes (2026-12-23, the draft's section 7): 万象天境 (C01), the twenty-eight cards of the
fourth kind -- the environments -- and four tricks beside them (twenty-two until 2027-01-03, when the user gave the pack
new texts; twenty until 2026-12-27, the user's word making the two tricks two each).  It stands in the pool as the others do
(``wild+B00+C01``, and beside the standard heroes too, ``standard+C01``: cards are every pool's), turns no hero on, and
a game laid out without it has the deck of the rules alone (``CARD_PACKS``; the deck is ``engine/match.py``'s).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PackDefinition:
    pack_id: str
    name: str
    note: str
    heroes: tuple[str, ...]
    """The heroes of the pack, in the order the draft numbers them."""


PACKS = (
    # 02 预言鸟, 03 猫头夜鹰, 04 摔角鹰人, 07 巨钳螳螂, 08 长尾怪手, 11 皮可西, 14 月精灵, 17 修缮老头, 19 太阳精灵, 21 波克基斯,
    # 24 姆克鹰, 25 炎武王, 28 宝石海星, 29 喵喵, 32 巨金怪, 33 烈箭隼, 36 沙奈朵, 37 花疗环环, 39 代拉基翁, 42 大狼犬, 49 路卡利欧,
    # 50 快龙, 51 怪力, 53 凯鲁迪欧, 66 沼王, 68 胡地, 69 妖火红狐
    PackDefinition("B00", "初始伙伴", "基础包，27 名：常规用牌、响应、距离、判定、拼点、锁定技、限定技及额外阶段",
                   ("xatu", "hoothoot", "hawlucha", "scizor", "aipom", "clefable", "umbreon", "conkeldurr", "espeon",
                    "togekiss", "staraptor", "emboar", "starmie", "meowth", "metagross", "talonflame", "gardevoir",
                    "comfey", "terrakion", "mightyena", "lucario", "dragonite", "machamp", "keldeo", "quagsire",
                    "alakazam", "delphox")),
    # 01 龙头地鼠, 05 刺龙王, 13 洛托姆, 35 吉利蛋, 54 忍蛙, 57 象牙猪, 62 齿轮怪, 70 椰蛋树, 71 土地云（灵兽形态）
    PackDefinition("E01", "探索之旅", "扩展包一，9 名：简单标记、护甲、蓄力、转换技、觉醒技",
                   ("excadrill", "kingdra", "rotom", "chansey", "greninja", "mamoswine", "klinklang", "exeggutor", "landorus")),
    # 06 迅捷虫, 10 水晶灯火灵, 20 君主蛇, 22 顿甲, 30 拉帝亚斯, 31 拉帝欧斯, 44 烈焰猴, 46 沙漠蜻蜓, 59 坚果哑铃
    PackDefinition("E02", "崭露锋芒", "扩展包二，9 名：实体牌资源、复合标记、乘势、连锁传播、觉醒深化",
                   ("accelgor", "chandelure", "serperior", "donphan", "latias", "latios", "infernape", "flygon", "ferrothorn")),
    # 09 重泥挽马, 23 玛狃拉, 45 雷电兽, 52 玛机雅娜, 56 天蝎王, 58 烈咬陆鲨, 60 纸御剑, 61 比克提尼, 64 火焰鸡
    PackDefinition("E03", "蜕变之路", "扩展包三，9 名：背水、参数成长、真假牌博弈、资源转移",
                   ("mudsdale", "weavile", "manectric", "magearna", "gliscor", "garchomp", "kartana", "victini", "blaziken")),
    # 12 勾魂眼, 15 袋龙, 16 雪妖女, 34 恰雷姆, 41 阿勃梭鲁, 43 咚咚鼠, 55 艾路雷朵, 63 美洛耶塔, 67 猫鼬斩
    PackDefinition("E04", "玄机百变", "扩展包四，9 名：姿态、隐藏牌面、延迟牌效果、实体牌附加状态、重复结算",
                   ("sableye", "kangaskhan", "froslass", "medicham", "absol", "pachirisu", "gallade", "meloetta", "zangoose")),
    # 18 3D龙Z, 26 狩猎凤蝶, 27 美丽花, 38 劈斩司令, 40 坚盾剑怪, 47 索罗亚克, 48 百变怪, 65 梦幻, 72 雪米
    PackDefinition("E05", "奇想无界", "扩展包五，9 名：使命、秘密同步选择、身份伪装、动态复制、复杂派生技能",
                   ("porygonz", "beautifly", "bellossom", "bisharp", "aegislash", "zoroark", "ditto", "mew", "shaymin")),
    PackDefinition("L00", "七域传说", "传说包，13 名：七地区各两位代表（关都为超梦与梦幻），传说技随领袖启用",
                   ("mewtwo", "hooh", "lugia", "groudon", "kyogre", "dialga", "palkia", "reshiram", "zekrom",
                    "xerneas", "yveltal", "solgaleo", "lunala")),
    PackDefinition("C01", "万象天境", '环境牌包，28 张：21 张环境牌（天气、场地、钉子、光环），另有治愈铃声、除雾、高速旋转、替身四种锦囊共 7 张', ()),
)
"""The packs, in the order the draft lists them: the base pack, then the expansions.  A hero is in one of them only,
and a hero published in a pack stays there (a new pack of nine does not move it)."""

BASE_PACK = "B00"
"""The pack that is on where nothing was chosen (the draft: the base pack is on by default)."""

CARD_PACKS = tuple(pack.pack_id for pack in PACKS if not pack.heroes)
"""The packs that are of cards and not of heroes: 万象天境 (C01).  One may stand beside any pool of heroes."""
HERO_PACKS = tuple(pack.pack_id for pack in PACKS if pack.heroes)
"""The packs of heroes: each alone belongs to the wild kingdom's pool."""

PACK_BY_ID = {pack.pack_id: pack for pack in PACKS}


def wild_heroes() -> tuple[str, ...]:
    """The heroes of the wild kingdom, in the order the data lists them."""
    from pokeshark.data.heroes import HEROES, STANDARD_HEROES          # here: the heroes do not name the packs

    return tuple(hero.hero_id for hero in HEROES if hero not in STANDARD_HEROES)


def pack_heroes(pack_id: str) -> tuple[str, ...]:
    """The heroes of the pack, by id, in the order the data lists the heroes (so that a pool of packs is always in one
    order, whatever packs are on)."""
    named = set(PACK_BY_ID[pack_id].heroes)
    return tuple(hero_id for hero_id in wild_heroes() if hero_id in named)


PACK_OF_HERO = {hero_id: pack.pack_id for pack in PACKS for hero_id in pack.heroes}
"""The pack each hero of the wild kingdom is in."""
