"""The presenter: the model a page draws, made from what a ``Table`` shows.

Pure Python and no Qt.  Everything here is data a JSON file can carry, so that the desktop page and the web page
draw one model and the tests keep samples of it (``tests/shark_views/``).

The rules know identifiers only.  Every name a page shows -- of a card, a hero, a skill, a kingdom, a role, a
mode, a phase, an outcome -- comes from the theme.  What passes as it is are the sentences the rules themselves
speak: the lines of the log, the title and the message of a request, the labels of the options and of the actions.
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any, Mapping

from pokeshark.data import cards as card_data
from pokeshark.data import heroes as hero_data
from pokeshark.data import marks as mark_data
from pokeshark.data import modes as mode_data
from pokeshark.data import packs as pack_data
from pokeshark.engine import ai_beliefs
from pokeshark.engine import environment as environment_module
from pokeshark.engine.state import GamePhase
from pokeshark.table import HUMAN, PLAY, PRESENT, PROMPT, SPECTATE, PICK, Table

THEMES = "pokeshark.themes"
DEFAULT_THEME = "sanguosha"
VIEW_VERSION = 1
"""What a model of this version has; a page checks it before it draws."""

EQUIP_SLOTS = ("weapon", "armor", "horse_plus_one", "horse_minus_one")
"""The equipment slots of a seat, in the order a page shows them."""

CARD = "card:"
SUIT_ORDER = {"spades": 0, "hearts": 1, "clubs": 2, "diamonds": 3}

ART = "art"
"""The directory of a theme where its pictures are, by name: ``themes/<id>/art/``."""
PICTURES = (".png", ".jpg", ".jpeg")
FONTS = (".ttf", ".otf")
"""What a page loads on both ends for what it is given (the desktop page has Qt, which reads no webp everywhere
and no woff)."""
ART_KINDS = ("table", "card_back", "key", "key_gold")
"""The art that is one picture of the theme each: what lies under the page, the back of a card, and the frames of the
keys (the one that confirms is ``key_gold``)."""
FACES = "faces.json"
"""The file of a theme's ``art`` directory that says where the blanks are in the faces of its cards (made by
``tools/make_faces.py``).  A card whose picture it describes is the whole front of the card -- its picture, its frame
and its title -- with a pill at the top left that the page fills with the sign of the suit and the rank and, on a
weapon and on a mount, a seal at the bottom right for a number (``card_view``: ``face``, ``seal``).  A picture it does
not describe is the picture in the middle of a card, in a window of the page's own card, as every picture was until
2026-12-20."""
FACE_PARTS = 10000
"""To how many parts of the picture the places in a face are brought, for the model to carry."""
FX = "fx"
"""The directory of a theme's ``art`` where the kit of the battle's show stands (2026-12-29, the user's kit
PokeShark_BattleFX; ``docs/PRESENTER.md``, the battle's show): ``manifest.json`` says of each effect where its atlas
is and how it is played -- 12 frames of 256 x 256 in a picture of 4 columns and 3 rows, how long it lasts, where it is
anchored and how it is blended --; ``atlases/<id>.png`` are the atlases, ``textures/<name>.png`` eight transparent
pictures of the weathers and the terrains, ``sfx/<name>.wav`` twelve short sounds.  A theme that has none of it is
missing nothing it needs: the page shows the game without the show, as it did before that day."""
FX_MANIFEST = "manifest.json"
"""The file of ``art/fx/`` that says what the kit has (read into the form a page is given: ``fx_view`` -- never a file a
page asks for itself, as ``faces.json`` is not)."""
FX_SOUND_TYPES = {".wav": "audio/wav"}
"""What a sound of the kit is given in by both servers (a picture is given in by ``ART_TYPES`` of ``pokeshark.server``)."""
FX_R2 = "r2"
"""The directory under ``art/fx/`` where the SECOND pack of the battle's show stands (2026-12-29, the user's pack
PokeShark_BattleFX_R2: the chains, the flames of a 决斗, the weathers and the terrains of the second design, and what
stands over a seat's card for its hazard and its aura).  A directory of its own with a table of its own, under ``r2`` of
the first kit: nothing of the first kit is replaced -- its ``grass`` (a texture) and its ``fog`` are not the second
pack's ``grass`` and ``mist``, and the page asks for each by its own table.  A theme that has none of it is missing
nothing it needs: the page plays the first kit's show as it did."""
FX_CATALOG = "catalog.json"
"""The file of ``art/fx/r2/`` that says what the second pack has: ``textures``, ``atlases`` and ``audio``, each entry as the
pack's file says of it (read into the form a page is given with the first kit, under ``r2`` -- never a file a page asks
for itself, as ``manifest.json`` is not)."""
FX_GROUPS = ("atlases", "textures", "sfx")
"""The groups of the second pack's catalog, by the name the page reads (the catalog's ``audio`` is the page's ``sfx``)."""


def find_fx(directory: Path | None) -> dict | None:
    """What a theme has of the battle's show (the kit of ``art/fx/``, 2026-12-29), or None where it has none: its
    ``manifest`` -- every effect whose atlas stands there, by id, as the kit's file says of it with the address of the atlas
    in the place of its file (``art/fx/atlases/slash.png``: what a page asks the theme for) --, its ``textures`` by name and
    its ``sfx`` by name, each the address of a file that stands there.  An effect, a texture or a sound whose file is not
    there is not had: a page draws without what is not there."""
    root = directory / ART / FX if directory is not None else None
    if root is None or not (root / FX_MANIFEST).is_file():
        return None
    try:
        manifest = json.loads((root / FX_MANIFEST).read_text(encoding="utf-8"))
    except ValueError:
        return None
    kit: dict = {"manifest": {}, "textures": {}, "sfx": {}}
    for effect_id, entry in manifest.items():
        if not isinstance(entry, Mapping) or not isinstance(entry.get("file"), str):
            continue
        file = root / entry["file"]
        if file.is_file() and file.resolve().is_relative_to(root.resolve()):
            kit["manifest"][effect_id] = {**entry, "file": f"{ART}/{FX}/{entry['file']}"}
    for group, suffixes in (("textures", PICTURES), ("sfx", tuple(FX_SOUND_TYPES))):
        folder = root / group
        if folder.is_dir():
            for file in sorted(folder.iterdir()):
                if file.is_file() and file.suffix.lower() in suffixes:
                    kit[group][file.stem] = f"{ART}/{FX}/{group}/{file.name}"
    pack = _find_pack(root)
    if pack:
        kit[FX_R2] = pack
    return kit if kit["manifest"] else None


def _find_pack(root: Path) -> dict | None:
    """What a theme has of the SECOND pack of the battle's show (``art/fx/r2/``, 2026-12-29), or None where it has none
    or its catalog cannot be read: ``atlases`` and ``textures`` by id -- each as the catalog says of it (the frames, how
    long it lasts, whether it loops, where it is anchored, how it is blended), with the address of the file in the place of
    its path (``art/fx/r2/atlases/flame.png``) --, and ``sfx`` by name the same way (how long a sound is and whether it
    loops).  An entry whose file is not there, or names a file outside the pack, is not had: a page draws without what is
    not there."""
    folder = root / FX_R2
    if not (folder / FX_CATALOG).is_file():
        return None
    try:
        catalog = json.loads((folder / FX_CATALOG).read_text(encoding="utf-8"))
    except ValueError:
        return None
    if not isinstance(catalog, Mapping):
        return None
    pack: dict = {group: {} for group in FX_GROUPS}
    for group, named in (("atlases", "atlases"), ("textures", "textures"), ("sfx", "audio")):
        entries = catalog.get(named)
        if not isinstance(entries, Mapping):
            continue
        for item_id, entry in entries.items():
            if not isinstance(item_id, str) or not item_id or not isinstance(entry, Mapping) or not isinstance(entry.get("file"), str):
                continue
            file = folder / entry["file"]
            if file.is_file() and file.resolve().is_relative_to(folder.resolve()):
                pack[group][item_id] = {**entry, "file": f"{ART}/{FX}/{FX_R2}/{entry['file']}"}
    return pack if any(pack.values()) else None


def find_art(directory: Path | None) -> dict:
    """The art a theme has, by address.  ``directory`` is the theme's own (``themes/<id>/``).  Nothing is declared
    anywhere: what stands in its ``art`` directory is what there is -- ``hero/<id>.png`` is the portrait of that
    hero, ``card/<id>.png`` the picture of that card, ``table`` what lies under the page, ``card_back`` the back of
    a card, ``key`` and ``key_gold`` the frames of the keys, ``display.ttf`` a font for names.  An address is the
    file's name under the theme's directory (``art/card/tao.png``); a page asks the theme for the file it names
    (``Theme.art_path``).  ``faces.json`` says of the pictures in ``card/`` that are the whole front of a card where
    their blanks are (``faces``, by kind: ``_faces``).  ``fx`` is the kit of the battle's show, where the theme has one
    (``find_fx``).  A theme without such a directory, and a theme without this or that picture, is missing nothing it
    needs: ``hero``, ``card`` and ``faces`` say which ones there are, the rest is None, and a page draws without what
    is not there."""
    art: dict = {"hero": {}, "card": {}, "faces": {}, "font": None, FX: None, **{kind: None for kind in ART_KINDS}}
    root = directory / ART if directory is not None else None
    if root is None or not root.is_dir():
        return art
    for group in ("hero", "card"):
        folder = root / group
        if folder.is_dir():
            for file in sorted(folder.iterdir()):
                if file.suffix.lower() in PICTURES and file.is_file():
                    art[group][file.stem] = f"{ART}/{group}/{file.name}"

    def first(stem: str) -> str | None:
        for suffix in PICTURES:
            if (root / f"{stem}{suffix}").is_file():
                return f"{ART}/{stem}{suffix}"
        return None

    for kind in ART_KINDS:
        art[kind] = first(kind)
    for suffix in FONTS:
        if (root / f"display{suffix}").is_file():
            art["font"] = f"{ART}/display{suffix}"
    faces = root / FACES
    if faces.is_file():
        art["faces"] = _faces(json.loads(faces.read_text(encoding="utf-8")))
    art[FX] = find_fx(directory)
    return art


def _faces(data: Mapping[str, Any]) -> dict[str, dict]:
    """What ``FACES`` says of each face of the theme, as a page draws by it: everything in parts of the picture's own
    sides -- ``corner``, ``[left, top, right, bottom]`` of the pill at the top left (its fill, inside its outline);
    ``seal``, ``[cx, cy, radius]`` of the disc at the bottom right, or None where the face has none; ``round``, the
    radius of the face's own rounded corner, in parts of the picture's width."""
    width, height = data["size"]

    def part(value: float, whole: float) -> float:
        return round(value * FACE_PARTS / whole) / FACE_PARTS

    return {kind_id: {"corner": [part(face["corner"][0], width), part(face["corner"][1], height),
                                 part(face["corner"][2], width), part(face["corner"][3], height)],
                      "seal": [part(seal[0], width), part(seal[1], height), part(seal[2], width)] if seal else None,
                      "round": part(data["round"], width)}
            for kind_id, face in data["faces"].items() for seal in [face.get("seal")]}


def art_view(theme: "Theme") -> dict:
    """The art of the theme that is not one card's or one hero's, as the model carries it: what lies under the page,
    the back of a card, the frames of the keys and the font of names -- each an address, or None without one."""
    return {kind: theme.art[kind] for kind in (*ART_KINDS, "font")}


def fx_view(theme: "Theme") -> dict | None:
    """The kit of the battle's show as a page is given it -- once, with the set-up's form, and not with every model as
    the pictures of the page itself are (it is seven kilobytes as JSON): ``find_fx`` of the theme, or None where the theme has
    none.  The second pack, where the theme has one, rides under ``r2``."""
    return copy.deepcopy(theme.art[FX])


KEY_WORDS = ("结束回合", "取消", "直接看结局", "使用", "弃置", "确定")
"""Every word a key under the hand can say (``ui/action_bar.py`` and ``confirm_word``)."""


def display_words(theme: "Theme") -> list[str]:
    """The words the page writes in the font of the theme, when it has one: the names of the cards, the names of the
    heroes and the words of the keys.  Such a font has to have their letters (``tools/make_font.py`` makes one that
    does); one it has not is written in the page's own font."""
    return ([card_view(kind.kind_id, theme)["name"] for kind in card_data.CARD_KINDS]
            + [hero_view(hero.hero_id, theme)["name"] for hero in hero_data.HEROES]
            + list(KEY_WORDS) + list(DRAFT_WORDS) + list(ARENA_WORDS))


class Theme:
    """The words and colours of one theme, and its art."""

    def __init__(self, data: Mapping[str, Any], directory: Path | None = None) -> None:
        self.data = data
        self.id: str = data["id"]
        self.name: str = data["name"]
        self.directory = Path(directory) if directory is not None else None
        """Where the theme's files are (``themes/<id>/``); None for words alone, which have no art."""
        self.art = find_art(self.directory)

    @classmethod
    def load(cls, name: str = DEFAULT_THEME) -> "Theme":
        """The theme pack ``name`` of ``pokeshark/themes/``; ``ValueError`` when it lacks a word the data needs."""
        path = resources.files(THEMES).joinpath(f"{name}.json")
        if not path.is_file():
            raise ValueError(f"there is no theme pack named {name!r}")
        theme = cls(json.loads(path.read_text(encoding="utf-8")),
                    directory=Path(__file__).resolve().parent / "themes" / name)
        theme.check()
        return theme

    def art_path(self, address: str | None) -> Path | None:
        """The file of the theme's art that ``address`` names, or None when the theme has none there.  The address
        is looked up among the theme's own and never joined to the directory: what comes from a page cannot name a
        file."""
        if not isinstance(address, str) or self.directory is None or address not in self.addresses():
            return None
        return self.directory / address

    def addresses(self) -> set[str]:
        """Every address of art the theme has."""
        found = {address for address in (self.art[kind] for kind in (*ART_KINDS, "font")) if address}
        for group in ("hero", "card"):
            found.update(self.art[group].values())
        if self.art[FX] is not None:
            found.update(entry["file"] for entry in self.art[FX]["manifest"].values())
            found.update(self.art[FX]["textures"].values())
            found.update(self.art[FX]["sfx"].values())
            for group in FX_GROUPS:                       # the second pack: every entry carries its file's address
                found.update(entry["file"] for entry in (self.art[FX].get(FX_R2) or {}).get(group, {}).values())
        return found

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
    ``text`` is what the card does, for a tool tip; ``art`` is the address of its picture in the theme, or None
    when the theme has none for it (the page draws the card without one).  ``face`` says, where the theme describes
    the picture (``FACES``), where the blanks of that face are: the page draws the picture as the whole card, the
    sign of the suit and the rank in its pill and ``seal`` -- how far a weapon reaches, or a mount's ``+1`` or
    ``-1``, the theme's word -- in its seal; None where the picture is not so described.  ``name`` and ``tag`` stay:
    a page writes them itself where the card is overlapped or has no face, and what reads the model has them.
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
        "art": theme.art["card"].get(definition.kind_id) if definition is not None else None,
        "face": theme.art["faces"].get(definition.kind_id) if definition is not None else None,
        "seal": word.get("seal", ""),           # what the seal of the face says: a weapon's reach, a mount's +1 or -1
    }


def skill_view(skill_id: str, theme: Theme) -> dict:
    """A skill by its short or its full name.  ``locked``: the skill is always in effect and is never chosen (the data
    says which are); a page shows such a skill as a tag and never as a button.  ``kind`` is what the data says it is:
    common, locked, limited (once in a game), awaken (happens once, by itself), mission (settles once)."""
    word = theme.data["skills"].get(short(skill_id), {})
    definition = next((skill for skill in hero_data.SKILLS if short(skill.skill_id) == short(skill_id)), None)
    return {"id": short(skill_id), "name": word.get("name", short(skill_id)), "text": word.get("text", ""),
            "lord": bool(word.get("lord")), "locked": definition.locked if definition is not None else False,
            "kind": definition.kind if definition is not None else "common"}


def skill_standing(skill: dict, theme: Theme, gained: bool, used: bool) -> dict:
    """A skill as a seat has it now (``skill_view`` of it, and): ``gained`` -- it was not its hero's own; ``spent`` --
    a limited skill that was used in this game or an awaken one that happened, never to be chosen again; and ``tag``,
    the one word a page writes beside its name, from the theme: 锁定技, 已用, 限定技, 觉醒技 or 获得 (nothing for a
    skill that is simply its hero's own and to be chosen)."""
    spent = used and skill["kind"] in ("limited", "awaken", "mission")
    words = theme.data.get("skill_kinds", {})
    tag = (words.get("locked", "") if skill["locked"] else words.get("spent", "") if spent
           else words.get(skill["kind"], "") if skill["kind"] in ("limited", "awaken", "mission", "legendary")
           else words.get("gained", "") if gained else "")
    return dict(skill, gained=gained, spent=spent, tag=tag)


def hero_view(hero_id: str, theme: Theme) -> dict:
    """A hero: name, kingdom and its colour, vigour, skills with what they do, and the address of its portrait
    (``art``; None when the theme has none for it)."""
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
        "region": hero.region.value if hero.region else "",
        "half_heart": hero.half_heart,
        "skills": [skill_view(skill_id, theme) for skill_id in hero.skill_ids],
        "art": theme.art["hero"].get(hero_id),
    }


