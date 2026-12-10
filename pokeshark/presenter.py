"""The presenter: the model a page draws, made from what a ``Table`` shows.

Pure Python and no Qt.  Everything here is data a JSON file can carry, so that the desktop page and the web page
draw one model and the tests keep samples of it (``tests/shark_views/``).

The rules know identifiers only.  Every name a page shows -- of a card, a hero, a skill, a kingdom, a role, a
mode, a phase, an outcome -- comes from the theme.  What passes as it is are the sentences the rules themselves
speak: the lines of the log, the title and the message of a request, the labels of the options and of the actions.
"""

from __future__ import annotations

import json
import re
from importlib import resources
from typing import Any, Mapping

from pokeshark.data import cards as card_data
from pokeshark.data import heroes as hero_data
from pokeshark.data import modes as mode_data
from pokeshark.table import HUMAN, PLAY, PRESENT, PROMPT, SPECTATE, Table

THEMES = "pokeshark.themes"
DEFAULT_THEME = "sanguosha"
VIEW_VERSION = 1
"""What a model of this version has; a page checks it before it draws."""

EQUIP_SLOTS = ("weapon", "armor", "horse_plus_one", "horse_minus_one")
"""The equipment slots of a seat, in the order a page shows them."""

CARD = "card:"
SUIT_ORDER = {"spades": 0, "hearts": 1, "clubs": 2, "diamonds": 3}


class Theme:
    """The words and colours of one theme."""

    def __init__(self, data: Mapping[str, Any]) -> None:
        self.data = data
        self.id: str = data["id"]
        self.name: str = data["name"]

    @classmethod
    def load(cls, name: str = DEFAULT_THEME) -> "Theme":
        """The theme pack ``name`` of ``pokeshark/themes/``; ``ValueError`` when it lacks a word the data needs."""
        path = resources.files(THEMES).joinpath(f"{name}.json")
        if not path.is_file():
            raise ValueError(f"there is no theme pack named {name!r}")
        theme = cls(json.loads(path.read_text(encoding="utf-8")))
        theme.check()
        return theme

    def check(self) -> None:
        """``ValueError`` when the theme has no word for a card, a hero or a skill of the data."""
        data = self.data
        missing = [f"card {kind.kind_id}" for kind in card_data.CARD_KINDS if kind.kind_id not in data["cards"]]
        missing += [f"hero {hero.hero_id}" for hero in hero_data.HEROES if hero.hero_id not in data["heroes"]]
        missing += [f"skill {skill.skill_id}" for skill in hero_data.SKILLS
                    if short(skill.skill_id) not in data["skills"]]
        if missing:
            raise ValueError(f"the theme {self.id!r} has no word for: " + ", ".join(missing))

    def word(self, group: str, key: str | None, default: str | None = None) -> str | None:
        """The name under ``key`` in the theme's ``group`` (roles, sides, phases, outcomes, ...), ``default`` when
        there is none.  A group whose values are plain strings and one whose values hold a ``name`` both serve."""
        if key is None:
            return default
        found = self.data.get(group, {}).get(key)
        if isinstance(found, str):
            return found
        if isinstance(found, Mapping):
            return found.get("name", default)
        return default

    def colour(self, group: str, key: str | None, default: str = "#9a9a9a") -> str:
        found = self.data.get(group, {}).get(key)
        return found.get("colour", default) if isinstance(found, Mapping) else default


def short(skill_id: str) -> str:
    """The short name of a skill: the rules name one by it (``qixi``), the data by hero and skill (``ganning.qixi``)."""
    return skill_id.rsplit(".", 1)[-1]


def card_view(card_id: str | None, theme: Theme) -> dict | None:
    """A card as a page draws it; None for no card.

    A card the data does not have passes with its id for a name, so that nothing is lost on the way to a page.
    ``text`` is what the card does, for a tool tip.
    """
    if not card_id:
        return None
    definition = card_data.CARD_BY_ID.get(card_id[len(CARD):] if card_id.startswith(CARD) else card_id)
    kind = card_data.CARD_KIND_BY_ID.get(definition.kind_id) if definition is not None else None
    word = theme.data["cards"].get(kind.kind_id if kind is not None else card_id, {})
    return {
        "id": card_id,
        "kind": definition.kind_id if definition is not None else card_id,
        "name": word.get("name") or (definition.name if definition is not None else card_id),
        "category": kind.category.value if kind is not None else None,
        "subtype": kind.subtype if kind is not None else None,
        "suit": definition.suit.value if definition is not None else None,
        "rank": definition.rank if definition is not None else None,
        "point": definition.point if definition is not None else None,
        "red": definition is not None and definition.suit in (card_data.Suit.HEARTS, card_data.Suit.DIAMONDS),
        "suit_name": theme.word("suits", definition.suit.value if definition is not None else None, ""),
        "colour": word.get("colour", "#9a9a9a"),
        "tag": word.get("tag", ""),           # the slot an equipment goes into, or what kind of trick it is
        "text": word.get("text", ""),
    }


def skill_view(skill_id: str, theme: Theme) -> dict:
    """A skill by its short or its full name.  ``locked``: the skill is always in effect and is never chosen (the data
    says which are); a page shows such a skill as a tag and never as a button."""
    word = theme.data["skills"].get(short(skill_id), {})
    definition = next((skill for skill in hero_data.SKILLS if short(skill.skill_id) == short(skill_id)), None)
    return {"id": short(skill_id), "name": word.get("name", short(skill_id)), "text": word.get("text", ""),
            "lord": bool(word.get("lord")), "locked": definition.locked if definition is not None else False}


