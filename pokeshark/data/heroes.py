"""Canonical hero and skill definitions from the project rules appendix."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Faction(StrEnum):
    WEI = "魏"
    SHU = "蜀"
    WU = "吴"
    QUN = "群"
    WILD = "野"


class Region(StrEnum):
    """The seven regions of the wild kingdom's design draft v0.8.3 (the draft's 势力): where the species first
    appeared.  A hero of the standard kingdoms has none.  The region is beside the identity roles of a game,
    never instead of them (the draft's rule 1.7); the legendary skills of its L00 pack read it."""
    KANTO = "关都"
    JOHTO = "城都"
    HOENN = "丰缘"
    SINNOH = "神奥"
    UNOVA = "合众"
    KALOS = "卡洛斯"
    ALOLA = "阿罗拉"


class Gender(StrEnum):
    MALE = "男性"
    FEMALE = "女性"
    NONE = "无性别"


KINDS = ("common", "locked", "limited", "awaken", "mission", "legendary")
"""What sort of skill it is, as a page says beside its name: one that is chosen (``common``), one that is always in
effect and never chosen (``locked``: 锁定技), one that may be used once in a game (``limited``: 限定技), one that
happens once in a game when its moment comes and is not chosen (``awaken``: 觉醒技), one that tracks a mission
and settles once at its moment (``mission``: 使命技, 2026-12-15) and one that only its region's leader or a lord
holds (``legendary``: 传说技, the pack L00, 2026-12-23 -- whether it is enabled follows the seat leading its region,
it is never copied or disguised into, and its once per round is the holder's own count)."""


@dataclass(frozen=True, slots=True)
class SkillDefinition:
    skill_id: str
    hero_id: str
    name: str
    description: str
    is_lord_skill: bool
    text_key: str
    kind: str = "common"

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"unknown kind of skill: {self.kind}")

    @property
    def locked(self) -> bool:
        """Whether the skill is always in effect, so that the player never chooses to use it: the rules call most of
        these a locked effect (锁定效果); 咆哮 says so by what it does (there is nothing in it to choose).  The rules do
        not read this -- a page shows such a skill as a tag and never as a button.  A skill of the wild kingdom is
        locked by its ``kind``; the standard heroes', which have no kind but the common one, by ``LOCKED_SKILLS``."""
        return self.kind == "locked" or self.skill_id in LOCKED_SKILLS


@dataclass(frozen=True, slots=True)
class HeroDefinition:
    hero_id: str
    name: str
    faction: Faction
    gender: Gender
    base_hp: int
    skill_ids: tuple[str, ...]
    asset_key: str
    armour: int = 0
    """Armour the hero starts a game with (the design draft's 初始护甲): a count beside the vigour that damage
    takes first."""
    region: Region | None = None
    """The draft's region (势力) of a hero of the wild kingdom; the standard heroes have none."""
    half_heart: bool = False
    """The draft's 半心 (v0.8.3): an opening choice, made before the game's start skills -- one armour, or one
    more of vigour上限 (the vigour itself stays as it was dealt, an already-hurt hero).  Gone once chosen; a
    revived, transformed or copied hero never gains one."""


_heroes: list[HeroDefinition] = []
_skills: list[SkillDefinition] = []

LOCKED_SKILLS = frozenset({
    "lvbu.wushuang", "luxun.qianxun", "machao.mashu", "sunquan.jiuyuan", "zhangfei.paoxiao", "zhugeliang.kongcheng",
    "huangyueying.qicai", "landlord.bahu",
})
"""The skills nothing is ever chosen in; see ``SkillDefinition.locked``."""


def _hero(
    hero_id: str,
    name: str,
    faction: Faction,
    gender: Gender,
    base_hp: int,
    skills: tuple[tuple[str, str, str, bool] | tuple[str, str, str, bool, str], ...],
    armour: int = 0,
    region: Region | None = None,
    half_heart: bool = False,
) -> None:
    skill_ids = tuple(f"{hero_id}.{skill_id}" for skill_id, *_ in skills)
    _heroes.append(HeroDefinition(
        hero_id=hero_id, name=name, faction=faction, gender=gender,
        base_hp=base_hp, skill_ids=skill_ids, asset_key=f"heroes.{hero_id}", armour=armour,
        region=region, half_heart=half_heart,
    ))
    for skill_id, skill_name, description, is_lord_skill, *kind in skills:
        _define(f"{hero_id}.{skill_id}", hero_id, skill_name, description, is_lord_skill, kind[0] if kind else "common")


def _define(full_id: str, hero_id: str, name: str, description: str, is_lord_skill: bool, kind: str) -> None:
    _skills.append(SkillDefinition(
        skill_id=full_id, hero_id=hero_id, name=name,
        description=description, is_lord_skill=is_lord_skill,
        text_key=f"skills.{full_id}.description", kind=kind,
    ))


def _granted(hero_id: str, *skills: tuple[str, str, str, str]) -> None:
    """A skill no hero starts with: one another skill of ``hero_id`` grants in play (冰魄, which 雪隐 gives its
    owner as it awakens, and the like).  It is a skill like any other -- it may be gained, lost and asked for --
    and is defined here so that it has a name and a text.  Each tuple is its id, its name, its text and its kind."""
    for skill_id, name, description, kind in skills:
        _define(f"{hero_id}.{skill_id}", hero_id, name, description, False, kind)


_hero("caocao", "曹操", Faction.WEI, Gender.MALE, 4, (
    ("jianxiong", "奸雄", "每次受到由牌造成的伤害并在濒死流程后存活时，可获得仍处于本次结算中的伤害牌；无对应实体牌或牌已离开结算区域时不能获得。", False),
    ("hujia", "护驾", "需要使用或打出闪时，可令其他魏势力角色按行动顺序依次选择是否提供一张合法闪；首个成功提供者结束询问，该闪视为曹操使用或打出。", True),
))
_hero("simayi", "司马懿", Faction.WEI, Gender.MALE, 3, (
    ("fankui", "反馈", "每次受到一次伤害并存活后，可获得伤害来源的一张手牌或装备；隐藏手牌随机取得。一次多点伤害只发动一次。", False),
    ("guicai", "鬼才", "任意角色判定牌翻开后、最终生效前，可打出一张手牌替换；被替换牌进入弃牌堆，替换牌成为最终判定牌。", False),
))
_hero("xiahoudun", "夏侯惇", Faction.WEI, Gender.MALE, 4, (
    ("ganglie", "刚烈", "每次受到一次伤害并存活后，可判定；最终结果不是红桃时，伤害来源选择同时弃两张手牌，否则受到夏侯惇造成的1点伤害。来源不足两张手牌时只能受伤。", False),
))
_hero("zhangliao", "张辽", Faction.WEI, Gender.MALE, 4, (
    ("tuxi", "突袭", "摸牌阶段开始前，可完全放弃正常摸牌，改为选择一至两名有手牌的其他角色，并从每名目标随机获得一张手牌；必须先选完目标再依次取牌。", False),
))
_hero("xuchu", "许褚", Faction.WEI, Gender.MALE, 4, (
    ("luoyi", "裸衣", "摸牌阶段开始前，可令本阶段少摸一张；若如此做，本回合出牌阶段内由许褚使用的杀，或以许褚为伤害来源的决斗，造成伤害时伤害值＋1。", False),
))
_hero("guojia", "郭嘉", Faction.WEI, Gender.MALE, 3, (
    ("tiandu", "天妒", "自己的判定牌最终生效后，可获得该判定牌。", False),
    ("yiji", "遗计", "每受到1点伤害并在濒死流程后存活，可摸两张牌，再分别将这两张牌交给任意角色；可给同一角色，也可保留给自己。多点伤害逐点处理。", False),
))
_hero("zhenji", "甄姬", Faction.WEI, Gender.FEMALE, 3, (
    ("qingguo", "倾国", "可将一张黑色手牌当闪使用或打出；装备区牌不能用于倾国。", False),
    ("luoshen", "洛神", "回合开始阶段可判定；黑色则获得最终判定牌，并可再次判定；红色或主动停止时结束。", False),
))