def setup_form(theme: Theme) -> dict:
    """What the set-up panel offers: the modes, the difficulties, the heroes, the roles one may choose; and the
    art of the theme that is not one card's or one hero's (``art``: the page draws with it before a game; ``fx``: the
    kit of the battle's show, 2026-12-29 -- None where the theme has none)."""
    return {
        "view": VIEW_VERSION,
        "art": art_view(theme),
        "fx": fx_view(theme),                  # the kit of the battle's show (2026-12-29): None where the theme has none
        "modes": [{
            "id": mode.mode_id,
            "name": theme.word("modes", mode.mode_id, mode.name),
            "players": mode.player_count,
            "identities": bool(mode.identity_counts),
            "note": theme.data.get("modes", {}).get(mode.mode_id, {}).get("note", ""),
            # who sits on which camp, in a line (2026-12-30, the user's word: 介绍改成两行，第一行为阵营配置): the
            # line above the note on both set-ups
            "camps": theme.data.get("modes", {}).get(mode.mode_id, {}).get("camps", ""),
        } for mode in mode_data.MODES],
        "difficulties": [{"id": item.difficulty.value, "name": theme.word("difficulties", item.difficulty.value, item.label)}
                         for item in mode_data.DIFFICULTIES],
        "heroes": [hero_view(hero.hero_id, theme) for hero in hero_data.HEROES],
        # which heroes a game is drawn from: the pools the set-up page offers, in its order (the first is the one a page
        # chooses where nothing was chosen), and the heroes of each
        "pools": [{"id": pool_id, "name": theme.data.get("pools", {}).get(pool_id, {}).get("name", mode_data.POOL_BY_ID[pool_id].name),
                   "note": theme.data.get("pools", {}).get(pool_id, {}).get("note", mode_data.POOL_BY_ID[pool_id].note),
                   "heroes": list(mode_data.heroes_of_pool(pool_id))} for pool_id in mode_data.PAGE_POOLS],
        # the packs of the wild kingdom (2026-12-15, the draft's section 6), in the order the data lists them: a key for
        # each beside the choice of the pool, and the heroes of each
        "packs": [{"id": pack.pack_id, "base": pack.pack_id == pack_data.BASE_PACK,
                   "name": theme.data.get("packs", {}).get(pack.pack_id, {}).get("name", pack.name),
                   "note": theme.data.get("packs", {}).get(pack.pack_id, {}).get("note", pack.note),
                   "heroes": list(pack_data.pack_heroes(pack.pack_id))} for pack in pack_data.PACKS],
        "roles": [{"id": role.value, "name": theme.word("roles", role.value, role.value),
                   "colour": theme.colour("roles", role.value)}
                  for role in mode_data.Identity],
    }


def pool_chosen(kept: str) -> tuple[str, tuple[str, ...]]:
    """What a page shows as chosen, from the pool it kept -- as a set-up writes a pool (``wild+B00+E01``), or as a page
    kept it from before there were packs (``wild`` alone): the key of the pool that is on, and the packs of the wild
    kingdom that are on.  Nothing kept, or a pool the page does not offer: the first pool of the form with the base
    pack alone (the draft: the base pack is on by default).  The wild kingdom with no pack named: every pack, as that
    player had them.  The pool of the standard heroes has no packs of heroes.  A pack the data no longer has is not
    on; where that leaves none of the heroes, the base pack is.  A pack of cards (万象天境, since 2026-12-23) stands
    beside any pool and is on where the pool kept names it (``standard+C01``)."""
    pool, packs = mode_data.split_pool(kept or "")
    cards = tuple(pack.pack_id for pack in pack_data.PACKS if pack.pack_id in packs and not pack.heroes)
    if pool not in mode_data.PAGE_POOLS:
        return mode_data.PAGE_POOLS[0], (pack_data.BASE_PACK,) + cards
    if pool != mode_data.WILD_POOL:
        return pool, cards
    if not packs:
        return pool, (tuple(pack.pack_id for pack in pack_data.PACKS if pack.heroes)
                      if mode_data.PACK_MARK not in (kept or "") else (pack_data.BASE_PACK,))
    on = tuple(pack.pack_id for pack in pack_data.PACKS if pack.pack_id in packs and pack.heroes) or (pack_data.BASE_PACK,)
    return pool, on + cards


def pool_written(pool: str, packs=()) -> str:
    """How a set-up writes what a page chose: the pool, with the packs that are on -- the wild kingdom's with their
    heroes (``wild+B00+E01``), a pack of cards beside any pool (``standard+C01``) --; the packs in the order the data
    lists them."""
    return mode_data.pool_of(pool, packs)


def heroes_offered(form: Mapping[str, Any], pool: str, packs=()) -> tuple[str, ...]:
    """The heroes the set-up offers: those of the pool, as the form lists them -- for the wild kingdom those of the
    packs that are on, in the pool's own order.  A form that names no pool offers every hero."""
    named = {item["id"]: item["heroes"] for item in form.get("pools", ())}
    if pool not in named:
        return tuple(hero["id"] for hero in form.get("heroes", ()))
    if pool != mode_data.WILD_POOL or not packs:
        return tuple(named[pool])
    return tuple(hero_id for hero_id in named[pool] if pack_data.PACK_OF_HERO.get(hero_id) in set(packs))


AUTO, MANUAL = "auto", "manual"
"""The two ways a page marks the identities it cannot see (2026-12-29, the user's word: 新增机制：标记身份（可选自动 或
手动）): ``AUTO`` -- 按照默认的身份判别方式来自动标记（会随着行为刷新）: what ``engine.ai_beliefs`` infers of every hidden
seat from what was done, and not done, in public, read again at every model, so a mark follows what the seats do;
``MANUAL`` -- the label of a seat that can be marked is a list to choose from, and the player says of each seat what it
is.  A mark is for the eye of the player alone: nothing of the game reads it, and a record does not carry it.

The way is chosen IN THE GAME (the user's word of the same day: 手动/自动标记身份的按钮，可以放在游戏内的设置里切换，而不是在
主界面切换): the model of an identity game carries the two ways (``marks_view``: ``title``, ``ways``) and a page shows them among
the settings of the game.  It may be changed while the game is on -- the marks a player set by hand are kept all the same
and stand again where the way comes back to ``MANUAL`` --, and a page keeps the way for the games to come.  The set-up has no
key of it (until that word it had: 自动｜手动 at the end of its 身份 row)."""
MARKS = (AUTO, MANUAL)
GROUP = "role_marks"
"""Where the theme keeps the words of the marks (``tools/make_theme.py``: the two ways, the name of the setting and the word that
clears a mark); the theme's ``marks`` is another thing (the chips the skills of the wild kingdom leave on a seat)."""
WORDS = {AUTO: "自动", MANUAL: "手动"}
"""What the two ways are called where the theme has no word of them."""
TITLE = "标记身份"
"""What the setting is called on a page where the theme has no word of it."""
NONE = "???"
"""The option of the picker that clears a mark (the user's word of 2026-12-29: 四个选项分别为??? 忠臣 反贼 内奸) where the theme
has no word of it."""
SHOWN_BY = 0.10
"""How much likelier than its bare share of the roles that are left the likeliest role of a hidden seat has to be for
the automatic mark to name it.  Nothing marks a seat while nothing was done: at the opening of a five-player game
every hidden seat but the person's own share the roles that are left alike (a loyalist reads rebel 0.67 and turncoat
0.33 in each of the other three, and the first share alone is no reading of any seat -- all three would be rebels);
one blow at the lord, one turn let pass, one seat helped, and the mark comes.  A seat that is all but one role is
marked whatever was done (``SHOWN_SURE``): when one hidden seat and one role are left, the count itself says it."""
SHOWN_SURE = 0.9


@dataclass(frozen=True)
class RoleMarks:
    """How a page marks the hidden identities of an identity game (``marks`` of ``game_view``).  ``mode`` is ``AUTO`` or
    ``MANUAL`` (anything else is read as ``AUTO``); ``roles`` are the player's own marks, the id of a seat by the id of
    the role it is marked with -- kept whatever the way is, and shown by ``MANUAL`` alone, so that they stand again where
    the way comes back to it.  The page keeps them -- they are not the game's: the table does not hold them, the
    computer never reads them, and a record does not carry them."""

    mode: str = AUTO
    roles: Mapping[str, str] = field(default_factory=dict)


def role_view(role: str, theme: Theme) -> dict:
    """A role a player may mark a seat with, as the model carries it: its id, its word and its colour from the theme."""
    return {"role": role, "name": theme.word("roles", role, role), "colour": theme.colour("roles", role)}


def mark_view(role: str, theme: Theme, way: str, sure: float | None = None) -> dict:
    """A mark as the model carries it: the role (``role_view``), by which way it was made (``how``), and -- of the
    automatic way -- how sure the inference is (``sure``)."""
    return dict(role_view(role, theme), how=way, **({"sure": round(sure, 3)} if sure is not None else {}))


def marks_view(table: Table, theme: Theme, seat: str, players: list[dict], marks: RoleMarks) -> dict:
    """What the model says of the marks of an identity game for the seat ``seat`` (a game of public identities only has
    none of it): ``mode``; ``roles``, those a player may mark a seat with (the roles the mode hides: not the lord's,
    which lies open); ``ways``, the two ways as the settings of a game show them (each with its name and its note),
    ``title``, what the setting is called, and ``none``, the word of the option that clears a mark; and ``by_seat``, of
    EVERY seat the same keys -- ``markable``, whether it can be marked (its identity hidden, and not the player's own,
    which the player knows), its ``mark`` (None where there is none) and, of the automatic way, ``beliefs``: what is
    believed of the seat, the likeliest role first (nothing of a seat whose identity the player knows or that cannot
    be marked).

    The automatic mark is the likeliest role of the seat once the table has said something of it (``SHOWN_BY``,
    ``SHOWN_SURE``); the beliefs are ``engine.ai_beliefs.shown_identities``, the inference the computer goes by --
    with what was not done read whoever the player is (a rebel sees that a seat let its turn pass too).  A mark of
    the player's on a seat that cannot be marked -- one whose identity lies open now, the lord's, the player's own,
    a seat that is not at the table -- is not shown and changes nothing."""
    mode = AUTO if marks.mode != MANUAL else MANUAL
    counts = mode_data.MODE_BY_ID[table.setup.mode].identity_counts
    roles = [role.value for role, count in counts if role.value != "lord"]
    beliefs = priors = None
    if mode == AUTO:
        observation = table.observation(seat)
        if observation is not None:
            beliefs, priors = ai_beliefs.shown_identities(observation), ai_beliefs.role_priors(observation)
    by_seat: dict[str, dict] = {}
    for player in players:
        entry = {"markable": False, "mark": None}
        if mode == AUTO:
            entry["beliefs"] = []
        if player["identity"] is None and player["id"] != seat:
            entry["markable"] = True
            held = sorted(((role, value) for role, value in (beliefs or {}).get(player["id"], {}).items() if value > 0),
                          key=lambda item: (-item[1], item[0]))
            if mode == MANUAL:
                if marks.roles.get(player["id"]) in roles:
                    entry["mark"] = mark_view(marks.roles[player["id"]], theme, MANUAL)
            elif held:
                best, sure = held[0]
                if sure >= SHOWN_SURE or sure >= (priors or {}).get(player["id"], {}).get(best, 0.0) + SHOWN_BY:
                    entry["mark"] = mark_view(best, theme, AUTO, sure)
                entry["beliefs"] = [dict(role_view(role, theme), sure=round(value, 3)) for role, value in held]
        by_seat[player["id"]] = entry
    return {"mode": mode, "roles": roles,
            "title": theme.word(GROUP, "title", TITLE), "none": theme.word(GROUP, "none", NONE),
            "ways": [{"id": way, "name": theme.word(GROUP, way, WORDS[way]),
                      "note": theme.data.get(GROUP, {}).get(way, {}).get("note", "")} for way in MARKS],
            "by_seat": by_seat}


LANDLORD = "landlord"
"""The namespace of the skills a mode grants in play (``data/heroes.py``: 飞扬 and 跋扈, the landlord's of 斗地主 from the
game's start; ``engine/match.py`` lays them on that seat).  No playable hero carries it, so the codex tells of them where it
tells of the mode (``MODE_SKILLS``)."""
MODE_SKILLS = {"two_heroes": LANDLORD}
"""Whose skills each mode grants in play, by the namespace the data keeps them under: for the codex."""
CODEX_TABS = ("heroes", "cards", "how")
"""The tabs of the codex, in the order a page shows them: the heroes, the cards, how the game is played."""
GAP = "\u3000"
"""What stands between two words written side by side in a line of the codex."""


def codex_view(theme: Theme) -> dict:
    """The codex (图鉴, 2026-12-17): the reference the set-up page opens beside its key -- every hero with what its skills
    do, every card with what it does, and how the game is played and where a beginner begins.  Data a JSON file can carry,
    like the model of a game; the words are the theme's (``codex`` of it, made by ``tools/make_theme.py``) and the names and
    the texts of the skills and the cards are the data's.

    Three tabs (``CODEX_TABS``), each of groups of entries.  ``heroes``: a group for each pack of the heroes named after
    Pokémon and one for the standard heroes.  ``cards``: a group for each of the three kinds of cards, an entry for each
    card.  ``how``: one group without a name -- how each mode is won, the phases of a turn, how the page is worked, the
    words the rules use, and what is recommended to a beginner.

    An entry has ``lines`` (``_codex_line``), ``facts`` (small words with the colour each is written in: the kingdom and the
    vigour of a hero, the slot an equipment goes into) and what stands at its head: ``art``, the portrait of a hero that the
    theme has (None where it has none, and the page looks for a sprite of the host's by the entry's ``id``), or ``card``, a
    card of the deck as a page draws it.  A page keeps which tab, group and entry are shown; a line's ``to`` names one.
    """
    words = theme.data.get("codex", {})
    tabs = words.get("tabs", {})
    groups = {"heroes": _codex_heroes(theme, words), "cards": _codex_cards(theme),
              "how": [{"id": "how", "name": "", "note": "", "entries": _codex_how(theme, words)}]}
    return {"title": words.get("title", ""), "back": words.get("back", ""), "to_list": words.get("to_list", ""),
            "tabs": [{"id": tab, "name": tabs.get(tab, ""), "groups": groups[tab]} for tab in CODEX_TABS]}


def _codex_line(name: str | None = None, text: str = "", tag: str = "", to: Mapping[str, Any] | None = None,
                inline: bool = False) -> dict:
    """A line of an entry of the codex: ``name`` -- a skill, a phase, a mode, a lead word; nothing for a paragraph --,
    ``tag``, what stands beside the name (锁定技, how many players), ``text``, and ``to``, the entry a tap on the name goes
    to (a hero recommended to a beginner is a way to his skills).  ``inline`` (``True`` on the line only then): the text is
    the sentence of a lead word and follows the name, where otherwise it stands under the name."""
    line = {"name": name, "tag": tag, "text": text}
    if to is not None:
        line["to"] = dict(to)
    if inline:
        line["inline"] = True
    return line


def _codex_entry(entry_id: str, name: str, lines: list[dict], facts: list[dict] | None = None, **head: Any) -> dict:
    """An entry of the codex: its ``id`` in its group, its ``name``, its ``facts`` (small words, each with the colour it is
    written in) and its ``lines``; ``head`` is what stands at its head -- ``art``, the portrait of a hero in the theme, or
    ``card``, a card as a page draws it."""
    entry = {"id": entry_id, "name": name, "facts": list(facts or []), "lines": lines}
    entry.update(head)
    return entry


def _codex_skill(skill_id: str, theme: Theme, words: Mapping[str, Any], gained: bool = False) -> dict:
    """A skill as a line of the codex: its name, what it is (``skill_standing``: 锁定技, 限定技, ... -- not written where
    its text begins with that word, as the wild kingdom's do --, 主公技 for a lord's) and what it does.  ``gained``: one the
    hero does not start with and comes to in play, said so before what it is."""
    view = skill_view(skill_id, theme)
    tag = skill_standing(view, theme, gained=False, used=False)["tag"]
    said = [words.get("gained", "")] if gained else []
    said += [tag] if tag and not view["text"].startswith(tag) else []
    said += [words.get("lord_skill", "")] if view["lord"] else []
    return _codex_line(view["name"], view["text"], GAP.join(word for word in said if word))


def _codex_hero(hero_id: str, theme: Theme, words: Mapping[str, Any]) -> dict:
    """A hero as an entry of the codex: its kingdom and its vigour, and a line for each of its skills -- those it starts with,
    then those of its own that it comes to in play (the stances of 坚盾剑怪, the 气魄 of 袋龙, ...), said to be gained."""
    hero = hero_view(hero_id, theme)
    definition = hero_data.HERO_BY_ID[hero_id]
    own = set(definition.skill_ids)
    lines = [_codex_skill(skill_id, theme, words) for skill_id in definition.skill_ids]
    lines += [_codex_skill(skill.skill_id, theme, words, gained=True)
              for skill in hero_data.SKILLS if skill.hero_id == hero_id and skill.skill_id not in own]
    return _codex_entry(hero_id, hero["name"], lines,
                        facts=[{"text": hero["kingdom_name"], "colour": hero["colour"]},
                               *([{"text": hero["region"]}] if hero["region"] else []),
                               {"text": str(words.get("vigour", "")).format(hp=hero["hp"])},
                               *([{"text": "半心 ½"}] if definition.half_heart else [])],
                        art=hero["art"], colour=hero["colour"])


def _codex_heroes(theme: Theme, words: Mapping[str, Any]) -> list[dict]:
    """The groups of the heroes: one for each pack of the heroes named after Pokémon, as the set-up lists the packs, then one
    for the standard heroes."""
    groups = []
    for pack in pack_data.PACKS:
        if not pack.heroes:
            continue                         # a pack of cards (万象天境): its cards are the codex's fourth group
        word = theme.data.get("packs", {}).get(pack.pack_id, {})
        groups.append({"id": pack.pack_id, "name": word.get("name", pack.name), "note": word.get("note", pack.note),
                       "entries": [_codex_hero(hero_id, theme, words) for hero_id in pack_data.pack_heroes(pack.pack_id)]})
    pool = mode_data.STANDARD_POOL
    word = theme.data.get("pools", {}).get(pool, {})
    groups.append({"id": pool, "name": word.get("name", mode_data.POOL_BY_ID[pool].name),
                   "note": word.get("note", mode_data.POOL_BY_ID[pool].note),
                   "entries": [_codex_hero(hero_id, theme, words) for hero_id in mode_data.heroes_of_pool(pool)]})
    return groups


def _codex_cards(theme: Theme) -> list[dict]:
    """The groups of the cards: one for each of the kinds (基本牌, 锦囊牌, 装备牌 and, since 2026-12-23, 环境牌 -- the pack
    万象天境's), in the order the data names them, with an entry for each card -- the first of its kind in the deck, as a
    page draws it, and what it does."""
    groups: dict[str, dict] = {}
    for kind in card_data.CARD_KINDS:
        card = card_view(next(item.definition_id for item in card_data.ALL_CARD_DEFINITIONS if item.kind_id == kind.kind_id), theme)
        entry = _codex_entry(kind.kind_id, card["name"], [_codex_line(text=card["text"])],
                             facts=[{"text": card["tag"]}] if card["tag"] else [], card=card)
        group = groups.setdefault(kind.category.value, {"id": kind.category.value, "name": "", "note": "", "entries": []})
        group["name"] = theme.data.get("card_categories", {}).get(kind.category.value, kind.category.value)
        group["entries"].append(entry)
    return list(groups.values())


