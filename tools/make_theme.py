"""Write the default theme, ``pokeshark/themes/sanguosha.json``, from the data.

    python tools/make_theme.py            # writes the file
    python tools/make_theme.py --check    # says whether the file is the one the data gives (exit 1 when not)

The theme holds the words: what a page calls a card, a hero, a skill, a kingdom, a role, a mode, a phase, an
outcome.  The data holds identifiers and numbers, and -- for the standard game -- the same words in Chinese;
so the names of the cards, heroes, skills, kingdoms, modes and difficulties are read from the data, and the rest
(colours, notes, the words of roles, phases and outcomes, which the rules do not have) is written here, and so is
the table that says by its words of what kind a line of the log is (``log_kinds``; 2026-12-11), and the words of the
codex -- the 图鉴 the set-up page opens: how each mode is won, what goes on in each phase of a turn, how the page is
worked, the words the rules use, and what is recommended to a beginner (2026-12-17).
A test fails when the file and the data drift apart (``tests/test_shark_presenter.py``).
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pokeshark.data import cards as card_data  # noqa: E402
from pokeshark.data import heroes as hero_data  # noqa: E402
from pokeshark.data import marks as mark_data  # noqa: E402
from pokeshark.data import modes as mode_data  # noqa: E402
from pokeshark.data import packs as pack_data  # noqa: E402
from pokeshark import presenter  # noqa: E402
from pokeshark.engine.state import GamePhase  # noqa: E402

OUT = ROOT / "pokeshark" / "themes" / "sanguosha.json"

KINGDOMS = {
    "wei": {"name": "魏", "colour": "#5b9bd8"},
    "shu": {"name": "蜀", "colour": "#dd6b66"},
    "wu": {"name": "吴", "colour": "#4fae84"},
    "qun": {"name": "群", "colour": "#a6a6a6"},
    "wild": {"name": "野", "colour": "#b07fd6"},
}

CARD_COLOURS = {
    "basic": "#b5553f",
    "trick": "#4c8a5c",
    "equipment": "#4f6fae",
    "environment": "#b8862b",
}

ROLES = {
    "lord": {"name": "主公", "colour": "#e2b23a"},
    "loyalist": {"name": "忠臣", "colour": "#5b9bd8"},
    "rebel": {"name": "反贼", "colour": "#dd6b66"},
    "turncoat": {"name": "内奸", "colour": "#ad91e9"},
    "landlord": {"name": "地主", "colour": "#e2b23a"},
    "peasant": {"name": "农民", "colour": "#5b9bd8"},
}

ROLE_MARKS = {
    "title": {"name": "标记身份"},
    "none": {"name": "???"},
    "auto": {"name": "自动", "note": "身份牌由电脑推断：按各家公开的出牌（谁打了主公、谁按兵不动……）标出最可能的身份，随局面刷新。"},
    "manual": {"name": "手动", "note": "身份牌由你来标：点暗将的身份牌，在它旁边的小框里选一个身份，??? 清除。只是给自己看的记号，不影响对局。"},
}
"""The marks of identity (``presenter.AUTO`` and ``MANUAL``, 2026-12-29): what the setting of a game is called (``title``), the word
of the option that clears a mark (``none``) and the two ways -- shown among the settings of a game, each with its note as its tool
tip (until the user's second word of that day they were two keys of the set-up)."""

SIDES = {
    "player_side": {"name": "我方", "colour": "#e2b23a"},
    "opposing_side": {"name": "对手", "colour": "#dd6b66"},
    "ai_side": {"name": "电脑", "colour": "#dd6b66"},
}

MODE_NOTES = {
    "duel": "与一名武将一对一单挑，先击败对方者获胜。",
    "two_heroes": "一名地主与两名农民对战，身份公开；地主打倒两名农民获胜，农民打倒地主获胜。",
    "happy_pair": "二对二的组队对战，队伍公开；先打倒对方一队的一方获胜。",
    "five_player_identity": "五人身份局，只有主公的身份公开；主公一方剿灭反贼与内奸，反贼刺杀主公，内奸伺机取胜。",
    "eight_player_identity": "八人身份局，只有主公的身份公开；主公一方剿灭反贼与内奸，反贼刺杀主公，内奸伺机取胜。",
    "arena": "双方轮流选将，各派三名角色依次上阵单挑；先击败对方全部角色的一方获胜。",
}

MODE_CAMPS = {
    "duel": "我方1，电脑1",
    "two_heroes": "地主1，农民2",
    "happy_pair": "我方2，电脑2",
    "five_player_identity": "主公1，忠臣1，反贼2，内奸1",
    "eight_player_identity": "主公1，忠臣2，反贼4，内奸1",
    "arena": "我方3，电脑3",
}
"""Who sits on which camp, in a line -- the first line of the set-up's note of a mode (2026-12-30, the user's word:
介绍改成两行，第一行为阵营配置，如"主公1，反贼2，..."或（地主1，农民2）; the second is ``MODE_NOTES``).  The words are
the theme's own: the roles for an identity game, the sides for the two that are dealt (``SIDES``)."""

PHASES = {
    "preparation": "准备阶段",
    "judgment": "判定阶段",
    "draw": "摸牌阶段",
    "play": "出牌阶段",
    "discard": "弃牌阶段",
    "end": "结束阶段",
}

OUTCOMES = {"win": "胜", "loss": "负", "draw": "平", "unfinished": "未分胜负"}
"""One word each, for a tally."""

HEADLINES = {"win": "你赢了", "loss": "你输了", "draw": "平局", "unfinished": "这一局没有打完"}
"""The big line of the page at the end of a game."""

RESULTS = {
    "player_side_win": "",          # the headline says it: this is the side the person plays
    "player_side_loss": "",
    "opposing_side_win": "对手赢了",
    "ai_side_win": "电脑赢了",
    "landlord_side_win": "地主赢了",
    "peasant_side_win": "农民赢了",
    "lord_side_win": "主公和忠臣赢了",
    "rebel_side_win": "反贼赢了",
    "turncoat_side_win": "内奸赢了",
    "draw": "不分胜负",
    "unfinished": "",
}
"""Which side won, for the line under the headline; empty when the headline says it."""

SLOTS = {
    "weapon": "武器",
    "armor": "防具",
    "horse_plus_one": "+1 马",
    "horse_minus_one": "-1 马",
}
"""The equipment slots of a seat, and so the tag on a card that goes into one."""

SUIT_NAMES = {"spades": "黑桃", "hearts": "红桃", "clubs": "梅花", "diamonds": "方块"}

GENDERS = {"男性": "male", "女性": "female", "无性别": "none"}

SKILL_KINDS = {"locked": "锁定技", "limited": "限定技", "awaken": "觉醒技", "mission": "使命技",
               "legendary": "传说技", "spent": "已用", "gained": "获得"}
"""What a page writes beside the name of a skill that is not simply chosen (``common`` says nothing)."""

MARKS = {
    "turned": "翻面",
    "turned_tip": "武将牌背面朝上：跳过下一个回合，然后翻回正面。",
    "cut": "切裂",
    "cut_tip": "{card}被标记为【切裂】：不能使用，装备着的失效。",
    "hidden": "{count} 张背面朝上，你看不到",
}
"""What stands on a seat's plate for what the skills of the wild kingdom left on it (``presenter.seat_marks``): the
chip of a card turned over, what is said of a card marked 切裂, and of cards of a pile this seat may not see."""

END_REASONS = {
    "normal": "",
    "resigned": "你认输了。",
    "exit_to_menu": "你中途离开了这一局。",
    "ai_simulation_turn_limit": "回合数到了上限，这一局不再往下走。",
    "no_survivors": "没有人活着。",
    "C-04_insufficient_cards": "牌堆不够了。",
}

# -- the codex (图鉴, 2026-12-17) -------------------------------------------------------------------------------
# What the set-up page opens beside its key: every hero with what its skills do, every card with what it does, and how
# the game is played and where a beginner begins (``presenter.codex_view``).  The names and the texts of skills and cards
# are the data's; the rest of the words are here.

CARD_CATEGORIES = {"basic": "基本牌", "trick": "锦囊牌", "equipment": "装备牌", "environment": "环境牌"}
"""The kinds of cards by name: how the codex groups the cards (the fourth is the pack 万象天境's, 2026-12-23)."""
ENVIRONMENT_WORDS = {"weather": "天气", "terrain": "场地", "hazard": "钉子", "aura": "光环"}
"""The four subtypes of an environment card, as a card's small word names them."""

MODE_WINS = {
    "duel": "先打倒对方的一方赢。",
    "two_heroes": "地主要打倒两名农民；农民只要打倒地主，两个农民一起赢。",
    "happy_pair": "你和队友一起打倒电脑那边的两个角色；哪一队先全部倒下，另一队赢。",
    "five_player_identity": "主公和忠臣要打倒所有反贼和内奸；反贼要打倒主公；内奸要等别的角色都倒下、只剩自己和主公时，再打倒主公。",
    "eight_player_identity": "和五人身份局一样：主公和忠臣要打倒所有反贼和内奸；反贼要打倒主公；内奸要留到最后。",
    "arena": "双方各三名角色按锁定的顺序上擂台，被击败就换下一名上场；谁的角色先用光谁就输。",
}
"""How each mode is won, in a line -- for the codex; the set-up's note of a mode (``MODE_NOTES``) says how it is dealt."""

PHASE_NOTES = {
    "preparation": "回合开始。多数武将在这里什么都不做；有些技能在此时发动，比如地主的【跋扈】。",
    "judgment": "判定区里的延时锦囊（【乐不思蜀】、【闪电】）在这里一张一张判定：翻开牌堆顶的一张牌看结果，"
                "然后这张延时锦囊弃置（【闪电】没劈中就传给下一名角色）。判定区里没有牌时直接过去。",
    "draw": "摸两张牌。斗将的第一回合、欢乐成双第一轮的一号位只摸一张；个别技能会多摸、少摸或改成别的。",
    "play": "使用手牌：出【杀】、用锦囊、装装备、发动技能。【杀】每个出牌阶段通常只能出一次，而且只能打攻击范围内的角色。"
            "没有要出的了就点「结束回合」。",
    "discard": "手牌多于当前体力时，弃到等于当前体力：当前体力就是手牌上限（个别技能会改它）。",
    "end": "回合的最后。有些技能在此时发动，比如貂蝉的【闭月】。",
}
"""What goes on in each phase of a turn, for the codex."""

ROUTE = (
    ("duel", "两个人，没有身份，规则最少。用它认牌：什么是【杀】【闪】【桃】，怎么装装备，你的武将怎么用。"),
    ("happy_pair", "你和电脑队友一伙，对两个电脑。学会把【桃】留给队友，先看谁是同伙。"),
    ("five_player_identity", "身份藏起来的五个人。开始从别人的出牌里猜：谁是反贼，谁是内奸。"),
    ("two_heroes", "你是一个人对两个电脑，或者和电脑队友一起打地主。地主多两个技能，学会应付以一敌二。"),
    ("eight_player_identity", "人最多、最长的一局，前面学的都用上。"),
)
"""The modes in the order the codex recommends them to a beginner, each with why."""

RECOMMENDED_HEROES = {
    "standard": (
        ("guanyu", "【武圣】红色的牌都能当【杀】出，手里不缺杀。"),
        ("zhaoyun", "【龙胆】【杀】和【闪】可以互相当，攻守都行。"),
        ("zhangfei", "【咆哮】出牌阶段【杀】没有次数限制。"),
        ("lvbu", "【无双】是锁定技，不用操作：对方要两张【闪】才躲得开你的【杀】。"),
        ("huatuo", "【急救】【青囊】能救自己也能救别人，有队友的模式里很吃香。"),
    ),
    "wild": (
        ("delphox", "只有【魔术】一个技能：造成伤害时拿走目标的一件装备，它没有装备就弃它一张手牌。"),
        ("terrakion", "【近战】是锁定技，不用操作：你到别人的距离 −1。【英勇】把【杀】当【决斗】用。"),
        ("mightyena", "【战吼】【贪婪】多打伤害、多摸牌，打法直来直去。"),
        ("aipom", "只有【珍藏】一个技能：牌离开你的区域时可以拿回来，再弃一张。"),
    ),
}
"""The heroes the codex recommends to a beginner, by pool, each with why -- short skills and nothing to remember."""

CODEX = {
    "title": "图鉴",
    "back": "返回",
    "to_list": "回到列表",
    "tabs": {"heroes": "武将", "cards": "牌", "how": "玩法"},
    "lord_skill": "主公技",
    "gained": "对局中获得",
    "mode_skill": "地主的技能",
    "vigour": "{hp} 点体力",
    "players": "{count} 人",
    "turn_intro": "游戏按逆时针的顺序一个回合接一个回合，每个回合有六个阶段：",
    "kill_prize": "身份局里，杀死反贼的人摸三张牌；主公错杀了忠臣，要弃掉自己的全部手牌和装备。角色阵亡时身份公开。",
    "heroes_intro": "先挑技能短、不用记连招的。点名字可以看它的技能。",
    "how": [
        {"id": "basics", "name": "这个游戏怎么玩", "lines": [
            {"text": "你是一名武将，和电脑控制的武将对打。开局每人四张手牌（个别模式有例外，见「各模式怎么赢」）。"
                     "轮到你时先摸牌（一般是两张），再出牌：【杀】和锦囊削别人的体力，【闪】和【桃】保自己，"
                     "装备牌装上以后一直有效。体力降到 0 又没有人用【桃】救，就阵亡了。"},
            {"text": "你的技能在你的角色卡旁边，是把牌打活的另一条路。每个武将的技能在「武将」一页里都查得到，"
                     "每种牌做什么在「牌」一页里。"},
            {"text": "第一次玩：开局页选「斗将：1v1」，武将用「新手推荐」里给的，先打两局把基本牌认熟，再去试有队友和身份的模式。"},
        ]},
        # how each mode is won: one entry of the data's modes after another (``presenter.codex_view``)
        {"id": "wins", "name": "各模式怎么赢"},
        # the phases of a turn: ``turn_intro``, then a phase with ``PHASE_NOTES`` for each (``presenter.codex_view``)
        {"id": "turn", "name": "一回合的六个阶段"},
        {"id": "controls", "name": "怎么操作", "inline": True, "lines": [
            {"name": "出牌", "text": "轮到你时，能出的手牌亮着。点一张手牌把它拿起来，再点牌桌上带蓝框的角色当目标，"
                                     "最后点右边的「使用」。不需要目标的牌（比如【万箭齐发】、装备），拿起来以后直接点「使用」。"},
            # a card dragged to where it is used (2026-12-25, the user's word: 手牌使用拖动法使用; 2026-12-26:
            # 响应出牌（如响应杀出闪，响应决斗出杀），也加上拖动功能)
            {"name": "拖动出牌", "text": "也能把能出的手牌拖出去用。不需要选目标的牌，拖到牌桌中间松手就用了；要选角色的牌，拖到"
                                       "带蓝框的角色上，它的角色牌变淡时松手就用了；拖到不能选的角色上，那张角色牌变浅红。"
                                       "在别处松手是放弃，原来选的牌不变。"},
            {"name": "拖动响应", "text": "别人对你出【杀】、拼【决斗】要你打出，或者问你要不要用【无懈可击】、【桃】的时候，能打"
                                       "出的牌也能拖：拖到牌桌中间松手就打出去了。弃牌、交牌这些不算，照旧选牌点键。"},
            {"name": "换一张", "text": "点另一张能出的手牌就换成它；再点一次手里这张就放下。「取消」放下全部选择。"},
            {"name": "交回合", "text": "点「结束回合」。手牌太多会进入弃牌：选出要弃的牌，点「弃置」。"},
            {"name": "被问到时", "text": "别人对你出【杀】、用锦囊，或者要你交牌时，手牌上方写着要你做什么，能用的牌亮着。"
                                       "选出牌，点右边的键（「使用」「弃置」或「确定」）；可以不答的就点「取消」。要点角色时，"
                                       "点牌桌上带蓝框的角色。"},
            {"name": "技能", "text": "能发动的技能是你角色卡旁边的一个键：点它，再照手牌上方的提示选牌、选人。"
                                   "写着「锁定技」的不用点，条件到了自己生效。"},
            {"name": "看别人的技能", "text": "鼠标停在别人的角色牌上能看到它的技能；手机上点一下角色牌，再点别处收起。"},
            {"name": "看过程", "text": "桌子中间是正在结算的牌。「战报」按回合记下发生的每一件事：「战斗」只看要点，「全部」看每一句。"},
            {"name": "交给电脑", "text": "「托管」让电脑替你出牌，再点一次收回来。「1×」「2×」「4×」是节奏。"},
            {"name": "认输和离开", "text": "「认输」要点两下确认，这一局按你输了记；「离开」回到开局页，没打完的一局不记录。"},
            {"name": "阵亡以后", "text": "你倒下而这一局还没分胜负时，页面一回合一回合地看电脑打完；点「直接看结局」跳到结果。"
                                       "一局结束后可以「再来一局」（同样的设置）或「返回开局」。"},
        ]},
        {"id": "terms", "name": "常见术语", "inline": True, "lines": [
            {"name": "使用", "text": "让一张牌生效：出【杀】、用锦囊、装装备。"},
            {"name": "打出", "text": "把牌亮出来应付一个要求，比如出【闪】躲【杀】、出【杀】应付【决斗】；打出的牌不结算，进弃牌堆。"},
            {"name": "判定", "text": "翻开牌堆顶的一张牌，看它的花色和点数，这就是判定的结果；这张牌叫判定牌。"},
            {"name": "濒死", "text": "体力降到 0 就进入濒死：从当前回合的角色起，每个人依次可以用【桃】救它；救回 1 点体力就活过来，"
                                     "没人救就阵亡。"},
            {"name": "距离", "text": "两个角色之间的距离，按活着的座位沿两个方向数，取近的一边，相邻是 1。"
                                     "【+1 马】让别人到你更远，【−1 马】让你到别人更近。"},
            {"name": "攻击范围", "text": "你的【杀】够得着多远。没装武器时是 1，只能打距离 1 的角色；武器牌上写着它的范围。"},
            {"name": "手牌上限", "text": "弃牌阶段能留的手牌数，等于当前体力。"},
            {"name": "拼点", "text": "双方各亮出一张手牌比点数：K 最大、A 最小，点数大的赢，一样大没人赢；亮出的牌进弃牌堆。"},
            {"name": "翻面", "text": "武将牌翻到背面朝上：跳过自己的下一个回合，然后翻回正面。"},
            {"name": "标记", "text": "技能留在角色上的记号，写成【气】【齿】【羽】这样的词，画在角色牌脚下；它算什么，看给标记的那个技能。"},
            {"name": "护甲", "text": "体力旁边的另一条计数，至多 5 点：受到伤害时先扣护甲，剩下的才扣体力；失去体力不扣护甲。"},
            {"name": "锁定技", "text": "不用发动、也不能不发动：条件到了自己生效。"},
            {"name": "限定技", "text": "一局只能发动一次；用过以后名字后面写着「已用」。"},
            {"name": "觉醒技", "text": "条件到了自己触发，一局一次。"},
            {"name": "使命技", "text": "带着一个目标，成或败各结算一次。"},
            {"name": "转换技", "text": "有「阳」「阴」两面，发动过一次完整结算以后翻到另一面。"},
            {"name": "蓄力技", "text": "带着蓄力点，发动要花掉点数；点数怎么来、上限多少写在技能里。"},
            {"name": "主公技", "text": "身份局里坐在主公的位子上才有用的技能。"},
        ]},
        {"id": "environment", "name": "环境牌：天气、场地、钉子、光环", "inline": True, "lines": [
            {"name": "环境", "text": "开启扩展包「万象天境」后，牌堆里多出 28 张牌：21 张环境牌是第四种牌，另有治愈铃声、除雾、高速旋转、替身四种锦囊。"
                                     "环境牌在出牌阶段使用，放在场上公开的环境区，不判定，也不能被【无懈可击】响应。"
                                     "环境牌和这四种锦囊都可以重铸：弃掉这张牌，摸一张牌。"},
            {"name": "天气和场地", "text": "全场各有一个天气槽和一个场地槽，不指定目标。新的天气（场地）会覆盖旧的，旧牌进弃牌堆；"
                                           "同名的不能重复使用。"},
            {"name": "钉子和光环", "text": "每名角色各有一个钉子槽和一个光环槽，使用时指定一名角色（可以是自己），没有距离限制；"
                                           "同样覆盖与不可叠加。带【神秘守护】的角色不能被别人的钉子指定。"},
            {"name": "持续时间", "text": "天气、场地、光环持续到放置者放置后的下一个普通回合结束，钉子到其目标放置后的第二个普通回合结束也移除，"
                                     "钉子因触发使其目标失去体力后同样移除；正在进行的回合不算，额外回合不推进，翻面跳过的回合照算。"
                                     "设置者阵亡时他放的天气和场地一起消失，角色阵亡时他身上的钉子和光环一起消失。"},
            {"name": "怎么清除", "text": "【高速旋转】移除自己的钉子，然后可以对一名与你距离为 1 的其他角色造成 1 点伤害；【除雾】移除场上的天气和场地，"
                                     "以及你与与你距离不大于 1 的角色的钉子和光环；【治愈铃声】移除一名角色判定区里的牌和他的钉子；"
                                     "【替身】让你失去 1 点体力并获得替身标记：有标记时单目标锦囊对你无效，受到伤害时取消这次伤害并移除标记。"
                                     "【过河拆桥】可以拆掉一名角色的一项局部环境（不能拆天气和场地，【顺手牵羊】拿不走）。"},
        ]},
        # the modes in ``ROUTE``, each named as the data names it (``presenter.codex_view``)
        {"id": "route", "name": "新手推荐：先玩哪个模式"},
        # the heroes of ``RECOMMENDED_HEROES``, each a way to its skills (``presenter.codex_view``)
        {"id": "heroes", "name": "新手推荐：先用哪几个武将"},
        {"id": "first", "name": "新手推荐：难度和扩展包", "inline": True, "lines": [
            {"name": "难度", "text": "先用「简单」赢几局，熟了再换「中等」和「困难」。"},
            {"name": "武将池", "text": "「宝可梦」和「三国」任选：上一条各推荐了几个好上手的武将。"},
            {"name": "扩展包", "text": "选「宝可梦」时，开局默认只开「初始伙伴」一个包，先用它。五个扩展包各练一套机制"
                                       "（开局页上每个包的说明写着），建议按探索之旅、崭露锋芒、蜕变之路、玄机百变、奇想无界的顺序，"
                                       "打熟一个再开下一个。"},
            {"name": "环境牌包", "text": "「万象天境」是牌的扩展包，和武将包无关：「宝可梦」「三国」两边都可以开。开启后牌堆多 28 张"
                                         "环境牌和锦囊，规则见「环境牌：天气、场地、钉子、光环」。建议先打熟基本牌再开。"},
        ]},
    ],
}
"""The words of the codex that are not the data's.  Of ``how`` (one entry after another, as the page lists them): the
entries with ``lines`` are written here whole (``inline``: each line a lead word and the sentence that follows it on the
same line); ``wins``, ``turn``, ``route`` and ``heroes`` are made by the presenter from the modes, the phases, ``ROUTE``
and ``RECOMMENDED_HEROES``."""


def codex() -> dict:
    """The words of the codex (``CODEX``) as the theme carries them, checked against the data first: every mode has its
    line of how it is won, the route for a beginner names modes that are and none of them twice, and every hero recommended
    is one of the pool it is recommended for."""
    modes = {mode.mode_id for mode in mode_data.MODES}
    assert set(MODE_WINS) == modes, "the codex says how a mode is won that is not, or not of one that is"
    route = [mode_id for mode_id, _ in ROUTE]
    assert len(set(route)) == len(route) and set(route) <= modes, "the route names a mode that is not, or one twice"
    for pool_id, heroes in RECOMMENDED_HEROES.items():
        known = set(mode_data.heroes_of_pool(pool_id))
        assert all(hero_id in known for hero_id, _ in heroes), f"a hero recommended for {pool_id} is not in that pool"
    words = copy.deepcopy(CODEX)
    words["route"] = [list(step) for step in ROUTE]
    words["recommended"] = {pool: [list(hero) for hero in heroes] for pool, heroes in RECOMMENDED_HEROES.items()}
    return words


def tag_of(kind: card_data.CardKindDefinition) -> str:
    """The small word under a card's name on its face: the slot an equipment goes into, or what kind of trick it is."""
    if kind.subtype in SLOTS:
        return SLOTS[kind.subtype]
    if kind.subtype in ENVIRONMENT_WORDS:
        return ENVIRONMENT_WORDS[kind.subtype]
    return {"delayed": "延时锦囊", "immediate": "锦囊"}.get(kind.subtype or "", "")


HORSE = {"horse_plus_one": "+1", "horse_minus_one": "-1"}
"""What a mount changes distance by, as its face's seal says it (the slot's word says the same with 马 after it)."""


def seal_of(kind: card_data.CardKindDefinition) -> str:
    """What is written in the seal at the bottom right of a card's face (where its face has one): how far a weapon
    reaches, or by how much a mount changes distance; nothing for any other card."""
    if kind.reach is not None:
        return str(kind.reach)
    return HORSE.get(kind.subtype or "", "")


def short(skill_id: str) -> str:
    """The short name of a skill: the rules name a skill by it (``qixi``), the data by hero and skill (``ganning.qixi``)."""
    return skill_id.rsplit(".", 1)[-1]


def build() -> dict:
    kingdoms_by_word = {word["name"]: kingdom for kingdom, word in KINGDOMS.items()}
    short_names = [short(skill.skill_id) for skill in hero_data.SKILLS]
    assert len(set(short_names)) == len(short_names), "two skills with one short name: the theme could not tell them apart"
    return {
        "id": "sanguosha",
        "name": "标准：三国杀",
        "kingdoms": KINGDOMS,
        "kingdoms_by_word": kingdoms_by_word,
        "roles": ROLES,
        "sides": SIDES,
        "modes": {
            mode.mode_id: {
                "name": mode.name,
                "players": mode.player_count,
                "identities": bool(mode.identity_counts),
                "note": MODE_NOTES[mode.mode_id],
                "camps": MODE_CAMPS[mode.mode_id],
            }
            for mode in mode_data.MODES
        },
        "difficulties": {item.difficulty.value: {"name": item.label} for item in mode_data.DIFFICULTIES},
        "cards": {
            kind.kind_id: {
                "name": kind.name,
                "category": kind.category.value,
                "subtype": kind.subtype,
                "colour": CARD_COLOURS[kind.category.value],
                "tag": tag_of(kind),
                "seal": seal_of(kind),      # what the seal of the card's face says (a weapon's reach, a mount's +1 or -1)
                "text": kind.display_summary,
            }
            for kind in card_data.CARD_KINDS
        },
        "suits": SUIT_NAMES,
        "slots": SLOTS,
        "hidden_role": "？",
        "role_marks": ROLE_MARKS,
        "heroes": {
            hero.hero_id: {
                "name": hero.name,
                "kingdom": kingdoms_by_word[hero.faction.value],
                "hp": hero.base_hp,
                "gender": GENDERS.get(hero.gender.value, hero.gender.value),
                "skills": [short(skill_id) for skill_id in hero.skill_ids],
            }
            for hero in hero_data.HEROES
        },
        "skills": {
            name: {
                "name": skill.name,
                "text": skill.description,
                "lord": skill.is_lord_skill,
                "kind": skill.kind,
                "hero": skill.hero_id,
            }
            for name, skill in zip(short_names, hero_data.SKILLS)
        },
        "skill_kinds": SKILL_KINDS,
        "pools": {pool.pool_id: {"name": pool.name, "note": pool.note} for pool in mode_data.HERO_POOLS},
        "packs": {pack.pack_id: {"name": pack.name, "note": pack.note} for pack in pack_data.PACKS},
        "piles": dict(mark_data.PILES),
        "states": dict(mark_data.STATES),
        "marks": MARKS,
        "phases": {phase.value: PHASES[phase.value] for phase in GamePhase},
        # what the words of the lines of the log say of their kind (a page colours and levels its log by it;
        # ``presenter.DEFAULT_LOG_KINDS`` is the same table, for a theme that carries none)
        "log_kinds": {kind: list(words) for kind, words in presenter.DEFAULT_LOG_KINDS.items()},
        "outcomes": OUTCOMES,
        "headlines": HEADLINES,
        "results": RESULTS,
        "end_reasons": END_REASONS,
        # the codex (图鉴, 2026-12-17; ``presenter.codex_view``): the words of its own, and what it says of each card, mode
        # and phase that the data does not
        "card_categories": CARD_CATEGORIES,
        "mode_wins": {mode.mode_id: MODE_WINS[mode.mode_id] for mode in mode_data.MODES},
        "phase_notes": {phase.value: PHASE_NOTES[phase.value] for phase in GamePhase},
        "codex": codex(),
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    text = json.dumps(build(), ensure_ascii=False, indent=1) + "\n"
    if "--check" in argv:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current == text:
            print(f"{OUT.relative_to(ROOT)} is the theme the data gives")
            return 0
        print(f"{OUT.relative_to(ROOT)} differs from what the data gives; run tools/make_theme.py")
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(text.encode('utf-8'))} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