_hero("liubei", "刘备", Faction.SHU, Gender.MALE, 4, (
    ("rende", "仁德", "出牌阶段可分次将任意张手牌交给其他角色；本阶段累计首次达到两张时立即回复1点体力。即使当时满体力导致没有实际回复，本阶段之后也不再次触发回复。", False),
    ("jijiang", "激将", "需要使用或打出杀时，可令其他蜀势力角色按行动顺序依次选择是否提供一张合法杀；首个成功提供者结束询问，该杀视为刘备使用或打出，伤害来源与奖惩归刘备。", True),
))
_hero("guanyu", "关羽", Faction.SHU, Gender.MALE, 4, (
    ("wusheng", "武圣", "可将一张红色手牌或装备区牌当杀使用或打出；若转换装备会使该杀不再满足发动前条件，则不能用该装备完成此次转换。", False),
))
_hero("zhangfei", "张飞", Faction.SHU, Gender.MALE, 4, (
    ("paoxiao", "咆哮", "出牌阶段使用杀没有次数限制；距离、目标和其他限制不变。", False),
))
_hero("zhugeliang", "诸葛亮", Faction.SHU, Gender.MALE, 3, (
    ("guanxing", "观星", "回合开始阶段可查看牌堆顶X张牌，X为存活角色数与5中的较小值；将任意张按自定顺序置于牌堆顶，其余按自定顺序置于牌堆底。", False),
    ("kongcheng", "空城", "锁定效果；没有手牌时不能成为杀或决斗的目标。已经合法成为目标后才失去最后手牌，不撤销既有目标。", False),
))
_hero("zhaoyun", "赵云", Faction.SHU, Gender.MALE, 4, (
    ("longdan", "龙胆", "可将手牌中的杀当闪、闪当杀使用或打出；不能借此把八卦阵产生的虚拟闪再转成杀。", False),
))
_hero("machao", "马超", Faction.SHU, Gender.MALE, 4, (
    ("mashu", "马术", "锁定效果；计算自己到其他角色的距离时－1。", False),
    ("tieji", "铁骑", "使用杀指定一名目标后，可为该目标判定；最终结果为红色时，该目标不能以闪响应此杀。此效果不会令原本因仁王盾而无效的黑色杀恢复有效。", False),
))
_hero("huangyueying", "黄月英", Faction.SHU, Gender.FEMALE, 3, (
    ("jizhi", "集智", "每使用一张非延时锦囊，在该锦囊开始结算前可摸一张牌。", False),
    ("qicai", "奇才", "锁定效果；使用锦囊不受距离限制，但仍须满足目标、区域和其他条件。", False),
))

_hero("sunquan", "孙权", Faction.WU, Gender.MALE, 4, (
    ("zhiheng", "制衡", "每个出牌阶段限一次，可弃任意张手牌和／或装备，再摸等量牌；至少须弃一张。", False),
    ("jiuyuan", "救援", "锁定效果；其他吴势力角色在孙权濒死时对其使用桃，孙权在该桃原有回复外额外回复1点体力。", True),
))
_hero("ganning", "甘宁", Faction.WU, Gender.MALE, 4, (
    ("qixi", "奇袭", "出牌阶段可将一张黑色手牌或装备区牌当过河拆桥使用；转换后按过河拆桥接受无懈响应。", False),
))
_hero("lvmeng", "吕蒙", Faction.WU, Gender.MALE, 4, (
    ("keji", "克己", "若本回合出牌阶段没有使用或打出过杀，可跳过弃牌阶段；自己发起决斗并在出牌阶段打出杀也会破坏克己条件。", False),
))
_hero("huanggai", "黄盖", Faction.WU, Gender.MALE, 4, (
    ("kurou", "苦肉", "出牌阶段可失去1点体力；若进入濒死，先完整处理濒死，存活后再摸两张牌。每个出牌阶段可多次发动。", False),
))
_hero("zhouyu", "周瑜", Faction.WU, Gender.MALE, 3, (
    ("yingzi", "英姿", "摸牌阶段可额外摸一张牌。", False),
    ("fanjian", "反间", "每个出牌阶段限一次，指定一名其他角色；目标先选一种花色，再随机抽取并展示周瑜一张手牌，将其移入专用结算区。若花色不符，先受到周瑜造成的1点伤害；目标存活后才最终获得该牌，目标死亡则牌退回周瑜手中。结算完成前任何角色均不能使用、弃置或取得该牌。", False),
))
_hero("daqiao", "大乔", Faction.WU, Gender.FEMALE, 3, (
    ("guose", "国色", "出牌阶段可将一张方块手牌或装备区牌当乐不思蜀使用。", False),
    ("liuli", "流离", "成为杀的目标时、进入闪或八卦响应之前，可弃一张手牌或装备，将此杀转移给大乔此时攻击范围内的另一名合法角色；不能转回杀的使用者，支付装备后按支付后的范围检查转移目标。", False),
))
_hero("luxun", "陆逊", Faction.WU, Gender.MALE, 3, (
    ("qianxun", "谦逊", "锁定效果；不能成为顺手牵羊或乐不思蜀的目标。", False),
    ("lianying", "连营", "每当失去最后一张手牌时，可立即摸一张牌。要求同时支付多张牌的代价不能用中途连营补足；依次响应则可在两次响应间正常触发。", False),
))
_hero("sunshangxiang", "孙尚香", Faction.WU, Gender.FEMALE, 3, (
    ("jieyin", "结姻", "每个出牌阶段限一次，弃两张手牌并选择一名受伤男性角色；孙尚香和目标各回复1点体力。只有男性目标必须处于受伤状态；孙尚香满体力不妨碍发动，但她自己的回复不产生实际变化。不能在没有受伤男性目标时只治疗自己。", False),
    ("xiaoji", "枭姬", "每失去装备区里的一张牌后，可摸两张牌；弃置手牌中的装备牌不触发。角色死亡清理装备时不触发普通存活技能。", False),
))

_hero("huatuo", "华佗", Faction.QUN, Gender.MALE, 3, (
    ("jijiu", "急救", "自己的回合外，可将一张红色手牌或装备区牌当桃使用；自己的回合内即使濒死也不能发动。", False),
    ("qingnang", "青囊", "每个出牌阶段限一次，弃一张手牌并令一名受伤角色回复1点体力；可以选择自己。", False),
))
_hero("lvbu", "吕布", Faction.QUN, Gender.MALE, 4, (
    ("wushuang", "无双", "锁定效果；吕布使用杀时，目标须连续提供两张闪才抵消；与吕布进行决斗的另一方每轮须连续打出两张杀。只提供一张时该牌已被使用但整组响应失败。", False),
))
_hero("diaochan", "貂蝉", Faction.QUN, Gender.FEMALE, 3, (
    ("lijian", "离间", "每个出牌阶段限一次，弃一张手牌或装备并选择两名男性角色；指定其中一人为决斗发起方，视为其对另一人使用决斗。此决斗不能被无懈可击响应。", False),
    ("biyue", "闭月", "回合结束阶段可摸一张牌；必须先完成弃牌阶段，不能用预期的闭月摸牌减少弃牌数。", False),
))


# ---- the fifty heroes of the wild kingdom --------------------------------------------------------------------------------
#
# The user's first design of PokeShark's own skills (2026-12-11), as it was written: each text is the user's.  These
# heroes have a kingdom of their own and no gender (雌雄双股剑 works on them, 离间 and 结姻 do not choose them).  The
# words that say what kind of skill it is (锁定技, 限定技, 觉醒技) are at the head of the user's text; ``kind`` repeats
# it for a page.  How each text is read where it can be read in more than one way is in ``docs/SKILLS.md``.

STANDARD_HEROES = tuple(_heroes)
STANDARD_SKILLS = tuple(_skills)
"""The twenty-five heroes the rules were taken with, and their skills: the corpus of recorded games is played with
them alone (``tools/corpus.py``)."""