def _codex_how(theme: Theme, words: Mapping[str, Any]) -> list[dict]:
    """The entries of how the game is played, as the theme lists them (``codex.how`` of ``tools/make_theme.py``): those with
    their lines written whole (``inline``: the lead word and its sentence on one line), and the four made here from the data -- how each mode is won (with the skills a mode grants:
    the landlord's 飞扬 and 跋扈), the phases of a turn, the modes in the order recommended to a beginner, and the heroes
    recommended, each a way to its skills."""
    data = theme.data
    entries = []
    for section in words.get("how", ()):
        lines = [_codex_line(line.get("name"), line.get("text", ""), line.get("tag", ""), inline=bool(section.get("inline")))
                 for line in section.get("lines", ())]
        where = section["id"]
        if where == "wins":
            for mode in mode_data.MODES:
                note = data.get("modes", {}).get(mode.mode_id, {}).get("note", "")
                # the mode -- how it is won --, and under it how it is dealt (the note of the set-up)
                lines.append(_codex_line(theme.word("modes", mode.mode_id, mode.name),
                                         data.get("mode_wins", {}).get(mode.mode_id, ""),
                                         str(words.get("players", "")).format(count=mode.player_count)))
                if note:
                    lines.append(_codex_line(text=note))
                granted = [skill for skill in hero_data.SKILLS if skill.hero_id == MODE_SKILLS.get(mode.mode_id)]
                for skill in granted:
                    line = _codex_skill(skill.skill_id, theme, words)
                    line["tag"] = GAP.join(word for word in (words.get("mode_skill", ""), line["tag"]) if word)
                    lines.append(line)
            if words.get("kill_prize"):
                lines.append(_codex_line(text=words["kill_prize"]))
        elif where == "turn":
            if words.get("turn_intro"):
                lines.append(_codex_line(text=words["turn_intro"]))
            lines += [_codex_line(theme.word("phases", phase.value), data.get("phase_notes", {}).get(phase.value, ""))
                      for phase in GamePhase]
        elif where == "route":
            for index, (mode_id, why) in enumerate(words.get("route", ()), start=1):
                lines.append(_codex_line(f"{index}. {theme.word('modes', mode_id)}", why))
        elif where == "heroes":
            if words.get("heroes_intro"):
                lines.append(_codex_line(text=words["heroes_intro"]))
            recommended = words.get("recommended", {})
            for pool_id in mode_data.PAGE_POOLS + tuple(pool for pool in recommended if pool not in mode_data.PAGE_POOLS):
                heroes = recommended.get(pool_id, ())
                pool = data.get("pools", {}).get(pool_id, {})
                lines.append(_codex_line(pool.get("name", pool_id), pool.get("note", "")))
                for hero_id, why in heroes:
                    group = pack_data.PACK_OF_HERO.get(hero_id, pool_id)
                    pack = data.get("packs", {}).get(group, {})
                    name = theme.data["heroes"][hero_id]["name"] + (f"（{pack['name']}）" if pack.get("name") else "")
                    lines.append(_codex_line(name, why, to={"tab": "heroes", "group": group, "entry": hero_id}))
        entries.append(_codex_entry(where, section.get("name", where), lines))
    return entries


def seat_marks(seat: Mapping[str, Any], theme: Theme) -> list[dict]:
    """The ``chips`` of a seat: what stands on its plate beside its hero, one chip for each thing the skills of the
    wild kingdom left on it, in this order -- its card turned over (``turned``), a card of its areas marked 切裂 (``cut``), each of its
    states (沙隐, 专爱, ...: ``state``), each of its piles (泥, 气, ...: ``pile``) and each environment set over it (撒菱,
    黑雾, ...: ``environment``, the pack 万象天境).  A chip has the ``id`` of what
    it stands for, its ``kind``, the short ``name`` it is drawn with (a pile's: its word and, from two cards on, how
    many it holds -- those the seat may not see included) and what the mouse resting on it says (``tip``: a pile's
    cards, as a page writes them, or how many lie there face down).  The words are the theme's."""
    words = theme.data.get("marks", {})
    marks = []
    if seat["turned"]:
        marks.append({"id": "turned", "kind": "turned", "name": words.get("turned", ""),
                      "tip": words.get("turned_tip", "")})
    if seat["cut"] is not None:
        marks.append({"id": "cut", "kind": "cut", "name": words.get("cut", ""),
                      "tip": words.get("cut_tip", "").format(card=card_named(seat["cut"]))})
    for state in seat["states"]:
        marks.append({"id": f"state:{state['id']}", "kind": "state", "name": state["name"], "tip": state["name"]})
    for pile in seat["piles"]:
        count = len(pile["cards"]) + pile["hidden"]
        shown = [card_named(card) for card in pile["cards"]]
        tip = "、".join(shown) if shown else ""
        if pile["hidden"]:
            hidden = words.get("hidden", "").format(count=pile["hidden"])
            tip = f"{tip}；{hidden}" if tip else hidden
        marks.append({"id": f"pile:{pile['id']}", "kind": "pile",
                      "name": pile["name"] + (str(count) if count > 1 else ""), "tip": tip or pile["name"]})
    for environment in seat.get("environment", ()):
        marks.append({"id": f"environment:{environment['slot']}", "kind": "environment", "name": environment["name"],
                      "tip": environment["tip"]})
    return marks


FIELD_SLOTS = ("weather", "terrain")
"""The slots of the zone that stands over the whole table (the pack 万象天境), in the order a page shows them: the weather
and the terrain (``engine.environment.GLOBAL``, which ``tests/test_environment_model.py`` holds these to)."""


def slot_word(subtype: str, theme: Theme) -> str:
    """What a slot of the environments of ``subtype`` is called (天气, 场地, 钉子, 光环): the small word of a card of that
    subtype (``tag`` of the theme)."""
    return next((theme.data["cards"].get(kind.kind_id, {}).get("tag") for kind in card_data.CARD_KIND_BY_ID.values()
                 if kind.subtype == subtype), subtype)


def environment_view(environment, names: Mapping[str, str], theme: Theme) -> dict:
    """An environment that stands (the pack 万象天境): which slot (``slot``: its subtype, ``slot_name`` its word), its name
    and what it does, its card where it is one (a skill may set one without a card), who set it, whom it stands over
    (None: the whole table), how many normal turns of its anchor are left before it is gone, and ``tip``: the sentence a
    page says of it at length -- what the mouse resting on a chip or a tile of it says."""
    slot, kind_id, card_id, setter_id, target_id, remaining = environment
    if kind_id in environment_module.VIRTUAL_WEATHERS:      # the weathers of the pack L00 (日照/降雨) set by a skill
        subtype, name, word = "weather", environment_module.VIRTUAL_WEATHERS[kind_id], {}
    else:
        kind = card_data.CARD_KIND_BY_ID[kind_id]
        subtype, name, word = kind.subtype, kind.name, theme.data["cards"].get(kind_id, {})
    view = {"id": slot, "slot": subtype, "slot_name": slot_word(subtype, theme), "kind": kind_id,
            "name": word.get("name") or name, "card": card_view(card_id, theme), "text": word.get("text", ""),
            "setter": setter_id, "setter_name": names.get(setter_id) or "", "target": target_id, "turns": remaining}
    view["tip"] = (f"{view['name']}（{view['setter_name']}放置，剩余{remaining}个回合）：{view['text']}" if view["setter_name"]
                   else f"{view['name']}（剩余{remaining}个回合）：{view['text']}")
    return view


def field_view(view: Mapping[str, Any], names: Mapping[str, str], theme: Theme) -> list[dict]:
    """The zone that stands over the whole table while the environment pack is on (``table["field"]`` of the model): a tile
    for each of its slots (``FIELD_SLOTS``: the weather, then the terrain) -- what stands in it (``environment_view``) or,
    where nothing does, the slot alone (``kind`` None, ``name`` None): a page writes the name and how many turns are left,
    or the word of the slot dim.  The weather and the terrain are the environments whose target is None."""
    standing = {item[0]: item for item in view.get("environment", ()) if item[4] is None}
    tiles = []
    for subtype in FIELD_SLOTS:
        item = standing.get(subtype)
        tiles.append(environment_view(item, names, theme) if item is not None else {
            "id": subtype, "slot": subtype, "slot_name": slot_word(subtype, theme), "kind": None, "name": None,
            "card": None, "text": "", "setter": None, "setter_name": None, "target": None, "turns": 0, "tip": ""})
    return tiles


def card_named(card: Mapping[str, Any]) -> str:
    """A card as it is named in a sentence a page writes: its name and, in brackets, the sign of its suit and its rank
    (``【杀】（♠7）``)."""
    return f"【{card['name']}】" + (f"（{suit_sign(card.get('suit'))}{card.get('rank') or ''}）" if card.get("suit") else "")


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


STAGE_CARDS = 2
"""At most two cards on the stage (2026-12-19, the user's word: 每次只要显示最多两张): the card the exchange began
with stands on the LEFT, the card that answered it or took effect by it on the RIGHT -- several answers cover one
another (决斗拼杀一直覆盖上一张).  The kinds and the pair are ``stage_cards``."""

ORIGIN_KINDS = frozenset({"play", "equip", "judgement"})
"""A use of its own: its cards stand on the left of the stage and the right slot is cleared."""
ANSWER_KINDS = frozenset({"response", "negate", "judgement_replace", "rescue", "effect"})
"""What answers the action before it or takes effect by it (闪, 无懈可击, the card 过河拆桥 acted on): its cards
stand on the right, covering the answer before them, the origin kept."""
KEEP_KINDS = frozenset({"result", "damage", "retarget"})
"""The outcome of an exchange: what stands stays, the pair of the action before it."""


def stage_cards(events: list[dict], cue: dict) -> list[str]:
    """The ids of what the stage shows at the ``cue`` (a present event of ``events``, normally the last one): the pair
    of the exchange, never more than ``STAGE_CARDS``.  The kinds of a use begin an exchange; the kinds of an answer
    cover the right slot, the origin kept; the kinds of an outcome keep the pair of the action before.  The draw keeps
    what stood before it (the drawn cards are private); the discard shows its own cards' last two -- the pages fly what
    the stage carries, so the first ones of a big discard go to the pile unseen (2026-12-19, the cap of the stage); the
    harvest shows the trick and the cards it revealed, the trick first.  Every walk back keeps under the cue's ``seq``:
    the events tell the game from the beginning, not to the cue."""
    kind = cue["event"]
    if kind in ORIGIN_KINDS:
        return list(cue["cards"])[:STAGE_CARDS]
    if kind in ANSWER_KINDS:
        answer = list(cue["cards"])[:STAGE_CARDS]
        origin = _origin_cards(events, cue)
        if len(answer) >= STAGE_CARDS:
            return answer
        return origin[:STAGE_CARDS - len(answer)] + answer
    if kind == "harvest":
        origin = _origin_cards(events, cue)
        if len(origin) >= STAGE_CARDS:
            return origin[:STAGE_CARDS]
        return origin + list(cue["cards"])[:STAGE_CARDS - len(origin)]
    if kind in KEEP_KINDS or kind == "draw":
        before = next((event for event in reversed(events)
                       if event["kind"] == "present" and event["seq"] < cue["seq"]), None)
        return stage_cards(events, before) if before is not None else []
    if kind == "discard":
        return list(cue["cards"])[-STAGE_CARDS:]
    return list(cue["cards"])[:STAGE_CARDS]


def _origin_cards(events: list[dict], cue: dict) -> list[str]:
    """The cards of the use the exchange began with: the nearest present of an origin kind before the ``cue``."""
    for event in reversed(events):
        if event["kind"] == "present" and event["seq"] < cue["seq"] and event["event"] in ORIGIN_KINDS:
            return list(event["cards"])
    return []


def game_view(table: Table, theme: Theme, *, seat: str = HUMAN, after: int = 0,
              marks: RoleMarks | None = None) -> dict:
    """The model of the game as ``seat`` sees it now.

    ``after`` is the ``seq`` of the model given before: ``log`` and ``sounds`` hold what was told since, and
    ``seq`` is to be given next time.  A page that shows one model alone gives 0 and reads the whole log.
    ``stage`` is the last action that was shown; its ``text`` is a line the rules said at times, and comes as a page
    writes the suit of a card -- its sign, never its word (``in_signs``).  While the pick of heroes waits there is
    no game yet, and the model is a draft's (``draft_model``).

    ``marks`` (2026-12-29): how the page marks the hidden identities of an identity game (``RoleMarks``).  Given, the
    model says ``marks`` -- the way, the roles a player may mark with, and what the settings of a game show of it (``title``,
    ``ways``, ``none``: ``marks_view``) -- and of every seat ``markable``, ``mark``
    and, by the automatic way, ``beliefs`` (``marks_view``); not given -- a sample, a test, a page that marks nothing
    --, the model is what it was before that day.
    """
    view = table.view(seat)
    if view.get("draft") is not None:
        return draft_model(table, view, theme, seat, after)
    mode = mode_data.MODE_BY_ID[view["mode"]]
    identities = bool(mode.identity_counts)
    # how the page marks the hidden identities (``marks_view``): said in an identity game alone, and where a page marks
    marks_of = marks_view(table, theme, seat, view["seats"], marks) if identities and marks is not None else None
    # a mode whose identities lie public (斗地主) words them on the plates as the identity games word theirs
    public_roles = identities or mode.public_identity
    players = view["seats"]
    my_index = next(player["index"] for player in players if player["id"] == seat)
    names = {player["id"]: theme.data["heroes"].get(player["hero"], {}).get("name", player["hero"]) for player in players}

    seats = []
    for player in players:
        hero = dict(hero_view(player["hero"], theme))
        # the skills the seat has now (not only its hero's own: the ones it gained, without those it lost), each
        # saying whether it was gained and whether it is spent (a limited or an awaken skill that happened)
        gained, used = set(player.get("gained", ())), set(player.get("used", ()))
        hero["skills"] = [skill_standing(skill_view(skill_id, theme), theme, skill_id in gained, skill_id in used)
                          for skill_id in player.get("skills", ())]
        role = player["identity"]
        # a role is shown when the mode has roles and the seat's is known; the side of a seat that is not mine
        # is shown in the modes without roles (my own side needs no word: the plate says 你)
        role_word = (theme.data["roles"].get(role) if public_roles else None) or (
            None if player["id"] == seat else theme.data["sides"].get(role))
        equips = [card_view(card_id, theme) for card_id in player["equips"]]
        equips.sort(key=lambda card: EQUIP_SLOTS.index(card["subtype"]) if card["subtype"] in EQUIP_SLOTS else len(EQUIP_SLOTS))
        # the environments set over the seat (the pack 万象天境: its hazard, then its aura), said only where any stands
        local = [environment_view(item, names, theme) for item in view.get("environment", ()) if item[4] == player["id"]]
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
            # the armour beside the vigour (the draft's 护甲): said only while the player holds any, so the model
            # of every game of today's tables stays what it was
            **({"armour": player["armour"]} if player.get("armour") else {}),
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
            # what the skills of the wild kingdom leave on the seat: the piles over its card (泥, 气, ...; ``hidden``:
            # how many of their cards this seat may not see), what is true of it that a page shows beside them
            # (沙隐, 专爱, ...), whether its card lies face down, and the card marked 切裂 where it can be seen;
            # ``marks`` is the engine's own (the public marks of its cards), as before
            "piles": [{"id": pile_id, "name": theme.data.get("piles", {}).get(pile_id, pile_id),
                       "cards": [card for card_id in card_ids if (card := card_view(card_id, theme)) is not None],
                       "hidden": hidden} for pile_id, card_ids, hidden in player.get("piles", ()) if card_ids or hidden],
            "states": [{"id": state_id, "name": theme.data.get("states", {}).get(state_id, state_id)}
                       for state_id in player.get("states", ())],
            "turned": bool(player.get("turned")),
            "cut": card_view(player["cut"], theme) if player.get("cut") else None,
            # the arena (擂台): the heroes that wait to mount MY seat, in the order they mount -- the model of my
            # seat alone carries it (``Table.view`` says the viewer's bench, and no other seat's ever)
            **({"bench": [hero_view(hero_id, theme) for hero_id in view["bench"]]}
               if player["id"] == seat and view.get("bench") else {}),
            **({"environment": local} if local else {}),
        })
        seats[-1]["chips"] = seat_marks(seats[-1], theme)
        if marks_of is not None:
            seats[-1].update(marks_of["by_seat"][player["id"]])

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
    events = table.events(seat)
    cue = next((event for event in reversed(events) if event["kind"] == "present"), None)
    stage = {"kind": None, "text": "", "actor": None, "cards": [], "targets": [], "damage": False, "name": None, "line": ""}
    if cue is not None and cue.get("event") is not None:
        # what the rules said last before the action was shown -- a line of the log, since the action before it --: for a
        # damage the sentence of it (the cue's own word says only how much was lost, ``-1``), which a page writes on the
        # card of the seat that lost (the user's UI review of 2026-12-11).  Nothing was said of some actions: empty then
        said, reached = "", False
        for event in reversed(events):
            if event is cue:
                reached = True
            elif reached and event["kind"] == "log":
                said = event["text"]
                break
            elif reached and event["kind"] == "present":
                break
        # the stage carries at most the exchange (``stage_cards``, 2026-12-19, the user's word: 每次最多两张 -- the card
        # used on the left, the one that answered it or took effect by it on the right, covering the one before); the
        # draw shows none of its own (the drawn ones are private) and keeps what stood -- as a page keeps them across a
        # stop that shows nothing (2026-12-18, the user's word)
        shown_cards = stage_cards(events, cue)
        stage = {
            "kind": cue["event"],
            # a line of the log at times (what a skill or a card ended by saying: 亮出牌堆顶1张牌：【桃】（hearts:8）): as a page
            # writes a suit, its sign and never its word, as everywhere else (2026-12-11, the user saw the word here)
            "text": in_signs(cue.get("label") or ""),
            "actor": cue.get("actor"),
            "cards": [card for card_id in shown_cards if (card := card_view(card_id, theme)) is not None],
            "targets": list(cue.get("targets") or []),
            "damage": cue["event"] == "damage",
            "name": cue.get("name"),
            "line": in_signs(said),
            # the seats the action is about, beside its targets: the seat a 无懈可击's battle is about, and the two
            # seats of a 决斗 being resolved -- what a page that came in the middle of it cannot know but from this
            # (PENDING 159, 176)
            "about": list(cue.get("about") or []),
        }
        if stage["damage"]:
            # what a page writes for a moment on the card of a seat that lost needs no name of its own -- the card is
            # its own (2026-12-13, the user's seventh list): the sentence of a damage begins with the name of the seat
            # it is about, so each target's card is told the sentence without it (a page writes the whole sentence
            # beside the action: ``stage["line"]`` stands)
            stage["lines"] = {seat_id: in_signs(said[len(name):]) if said.startswith(name) else stage["line"]
                              for seat_id in stage["targets"] for name in (names.get(seat_id, ""),)}

    asked = None
    if request is not None:
        asked = {
            "id": request["id"],
            "kind": request["kind"],
            "seat": request["seat"],
            "prompt": request["prompt"],
            # the words of a prompt (what it asks about a card at times: 获得了【杀】（clubs:4）；可以立即使用之) as a page writes
            # a suit -- its sign, never its word
            "title": in_signs(request["title"]),
            "message": in_signs(request["message"]),
            "min": request["min"],
            "max": request["max"],
            "ms": request["ms"],
            # what the rules say with the request (the seat a prompt is about, what 观星 looked at): the tray reads it;
            # the places of a 段 say what they ask in it, and come as a page writes a suit (``asked_context``)
            "context": asked_context(request["context"]),
            # ``words``: the label as a page writes it where it cannot draw a sign in colour (a suit as its sign);
            # ``tip``: what an option says at length where its label is a keyword (a button named 背水), where it has one
            "options": [dict(option, card=card_view(option["card"], theme), words=in_signs(option["label"]),
                             **({"tip": in_signs(option["tip"])} if option.get("tip") else {}))
                        for option in request["options"]],
            # everything the rules showed whole, as cards -- what 观星 looked at, what 五谷丰登 revealed --: the tray shows
            # the whole of it (``tray_of``)
            "pool": [card for card_id in request["context"].get("pool", ()) if (card := card_view(card_id, theme)) is not None],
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
                "most": action.get("most", 1),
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
        **({"marks": {"mode": marks_of["mode"], "roles": [role_view(role, theme) for role in marks_of["roles"]],
                      "title": marks_of["title"], "none": marks_of["none"], "ways": marks_of["ways"]}}
           if marks_of is not None else {}),
        "art": art_view(theme),                 # what lies under the page, the back of a card, the keys' frames, the font
        "turn": view["turn"],
        "phase": view["phase"],
        "phase_name": theme.word("phases", view["phase"], view["phase"]),
        # the phases of a turn in their order, for a page's indicator (the theme's group is in the engine's order)
        "phases": [{"id": phase_id, "name": name} for phase_id, name in theme.data["phases"].items()],
        "current": view["current"],
        "current_name": names.get(view["current"], view["current"]),
        "seats": seats,
        "hand": hand,
        "table": {
            "deck": view["deck"],
            "discard_count": len(view["discard"]),
            "discard_top": card_view(view["discard"][-1], theme) if view["discard"] else None,
            # the zone that stands over the whole table (the pack 万象天境): a tile for the weather and one for the
            # terrain, filled or not; said only while a pack of cards is on -- the environment pack --, so the model of
            # every game without it is what it was
            **({"field": field_view(view, names, theme)} if view.get("card_packs") or view.get("environment") else {}),
        },
        "stage": stage,
        "request": asked,
        # ``parts`` is ``text`` in pieces a page can draw: where the rules wrote a suit in words, a page draws its sign
        "log": [_log_line(event, theme) for event in told if event["kind"] == "log"],
        "sounds": [event["name"] for event in told if event["kind"] == "sound"],
        "result": result_view(view["result"], theme) if view["result"] is not None else None,
        "seq": view["seq"],
    }