def hero_view(hero_id: str, theme: Theme) -> dict:
    """A hero: name, kingdom and its colour, vigour, skills with what they do."""
    hero = hero_data.HERO_BY_ID[hero_id]
    word = theme.data["heroes"].get(hero_id, {})
    kingdom = word.get("kingdom") or theme.data.get("kingdoms_by_word", {}).get(hero.faction.value, hero.faction.value)
    return {
        "id": hero_id,
        "name": word.get("name") or hero.name,
        "kingdom": kingdom,
        "kingdom_name": theme.word("kingdoms", kingdom, kingdom),
        "colour": theme.colour("kingdoms", kingdom),
        "hp": hero.base_hp,
        "gender": word.get("gender", hero.gender.value),
        "skills": [skill_view(skill_id, theme) for skill_id in hero.skill_ids],
    }


def setup_form(theme: Theme) -> dict:
    """What the set-up panel offers: the modes, the difficulties, the heroes, the roles one may choose."""
    return {
        "view": VIEW_VERSION,
        "modes": [{
            "id": mode.mode_id,
            "name": theme.word("modes", mode.mode_id, mode.name),
            "players": mode.player_count,
            "identities": bool(mode.identity_counts),
            "note": theme.data.get("modes", {}).get(mode.mode_id, {}).get("note", ""),
        } for mode in mode_data.MODES],
        "difficulties": [{"id": item.difficulty.value, "name": theme.word("difficulties", item.difficulty.value, item.label)}
                         for item in mode_data.DIFFICULTIES],
        "heroes": [hero_view(hero.hero_id, theme) for hero in hero_data.HEROES],
        "roles": [{"id": role.value, "name": theme.word("roles", role.value, role.value),
                   "colour": theme.colour("roles", role.value)}
                  for role in mode_data.Identity],
    }


def result_view(result: Mapping[str, Any], theme: Theme) -> dict:
    """How the game ended, in words: ``title`` for the big line, ``text`` for the one under it -- why the game
    ended when that is not the rules themselves (a resignation, a game left, the turn limit), else which side won."""
    why = theme.word("end_reasons", result["end_reason"], "") or ""
    who = theme.word("results", result["result"], "") or ""
    return {
        "outcome": result["outcome"],
        "result": result["result"],
        "end_reason": result["end_reason"],
        "turns": result["turns"],
        "outcome_name": theme.word("outcomes", result["outcome"], result["outcome"]),
        "title": theme.word("headlines", result["outcome"], result["outcome"]),
        "text": why or who,
    }


