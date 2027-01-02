"""The card catalog: the early-standard 108 cards and the 军争 52 (2026-12-23, the user's word), transcribed from the
rules appendix."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Suit(StrEnum):
    SPADES = "spades"
    HEARTS = "hearts"
    CLUBS = "clubs"
    DIAMONDS = "diamonds"


class CardCategory(StrEnum):
    BASIC = "basic"
    TRICK = "trick"
    EQUIPMENT = "equipment"
    ENVIRONMENT = "environment"
    """The fourth kind of card since the pack 万象天境 (C01, the draft's 1.8 and 7): weather, terrain, hazards and
    auras, by their subtype.  A game laid out without the pack has none, and counts three kinds as before."""


class Edition(StrEnum):
    STANDARD = "standard"
    EX = "EX"
    CONTENTION = "contention"
    """军争篇: the 52 cards of the expansion (2026-12-23, the user's word), one of each suit and rank."""
    C01 = "C01"
    """A print of the pack 万象天境 (C01): twenty-eight cards beside the cards of the rules (``C01_DEFINITIONS``), in the
    deck only where the pack is on."""


@dataclass(frozen=True, slots=True)
class CardKindDefinition:
    kind_id: str
    name: str
    category: CardCategory
    description: str
    display_summary: str
    asset_key: str
    subtype: str | None = None
    reach: int | None = None
    """How far a weapon reaches (its attack range, 1 to 5); None for a card that is not a weapon.  The rules keep their
    own tables of it (``engine/gameplay.py`` ``attack_range``, ``engine/ai_cards.py`` ``_WEAPON_RANGE``); this one is
    for a page to write on the card (since 2026-12-20)."""


@dataclass(frozen=True, slots=True)
class CardDefinition:
    definition_id: str
    kind_id: str
    name: str
    category: CardCategory
    suit: Suit
    rank: str
    point: int
    edition: Edition
    copy_number: int
    asset_key: str



_CARD_FACE_SUMMARIES: dict[str, str] = {
    "sha": "出牌阶段，选攻击范围内的一名其他角色。对方可打出【闪】抵消，否则受到1点伤害。",
    "shan": "规则要求使用或打出【闪】时响应；通常用于抵消【杀】。",
    "tao": "受伤时可对自己使用并回复1点体力；有人濒死时也可用来救援。",
    "lightning": "置入自己的判定区；判定为黑桃2—9时受到3点雷电伤害，否则传给下一名角色。",
    "indulgence": "置入一名其他角色的判定区；判定非红桃时，其跳过出牌阶段。",
    "duel": "目标先打出【杀】，之后双方轮流打；先不能或不愿继续的一方受到对方1点伤害。",
    "dismantle": "弃置一名其他角色区域内的一张牌。",
    "steal": "获得距离1且有牌的一名其他角色的一张牌。",
    "draw_two": "对自己使用，摸两张牌。",
    "borrow_sword": "令一名持武器角色对其攻击范围内的目标使用【杀】；若拒绝，你获得其武器。",
    "barbarians": "其他角色依次打出【杀】；未打出者受到此牌使用者造成的1点伤害。",
    "arrows": "其他角色依次打出【闪】；未打出者受到此牌使用者造成的1点伤害。",
    "peach_garden": "所有受伤角色依次回复1点体力。",
    "harvest": "亮出与存活人数相同的牌，所有角色依次选择一张。",
    "negate": "锦囊效果生效前使用，抵消它对一名目标的效果。",
    "crossbow": "范围1；装备后，出牌阶段使用【杀】没有次数限制。",
    "double_swords": "范围2；杀指定异性角色后，目标可弃1张手牌，或让你摸1张牌。",
    "qinggang_sword": "范围2；你使用【杀】时，忽略目标的防具。",
    "frost_sword": "范围2；杀将造成伤害时，可防止伤害，改为弃置目标两张手牌或装备（不足则弃光）。",
    "qinglong_blade": "范围3；杀被【闪】抵消后，可继续对该杀的实际目标使用【杀】。",
    "serpent_spear": "范围3；需要使用或打出【杀】时，可用两张手牌当一张【杀】。",
    "axe": "范围3；杀被【闪】抵消后，同时弃两张牌，使该杀仍生效。",
    "halberd": "范围4；最后一张手牌当【杀】使用时，可额外指定至多两名合法目标。",
    "kirin_bow": "范围5；【杀】造成伤害时，可弃置目标装备区的一匹坐骑。",
    "bagua_formation": "防具；需要使用或打出【闪】时可判定，红色视为打出无色【闪】。",
    "renwang_shield": "防具；黑色【杀】对装备者无效。",
    "jueying": "+1马；其他角色到你的距离+1。",
    "dilu": "+1马；其他角色到你的距离+1。",
    "zhuahuangfeidian": "+1马；其他角色到你的距离+1。",
    "chitu": "-1马；你到其他角色的距离−1。",
    "sha_fire": "出牌阶段，选攻击范围内的一名其他角色；以【闪】抵消，否则1点火焰伤害。",
    "sha_thunder": "出牌阶段，选攻击范围内的一名其他角色；以【闪】抵消，否则1点雷电伤害。",
    "jiu": "出牌阶段限一次：本回合下一张【杀】伤害+1；濒死时对自己使用，当作【桃】。",
    "bingliang": "对距离1以内的一名其他角色使用；置入其判定区，判定非梅花时，其跳过该回合的摸牌阶段。",
    "fire_attack": "对一名有手牌的其他角色使用；其展示一张手牌，你可以弃置一张与其展示牌花色相同的手牌，若如此做，其受到1点火焰伤害。",
    "iron_chain": "选择一至两名角色横置或重置；也可弃置此牌摸一张牌（重铸）。连环者受到属性伤害时传导。",
    "guzhu_dao": "范围2；你使用的【杀】对没有手牌的角色造成伤害时，此伤害+1。",
    "zhuque_fan": "范围4；你可以将一张普通【杀】当火【杀】使用。",
    "baiyin_lion": "防具；受到大于1点的伤害时防止多余的伤害；失去时回复1点体力。",
    "tengjia": "防具；【南蛮入侵】、【万箭齐发】和普通【杀】对你无效；受到的火焰伤害+1。",
    "hualiu": "+1马；其他角色到你的距离+1。",
    "dayuan": "-1马；你到其他角色的距离−1。",
    "zixing": "-1马；你到其他角色的距离−1。",
    "sunny_day": "锁定技，所有伤害均变为火焰伤害。每当伤害被造成后，其来源摸一张牌。",
    "rain_dance": "锁定技，所有伤害均变为雷电伤害。每当伤害被造成后，其目标摸一张牌。",
    "sandstorm": "结束阶段，若你的体力值为全场最高且高于全场最低体力值，你失去1点体力。",
    "snowscape": "结束阶段，你须选择一项：1. 调整手牌数变为当前全场最少；2. 失去1点体力。",
    "electric_terrain": "每个出牌阶段，你使用的第三张牌结算后，你摸一张牌。",
    "grassy_terrain": "结束阶段，若你本回合未造成伤害，你可以摸一张牌；若你为全场体力最少，可改为回复1点体力。",
    "psychic_terrain": "当一名角色于其回合外造成伤害时，防止之。",
    "misty_terrain": "每回合你首次将受到大于1点的伤害时，此伤害−1。",
    "spikes": "目标准备阶段，若其装备区没有牌，其失去1点体力。",
    "stealth_rock": "目标准备阶段，若其装备区有牌，其须弃置一张装备牌，否则失去1点体力。",
    "toxic_spikes": "目标结束阶段，若其手牌数不小于体力值，其失去1点体力。",
    "sticky_web": "目标计算与其他角色的距离时+1，其使用【杀】的目标数量至多为1。",
    "haze": "目标不能通过自身技能增加其造成的伤害或减少其受到的伤害。",
    "mist": "每回合限一次，当其他角色的技能将令目标区域内的牌离开时，目标可以取消此次移动。",
    "safeguard": "目标不能成为其他角色的钉子牌的目标；首次进行延时锦囊判定前，目标可以弃置该延时锦囊并移除此光环。",
    "tailwind": "锁定技，目标出牌阶段使用【杀】的次数上限+1。",
    "aqua_ring": "目标的结束阶段，若其已受伤，其可以弃置两张牌，然后回复1点体力。",
    "light_screen": "每轮限一次，当目标将受到非【杀】造成的伤害时，此伤害−1。",
    "reflect": "每轮限一次，当目标将受到【杀】造成的伤害时，此伤害−1。",
    "heal_bell": "出牌阶段，对一名角色使用。移除其判定区内的所有牌及其所有钉子。",
    "rapid_spin": "移除你的所有钉子，然后你可以对一名与你距离为1的其他角色造成1点伤害。（须有钉子才能使用）",
    "defog": "移除场上的天气和场地，然后移除你及与你距离不大于1的角色的所有钉子和光环。（须有可移除的环境才能使用）",
    "substitute": "对自己使用。你失去1点体力，获得一枚【替身】标记。有替身时，单目标锦囊对你无效；受到伤害时，取消之并移除替身。",
}

def _kind(
    kind_id: str,
    name: str,
    category: CardCategory,
    description: str,
    subtype: str | None = None,
    reach: int | None = None,
) -> CardKindDefinition:
    return CardKindDefinition(
        kind_id=kind_id,
        name=name,
        category=category,
        description=description,
        display_summary=_CARD_FACE_SUMMARIES[kind_id],
        asset_key=f"cards.{kind_id}",
        subtype=subtype,
        reach=reach,
    )


CARD_KINDS: tuple[CardKindDefinition, ...] = (
    _kind("sha", "杀", CardCategory.BASIC, "出牌阶段对攻击范围内一名其他角色使用；通常每阶段限一次。目标以一张闪抵消，否则受到来源为杀使用者的1点伤害。"),
    _kind("shan", "闪", CardCategory.BASIC, "只能在规则或效果要求时使用或打出，通常用于抵消一张杀；不能在普通出牌阶段主动使用。"),
    _kind("sha_fire", "火杀", CardCategory.BASIC,
          "出牌阶段对攻击范围内一名其他角色使用；目标以一张【闪】抵消，否则受到1点火焰伤害。"),
    _kind("sha_thunder", "雷杀", CardCategory.BASIC,
          "出牌阶段对攻击范围内一名其他角色使用；目标以一张【闪】抵消，否则受到1点雷电伤害。"),
    _kind("jiu", "酒", CardCategory.BASIC,
          "出牌阶段限一次对自己使用：本回合你使用的下一张【杀】伤害+1；你濒死时也可以对自己使用，当作一张【桃】。"),
    _kind("tao", "桃", CardCategory.BASIC, "出牌阶段可对受伤的自己使用并回复1点体力；角色濒死时，合法响应者可对濒死角色使用。体力不能超过上限，满体力时不能主动使用桃。"),
    _kind("lightning", "闪电", CardCategory.TRICK, "出牌阶段置入自己的判定区。判定阶段若最终结果为黑桃2至9，闪电对该角色造成3点无来源伤害后进入弃牌堆；否则移动到行动顺序下一名合法角色的判定区。闪电效果被无懈抵消时仍向后传递。", "delayed"),
    _kind("indulgence", "乐不思蜀", CardCategory.TRICK, "出牌阶段置入一名其他角色的判定区；其判定阶段判定，若最终结果不是红桃，该角色跳过本回合出牌阶段。结算后乐不思蜀进入弃牌堆。", "delayed"),
    _kind("duel", "决斗", CardCategory.TRICK, "对一名其他角色使用。目标先打出一张杀，然后双方轮流打出杀；首先不能或不愿打出者受到对方造成的1点伤害。决斗开始交替出杀后，不能再以无懈可击取消。", "immediate"),
    _kind("dismantle", "过河拆桥", CardCategory.TRICK, "对一名区域内有牌的其他角色使用；选择其装备区或判定区的一张明牌，或从其隐藏手牌中随机选择一张并弃置。", "immediate"),
    _kind("steal", "顺手牵羊", CardCategory.TRICK, "对距离为1且区域内有牌的其他角色使用；选择其装备区或判定区的一张明牌，或从其隐藏手牌中随机选择一张并获得。", "immediate"),
    _kind("draw_two", "无中生有", CardCategory.TRICK, "对自己使用，摸两张牌。", "immediate"),
    _kind("borrow_sword", "借刀杀人", CardCategory.TRICK, "先选一名装备武器的其他角色为被要求者，再选其攻击范围内另一名合法角色为杀的目标；第二目标可以是锦囊使用者，但不能是被要求者自己。被要求者选择对第二目标使用一张杀；若不如此做，锦囊使用者获得其武器并收入手牌，不立即装备。此杀由被要求者使用并承担伤害来源及击杀奖惩；刘备激将等技能另按自身来源规则处理。", "immediate"),
    _kind("barbarians", "南蛮入侵", CardCategory.TRICK, "按行动顺序逐一结算所有其他角色；每名角色打出一张杀，否则受到锦囊使用者造成的1点伤害。", "immediate"),
    _kind("arrows", "万箭齐发", CardCategory.TRICK, "按行动顺序逐一结算所有其他角色；每名角色打出一张闪，否则受到锦囊使用者造成的1点伤害。", "immediate"),
    _kind("peach_garden", "桃园结义", CardCategory.TRICK, "按行动顺序逐一结算所有角色；每名受伤角色回复1点体力，未受伤者不变化。", "immediate"),
    _kind("harvest", "五谷丰登", CardCategory.TRICK, "亮出等于存活角色数的牌，从使用者开始按行动顺序逐人结算。每名角色取得牌前单独开放此目标的无懈窗口；被无懈者跳过取牌，后续角色从剩余明牌中选择；效果未被抵消的角色不能主动放弃取牌；已取得的无懈可在后续目标的独立窗口中使用；最后弃置未取得的牌。", "immediate"),
    _kind("negate", "无懈可击", CardCategory.TRICK, "在一项锦囊效果生效前使用，抵消该锦囊对当前一名目标的效果；也可响应另一张无懈可击。群体锦囊逐目标询问与结算，一张无懈不取消整组目标。", "immediate"),
    _kind("bingliang", "兵粮寸断", CardCategory.TRICK,
          "出牌阶段对距离1以内的一名其他角色使用，置于其判定区；其判定阶段判定，若结果不是梅花，其跳过该回合的摸牌阶段。"),
    _kind("fire_attack", "火攻", CardCategory.TRICK,
          "对一名有手牌的其他角色使用。目标展示一张手牌，若展示的牌与此牌花色相同，其受到1点火焰伤害。"),
    _kind("iron_chain", "铁索连环", CardCategory.TRICK,
          "出牌阶段选择一至两名角色，横置或重置其武将牌（横置即连环）。也可重铸：弃置此牌并摸一张牌。处于连环状态的角色受到属性伤害时，该伤害以同来源、同程度传导至所有其他处于连环状态的角色，然后所有人解除连环。"),
    _kind("crossbow", "诸葛连弩", CardCategory.EQUIPMENT, "武器，攻击范围1：出牌阶段使用杀没有次数限制。", "weapon", reach=1),
    _kind("double_swords", "雌雄双股剑", CardCategory.EQUIPMENT, "武器，攻击范围2：以杀指定异性角色后，使用者可发动；目标选择弃一张手牌，或令使用者摸一张牌。目标没有手牌时只能令使用者摸牌。", "weapon", reach=2),
    _kind("qinggang_sword", "青釭剑", CardCategory.EQUIPMENT, "武器，攻击范围2：杀对目标结算期间忽略其防具效果。", "weapon", reach=2),
    _kind("frost_sword", "寒冰剑", CardCategory.EQUIPMENT, "武器，攻击范围2：杀即将对目标造成伤害且目标有手牌或装备时，使用者可防止此伤害，改为依次弃置目标两张手牌或装备；隐藏手牌随机选择，不能弃判定区。目标没有合法牌时不能发动；只有一张时弃这一张；有两张时必须弃两张，弃光为止。两次弃置间先结算失去牌触发的技能，再判断第二次可弃的牌。", "weapon", reach=2),
    _kind("qinglong_blade", "青龙偃月刀", CardCategory.EQUIPMENT, "武器，攻击范围3：杀被目标以闪抵消后，可立即对刚刚抵消这张杀的实际目标再使用一张杀；若新杀再次被闪抵消，可继续重复，直至杀生效或使用者不愿再出杀。连续追杀期间不能插入普通出牌操作。若首杀经流离转移，追杀对象是流离后的实际目标；依C-06，即使该角色超出青龙刀通常范围，仍可进行这次连续追杀。此例外只适用于青龙刀追杀，不推广到普通杀或其他新杀。", "weapon", reach=3),
    _kind("serpent_spear", "丈八蛇矛", CardCategory.EQUIPMENT, "武器，攻击范围3：需要使用或打出杀时，可将两张手牌作为一张杀；两张同色时杀继承该颜色，一红一黑时视为无色。", "weapon", reach=3),
    _kind("axe", "贯石斧", CardCategory.EQUIPMENT, "武器，攻击范围3：杀被目标以闪抵消时，可同时弃置两张牌，使该杀仍对目标生效；可以弃手牌或其他装备，不能以正在发动的贯石斧本身支付。合法锁定目标后不因弃-1马重新检查距离。", "weapon", reach=3),
    _kind("halberd", "方天画戟", CardCategory.EQUIPMENT, "武器，攻击范围4：从手牌使用的杀是使用者最后一张手牌时，可额外指定至多两名合法目标；全部目标按行动顺序结算。若杀是由激将等技能提供且使用者手中/装备区仍有牌，不符合“最后一张手牌”条件；不能把手牌以外的牌或仅视为杀的供牌误算成最后一张手牌。", "weapon", reach=4),
    _kind("kirin_bow", "麒麟弓", CardCategory.EQUIPMENT, "武器，攻击范围5：杀对目标造成伤害时，使用者可弃置目标装备区的一匹坐骑；目标有两匹时由使用者选择。", "weapon", reach=5),
    _kind("guzhu_dao", "古锭刀", CardCategory.EQUIPMENT, "武器，攻击范围2：你使用的【杀】对没有手牌的角色造成伤害时，此伤害+1。", "weapon", reach=2),
    _kind("zhuque_fan", "朱雀羽扇", CardCategory.EQUIPMENT, "武器，攻击范围4：你可以将一张普通【杀】当火【杀】使用。", "weapon", reach=4),
    _kind("bagua_formation", "八卦阵", CardCategory.EQUIPMENT, "防具：需要使用或打出闪时，可先判定；最终结果为红色则视为使用或打出一张无色闪，黑色则仍可从其他合法来源提供闪。", "armor"),
    _kind("renwang_shield", "仁王盾", CardCategory.EQUIPMENT, "防具：锁定效果；黑色杀对装备者无效。青釭剑忽略此防具。", "armor"),
    _kind("baiyin_lion", "白银狮子", CardCategory.EQUIPMENT, "防具：你受到大于1点的伤害时，防止多余的伤害；你失去装备区里的白银狮子时，回复1点体力。", "armor"),
    _kind("tengjia", "藤甲", CardCategory.EQUIPMENT, "防具：【南蛮入侵】、【万箭齐发】和普通【杀】对你无效；你受到的火焰伤害+1。", "armor"),
    _kind("jueying", "绝影", CardCategory.EQUIPMENT, "坐骑，+1马：使其他角色到自己的距离+1。", "horse_plus_one"),
    _kind("dilu", "的卢", CardCategory.EQUIPMENT, "坐骑，+1马：使其他角色到自己的距离+1。", "horse_plus_one"),
    _kind("zhuahuangfeidian", "爪黄飞电", CardCategory.EQUIPMENT, "坐骑，+1马：使其他角色到自己的距离+1。", "horse_plus_one"),
    _kind("chitu", "赤兔", CardCategory.EQUIPMENT, "坐骑，-1马：使自己到其他角色的距离-1。", "horse_minus_one"),
    _kind("dayuan", "大宛", CardCategory.EQUIPMENT, "坐骑，-1马：使自己到其他角色的距离-1。", "horse_minus_one"),
    _kind("zixing", "紫骍", CardCategory.EQUIPMENT, "坐骑，-1马：使自己到其他角色的距离-1。", "horse_minus_one"),
    _kind("hualiu", "骅骝", CardCategory.EQUIPMENT, "坐骑，+1马：使其他角色到自己的距离+1。", "horse_plus_one"),
    # the pack 万象天境 (C01, the draft's section 7): the fourth kind of card, in four subtypes -- a weather and a
    # terrain stand over the whole table, a hazard and an aura over one character --, and four tricks (2027-01-03,
    # the user's new texts of the pack: the four weathers, 青草场地, 毒菱 and 黏黏网, the auras 顺风, 水流环, 光墙 and
    # 反射壁, 治愈铃声 as a trick, 除雾 (清除浓雾 until that day), 高速旋转 and 替身)
    _kind("sunny_day", "大晴天", CardCategory.ENVIRONMENT, "出牌阶段使用，置于全场的天气槽，持续至你的下个回合结束。锁定技，所有伤害均变为火焰伤害。每当伤害被造成后，其来源摸一张牌。", "weather"),
    _kind("rain_dance", "雨天", CardCategory.ENVIRONMENT, "出牌阶段使用，置于全场的天气槽，持续至你的下个回合结束。锁定技，所有伤害均变为雷电伤害。每当伤害被造成后，其目标摸一张牌。", "weather"),
    _kind("sandstorm", "沙暴", CardCategory.ENVIRONMENT, "出牌阶段使用，置于全场的天气槽，持续至你的下个回合结束。每名角色结束阶段，若其体力值为全场最高且高于全场最低体力值，其失去1点体力。", "weather"),
    _kind("snowscape", "雪景", CardCategory.ENVIRONMENT, "出牌阶段使用，置于全场的天气槽，持续至你的下个回合结束。每名角色结束阶段，其须选择一项：1. 调整手牌数变为当前全场最少；2. 失去1点体力。", "weather"),
    _kind("electric_terrain", "电气场地", CardCategory.ENVIRONMENT, "出牌阶段使用，置于全场的场地槽，持续至你的下个回合结束。每名角色每个出牌阶段，其使用的第三张牌结算后，其摸一张牌。", "terrain"),
    _kind("grassy_terrain", "青草场地", CardCategory.ENVIRONMENT, "出牌阶段使用，置于全场的场地槽，持续至你的下个回合结束。每名角色结束阶段，若其本回合未造成伤害，其可以摸一张牌；若其为全场体力最少，可以改为回复1点体力。", "terrain"),
    _kind("psychic_terrain", "精神场地", CardCategory.ENVIRONMENT, "出牌阶段使用，置于全场的场地槽，持续至你的下个回合结束。当一名角色于其回合外造成伤害时，防止之。", "terrain"),
    _kind("misty_terrain", "薄雾场地", CardCategory.ENVIRONMENT, "出牌阶段使用，置于全场的场地槽，持续至你的下个回合结束。每名角色每回合首次将受到大于1点的伤害时，此伤害−1。", "terrain"),
    _kind("spikes", "撒菱", CardCategory.ENVIRONMENT, "出牌阶段对一名角色使用，置于其钉子槽，持续至其第二个回合结束（因触发使其失去体力后移除）。目标准备阶段，若其装备区没有牌，其失去1点体力。", "hazard"),
    _kind("stealth_rock", "隐形岩", CardCategory.ENVIRONMENT, "出牌阶段对一名角色使用，置于其钉子槽，持续至其第二个回合结束（因触发使其失去体力后移除）。目标准备阶段，若其装备区有牌，其须弃置一张装备牌，否则失去1点体力。", "hazard"),
    _kind("toxic_spikes", "毒菱", CardCategory.ENVIRONMENT, "出牌阶段对一名角色使用，置于其钉子槽，持续至其第二个回合结束（因触发使其失去体力后移除）。目标结束阶段，若其手牌数不小于体力值，其失去1点体力。", "hazard"),
    _kind("sticky_web", "黏黏网", CardCategory.ENVIRONMENT, "出牌阶段对一名角色使用，置于其钉子槽，持续至其第二个回合结束。目标计算与其他角色的距离时+1，其使用【杀】的目标数量至多为1。", "hazard"),
    _kind("haze", "黑雾", CardCategory.ENVIRONMENT, "出牌阶段对一名角色使用，置于其光环槽，持续至其下个回合结束。目标不能通过自身技能增加其造成的伤害或减少其受到的伤害。", "aura"),
    _kind("mist", "白雾", CardCategory.ENVIRONMENT, "出牌阶段对一名角色使用，置于其光环槽，持续至其下个回合结束。每回合限一次，当其他角色的技能将令目标区域内的牌离开时，目标可以取消此次移动。", "aura"),
    _kind("safeguard", "神秘守护", CardCategory.ENVIRONMENT, "出牌阶段对一名角色使用，置于其光环槽，持续至其下个回合结束。目标不能成为其他角色的钉子牌的目标；首次进行延时锦囊判定前，目标可以弃置该延时锦囊并移除此光环。", "aura"),
    _kind("tailwind", "顺风", CardCategory.ENVIRONMENT, "出牌阶段对一名角色使用，置于其光环槽，持续至其下个回合结束。锁定技，目标出牌阶段使用【杀】的次数上限+1。", "aura"),
    _kind("aqua_ring", "水流环", CardCategory.ENVIRONMENT, "出牌阶段对一名角色使用，置于其光环槽，持续至其下个回合结束。目标的结束阶段，若其已受伤，其可以弃置两张牌，然后回复1点体力。", "aura"),
    _kind("light_screen", "光墙", CardCategory.ENVIRONMENT, "出牌阶段对一名角色使用，置于其光环槽，持续至其下个回合结束。每轮限一次，当目标将受到非【杀】造成的伤害时，此伤害−1。", "aura"),
    _kind("reflect", "反射壁", CardCategory.ENVIRONMENT, "出牌阶段对一名角色使用，置于其光环槽，持续至其下个回合结束。每轮限一次，当目标将受到【杀】造成的伤害时，此伤害−1。", "aura"),
    _kind("heal_bell", "治愈铃声", CardCategory.TRICK, "出牌阶段，对一名角色使用。移除其判定区内的所有牌及其所有钉子。", "immediate"),
    _kind("rapid_spin", "高速旋转", CardCategory.TRICK, "出牌阶段，若你有钉子，你可以使用。移除你的所有钉子，然后你可以对一名与你距离为1的其他角色造成1点伤害。", "immediate"),
    _kind("defog", "除雾", CardCategory.TRICK, "出牌阶段使用，须场上有可移除的环境。移除场上的天气和场地，然后移除你及与你距离不大于1的角色的所有钉子和光环。", "immediate"),
    _kind("substitute", "替身", CardCategory.TRICK, "出牌阶段，对自己使用，须没有替身标记。你失去1点体力，获得一枚【替身】标记。有替身时，单目标锦囊对你无效；当你受到伤害时，取消之并移除替身。", "immediate"),
)

CARD_KIND_BY_NAME = {kind.name: kind for kind in CARD_KINDS}
CARD_KIND_BY_ID = {kind.kind_id: kind for kind in CARD_KINDS}

SHA_KINDS = frozenset({"sha", "sha_fire", "sha_thunder"})
"""Every kind of 杀: a fire or thunder one is a 杀 wherever the rules read one (responses, limits, windows)."""


def is_kill_kind(kind_id: str) -> bool:
    """Whether the kind is a 杀 of any attribute."""
    return kind_id in SHA_KINDS


KILL_NATURE = {"sha_fire": "fire", "sha_thunder": "thunder"}
"""The damage nature a 杀 of the kind deals; a plain one is normal (None in the engine's terms)."""

# Each row is the rules appendix's two standard prints and optional EX print.
_CARD_TABLE: dict[Suit, dict[str, tuple[str, str, str | None]]] = {
    Suit.SPADES: {
        "A": ("闪电", "决斗", None), "2": ("八卦阵", "雌雄双股剑", "寒冰剑"),
        "3": ("过河拆桥", "顺手牵羊", None), "4": ("过河拆桥", "顺手牵羊", None),
        "5": ("青龙偃月刀", "绝影", None), "6": ("乐不思蜀", "青釭剑", None),
        "7": ("南蛮入侵", "杀", None), "8": ("杀", "杀", None), "9": ("杀", "杀", None),
        "10": ("杀", "杀", None), "J": ("无懈可击", "顺手牵羊", None),
        "Q": ("丈八蛇矛", "过河拆桥", None), "K": ("大宛", "南蛮入侵", None),
    },
    Suit.CLUBS: {
        "A": ("诸葛连弩", "决斗", None), "2": ("八卦阵", "杀", "仁王盾"),
        "3": ("过河拆桥", "杀", None), "4": ("过河拆桥", "杀", None),
        "5": ("的卢", "杀", None), "6": ("乐不思蜀", "杀", None),
        "7": ("南蛮入侵", "杀", None), "8": ("杀", "杀", None), "9": ("杀", "杀", None),
        "10": ("杀", "杀", None), "J": ("杀", "杀", None),
        "Q": ("借刀杀人", "无懈可击", None), "K": ("借刀杀人", "无懈可击", None),
    },
    Suit.HEARTS: {
        "A": ("桃园结义", "万箭齐发", None), "2": ("闪", "闪", None),
        "3": ("桃", "五谷丰登", None), "4": ("桃", "五谷丰登", None),
        "5": ("麒麟弓", "赤兔", None), "6": ("桃", "乐不思蜀", None),
        "7": ("桃", "无中生有", None), "8": ("桃", "无中生有", None),
        "9": ("桃", "无中生有", None), "10": ("杀", "杀", None),
        "J": ("杀", "无中生有", None), "Q": ("桃", "过河拆桥", "闪电"),
        "K": ("爪黄飞电", "闪", None),
    },
    Suit.DIAMONDS: {
        "A": ("诸葛连弩", "决斗", None), "2": ("闪", "闪", None),
        "3": ("闪", "顺手牵羊", None), "4": ("闪", "顺手牵羊", None),
        "5": ("闪", "贯石斧", None), "6": ("闪", "杀", None),
        "7": ("闪", "杀", None), "8": ("闪", "杀", None), "9": ("闪", "杀", None),
        "10": ("闪", "杀", None), "J": ("闪", "闪", None),
        "Q": ("桃", "方天画戟", "无懈可击"), "K": ("杀", "紫骍", None),
    },
}

# 军争篇 (the 52 cards of 2026-12-23, the user's word): one card of each suit and rank.  The suits each hold
# thirteen, so a rank maps to one kind and the expansion is one full bridge of its own.
_CONTENTION_TABLE: dict[Suit, dict[str, str]] = {
    Suit.SPADES: {
        "A": "古锭刀", "2": "藤甲", "3": "酒", "4": "雷杀", "5": "雷杀", "6": "雷杀", "7": "雷杀",
        "8": "雷杀", "9": "酒", "10": "兵粮寸断", "J": "铁索连环", "Q": "铁索连环", "K": "无懈可击",
    },
    Suit.HEARTS: {
        "A": "无懈可击", "2": "火攻", "3": "火攻", "4": "火杀", "5": "桃", "6": "桃", "7": "火杀",
        "8": "闪", "9": "闪", "10": "火杀", "J": "闪", "Q": "闪", "K": "无懈可击",
    },
    Suit.DIAMONDS: {
        "A": "朱雀羽扇", "2": "桃", "3": "桃", "4": "火杀", "5": "火杀", "6": "闪", "7": "闪",
        "8": "闪", "9": "酒", "10": "闪", "J": "闪", "Q": "火攻", "K": "骅骝",
    },
    Suit.CLUBS: {
        "A": "白银狮子", "2": "藤甲", "3": "酒", "4": "兵粮寸断", "5": "雷杀", "6": "雷杀", "7": "雷杀",
        "8": "雷杀", "9": "酒", "10": "铁索连环", "J": "铁索连环", "Q": "铁索连环", "K": "铁索连环",
    },
}

RANK_POINTS = {rank: point for point, rank in enumerate(("A", *map(str, range(2, 11)), "J", "Q", "K"), start=1)}


def _build_card_definitions() -> tuple[CardDefinition, ...]:
    definitions: list[CardDefinition] = []
    for suit in Suit:
        for rank, (first, second, ex_name) in _CARD_TABLE[suit].items():
            for copy_number, name in enumerate((first, second), start=1):
                kind = CARD_KIND_BY_NAME[name]
                definitions.append(CardDefinition(
                    definition_id=f"{suit.value}_{rank}_{Edition.STANDARD.value}_{copy_number}",
                    kind_id=kind.kind_id, name=name, category=kind.category,
                    suit=suit, rank=rank, point=RANK_POINTS[rank],
                    edition=Edition.STANDARD, copy_number=copy_number,
                    asset_key=kind.asset_key,
                ))
            if ex_name is not None:
                kind = CARD_KIND_BY_NAME[ex_name]
                definitions.append(CardDefinition(
                    definition_id=f"{suit.value}_{rank}_{Edition.EX.value}_1",
                    kind_id=kind.kind_id, name=ex_name, category=kind.category,
                    suit=suit, rank=rank, point=RANK_POINTS[rank],
                    edition=Edition.EX, copy_number=1,
                    asset_key=kind.asset_key,
                ))
    for suit in Suit:
        for rank, name in _CONTENTION_TABLE[suit].items():
            kind = CARD_KIND_BY_NAME[name]
            definitions.append(CardDefinition(
                definition_id=f"{suit.value}_{rank}_{Edition.CONTENTION.value}_1",
                kind_id=kind.kind_id, name=name, category=kind.category,
                suit=suit, rank=rank, point=RANK_POINTS[rank],
                edition=Edition.CONTENTION, copy_number=1,
                asset_key=kind.asset_key,
            ))
    return tuple(definitions)


# The prints of the pack 万象天境 (C01): twenty-eight beside the cards of the rules, each by its suit, its rank and its
# kind's id.  The draft (7.7) gives the names and the counts of the first twenty -- the weather, the terrain, 黑雾, 白雾,
# 神秘守护 and 治愈铃声 one each, 撒菱 and 隐形岩 two, 毒菱 and 黏黏网 one, and the two tricks that clear environments -- and
# says the suits are the project's to choose.  Ten red and ten black over twenty cards (2026-12-23); since 2026-12-27 the
# user's word (清除浓雾和高速旋转改成两张。使得依然红黑平衡) makes it twenty-two, eleven red and eleven black, a second
# 清除浓雾 ♥J and a second 高速旋转 ♣J; since 2027-01-03 (the user's new texts of the pack) twenty-eight, fourteen red and
# fourteen black: one print each of the auras 顺风 ♠Q, 水流环 ♥10, 光墙 ♦10 and 反射壁 ♣10, and 替身 ♦Q and ♣K -- a trick
# one may hold and have no use for, two as the other tricks of the pack are (the suits and the ranks are the project's
# choice again, spread over 6 to K).  They are in the deck only where the pack is on (``engine/match.py``), so a game
# laid out without it has the deck of the rules alone.
C01_CARD_TABLE: tuple[tuple[Suit, str, str], ...] = (
    (Suit.HEARTS, "7", "sunny_day"), (Suit.CLUBS, "8", "rain_dance"),
    (Suit.DIAMONDS, "9", "sandstorm"), (Suit.SPADES, "10", "snowscape"),
    (Suit.DIAMONDS, "6", "electric_terrain"), (Suit.CLUBS, "7", "grassy_terrain"),
    (Suit.HEARTS, "8", "psychic_terrain"), (Suit.SPADES, "7", "misty_terrain"),
    (Suit.SPADES, "6", "spikes"), (Suit.HEARTS, "6", "spikes"),
    (Suit.DIAMONDS, "8", "stealth_rock"), (Suit.CLUBS, "9", "stealth_rock"),
    (Suit.SPADES, "8", "toxic_spikes"), (Suit.SPADES, "9", "sticky_web"),
    (Suit.SPADES, "J", "haze"), (Suit.HEARTS, "Q", "mist"), (Suit.DIAMONDS, "J", "safeguard"),
    (Suit.SPADES, "Q", "tailwind"), (Suit.HEARTS, "10", "aqua_ring"),
    (Suit.DIAMONDS, "10", "light_screen"), (Suit.CLUBS, "10", "reflect"),
    (Suit.HEARTS, "9", "heal_bell"),
    (Suit.DIAMONDS, "7", "rapid_spin"), (Suit.CLUBS, "J", "rapid_spin"),
    (Suit.CLUBS, "Q", "defog"), (Suit.HEARTS, "J", "defog"),
    (Suit.DIAMONDS, "Q", "substitute"), (Suit.CLUBS, "K", "substitute"),
)


def _build_c01_definitions() -> tuple[CardDefinition, ...]:
    definitions: list[CardDefinition] = []
    for suit, rank, kind_id in C01_CARD_TABLE:
        kind = CARD_KIND_BY_ID[kind_id]
        definitions.append(CardDefinition(
            definition_id=f"{suit.value}_{rank}_{Edition.C01.value}_1",
            kind_id=kind.kind_id, name=kind.name, category=kind.category,
            suit=suit, rank=rank, point=RANK_POINTS[rank],
            edition=Edition.C01, copy_number=1,
            asset_key=kind.asset_key,
        ))
    return tuple(definitions)


CARD_DEFINITIONS = _build_card_definitions()
"""The cards of the rules: the 108 as they were taken over and the 军争 52 beside them since 2026-12-23 -- the deck of
every game that names no card pack, and the first 160 of the deck of a game with a pack of cards on."""
C01_DEFINITIONS = _build_c01_definitions()
"""The twenty-eight cards of the pack 万象天境 (C01)."""
ALL_CARD_DEFINITIONS = (*CARD_DEFINITIONS, *C01_DEFINITIONS)
CARD_BY_ID = {card.definition_id: card for card in ALL_CARD_DEFINITIONS}