DRAFT_TITLE = "选择武将"
"""The title of the request the pick of heroes waits with (``engine/draft.py``), where a table of before that day
said none."""
DRAFT_WORDS = ("选择武将", "主公", "队友", "你", "号位", "传说", "已选", "先选", "候选")
"""The fixed words of the draft's screen (the sentences it shows come from the rules' request); the font of the
theme has to have their letters (``display_words``)."""
ARENA_WORDS = ("擂台选将", "暗牌", "明牌", "内奸", "对方", "你", "安排上阵", "顺序", "上场", "替补",
               "被击败", "替其上场", "取走了一张", "选了", "拿到了", "请双方各自定下上擂台的顺序",
               "请从", "张", "名", "已被选")
"""The fixed words of the arena's draft screen and of the lines it and the battle say; the font of the theme has
to have their letters (``display_words``)."""


def _arena_draft_asked(request: Mapping[str, Any] | None) -> dict | None:
    """The request of the arena's draft, as a page answers it -- the same shape any ask carries."""
    if request is None:
        return None
    return {
        "id": request["id"], "kind": request["kind"], "seat": request["seat"], "prompt": request["prompt"],
        "title": in_signs(request["title"]), "message": in_signs(request["message"]),
        "min": request["min"], "max": request["max"], "ms": 0, "context": {},
        "options": [dict(option, card=None, words=in_signs(option["label"])) for option in request["options"]],
        "actions": [], "pool": [],
    }


def arena_draft_model(table: Table, view: Mapping[str, Any], draft: Mapping[str, Any], theme: Theme,
                      seat: str, after: int) -> dict:
    """The model of the arena's draft (``engine/draft.py`` ``ArenaDraft``): the ten cards as the seat shown knows
    them -- a dark card by its back unless it is that seat's own --, the picks said so far, and, once the cards
    have run out, the order its heroes mount in."""
    told = table.events(seat, after)
    my_cards = set(draft["my_cards"])
    words = {seat_id: ("你" if seat_id == seat else "对方") for seat_id in (draft["first"], draft["lord"])}
    # what answering with takes each card: its hero where it lies face up, the place it holds among the dark
    # ones still there (hidden:0 the first of them) where it lies dark and no one has taken it
    dark_left = [index for index, card in enumerate(draft["cards"])
                 if not card["faceup"] and card["taken_by"] is None]
    dark_place = {index: f"hidden:{place}" for place, index in enumerate(dark_left)}
    cards = []
    chips = []
    for index, card in enumerate(draft["cards"]):
        hero_id = card["hero"]
        taken = card["taken_by"] is not None
        entry = dict(card,
                     hero=hero_view(hero_id, theme) if hero_id else None,
                     mine=hero_id in my_cards,
                     taken_word=words.get(card["taken_by"]) if taken else None,
                     pick_id=(card["hero"] if card["faceup"] and not taken else dark_place.get(index)))
        cards.append(entry)
        if taken:
            chips.append({"word": words[card["taken_by"]],
                          "dark": not card["faceup"],
                          "hero": hero_view(hero_id, theme) if card["faceup"] and hero_id else None})
    model = {
        "view": VIEW_VERSION,
        "draft": {
            "kind": "arena",
            "title": in_signs((view.get("request") or {}).get("title") or DRAFT_TITLE),
            "message": in_signs((view.get("request") or {}).get("message") or ""),
            "phase": draft["phase"],
            "first": draft["first"],
            "lord": draft["lord"],
            "role_word": "内奸" if draft["first"] == seat else "主公",
            "cards": cards,
            "taken_chips": chips,
            "my_cards": [hero_view(hero_id, theme) for hero_id in draft["my_cards"]],
            "turn": draft["turn"],
            "turn_word": words.get(draft["turn"]) if draft.get("turn") else None,
            "order": ({key: [hero_view(hero_id, theme) for hero_id in ids]
                       for key, ids in draft["order"].items()} if draft.get("order") else None),
        },
        "me": seat,
        "mode": view["mode"],
        "mode_name": theme.word("modes", view["mode"], view["mode"]),
        "difficulty": table.setup.difficulty,
        "difficulty_name": theme.word("difficulties", table.setup.difficulty, table.setup.difficulty),
        "seed": table.setup.seed,
        "art": art_view(theme),
        "request": _arena_draft_asked(view.get("request")),
        "log": [_log_line(event, theme) for event in told if event["kind"] == "log"],
        "sounds": [event["name"] for event in told if event["kind"] == "sound"],
        "result": None,
        "seq": view["seq"],
    }
    return model


def draft_model(table: Table, view: Mapping[str, Any], theme: Theme, seat: str, after: int) -> dict:
    """The model of a game that is still its pick of heroes (``engine/draft.py``): the candidates of the seat
    shown as the heroes they are, the picks already made, and the request that waits for the one answer.

    A candidate carries the whole ``hero_view`` -- its portrait and its skills -- for the page to show; the request
    is the page's way to answer (its ``options`` name the same heroes by id).  ``taken`` is the picks the rules
    have revealed, each with the seat as a line of the log names it (你, the lord, its place).  The arena's draft
    (``ArenaDraft``) says ``kind`` ``arena`` and shows the ten cards instead -- a dark one by its back, its hero
    None unless the seat shown holds it -- and, once the cards have run out, the order the person's heroes mount
    in."""
    draft = view["draft"]
    if draft.get("kind") == "arena":
        return arena_draft_model(table, view, draft, theme, seat, after)
    request = view["request"]
    asked = None
    if request is not None:
        asked = {
            "id": request["id"], "kind": request["kind"], "seat": request["seat"], "prompt": request["prompt"],
            "title": in_signs(request["title"]), "message": in_signs(request["message"]),
            "min": request["min"], "max": request["max"], "ms": 0, "context": {},
            "options": [dict(option, card=None, words=in_signs(option["label"])) for option in request["options"]],
            "actions": [], "pool": [],
        }
    told = table.events(seat, after)
    return {
        "view": VIEW_VERSION,
        "draft": {
            "title": in_signs((request or {}).get("title") or DRAFT_TITLE),
            "message": in_signs((request or {}).get("message") or ""),
            # the heroes the seat shown may still choose one of, and those of its list another seat's pick took
            "candidates": [hero_view(hero_id, theme) for hero_id in draft["candidates"]],
            "unavailable": [hero_view(hero_id, theme) for hero_id in draft["unavailable"]],
            "taken": [{"seat": picked_seat, "word": seat_word, "hero": hero_view(hero_id, theme)}
                      for picked_seat, hero_id in draft["taken"]
                      for seat_word in (draft.get("seat_words", {}).get(picked_seat, picked_seat),)],
            "lord": draft["lord"],
            "lord_extra": draft["lord_extra"],
            "teammate": draft["teammate"],
        },
        "me": seat,
        "mode": view["mode"],
        "mode_name": theme.word("modes", view["mode"], view["mode"]),
        "difficulty": table.setup.difficulty,
        "difficulty_name": theme.word("difficulties", table.setup.difficulty, table.setup.difficulty),
        "seed": table.setup.seed,
        "art": art_view(theme),
        "request": asked,
        "log": [_log_line(event, theme) for event in told if event["kind"] == "log"],
        "sounds": [event["name"] for event in told if event["kind"] == "sound"],
        "result": None,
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
# the hint a page writes by the keys (the review of 2026-12-11: a short line that says what to do next, by the state
# of the game, and a second one with what is chosen; ``context`` stays the whole sentence, for the tool tip)
HINT_PLAY = "请选择要使用的手牌或技能"
HINT_SKILL_SEATS = "请选择【{}】的目标"
HINT_CARD_SEATS = "请选择{}的目标"       # the cards of the hand come in their brackets
HINT_READY = "已选{}{}"
HINT_MORE_CARDS = "已选{}：再点一张手牌和它一起用"
HINT_USE = "点「使用」"
HINT_OR_SEAT = "，或先点一个角色"
HINT_CHANGE_SEAT = "，或换一名角色"
HINT_CHANGE_CARD = "，或换一张牌"
HINT_CHANGE_ITEM = "，或换一项"
HINT_ANOTHER_SEAT = "再点一名角色"
HINT_CLICK_SEATS = "点{}"
HINT_ONE_MORE_SEAT = "，或再点一名角色"
HINT_ONE_MORE_CARD = "，或再点一张牌"
HINT_WAITING = "{}的{}"
CHANGE_OF_SORT = {"seats": HINT_CHANGE_SEAT, "cards": HINT_CHANGE_CARD, "one": HINT_CHANGE_ITEM}
"""What a place that takes one says of taking another instead, by what it chooses (a 段's seats, cards, or one of
several things)."""
MORE_OF_SORT = {"seats": HINT_ONE_MORE_SEAT, "cards": HINT_ONE_MORE_CARD, "one": ""}
"""What a place that takes several says of taking one more, by what it chooses (a place of one-of-several takes
one)."""
BATTLE_KINDS = ("use", "response", "damage", "heal", "equip", "skill", "result")
"""The kinds of lines of the log a page shows at its level of the battle (``log_kind``): cards played, damage,
healing, equipment, skills and the end of the game."""
DEFAULT_LOG_KINDS = {
    "turn": ("的回合开始。", "的回合结束。"),
    "result": ("对局结束",),
    "damage": ("伤害", "濒死", "阵亡", "体力降至"),
    "heal": ("回复",),
    "skill": ("发动",),
    "use": ("使用【",),
    "response": ("打出",),
    "equip": ("装备【",),
    "judgement": ("判定",),
    "draw": ("摸",),
    "discard": ("弃置",),
    "gain": ("获得", "取得"),
    "target": ("已锁定",),
    "chain": ("响应链",),
}
"""What the words of the standard theme's lines of the log say of their kind, the first kind that fits winning; the
theme carries them (``log_kinds``), that a theme in another language carries its own."""


LOG_ICONS = {"use": "\u2192", "response": "\u25c7", "damage": "\u25bc", "heal": "\u25b2", "equip": "\u25c6", "skill": "\u2605",
             "judgement": "\u25a1", "draw": "\u25b3", "discard": "\u25bd", "gain": "\u203b", "result": "\u25a0"}
LOG_MARK = "\u00b7"
"""What stands before a line of the log on a page, by its kind: a small sign that tells at a glance what the line is
about, beside its colour (the user's UI review of 2026-12-11: icons in the log).  A line of a kind that has no sign, or of
no kind, has ``LOG_MARK``.  Both pages write them (``ui/panels.py``, ``shark.js`` ``logBlocks``)."""


def log_kind(text: str, theme: "Theme | None" = None) -> tuple[str, int]:
    """The kind of a line of the log and the level a page shows it at (0 the battle, 1 everything), told by its words:
    the rules write their lines as sentences and say nowhere what they are about.  ``other`` when no kind fits."""
    kinds = (theme.data.get("log_kinds", {}) if theme is not None else None) or DEFAULT_LOG_KINDS
    for kind, words in kinds.items():
        if any(word in text for word in words):
            return kind, 0 if kind in BATTLE_KINDS else 1
    return "other", 1


def _log_line(event: Mapping[str, Any], theme: "Theme") -> dict:
    """One line of the log as a page gets it: what the rules said (in pieces a page can draw: ``log_parts``), whether
    only I was told, its kind and level (``log_kind``), and whose turn it opened when it is the line that opens one."""
    text = event["text"]
    kind, level = log_kind(text, theme)
    # the first word of the kind ``turn`` in the theme is the one that opens a turn: what stands before it is whose
    opening = ((theme.data.get("log_kinds", {}) or DEFAULT_LOG_KINDS).get("turn") or (None,))[0]
    owner = text[:-len(opening)] if opening and text.endswith(opening) else None
    return dict({key: event[key] for key in ("seq", "turn", "text", "private")},
                parts=log_parts(text, event.get("cards") or (), theme), kind=kind, level=level, owner=owner)


SEVERAL = "（可以多选：选好以后点「{}」）"
EXACTLY = ("（要选{0}张，选好以后点「{1}」）", "（要选{0}名角色，选好以后点「{1}」）", "（要选{0}项，选好以后点「{1}」）")
"""What is said of how many a prompt takes: SEVERAL where it takes more than one, and EXACTLY -- cards, seats or things --
where it takes exactly as many as its least AND may be declined (a cost of exactly two, 2026-12-20: 冰魄, 突袭): the key
that confirms stays dark for fewer, and the way out is 取消."""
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


def how_many(request: Mapping[str, Any], word: str) -> str:
    """The note at the end of what a prompt says about how it is answered (SEVERAL, EXACTLY); nothing for one answer."""
    if request["max"] <= 1:
        return ""
    if request["min"] == request["max"] and decline_of(request) is not None:
        answers = [option for option in request["options"] if option["category"] != "pass"]
        if answers and all(option["card"] for option in answers):
            return EXACTLY[0].format(request["min"], word)
        if answers and all(option.get("seat") for option in answers):
            return EXACTLY[1].format(request["min"], word)
        return EXACTLY[2].format(request["min"], word)
    return SEVERAL.format(word)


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
    if categories & set(PLAYED) or categories <= {"pass", "use"}:
        return "使用"
    return "确定"


SUIT_SIGNS = {"spades": "♠", "hearts": "♥", "clubs": "♣", "diamonds": "♦"}
"""How a page writes the suit of a card in a sentence: its sign, never its word (the shapes on a card's face are the
page's own)."""


def suit_sign(suit: str | None) -> str:
    """The sign of ``suit``; empty for none."""
    return SUIT_SIGNS.get(suit or "", "")


def card_point(card: Mapping[str, Any] | None) -> str:
    """A card's suit and rank as a page writes them in a sentence: ``♠7``; empty where the card has neither."""
    if not card:
        return ""
    return suit_sign(card.get("suit")) + str(card.get("rank") or "")


def card_tip(card: Mapping[str, Any] | None) -> str:
    """What a card says when the mouse rests on it: its name, then its suit and rank (``杀　♠7``)."""
    if card is None:
        return ""
    head = f"{card['name']}　{card_point(card)}".rstrip("　")
    return head + (f"\n{card['text']}" if card.get("text") else "")


NOTED = re.compile(r"[（(]\s*(?P<first>spades|hearts|clubs|diamonds)(?:\s*[:：]\s*(?P<rank>\d{1,2}|[JQKA]))?\s*[）)]"
                   r"|(?P<second>spades|hearts|clubs|diamonds)\s*[:：]\s*(?P<rank2>\d{1,2}|[JQKA])")
"""How the rules write a card's suit and rank in a line of the log: in brackets after the card (``【杀】（clubs:4）``,
``（diamonds）`` with the rank left out), or as a label made of the name and the two (``杀 clubs:3``)."""


NAMED = re.compile(r"【[^【】]+】")
"""A card named in a line of the log: the rules write a card's name in lenticular brackets."""


def in_signs(text: str) -> str:
    """``text`` with the suit and rank of a card as a page writes them where it cannot draw a sign in its colour:
    ``闪（♥K）``, ``闪电 ♠A``.  ``log_parts`` says where they were written in words."""
    return "".join(part if isinstance(part, str) else suit_sign(part["suit"]) + part["rank"] for part in log_parts(text))


def asked_context(context: Mapping[str, Any]) -> dict[str, Any]:
    """What the rules said with a request, as a page writes a suit -- its sign, never its word (the user's word,
    2026-12-11), where the words are shown: the places of a 段 say on their own what they ask (``message``, and ``says`` on
    each way), in the engine's way of naming a card at times -- 恶作 as 借刀杀人 says 将【桃】（hearts:4）当【借刀杀人】用于…
    --, and a page reads them straight into its lines (``segment_says``; the tray's message).  The prompt's own words
    and its options' come through ``in_signs`` where they are read (above); until 2026-12-22 the 段's did not, and the
    page that had said （♥4） said the word (seen in a real game).  Everything else in the context is the rules' own."""
    told = context.get("segment")
    if not told:
        return dict(context)
    return dict(context, segment=[
        dict(place, message=in_signs(place["message"]),
             **({"says": {way: in_signs(said) for way, said in place["says"].items()}} if place.get("says") else {}))
        for place in told])


def log_parts(text: str, cards=(), theme: "Theme | None" = None) -> list:
    """A line of the log in pieces a page can draw: strings as they are, and between them the suit and rank of a card
    as ``{"suit": "clubs", "rank": "4"}`` wherever the rules wrote them in words -- the page draws the sign of the suit
    in its colour and the rank after it, and no page writes the word of a suit (the user asked for signs,
    2026-12-11).  The brackets the rules put them in stay.  A line without such a note is one string.

    ``cards`` are the cards the line names in brackets, in that order (``EventLog.cards``): after each name that is
    not already followed by such a note the suit and rank of its card comes, in brackets of the line's own --
    ``张飞使用【杀】（`` ``♠7`` ``）。``.  Needs the ``theme`` to read a card; without it, or without cards, only the
    notes the rules wrote are cut out."""
    parts, start = [], 0
    for found in NOTED.finditer(text):
        cut, resume = found.start(), found.end()
        if found.group("first"):                 # in brackets: they stay; what is between them becomes the sign and the rank
            cut, resume = cut + 1, resume - 1
        if text[start:cut]:
            parts.append(text[start:cut])
        parts.append({"suit": found.group("first") or found.group("second"), "rank": found.group("rank") or found.group("rank2") or ""})
        start = resume
    if start < len(text):
        parts.append(text[start:])
    parts = parts or [""]
    if cards and theme is not None:
        left = iter(cards)
        made = []
        for index, part in enumerate(parts):
            if isinstance(part, str):
                # a name at the end of this stretch that the rules wrote a note after already has its suit and rank
                made.extend(_named(part, isinstance(parts[index + 1], dict) if index + 1 < len(parts) else False, left, theme))
            else:
                made.append(part)
        parts = made
    return parts


def _named(piece: str, noted_after: bool, cards, theme: "Theme") -> list:
    """``piece`` with the suit and rank of its card after each card it names, taken from ``cards`` in turn."""
    made, start = [], 0
    for found in NAMED.finditer(piece):
        if noted_after and piece[found.end():].strip() in ("", "（", "("):
            continue                                   # the rules opened a bracket of their own for it
        card_id = next(cards, None)
        card = card_view(card_id, theme) if card_id is not None else None
        if card is None or not card.get("suit"):
            continue
        made.append(piece[start:found.end()])
        made.append("（")
        made.append({"suit": card["suit"], "rank": str(card.get("rank") or "")})
        made.append("）")
        start = found.end()
    made.append(piece[start:])
    return made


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
    spent = bool(skill.get("spent"))
    entry = {"id": skill["id"], "name": skill["name"], "text": skill["text"], "lord": skill["lord"],
             "locked": skill["locked"], "kind": "tag", "on": False, "active": False, "option": None, "hint": "", "tip": "",
             # ``tag``: the word written beside the name (锁定技, 已用, 限定技, 觉醒技, 获得; ``skill_standing``);
             # ``spent``: a limited skill that was used or an awaken one that happened -- a tag, never a button again;
             # ``sk_kind``: what the data says the skill is (common, locked, limited, awaken, mission) -- a page tells
             # the kind by the colour of the border now (2026-12-18, the user's word), not by a word on the button
             "tag": skill.get("tag", ""), "spent": spent,
             "sk_kind": skill.get("kind", "common"), "gained": bool(skill.get("gained"))}
    lord = model["identities"] and mine["role"] == "lord"
    if not skill["locked"] and not spent and not (skill["lord"] and not lord):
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
                "text": card["text"] if card else first["skill_text"], "lord": False, "locked": False, "kind": "common"}))
    return entries