def game_view(table: Table, theme: Theme, *, seat: str = HUMAN, after: int = 0) -> dict:
    """The model of the game as ``seat`` sees it now.

    ``after`` is the ``seq`` of the model given before: ``log`` and ``sounds`` hold what was told since, and
    ``seq`` is to be given next time.  A page that shows one model alone gives 0 and reads the whole log.
    """
    view = table.view(seat)
    mode = mode_data.MODE_BY_ID[view["mode"]]
    identities = bool(mode.identity_counts)
    players = view["seats"]
    my_index = next(player["index"] for player in players if player["id"] == seat)
    names = {player["id"]: theme.data["heroes"].get(player["hero"], {}).get("name", player["hero"]) for player in players}

    seats = []
    for player in players:
        hero = hero_view(player["hero"], theme)
        role = player["identity"]
        # a role is shown when the mode has roles and the seat's is known; the side of a seat that is not mine
        # is shown in the modes without roles (my own side needs no word: the plate says 你)
        role_word = (theme.data["roles"].get(role) if identities else None) or (
            None if player["id"] == seat else theme.data["sides"].get(role))
        equips = [card_view(card_id, theme) for card_id in player["equips"]]
        equips.sort(key=lambda card: EQUIP_SLOTS.index(card["subtype"]) if card["subtype"] in EQUIP_SLOTS else len(EQUIP_SLOTS))
        # the four slots of the seat in the order a page shows them, each with the card in it or without
        slots = [{"id": subtype, "name": theme.data["slots"].get(subtype, subtype), "card": None} for subtype in EQUIP_SLOTS]
        for card in equips:
            for slot in slots:
                if slot["id"] == card["subtype"]:
                    slot["card"] = card
        seats.append({
            "id": player["id"],
            "index": player["index"],
            "order": (player["index"] - my_index) % len(players),
            "me": player["id"] == seat,
            "control": player["control"],
            "hero": hero,
            "hp": player["hp"],
            "max_hp": player["max_hp"],
            "alive": player["alive"],
            "role": role,
            "role_name": role_word["name"] if role_word else None,
            "role_colour": role_word.get("colour", "#9a9a9a") if role_word else None,
            "hand": player["hand"],
            "equips": equips,
            "slots": slots,
            "judge": [card_view(card_id, theme) for card_id in player["judge"]],
            "marks": list(player["marks"]),
            "distance": player["distance"],
            "current": player["id"] == view["current"] and player["alive"],
        })

    request = view["request"]
    actions_by_card: dict[str, int] = {}
    option_by_card: dict[str, str] = {}
    if request is not None and request["kind"] == PLAY:
        for action in request["actions"]:
            for card_id in ([action["card"]] if action["card"] else []) + list(action["cost"]):
                actions_by_card[card_id] = actions_by_card.get(card_id, 0) + 1
    elif request is not None and request["kind"] == PROMPT:
        for option in request["options"]:
            if option["card"]:
                option_by_card.setdefault(option["card"], option["id"])
    mine = next(player for player in players if player["id"] == seat)

    def hand_order(card_id: str) -> tuple:
        card = card_view(card_id, theme)
        return (SUIT_ORDER.get(card["suit"], 9), card["point"] or 0, card["kind"], card["id"])

    hand = []
    for card_id in sorted(mine["cards"] or [], key=hand_order):
        card = card_view(card_id, theme)
        count = actions_by_card.get(card_id, 0)
        # ``usable``: the play phase offers something to do with the card (``n_actions`` of them);
        # ``option``: a prompt waits and the card is one of its answers
        hand.append(dict(card, usable=count > 0, n_actions=count, option=option_by_card.get(card_id)))

    told = table.events(seat, after)
    cue = next((event for event in reversed(table.events(seat)) if event["kind"] == "present"), None)
    stage = {"kind": None, "text": "", "actor": None, "cards": [], "targets": [], "damage": False, "name": None}
    if cue is not None and cue.get("event") is not None:
        stage = {
            "kind": cue["event"],
            "text": cue.get("label") or "",
            "actor": cue.get("actor"),
            "cards": [card for card_id in cue["cards"] if (card := card_view(card_id, theme)) is not None],
            "targets": list(cue.get("targets") or []),
            "damage": cue["event"] == "damage",
            "name": cue.get("name"),
        }

    asked = None
    if request is not None:
        asked = {
            "id": request["id"],
            "kind": request["kind"],
            "seat": request["seat"],
            "prompt": request["prompt"],
            "title": request["title"],
            "message": request["message"],
            "min": request["min"],
            "max": request["max"],
            "ms": request["ms"],
            "options": [dict(option, card=card_view(option["card"], theme)) for option in request["options"]],
            "actions": [{
                "id": action["id"],
                "label": action["label"],
                "card": card_view(action["card"], theme),
                "skill": action["skill"],
                "skill_name": theme.data["skills"].get(action["skill"], {}).get("name", action["skill"]) if action["skill"] else None,
                "skill_text": theme.data["skills"].get(action["skill"], {}).get("text", "") if action["skill"] else "",
                "targets": list(action["targets"]),
                "target_names": [names.get(target, target) for target in action["targets"]],
                "cost": [card for card_id in action["cost"] if (card := card_view(card_id, theme)) is not None],
                "choice": action["choice"],
            } for action in request["actions"]],
        }

    return {
        "view": VIEW_VERSION,
        "me": seat,
        "mode": view["mode"],
        "mode_name": theme.word("modes", view["mode"], view["mode"]),
        "difficulty": table.setup.difficulty,
        "difficulty_name": theme.word("difficulties", table.setup.difficulty, table.setup.difficulty),
        "seed": table.setup.seed,               # the seed of this game, the one drawn too: the end of it names it
        "identities": identities,
        "turn": view["turn"],
        "phase": view["phase"],
        "phase_name": theme.word("phases", view["phase"], view["phase"]),
        "current": view["current"],
        "current_name": names.get(view["current"], view["current"]),
        "seats": seats,
        "hand": hand,
        "table": {
            "deck": view["deck"],
            "discard_count": len(view["discard"]),
            "discard_top": card_view(view["discard"][-1], theme) if view["discard"] else None,
        },
        "stage": stage,
        "request": asked,
        "log": [{key: event[key] for key in ("seq", "turn", "text", "private")} for event in told if event["kind"] == "log"],
        "sounds": [event["name"] for event in told if event["kind"] == "sound"],
        "result": result_view(view["result"], theme) if view["result"] is not None else None,
        "seq": view["seq"],
    }


# -- what is chosen, and what the keys answer ------------------------------------------------------------------
#
# A page is answered in one way, on the desktop and on the web: a card of the hand or a skill of my hero is clicked,
# then the seats it is for, then the key that confirms (使用) or the one that cancels (取消).  ``Choice`` is what the
# player clicked for the request being answered; ``plan`` says what comes of it: the sentence the line under the hand
# writes, the buttons it holds next to its two keys, which cards of the hand and which seats can be clicked now, what
# the region of my skills shows, and what each key answers.  Both pages keep a ``Choice`` and draw a ``plan``;
# ``tests/test_shark_client_js.py`` holds the web page's copy of these rules to this one.

PLAYED = ("flash", "kill", "negate", "peach")
"""The categories of the options of a prompt that play a card of the hand in answer to another card."""
PLAYING = "出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。"
SEVERAL = "（可以多选：选好以后点「{}」）"
OR_A_SEAT = "，或先点一个角色"
ONE_SEAT_MORE = "：再点一名角色"
WAITING = "等待中…"
WATCHING = "你已经阵亡，正在观战。"
OVER = "对局结束。"


def cards_of(action: Mapping[str, Any]) -> list[str]:
    """The ids of the cards an action of a play uses: the card it is, then those it costs (丈八蛇矛: two cards as one 杀)."""
    return ([action["card"]["id"]] if action["card"] else []) + [card["id"] for card in action["cost"]]


def offers(request: Mapping[str, Any], cards: list[str], skill: str | None = None) -> list[dict]:
    """The actions of a play that are exactly what is chosen: ``cards``, the cards of the hand that are down; or, with
    no card, the skill ``skill`` -- one that takes no card of the hand to name it (仁德, 结姻)."""
    wanted = set(cards)
    found = []
    for action in request["actions"]:
        used = cards_of(action)
        if wanted:
            if set(used) == wanted:
                found.append(action)
        elif skill is not None and not used and action["skill"] == skill:
            found.append(action)
    return found


