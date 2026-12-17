"""Write the default theme, ``pokeshark/themes/sanguosha.json``, from the data.

    python tools/make_theme.py            # writes the file
    python tools/make_theme.py --check    # says whether the file is the one the data gives (exit 1 when not)

The theme holds the words: what a page calls a card, a hero, a skill, a kingdom, a role, a mode, a phase, an
outcome.  The data holds identifiers and numbers, and -- for the standard game -- the same words in Chinese;
so the names of the cards, heroes, skills, kingdoms, modes and difficulties are read from the data, and the rest
(colours, notes, the words of roles, phases and outcomes, which the rules do not have) is written here, and so is
the table that says by its words of what kind a line of the log is (``log_kinds``; 2026-12-11).
A test fails when the file and the data drift apart (``tests/test_shark_presenter.py``).
"""

from __future__ import annotations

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
}

ROLES = {
    "lord": {"name": "主公", "colour": "#e2b23a"},
    "loyalist": {"name": "忠臣", "colour": "#5b9bd8"},
    "rebel": {"name": "反贼", "colour": "#dd6b66"},
    "turncoat": {"name": "内奸", "colour": "#ad91e9"},
    "landlord": {"name": "地主", "colour": "#e2b23a"},
    "peasant": {"name": "农民", "colour": "#5b9bd8"},
}

SIDES = {
    "player_side": {"name": "我方", "colour": "#e2b23a"},
    "opposing_side": {"name": "对手", "colour": "#dd6b66"},
    "ai_side": {"name": "电脑", "colour": "#dd6b66"},
}

MODE_NOTES = {
    "duel": "和一位电脑武将单挑，先打死对方的一方获胜。",
    "two_heroes": "斗地主：一地主两农民，身份随机发、全都公开；地主有飞扬和跋扈，先出牌。一名农民阵亡时，"
                  "另一名可以回复1点体力或摸两张牌。",
    "happy_pair": "欢乐成双：2v2，一号位和四号位一伙，二号位和三号位一伙，队伍全都公开。一名玩家阵亡时，"
                  "另一名摸一张牌。第一轮一号位摸牌阶段少摸一张；四号位初始五张牌，且首轮拥有飞扬。",
    "five_player_identity": "五个人，身份只有主公是明的：主公和忠臣要杀光反贼和内奸，反贼要杀主公，内奸要留到最后。",
    "eight_player_identity": "八个人，一主二忠四反一内，身份只有主公是明的，主公体力上限多一：主公和忠臣要杀光反贼和内奸，"
                             "反贼要杀主公，内奸要留到最后。",
}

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
               "spent": "已用", "gained": "获得"}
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


def tag_of(kind: card_data.CardKindDefinition) -> str:
    """The small word under a card's name on its face: the slot an equipment goes into, or what kind of trick it is."""
    if kind.subtype in SLOTS:
        return SLOTS[kind.subtype]
    return {"delayed": "延时锦囊", "immediate": "锦囊"}.get(kind.subtype or "", "")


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
                "text": kind.display_summary,
            }
            for kind in card_data.CARD_KINDS
        },
        "suits": SUIT_NAMES,
        "slots": SLOTS,
        "hidden_role": "？",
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