PLAIN_KIND_OF = {"kill": "sha", "tao": "tao", "jiu": "jiu"}
"""The kind a plain action of the play phase is of, by the head of its id (王牌's menu, 2026-12-23)."""
KIND_ORDER = ("sha_fire", "sha_thunder", "sha", "jiu", "tao")
"""The menu's order: the user's list (火杀 雷杀 杀 酒 桃)."""


def _own_kind_of(model: Mapping[str, Any], wanted: set[str]) -> str | None:
    """The kind the plain (no skill) actions of the cards chosen make of them."""
    for action in model.get("request", {}).get("actions", ()):
        if not action.get("skill") and not action.get("choice") and set(cards_of(action)) == wanted:
            return PLAIN_KIND_OF.get(action["id"].split(":")[1])
    return None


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
        self.order: list[str] | None = None      # the tray that arranges (观星): every card, those on top first
        self.split = 0                           # ... and how many of them are on top
        self.mark: int | None = None             # the card of it that was clicked and waits for the one it swaps with
        self.note: str | None = None             # the tray of a seat's slots: the card clicked in the area chosen
        self.as_kind: str | None = None          # the kind a menu of kinds picked for the cards chosen (王牌)

    def data(self) -> dict:
        """The choice as data, to be compared with the web page's."""
        return {"asked": self.asked, "cards": list(self.cards), "skill": self.skill, "by_skill": self.by_skill,
                "targets": list(self.targets), "chosen": list(self.chosen), "default": self.default,
                "as_kind": self.as_kind}

    def copy(self) -> "Choice":
        """Another choice with the same fields, its lists of its own: what a dragged card would come to is tried on one
        (``drag_of``), and the choice itself is touched only where the card is let go somewhere it can be used
        (``drop_card``)."""
        made = Choice()
        made.__dict__ = {key: list(value) if isinstance(value, list) else value for key, value in self.__dict__.items()}
        return made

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
            "decline": None, "targetable": [], "targeted": [], "skills": [], "clickable": [], "dim": [], "loans": []}
    view["hint"], view["detail"] = "", ""           # the short lines by the keys (the module's constants say them)
    view["tray"], view["queue"] = None, []
    view["skills"] = skills_shown(model, choice) if model.get("seats") else []
    if is_over(model):
        view["context"], view["hint"] = OVER, OVER
    elif request is None:
        view["context"], view["hint"] = WAITING, WAITING
    elif not view["asked"]:
        if spectating(model):
            view["context"], view["hint"], view["skip"] = WATCHING, WATCHING, True
        else:
            cue = model["stage"]["text"]
            view["context"] = f"{model['current_name']}　{model['phase_name']}" + (f"：{cue}" if cue else "")
            view["hint"] = HINT_WAITING.format(model["current_name"], model["phase_name"])
            # what is chosen's line says what is shown: the word of the action -- for a loss the sentence the rules said
            # (``stage["line"]``), for the cue's own word is only how much was lost
            view["detail"] = (model["stage"].get("line") or cue) if model["stage"]["damage"] else cue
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
    if choice.as_kind is not None:
        # the menu picked a kind: only the actions of that kind are chosen among now (王牌, 2026-12-23; the 重铸
        # beside a weather's or a terrain's own use, 2026-12-27 -- the kind of a plain action is what its id says
        # where no map has it)
        scope = [action for action in scope
                 if action.get("choice") == choice.as_kind
                 or (not action.get("skill") and not action.get("choice")
                     and choice.as_kind in (PLAIN_KIND_OF.get(action["id"].split(":")[1]), action["id"].split(":")[1]))]
    kept = [card_id for card_id in choice.cards
            if any(card_id in cards_of(action) for action in scope)]
    if kept != choice.cards:
        choice.cards, choice.targets = kept, []
    skill = next((entry for entry in skills if entry["id"] == choice.skill), None)
    takes_cards = skill is not None and any(cards_of(action) for action in every if action["skill"] == skill["id"])
    wanted = set(choice.cards)
    offering = [] if takes_cards and not choice.cards else [       # a skill that takes a card has it before its seats
        action for action in scope if set(cards_of(action)) == wanted]
    every_seat = seats_of(offering)
    choice.targets = [seat_id for seat_id in choice.targets if seat_id in every_seat]
    # a use that names several seats takes them from the first click (2026-12-17, the user's word: 方天画戟,
    # 升拳 and the like are not one seat first and an ask for seats more after): what is offered says how many
    # the answer may name in all (``most`` on the action, the engine's `action_most`)
    multi = max((action.get("most", 1) for action in offering), default=1)
    targetable = every_seat
    if choice.targets and not aimed_at(offering, choice.targets):
        if multi > 1:
            # every seat stays clickable while more may join; full, only the chosen stay (a click lets one go)
            targetable = every_seat if len(choice.targets) < multi else choice.targets
        else:
            # a seat is chosen already and the choice is not a whole action: what is left to click is a seat that completes
            # an action with what is chosen -- an action that names two seats (借刀杀人: who holds the weapon, then whom its
            # 杀 is aimed at; 离间) is not completed by any seat the cards could name, only by one that pairs with the first
            # (2026-12-11: until then every seat stayed outlined, and one that did not pair began the choice again).  Once
            # the choice is whole every seat is outlined again: another one clicked begins the choice again, as before
            targetable = seats_of([action for action in offering if set(choice.targets) <= set(action["targets"])])
    # one action at the most: what a card is by a skill and what it is without one are entered each on its own
    the_one = next(iter(aimed_at(offering, choice.targets)), None)
    if the_one is None and multi > 1 and choice.targets:
        the_one = next((action for action in offering
                        if action["targets"] and action["targets"][0] == choice.targets[0]), None)
    if the_one is not None and multi > 1:
        view["answer"] = {"type": "action", "id": the_one["id"], "targets": list(choice.targets)}
    else:
        view["answer"] = {"type": "action", "id": the_one["id"]} if the_one is not None else None
    view["useOn"] = the_one is not None
    view["useTip"] = action_words(the_one) if the_one is not None else ""
    view["cancel"] = True
    # the key that confirms stands where it has an answer (2026-12-31, the user's word: 在非法操作状态下，直接将
    # 使用键不显示): pressed with nothing whole it sent nothing that the table could take, and said 这一步不行
    view["use"] = view["useOn"]
    view["cancelOn"] = not choice.is_empty()
    view["end"] = True
    view["targetable"], view["targeted"] = targetable, list(choice.targets)

    # a skill and the cards chosen that several kinds answer offer the menu of them (王牌, 2026-12-23, the
    # user's word: 点哪个变哪个 -- nothing is answered while it stands): the card's own use among them.  The
    # menu is the skill's question: it stands only where the skill itself turns the cards into several kinds
    # (2026-12-26, the user's word: 舞步's one conversion asks no 当作哪种牌 -- its card goes to the seats as
    # the conversion; the card's own use is had without the skill)
    menu: list[dict] = []
    if choice.skill is not None and choice.as_kind is None and not choice.targets and choice.cards:
        wanted = set(choice.cards)
        kinds: dict[str, str] = {}
        for action in scope:
            if set(cards_of(action)) != wanted:
                continue
            kind_id = action.get("choice") or PLAIN_KIND_OF.get(action["id"].split(":")[1])
            if kind_id and kind_id not in kinds:
                kinds[kind_id] = action["label"].replace("使用", "", 1)
        if len(kinds) >= 2:                     # the skill turns the cards into several: which of them it is
            for action in (action for action in every if not action.get("skill")):
                if set(cards_of(action)) != wanted:
                    continue
                kind_id = action.get("choice") or PLAIN_KIND_OF.get(action["id"].split(":")[1])
                if kind_id and kind_id not in kinds:
                    kinds[kind_id] = action["label"].replace("使用", "", 1)
        if len(kinds) >= 2:
            menu = [{"id": f"as_kind:{kind_id}", "text": kinds[kind_id], "card": None, "look": "",
                     "checked": False, "tip": ""}
                    for kind_id in sorted(kinds, key=lambda item: KIND_ORDER.index(item) if item in KIND_ORDER else 99)]
            view["buttons"] = menu
            view["answer"], view["useOn"], view["use"], view["targetable"], view["targeted"] = None, False, False, [], []
    elif choice.skill is None and choice.as_kind is None and not choice.targets and choice.cards:
        # the card's own two ways that no seat tells apart -- the use of a weather or a terrain beside its 重铸
        # (2026-12-27, the user's word: 所有环境牌均可重铸): the menu of them stands, 点哪个算哪个.  Where a seat
        # tells them apart -- the 铁索连环's recast, a hazard's or an aura's -- no menu stands: 使用 with nothing
        # chosen is the recast, as it always was
        wanted = set(choice.cards)
        plain = [action for action in scope if not action.get("skill") and not action["targets"]
                 and set(cards_of(action)) == wanted]
        if len(plain) >= 2:
            kinds = {}
            for action in plain:
                head = action["id"].split(":")[1]
                kind_id = action.get("choice") or PLAIN_KIND_OF.get(head, head)
                kinds.setdefault(kind_id, action["label"].replace("使用", "", 1))
            menu = [{"id": f"as_kind:{kind_id}", "text": kinds[kind_id], "card": None, "look": "",
                     "checked": False, "tip": ""}
                    for kind_id in kinds]
            view["buttons"] = menu
            view["answer"], view["useOn"], view["use"], view["targetable"], view["targeted"] = None, False, False, [], []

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
        view["hint"] = HINT_SKILL_SEATS.format(skill["name"])
        view["detail"] = f"已选 {whom}" if choice.targets else ""
    elif not choice.cards:
        view["context"] = lead + skill["hint"] if skill is not None else PLAYING
        view["hint"], view["detail"] = HINT_PLAY, (lead + skill["hint"] if skill is not None else "")
    elif choice.targets and the_one is None:              # one of two seats chosen
        view["context"] = f"{lead}已选{what}→ {whom}{ONE_SEAT_MORE}"
        view["hint"], view["detail"] = HINT_READY.format(what, f"→ {whom}"), HINT_ANOTHER_SEAT
    elif choice.targets:
        view["context"] = f"{lead}已选{what}→ {whom}"
        view["hint"] = HINT_READY.format(what, f"→ {whom}")
        view["detail"] = HINT_USE + (HINT_CHANGE_SEAT if targetable else "")
    elif not offering:
        view["context"] = f"{lead}已选{what}：再点一张手牌和它一起用"
        view["hint"], view["detail"] = HINT_MORE_CARDS.format(what), ""
    elif the_one is not None:
        view["context"] = f"{lead}已选{what}：点「使用」" + (OR_A_SEAT if targetable else "")
        view["hint"], view["detail"] = HINT_READY.format(what, ""), HINT_USE + (HINT_OR_SEAT if targetable else "")
    else:
        view["context"] = f"{lead}已选{what}：点{seat_words(seats_needed(offering))}"
        view["hint"], view["detail"] = HINT_CARD_SEATS.format(what), HINT_CLICK_SEATS.format(seat_words(seats_needed(offering)))
    if menu:
        view["hint"], view["detail"] = "选择当作哪种牌", "、".join(item["text"] for item in menu)