_hero("excadrill", "龙头地鼠", Faction.WILD, Gender.NONE, 4, (
    ("poge", "破格", "锁定技，每当其他角色对你触发锁定技时，你无视之，并摸一张牌。", False, "locked"),
), region=Region.UNOVA)
_hero("xatu", "预言鸟", Faction.WILD, Gender.NONE, 4, (
    ("yuzhi", "预知", "出牌阶段限一次，声明一种牌类别并亮出牌堆顶两张牌。你可以将其中一张符合声明的牌交给一名角色，其可以立即使用之。将剩余牌以任意顺序置于牌堆顶或弃牌堆。", False),
), region=Region.JOHTO)
_hero("hoothoot", "猫头夜鹰", Faction.WILD, Gender.NONE, 4, (
    ("bumian", "不眠", "出牌阶段限一次，你可展示所有手牌，依次亮出牌堆顶至多五张牌，获得首张当前可使用的牌，其余弃置。若展示时没有可使用的手牌，你可立即使用获得的牌。", False),
), region=Region.JOHTO)
_hero("hawlucha", "摔角鹰人", Faction.WILD, Gender.NONE, 3, (
    ("zashua", "杂耍", "你可将区域内任一张牌当【杀】使用或打出，且使用时可为此【杀】增加至多两个额外的目标。若此牌是你装备区内最后一张牌，此【杀】伤害+1。", False),
    ("qingshen", "轻身", "当你失去装备区最后一张牌时，若于你回合内，你于该阶段结束后，可以执行一个额外的出牌阶段；若于你回合外，你可以立即摸两张牌。", False),
), region=Region.KALOS)
_hero("kingdra", "刺龙王", Faction.WILD, Gender.NONE, 3, (
    ("juji", "狙击", "出牌阶段，伤害牌对一名角色的效果被其响应抵消后，你可令其获得【狙】。下次以伤害牌指定其为目标时，移除其【狙】，其不可响应此牌。阶段结束时清除你施加的【狙】。", False),
    ("qingkuai", "轻快", "出牌阶段，若你装备区没有牌，则你可以使用任意数量的【杀】，且无视距离。", False, "locked"),
), region=Region.JOHTO)
_hero("accelgor", "迅捷虫", Faction.WILD, Gender.NONE, 4, (
    ("zhuanai", "专爱", "出牌阶段开始时，你可进入专爱状态至阶段结束：本阶段前两张与首张牌类别相同的牌，若仅有一个目标，则不可被响应；使用或打出其他类别的牌须额外弃置一张手牌。", False),
), region=Region.UNOVA)
_hero("scizor", "巨钳螳螂", Faction.WILD, Gender.NONE, 3, (
    ("jishi", "技师", "你可将【杀】与【决斗】、【闪】与【无懈可击】、【桃】与【桃园结义】互相转化使用或打出。每组每回合限一次。以此法使用的【杀】不可被【闪】响应。", False),
    ("feidan", "飞弹", "限定技，准备阶段，你可弃置一张牌，对攻击范围内一名体力不大于你的其他角色造成1点伤害，然后结束回合。若其因此死亡，重置此技能。", False, "limited"),
), region=Region.JOHTO)
_hero("aipom", "长尾怪手", Faction.WILD, Gender.NONE, 4, (
    ("zhencang", "珍藏", "每当一张牌因获得、弃置或移动而离开你的区域时，你可以立刻获得之，然后弃置一张牌。", False),
), region=Region.JOHTO)
_hero("mudsdale", "重泥挽马", Faction.WILD, Gender.NONE, 4, (
    ("naili", "耐力", "受到伤害后，你可摸一张牌，再将一张手牌置为【泥】。将受到伤害时，可弃置等同于伤害值的【泥】防止之。准备阶段结束时，将剩余【泥】交给一名角色或弃置。", False),
    ("mali", "马力", "限定技，准备阶段，你可弃置全部【泥】（至少一张），对至多等量的其他角色各造成1点伤害。", False, "limited"),
), region=Region.ALOLA)
_hero("chandelure", "水晶灯火灵", Faction.WILD, Gender.NONE, 3, (
    ("chuantou", "穿透", "【杀】造成伤害后，你可视为对受伤角色相邻的一名其他角色使用同属性【杀】，无视距离且不计次数。同一穿透链不得重复指定角色。", False),
    ("yinhuo", "引火", "每回合限一次，将受到火焰伤害时，你可防止之，令下一张【杀】改为火【杀】且伤害+1。", False),
), half_heart=True, region=Region.UNOVA)
_hero("clefable", "皮可西", Faction.WILD, Gender.NONE, 3, (
    ("zhangsheng", "掌声", "每回合限一次，当你成为一张牌的目标时，你可令其使用者本回合只能使用与此牌类别相同的牌。", False),
    ("yueguang", "月光", "出牌阶段限一次，你可弃置一张牌并判定：若为红色，令一名角色回复1点体力并摸一张牌；若为黑色，令一名角色获得判定牌。", False),
), half_heart=True, region=Region.KANTO)
_hero("sableye", "勾魂眼", Faction.WILD, Gender.NONE, 3, (
    ("ezuo", "恶作", "每回合限一次，你可将一张红色基本牌当任意非延时锦囊使用或打出。此牌结算后，因此受伤的其他角色可依次视为对你使用【杀】。", False),
    ("mozhuang", "魔装", "每回合限一次，成为其他角色单目标非延时锦囊的目标时，你可弃置一张同色手牌，将目标改为使用者；若其不合法，则取消此牌对你的效果。", False),
), region=Region.HOENN)
_hero("rotom", "洛托姆", Faction.WILD, Gender.NONE, 3, (
    ("xifa", "戏法", "出牌阶段限一次，选择一名其他角色并选择一项：①交换双方同一装备栏的牌（至少有一张），若仅其有牌，你须交给其一张手牌；②获得其一张手牌，再交给其一张手牌。", False),
    ("guihuo", "鬼火", "结束阶段，你可弃置一张牌并判定。若花色相同，指定一名其他角色，其在你下个回合开始前首次造成的非火焰伤害-1；否则获得判定牌。", False),
), half_heart=True, region=Region.SINNOH)
_hero("umbreon", "月精灵", Faction.WILD, Gender.NONE, 4, (
    ("qizha", "欺诈", "【杀】指定目标后，你可令此杀获得其武器技能。若其攻击范围或手牌数大于你，你可改为令此杀对其伤害+1。", False),
    ("yexi", "夜息", "结束阶段，若你本回合未造成伤害，你可弃置一张红色牌，回复1点体力。", False),
), region=Region.JOHTO)
_hero("kangaskhan", "袋龙", Faction.WILD, Gender.NONE, 4, (
    ("xuqi", "蓄气", "结束阶段，若本回合未造成伤害，你可摸一张牌，再将一张手牌置为【气】（至多三张）。至少两张时拥有【气魄】，仅一张时拥有【忍气】。", False),
), region=Region.KANTO)
_granted("kangaskhan",
         ("qipo", "气魄", "出牌阶段限一次，弃置一张【气】，本回合你的【杀】不可被【闪】响应。", "common"),
         ("renqi", "忍气", "限定技，进入濒死时，你可弃置全部【气】，回复至1点体力。当前回合结束后执行一个额外回合：若造成过伤害，回复至体力上限，失去【蓄气】并获得【轻身】；否则失去1点体力。", "limited"))