def cards_after(request: Mapping[str, Any], cards: list[str], card_id: str) -> list[str]:
    """``cards`` once ``card_id`` of the hand is clicked in the play phase.  A card that is down goes up; a second
    card joins the first when an action uses exactly those two (and a third those three); any other card is chosen
    in place of the ones that were down."""
    if card_id in cards:
        return [card for card in cards if card != card_id]
    more = list(cards) + [card_id]
    if cards and offers(request, more):
        return more
    return [card_id]


def seats_of(actions: list[Mapping[str, Any]]) -> list[str]:
    """The seats the actions can be for, each once, in the order the actions name them."""
    found: list[str] = []
    for action in actions:
        for seat in action["targets"]:
            if seat not in found:
                found.append(seat)
    return found


def names_of(model: Mapping[str, Any]) -> dict:
    """Each seat's hero's name, by the seat's id."""
    return {seat["id"]: seat["hero"]["name"] for seat in model["seats"]}


def aimed_at(actions: list[Mapping[str, Any]], targets: list[str]) -> list[dict]:
    """The actions that are for exactly the seats ``targets`` -- none of them when ``targets`` is empty and every
    action needs a seat, or those that need none when it is."""
    wanted = set(targets)
    return [action for action in actions if set(action["targets"]) == wanted]


def decline_of(request: Mapping[str, Any]) -> dict | None:
    """The one way a prompt can be declined -- its option of the category ``pass`` -- when there is exactly one."""
    passes = [option for option in request["options"] if option["category"] == "pass"]
    return passes[0] if len(passes) == 1 else None


def yes_of(request: Mapping[str, Any] | None) -> dict | None:
    """The yes of a prompt that asks a question (是否发动观星, 是否发动八卦阵): a prompt with one way to decline and one
    other answer, which is not a card.  None for any other prompt."""
    if request is None or request["kind"] != PROMPT or len(request["options"]) != 2:
        return None
    first, second = request["options"]
    if first["category"] == "pass" and second["category"] != "pass" and not second["card"]:
        return second
    if second["category"] == "pass" and first["category"] != "pass" and not first["card"]:
        return first
    return None


def confirm_word(request: Mapping[str, Any]) -> str:
    """What the key that confirms says.  使用 in the play phase, and in a prompt whose answers play a card of the
    hand in answer to another (闪, 无懈可击, 桃); 弃置 when what is chosen is thrown away (the discard phase, 制衡,
    贯石斧); 确定 for any other choice."""
    if request["kind"] == PLAY:
        return "使用"
    categories = {option["category"] for option in request["options"]}
    if request["options"] and categories <= {"pass", "discard"}:
        return "弃置"
    if categories & set(PLAYED):
        return "使用"
    return "确定"


def card_tip(card: Mapping[str, Any] | None) -> str:
    """What a card says when the mouse rests on it."""
    if card is None:
        return ""
    head = f"{card['name']}　{card.get('suit_name') or ''} {card.get('rank') or ''}".rstrip()
    return head + (f"\n{card['text']}" if card.get("text") else "")


CARD_ONLY = re.compile(r"[^\s【（]+ [a-z]+:\S+")
"""An option said as a card with its suit and its rank (``杀 clubs:10``): nothing is left to write beside the picture."""


def option_words(label: str, card: Mapping[str, Any] | None = None) -> str:
    """What is written beside the picture of a card among a prompt's answers: what is done with the card when the
    label says it (打出, 使用, 弃置手牌, ...).  The card's suit and rank are not written again, nor is the card's
    own name where the label only repeats it (打出【闪】 is 打出); another card's name stays, as in 武圣当【杀】.
    Nothing is left for a label that says the card alone."""
    words = re.split(r"[（(]", label, maxsplit=1)[0]
    name = card.get("name") if card else None
    if name:
        words = words.replace(f"【{name}】", "")
        words = re.sub(r"[：:\s]*" + re.escape(name) + r"\s+\S+:\S+\s*$", "", words)
    elif CARD_ONLY.fullmatch(label):
        return ""
    words = words.strip("：: ")
    return "" if name and words == name else words


def action_words(action: Mapping[str, Any]) -> str:
    """An action of the play phase in a sentence: its label, then whom it is for."""
    return action["label"] + ("　→ " + "、".join(action["target_names"]) if action["target_names"] else "")


# -- the skills of my hero ---------------------------------------------------------------------------------------


def of_the_hand(model: Mapping[str, Any], action: Mapping[str, Any]) -> bool:
    """Whether the page can choose an action of the play by clicking: it takes no card, or every card it takes lies in
    the hand.  武圣, 奇袭, 国色 and 离间 can take a card of the equipment zone too, and no page can click one there."""
    hand = {card["id"] for card in model["hand"]}
    return all(card_id in hand for card_id in cards_of(action))


def asks_of(request: Mapping[str, Any], skill_id: str, name: str) -> bool:
    """Whether a prompt is a skill's own: the rules name it by the skill (观星, ``guanxing_order``: what 观星 chose
    goes on to ask), or by its name in the title, or one of its answers is the skill's (发动护驾; 倾国 and 龙胆 name
    the cards they answer with by the skill)."""
    if request["prompt"].startswith(skill_id) or request["title"] == name:
        return True
    return any(option["id"] == skill_id or option["id"].startswith(skill_id + ":") for option in request["options"])


def seats_needed(actions: list[Mapping[str, Any]]) -> int:
    """How many seats the actions are for: the most any of them names (离间 names two)."""
    return max((len(action["targets"]) for action in actions), default=0)