def _plan_prompt(model: Mapping[str, Any], choice: Choice, view: dict) -> None:
    request = model["request"]
    told = segment_of(request)
    if told is None:
        choice.chosen = [option_id for option_id in choice.chosen if option_id in {o["id"] for o in request["options"]}]
    else:
        choice.chosen = segment_kept(request, choice.chosen)    # a 段: what no longer fits the way it went is dropped
    if choice.default is not None and choice.default not in choice.chosen:
        choice.default = None                          # the player took it up, or put another in its place
    where = None if told is None else segment_where(request, choice.chosen)
    in_hand = {card["option"]: card["id"] for card in model["hand"] if card.get("option")}
    of_hand = {card["id"] for card in model["hand"]}
    # the answer that is a seat is clicked on the plate of that seat, the person's own included (2026-12-12, the user's sixth
    # list: until then the person's own seat was a button on the line)
    seats = {seat["id"] for seat in model["seats"]}
    held = {entry["option"] for entry in view["skills"] if entry["option"]}
    decline = decline_of(request)
    if told is not None:
        # what the key that confirms says by the cards the 段 uses on the way it goes (使用 where they are used, 弃置
        # where they are thrown away; ``segment_cards``): the seats say nothing of it, and 确定 it is where the way takes none
        used = segment_cards(request, told, where, choice)
        view["word"] = confirm_word(dict(request, options=used)) if used else "确定"
    else:
        view["word"] = confirm_word(request)
    view["context"] = "　".join(part for part in (request["title"], request["message"]) if part) + how_many(request, view["word"])
    # the hint is what the prompt asks (its title), and under it what it says of it -- the rules' own words
    view["hint"] = request["title"] or request["message"]
    view["detail"] = (request["message"] if request["title"] else "") + how_many(request, view["word"])
    tray = view["tray"] = tray_of(model, choice)
    # a prompt whose cards are all the person's own has no tray: it is answered in the hand, where the cards that are no
    # answer are dimmed, and the cards of mine that are not in the hand stand in its row on loan (2026-12-12, the user's
    # sixth list: the tray showed the hand a second time)
    loans = view["loans"] = loans_of(model) if tray is None else []
    on_loan = {entry["id"]: entry["option"] for entry in loans}
    if (in_hand or loans) and told is None:            # a prompt about cards of mine: the cards of the hand that cannot answer are dimmed
        view["dim"] = [card["id"] for card in model["hand"] if not card.get("option")]
    in_tray = {item["option"] for zone in tray["zones"] for item in zone["items"]} if tray is not None else set()
    for option in request["options"]:
        down = option["id"] in choice.chosen
        card_id = option["card"]["id"] if option["card"] else None
        if where is not None and option["id"] not in where["open"]:
            continue                                   # a 段: another place's to choose, or one more than the place takes
        if decline is not None and option["id"] == decline["id"]:
            continue                                   # 取消 is the way to decline
        if option["id"] in held:
            continue                                   # the skill's button in the region of skills is the way to choose it
        if option["id"] in in_hand:
            view["clickable"].append(in_hand[option["id"]])   # a card of the hand is clicked in the hand
            continue
        if card_id in of_hand:
            continue                                   # another way that card answers: it is clicked in the hand, with the first
        if card_id in on_loan:
            if on_loan[card_id] == option["id"]:
                view["clickable"].append(card_id)      # a card of mine on loan in the row of the hand is clicked there
            continue
        if tray is not None and (option["card"] or option["id"] in in_tray):
            continue                                   # the tray shows this answer: its cards are chosen there
        if option.get("seat") in seats:
            view["targetable"].append(option["seat"])  # a seat is clicked on its plate
            if down:
                view["targeted"].append(option["seat"])
            continue
        view["buttons"].append({"id": option["id"], "text": option_words(option["label"], option["card"]) if option["card"] else option["label"],
                                "card": option["card"], "look": "Pass" if option["category"] == "pass" else "",
                                "checked": down, "tip": option.get("tip") or card_tip(option["card"])})
    labels = {option["id"]: option["words"] for option in request["options"]}
    if told is not None:
        _segment_words(model, request, told, where, choice, view)
        view["cancel"] = True
        view["use"] = view["useOn"]                         # the key stands where 确定 answers (2026-12-31, the user's word)
        view["decline"] = {"type": "choice", "ids": [decline["id"]]} if decline is not None else None
        view["cancelOn"], view["cancelTip"] = decline is not None, (decline["words"] if decline is not None else "")
        return
    # the key that confirms is on where what is down is an answer -- and in a prompt that has a way to decline only
    # once something is down: with nothing chosen 取消 is the way, and the key does not send an empty choice (the
    # cost of a skill is asked with 不发动 beside it: the key says 弃置 only for a card that was chosen, 2026-12-20)
    view["useOn"] = request["min"] <= len(choice.chosen) <= request["max"] and bool(choice.chosen or decline is None)
    view["answer"] = {"type": "choice", "ids": list(choice.chosen)} if view["useOn"] else None
    view["useTip"] = "；".join(labels[option_id] for option_id in choice.chosen) if view["useOn"] else ""
    view["cancel"] = True
    view["use"] = view["useOn"]                         # the key stands where it answers (2026-12-31, the user's word)
    view["decline"] = {"type": "choice", "ids": [decline["id"]]} if decline is not None else None
    view["cancelOn"] = view["decline"] is not None or bool(choice.chosen and choice.chosen != [choice.default])
    view["cancelTip"] = decline["words"] if decline is not None else ""
    if told is None and tray is not None and tray["layout"] in ("order", "areas") and (tray["layout"] == "order" or view["useOn"]):
        # one arrangement of the tray is several answers to the rules: the key that confirms sends the first and the
        # page sends the rest as the requests come (``queue``; ``followed`` says when).  A 段 is sent whole by its
        # 确定 (its card is chosen in its place, never queued)
        steps = tray_steps(model, choice, tray)
        if steps:
            view["answer"], view["queue"], view["useOn"] = steps[0]["answer"], steps[1:], True
            view["useTip"] = ""


# -- a 段 ------------------------------------------------------------------------------------------------------------
#
# What a person chooses between two effects of a skill is one question with ONE 确定 and 取消 for the whole (the
# user's word of 2026-12-21; ``engine/segments.py``): its places in the order the skill's text puts them -- a card,
# then the seats --, each lighting what may be chosen in it after the way the places before it were filled.  The
# pages draw what is always drawn (the hand, the plates, the keys under the hand); how a click comes to it is said
# here, and ``shark.js`` carries a copy of it.


def segment_of(request: Mapping[str, Any] | None) -> list[dict] | None:
    """The places of a 段, in their order; None where the request is not one.  Each says what it asks (``kind``,
    ``title``, ``message``, ``least``, ``most``) and ``after``: what may be chosen in it after each way the places
    before were filled -- the ids chosen before, sorted and joined by a blank; ``*`` where it is the same whatever
    was chosen; nothing where the place is not on that way."""
    if request is None or request["kind"] != PROMPT:
        return None
    return request["context"].get("segment")


def segment_key(picks: list[list[str]]) -> str:
    """The way the places before one were filled, as its ``after`` names it."""
    return " ".join(sorted(option_id for here in picks for option_id in here)) or "*"


def segment_offered(place: Mapping[str, Any], picks: list[list[str]]) -> list[str] | None:
    """What a place offers after ``picks`` (those of the places before it); None where it is not on that way."""
    return place["after"].get(segment_key(picks), place["after"].get("*"))


def segment_where(request: Mapping[str, Any], chosen: list[str]) -> dict:
    """Where a 段 stands for what is down (``chosen``, in the order it went down).

    ``picks``: what is chosen in each place -- an entry for every place, empty where the place is not on the way
    the 段 went (a price of 翻面 that asks for no card).  ``at``: the place chosen in now -- the first ON THE WAY
    with fewer than it takes --, None where every place is satisfied and 确定 answers.  ``open``: the options that
    can be clicked now, and the place each is chosen in: those of the place chosen in now, and of the places
    before it -- one that takes one is chosen again by another click in it, one that takes several while it is not
    full (a click on what is down in either lets it go).  ``left``: what is down that no place takes on the way the
    段 went (dropped by ``plan``)."""
    told = segment_of(request) or []
    picks: list[list[str]] = []
    rest = list(chosen)
    for place in told:
        offered = segment_offered(place, picks)
        if offered is None:
            picks.append([])                     # the place is not on that way: nothing is chosen in it
            continue
        here = [option_id for option_id in rest if option_id in offered]
        picks.append(here)
        rest = [option_id for option_id in rest if option_id not in here]
    at = next((k for k, place in enumerate(told) if segment_offered(place, picks[:k]) is not None
               and len(picks[k]) < place["least"]), None)
    open_: dict[str, int] = {}
    for k in range(len(picks) if at is None else at + 1):
        offered = segment_offered(told[k], picks[:k]) or []
        for option_id in offered:
            if option_id in picks[k] or len(picks[k]) < told[k]["most"] or told[k]["most"] == 1:
                open_.setdefault(option_id, k)
    return {"picks": picks, "at": at, "open": open_, "left": rest}


def segment_kept(request: Mapping[str, Any], chosen: list[str]) -> list[str]:
    """What is down in a 段 that its places take on the way it went: another card chosen in the first place may
    leave the seats that were chosen after the one before nowhere."""
    return [option_id for option_id in chosen if option_id not in segment_where(request, chosen)["left"]]


def segment_pick(request: Mapping[str, Any], choice: Choice, option_id: str) -> None:
    """A 段: an option was clicked.  It goes down in its place, or comes up; a place that takes one has the click
    in place of what was down in it, and one that takes several keeps what is down until it has that many (the one
    down longest gives way).  Nothing is answered at once: 确定 sends the whole."""
    where = segment_where(request, choice.chosen)
    if option_id not in where["open"]:
        return
    here = where["picks"][where["open"][option_id]]
    if option_id in choice.chosen:
        choice.chosen.remove(option_id)
    else:
        if here and len(here) >= max(1, (segment_of(request) or [{"most": 1}])[where["open"][option_id]]["most"]):
            choice.chosen.remove(here[0])
        choice.chosen.append(option_id)
    choice.chosen = segment_kept(request, choice.chosen)
    if choice.default is not None and choice.default not in choice.chosen:
        choice.default = None


def segment_cards(request: Mapping[str, Any], told: list[dict], where: dict, choice: Choice) -> list[dict]:
    """The options of a 段 that carry a card, on the way the 段 goes -- those chosen now; where none is, those its places
    may still offer after what was chosen (``after`` of each place: the ways whose picks include what is down).  The key
    that confirms says 使用 or 弃置 by them (``confirm_word``), and 确定 where the way takes no card: 热焰's 翻面 asks for
    no card, and its key said 弃置 until 2026-12-21 for the way of the discard was read with it."""
    chosen = [option for option in request["options"] if option["card"] and option["id"] in choice.chosen]
    if chosen:
        return chosen
    offered: set[str] = set()
    for k, place in enumerate(told):
        before = {option_id for here in where["picks"][:k] for option_id in here}
        for way, ids in place["after"].items():
            if ids and (way == "*" or before <= set(way.split())):      # every way while nothing is down
                offered.update(ids)
    return [option for option in request["options"] if option["card"] and option["id"] in offered]


def segment_says(place: Mapping[str, Any], picks: list[list[str]]) -> str:
    """What a place of a 段 says on the way the places before it were filled (a message that names what was
    chosen before it: 净化's 对{谁}选择一项); ``message`` where it says the same on every way."""
    says = place.get("says") or {}
    said = says.get(segment_key(picks))
    return place["message"] if said is None else said


def seat_option(request: Mapping[str, Any], choice: Choice, seat_id: str) -> Mapping[str, Any] | None:
    """The option a click on the plate of ``seat_id`` answers: the first that names the seat.  In a 段 the place being
    asked in now comes first, then the deepest place that still takes the seat -- 借刀杀人's wielder and the aim of its
    【杀】 can name the same seat (2026-12-21), and a click on the plate means the place the 段 is asking for.  Where
    no place offers the seat the first option that names it comes back: the click is one the 段 does not take."""
    options = [item for item in request["options"] if item.get("seat") == seat_id]
    if not options:
        return None
    if segment_of(request) is None:
        return options[0]
    where = segment_where(request, choice.chosen)
    lit = [item for item in options if item["id"] in where["open"]]
    if where["at"] is not None:
        for item in lit:
            if where["open"][item["id"]] == where["at"]:
                return item
        return lit[0] if lit else options[0]
    return max(lit, key=lambda item: where["open"][item["id"]], default=None) or options[0]


def _segment_words(model: Mapping[str, Any], request: Mapping[str, Any], told: list[dict], where: dict,
                   choice: Choice, view: dict) -> None:
    """What the page says of a 段 and whether 确定 answers (the lines of the console and the keys): what was chosen
    so far -- the cards in their brackets, the seats by name, an option by what it says, the places in their order
    --, what the place chosen in now asks, and how many it takes."""
    picks, at = where["picks"], where["at"]
    by_id = {option["id"]: option for option in request["options"]}
    names = {card["id"]: card["name"] for card in model["hand"] + view["loans"]}
    names |= {option["card"]["id"]: option["card"]["name"] for option in request["options"] if option["card"]}
    seats = names_of(model)

    def asks(place: Mapping[str, Any], before: list[list[str]]) -> str:
        # what the place offers, as the request carries it: the note says 要选N张 where it takes exactly N (the 段's
        # 取消 is the way out of its places), 要选N项 where what it takes is neither card nor seat
        offered = {option_id for way in place["after"].values() if way for option_id in way}
        options = [{"category": "pass"}] + [option for option in request["options"] if option["id"] in offered]
        return segment_says(place, before) + how_many({"min": place["least"], "max": place["most"], "options": options},
                                                      view["word"])

    parts: list[str] = []
    for k, (place, here) in enumerate(zip(told, picks)):
        if segment_offered(place, picks[:k]) is None or not here:
            continue                                    # not on that way, or nothing chosen there
        words: list[str] = []
        by_seat = False
        for option_id in here:
            entry = by_id[option_id]
            if entry["card"]:
                words.append(f"【{names[entry['card']['id']]}】")
            elif entry.get("seat"):
                by_seat = True
                words.append(seats.get(entry["seat"], entry["seat"]))
            else:
                words.append(entry.get("words") or entry["label"])
        parts.append("、".join(words) if by_seat else "".join(words))
    so_far = "→ ".join(parts)                       # 【杀】→ 关羽, or 弃置一张牌→ 【杀】→ 关羽
    lead = f"【{request['title']}】"

    if not choice.chosen:
        view["context"] = "　".join(part for part in (request["title"], asks(told[0], picks[:0])) if part)
        view["hint"] = request["title"]                          # what it asks is the skill's name; under it what the place says
        view["detail"] = asks(told[0], picks[:0])
    elif at is None:
        view["context"] = f"{lead}已选{so_far}"
        view["hint"] = f"已选{so_far}"
        last = max((k for k, place in enumerate(told) if segment_offered(place, picks[:k]) is not None), default=0)
        more = [option_id for option_id in where["open"] if where["open"][option_id] == last and option_id not in picks[last]]
        sort = told[last].get("sort", "seats")
        view["detail"] = f"点「{view['word']}」" + ("" if not more else CHANGE_OF_SORT.get(sort, HINT_CHANGE_SEAT)
                                                   if told[last]["most"] == 1 else MORE_OF_SORT.get(sort, HINT_ONE_MORE_SEAT))
    else:
        view["context"] = f"{lead}已选{so_far}：{asks(told[at], picks[:at])}"
        view["hint"] = f"已选{so_far}"
        view["detail"] = asks(told[at], picks[:at])
    # the key that confirms answers once every place has what it takes; 取消 is the whole 段 not used, at any step
    view["useOn"] = at is None
    view["answer"] = {"type": "choice", "ids": list(choice.chosen)} if view["useOn"] else None
    view["useTip"] = "；".join(by_id[option_id]["words"] for option_id in choice.chosen) if view["useOn"] else ""
    # the cards of the hand that cannot be clicked now are dimmed: those that are no answer, and those of a place
    # that is full
    view["dim"] = [card["id"] for card in model["hand"] if card.get("option") not in where["open"]]


# -- the tray --------------------------------------------------------------------------------------------------------
#
# A prompt that is about cards is answered in a tray: a box over the table with the cards in full (the user asked for
# it, 2026-12-11: "任何涉及牌操作的，都弹出一个框来选择操作，配合确定和取消键") -- save where every card it offers is the
# person's own: such a prompt is answered in the hand itself (2026-12-12, the user's sixth list: the tray showed the hand a
# second time), and the cards of mine that are not in the hand stand in its row on loan (``loans_of``).  The keys are where
# they always were, on the line under the hand.  What the tray holds is said here, and what a click in it comes to; the
# pages draw it and tell.

ORDER_PROMPTS = ("guanxing_order", "guanxing_bottom_order")
"""The prompts of 观星: the order of the top, then of the bottom."""
AREA_PROMPTS = ("dismantle_area", "steal_area", "card_choice_area")
"""The prompts that ask for an area of a seat: 过河拆桥, 顺手牵羊 and 寒冰剑 (which asks by the name of its own,
``card_choice``)."""
SETTLEMENT_PROMPTS = ("dismantle_area", "steal_area", "dismantle_visible_card", "steal_visible_card",
                      "card_choice_area", "card_choice_visible_card")
"""The places of the 段 that settles a 过河拆桥, a 顺手牵羊, or one discard of the 寒冰剑: which area of the seat,
then which of its visible cards.  What the last pick of that 段 completes is sent at once (2026-12-22, the user's
word: 在选择目标的牌后不需要点确定，直接生效; 2026-12-27, the 寒冰剑's two discards join: 第一张、第二张各自
点击即弃置) -- 取消 would mean nothing, the card being already set to go."""


def settling_segment(request: Mapping[str, Any] | None) -> bool:
    """Whether the 段 of ``request`` is one of those settlements: every place of it is a pick of the thing acting
    (the trick's own, or the sword's own discard)."""
    told = segment_of(request)
    return told is not None and bool(told) and all(place["kind"] in SETTLEMENT_PROMPTS for place in told)
TRAY_LABELS = {"hand": "手牌", "equip": "装备", "shown": "展示牌", "top": "牌堆顶", "bottom": "牌堆底", "judge": "判定区"}
LOAN_LABELS = {"equip": "装备", "judge": "判定"}
"""What says where a card of mine on loan in the row of the hand lies: what I have equipped, what lies in my judgement
area (a card of a pile of mine is marked with the pile's word)."""
PILE_LABELS = {f"pile:{pile_id}": word for pile_id, word in mark_data.PILES.items()}
"""The zones of a pile of mine (``pile:<its id>``) and the word each is drawn with, a character under a character."""


def tray_of(model: Mapping[str, Any], choice: Choice) -> dict | None:
    """The tray a prompt is answered in; None where a prompt is answered elsewhere (nothing of it is a card: its
    answers are buttons, seats or the skill's own; or every card it offers is the person's own: it is answered in the
    hand, ``loans_of``).

    ``layout`` is ``pick`` for cards to choose among -- my hand with the cards that answer lit and the rest dimmed,
    my equipment, cards shown (all that 五谷丰登 revealed, a card taken already among them, dimmed) --; ``order`` for 观星: two rows, 牌堆顶 and 牌堆底, a click marking a card and a click
    on another swapping the two; ``areas`` for 过河拆桥 and 顺手牵羊: the slots of the seat -- 手牌, 武器, 防具, +1 马,
    −1 马 and 判定区 -- with what each holds, an empty one not to be chosen.  ``zones`` each have their ``id``,
    ``label`` and ``items``: ``option`` (the answer an item stands for; None where it is none), ``card``, ``count`` (a
    hand seen from outside), ``on`` (chosen), ``off`` (not to be chosen), ``mark`` and ``locked`` (the tray that
    arranges: marked to be swapped; on top already and past moving); in ``areas`` each item has the ``id`` and ``label``
    of its slot.  ``title`` and ``message`` are the request's, and ``min`` and ``max`` how many are chosen."""
    request = model.get("request")
    if request is None or request["kind"] != PROMPT or not waits_for_person(model):
        return None
    told = segment_of(request)
    where = segment_where(request, choice.chosen) if told is not None else None
    open_ = where["open"] if where is not None else None
    # which place of a 段 is asked in now (the last on the way where every place is satisfied) says how the tray
    # is laid: a place whose kind asks for an area of a seat is answered in its slots, another place in the pick
    # (2026-12-22: the settlement of 过河拆桥 and 顺手牵羊 is one 段, its area then its card)
    asked = None
    if told is not None:
        asked = where["at"] if where["at"] is not None else max(
            (k for k, place in enumerate(told) if segment_offered(place, where["picks"][:k]) is not None), default=0)
    if request["prompt"] in ORDER_PROMPTS:
        layout, zones = "order", _order_zones(model, choice)
    elif told is not None and told[asked]["kind"] in AREA_PROMPTS:
        layout, zones = "areas", [_areas_zone(model, choice)]
    elif told is None and request["prompt"] in AREA_PROMPTS:
        layout, zones = "areas", [_areas_zone(model, choice)]
    elif _elsewhere(model, open_):
        layout, zones = "pick", _pick_zones(model, choice, open_)
    else:
        return None                                 # every card of it is mine: the hand answers (2026-12-12)
    # a 段's tray says what the place it is asking in asks (a place of the 段 asked in the tray is answered there)
    message = request["message"]
    if where is not None:
        message = segment_says(told[asked], where["picks"][:asked]) or message
    return {"layout": layout, "title": request["title"], "message": message,
            "min": request["min"], "max": request["max"], "zones": zones}