_hero("froslass", "雪妖女", Faction.WILD, Gender.NONE, 4, (
    ("xueyin", "雪隐", "结束阶段，若有手牌，你可将全部手牌置为【雪】。将受到非火焰伤害时，可弃置一张【雪】令伤害-1；回合外可将一张【雪】当【杀】或【闪】使用或打出。准备阶段，获得黑色【雪】并弃置其余【雪】。", False),
    ("baobao", "雹暴", "觉醒技，首次受到火焰伤害后，你可对来源造成等量伤害，然后失去【雪隐】并获得【冰魄】（每轮限一次，将受到不小于当前体力值的非火焰伤害时，你可弃置两张牌防止之）", False, "awaken"),
), region=Region.SINNOH)
_granted("froslass", ("bingpo", "冰魄", "每轮限一次，将受到不小于当前体力值的非火焰伤害时，你可弃置两张牌防止之。", "common"))
_hero("conkeldurr", "修缮老头", Faction.WILD, Gender.NONE, 4, (
    ("quanli", "全力", "锁定技，手牌中的非延时伤害锦囊均视为普通【杀】。黑色【杀】无距离限制，每回合首张红色【杀】伤害+1。出牌阶段可额外使用一张【杀】。", False, "locked"),
), region=Region.UNOVA)
_hero("porygonz", "3D龙Z", Faction.WILD, Gender.NONE, 3, (
    ("xiazai", "下载", "准备阶段，你可选择一名攻击范围外的其他角色。若其手牌数大于装备数，获得其一张手牌；否则获得其一张装备牌。", False),
    ("fenxi", "分析", "每回合限一次，摸牌阶段外获得牌后，你可将一张手牌背面置于其他角色处，称为【码】（每人一张，合计两张）。其使用或打出同花色牌时，你可弃置【码】令此牌无效。其结束回合时弃置其【码】。", False),
), region=Region.SINNOH)
_hero("espeon", "太阳精灵", Faction.WILD, Gender.NONE, 3, (
    ("yuanshi", "远视", "锁定技，摸牌阶段开始时若有手牌，跳过该阶段；每回合限两次，失去最后一张手牌后摸两张牌。", False, "locked"),
    ("wangpai", "王牌", "需要使用基本牌或需要响应牌时，若仅有一张手牌且与所需牌类别相同，可将其当所需牌使用或打出。", False),
), region=Region.JOHTO)
_hero("serperior", "君主蛇", Faction.WILD, Gender.NONE, 4, (
    ("gupi", "孤僻", "锁定技，回合外，每次获得牌后弃置两张牌；每次不因使用或打出而失去牌后摸两张牌。各效果每回合限两次，且不因本技能产生的牌移动触发。", False, "locked"),
), region=Region.UNOVA)
_hero("togekiss", "波克基斯", Faction.WILD, Gender.NONE, 3, (
    ("tianen", "天恩", "判定时，你可弃置一张牌，改为亮出牌堆顶两张牌，选择一张作为判定牌并获得另一张。", False),
    ("qiangyun", "强运", "【杀】将造成伤害时，你可判定：红桃，回复1点体力或伤害+1；黑桃，摸一张牌或弃置目标一张牌。", False),
), half_heart=True, region=Region.SINNOH)
_hero("donphan", "顿甲", Faction.WILD, Gender.NONE, 4, (
    ("jianying", "坚硬", "限定技，当你将受到一次不小于你体力值的伤害时，你可取消之，将体力降为1，并对伤害来源造成同样的伤害。然后重置【地震】，并且【地震】可以取消任意名目标，目标中体力最多的角色将受到2点伤害。", False, "limited"),
    ("dizhen", "地震", "限定技，出牌阶段，你可对攻击范围内所有其他角色各造成1点无来源伤害。若发动时其中有体力小于你的角色，结算后失去1点体力。强化后可取消任意目标，并令剩余目标中一名体力最高者改为受到2点伤害。", False, "limited"),
), region=Region.JOHTO)
_hero("weavile", "玛狃拉", Faction.WILD, Gender.NONE, 3, (
    ("yanggong", "佯攻", "出牌阶段，你可将一张牌背面朝上声明为【杀】并使用，目标可选择是否打出【闪】响应之，然后你明置之。若此【杀】为假，且目标响应，则此【杀】变为真并仍然有效，且不计入使用次数；反之，此牌失效，且计入使用次数。若此【杀】为真，则按【杀】结算之。每阶段限一次。", False),
    ("yapo", "压迫", "锁定技，其他角色每回复一点体力时，须弃置一张牌。", False, "locked"),
), half_heart=True, region=Region.SINNOH)
_hero("staraptor", "姆克鹰", Faction.WILD, Gender.NONE, 4, (
    ("sheshen", "舍身", "锁定技，你的【杀】伤害+1。此杀结算后，若造成过伤害，你失去1点体力并摸两张牌。", False, "locked"),
    ("huoming", "豁命", "限定技，进入濒死时，你可对一名其他角色造成2点伤害；若其因此死亡，你回复至1点体力，否则你立即死亡。", False, "limited"),
), region=Region.SINNOH)
_hero("emboar", "炎武王", Faction.WILD, Gender.NONE, 4, (
    ("fanquan", "返拳", "每回合限一次，受到其他角色的【杀】造成的伤害后，你可视为对来源使用【决斗】。", False),
    ("shuangren", "双刃", "【决斗】指定目标后，你可与其拼点。点数较小者在此次决斗中受到的伤害+1；若你赢，摸一张牌。", False),
), region=Region.UNOVA)
_hero("beautifly", "狩猎凤蝶", Faction.WILD, Gender.NONE, 4, (
    ("tuipi", "蜕皮", "每回合限一次，准备或结束阶段，你可弃置区域内一张牌并摸一张牌。若弃置装备区或判定区的牌，可将摸到的牌置为【羽】。每局首次获得【羽】时，额外摸一张牌。有【羽】的角色选择一项增益：出牌阶段额外使用一张【杀】、手牌上限+1、计算距离-1；【羽】数量变化时可重选。", False),
    ("diewu", "蝶舞", "觉醒技，准备阶段，若有至少两张【羽】，减1点体力上限并获得【轻羽】。此后获得【羽】时，可将其置于任意角色处。", False, "awaken"),
), region=Region.HOENN)
_granted("beautifly", ("qingyu", "轻羽", "准备阶段，你可弃置一张【羽】，获得【轻身】、【轻快】至回合结束。", "common"))
_hero("bellossom", "美丽花", Faction.WILD, Gender.NONE, 4, (
    ("shengzhang", "生长", "使用或打出梅花基本牌或锦囊后，你可摸一张牌，再将一张手牌置为【花】。", False),
    ("maosheng", "茂盛", "觉醒技，准备阶段，若有至少三张【花】，减1点体力上限并获得【花舞】。", False, "awaken"),
), region=Region.JOHTO)
_granted("bellossom", ("huawu", "花舞", "每阶段限一次，消耗一张【花】执行对应效果：准备或结束，摸一张牌；判定，以此【花】替换判定牌；摸牌，少摸一张并回复1点体力；出牌，下一张【杀】伤害+1；弃牌，跳过弃牌并视为使用【五谷丰登】。", "common"))
_hero("starmie", "宝石海星", Faction.WILD, Gender.NONE, 3, (
    ("xunxing", "迅星", "锁定技，若出牌阶段首张使用牌为【杀】，此杀不可被【闪】响应。", False, "locked"),
    ("faguang", "发光", "准备阶段，你可展示所有手牌，令攻击范围内至多三名其他角色依次选择：①对你使用【杀】；②令你摸一张牌；③获得你一张手牌，然后你视为对其使用【杀】。", False),
), half_heart=True, region=Region.KANTO)
_hero("meowth", "喵喵", Faction.WILD, Gender.NONE, 3, (
    ("shihuang", "拾荒", "每回合限两次，回合外装备牌因弃置进入弃牌堆后，你可判定，若为黑色且该牌仍在弃牌堆，获得之。", False),
    ("jubao", "聚宝", "出牌阶段使用装备牌后，你可从至多两名体力大于你的其他角色处各获得一张手牌。若此时手牌数大于体力上限，翻面并结束回合。", False),
), region=Region.KANTO)
_hero("latias", "拉帝亚斯", Faction.WILD, Gender.NONE, 4, (
    ("miwu", "迷雾", "每回合限两次，对其他角色造成伤害后，你可摸一张牌，再将一张手牌置于其处，称为【雾】（每人至多三张）。有【雾】的角色计算与你的距离+1；有三张时，其每回合首次对你造成的伤害-1。", False),
    ("jinghua", "净化", "限定技，出牌阶段，令任意名有【雾】的角色分别执行你选择的一项：①弃置全部【雾】，若至少三张则翻面，否则弃置等量的牌；②获得其全部【雾】。", False, "limited"),
), region=Region.HOENN)
_hero("latios", "拉帝欧斯", Faction.WILD, Gender.NONE, 4, (
    ("liuxing", "流星", "【杀】对其他角色造成伤害后，你可展示一张手牌并判定。若两牌类别或花色不同，可获得其中一张并将另一张置于目标处，称为【星】（每人至多三张）。你计算与其的距离时减去其【星】数。", False),
    ("xingqun", "星群", "限定技，准备阶段，你可减1点体力上限并弃置场上全部【星】（至少一张），对各持有者造成等同于其失去【星】数的伤害，然后结束回合。", False, "limited"),
), region=Region.HOENN)
_hero("metagross", "巨金怪", Faction.WILD, Gender.NONE, 4, (
    ("jingti", "净体", "锁定技，你造成的伤害不可被降低。你受到的伤害均视为普通伤害。", False, "locked"),
    ("yingzhao", "硬爪", "你对距离为1的目标使用的【杀】命中后，你可以弃一张基本牌并令此【杀】伤害+1。", False),
), region=Region.HOENN)
_hero("talonflame", "烈箭隼", Faction.WILD, Gender.NONE, 3, (
    ("jifeng", "疾风", "每轮限两次，其他角色准备阶段开始或结束阶段结束时，你可对其使用【杀】，同一回合限一次。", False),
    ("menggong", "猛攻", "每轮限两次，需要使用或打出【杀】且手牌无【杀】时，你可展示手牌并亮出牌堆顶一张牌。若为此次可用的【杀】，使用或打出之；否则获得之，本轮此技能失效。", False),
), half_heart=True, region=Region.KALOS)
_hero("medicham", "恰雷姆", Faction.WILD, Gender.NONE, 4, (
    ("mingxiang", "冥想", "锁定技，初始为攻势。攻势：你的【杀】伤害+1；守势：每回合首次将受到的伤害-1。每回合首次造成或受到伤害后，切换姿态。", False, "locked"),
    ("zhuanshi", "切换姿态", "出牌阶段限一次，你可弃置一张牌切换姿态。", False),
), region=Region.HOENN)
_hero("chansey", "吉利蛋", Faction.WILD, Gender.NONE, 4, (
    ("qiyuan", "祈愿", "结束阶段，你可弃置一张红色牌，令一名角色获得【愿】（每人一枚）。其下个准备阶段移除【愿】：期间累计减少至少2点体力，则回复1点体力并摸一张牌；否则摸两张牌。", False),
    ("zhiyu", "治愈", "每轮限一次，拥有你的【愿】的角色进入濒死时，你可移除其【愿】，令其回复1点体力。", False),
), region=Region.KANTO)
_hero("gardevoir", "沙奈朵", Faction.WILD, Gender.NONE, 3, (
    ("tegong", "特攻", "每回合限一次，【杀】指定有手牌的目标后，你可随机展示其一张手牌。若与此杀花色相同，其不可用【闪】响应；否则弃置该牌。", False),
    ("gaoyin", "高音", "锁定技，你的【杀】对装备区有有效防具的角色造成的伤害+1。", False, "locked"),
), half_heart=True, region=Region.HOENN)
_hero("comfey", "花疗环环", Faction.WILD, Gender.NONE, 4, (
    ("yaowen", "妖吻", "对其他角色造成伤害后，你可令其选择：交给你一张牌，或令你指定的一名已受伤角色回复1点体力。结束阶段，若本回合未造成伤害，你可弃置一张红色牌，令一名其他角色回复1点体力。", False),
), region=Region.ALOLA)
_hero("bisharp", "劈斩司令", Faction.WILD, Gender.NONE, 4, (
    ("mixuan", "突袭", "出牌阶段限一次，当你使用【杀】指定唯一目标时，你可选择其两张牌，双方各秘密选择其中至少一张。其弃置自己选择的牌。若双方共同选择的牌数为0，你可令此杀伤害+1或不可被响应；为1，你获得自己选择且未被其选择的牌（若有）；为2，此杀无效，你立即结束本阶段。", False),
), region=Region.UNOVA)
_hero("terrakion", "代拉基翁", Faction.WILD, Gender.NONE, 4, (
    ("jinzhan", "近战", "锁定技，你计算与其他角色的距离时-1。", False, "locked"),
    ("yingyong", "英勇", "出牌阶段，你可将手牌中的【杀】当【决斗】使用，目标须与你距离为1。每回合每名角色限一次，合计至多两次。", False),
), region=Region.UNOVA)
_hero("kartana", "纸御剑", Faction.WILD, Gender.NONE, 3, (
    ("paper", "纸御", "锁定技，受到普通【杀】造成的伤害后，摸一张牌；将受到其他伤害时，伤害+1。", False, "locked"),
    ("jianren", "剑刃", "出牌阶段每回合限两次，声明使用【杀】时，可弃置一张其他牌并选择一项或两项：①对其中一名目标伤害+1；②此杀不计次数（次数用尽亦可）。背水（每回合限一次）：此杀结算后，其存活目标可依次视为对你使用无距离限制且不计次数的普通【杀】。", False),
), half_heart=True, region=Region.ALOLA)
_hero("victini", "比克提尼", Faction.WILD, Gender.NONE, 4, (
    ("reyan", "热焰", "出牌阶段限一次，你可选择本局未选择过的一项：①弃置一张牌；②失去1点体力；③翻面。然后对一名其他角色造成1点火焰伤害。若其因此死亡，你摸两张牌。", False),
    ("shengxing", "胜星", "出牌阶段限一次，你可失去1点体力或减1点体力上限，令至多X名角色各摸一张牌（X为【热焰】已选择的选项数）。", False),
), region=Region.UNOVA)
_hero("dragonite", "快龙", Faction.WILD, Gender.NONE, 4, (
    ("shensu", "神速", "每轮开始时，你可弃置一张牌，视为使用无距离限制的普通【杀】。若造成伤害，重置【多鳞】。", False),
    ("duolin", "多鳞", "限定技，将受到伤害时，你可令伤害-1；若你未受伤，改为防止此次伤害。", False, "limited"),
), region=Region.KANTO)
_hero("machamp", "怪力", Faction.WILD, Gender.NONE, 4, (
    ("baolie", "爆裂", "每回合限一次，【杀】对其他角色造成伤害后，你可弃置其一个区域内至多两张牌（手牌随机）。", False),
    ("wufang", "无防", "锁定技，出牌阶段首张使用的伤害牌不可被目标响应；你不能响应其他角色使用的伤害牌。", False, "locked"),
), region=Region.KANTO)
_hero("gallade", "艾路雷朵", Faction.WILD, Gender.NONE, 4, (
    ("buqu", "不屈", "限定技，结束阶段，若本回合满足任一条件，可执行对应效果：①未摸牌，摸两张牌；②未使用牌，可对一名其他角色造成1点伤害。乘势：当前回合结束后，可执行一个额外回合。", False, "limited"),
    ("zhengyi", "正义", "每轮限两次，同一回合限一次。其他角色成为延时或伤害锦囊的唯一目标时，若你可成为其目标，可摸一张牌并代替之。此牌使用结算后，可视为对使用者使用无距离限制且不计次数的【杀】。", False),
), region=Region.HOENN)
_hero("aegislash", "坚盾剑怪", Faction.WILD, Gender.NONE, 3, (
    ("zhanzi", "战姿", "初始为盾姿。准备阶段，你可选择剑姿或盾姿：剑姿，你直接以技能造成的伤害及受到的伤害均+1；盾姿，【杀】将对你造成伤害时，使用者须弃置一张手牌，否则伤害-1。", False),
    ("yingqiu", "影球", "每回合限一次，出牌阶段主动使用的伤害牌结算后，你可弃置一张黑色牌，视为对其一名目标使用【杀】（不计次数）。若造成伤害，获得【影袭】至回合结束。", False),
), region=Region.KALOS)
_granted("aegislash",
         ("jianzi", "剑姿", "锁定技，你使用技能造成的伤害均+1，你受到的伤害均+1。", "locked"),
         ("dunzi", "盾姿", "锁定技，你被杀命中时，使用者需额外丢弃一张手牌，否则伤害-1。", "locked"),
         ("yingxi", "影袭", "出牌阶段限一次，对攻击范围内一名其他角色造成1点伤害。若其仍存活，其对你造成1点伤害。", "common"))