def seat_words(count: int) -> str:
    """The seats to be clicked, in a sentence: 要指定的角色, or 两名角色."""
    return {1: "要指定的角色", 2: "两名角色"}.get(count, f"{count}名角色")


def skill_hint(actions: list[Mapping[str, Any]]) -> str:
    """What there is left to click once a skill is chosen in the play phase, by what the play offers for it."""
    with_cards = [action for action in actions if cards_of(action)]
    if with_cards:
        count = len(cards_of(with_cards[0]))
        number = {1: "一", 2: "两"}.get(count, str(count))
        return f"点{number}张手牌" + (f"，再点{seat_words(seats_needed(with_cards))}" if seats_needed(with_cards) else "")
    if seats_needed(actions):
        return f"点{seat_words(seats_needed(actions))}"
    return actions[0]["label"] if actions else ""


def _skill_entry(model: Mapping[str, Any], choice: Choice, skill: Mapping[str, Any]) -> dict:
    """One skill of the region (``skills_shown``) as it stands now."""
    request = model.get("request")
    mine = next(seat for seat in model["seats"] if seat["me"])
    entry = {"id": skill["id"], "name": skill["name"], "text": skill["text"], "lord": skill["lord"],
             "locked": skill["locked"], "kind": "tag", "on": False, "active": False, "option": None, "hint": "", "tip": ""}
    lord = model["identities"] and mine["role"] == "lord"
    if not skill["locked"] and not (skill["lord"] and not lord):
        entry["kind"] = "button"
        if waits_for_person(model):
            if request["kind"] == PLAY:
                actions = [action for action in request["actions"]
                           if action["skill"] == skill["id"] and of_the_hand(model, action)]
                entry["on"] = bool(actions)
                entry["active"] = choice.skill == skill["id"]
                entry["hint"] = skill_hint(actions)
            elif asks_of(request, skill["id"], skill["name"]):
                entry["active"] = True                   # its prompt is the one waited with
                yes = yes_of(request)
                entry["option"] = yes["id"] if yes is not None else next(
                    (option["id"] for option in request["options"] if option["id"] == skill["id"]), None)
                entry["on"] = entry["option"] is not None
    entry["tip"] = f"【{skill['name']}】{skill['text']}" + (f"\n{entry['hint']}" if entry["hint"] else "")
    return entry


def skills_shown(model: Mapping[str, Any], choice: Choice) -> list[dict]:
    """What the region of my skills shows: one entry for each skill of my hero, in the order the hero has them -- and,
    in the play phase, for the skill of what I have equipped that the play offers (丈八蛇矛), after them.

    ``kind`` is ``tag`` for a skill that is never chosen -- one that is always in effect (``locked``), or a lord skill
    while I am not the lord -- and ``button`` for any other.  For a button ``on`` says it can be used now and
    ``active`` that it is being used now: chosen in the play phase, or waited with (its own prompt is on the table).
    ``option`` is the answer of the prompt that clicking the button puts down or takes up.  ``hint`` says what there
    is left to click once it is chosen in the play phase; ``tip`` is what the page says of the skill.
    """
    mine = next(seat for seat in model["seats"] if seat["me"])
    entries = [_skill_entry(model, choice, skill) for skill in mine["hero"]["skills"]]
    request = model.get("request")
    if waits_for_person(model) and request["kind"] == PLAY:
        known = {entry["id"] for entry in entries}
        for skill_id in dict.fromkeys(action["skill"] for action in request["actions"] if action["skill"]):
            if skill_id in known:
                continue
            # the skill of what I have equipped: its name and what it does are the card's
            first = next(action for action in request["actions"] if action["skill"] == skill_id)
            card = next((slot["card"] for slot in mine["slots"] if slot["card"] and slot["card"]["kind"] == skill_id), None)
            entries.append(_skill_entry(model, choice, {
                "id": skill_id, "name": card["name"] if card else first["skill_name"],
                "text": card["text"] if card else first["skill_text"], "lord": False, "locked": False}))
    return entries


def scope_of(request: Mapping[str, Any], choice: Choice) -> list[dict]:
    """The actions of a play that are chosen among now: those of the skill that was chosen; or, with no skill, what
    can be done without one -- unless nothing can be done with the cards that are down but by a skill, when it is
    every action."""
    actions = request["actions"]
    if choice.skill is not None:
        return [action for action in actions if action["skill"] == choice.skill]
    plain = [action for action in actions if not action["skill"]]
    wanted = set(choice.cards)
    if wanted and not any(set(cards_of(action)) == wanted for action in plain):
        return list(actions)
    return plain


# -- the choice, and the plan ------------------------------------------------------------------------------------