def _elsewhere(model: Mapping[str, Any], open_: Mapping[str, int] | None = None) -> bool:
    """Whether the prompt offers, or showed whole, a card that is not the person's own -- one that is neither in their hand,
    nor their equipment, nor in their judgement area, nor in a pile of theirs: such a prompt is answered in the tray, which
    shows every card of it.  ``open_`` -- the options a 段 takes now -- narrows what is asked of: no tray where the cards
    that are not the person's own belong to a place the 段 is not asking in yet (戏法's slot is one of its places)."""
    request = model["request"]
    options = request["options"] if open_ is None else [o for o in request["options"] if o["id"] in open_]
    mine = next(seat for seat in model["seats"] if seat["me"])
    own = {card["id"] for card in model["hand"]}
    own |= {slot["card"]["id"] for slot in mine["slots"] if slot["card"]}
    own |= {card["id"] for card in mine["judge"]}
    own |= {card["id"] for pile in mine.get("piles", ()) for card in pile["cards"]}
    if any(card["id"] not in own for card in request.get("pool", ())):
        return True
    return any(option["card"] and option["card"]["id"] not in own for option in options)


def loans_of(model: Mapping[str, Any]) -> list[dict]:
    """The cards of mine a prompt offers that are not in my hand -- what I have equipped, what lies in my judgement area, what
    my piles hold --, in that order, each as a card of the hand is (``game_view``) with the ``option`` it stands for and
    ``from``, the word that says where it lies.  A prompt whose cards are all the person's own is answered in the hand, and
    these stand in the row of it on loan, marked with where they are (the user's sixth list, item 2); nothing where the tray
    is shown or no prompt waits."""
    request = model.get("request")
    if request is None or request["kind"] != PROMPT or not waits_for_person(model) or _elsewhere(model):
        return []
    mine = next(seat for seat in model["seats"] if seat["me"])
    first: dict[str, str] = {}
    for option in request["options"]:
        if option["card"] and option["card"]["id"] not in first:
            first[option["card"]["id"]] = option["id"]     # a card that answers in two ways stands for the first

    def loan(card: Mapping[str, Any], word: str) -> dict:
        return dict(card, option=first[card["id"]], **{"from": word})

    return [loan(slot["card"], LOAN_LABELS["equip"]) for slot in mine["slots"] if slot["card"] and slot["card"]["id"] in first] \
        + [loan(card, LOAN_LABELS["judge"]) for card in mine["judge"] if card["id"] in first] \
        + [loan(card, pile["name"]) for pile in mine.get("piles", ()) for card in pile["cards"] if card["id"] in first]


def tray_structure(tray: Mapping[str, Any] | None) -> tuple | None:
    """What a tray holds without what is chosen or marked in it: two trays of one structure differ only in state, so a
    page that shows one keeps its cards when the other comes (``ui/tray.py``; ``trayStructure`` of the page's script)."""
    if tray is None:
        return None

    def item(entry: Mapping[str, Any]) -> tuple:
        return (entry["option"], entry["card"]["id"] if entry["card"] else None, entry["count"],
                entry.get("id"), entry.get("label"))

    return (tray["layout"], tray["title"], tray["message"], tray["min"], tray["max"],
            tuple((zone["id"], zone["label"], tuple(item(entry) for entry in zone["items"])) for zone in tray["zones"]))


def _item(option: str | None, card: Mapping[str, Any] | None, choice: Choice, *, off: bool = False, count: int | None = None,
          mark: bool = False, locked: bool = False, name: str | None = None, label: str | None = None, movable: bool = False) -> dict:
    """One thing the tray shows.  ``option``: the answer it stands for (None: none, and so not to be chosen -- unless it
    is ``movable``, a card of the tray that arranges, which is moved and not chosen)."""
    item = {"option": option, "card": card, "count": count, "on": option is not None and option in choice.chosen,
            "off": off or (option is None and not movable), "mark": mark, "locked": locked}
    if name is not None:
        item["id"], item["label"] = name, label
    return item


def _pick_zones(model: Mapping[str, Any], choice: Choice, open_: Mapping[str, int] | None = None) -> list[dict]:
    request = model["request"]
    if open_ is not None:
        # a 段: what a place the 段 is not asking in yet offers is not in the tray (戏法's slot, 2026-12-21)
        request = dict(request, options=[o for o in request["options"] if o["id"] in open_])
    mine = next(seat for seat in model["seats"] if seat["me"])
    hand = {card["id"]: card for card in model["hand"]}
    equipped = {slot["card"]["id"]: slot["card"] for slot in mine["slots"] if slot["card"]}
    # a card that answers in two ways is shown with the answer of the place asked in now, then of the deepest place
    # that still takes it (突袭: the two named are down, and the card is clicked again for the secret pick)
    order = sorted(request["options"], key=lambda o: -open_[o["id"]]) if open_ is not None else request["options"]
    first: dict[str, str] = {}
    for option in order:
        if option["card"] and option["card"]["id"] not in first:
            first[option["card"]["id"]] = option["id"]
    zones = []
    if any(card_id in first for card_id in hand):
        zones.append({"id": "hand", "label": TRAY_LABELS["hand"],
                      "items": [_item(first.get(card_id), card, choice) for card_id, card in hand.items()]})
    items = [_item(option_id, equipped[card_id], choice) for card_id, option_id in first.items() if card_id in equipped]
    if items:
        zones.append({"id": "equip", "label": TRAY_LABELS["equip"], "items": items})
    # a pile of mine the prompt is about (花舞: which 花) is a zone of its own, named by the pile (``pile:<its id>``)
    mine_piles = {card["id"]: pile for pile in mine.get("piles", ()) for card in pile["cards"]}
    for pile_id in dict.fromkeys(pile["id"] for pile in mine_piles.values()):
        pile = next(item for item in mine["piles"] if item["id"] == pile_id)
        items = [_item(first[card["id"]], card, choice) for card in pile["cards"] if card["id"] in first]
        if items:
            zones.append({"id": f"pile:{pile_id}", "label": f"【{pile['name']}】", "items": items})
    # cards shown that are neither in my hand, nor my equipment, nor a pile of mine.  Where the rules said what was
    # revealed whole (``context["pool"]``: the 展示牌 of 五谷丰登), those come first, in the order they were revealed, and one
    # of them that is no answer -- taken already by another seat -- is dimmed and not to be chosen (2026-12-11, the user
    # asked for the tray to hold every card that was revealed)
    revealed = {card["id"]: card for card in request.get("pool", ())}
    items = [_item(first.get(card_id), card, choice, off=card_id not in first) for card_id, card in revealed.items()]
    elsewhere = [option for option in request["options"]
                 if option["card"] and option["card"]["id"] not in hand and option["card"]["id"] not in equipped
                 and option["card"]["id"] not in mine_piles and option["card"]["id"] not in revealed]
    if open_ is not None:
        # a 段: a card the places take twice (突袭 names it, then takes one of the named) stands ONCE, with the
        # answer of the place asked in now (``first``)
        shown_cards: dict[str, dict] = {}
        for option in elsewhere:
            shown_cards.setdefault(option["card"]["id"], option["card"])
        items += [_item(first[card_id], card, choice) for card_id, card in shown_cards.items()]
    else:
        items += [_item(option["id"], option["card"], choice) for option in elsewhere]
    if items:
        zones.append({"id": "shown", "label": TRAY_LABELS["shown"], "items": items})
    return zones


def _order_zones(model: Mapping[str, Any], choice: Choice) -> list[dict]:
    request = model["request"]
    pool = [card["id"] for card in request["pool"]]
    placed = [card_id for card_id in request["context"].get("top", ()) if card_id in pool]
    if choice.order is None or sorted(choice.order) != sorted(pool):
        # the arrangement starts as the cards came, all of them on top (nothing moved: the next draws are what they
        # would have been) -- and, at the order of the bottom, under what is on top already
        choice.order = placed + [card_id for card_id in pool if card_id not in placed]
        choice.split = len(pool) if request["prompt"] == "guanxing_order" else len(placed)
        choice.mark = None
    cards = {card["id"]: card for card in request["pool"]}

    def zone(zone_id: str, ids: list[str], offset: int) -> dict:
        return {"id": zone_id, "label": TRAY_LABELS[zone_id],
                "items": [_item(None, cards[card_id], choice, mark=choice.mark == offset + index, locked=card_id in placed,
                                movable=True)
                          for index, card_id in enumerate(ids)]}

    top = choice.order[:choice.split]
    return [zone("top", top, 0), zone("bottom", choice.order[choice.split:], len(top))]


def _areas_zone(model: Mapping[str, Any], choice: Choice) -> dict:
    request = model["request"]
    seat = next((seat for seat in model["seats"] if seat["id"] == request["context"].get("target_id")), None)
    offered = {option["id"] for option in request["options"]}
    items: list[dict] = []
    if seat is not None:
        def area(area_id: str, name: str, label: str | None, card: Mapping[str, Any] | None = None,
                 count: int | None = None) -> dict:
            option = area_id if area_id in offered else None
            # the area is chosen; where the player clicked one of several cards of it, that one alone is lit
            on = option in choice.chosen and choice.note in (None, card["id"] if card else None)
            # a slot that holds nothing is not to be chosen, though others of its area are
            return dict(_item(option, card, choice, off=card is None and count is None, count=count, name=name, label=label), on=on)

        items.append(area("hand", "hand", TRAY_LABELS["hand"], count=seat["hand"]))
        items += [area("equipment", slot["id"], slot["name"], card=slot["card"]) for slot in seat["slots"]]
        items += [area("judgment", "judge", TRAY_LABELS["judge"], card=card) for card in seat["judge"]] or [
            area("judgment", "judge", TRAY_LABELS["judge"])]
        # the environments set over the seat (the pack 万象天境), a card each under the word of its slot (钉子, 光环): 过河拆桥
        # may remove one, 顺手牵羊 and 寒冰剑 may not, so the area is among the options only for the first (``offered``)
        items += [area("environment", "environment", environment["slot_name"], card=environment["card"])
                  for environment in seat.get("environment", ()) if environment["card"]]
    return {"id": "areas", "label": "", "items": items}      # the slots are named over their cards; the seat is said in the sentence


def tray_steps(model: Mapping[str, Any], choice: Choice, tray: Mapping[str, Any]) -> list[dict]:
    """The answers one arrangement of the tray is, in the order the rules ask for them.  观星 asks for the top card by
    card, then -- where some are left -- says the rest is left, then asks for the bottom card by card (with everything
    on top the rules go on by themselves).  Here the first of those is sent by the key that confirms and the rest by
    the page as the requests come (``queue`` of a plan, ``followed``).  An area of a seat whose cards are several is
    asked for twice: the area, then the card -- the card the player clicked.  Each step says which prompt it is the
    answer to (``prompt``)."""
    request = model["request"]
    if tray["layout"] != "order":
        steps = [{"prompt": request["prompt"], "answer": {"type": "choice", "ids": list(choice.chosen)}}]
        if choice.chosen and choice.chosen[0] in ("equipment", "judgment", "environment") \
                and not [option_id for option_id in choice.chosen if option_id.startswith("card:")]:
            # the card the player clicked goes down with the area in the settlement itself (2026-12-26): the follow
            # step is only where the card place still waits for its answer
            cards = [item["card"]["id"] for item in tray["zones"][0]["items"]
                     if item["option"] == choice.chosen[0] and item["card"]]
            if len(cards) > 1 and choice.note in cards:
                steps.append({"prompt": request["prompt"].rsplit("_", 1)[0] + "_visible_card",
                              "answer": {"type": "choice", "ids": ["card:" + choice.note]}})
        return steps
    remaining = {option["card"]["id"] for option in request["options"] if option["card"]}
    placed = sum(1 for item in tray["zones"][0]["items"] if item["locked"])
    order = [card_id for card_id in choice.order if card_id in remaining]
    on_top = order[:max(0, choice.split - placed)]
    # the arrangement began earlier (the page was loaded anew, say): what is still on top goes where it can
    on_bottom = order[len(on_top):] if request["prompt"] == "guanxing_order" else order
    steps = [{"prompt": "guanxing_order", "answer": {"type": "choice", "ids": ["top:" + card_id]}} for card_id in on_top]
    if request["prompt"] == "guanxing_order" and (on_bottom or not on_top):
        # that the rest is left is said only where the last card was not just put on top: with every card on top the
        # rules go on by themselves, and where nothing is left to place they wait to be told so
        steps.append({"prompt": "guanxing_order", "answer": {"type": "choice", "ids": ["done"]}})
    steps += [{"prompt": "guanxing_bottom_order", "answer": {"type": "choice", "ids": ["bottom:" + card_id]}} for card_id in on_bottom]
    return steps


def click_tray(model: Mapping[str, Any], choice: Choice, zone_id: str, index: int) -> dict | None:
    """An item of the tray was clicked.  In the tray that picks, the answer it stands for goes down or comes up (what a
    click on the card in the hand does); in the tray of a seat's slots the card clicked is remembered as the one to
    take in the area chosen -- another card of the area chosen already is taken in its place, the same again lets the
    area come up.  In the tray that arranges a click marks a card, a click on another swaps the two -- over
    the two rows or within one --, and a click on the marked one lets it go.  A pick that is a whole answer is
    answered at once (2026-12-13, the user's seventh list): where one card is all the rules ask for, the click is the
    confirm -- a tray that takes several, or one that arranges, keeps its key, for what one click means is then the
    player's to say."""
    request = model.get("request")
    if request is None or not waits_for_person(model):
        return None
    tray = tray_of(model, choice)
    at = next((number for number, zone in enumerate(tray["zones"]) if zone["id"] == zone_id), None) if tray else None
    if at is None or not 0 <= index < len(tray["zones"][at]["items"]):
        return None
    item = tray["zones"][at]["items"][index]
    if tray["layout"] == "order":
        if item["locked"]:
            return None
        where = sum(len(zone["items"]) for zone in tray["zones"][:at]) + index
        if choice.mark is None:
            choice.mark = where
        elif choice.mark == where:
            choice.mark = None
        else:
            choice.order[choice.mark], choice.order[where] = choice.order[where], choice.order[choice.mark]
            choice.mark = None
        return None
    if item["off"]:
        return None
    note = None
    if tray["layout"] == "areas":
        note = item["card"]["id"] if item["card"] else None
        if item["option"] in choice.chosen and choice.note != note:
            choice.note = note                     # another card of the area chosen already: that is the one to take
            return None
        choice.note = note
    _pick(request, choice, item["option"])
    # the settlement of a 过河拆桥 or a 顺手牵羊: the card clicked is the one to take, so where the area holds
    # several it goes down in the card place too, and one click is the whole settlement (2026-12-26, the user's
    # word: 选择拆对方装备卡时直接拆掉，不弹第二个窗再选一次同一张牌)
    if note is not None and settling_segment(request):
        where = segment_where(request, choice.chosen)
        if where["at"] is not None and f"card:{note}" in where["open"]:
            segment_pick(request, choice, f"card:{note}")
    # what the arrangement is besides the first answer is left for the pages to send as the requests come
    # (``tray_steps``: 观星, an area whose cards are several); a 段 is sent whole by 确定 -- but the settlement of
    # 过河拆桥 and 顺手牵羊 is one whose every place is the trick's own pick, and what its last pick completes is
    # sent at once (2026-12-22, the user's word: 在选择目标的牌后不需要点确定，直接生效; 取消 would mean nothing,
    # the trick being already on the table)
    if segment_of(request) is None:
        if request["max"] == 1:
            return plan(model, choice)["answer"]
    elif settling_segment(request):
        # the settlement is the person's whole asking: what its last pick completes is the answer, the 段's max
        # counting its places and not its answers
        return plan(model, choice)["answer"]
    return None


def click_tray_row(model: Mapping[str, Any], choice: Choice, zone_id: str) -> dict | None:
    """The clear part of a row of the tray that arranges was clicked: the marked card goes to the end of that row, the
    last of it to be drawn.  Nothing is answered at once."""
    request = model.get("request")
    if request is None or not waits_for_person(model) or choice.mark is None or choice.order is None:
        return None
    tray = tray_of(model, choice)
    if tray is None or tray["layout"] != "order" or zone_id not in ("top", "bottom"):
        return None
    card_id = choice.order[choice.mark]
    was_on_top = choice.mark < choice.split
    rest = [other for other in choice.order if other != card_id]
    if zone_id == "top":
        cut = choice.split - int(was_on_top)              # the end of the top row once the card is out of it
        choice.order = rest[:cut] + [card_id] + rest[cut:]
        choice.split += int(not was_on_top)
    else:
        choice.order = rest + [card_id]
        choice.split -= int(was_on_top)
    choice.mark = None
    return None