_hero("absol", "阿勃梭鲁", Faction.WILD, Gender.NONE, 4, (
    ("zai_e", "灾厄", "对其他角色造成伤害后，你可将一张手牌背面置于其处，称为【厄】（每人至多三张）。若其此前没有【厄】，你摸一张牌。其准备阶段可弃置一张手牌并翻开最上方【厄】：花色相同则获得之并可重复，否则盖回并停止。随后若仍有三张【厄】，其失去3点体力，存活则获得全部【厄】。", False),
), region=Region.HOENN)
_hero("mightyena", "大狼犬", Faction.WILD, Gender.NONE, 3, (
    ("zhanhou", "战吼", "出牌阶段开始时，你可弃置一张牌，令本阶段下一次造成的伤害+1。", False),
    ("tanlan", "贪婪", "对其他角色造成伤害后，你摸等同于伤害值的牌（每回合至多两张）。", False),
), region=Region.HOENN)
_hero("pachirisu", "咚咚鼠", Faction.WILD, Gender.NONE, 4, (
    ("jianang", "颊囊", "出牌阶段，当你使用【桃】、【酒】或【无中生有】时，你可以选择延迟其作用，并在此阶段后的一个合适时机生效，此效果只可同时存在一次。另外，若于此期间你至少进行了一个回合，你回复一点体力。", False),
), region=Region.KALOS)
_hero("infernape", "烈焰猴", Faction.WILD, Gender.NONE, 4, (
    ("dianran", "点燃", "出牌阶段限一次，弃置一张红色牌，令本阶段下一张【杀】改为火【杀】。此杀造成伤害后，可弃置受伤角色一张装备牌。", False),
    ("menghuo", "猛火", "觉醒技，当你处于濒死状态时，你须减一点体力上限并将体力变为等同于全场最少者，然后更新【点燃】（锁定技，你使用【杀】或【万箭齐发】造成的伤害均为火焰伤害），并获得【灼炎】（每当你将造成一次火焰伤害时，若目标体力比你多，你可令该伤害+1）。当前回合结束后，你可以执行一个额外的回合。", False, "awaken"),
), region=Region.SINNOH)
_granted("infernape", ("zhuoyan", "灼炎", "每当你将造成一次火焰伤害时，若目标体力比你多，你可令该伤害+1。", "common"))
_hero("manectric", "雷电兽", Faction.WILD, Gender.NONE, 4, (
    ("bilei", "避雷", "每阶段限一次，当一次雷属性伤害即将生效，你可以选择：1.取消之并回复一点体力 2.转移之。", False),
    ("jingdian", "静电", "出牌阶段，你可以弃置一张牌，令你于本阶段的下一次伤害变为雷属性。", False),
    ("xudian", "蓄电", "觉醒技，当你造成至少3点雷属性伤害时，你须减一点体力上限并更新【静电】（锁定技，你造成的伤害均为雷属性）", False, "awaken"),
), region=Region.HOENN)
_hero("flygon", "沙漠蜻蜓", Faction.WILD, Gender.NONE, 3, (
    ("fuyou", "浮游", "锁定技，你不能成为【过河拆桥】的目标。当你处于【沙隐】状态，你亦不能成为【顺手牵羊】的目标。", False, "locked"),
    ("liusha", "流沙", "结束阶段，你可将牌堆顶一张牌置为【沙】（至多三张）。若本回合未造成伤害，进入沙隐至下个回合开始：回合外响应【南蛮入侵】【决斗】【万箭齐发】【杀】时，可将与被响应牌同花色的【沙】当所需【杀】或【闪】。", False),
    ("shayu", "沙狱", "限定技，将受到伤害时，你可弃置全部【沙】（至少一张），防止之。", False, "limited"),
), region=Region.HOENN)
_hero("zoroark", "索罗亚克", Faction.WILD, Gender.NONE, 4, (
    ("huanying", "幻影", "选将时，你可选择另一张分发给你的武将牌作为伪装，并复制其一项可复制的非锁定技至解除伪装。首次受到伤害后，公开场上存在幻影；每名其他角色于其下个准备阶段可质疑一名其他存活角色：猜中则解除伪装、质疑者摸一张牌；猜错则质疑者弃置一张手牌。你也可于出牌阶段主动解除伪装。", False),
    ("dahan", "大喊", "限定技，出牌阶段，你可先解除伪装，对攻击范围内所有其他角色各造成1点伤害。随后其中体力小于你的存活角色可依次视为对你使用无距离限制的【杀】。", False, "limited"),
), region=Region.UNOVA)
_hero("ditto", "百变怪", Faction.WILD, Gender.NONE, 3, (
    ("bianshen", "变身", "准备阶段，你可复制一名其他角色的一项可复制技能，替换此前以此法获得的技能，至下个回合开始。", False),
    ("tidai", "替代", "每回合限一次，成为其他角色的牌或技能目标后、效果结算前，你可复制来源的一项可复制技能，至此次对你的效果结算完成。", False),
), half_heart=True, region=Region.KANTO)
_hero("lucario", "路卡利欧", Faction.WILD, Gender.NONE, 3, (
    ("bodong", "波动", "【杀】指定目标后，你可增加一名与你距离为1的目标。", False),
    ("bodao", "波导", "每回合限一次，当你将造成或受到伤害时，伤害来源可防止之并摸等同于伤害值的牌；若你不是伤害来源，你亦摸一张牌。", False),
), region=Region.SINNOH)
_hero("gliscor", "天蝎王", Faction.WILD, Gender.NONE, 4, (
    ("duci", "毒刺", "游戏开始时，你获得唯一的【毒】，初始为阳。每回合限一次，对其他角色造成或受到其造成的伤害后，可将【毒】转移给该角色；若其已有【毒】，可收回至自己。持有者拥有【中毒】。", False),
    ("zhongdu", "中毒", "锁定技，转换技，准备阶段，阳：弃置一张手牌，否则失去1点体力；阴：弃置一张装备区的牌，否则失去1点体力。", False, "locked"),
    ("duliao", "毒疗", "锁定技，你的【中毒】改为：阳，摸一张牌；阴，获得其他角色的一张装备牌。无合法装备牌时仍失去1点体力。", False, "locked"),
), region=Region.SINNOH)
_hero("ferrothorn", "坚果哑铃", Faction.WILD, Gender.NONE, 3, (
    ("tieci", "铁棘", "锁定技，每回合每名来源限一次，受到其他角色造成的非反伤伤害后，若场上无你的【种】，令来源获得【种】；若来源拥有你的【种】，对其造成1点反伤。", False, "locked"),
    ("jisheng", "寄生", "锁定技，结束阶段，若无你的【种】，令一名其他角色获得【种】；否则按持有者满足的条件执行：①体力不小于你，其失去1点体力，你回复1点体力；②手牌数不小于你，你获得其一张手牌。乘势：可移除【种】。", False, "locked"),
), region=Region.UNOVA)
_hero("garchomp", "烈咬陆鲨", Faction.WILD, Gender.NONE, 4, (
    ("shepi", "蛇皮", "锁定技，每回合限一次，受到其他角色造成的伤害后，其选择失去1点体力或获得一枚【鳞】（每人至多两枚）。有【鳞】的角色手牌上限-1。", False, "locked"),
    ("nilin", "逆鳞", "出牌阶段限一次，选择一名有【鳞】的其他角色，移除其全部【鳞】并弃置其等量的牌。然后选择一项：①对其造成1点伤害，然后翻面；②额外选择至多两名有【鳞】的角色，仅执行移鳞与弃牌。背水：失去此技能。", False),
), region=Region.SINNOH)
_hero("klinklang", "齿轮怪", Faction.WILD, Gender.NONE, 3, (
    ("huandang", "换挡", "锁定技，游戏开始时获得两个【齿】。准备阶段，若【齿】不少于2，你可执行一个额外出牌阶段；若不少于1，你摸一张牌。", False, "locked"),
    ("feipan", "飞盘", "出牌阶段，你可移除任意数量的【齿】（至少一个），对一名其他角色造成等量伤害。", False),
), region=Region.UNOVA)
_hero("zangoose", "猫鼬斩", Faction.WILD, Gender.NONE, 4, (
    ("silie", "撕裂", "当你使用【杀】造成伤害后，你可令目标一张手牌或装备牌获得【切裂】（每名角色限一张）。", False),
), region=Region.HOENN)
_hero("quagsire", "沼王", Faction.WILD, Gender.NONE, 4, (
    ("chidun", "迟钝", "结束阶段，若你本回合未造成伤害，你可摸两张牌，然后选择一项：①弃置一张牌；②翻面。", False),
    ("tianran", "天然", "锁定技，你造成及受到的伤害至多为1。", False, "locked"),
), region=Region.JOHTO)
_hero("magearna", "玛机雅娜", Faction.WILD, Gender.NONE, 3, (
    ("jiqiao", "机巧", "出牌阶段，你可额外使用X张【杀】；你的回合内前Y次使用【杀】时，你可摸一张牌。（X、Y初始均为1）", False),
    ("hunxin", "魂心", "当你杀死一名其他角色后，你可令【机巧】的X或Y永久+1。", False),
), armour=1, region=Region.ALOLA)
_hero("mamoswine", "象牙猪", Faction.WILD, Gender.NONE, 4, (
    ("bingli", "冰砾", "限定技，其他角色准备阶段开始时，你可移除全部护甲（至少1点），对其造成等量普通伤害。若其因此死亡，重置此技能。", False),
    ("houzhi", "厚脂", "转换技，结束阶段，若你自上个结束阶段结束以来：阳，未成为【杀】的目标；阴，未成为其他伤害牌的目标，你获得1点护甲。", False),
), region=Region.SINNOH)
_hero("keldeo", "凯鲁迪欧", Faction.WILD, Gender.NONE, 4, (
    ("shenjian", "神剑", "使用【杀】指定目标后，你可令其中任意名目标改为打出【杀】而非【闪】响应此杀。每回合限一次，此法使用的【杀】造成过伤害后，你可摸一张牌。", False),
), region=Region.UNOVA)
_hero("greninja", "忍蛙", Faction.WILD, Gender.NONE, 3, (
    ("bianhuan", "变幻", "每回合首个出牌阶段，使用第一张牌时，按类别执行：基本，本回合下一次【杀】伤害或【桃】回复量+1；锦囊，结算后可视为使用无距离限制的【顺手牵羊】；装备，结算后可视为使用无距离限制且不计次数的【杀】。本技能生成的牌不计入首牌。", False),
    ("qianban", "牵绊", "觉醒技，首次杀死一名其他角色后，选择一项：①【变幻】改为前两张，同类别每回合限一次；②加1点体力上限并回复1点体力，此后摸牌阶段多摸一张牌。", False),
), region=Region.KALOS)
_hero("meloetta", "美洛耶塔", Faction.WILD, Gender.NONE, 3, (
    ("wubu", "舞步", "转换技，阳：出牌阶段限一次，你可将一张非基本牌当【杀】使用；阴：出牌阶段限一次，你可将一张基本牌当【决斗】使用。", False),
    ("jiepai", "节拍", "每回合限一次，当你第二次使用某一类别的基本牌或锦囊牌时，你可令此牌对其中一名目标额外结算一次。", False),
), half_heart=True, region=Region.UNOVA)
_hero("blaziken", "火焰鸡", Faction.WILD, Gender.NONE, 4, (
    ("shengquan", "升拳", "出牌阶段限X次，你可将一张牌当不计入次数的【杀】使用，指定至多Y名体力不小于你的角色。若此杀造成过伤害，你摸Z张牌。（X、Y、Z初始均为1）", False),
    ("jiasu", "加速", "蓄力技（3/3），结束阶段，你可失去1点体力或减1点体力上限，并消耗1点蓄力点，令【升拳】的一项数值+1（每项至多强化两次）。", False),
), region=Region.HOENN)
_hero("mew", "梦幻", Faction.WILD, Gender.NONE, 4, (
    ("shizu", "始祖", "传说技，每轮限一次，其他关都角色使用其出牌阶段第二种类别的牌结算后，其可亮出牌堆顶一张牌。若为本阶段尚未使用的类别，其可立即使用之；若未使用，你获得此牌。", False, "legendary"),
    ("dongzhi", "动指", "出牌阶段限一次，当你使用的牌结算后，你可亮出牌堆顶一张牌：若其类别已记录，弃置之；若未记录且可使用（无视次数限制），记录其类别并使用之，重复此流程；若未记录但不可使用，令一名角色获得之。未继续使用牌时结束流程，阶段结束时清除记录。", False),
), region=Region.KANTO)
_hero("alakazam", "胡地", Faction.WILD, Gender.NONE, 3, (
    ("moshou", "魔守", "锁定技，你只能受到【杀】或【决斗】造成的伤害。", False, "locked"),
    ("qiangnian", "强念", "每回合限一次，当你使用【杀】指定一名目标时，你可各展示你与其一张手牌。若颜色相同，弃置这两张牌且此杀对其伤害+1；否则，你获得其展示的牌。", False),
), region=Region.KANTO)
_hero("delphox", "妖火红狐", Faction.WILD, Gender.NONE, 4, (
    ("moshu", "魔术", "当你造成伤害时，你可以获得目标装备区一张牌。若其装备区没有牌，改为弃置其一张手牌。", False),
), region=Region.KALOS)
_hero("exeggutor", "椰蛋树", Faction.WILD, Gender.NONE, 3, (
    ("zhadan", "炸蛋", "蓄力技（2/3），出牌阶段【杀】【决斗】各限一次，你可消耗1点蓄力，视为使用一张无距离限制的【杀】或【决斗】。当你的蓄力点降至0时，你回复1点体力；升至3时，你摸一张牌。", False),
    ("shouhuo", "收获", "每回合各限一次，当你造成或受到伤害后，若蓄力未满且有手牌，你可弃置一张手牌，然后获得1点蓄力。", False),
), region=Region.KANTO)
_hero("landorus", "土地云", Faction.WILD, Gender.NONE, 4, (
    ("weixia", "威吓", "出牌阶段开始时，你可令至多两名没有【吓】的角色获得【吓】。拥有【吓】的角色获得【受惊】。", False),
), region=Region.UNOVA)
_granted("landorus", ("shoujing", "受惊", "锁定技，当你将造成伤害时，此伤害-1并移除【吓】；结束阶段，你摸一张牌并移除【吓】。", "locked"))
_hero("shaymin", "雪米", Faction.WILD, Gender.NONE, 4, (
    ("huiguang", "辉光", "出牌阶段限一次，你可选择一项并判定，然后指定一名角色执行对应效果：滋养：其摸一张牌，若为红色，其获得判定牌。绽放：若为黑色，视为你对其使用一张【杀】。", False),
    ("ganen", "感恩", "使命技。成功：准备阶段，若你已通过【辉光】造成至少2点伤害，你须减1点体力上限并获得【天恩】，为「绽放」追加：若为红色，视为你对其使用两张【杀】。失败：准备阶段，若你已通过【辉光】令角色累计获得至少五张牌，为「滋养」追加：若为红桃，其回复1点体力。", False, "mission"),
), region=Region.SINNOH)