class Choice:
    """What the player clicked for the request the page waits with now.  Both pages keep one and ask it what the keys
    answer; the rules of it are here, so that the pages do the same.

    ``cards``: the cards of the hand that are down in the play phase.  ``skill``: the skill chosen in the play phase
    -- by its button in the region of skills, or by a card of the hand that only a skill can use -- whose actions the
    cards and the seats are chosen among.  ``by_skill``: the skill was chosen by its button, so the hand is the
    skill's -- only its cards can be clicked -- until 取消; a skill a card led into (one only it can use) leaves the
    hand as it was, and is left when that card comes up or another is clicked.
    ``targets``: the seats chosen.  ``chosen``: the options of a prompt that are down, and ``default`` the one the
    page put down itself: a prompt
    that asks a question starts with its yes down, until the player chooses otherwise.  ``asked``: the request the
    rest is for.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.asked: int | None = None
        self.cards: list[str] = []
        self.skill: str | None = None
        self.targets: list[str] = []
        self.chosen: list[str] = []
        self.default: str | None = None
        self.by_skill = False

    def data(self) -> dict:
        """The choice as data, to be compared with the web page's."""
        return {"asked": self.asked, "cards": list(self.cards), "skill": self.skill, "by_skill": self.by_skill,
                "targets": list(self.targets), "chosen": list(self.chosen), "default": self.default}

    def sync(self, model: Mapping[str, Any]) -> None:
        """Drop what was chosen for another request, or for a time the page answers by itself.  What was chosen for
        the request waited with now stands."""
        request = model.get("request")
        asked = request["id"] if waits_for_person(model) else None
        if asked == self.asked:
            return
        self.reset()
        self.asked = asked
        yes = yes_of(request)
        if yes is not None:
            self.chosen, self.default = [yes["id"]], yes["id"]

    def is_empty(self) -> bool:
        """Whether nothing of the play phase is chosen on purpose."""
        return not (self.cards or self.skill is not None or self.targets)


def plan(model: Mapping[str, Any], choice: Choice) -> dict:
    """What the page shows for what is chosen now.  The choice is put right first: what the model no longer offers
    is dropped.

    ``asked``: the request is the player's to answer (a play or a prompt of the seat shown), so the keys that confirm
    and cancel are on the line -- ``use`` and ``cancel`` say whether they are, ``useOn`` and ``cancelOn`` whether
    each does anything now, ``useTip`` and ``cancelTip`` what.  ``word`` is what the key that confirms says.
    ``answer`` is what it answers now; ``decline`` what 取消 answers once nothing is chosen on purpose (the way the
    prompt is declined).  ``end`` and ``skip``: 结束回合 and 直接看结局 are on the line.  ``buttons``: the answers of
    a prompt that are neither cards of the hand nor seats nor a skill's -- each ``id``, ``text``, ``card`` (a picture
    beside the text), ``look`` (the stylesheet's name of it), whether it is ``checked`` and its ``tip``.  ``skills``: the region of my skills (``skills_shown``).  ``targetable``: the seats that can be clicked
    now and ``targeted`` those that are chosen; ``clickable``: the cards of the hand that can be clicked now, and
    ``dim`` the others.
    """
    request = model.get("request")
    view = {"asked": waits_for_person(model), "context": "", "buttons": [], "word": "使用", "use": False, "useOn": False,
            "useTip": "", "cancel": False, "cancelOn": False, "cancelTip": "", "end": False, "skip": False, "answer": None,
            "decline": None, "targetable": [], "targeted": [], "skills": [], "clickable": [], "dim": []}
    view["skills"] = skills_shown(model, choice) if model.get("seats") else []
    if is_over(model):
        view["context"] = OVER
    elif request is None:
        view["context"] = WAITING
    elif not view["asked"]:
        if spectating(model):
            view["context"], view["skip"] = WATCHING, True
        else:
            cue = model["stage"]["text"]
            view["context"] = f"{model['current_name']}　{model['phase_name']}" + (f"：{cue}" if cue else "")
    else:
        if request["kind"] == PLAY:
            _plan_play(model, choice, view)
        else:
            _plan_prompt(model, choice, view)
    return view


def _plan_play(model: Mapping[str, Any], choice: Choice, view: dict) -> None:
    request = model["request"]
    names = {card["id"]: card["name"] for card in model["hand"]}
    skills = view["skills"]
    if choice.skill is not None and choice.skill not in {entry["id"] for entry in skills}:
        choice.skill = None
    choice.by_skill = choice.by_skill and choice.skill is not None
    every = [action for action in request["actions"] if of_the_hand(model, action)]
    scope = [action for action in scope_of(request, choice) if of_the_hand(model, action)]
    kept = [card_id for card_id in choice.cards
            if any(card_id in cards_of(action) for action in scope)]
    if kept != choice.cards:
        choice.cards, choice.targets = kept, []
    skill = next((entry for entry in skills if entry["id"] == choice.skill), None)
    takes_cards = skill is not None and any(cards_of(action) for action in every if action["skill"] == skill["id"])
    wanted = set(choice.cards)
    offering = [] if takes_cards and not choice.cards else [       # a skill that takes a card has it before its seats
        action for action in scope if set(cards_of(action)) == wanted]
    targetable = seats_of(offering)
    choice.targets = [seat_id for seat_id in choice.targets if seat_id in targetable]
    # one action at the most: what a card is by a skill and what it is without one are entered each on its own
    the_one = next(iter(aimed_at(offering, choice.targets)), None)
    view["answer"] = {"type": "action", "id": the_one["id"]} if the_one is not None else None
    view["useOn"] = the_one is not None
    view["useTip"] = action_words(the_one) if the_one is not None else ""
    view["use"] = view["cancel"] = True                 # the two keys are always on the line in the play phase
    view["cancelOn"] = not choice.is_empty()
    view["end"] = True
    view["targetable"], view["targeted"] = targetable, list(choice.targets)

    # which cards of the hand can be clicked now: only those of the skill chosen by its button, or every card that is
    # something by itself or by one skill alone (a card two of them have to be used as one comes by its skill's button)
    if skill is not None and not takes_cards:            # a seat is chosen for a skill that takes no card
        view["clickable"], view["dim"] = [], []
    else:
        pool = {card_id for action in (scope if choice.by_skill else every) for card_id in cards_of(action)
                if choice.by_skill or not action["skill"] or len(cards_of(action)) == 1}
        view["clickable"] = [card_id for card_id in names if card_id in pool]
        view["dim"] = [card_id for card_id in names if card_id not in pool]

    lead = f"【{skill['name']}】" if skill is not None else ""
    what = "".join(f"【{names[card_id]}】" for card_id in choice.cards)
    whom = "、".join(names_of(model).get(seat_id, seat_id) for seat_id in choice.targets)
    if skill is not None and not takes_cards:
        view["context"] = f"{lead}→ {whom}" if choice.targets else f"{lead}点要指定的角色"
    elif not choice.cards:
        view["context"] = lead + skill["hint"] if skill is not None else PLAYING
    elif choice.targets and the_one is None:              # one of two seats chosen
        view["context"] = f"{lead}已选{what}→ {whom}{ONE_SEAT_MORE}"
    elif choice.targets:
        view["context"] = f"{lead}已选{what}→ {whom}"
    elif not offering:
        view["context"] = f"{lead}已选{what}：再点一张手牌和它一起用"
    elif the_one is not None:
        view["context"] = f"{lead}已选{what}：点「使用」" + (OR_A_SEAT if targetable else "")
    else:
        view["context"] = f"{lead}已选{what}：点{seat_words(seats_needed(offering))}"


