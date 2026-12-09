"""The presenter: the model a page draws, made from what a ``Table`` shows.

Pure Python and no Qt.  Everything here is data a JSON file can carry, so that the desktop page and the web page
draw one model and the tests keep samples of it (``tests/shark_views/``).

The rules know identifiers only.  Every name a page shows -- of a card, a hero, a skill, a kingdom, a role, a
mode, a phase, an outcome -- comes from the theme.  What passes as it is are the sentences the rules themselves
speak: the lines of the log, the title and the message of a request, the labels of the options and of the actions.
"""

from __future__ import annotations

import json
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
    """A skill by its short or its full name."""
    word = theme.data["skills"].get(short(skill_id), {})
    return {"id": short(skill_id), "name": word.get("name", short(skill_id)), "text": word.get("text", ""),
            "lord": bool(word.get("lord"))}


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