_hero("mewtwo", "超梦", Faction.WILD, Gender.NONE, 4, (
    ("jipo", "击破", "出牌阶段限一次，你可展示并弃置一张手牌，令一名其他角色选择：①弃置一张同类别的手牌，视为响应【击破】；②受到你造成的1点伤害。", False),
    ("weiya", "威压", "每回合限一次，其他角色响应你使用的伤害牌或【击破】后，你可令其选择弃置一张牌或令你摸一张牌。", False),
    ("nixi", "逆袭", "传说技，每轮限一次，其他关都角色受到有来源的伤害后，其可交给你一张牌，然后你可视为对伤害来源使用一张无距离限制的【杀】。", False, "legendary"),
), region=Region.KANTO)
_hero("hooh", "凤王", Faction.WILD, Gender.NONE, 4, (
    ("shenghuo", "圣火", "每回合限一次，当你使用【杀】指定目标后，你可令此杀改为火【杀】。若此杀造成过伤害，你回复1点体力；若你未受伤，改为摸一张牌。", False),
    ("niepan", "涅槃", "限定技，进入濒死时，你可弃置所有手牌及装备牌，将体力回复至2点，然后摸两张牌。", False, "limited"),
    ("hongyu", "虹羽", "传说技，限定技，其他城都角色进入濒死时，你可失去1点体力，令其将体力回复至1点并摸一张牌。", False, "legendary"),
), region=Region.JOHTO)
_hero("lugia", "洛奇亚", Faction.WILD, Gender.NONE, 4, (
    ("shenlin", "深鳞", "锁定技，每轮限一次，若你未受伤，你将受到的伤害-1。", False, "locked"),
    ("qixuan", "气旋", "出牌阶段限一次，你可弃置一张黑色牌，视为对至多两名其他角色使用一张无距离限制且不计次数的【杀】。若本轮已发动【深鳞】，此杀结算后你摸一张牌。", False),
    ("haishen", "海神", "传说技，每轮限一次，其他城都角色将受到伤害时，你可弃置一张牌令伤害-1。若伤害因此被防止，其摸一张牌。", False, "legendary"),
), region=Region.JOHTO)
_hero("groudon", "固拉多", Faction.WILD, Gender.NONE, 4, (
    ("richao", "日照", "准备阶段，你可将天气设为晴天；若场上已有其他天气，须弃置一张牌。晴天时，每回合首次造成伤害后，你可摸一张牌。", False),
    ("duanya", "断崖", "出牌阶段限一次，你可弃置一张红色牌，对距离为1的一名其他角色造成1点伤害。若发动时为晴天，伤害结算后其须弃置一张牌。", False),
    ("dadi", "大地", "传说技，每轮限一次，其他丰缘角色执行晴天回复效果时，其可以不弃置手牌。", False, "legendary"),
), region=Region.HOENN)
_hero("kyogre", "盖欧卡", Faction.WILD, Gender.NONE, 4, (
    ("jiangyu", "降雨", "准备阶段，你可将天气设为雨天；若场上已有其他天气，须弃置一张牌。雨天时，每回合首次使用非延时锦囊结算后，你摸一张牌。", False),
    ("genyuan", "根源", "出牌阶段限一次，你可弃置一张黑色牌，视为使用一张【南蛮入侵】。若发动时为雨天，此牌结算后，你可令其中一名未受到此牌伤害的角色交给你一张手牌。", False),
    ("wangyang", "汪洋", "传说技，每轮限一次，其他丰缘角色通过雨天摸牌后，其可额外摸一张牌，然后交给你一张牌。", False, "legendary"),
), region=Region.HOENN)
_hero("dialga", "帝牙卢卡", Faction.WILD, Gender.NONE, 3, (
    ("shiguang", "时光", "每轮限一次，当你将执行某个阶段时，你可改为执行其上一个阶段。", False),
    ("huisu", "回溯", "每轮限一次，当你将受到伤害时，你可令此伤害-1，然后跳过下个摸牌阶段。", False),
    ("shilv", "时律", "传说技，每轮限一次，其他神奥角色结束阶段，其可弃置一张牌，令你选择：①其立即执行一个额外出牌阶段；②你与其各摸一张牌。", False, "legendary"),
), region=Region.SINNOH)
_hero("palkia", "帕路奇亚", Faction.WILD, Gender.NONE, 4, (
    ("liekong", "裂空", "准备阶段，你可选择至多两名其他角色，直至你下个回合开始，你计算与这些角色的距离视为1。当你对这些角色使用牌指定其为唯一目标时，你摸一张牌。", False),
    ("yakong", "亚空", "每轮限一次，当与你距离不大于1的角色成为伤害牌的唯一目标时，你可弃置一张牌，将目标转移至另一名与你距离不大于1的合法角色。若转移后目标为你，此技能视为没有发动过。", False),
), region=Region.SINNOH)
_hero("reshiram", "莱希拉姆", Faction.WILD, Gender.NONE, 4, (
    ("zhenzhi", "真实", "出牌阶段限一次，你可展示所有手牌并指定一名其他角色，令其选择：①展示所有手牌；②令你摸两张牌。", False),
    ("qingyan", "青焰", "每回合限一次，当你使用【杀】指定目标后，你可令其中一名有手牌的目标展示任意张手牌，然后选择其展示或未展示的全部手牌（至少一张）。若其中红色牌数不少于黑色牌数，此杀对其伤害+1；若其中黑色牌数不少于红色牌数，其不能以所选牌响应此杀（含转化）。", False),
    ("zhenli", "真理", "传说技，每轮限一次，其他合众角色使用牌指定唯一其他角色为目标后，其可展示所有手牌，令你展示目标一张手牌。若其手牌中有与该牌同名的牌，其摸一张牌，且目标不能以所展示的牌响应此牌。", False, "legendary"),
), region=Region.UNOVA)
_hero("zekrom", "捷克罗姆", Faction.WILD, Gender.NONE, 4, (
    ("lixiang", "理想", "使命技：准备阶段，你可以将手牌摸至上限，然后获得X个“梦”标记（X为摸牌数量）。当你造成伤害，或使用第x张牌时，弃置一个“梦”标记。失败：回合结束时，若你有“梦”标记，失去【理想】。", False, "mission"),
    ("leiji", "雷击", "出牌阶段限一次，你可将一张黑色牌当雷【杀】使用。若本回合已发动【理想】，此杀不计入使用次数。", False),
    ("xinian", "信念", "传说技，每轮限一次，其他合众角色准备阶段，其可选择【理想】中的一项作为本回合任务。若其于回合结束时完成任务，你与其各摸一张牌。", False, "legendary"),
), region=Region.UNOVA)
_hero("xerneas", "哲尔尼亚斯", Faction.WILD, Gender.NONE, 4, (
    ("dikong", "地控", "结束阶段，你可将至多三张牌置为【生】。在合理的时机，你可以弃置一张【生】，发动本轮未被选择的一项：1. 对一名濒死角色使用一张【桃】；2. 令命中的【杀】伤害+1；3. 令失去手牌的角色摸两张牌。", False),
    ("yaojing", "妖精", "锁定技，准备阶段，若有【生】，你弃置所有【生】，然后选择一项：①摸等量的牌；②令至多等量的已受伤角色各回复1点体力。", False, "locked"),
    ("yongsheng", "永生", "传说技，每轮限一次，其他卡洛斯角色结束阶段，其可将一张手牌置为你的【生】。若你因此拥有至少两张【生】，其回复1点体力。", False, "legendary"),
), region=Region.KALOS)
_hero("yveltal", "伊裴尔塔尔", Faction.WILD, Gender.NONE, 4, (
    ("guitian", "归天", "每回合限一次，当你造成伤害时，若你：体力不满，回复1点体力；体力值大于目标，获得其一张手牌。", False),
    ("heiyi", "黑翼", "限定技，进入濒死时，你可令至多两名其他角色依次选择交给你一张【桃】或受到你造成的1点伤害。", False, "limited"),
), region=Region.KALOS)
_hero("solgaleo", "索尔迦雷欧", Faction.WILD, Gender.NONE, 3, (
    ("jinshu", "金属", "锁定技，准备阶段，若你的护甲为0，你获得1点护甲。当你失去护甲时，你摸一张牌。", False, "locked"),
    ("shanchong", "闪冲", "每回合限一次，当你使用【杀】指定目标后，你可令此杀无视其中一名目标的防具，并选择：①此杀对其造成伤害后，弃置其一张牌；②消耗1点护甲，令此杀对其伤害+1。", False),
), region=Region.ALOLA)
_hero("lunala", "露奈雅拉", Faction.WILD, Gender.NONE, 3, (
    ("yingdun", "影盾", "锁定技，每轮首次将受到伤害时，若你未受伤，此伤害-1；若伤害因此被防止，你摸一张牌。", False, "locked"),
    ("yingguang", "影光", "出牌阶段限一次，你可将一张黑色牌当【决斗】使用。此牌结算后，若你已受伤，你回复1点体力。", False),
    ("yuelun", "月轮", "传说技，每轮限一次，其他阿罗拉角色在其回合外使用或打出黑色牌后，其可摸一张牌，然后交给你一张牌。", False, "legendary"),
), region=Region.ALOLA)