def _plan_prompt(model: Mapping[str, Any], choice: Choice, view: dict) -> None:
    request = model["request"]
    choice.chosen = [option_id for option_id in choice.chosen if option_id in {o["id"] for o in request["options"]}]
    if choice.default is not None and choice.default not in choice.chosen:
        choice.default = None                          # the player took it up, or put another in its place
    in_hand = {card["option"]: card["id"] for card in model["hand"] if card.get("option")}
    others = {seat["id"] for seat in model["seats"] if not seat["me"]}
    held = {entry["option"] for entry in view["skills"] if entry["option"]}
    decline = decline_of(request)
    view["word"] = confirm_word(request)
    view["context"] = "　".join(part for part in (request["title"], request["message"]) if part) \
        + (SEVERAL.format(view["word"]) if request["max"] > 1 else "")
    for option in request["options"]:
        down = option["id"] in choice.chosen
        if decline is not None and option["id"] == decline["id"]:
            continue                                   # 取消 is the way to decline
        if option["id"] in held:
            continue                                   # the skill's button in the region of skills is the way to choose it
        if option["id"] in in_hand:
            view["clickable"].append(in_hand[option["id"]])   # a card of the hand is clicked in the hand
            continue
        if option.get("seat") in others:
            view["targetable"].append(option["seat"])  # a seat is clicked on its plate
            if down:
                view["targeted"].append(option["seat"])
            continue
        view["buttons"].append({"id": option["id"], "text": option_words(option["label"], option["card"]) if option["card"] else option["label"],
                                "card": option["card"], "look": "Pass" if option["category"] == "pass" else "",
                                "checked": down, "tip": card_tip(option["card"])})
    labels = {option["id"]: option["label"] for option in request["options"]}
    view["useOn"] = request["min"] <= len(choice.chosen) <= request["max"]
    view["answer"] = {"type": "choice", "ids": list(choice.chosen)} if view["useOn"] else None
    view["useTip"] = "；".join(labels[option_id] for option_id in choice.chosen) if view["useOn"] else ""
    view["use"] = view["cancel"] = True                 # the two keys are always on the line in a prompt
    view["decline"] = {"type": "choice", "ids": [decline["id"]]} if decline is not None else None
    view["cancelOn"] = view["decline"] is not None or bool(choice.chosen and choice.chosen != [choice.default])
    view["cancelTip"] = decline["label"] if decline is not None else ""


def click_card(model: Mapping[str, Any], choice: Choice, card_id: str) -> dict | None:
    """A card of the hand was clicked.  In a prompt its answer goes down or comes up.  In the play phase a card is
    what it is: what can be done with it without a skill is chosen, or, when only one skill can use it, that skill
    with it (several leave the choice to the buttons on the line).  While a skill chosen by its button stands, the
    card is chosen within it.  Nothing is answered at once."""
    request = model.get("request")
    if request is None or not waits_for_person(model):
        return None
    if request["kind"] == PROMPT:
        card = next((item for item in model["hand"] if item["id"] == card_id), None)
        if card is not None and card.get("option"):
            _pick(request, choice, card["option"])
        return None
    view = plan(model, choice)                         # puts the choice right, and says which cards can be clicked
    if card_id not in view["clickable"]:
        return None
    if choice.by_skill:
        choice.cards = cards_after(dict(request, actions=scope_of(request, choice)), choice.cards, card_id)
    else:
        own = [action for action in request["actions"] if card_id in cards_of(action) and of_the_hand(model, action)
               and len(cards_of(action)) == 1]           # a card two of them are used as one comes by its skill's button
        if card_id in choice.cards:                       # clicked again: it comes up, and leaves the skill it led into
            choice.skill, choice.cards = None, []
        else:
            skills = [entry["id"] for entry in view["skills"]]
            choice.skill = None if any(not action["skill"] for action in own) else min(
                {action["skill"] for action in own}, key=skills.index)   # the first in the region, were there several
            choice.cards = [card_id]
    choice.targets = []
    return None