def click_card(model: Mapping[str, Any], choice: Choice, card_id: str) -> dict | None:
    """A card of the hand was clicked -- or one of mine on loan in its row (``loans_of``).  In a prompt its answer goes
    down or comes up.  In the play phase a card is what it is: what can be done with it without a skill is chosen, or,
    when only one skill can use it, that skill with it (several leave the choice to the buttons on the line).  While a
    skill chosen by its button stands, the card is chosen within it.  Nothing is answered at once: the key that confirms
    sends what is whole (``use``).  Until 2026-12-25 a trick that named every seat it is for by rule -- 万箭齐发, 南蛮入侵,
    桃园结义, 五谷丰登 -- was played the moment its card was clicked; the user's word of that day was that the click chose
    it and 「使用」 sent it, as for any other card, and the engine no longer says ``whole`` of an action."""
    request = model.get("request")
    if request is None or not waits_for_person(model):
        return None
    if request["kind"] == PROMPT:
        card = next((item for item in model["hand"] + loans_of(model) if item["id"] == card_id), None)
        if card is not None and card.get("option"):
            _pick(request, choice, card["option"])        # a 段 too: its place that is open takes it
        return None
    view = plan(model, choice)                         # puts the choice right, and says which cards can be clicked
    if card_id not in view["clickable"]:
        return None
    if choice.by_skill:
        choice.cards = cards_after(dict(request, actions=scope_of(request, choice)), choice.cards, card_id)
        choice.targets = []
    elif card_id in choice.cards:                       # clicked again: it comes up, and leaves the skill it led into
        choice.skill, choice.cards, choice.targets = None, [], []
    else:
        _card_down(model, choice, card_id)
        # the tricks that name every seat they are for by rule are used the moment the card is clicked (2026-12-31,
        # the user's word: 万箭齐发…它默认就是全体目标，不应该需要手动选择 -- as it was until 2026-12-25): no seat
        # is asked, and 使用 would send this very answer
        view = plan(model, choice)
        if not view["buttons"] and view["answer"] is not None and _whole_trick(model, view["answer"]):
            return view["answer"]
    return None


def _card_down(model: Mapping[str, Any], choice: Choice, card_id: str) -> None:
    """The play phase: the card ``card_id`` of the hand is put down as the one chosen -- what a click on a card that is
    not down does (``click_card``), and what a drag of one begins with (``drag_of``, ``drop_card``).  It is what it is:
    what can be done with it without a skill, or, when only one skill can use it, that skill with it -- a card two of
    them are used as one is not put down alone (``click_card`` looks that first).  What was down before gives way, the
    seats chosen with it included.  ``card_id`` is one of the cards that can be clicked now (``plan``'s ``clickable``)."""
    request = model["request"]
    view = plan(model, choice)                         # puts the choice right, and says in what order the skills stand
    own = [action for action in request["actions"] if card_id in cards_of(action) and of_the_hand(model, action)
           and len(cards_of(action)) == 1]           # a card two of them are used as one comes by its skill's button
    skills = [entry["id"] for entry in view["skills"]]
    choice.skill = None if any(not action["skill"] for action in own) else min(
        {action["skill"] for action in own}, key=skills.index)   # the first in the region, were there several
    choice.cards, choice.targets = [card_id], []


def click_seat(model: Mapping[str, Any], choice: Choice, seat_id: str) -> dict | None:
    """A seat's plate was clicked: in the play phase the seat is chosen for what is down, or let go; in a prompt the
    option that names the seat goes down or comes up -- and where the prompt takes one answer, the click is the
    answer (``answered_now``)."""
    request = model.get("request")
    if request is None or not waits_for_person(model):
        return None
    if request["kind"] == PROMPT:
        option = seat_option(request, choice, seat_id)
        if option is not None:
            if segment_of(request) is None and request["max"] == 1:
                return answered_now(model, choice, option["id"])
            _pick(request, choice, option["id"])
        return None
    view = plan(model, choice)                         # puts the choice right, and says which seats can be clicked
    if seat_id not in view["targetable"]:
        return None
    wanted = set(choice.cards)
    offering = [action for action in scope_of(request, choice) if set(cards_of(action)) == wanted]
    multi = max((action.get("most", 1) for action in offering), default=1)
    if seat_id in choice.targets:
        choice.targets = [other for other in choice.targets if other != seat_id]
    else:
        more = choice.targets + [seat_id]
        building = any(len(action["targets"]) > len(choice.targets) and set(action["targets"]) <= set(more)
                       for action in offering)
        if (not choice.targets or aimed_at(offering, more) or building
                or (multi > 1 and len(choice.targets) < multi)):
            choice.targets = more
        else:
            choice.targets = [seat_id]
    return None


def _pick(request: Mapping[str, Any], choice: Choice, option_id: str) -> None:
    """A prompt: an option was clicked.  It comes up when it was down; a prompt that takes several answers keeps
    what is down until it has that many (the one down longest gives way to the next); one that takes a single answer
    has it in place of the one that was down.  A 段 goes by its places (``segment_pick``)."""
    if option_id not in {option["id"] for option in request["options"]}:
        return
    if segment_of(request) is not None:
        segment_pick(request, choice, option_id)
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


def answered_now(model: Mapping[str, Any], choice: Choice, option_id: str) -> dict | None:
    """What a click on an answer that is a word comes to in a prompt that takes ONE answer: the answer itself.  A
    button on the line, a seat on its plate and a skill's own button are chosen the moment they are clicked and
    nothing is confirmed after them (2026-12-20, the user's word: 技能选项点击即生效，不应该有额外的点确定流程; until
    then the click only put the answer down and the key that confirmed sent it).

    None where the prompt takes several answers -- what one click means is then the player's to say, and the key
    sends them -- and where the click is not the whole answer: an arrangement of the tray (观星) goes down as
    before and is sent as its steps say.  The rest of an arrangement the click does begin is left to the pages
    (``queue`` of the plan, as the key that confirms leaves it).  A card of the hand is not a word: it goes down
    and comes up, and the key sends it (the cost of a skill is a card chosen and confirmed once, the user's word).
    A question (是否发动) has its yes down from the first: the key that confirms or a click on its button says yes,
    取消 says no."""
    request = model["request"]
    if request["max"] != 1 or segment_of(request) is not None:
        return None                                   # a 段 is sent whole by 确定, never by one click
    choice.chosen = [option_id]
    if choice.default is not None and choice.default != option_id:
        choice.default = None
    view = plan(model, choice)
    if view["answer"] != {"type": "choice", "ids": [option_id]}:
        return None
    return view["answer"]


def click_skill(model: Mapping[str, Any], choice: Choice, skill_id: str) -> dict | None:
    """A button of the region of skills was clicked.  In a prompt the skill's answer goes down or comes up -- and
    where the prompt takes one answer, the click is the answer (``answered_now``).  In the play phase the skill is
    chosen, and what it takes is clicked after it (a card of the hand, then the seats); one that takes nothing is
    played at once (苦肉), and one chosen already comes up."""
    request = model.get("request")
    if request is None or not waits_for_person(model):
        return None
    entry = next((item for item in skills_shown(model, choice) if item["id"] == skill_id), None)
    if entry is None or not entry["on"]:
        return None
    if request["kind"] == PROMPT:
        if segment_of(request) is None and request["max"] == 1:
            return answered_now(model, choice, entry["option"])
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
    """One of the buttons on the line was clicked: the answer of a prompt it stands for goes down or comes up -- and
    where the prompt takes one answer, the click is the answer (``answered_now``).  In the play phase the menu of
    kinds (王牌) is answered here: the kind goes down, and where nothing more is needed the click is the use."""
    request = model.get("request")
    if request is None or not waits_for_person(model):
        return None
    if request["kind"] == PLAY:
        if not button_id.startswith("as_kind:"):
            return None
        kind_id = button_id.split(":", 1)[1]
        if kind_id == _own_kind_of(model, set(choice.cards)):
            choice.skill, choice.by_skill = None, False      # its own kind: the plain use from here on
        choice.as_kind = kind_id
        view = plan(model, choice)
        if view["useOn"] and view["answer"] is not None and not view["targetable"]:
            return view["answer"]        # the 桃 or the 酒: whole at the click, as a prompt's one answer is
        return None
    if button_id not in {option["id"] for option in request["options"]}:
        return None
    if segment_of(request) is None and request["max"] == 1:
        return answered_now(model, choice, button_id)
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
    # a 段 is left whole at once, picks and all (2026-12-21, the rule of the 段: docs/PRESENTER.md, section 3); any
    # other prompt is declined only when nothing of it was chosen on purpose
    if view["decline"] is not None and (segment_of(model.get("request")) is not None
                                        or not (choice.chosen and choice.chosen != [choice.default])):
        return view["decline"]
    choice.cards, choice.skill, choice.targets = [], None, []
    choice.chosen, choice.default, choice.by_skill = [], None, False
    choice.as_kind = None
    choice.order, choice.mark, choice.note = None, None, None      # the arrangement of a tray starts over
    return None


# -- a card dragged -------------------------------------------------------------------------------------------------
#
# A card of the hand can be dragged to where it is used (2026-12-25, the user's word: 手牌使用拖动法使用).  A card whose use
# names no seat to choose -- a trick that is for everybody by rule, a card used on the person's own seat -- is let go on
# the middle of the table; a card that is for a seat chosen is let go on that seat's card.  Let go anywhere else, the
# drag is given up.  What a drag comes to is the choice a click would have made (``_card_down``, ``click_seat``), so the
# pages send what the key that confirms would; ``shark.js`` carries a copy of it.


TABLE = "table"
"""Where a dragged card of the hand is let go on the middle of the table (``drop_card``), where a seat is named by its id."""

WHOLE_TRICKS = ("arrows", "harvest", "barbarians", "peach_garden")
"""The tricks that name every seat they are for by rule -- 万箭齐发, 五谷丰登, 南蛮入侵, 桃园结义.  A click on the card
uses one at once (2026-12-31, the user's word): no seat is asked, and none of them has another way -- no recast, no
menu of kinds -- so the key that confirms says nothing here that the click has not done already."""


def _whole_trick(model: Mapping[str, Any], answer: Mapping[str, Any]) -> bool:
    """Whether the whole ``answer`` is the use of one of the ``WHOLE_TRICKS``: the whole action of the card alone
    (the menu of kinds standing, or a skill leading the card, is another way, and keeps the two steps)."""
    if answer.get("type") != "action" or answer.get("targets"):
        return False
    action = next((item for item in model["request"]["actions"] if item["id"] == answer["id"]), None)
    return (action is not None and not action["targets"] and action["card"] is not None
            and action["card"]["kind"] in WHOLE_TRICKS)


RESPONSES = {"flash", "kill", "negate", "peach"}
"""The categories of the options that answer by playing a card -- a 闪 for a 杀, a 杀 for a 决斗, a 无懈可击, a 桃 (what
``RESPONSES`` of ``engine/skills/rules.py`` names; the engine asks for 打出 with these).  What a drag of the hand answers in a
prompt of these (2026-12-26, the user's word: 响应出牌（如响应杀出闪，响应决斗出杀），也加上拖动功能。拖到牌桌松开即为打出).
A prompt of cost -- 弃置, 给, show -- is answered in the hand by the click and the key that confirms, as it was."""


def drag_of(model: Mapping[str, Any], choice: Choice, card_id: str) -> dict | None:
    """The card ``card_id`` of the hand is dragged: what letting it go comes to, by where.

    ``table`` is the answer it comes to on the middle of the table -- a use that names no seat to choose, or the person's
    own seat alone --, and None where a seat is to be chosen.  ``seats`` are the seats it can be let go on, each with
    what that comes to: the answer, or None where the seat is the first of two an action names (借刀杀人: who holds the
    weapon, then whom its 杀 is aimed at), which then stays chosen for the second to be clicked.

    In a prompt that asks for a card to be PLAYED in answer -- 响应杀出闪, 响应决斗出杀, the window of 无懈可击, a 桃
    for a dying seat (``RESPONSES``) -- the middle of the table is where the card is 打出: the answer is what the card's
    click answers, and there are no seats (2026-12-26, the user's word).  A prompt of cost is not one of these: it is
    answered in the hand by the click and the key that confirms, as it was.

    ``choice`` is not touched: what a drop comes to is tried on a copy of it.  None where the card cannot be dragged
    now: the request is not waited with for the person, the card is not one of the hand's that can be clicked, a skill
    chosen by its button stands (its cards are chosen within it and the key that confirms sends them), or the card's
    click offers the menu of kinds (王牌: nothing is answered while it stands)."""
    request = model.get("request")
    if request is None or not waits_for_person(model) or choice.by_skill:
        return None
    if card_id not in plan(model, choice)["clickable"]:
        return None
    if request["kind"] == PROMPT:
        return _drag_of_prompt(model, choice, card_id)
    trial = choice.copy()
    trial.as_kind = None                               # the drag is a way of its own: the menu of kinds is not behind it
    if choice.cards != [card_id]:
        _card_down(model, trial, card_id)
        view = plan(model, trial)
        if trial.cards != [card_id] or view["buttons"]:
            return None
        seats = []
        for seat_id in view["targetable"]:
            other = trial.copy()
            click_seat(model, other, seat_id)
            seats.append([seat_id, plan(model, other)["answer"]])
        return {"card": card_id, "table": _table_answer(model, trial), "seats": seats}
    # the card stands down already (it was clicked, or let go on the first of two seats): what letting it go on a
    # seat comes to is what a click on that seat comes to from the state as it stands (2027-01-01, the user's word
    # for PENDING 136: 拖到第一人时，和点击第一人应该逻辑效果一样 -- a drop names the second of 借刀杀人's two as a
    # click does, it does not begin again)
    view = plan(model, trial)
    seats = []
    for seat_id in view["targetable"]:
        other = trial.copy()
        click_seat(model, other, seat_id)
        seats.append([seat_id, plan(model, other)["answer"]])
    return {"card": card_id, "table": None, "seats": seats}


def _drag_of_prompt(model: Mapping[str, Any], choice: Choice, card_id: str) -> dict | None:
    """A prompt waits with (``drag_of``): what letting the card ``card_id`` of the hand come to -- None where this prompt is
    not one a drag answers.

    A drag answers what the card's click answers (``click_card`` puts the card's option down, the key that confirms sends it):
    it is offered where that option plays the card in answer (``RESPONSES``), where the card alone is a whole answer to the
    prompt (a prompt that takes more than the one card, a 段's places asked in their order, an arrangement of the tray that is
    several answers, are answered as they always were, by the click and the key that confirms), and where the card is one of
    the hand's -- a card of mine on loan in the row of the hand is answered by its click, as it was."""
    request = model["request"]
    if segment_of(request) is not None:
        return None
    piece = next((item for item in model["hand"] if item["id"] == card_id), None)
    if piece is None or not piece.get("option"):
        return None
    option = next((one for one in request["options"] if one["id"] == piece["option"]), None)
    if option is None or option["category"] not in RESPONSES:
        return None
    trial = choice.copy()
    _pick(request, trial, piece["option"])
    view = plan(model, trial)
    if view["answer"] is None or view["queue"]:
        return None
    return {"card": card_id, "table": view["answer"], "seats": []}


def _table_answer(model: Mapping[str, Any], trial: Choice) -> dict | None:
    """The play phase, ``trial`` a choice with a card of the hand down: what letting it go on the middle of the table
    comes to -- the card alone where its use names no seat, and with the person's own seat where it names that one
    (which is put down on ``trial``) --, and None where a seat other than the person's is to be chosen."""
    trial.targets = []
    view = plan(model, trial)
    if view["answer"] is None and model["me"] in view["targetable"]:
        trial.targets = [model["me"]]
        view = plan(model, trial)
    return view["answer"]


def drop_card(model: Mapping[str, Any], choice: Choice, card_id: str, where: str) -> dict | None:
    """The card ``card_id`` of the hand, dragged, was let go at ``where`` -- ``TABLE``, the middle of the table, or the
    id of a seat: what that comes to (2026-12-25, the user's words: 拖动到中间牌桌松开即使用 … 在合法目标上虚化时松开即为使用，
    其他位置松开视为放弃; 2026-12-26: 响应出牌也拖，拖到牌桌松开即为打出).

    Where the card can be used (``drag_of``), what is chosen becomes what a click on the card and a click on that seat
    would have made, and the answer is given where the choice is whole -- None where one seat more is to be clicked,
    which stays chosen with the card.  In a response prompt the middle of the table is the one place: the card's option
    goes down and the answer is given, as a click on the card and the key that confirms would have.  Anywhere else, and
    where the card cannot be dragged now, nothing is answered and nothing that was chosen before is touched."""
    drag = drag_of(model, choice, card_id)
    if drag is None:
        return None
    trial = choice.copy()
    if model["request"]["kind"] == PROMPT:
        if where != TABLE:
            return None
        piece = next(item for item in model["hand"] if item["id"] == card_id)
        _pick(model["request"], trial, piece["option"])
        choice.__dict__.update(trial.__dict__)
        return plan(model, choice)["answer"]
    trial.as_kind = None
    if choice.cards != [card_id]:
        _card_down(model, trial, card_id)              # the card stands down already: the drop is the seat's click
    if where == TABLE:
        if drag["table"] is None:
            return None
        _table_answer(model, trial)                    # puts the person's own seat down where the use is for it
    else:
        if where not in {seat_id for seat_id, _ in drag["seats"]}:
            return None
        click_seat(model, trial, where)
    choice.__dict__.update(trial.__dict__)
    return plan(model, choice)["answer"]


def followed(model: Mapping[str, Any], queue: list) -> dict | None:
    """The answer a page sends at once for the request waited with now, out of what the key that confirms left to send
    when a tray was several answers to the rules (``queue`` of a plan): None when nothing is left or the request is not
    the one the next of them is for.  The page sends it as it sends any answer and takes it off the queue."""
    request = model.get("request")
    if not queue or request is None or request["kind"] != PROMPT or request["prompt"] != queue[0]["prompt"]:
        return None
    return queue[0]["answer"]


def cards_down(model: Mapping[str, Any], choice: Choice) -> list[str]:
    """The cards of the hand that stand as down, from left to right: in the play phase those that were clicked; in a
    prompt those whose answer is down -- and the cards of mine on loan in the row of the hand whose answer is down."""
    request = model.get("request")
    if request is None or not waits_for_person(model):
        return []
    if request["kind"] == PLAY:
        return [card["id"] for card in model["hand"] if card["id"] in set(choice.cards)]
    return [card["id"] for card in model["hand"] + loans_of(model) if card.get("option") in set(choice.chosen)]


def waits_for_person(model: Mapping[str, Any]) -> bool:
    """Whether the model waits for something only the player can click: a play or a prompt of the seat shown, or
    the hero of the pick (``engine/draft.py``), which the seat shown answers alone.  A pause, a spectator's stop,
    the end of the game or another seat's turn are not."""
    request = model.get("request")
    return request is not None and request["kind"] in (PLAY, PROMPT, PICK) and request["seat"] == model["me"]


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