WILD_HEROES = tuple(_heroes[len(STANDARD_HEROES):])
"""The eighty-five heroes of the wild kingdom: the seventy-two of the six packs of heroes, and the thirteen of
七域传说 (L00, 2026-12-23)."""

HEROES = tuple(_heroes)
def _mode_skill(skill_id: str, name: str, description: str, kind: str = "common") -> None:
    """A skill a mode grants in play (斗地主's 地主 holds 飞扬 and 跋扈): not one any hero starts with and not one
    another skill grants -- the mode lays it on a seat as the game is made.  It lives under the ``landlord``
    namespace, which no playable hero carries; the rules know it by its short name (``feiyang``, ``bahu``), as they
    know the standard heroes' skills'.  Written here so that it has a name and a text, like any skill."""
    _define(f"landlord.{skill_id}", "landlord", name, description, False, kind)


_mode_skill("feiyang", "飞扬", "判定阶段开始时，若你的判定区里有牌，你可以弃置两张手牌，弃掉判定区里的所有牌。")
_mode_skill("bahu", "跋扈", "锁定技，准备阶段开始时，你摸一张牌；你于出牌阶段使用【杀】的次数上限加一。", "locked")

SKILLS = tuple(_skills)
HERO_BY_ID = {hero.hero_id: hero for hero in HEROES}
COPYABLE_SKILLS = frozenset("""
    poge yuzhi bumian zashua qingshen juji qingkuai zhuanai jishi zhencang
    naili chuantou yinhuo zhangsheng yueguang ezuo mozhuang xifa guihuo
    qizha yexi xuqi xueyin quanli xiazai fenxi yuanshi wangpai gupi
    tianen qiangyun yanggong yapo sheshen fanquan shuangren tuipi shengzhang
    xunxing faguang shihuang jubao miwu liuxing jingti yingzhao jifeng
    menggong tegong gaoyin yaowen mixuan jinzhan yingyong zai_e zhanhou tanlan
    jianang dianran bilei jingdian fuyou liusha qiyuan zhiyu bodong bodao
    moshu bingpo zhuoyan weixia huiguang
""".split())
"""The skills that may be copied (the draft's 注册白名单): every wild skill stands in it but the ones the
rules leave out -- the limited and the awaken ones, the skills that copy (幻影, 变身, 替代), the stances
(冥想, 切换姿态, 战姿, 影球), and those that assume what granted them or feed on what another skill lays
(轻羽, 花舞, 气魄, 忍气, 剑姿, 盾姿, 影袭).  索罗亚克 copies only the unlocked ones of these."""

SKILL_BY_ID = {skill.skill_id: skill for skill in SKILLS}
SKILL_BY_NAME = {skill.skill_id.rsplit(".", 1)[-1]: skill for skill in SKILLS}
"""Every skill by the name the rules know it by."""