def click_seat(model: Mapping[str, Any], choice: Choice, seat_id: str) -> dict | None:
    """A seat's plate was clicked: in the play phase the seat is chosen for what is down, or let go; in a prompt the
    option that names the seat goes down or comes up."""
    request = model.get("request")
    if request is None or not waits_for_person(model):
        return None
    if request["kind"] == PROMPT:
        option = next((item for item in request["options"] if item.get("seat") == seat_id), None)
        if option is not None:
            _pick(request, choice, option["id"])
        return None
    view = plan(model, choice)                         # puts the choice right, and says which seats can be clicked
    if seat_id not in view["targetable"]:
        return None
    wanted = set(choice.cards)
    offering = [action for action in scope_of(request, choice) if set(cards_of(action)) == wanted]
    if seat_id in choice.targets:
        choice.targets = [other for other in choice.targets if other != seat_id]
    else:
        more = choice.targets + [seat_id]
        building = any(len(action["targets"]) > len(choice.targets) and set(action["targets"]) <= set(more)
                       for action in offering)
        if not choice.targets or aimed_at(offering, more) or building:
            choice.targets = more
        else:
            choice.targets = [seat_id]
    return None


def _pick(request: Mapping[str, Any], choice: Choice, option_id: str) -> None:
    """A prompt: an option was clicked.  It comes up when it was down; a prompt that takes several answers keeps
    what is down until it has that many (the one down longest gives way to the next); one that takes a single answer
    has it in place of the one that was down."""
    if option_id not in {option["id"] for option in request["options"]}:
        return
    if option_id in choice.chosen:
        choice.chosen.remove(option_id)
    elif request["max"] > 1:
        if len(choice.chosen) >= request["max"]:
            choice.chosen.pop(0)
        choice.chosen.append(option_id)
    else:
        choice.chosen = [option_id]
    if choice.default is not None and choice.default not in choice.chosen:
        choice.default = None


def click_skill(model: Mapping[str, Any], choice: Choice, skill_id: str) -> dict | None:
    """A button of the region of skills was clicked.  In a prompt the skill's answer goes down or comes up.  In the
    play phase the skill is chosen, and what it takes is clicked after it (a card of the hand, then the seats); one
    that takes nothing is played at once (苦肉), and one chosen already comes up."""
    request = model.get("request")
    if request is None or not waits_for_person(model):
        return None
    entry = next((item for item in skills_shown(model, choice) if item["id"] == skill_id), None)
    if entry is None or not entry["on"]:
        return None
    if request["kind"] == PROMPT:
        _pick(request, choice, entry["option"])
        return None
    actions = [action for action in request["actions"]
               if action["skill"] == skill_id and of_the_hand(model, action)]
    if choice.skill == skill_id and not choice.cards:
        choice.skill, choice.targets, choice.by_skill = None, [], False     # clicked again: it comes up
        return None
    choice.cards, choice.targets = [], []
    choice.skill, choice.by_skill = None, False
    if all(not action["targets"] and not cards_of(action) for action in actions):
        return {"type": "action", "id": actions[0]["id"]}   # nothing is left to choose: it is played at once
    choice.skill, choice.by_skill = skill_id, True
    return None


def click_button(model: Mapping[str, Any], choice: Choice, button_id: str) -> dict | None:
    """One of the buttons on the line was clicked: the answer of a prompt it stands for goes down or comes up."""
    request = model.get("request")
    if request is None or not waits_for_person(model) or request["kind"] != PROMPT:
        return None
    _pick(request, choice, button_id)
    return None


def use(model: Mapping[str, Any], choice: Choice) -> dict | None:
    """What the key that confirms answers now; None when what is chosen is not an answer yet."""
    return plan(model, choice)["answer"]


def cancel(model: Mapping[str, Any], choice: Choice) -> dict | None:
    """What 取消 answers now.  What was chosen on purpose is put back first -- a skill chosen with the rest; a prompt
    is declined only when nothing of it was (what the page put down itself does not keep the prompt from being
    declined)."""
    view = plan(model, choice)
    if view["decline"] is not None and not (choice.chosen and choice.chosen != [choice.default]):
        return view["decline"]
    choice.cards, choice.skill, choice.targets = [], None, []
    choice.chosen, choice.default, choice.by_skill = [], None, False
    return None


def cards_down(model: Mapping[str, Any], choice: Choice) -> list[str]:
    """The cards of the hand that stand as down, from left to right: in the play phase those that were clicked; in a
    prompt those whose answer is down."""
    request = model.get("request")
    if request is None or not waits_for_person(model):
        return []
    if request["kind"] == PLAY:
        return [card["id"] for card in model["hand"] if card["id"] in set(choice.cards)]
    return [card["id"] for card in model["hand"] if card.get("option") in set(choice.chosen)]


def waits_for_person(model: Mapping[str, Any]) -> bool:
    """Whether the model waits for something only the player can click: a play or a prompt of the seat shown.
    A pause, a spectator's stop, the end of the game or another seat's turn are not."""
    request = model.get("request")
    return request is not None and request["kind"] in (PLAY, PROMPT) and request["seat"] == model["me"]


def is_over(model: Mapping[str, Any]) -> bool:
    return model.get("result") is not None


def spectating(model: Mapping[str, Any]) -> bool:
    request = model.get("request")
    return request is not None and request["kind"] == SPECTATE


def is_pause(model: Mapping[str, Any]) -> bool:
    request = model.get("request")
    return request is not None and request["kind"] == PRESENT and model.get("result") is None


def dump(model: Mapping[str, Any]) -> str:
    """A model as the sample files keep it: indented, Chinese as it is, keys in the order they were made."""
    return json.dumps(model, ensure_ascii=False, indent=1) + "\n"
