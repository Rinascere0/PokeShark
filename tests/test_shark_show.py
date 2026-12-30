"""The battle's show (战斗演出, 2026-12-29): the kit of the user's design ``PokeShark_BattleFX`` as the theme carries it, and
what the web page's script plays for what the rules confirm (``shark.js``, its fourth part: ``Show``, ``BattleFx``,
``FieldFx``, ``FxSounds``; ``docs/PRESENTER.md``, 战斗演出).

- the kit: what stands in ``themes/<id>/art/fx/`` is what ``presenter.find_fx`` says -- 29 atlases of 12 frames, 8
  textures, 12 sounds --, and a file that is not there, or not the kit's, is not had (``tests/test_shark_serve.py``: what
  the server gives of it, and that its manifest is nobody's to fetch);
- the tables of the script (what is played for a card, a skill, a hero, a weather, a terrain) and every name the script
  itself plays name identifiers the data has and effects and sounds the manifest has -- never a word of a language;
- the bridge -- what is played at a stop of a game -- is run in node on the models of whole games played by the frozen
  computer (``tests/frozen_ai.py``), with a page of boxes that have no place: nothing of a blow before the rules tell it,
  one number for one blow and it says what was lost, none where nothing was lost, a dodge is no cut, a trick is shown on a
  seat when the rules put it there, a 无懈可击 takes back the declaration of the trick and nothing of its effect is shown,
  what is told once is told once, a model drawn again shows nothing anew, another game starts from nothing, the end of a
  game that is won is held for its show and one that is lost is not -- and every stop of the two games is pinned; and
  the branches the design names that those two do not reach, in four more games (a 闪电 judged twice, a 万箭齐发 its
  targets answer each way, a 决斗 answered four times, a 酒 used);
- what a blow is besides ordinary is read off the rules' own sentence of it (the engine's words), never off the card
  the stage happens to hold;
- the engine's arithmetic and the settings of the show are the script's own, run in node.

What the elements show is looked at in a headless browser, not tested (as everywhere in the web page's script).
node has to be on the PATH; without it everything but the kit is skipped.
"""
from __future__ import annotations

import json
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from pokeshark import pacing, presenter
from pokeshark.data import cards as card_data
from pokeshark.data import heroes as hero_data
from pokeshark.data.words import damage_kind_label
from pokeshark.engine import environment as environment_module
from pokeshark.engine.skills import SKILLS
from pokeshark.engine.skills.rules import NATURES
from pokeshark.presenter import Theme, codex_view, setup_form
from pokeshark.table import Table, TableSetup

from tests import frozen_ai
from tests.test_shark_presenter import walk

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "pokeshark" / "web" / "shark.js"
KIT = ROOT / "pokeshark" / "themes" / "sanguosha" / "art" / "fx"
PACK = KIT / "r2"
"""The second pack of the show (2026-12-29, the user's PokeShark_BattleFX_R2): a directory of its own under the kit."""
BASE_SEED = 20261207
DUEL = {"mode": "duel", "difficulty": "medium", "seed": BASE_SEED, "hero_pool": "standard"}
FIVE = {"mode": "five_player_identity", "difficulty": "medium", "seed": BASE_SEED, "hero_pool": "wild"}
"""The two games of the bridge: a duel of the standard heroes, lost (163 models) and a game of the wild kingdom, won (142)."""
MINUS = "\u2212"
AMOUNT = re.compile(r"[\u2212\-\u2013]\s*(\d+)")
"""How much a blow took, from what its cue says of it (``−2``) -- the show's own reading (``amountOf`` of ``shark.js``)"""
WORDS = re.compile(r"^(" + MINUS + r"\d+|\+\d+|无效|防止|护甲|无懈|跳过阶段|连续闪避|x\d+)$")
"""Every word the show writes over a seat: a loss, a recovery, a blow kept off it (and what kept it off), a 无懈可击, a
phase skipped, two dodges in a row, a run of blows (the design's 8) -- and nothing of its own"""
KILLS = ("sha", "sha_fire", "sha_thunder")
CUT = {"sha": "slash", "sha_fire": "fire", "sha_thunder": "thunder"}
KINDS = ("kill", "lightning", "duel", "skill")
"""Kinds of damage the rules have words for (``data/words.py``): what their blow is besides ordinary is in its sentence"""
SENTENCES = [f"张飞受到华佗造成的1点{NATURES[nature] + damage_kind_label(kind) if nature != 'normal' else damage_kind_label(kind)}伤害，体力降至2。"
             for nature in ("fire", "thunder", "normal") for kind in KINDS] + ["", None, "张飞受到华佗造成的1点杀伤害，护甲抵挡1点，体力降至2。"]
"""The rules' sentence of a blow, written as the engine writes it (``_damage_inner``): each kind of damage of fire, of
thunder and ordinary; then no sentence, nothing, and an ordinary one that its armour partly took"""
LIGHTNING = {"mode": "five_player_identity", "difficulty": "medium", "seed": 20261130, "hero_pool": "wild"}
ARROWS = {"mode": "five_player_identity", "difficulty": "medium", "seed": 20261102, "hero_pool": "standard"}
LONG_DUEL = {"mode": "duel", "difficulty": "medium", "seed": 20261101, "hero_pool": "standard"}
WINE = {"mode": "duel", "difficulty": "medium", "seed": 20261104, "hero_pool": "wild"}
"""Games of the frozen computer in which the branches the design names happen that the two games above do not reach
(``tmp/probe_lightning_seeds.py`` of the round's folder found the seeds): a 闪电 is judged twice -- passed on at the stop
787, striking at the 800 -- and a 酒 is used in the game of five; a 万箭齐发 that one target takes and three get out of; a
决斗 answered with three 杀; a 酒 used by me."""


def setUpModule():
    """The games the bridge reads are played by the computer of the starting point of the plan of the AI: what is held
    here is what the show makes of what the rules say, not the computer's play."""
    games = frozen_ai.fixed_games()
    games.start()
    unittest.addModuleCleanup(games.stop)


def _node():
    return shutil.which("node")


def png_size(path: Path) -> tuple[int, int]:
    """The size a PNG names in its first bytes (``IHDR``)."""
    return struct.unpack(">II", path.read_bytes()[16:24])


def amount(text: str) -> int | None:
    """How much a blow took as its cue says of it; None where it says no number."""
    found = AMOUNT.search(text or "")
    return int(found[1]) if found else None


def reel(setup: dict) -> list[dict]:
    """The models of a whole game from ``setup`` as a page is told it one after another (the computer answering, the pauses
    on; the last one has the end)."""
    theme = Theme.load()
    return [model for model, _, _ in walk(Table(TableSetup(**setup), presentation=True, pace=pacing.Pacer()), theme)]


def seats(model: dict) -> dict:
    return {seat["id"]: seat for seat in model["seats"]}


def new_lines(models: list[dict], index: int) -> list[dict]:
    """The lines of the log that came with the model at ``index``."""
    before = models[index - 1]["log"] if index else []
    upto = before[-1]["seq"] if before else 0
    return [line for line in models[index]["log"] if line["seq"] > upto]


def _shown(text: str) -> tuple[list[str], list[str]]:
    """A line of the tables below (``what is asked for | … / what is asked to be heard``) as ``(asked, heard)``."""
    parts = re.split(r"\s*/\s*", text.strip(), maxsplit=1)
    asked, heard = parts[0], parts[1] if len(parts) > 1 else ""
    return ([part.strip() for part in asked.split("|")] if asked.strip() else []), heard.split()


# ---- the kit ---------------------------------------------------------------------------------------------------------


class KitTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.theme = Theme.load()
        cls.kit = cls.theme.art["fx"]
        cls.manifest = json.loads((KIT / "manifest.json").read_text(encoding="utf-8"))

    def test_the_kit_is_what_stands_in_the_theme_s_fx_directory(self):
        """The kit as the user gave it (``~/poke/PokeShark_BattleFX``): every atlas is 4 columns and 3 rows of frames of
        256 x 256 -- 1024 x 768 in RGBA --, plays once, is blended ``lighter`` and points along +X; the textures are
        512 x 512 and the sounds mono 44.1 kHz of 16 bits (the design's sections 2, 7 and 9).  What the theme has of it is
        the kit's file with the address of each file in the place of its path."""
        self.assertIsNone(presenter.find_fx(None))
        self.assertEqual(self.kit, presenter.find_fx(self.theme.directory))
        self.assertEqual(sorted(self.kit), ["manifest", "r2", "sfx", "textures"])
        self.assertEqual((len(self.kit["manifest"]), len(self.kit["textures"]), len(self.kit["sfx"])), (29, 8, 12))
        self.assertEqual(sorted(self.kit["manifest"]), sorted(self.manifest))
        for effect_id, entry in self.kit["manifest"].items():
            with self.subTest(effect=effect_id):
                self.assertEqual(entry, {**self.manifest[effect_id], "file": f"art/fx/{self.manifest[effect_id]['file']}"})
                self.assertEqual({key: entry[key] for key in ("frameWidth", "frameHeight", "columns", "rows", "frames", "loop", "blend", "forwardAxis")},
                                 {"frameWidth": 256, "frameHeight": 256, "columns": 4, "rows": 3, "frames": 12, "loop": False,
                                  "blend": "lighter", "forwardAxis": "+X"})
                self.assertIn(entry["anchor"], ("target", "travel", "midpoint"))
                self.assertGreater(entry["durationMs"], 0)
                path = self.theme.art_path(entry["file"])
                self.assertEqual(path, KIT / self.manifest[effect_id]["file"])
                self.assertEqual(png_size(path), (1024, 768))
                self.assertEqual(path.read_bytes()[24:26], b"\x08\x06")            # 8 bits a sample, RGBA
        self.assertEqual(sorted(self.kit["textures"]), sorted(path.stem for path in (KIT / "textures").iterdir() if path.is_file()))
        self.assertEqual([png_size(self.theme.art_path(address)) for address in self.kit["textures"].values()], [(512, 512)] * 8)
        self.assertEqual(sorted(self.kit["sfx"]), sorted(path.stem for path in (KIT / "sfx").iterdir() if path.is_file()))
        for name, address in self.kit["sfx"].items():
            with self.subTest(sound=name):
                self.assertEqual(address, f"art/fx/sfx/{name}.wav")
                data = self.theme.art_path(address).read_bytes()
                self.assertEqual((data[:4], data[8:12]), (b"RIFF", b"WAVE"))
                self.assertEqual(struct.unpack("<HHIIHH", data[20:36]), (1, 1, 44100, 88200, 2, 16))   # PCM, mono, 44.1 kHz, 16 bits

    def test_the_second_pack_is_what_stands_in_the_theme_s_fx_r2_directory(self):
        """The second pack as the user gave it (``~/poke/PokeShark_BattleFX_R2``, 2026-12-29): a directory of its own under
        the first kit's, with a catalog of its own.  ``atlases`` -- 15, each 1024 x 768 in RGBA, 4 columns and 3 rows of
        frames of 256 x 256; by its ``kind`` one that plays once (5), one that loops (9) or the snowflakes (twelve styles,
        never an animation); blended ``lighter`` or -- what has to darken -- ``source-over`` --, ``textures`` (7, of the sizes
        the catalog names) and ``audio`` (7: mono 44.1 kHz of 16 bits).  What the theme has of it is the pack's file with the
        address of each file in the place of its path, under ``r2`` of the first kit, and the first kit's tables are as they
        were (the second pack's ``grass`` and ``mist`` do not replace the first kit's ``grass`` and ``fog``).  The catalog and
        the atlas table beside it are nobody's to fetch.  (That every frame keeps 16 px clear at its edges, that a loop's
        last frame leads back to its first, that what tiles has no seam and that every sample is as the catalog says was
        checked once on the day with the pack's own test, read as data: it needs Pillow and NumPy, which the suite does
        not.)"""
        pack, kit = self.kit["r2"], self.kit
        catalog = json.loads((PACK / "catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(pack), ["atlases", "sfx", "textures"])
        self.assertEqual((len(pack["atlases"]), len(pack["textures"]), len(pack["sfx"])), (15, 7, 7))
        for group, named in (("atlases", "atlases"), ("textures", "textures"), ("sfx", "audio")):
            self.assertEqual(sorted(pack[group]), sorted(catalog[named]))
            for item_id, entry in pack[group].items():
                with self.subTest(**{group: item_id}):
                    given = catalog[named][item_id]
                    self.assertEqual(entry, {**given, "file": f"art/fx/r2/{given['file']}"})
                    path = self.theme.art_path(entry["file"])
                    self.assertEqual(path, PACK / given["file"])
                    data = path.read_bytes()
                    if group == "sfx":
                        self.assertEqual((data[:4], data[8:12]), (b"RIFF", b"WAVE"))
                        self.assertEqual(struct.unpack("<HHIIHH", data[20:36]), (1, 1, 44100, 88200, 2, 16))   # PCM, mono, 44.1 kHz, 16 bits
                    else:
                        self.assertEqual(png_size(path), (1024, 768) if group == "atlases" else (given["width"], given["height"]))
                        self.assertEqual(data[24:26], b"\x08\x06")            # 8 bits a sample, RGBA
        atlases = pack["atlases"]
        self.assertEqual({name: entry["kind"] for name, entry in atlases.items() if entry["kind"] != "loop"},
                         {"chain_break": "once", "chain_lock": "once", "rock_strike": "once", "spike_strike": "once",
                          "toxic_strike": "once", "snowflakes": "variants"})
        self.assertEqual(sum(entry["kind"] == "loop" for entry in atlases.values()), 9)
        for name, entry in atlases.items():
            with self.subTest(atlas=name):
                self.assertEqual({key: entry[key] for key in ("width", "height", "frameWidth", "frameHeight", "columns", "rows", "frames", "anchor")},
                                 {"width": 1024, "height": 768, "frameWidth": 256, "frameHeight": 256, "columns": 4, "rows": 3, "frames": 12, "anchor": "target"})
                self.assertEqual(entry["loop"], entry["kind"] == "loop")
                self.assertIn(entry["blend"], ("lighter", "source-over"))
                self.assertEqual(len(entry["pivot"]), 2)
                if entry["kind"] == "variants":
                    self.assertEqual(entry["durationMs"], 0)               # a style is chosen, never a frame by time
                else:
                    self.assertGreater(entry["durationMs"], 0)
        self.assertEqual([name for name, entry in atlases.items() if entry["blend"] == "source-over"], ["haze"])
        self.assertEqual(sorted(name for name, entry in pack["textures"].items() if entry["blend"] == "source-over"),
                         ["chain_strip", "dust_cloud", "rain_clouds"])
        # no name is had twice where the two tables differ in what it is: an atlas of the second pack is not a texture of the first
        self.assertFalse(set(atlases) & set(kit["manifest"]))
        self.assertEqual(set(pack["textures"]) & set(kit["textures"]), {"grass"})
        self.assertEqual((len(kit["manifest"]), len(kit["textures"]), len(kit["sfx"])), (29, 8, 12))
        # what the pack says of itself is carried by the form, never asked for as a file
        self.assertIsNone(self.theme.art_path("art/fx/r2/catalog.json"))
        self.assertIsNone(self.theme.art_path("art/fx/r2/manifest.json"))
        self.assertIn("art/fx/r2/atlases/flame.png", self.theme.addresses())

    def test_a_theme_without_the_kit_or_with_a_broken_one_has_none_and_what_is_not_there_is_not_had(self):
        bare = Theme({"id": "x", "name": "x"})
        self.assertIsNone(bare.art["fx"])
        self.assertIsNone(presenter.fx_view(bare))
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            self.assertIsNone(presenter.find_fx(folder))                          # no art at all
            for group in ("atlases", "textures", "sfx"):
                (folder / "art" / "fx" / group).mkdir(parents=True)
            self.assertIsNone(presenter.find_fx(folder))                          # no manifest
            (folder / "art" / "fx" / "manifest.json").write_text("{not json", encoding="utf-8")
            self.assertIsNone(presenter.find_fx(folder))                          # a manifest that cannot be read
            head = (KIT / "atlases" / "slash.png").read_bytes()[:64]
            for name in ("fx/atlases/slash.png", "fx/textures/rain.png", "fx/sfx/impact.wav", "outside.png"):
                (folder / "art" / name).write_bytes(head)
            (folder / "art" / "fx" / "textures" / "notes.txt").write_text("not a texture", encoding="utf-8")
            (folder / "art" / "fx" / "manifest.json").write_text(json.dumps({
                "slash": {"file": "atlases/slash.png", "durationMs": 420},
                "fire": {"file": "atlases/nope.png"},                             # its atlas is not there
                "wind": {"file": "../outside.png"},                               # a file that is not the kit's
                "odd": "nothing", "none": {"file": 7}}), encoding="utf-8")
            self.assertEqual(presenter.find_fx(folder), {
                "manifest": {"slash": {"file": "art/fx/atlases/slash.png", "durationMs": 420}},
                "textures": {"rain": "art/fx/textures/rain.png"}, "sfx": {"impact": "art/fx/sfx/impact.wav"}})
            (folder / "art" / "fx" / "atlases" / "slash.png").unlink()
            self.assertIsNone(presenter.find_fx(folder))                          # nothing it can play: no kit

    def test_the_form_carries_the_kit_once_as_a_copy_and_no_model_does(self):
        form = setup_form(self.theme)
        self.assertEqual(form["fx"], self.kit)
        self.assertIsNot(form["fx"], self.kit)
        self.assertIsNot(form["fx"]["manifest"], self.kit["manifest"])
        form["fx"]["manifest"]["slash"]["durationMs"] = 1
        self.assertEqual(self.kit["manifest"]["slash"]["durationMs"], self.manifest["slash"]["durationMs"])
        form["fx"]["r2"]["atlases"]["flame"]["durationMs"] = 1
        self.assertEqual(self.kit["r2"]["atlases"]["flame"]["durationMs"], 600)
        self.assertIsNot(form["fx"]["r2"], self.kit["r2"])
        self.assertNotIn("fx", reel(DUEL)[0])
        self.assertNotIn("fx", self.theme.data)


# ---- the tables of the script ----------------------------------------------------------------------------------------


class TablesTests(unittest.TestCase):
    """What is played for what, by identifier: the tables the script carries and every name the script itself plays."""

    @classmethod
    def setUpClass(cls):
        if _node() is None:
            raise unittest.SkipTest("node is not on the PATH")
        cls.theme = Theme.load()
        cls.kit = cls.theme.art["fx"]
        cls.tables = _run({"tables": True, "sentences": SENTENCES})["tables"]

    def test_the_tables_name_what_the_data_has(self):
        tables = self.tables
        kinds = {kind.kind_id: kind for kind in card_data.CARD_KINDS}
        keys = ("cut", "duel", "self", "centre", "volley", "wave", "mark", "link", "aim", "tipsy", "landed", "over", "atEffect", "sound",
                "weather", "terrain", "hazard", "aura", "mist")
        """what a line of the table of the cards says (``Show`` reads nothing else of it)"""
        for kind_id, spec in tables["CARD_FX"].items():
            with self.subTest(card=kind_id):
                self.assertTrue(kind_id == "*" or kind_id in kinds, kind_id)
                self.assertLessEqual(set(spec), set(keys))
        # every card that is not an equipment has its line, the environments of the pack 万象天境 among them; 闪 and 无懈可击
        # have none: they are not declared, they answer
        self.assertEqual(set(kinds) - set(tables["CARD_FX"]),
                         {"shan", "negate"} | {kind_id for kind_id, kind in kinds.items() if kind.category == card_data.CardCategory.EQUIPMENT})
        for name, subtype in (("hazard", "hazard"), ("aura", "aura"), ("weather", "weather"), ("terrain", "terrain")):
            with self.subTest(slot=subtype):
                self.assertEqual(sorted(kind_id for kind_id, spec in tables["CARD_FX"].items() if name in spec),
                                 sorted(kind_id for kind_id, kind in kinds.items() if kind.subtype == subtype))
        self.assertEqual(sorted(tables["WEATHER_FX"]), sorted([*environment_module.VIRTUAL_WEATHERS] +
                                                              [kind_id for kind_id, kind in kinds.items() if kind.subtype == "weather"]))
        self.assertEqual(sorted(tables["TERRAIN_FX"]), sorted(kind_id for kind_id, kind in kinds.items() if kind.subtype == "terrain"))
        self.assertTrue(tables["SKILL_FX"])
        self.assertLessEqual(set(tables["SKILL_FX"]), {presenter.short(skill.id) for skill in SKILLS.values()})
        self.assertEqual({hero: sorted(style) for hero, style in tables["HERO_FX"].items()}, {
            "infernape": ["sparks"], "blaziken": ["sparks"], "medicham": ["before"], "clefable": ["before"],
            "shaymin": ["alpha", "flight"], "exeggutor": ["flight"], "greninja": ["before", "flight"], "landorus": ["flight"]})
        self.assertLessEqual(set(tables["HERO_FX"]), {hero.hero_id for hero in hero_data.HEROES})
        self.assertEqual(tables["KILLS"], list(KILLS))
        self.assertLessEqual(set(tables["KILLS"]), set(tables["DODGEABLE"]))
        self.assertLessEqual(set(tables["DODGEABLE"]), set(tables["GUARDED"]))
        self.assertLessEqual(set(tables["GUARDED"]), set(kinds))
        self.assertEqual(tables["PREVENT_WORDS"], ["\u65e0\u6548", "\u9632\u6b62"])
        self.assertEqual(tables["FX_MODES"], ["standard", "cinematic", "fast"])
        # what a blow is besides ordinary: the cards whose own blow is of fire or of thunder, and the words by which the
        # rules' own sentence of ANY blow says it (the engine's: a change there is red here)
        self.assertEqual(tables["KILL_NATURE"], {"sha_fire": "fire", "sha_thunder": "thunder", "fire_attack": "fire"})
        self.assertEqual(tables["NATURE_WORDS"], dict(NATURES))

    def test_what_a_blow_is_is_read_off_the_rules_own_sentence_of_it(self):
        """(the design's 3.2: 闪电 is the bolt from above when it strikes at its judgement)  The sentence the rules write
        for a blow names what it is besides ordinary -- as the engine writes it, word for word, for every kind of damage --;
        where it names nothing the blow is ordinary, and the card that dealt it says the rest (``Show.cut``)."""
        read = self.tables["natureOf"]
        self.assertEqual(len(read), len(SENTENCES))
        self.assertEqual(read, ["fire"] * len(KINDS) + ["thunder"] * len(KINDS) + [None] * (len(SENTENCES) - 2 * len(KINDS)))

    def test_what_is_played_is_in_the_kit(self):
        """Every effect of the tables and of the script's own code is in the manifest -- the first kit's or the second
        pack's (2026-12-29) --, every texture is one of the eight, and every sound the script asks for -- by its table or
        by its code -- is one of the twelve or one of the second pack's: a name the kit has not would be played nowhere,
        and nothing would say so."""
        tables, kit = self.tables, self.kit
        manifest, textures, sounds = set(kit["manifest"]), set(kit["textures"]), set(kit["sfx"])
        pack = kit["r2"]
        atlases, voices = manifest | set(pack["atlases"]), sounds | set(pack["sfx"])
        named = set()
        for spec in list(tables["CARD_FX"].values()) + list(tables["SKILL_FX"].values()):
            named.update(value for value in spec.values() if isinstance(value, str) and value not in sounds)
        for style in tables["HERO_FX"].values():
            named.update(style[name] for name in ("before", "flight") if name in style)
        self.assertLessEqual(named, atlases, sorted(named - atlases))
        self.assertEqual(set(tables["WEATHER_FX"].values()) | set(tables["TERRAIN_FX"].values()), textures)
        # every sound of the first kit has its volume, and no other is named -- but the iron chain's two of the second pack
        # (its other five -- the duel's fire and the weather's loops -- come with the fourth batch)
        self.assertEqual(set(tables["FX_SOUNDS"]), sounds | {"chain_lock", "chain_break", "duel_ignite"})
        self.assertLessEqual({"chain_lock", "chain_break"}, set(pack["sfx"]))
        self.assertTrue(all(0 < volume <= 0.5 for volume in tables["FX_SOUNDS"].values()))
        text = SCRIPT.read_text(encoding="utf-8")
        played = set(re.findall(r"\.(?:play|at|atMiddle)\((?:[^,()]+,\s*)?'([a-z_]+)'", text))
        self.assertLessEqual({"fire", "thunder", "impact", "negate", "victory", "faint"}, played)
        self.assertLessEqual(played, atlases, sorted(played - atlases))
        self.assertLessEqual({"chain_lock", "chain_break"}, set(played) & set(pack["atlases"]))
        self.assertEqual(set(re.findall(r"\.stroke\('([a-z_]+)'", text)), {"link", "ring", "sparks", "arc"})    # ``arc``: the chain's conduction
        heard = set(re.findall(r"\.sound\('([a-z_]+)'", text)) | set(re.findall(r"sound: '([a-z_]+)'", text))
        self.assertLessEqual(heard, voices, sorted(heard - voices))


DRIVER = r"""
'use strict';
require(process.argv[2]);                 // a classic script: it puts itself on the global
var PokeShark = globalThis.PokeShark, SHOW = PokeShark.show;

var BREATH = 1500;
/* how far the show's clock runs on between two stops of the bridge (no effect of the kit lasts longer) */
function named(job) {
    /* a job of the canvas over the table as a line: what is played, and the seat it is played on where it is one's.  A job
       that carries a sound says it (``!``: heard once as its first frame is drawn -- the burst that lands with a card on the
       pile), and the crosses of a recovery say how many they are (the second round) */
    var what = job.effect ? 'effect ' + job.effect : job.stroke ? 'stroke ' + job.stroke : job.text ? 'word ' + job.text
             : job.crosses ? 'crosses ' + SHOW.BattleFx.prototype.crossCount(job.crosses) : 'nothing';
    return what + (job.seat ? ' @' + job.seat : '') + (job.sound ? ' !' + job.sound : '');
}

function clientOf(kept, sent) {
    return new PokeShark.Client(function (message) { sent.push(message); }, {
        clock: {set: function () { return 1; }, clear: function () {}},
        store: {get: function (key) { return key in kept ? kept[key] : null; }, set: function (key, value) { kept[key] = String(value); }}
    });
}

function openOf(open) {
    return open ? {kind: open.kind, source: open.source, targets: open.targets.slice(), told: Object.assign({}, open.told)} : null;
}

function aged(front, ms) {
    /* what the canvas lets go as the show's clock runs on: a job lives its length (and its delay).  On a page the canvas
       does it as it draws; here nothing draws, and without it the jobs of every stop would pile up to the cap */
    front.jobs = front.jobs.filter(function (job) { job.age = (job.age || 0) + ms; return job.age < (job.duration || 500) + (job.delay || 0); });
}

// the bridge: the show of a page that has no place (no canvas, no card: nothing a browser lays out) reads the models of
// whole games, one after another, as ``drawGame`` gives them to it.  What is asked for at a stop is read off the show
// itself (``read``: whether it told the show anything at all): the jobs of the canvas over the table that began with that
// model, those taken back (by their tag), what it
// asked to be heard (a page lets its sound out from the first touch on: here every sound the kit has is heard) and what
// the use it holds open has been told of each of its seats.  Between two stops the show's clock runs on by a breath, longer
// than any effect lasts -- save after a stop the test holds (``hold``: a 无懈可击 answered while the trick's show is
// still in flight)
function bridge(test) {
    var kept = {}, sent = [], heard = [], client = clientOf(kept, sent);
    (test.settings || []).forEach(function (setting) { client.setShow(setting[0], setting[1]); });
    var page = {client: client, nodes: {}, plateOf: function () { return null; }, moves: function () { return test.moves !== false; },
                flows: function () { return false; }};
    var show = new SHOW.Show(page), out = [], telling = [false], tell = show.tell;
    show.sounds.play = function (name) { if (this.kit && this.kit.sfx[name]) heard.push(name); return false; };
    show.tell = function () { telling[0] = true; return tell.apply(this, arguments); };    // whether the model's news was read
    /* what a seat's card is asked to do (``act``: its class is decided here, wherever the page puts the card) and what
       banner is asked for: read off the show, as the jobs are */
    var moved = [], banners = [], act = show.act, banner = show.banner;
    show.act = function (id, kind) { moved.push(kind + ' @' + id); return act.apply(this, arguments); };
    show.banner = function (level, title, name) { banners.push(level + ' ' + title + (name ? ' (' + name + ')' : '')); return banner.apply(this, arguments); };
    client.take(Object.assign({v: 1, kind: 'form'}, test.form));
    (test.games || []).forEach(function (models, game) {
        if (game) client.game += 1;                        // another game begun (``Client.start`` counts the games)
        models.forEach(function (model, at) {
            var before = show.front.jobs.slice(), was = openOf(show.open), cards = model.stage.cards;
            telling[0] = false;
            client.take({v: 1, kind: 'table', view: model});
            show.draw();
            var step = {stop: at, read: telling[0], kind: model.stage.kind, card: cards.length ? cards[cards.length - 1].kind : null,
                        name: model.stage.name, actor: model.stage.actor, targets: model.stage.targets.slice(), text: model.stage.text,
                        outcome: (model.result || {}).outcome || null,
                        asked: show.front.jobs.filter(function (job) { return before.indexOf(job) < 0; }).map(named),
                        taken: before.filter(function (job) { return show.front.jobs.indexOf(job) < 0; }).map(named),
                        heard: heard.splice(0), held: !!show.held, open: openOf(show.open), wasOpen: was,
                        moved: moved.splice(0), banners: banners.splice(0)};
            if (test.again) {
                var once = show.front.jobs.slice();
                telling[0] = false;
                show.draw();                               // a model drawn again (a click, a resize): nothing anew
                step.again = show.front.jobs.filter(function (job) { return once.indexOf(job) < 0; }).map(named).concat(heard.splice(0), telling[0] ? ['told again'] : []);
            }
            if (!(test.hold || []).some(function (one) { return one === at; })) aged(show.front, BREATH);
            out.push(step);
        });
    });
    return {steps: out, kept: kept, sent: sent.length};
}

// a mission (使命技), on a show of its own with the kit: its lines while it goes on are bookkeeping and ask nothing (nor are
// they counted); its settling is the grand show where the rules' own line of it says it succeeded, a quiet word elsewhere;
// the same quiet word where its owner loses it for failing; nothing in 极速.  ``settled`` and ``missionFailed`` are called
// as ``changed`` calls them
function mission() {
    var kept = {}, heard = [], client = clientOf(kept, []);
    var page = {client: client, nodes: {}, plateOf: function () { return null; }, moves: function () { return true; }, flows: function () { return false; }};
    var show = new SHOW.Show(page), banners = [], asked = [];
    client.take(Object.assign({v: 1, kind: 'form'}, INPUT.form));
    show.draw();                                             // the page is at the set-up: the kit is given, nothing is shown
    show.banner = function (level, title, name) { banners.push(level + ' ' + title + (name ? ' (' + name + ')' : '')); return false; };
    show.at = function (id, effect) { asked.push('effect ' + effect + ' @' + id); return null; };
    show.sounds.play = function (name) { heard.push(name); return false; };
    var seats = {P1: {name: '雪米', skills: [['huiguang', '辉光', 'common'], ['ganen', '感恩', 'mission']]},
                 AI4: {name: '捷克罗姆', skills: [['lixiang', '理想', 'mission'], ['leiji', '雷击', 'common']]}};
    var out = {}, take = function () { return [banners.splice(0), heard.splice(0), asked.splice(0)]; };
    show.before = seats;
    show.lines([{kind: 'skill', text: '捷克罗姆发动理想，弃置一个“梦”标记（余1个）：使用牌'}, {kind: 'skill', text: '捷克罗姆发动雷击'}], seats);
    out.going = take().concat([Object.keys(show.figures.skills)]);
    client.model = {log: [{kind: 'skill', text: '雪米发动感恩，感恩：使命成功，减1点体力上限，获得【天恩】'}]};
    show.settled('P1', 'ganen', seats.P1);
    out.done = take();
    client.model = {log: [{kind: 'skill', text: '雪米发动感恩，感恩：使命失败，为滋养追加：若为红桃，其回复1点体力'}]};
    show.settled('P1', 'ganen', seats.P1);
    out.failed = take();
    show.missionFailed('AI4', 'lixiang', '理想');
    out.lost = take();
    show.state.mode = 'fast';
    show.missionFailed('AI4', 'lixiang', '理想');
    out.fast = take();
    return out;
}

// the engine, on a canvas that draws nothing and says yes to everything: what is drawn is read off the calls it makes
function engine() {
    var out = {}, calls = [], urls = [], fetched = [], decoding = true;
    function contextOf(canvas) {
        var held = {};
        return new Proxy({}, {
            get: function (target, name) {
                if (name === 'canvas') return canvas;
                if (name in target) return target[name];
                if (name === 'createRadialGradient' || name === 'createLinearGradient') return function () { return {addColorStop: function () {}}; };
                return function () {
                    if (name === 'arc' && arguments[2] < 0) throw new Error('The radius provided (' + arguments[2] + ') is negative.');   // as a browser does
                    if (name === 'drawImage' && !arguments[0]) throw new Error("Failed to execute 'drawImage' on 'CanvasRenderingContext2D': The provided value is not of type '(CSSImageValue or HTMLCanvasElement or HTMLImageElement or HTMLVideoElement or ImageBitmap or OffscreenCanvas or SVGImageElement or VideoFrame)'.");   // so does it
                    calls.push(String(name));
                    if (name === 'strokeText' || name === 'fillText') {
                        canvas.texts.push([name, arguments[0], Math.round(arguments[1] * 100) / 100, Math.round(arguments[2] * 100) / 100,
                                           held[name === 'fillText' ? 'fillStyle' : 'strokeStyle']]);
                    }
                };
            },
            set: function (target, name, value) { target[name] = value; held[name] = value; return true; }
        });
    }
    function canvasOf(width, height) {
        var canvas = {width: 0, height: 0, box: {left: 100, top: 50, width: width, height: height}, texts: []};
        canvas.getBoundingClientRect = function () { return this.box; };
        canvas.getContext = function () { return this.context || (this.context = contextOf(this)); };
        return canvas;
    }
    function state(extra) {
        return Object.assign({mode: 'standard', reduced: false, low: false, quality: 1, ambient: true, mute: false, shake: true, slow: 1,
                              font: 'x', field: {left: 100, top: 50, width: 948, height: 473}, stage: null, mine: null}, extra || {});
    }
    function count(name) { return calls.filter(function (one) { return one === name; }).length; }
    function wait(ms) { return new Promise(function (done) { setTimeout(done, ms); }); }
    function written(canvas) { return canvas.texts.splice(0).filter(function (one) { return one[0] === 'fillText'; }).map(function (one) { return one[3]; }); }
    function drawn(fx, time) { calls.length = 0; try { fx.draw(time); return count('arc'); } catch (error) { return 'thrown: ' + (error && error.message); } }
    var atlas = {durationMs: 400, frames: 12, columns: 4, frameWidth: 256, frameHeight: 256, blend: 'lighter'};
    var kit = {manifest: {slash: Object.assign({}, atlas, {file: 'art/fx/atlases/slash.png'}),
                           fire: Object.assign({}, atlas, {file: 'art/fx/atlases/fire.png', durationMs: 420})}};
    globalThis.Image = function () {
        var image = this;
        Object.defineProperty(image, 'src', {set: function (value) { urls.push(value); }});
        image.decode = function () { return decoding ? Promise.resolve() : new Promise(function () {}); };
    };

    // -- the canvas over the table
    var canvas = canvasOf(948, 473), fx = new SHOW.BattleFx(canvas, kit, '/art/', state()), at = {x: 300, y: 200};
    var small = function () { return {left: 0, top: 0, width: 40, height: 60}; };
    out.nothing = [fx.play('nope', {at: at}), fx.lost];                 // no such effect in the kit: nothing is asked for
    var fire = fx.play('fire', {at: at, tag: 'u1'}), number = fx.popup('\u22121', at);
    fx.draw(1000);
    out.first = [fx.jobs.length, fx.lost, canvas.texts.splice(0)];      // nothing of an effect has begun before its first frame
    out.size = [fx.sizeOf(1, null), fx.sizeOf(1, small), fx.sizeOf(1.5, null)];
    function layersOf(extra) {
        /* the canvas under the cards: rain comes, then the sun and a grassy terrain in its place -- what stands, how many
         * rings and motes a frame draws and whether the texture of what stands is copied in it, and whether another frame
         * is asked for once all three have stood for a while */
        var under = new SHOW.FieldFx(canvasOf(948, 473), {textures: {rain: 'art/fx/textures/rain.png', sun: 'art/fx/textures/sun.png', grass: 'art/fx/textures/grass.png'}},
                                     '/art/', state(extra));
        var names = function () { return under.layers.map(function (one) { return one.slot + ':' + one.kind; }).join(','); };
        var frame = function (time) { calls.length = 0; under.draw(time); return [count('arc'), count('drawImage')]; };
        under.set('rain_dance', null);
        var rain = [names(), frame(100), under.alive()];
        under.set('sunny_day', 'grassy_terrain');
        frame(300);
        var crossing = names();
        var last = frame(630);
        return [rain, crossing, [names(), last, under.busy()]];
    }
    return wait(5).then(function () {                                    // the atlas of the fire is here by now
        fx.draw(1100);
        out.begun = [fx.jobs.map(function (job) { return job.effect || job.text; }), fx.lost, count('drawImage')];
        out.rising = written(canvas);
        fx.cancel('u1');                                                 // what was tagged is taken back, and nothing else
        fx.draw(1400);
        out.taken = [fx.jobs.map(function (job) { return job.effect || job.text; }), count('drawImage')];
        out.rising = out.rising.concat(written(canvas));
        fx.draw(1700);
        out.over = fx.jobs.length;
        decoding = false;
        fx.play('slash', {at: at});                                      // its atlas is asked for and never comes
        fx.draw(2000);
        fx.draw(2250);
        out.waiting = [fx.jobs.length, fx.lost];
        out.wait = SHOW.FX_WAIT;
        Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, SHOW.FX_WAIT + 40);   // the wait is REAL time, whatever the show's clock (4x runs it four times as fast): it passes
        fx.draw(2260);
        out.dropped = [fx.jobs.length, fx.lost];                         // a quarter of a second past: dropped and counted
        fx.need('fire');
        fx.need('slash');
        out.atlases = urls.splice(0);                                    // each atlas is asked for once
        decoding = true;
        for (var index = 0; index < 14; index += 1) fx.play('fire', {at: at});
        out.cap = [fx.jobs.length, fx.lost];                             // at most twelve effects at once: the oldest two gave way
        // an effect that has BEGUN and whose atlas is let go of while it plays (a page short of memory keeps twelve: ``keep``)
        // ends there -- dropped and counted, never drawn without its picture, not asked for again
        fx.clear();
        fx.play('fire', {at: at});
        fx.draw(4000);
        var playing = [fx.jobs.length, fx.lost];
        delete fx.images.fire;
        fx.draw(4100);
        out.evicted = [playing, fx.jobs.length, fx.lost - playing[1], urls.length];
        fx.clear();
        for (index = 0; index < 14; index += 1) fx.popup('x' + index, at);
        out.words = [fx.jobs.length, fx.lost];                           // a number is never dropped for want of room
        fx.clear();
        out.cleared = fx.jobs.length;
        var quick = new SHOW.BattleFx(canvas, kit, '/art/', state({mode: 'fast'})), calm = new SHOW.BattleFx(canvas, kit, '/art/', state({reduced: true}));
        out.off = [quick.play('slash', {at: at}), quick.stroke('ring', {at: at}), quick.popup('\u22121', at).duration,
                   calm.play('slash', {at: at}), calm.stroke('ring', {at: at}), quick.jobs.length + calm.jobs.length];
        calm.popup('\u22121', at);
        calm.draw(1000);
        calm.draw(1300);
        out.standing = [calm.jobs.length, written(canvas)];
        var phone = new SHOW.BattleFx(canvasOf(390, 300), kit, '/art/', state({field: {left: 100, top: 50, width: 390, height: 300}}));
        var least = new SHOW.BattleFx(canvasOf(100, 100), kit, '/art/', state({field: {left: 100, top: 50, width: 100, height: 100}}));
        out.numbers = [fx.popup('\u22121', at).size, fx.popup('\u22121', at, {plate: small}).size, phone.sizeOf(1, null), phone.popup('\u22121', at).size,
                       least.sizeOf(1, null), least.popup('\u22121', at).size];

        // -- the canvas under the cards: the life of the table and the particles of the layers only where the field lives;
        //    what stands still wherever the dynamic field is on; nothing where it is off
        globalThis.document = {createElement: function () { return canvasOf(948, 473); }};
        out.under = {standard: layersOf(), fast: layersOf({mode: 'fast'}), still: layersOf({ambient: false}), calm: layersOf({reduced: true})};
        delete globalThis.document;

        // -- the sounds: none without a context; with one, two of a kind 70 ms apart at the least, six voices at once at
        //    most, none while muted; what cannot be read is not had and the rest still are
        var sounds = new SHOW.FxSounds('/art/', {sfx: {slash: 'art/fx/sfx/slash.wav', impact: 'art/fx/sfx/impact.wav', dodge: 'art/fx/sfx/dodge.wav',
                                                     broken: 'art/fx/sfx/broken.wav'}});
        var reads = 0, started = 0, sources = [];
        sounds.state = {mute: false};
        out.silent = sounds.play('slash');
        sounds.unlock();
        out.noContext = sounds.context;
        globalThis.AudioContext = function () {
            return {state: 'running', destination: {},
                    decodeAudioData: function (data, ok) { reads += 1; ok({duration: 0.3}); },
                    createBufferSource: function () { var source = {connect: function () {}, start: function () { started += 1; }};
                                                      source.end = function () { if (source.onended) source.onended(); }; sources.push(source); return source; },
                    createGain: function () { return {gain: {}, connect: function () {}}; }};
        };
        globalThis.fetch = function (url) {
            fetched.push(url);
            return Promise.resolve({arrayBuffer: function () {
                return url.indexOf('broken') >= 0 ? Promise.reject(new Error('not a sound')) : Promise.resolve(new ArrayBuffer(8));
            }});
        };
        sounds.unlock();
        out.asked = [sounds.play('slash'), sounds.play('slash'), sounds.play('impact'), sounds.play('nope'), sounds.play('broken')];
        return wait(20).then(function () {
            out.read = [reads, started, sounds.voices, sounds.played.slice(), fetched.slice()];
            out.voices = [];
            for (var index = 0; index < 6; index += 1) { sounds.last = {}; out.voices.push(sounds.play(index % 2 ? 'impact' : 'slash')); }
            return wait(20);
        }).then(function () {
            out.capped = [sounds.voices, sounds.played.length];
            sources.forEach(function (source) { source.end(); });
            out.ended = [sounds.voices, sounds.play('dodge')];
            return wait(75);
        }).then(function () {
            out.cooled = sounds.play('dodge');
            sounds.state.mute = true;
            out.muted = sounds.play('slash');
            sounds.state.mute = false;
            sounds.close();
            out.closed = [sounds.context, sounds.voices, sounds.play('slash')];
            var hushed = new SHOW.FxSounds('/art/', {sfx: {slash: 'art/fx/sfx/slash.wav'}});
            hushed.state = {mute: true};
            hushed.unlock();
            out.hushed = hushed.context;

            // -- a canvas of the field that has no size on the page (the table is not shown, or the page was closed and a frame
            //    was asked for still): nothing is drawn and nothing is thrown; in one of six pixels the rings that have a signed
            //    term never go under zero; a show asks for no frame, and draws nothing, while no game is on the table (the
            //    set-up, the draft, the end) -- the field is alive wherever the kit is --, and nothing at all once it is disposed
            var nowhere = new SHOW.FieldFx(canvasOf(0, 0), {textures: {}}, '/art/', state()), tiny = new SHOW.FieldFx(canvasOf(2, 2), {textures: {}}, '/art/', state());      /* two pixels wide: its third ring would be −0.06 at 1 s */
            nowhere.set(null, null);
            tiny.set(null, null);
            globalThis.document = {createElement: function () { return canvasOf(948, 473); }};      // what stands is drawn into a canvas of its own
            out.nowhere = [drawn(nowhere, 1000), drawn(tiny, 1000), drawn(tiny, 1000.4)];
            delete globalThis.document;
            var gone = new SHOW.Show({client: clientOf({}, []), nodes: {}, plateOf: function () { return null; }, moves: function () { return true; },
                                      flows: function () { return false; }});
            globalThis.requestAnimationFrame = function () { return 1; };
            globalThis.cancelAnimationFrame = function () {};
            var drew = 0;
            gone.front.draw = gone.back.draw = function () { drew += 1; };
            gone.client.screen = 'setup';
            gone.wake();
            var unset = gone.raf;                                           // the set-up: no game on the table
            gone.client.screen = 'game';
            gone.client.model = {draft: true};
            gone.wake();
            var drafting = gone.raf;                                        // the draft, on the table's screen
            gone.client.model = {};
            gone.wake();
            var awake = gone.raf;                                           // a game: a frame is asked for
            gone.tick(500);
            var inGame = drew;                                              // in the game both canvases are drawn
            drew = 0;
            gone.client.screen = 'end';                                     // and the page goes off the table before the next frame
            gone.tick(1000);
            gone.wake();
            var ended = [gone.raf, drew];
            gone.client.screen = 'game';
            gone.dispose();
            gone.wake();
            gone.tick(1500);
            out.disposed = [unset, drafting, awake, inGame, ended, gone.raf, drew];

            // -- nothing the show draws may stop the show: a frame that throws is given up -- what threw is let go (the jobs and
            //    the standing lines of the canvas over the table), it is said in the console three times at most and counted --,
            //    and a field that threw draws nothing more, and asks for no frame, until its layers are set again
            var sorry = new SHOW.Show({client: clientOf({}, []), nodes: {}, plateOf: function () { return null; }, moves: function () { return true; },
                                      flows: function () { return false; }}), said = [], whole = globalThis.console;
            globalThis.console = {error: function (text) { said.push(text); }};
            sorry.front.jobs = [{effect: 'fire'}];
            sorry.front.standing = [{}];
            sorry.front.draw = function () { throw new Error('The radius provided (-0.136792) is negative.'); };
            var fields = 0;
            sorry.back.draw = function () { fields += 1; };
            sorry.paint();
            var givenUp = [sorry.front.jobs.length, sorry.front.standing.length, sorry.faults, fields];
            sorry.paint();
            sorry.paint();
            sorry.paint();
            var counted = [sorry.faults, said.length];
            sorry.front.draw = function () {};
            sorry.back.draw = function () { throw new Error("Failed to execute 'drawImage' on 'CanvasRenderingContext2D'."); };
            sorry.paint();
            var field = [sorry.back.hushed, sorry.back.busy(), typeof SHOW.FieldFx.prototype.draw.call(sorry.back, 9)];   // the field's own draw: nothing
            sorry.back.set(null, null);
            globalThis.console = whole;
            out.givenUp = [givenUp, counted, said[0], field, sorry.back.hushed];
            return out;
        });
    });
}

function settings() {
    var out = {}, store = {}, kept = function (one) { return JSON.parse(JSON.stringify(one)); };
    function clientOf(held) {
        return new PokeShark.Client(function () {}, {clock: {set: function () { return 1; }, clear: function () {}},
                                                      store: {get: function (key) { return key in held ? held[key] : null; }, set: function (key, value) { held[key] = String(value); }}});
    }
    var fresh = clientOf(store);
    out.defaults = SHOW.readShowSettings(fresh);
    out.read = PokeShark.readShow(fresh);
    [['mode', 'cinematic'], ['ambient', false], ['shake', false], ['mute', true], ['nope', true], ['mode', 'grand'], ['ambient', false]].forEach(function (setting) {
        fresh.setShow(setting[0], setting[1]);
    });
    out.kept = kept(store);
    out.readAfter = PokeShark.readShow(fresh);
    var again = clientOf(store);
    out.readBack = SHOW.readShowSettings(again);
    again.setShow('ambient', false);
    again.setShow('mode', 'cinematic');
    out.keptTwice = kept(store);
    out.odd = SHOW.readShowSettings(clientOf({'pokeshark.settings.show_mode': 'grand', 'pokeshark.settings.show_ambient': '0', 'pokeshark.settings.show_mute': '1'}));
    return out;
}
"""

RUN = r"""
var INPUT = __CASES__;
var answer = {};
Promise.resolve().then(function () {
    if (INPUT.tables) answer.tables = {CARD_FX: SHOW.CARD_FX, SKILL_FX: SHOW.SKILL_FX, HERO_FX: SHOW.HERO_FX, WEATHER_FX: SHOW.WEATHER_FX,
                                       TERRAIN_FX: SHOW.TERRAIN_FX, GUARDED: SHOW.GUARDED, KILLS: SHOW.KILLS, DODGEABLE: SHOW.DODGEABLE,
                                       PREVENT_WORDS: SHOW.PREVENT_WORDS, FX_SOUNDS: SHOW.FX_SOUNDS, FX_MODES: SHOW.FX_MODES,
                                       KILL_NATURE: SHOW.KILL_NATURE, NATURE_WORDS: SHOW.NATURE_WORDS,
                                       natureOf: (INPUT.sentences || []).map(function (one) { return SHOW.natureOf(one); })};
    if (INPUT.bridge) answer.bridge = bridge(INPUT.bridge);
    if (INPUT.mission) answer.mission = mission();
    if (INPUT.engine) return engine().then(function (found) { answer.engine = found; });
}).then(function () {
    if (INPUT.settings) answer.settings = settings();
    /* the answer goes out whole before the process ends: on a pipe it is written in its own time */
    process.stdout.write(JSON.stringify(answer), function () { process.exit(0); });
}).catch(function (error) {
    console.error(error && error.stack || error);
    process.exit(1);
});
"""


def _program(cases: dict) -> str:
    return DRIVER + "\n" + RUN.replace("__CASES__", json.dumps(cases))


def _bytes(program: str) -> str:
    result = subprocess.run([_node(), "-", str(SCRIPT)], input=program, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240, encoding="utf-8")
    if result.returncode != 0:
        raise AssertionError("node failed:\n" + result.stderr[-4000:])
    return result.stdout


def _run(cases: dict) -> dict:
    return json.loads(_bytes(_program(cases)))

def _bridge(games: list[list[dict]], bare: bool = False, **options) -> dict:
    """The bridge of ``games`` as the driver reads them (``again``, ``hold``, ``moves``, ``settings``); ``bare``: the form
    of a theme that has no kit."""
    theme = Theme.load()
    form = {"form": dict(setup_form(theme), fx=None) if bare else setup_form(theme), "codex": codex_view(theme), "stats": None, "name": theme.name}
    return _run({"bridge": dict({"form": form, "games": games}, **options)})["bridge"]


# ---- the bridge, on whole games ----------------------------------------------------------------------------------------

DUEL_SHOWN = {
    # duel: 50 stops where anything is asked for or heard; everywhere else nothing
    2: 'effect thunder @P1 | effect impact @P1 | word −1 @P1 / thunder impact',
    5: 'effect wave @P1 / card_move',
    7: ' / slash',
    10: ' / card_move',
    11: 'effect moon @P1 | effect fog @P1 /',
    14: 'stroke ring /',
    15: 'word 跳过阶段 @P1 /',
    17: ' / card_move',
    20: 'effect slash @P1 | effect impact @P1 | word −1 @P1 / slash impact',
    26: ' / card_move',
    29: 'effect shatter !shatter /',
    32: ' / card_move',
    35: 'effect shatter !shatter /',
    38: ' / equip',
    46: ' / dodge',
    50: ' / card_move',
    52: 'effect wave @P1 / card_move',
    54: 'effect negate @P1 | word 无懈 @P1 / shield',
    58: ' / equip',
    64: ' / dodge',
    72: 'effect slash @AI1 | effect impact @AI1 | word −1 @AI1 / slash impact',
    75: ' / card_move',
    77: 'effect shatter !shatter /',
    82: 'effect shatter !shatter /',
    86: ' / heal',
    87: 'crosses 4 @AI1 | word +1 @AI1 /',
    89: ' / equip',
    94: ' / dodge',
    101: 'effect thunder @AI1 | effect impact @AI1 | word −1 @AI1 / thunder impact',
    104: ' / card_move',
    106: 'effect shatter !shatter /',
    110: 'effect card_summon @AI1 / card_move',
    113: ' / equip',
    117: 'effect thunder @P1 | effect impact @P1 | word −1 @P1 / thunder impact',
    124: 'effect fire @AI1 | effect impact @AI1 | word −1 @AI1 / fire impact',
    128: ' / card_move',
    132: 'effect slash @AI1 | effect impact @AI1 | word −1 @AI1 / slash impact',
    135: 'effect card_summon / card_move',
    140: ' / card_move',
    141: 'effect moon @AI1 | effect fog @AI1 /',
    143: 'stroke ring /',
    144: 'word 跳过阶段 @AI1 /',
    145: ' / card_move',
    148: ' / card_move',
    150: 'effect shatter !shatter /',
    154: ' / card_move',
    156: ' / equip',
    160: ' / card_move',
    161: 'effect duel @P1 | word −1 @P1 / impact',
    162: 'effect faint @P1 /',
}

FIVE_SHOWN = {
    # five: 54 stops where anything is asked for or heard; everywhere else nothing
    2: 'effect slash @AI4 | effect armor @AI4 | word 护甲 @AI4 / slash shield',
    5: ' / equip',
    8: ' / equip',
    11: ' / equip',
    15: 'effect slash @AI4 | effect impact @AI4 | word −1 @AI4 / slash impact',
    19: 'effect wave @AI2 | effect wave @P1 | effect wave @AI4 | effect wave @AI3 / card_move',
    21: ' / slash',
    23: 'effect negate @P1 | word 无懈 @P1 / shield',
    24: 'effect negate / shield',
    25: 'effect impact @P1 | word −1 @P1 / impact',
    26: 'effect negate @AI4 | word 无懈 @AI4 / shield',
    27: 'effect negate @AI3 | word 无效 @AI3 / shield',
    29: ' / card_move',
    30: 'effect duel @AI4 | word −1 @AI4 | word x2 @AI1 / impact',
    35: 'effect slash @P1 | effect impact @P1 | word −1 @P1 / slash impact',
    38: ' / equip',
    41: 'effect impact @P1 | word −1 @P1 / impact',
    44: ' / heal',
    45: 'crosses 4 @P1 | word +1 @P1 /',
    47: ' / heal',
    48: 'crosses 4 @P1 | word +1 @P1 /',
    50: 'effect card_summon @P1 / card_move',
    53: 'effect card_summon @P1 / card_move',
    57: 'effect fire @AI4 | effect impact @AI4 | word −1 @AI4 / fire impact',
    58: 'effect faint @AI4 /',
    60: 'effect card_summon @P1 / card_move',
    63: ' / card_move',
    64: 'effect duel @AI3 | word −1 @AI3 | word x2 @P1 / impact',
    68: 'effect fire @P1 /',
    70: ' / dodge',
    76: 'effect negate @AI3 | word 无效 @AI3 / shield',
    78: 'effect wave @AI2 | effect wave @P1 | effect wave @AI3 / card_move',
    79: 'effect impact @AI2 | word −1 @AI2 / impact',
    81: ' / slash',
    82: 'effect impact @AI3 | word −1 @AI3 | word x2 @AI1 / impact',
    87: ' / dodge',
    90: ' / equip',
    93: 'effect armor @AI2 / shield',
    96: 'effect fire @P1 /',
    98: ' / dodge',
    103: ' / card_move',
    104: 'effect shatter !shatter /',
    109: 'effect negate @AI3 | word 无效 @AI3 / shield',
    111: 'effect armor @AI2 / shield',
    114: 'effect slash @AI3 | effect impact @AI3 | stroke sparks @AI3 | word −1 @AI3 / slash impact',
    118: 'effect fire @P1 /',
    120: 'effect slash @AI2 | stroke sparks @AI2 | effect armor @AI2 | word 护甲 @AI2 / slash shield',
    123: ' / card_move',
    125: 'effect shatter !shatter /',
    132: 'effect negate @AI3 | word 无效 @AI3 / shield',
    134: ' / equip',
    137: 'effect armor @AI2 / shield',
    140: 'effect slash @AI3 | effect impact @AI3 | stroke sparks @AI3 | word −1 @AI3 / slash impact',
    141: 'effect faint @AI3 | effect victory / awaken',
}

BRANCH_SETUPS = {"lightning": LIGHTNING, "arrows": ARROWS, "duel": LONG_DUEL, "jiu": WINE}
"""The four games by the name of their branch (what the round's reel probe records)"""
BRANCH_SHOWN = {
    # the first and the last stop of the window, and every stop of the window where anything is asked for or heard
    "lightning": (787, 806, {
        787: 'stroke ring /',                                     # 猫头夜鹰 judges the 闪电 lying on it: not a spade 2 to 9
        788: 'effect fog @AI3 /',                                 # passed on: with the model that has it in the next seat's judgement area
        790: 'effect negate @P1 | word 无效 @P1 / shield',         # (the plain 杀 猫头夜鹰 uses on me next: my 藤甲 keeps it off)
        792: ' / equip',
        796: 'effect fury @AI2 /',                                # (猫头夜鹰 uses the 酒 it showed: its glow -- the kit has no sound for it)
        800: 'stroke ring /',                                     # 水晶灯火灵 judges it: a spade 2 to 9
        801: 'effect thunder @AI3 | effect impact @AI3 | word −1 @AI3 / thunder impact',   # the bolt from above, the burst, the number
        803: ' / heal',
        804: 'crosses 4 @AI3 | word +1 @AI3 /',
        806: ' / card_move'}),
    "arrows": (44, 58, {
        44: 'effect arrows | effect arrows | effect arrows | effect arrows / card_move',   # a flight to each of the four
        45: ' / dodge',
        46: 'effect impact @P1 | word −1 @P1 / impact',          # I have no 闪: the burst and the number
        47: ' / dodge',
        48: ' / dodge',
        51: 'stroke ring /',
        52: 'stroke ring /',
        54: 'effect card_summon @AI3 / card_move',
        57: 'effect wave @P1 | effect wave @AI1 | effect wave @AI4 | effect wave @AI2 / card_move',
        58: 'effect impact @P1 | word −1 @P1 / impact'}),
    "duel": (1102, 1114, {
        1102: ' / card_move',
        1105: ' / slash',                                        # 吕布's first 杀: nothing bursts (the picture shakes)
        1106: ' / slash',                                        # 华佗's first
        1107: ' / slash',                                        # 华佗's second
        1110: ' / slash',                                        # 吕布's second
        1111: 'effect duel @AI1 | word −1 @AI1 / impact'}),   # 华佗 has no third: the loser takes the blow
    "jiu": (969, 975, {
        969: 'effect fury @P1 /',
        975: ' / card_move'}),
}

STATE_SETUPS = {
    "turned": {"mode": "five_player_identity", "difficulty": "medium", "seed": 20261028, "hero_pool": "wild"},
    "pile": {"mode": "five_player_identity", "difficulty": "medium", "seed": 20261009, "hero_pool": "wild"},
    "transform": {"mode": "five_player_identity", "difficulty": "medium", "seed": 20261016,
                  "hero_pool": "wild+B00+E01+E02+E03+E04+E05"},
    "awaken": {"mode": "five_player_identity", "difficulty": "medium", "seed": 20261022, "hero_pool": "wild"},
    "limited": {"mode": "five_player_identity", "difficulty": "medium", "seed": 20261004, "hero_pool": "wild"},
    "mission": {"mode": "five_player_identity", "difficulty": "medium", "seed": 20260905, "hero_pool": "wild", "hero": "zekrom"},
}
"""Six more games of the frozen computer in which a state the design names changes (``tmp/probe_state_seeds.py`` and
``tmp/probe_mission_seeds.py`` of the round's folder found the seeds): 比克提尼's blow turns 沙漠蜻蜓's card over and
its skill turns it back; 袋龙's pile 气 grows; 狩猎凤蝶 becomes 索罗亚克; 烈焰猴's 猛火 wakes; 沙狱 and 不屈 are spent; 捷克罗姆's
mission 理想 is lost with a mark still on (my seat is 捷克罗姆's: ``hero`` of the set-up)."""
STATE_SHOWN = {
    # a game (or one of the two above), its windows, and every stop of them where anything is asked for; a line is
    # 'what is asked for on the canvas / what is heard ; what the seats' cards are asked to do ; what banners are asked for'
    "duel": (DUEL, [(1, 3), (45, 47), (86, 88)], {
        2: 'effect thunder @P1 | effect impact @P1 | word −1 @P1 / thunder impact ; stung @P1 ;',       # a blow: the card is asked to recoil
        46: ' / dodge ; dodging @AI1 ;',                                                                # a 闪: its picture moves, on the canvas (no job)
        86: ' / heal ; ;',
        87: 'crosses 4 @AI1 | word +1 @AI1 / ; ;'}),                                                    # vigour back: the crosses and the number; no motion
    "five": (FIVE, [(1, 3), (44, 46), (57, 59), (86, 88), (119, 121), (140, 141)], {
        2: 'effect slash @AI4 | effect armor @AI4 | word 护甲 @AI4 / slash shield ; stung @AI4 ;',
        44: ' / heal ; ;',
        45: 'crosses 4 @P1 | word +1 @P1 / ; ;',
        57: 'effect fire @AI4 | effect impact @AI4 | word −1 @AI4 / fire impact ; stung @AI4 ;',
        58: 'effect faint @AI4 / ; falling @AI4 ;',                                                    # the seat is down: its card falls
        87: ' / dodge ; dodging @AI1 ;',
        120: 'effect slash @AI2 | stroke sparks @AI2 | effect armor @AI2 | word 护甲 @AI2 / slash shield ; stung @AI2 ;',
        140: 'effect slash @AI3 | effect impact @AI3 | stroke sparks @AI3 | word −1 @AI3 / slash impact ; stung @AI3 ;',
        141: 'effect faint @AI3 | effect victory / awaken ; falling @AI3 ; grand 你赢了'}),
    "turned": (STATE_SETUPS["turned"], [(146, 148), (193, 195)], {
        147: 'effect fire @AI4 | effect impact @AI4 | word −1 @AI4 / fire impact ; stung @AI4 flipping @AI3 ;',
        194: ' / ; flipping @AI3 ;'}),
    "pile": (STATE_SETUPS["pile"], [(256, 258), (302, 304)], {
        256: ' / ; ; local 蓄气', 257: ' / ; ; local 蓄气', 258: ' / card_move ; ;',          # 258: a discard (the page's own flight is heard)
        302: ' / ; ; local 蓄气',
        303: ' / ; ; local 蓄气 / local 祈愿 / local 祈愿'}),
    "transform": (STATE_SETUPS["transform"], [(80, 84)], {
        80: ' / ; ; local 毒刺',
        82: 'effect impact @AI4 | word −1 @AI4 | word x2 @AI3 | effect awaken @AI3 / impact awaken ; stung @AI4 ; centre 大喊',
        83: 'effect impact @P1 | word −1 @P1 | word x3 @AI3 / impact ; stung @P1 ;',
        84: 'effect faint @P1 / ; falling @P1 ;'}),
    "awaken": (STATE_SETUPS["awaken"], [(69, 73)], {
        69: ' / card_move ; ;',
        70: 'effect duel @P1 | word −1 @P1 | word x2 @AI4 / impact ; stung @P1 ;',
        71: 'crosses 6 @P1 | word +3 @P1 | effect awaken @P1 / heal awaken ; ; local 绝处逢生 / grand 猛火 (烈焰猴)'}),      # +3 as its most grew: still a recovery, six crosses
    "limited": (STATE_SETUPS["limited"], [(92, 96), (103, 107)], {
        94: 'effect negate @AI2 | word 无效 @AI2 / shield ; ; centre 沙狱',
        96: ' / equip ; ;',
        105: ' / ; ; centre 不屈 / centre 不屈',
        106: ' / heal ; ;',
        107: 'crosses 4 @AI4 | word +1 @AI4 / ; ;'}),
    "mission": (STATE_SETUPS["mission"], [(502, 504)], {
        502: ' / card_move ; ;',
        503: ' / ; ; centre 理想 (使命未成)'}),
}
NOTHING = " / ; ; "
"""a stop where nothing is asked for"""


def _state(text: str) -> tuple[list[str], list[str], list[str], list[str]]:
    """A line of ``STATE_SHOWN`` as ``(asked, heard, moved, banners)``."""
    shown, moved, banners = (part.strip() for part in text.split(";"))
    asked, heard = _shown(shown)
    return asked, heard, re.findall(r"[a-z]+ @\w+", moved), [part.strip() for part in banners.split(" / ") if part.strip()]


def motions(steps: list[dict]) -> dict[str, int]:
    """How many times each motion was asked of a seat's card in a game."""
    counted: dict[str, int] = {}
    for step in steps:
        for one in step["moved"]:
            kind = one.split(" ")[0]
            counted[kind] = counted.get(kind, 0) + 1
    return counted


class BridgeTests(unittest.TestCase):
    """What the show makes of two whole games, stop by stop: ``asked`` is what began with that model, ``taken`` what was
    taken back (by its tag), ``heard`` what it asked to be heard."""

    @classmethod
    def setUpClass(cls):
        if _node() is None:
            raise unittest.SkipTest("node is not on the PATH")
        cls.duel, cls.five = reel(DUEL), reel(FIVE)
        cls.played = _bridge([cls.duel, cls.five], again=True)
        cls.steps = cls.played["steps"]
        cls.duel_steps, cls.five_steps = cls.steps[:len(cls.duel)], cls.steps[len(cls.duel):]

    def games(self):
        return (self.duel, self.duel_steps), (self.five, self.five_steps)

    @staticmethod
    def another(step: dict, before: dict | None) -> bool:
        """Whether the cue of the stage is another one than at the stop before (a pause that shows nothing in particular
        holds the last cue: it tells nothing anew)."""
        return before is None or any(step[key] != before[key] for key in ("kind", "actor", "targets", "text"))

    @staticmethod
    def words(step: dict) -> list[str]:
        return [name for name in step["asked"] if name.startswith("word ")]

    @staticmethod
    def effects(step: dict) -> list[str]:
        return [name for name in step["asked"] if name.startswith("effect ")]

    def test_what_is_played_at_every_stop_of_the_two_games(self):
        """Pinned, as the probe of the round printed it (``tmp/probe_show_expect.py`` of the round's folder): everything the
        show asks for and asks to be heard at every stop of the two games, and nothing at any other stop."""
        self.assertEqual((len(self.duel), len(self.five)), (163, 142))
        for models, steps, pinned in ((self.duel, self.duel_steps, DUEL_SHOWN), (self.five, self.five_steps, FIVE_SHOWN)):
            for step in steps:
                with self.subTest(stop=step["stop"], stops=len(steps)):
                    self.assertEqual((step["asked"], step["heard"]), _shown(pinned.get(step["stop"], "")))
            self.assertEqual([step["taken"] for step in steps if step["taken"]], [])

    def test_nothing_of_a_blow_is_shown_while_the_card_is_declared(self):
        """The cue ``play`` of a 杀 shows the card on its way and nothing of the blow: no burst, no number.  The cut comes
        with the cue ``damage``, by what the blow is -- three slashes, a fireball, a bolt from above --, with its burst on
        the seat that took it, and nothing else of a blow is played there."""
        declared, dealt = set(), set()
        for models, steps in self.games():
            for index, (model, step) in enumerate(zip(models, steps)):
                open_ = steps[index - 1]["open"] if index else None
                if step["kind"] == "play" and step["card"] in CUT and step["open"] and step["open"]["kind"] == step["card"]:
                    declared.add(step["card"])
                    with self.subTest(stop=step["stop"], card=step["card"]):
                        self.assertEqual([name for name in step["asked"] if "impact" in name or name.startswith("word " + MINUS)], [])
                        self.assertNotIn("impact", step["heard"])
                if step["kind"] == "damage" and self.another(step, steps[index - 1] if index else None) and open_ and open_["kind"] in CUT \
                        and amount(step["text"]) != 0:
                    kind = open_["kind"]
                    dealt.add(kind)
                    with self.subTest(stop=step["stop"], card=kind):
                        self.assertEqual([name for name in step["asked"] if name.startswith("effect ") and "@" not in name], [])
                        for target in step["targets"]:
                            self.assertEqual([name for name in step["asked"] if name.startswith("effect ") and name.endswith("@" + target)],
                                             [f"effect {CUT[kind]} @{target}", f"effect impact @{target}"])
                        self.assertEqual(step["heard"], ["slash" if kind == "sha" else kind[4:], "impact"])
        self.assertEqual((declared, dealt), (set(KILLS), set(KILLS)))

    def test_one_number_for_one_blow_and_it_says_what_was_lost(self):
        """Every blow is told once -- by the cue ``damage``, to each seat it is for -- and the number is what the cue says
        was lost (what really was, where the cue says no number).  Nowhere else does a number with a minus stand, save
        where vigour went with no blow dealt (失去体力), which neither of these games has."""
        blows = 0
        for models, steps in self.games():
            for index, (model, step) in enumerate(zip(models, steps)):
                numbers = [name for name in step["asked"] if name.startswith("word " + MINUS)]
                before = seats(models[index - 1]) if index else {}
                now = seats(model)
                if step["kind"] == "damage" and self.another(step, steps[index - 1] if index else None):
                    said = amount(step["text"])
                    self.assertIsNotNone(said, step["stop"])
                    blows += len(step["targets"])
                    self.assertEqual(numbers, sorted(f"word {MINUS}{said or max(1, before[target]['hp'] - now[target]['hp'])} @{target}"
                                                     for target in step["targets"] if said), step["stop"])
                else:
                    self.assertEqual(numbers, sorted(f"word {MINUS}{before[id]['hp'] - seat['hp']} @{id}" for id, seat in now.items()
                                                     if id in before and seat["hp"] < before[id]["hp"]), step["stop"])
        self.assertEqual(blows, 21)            # 8 in the duel, 13 in the game of five: two of them kept off entirely

    def test_a_blow_that_was_kept_off_shows_no_wound_and_says_what_kept_it(self):
        """Where the cue says nothing was lost (``−0``: the armour of the seat took the blow) no number stands and nothing
        bursts on the seat -- the design's 8: no ``−0``; the cut comes as for any blow, the armour shines, and the word says
        what kept it off.  Which one did is read off the rules' own sentence of the blow."""
        kept = [(game, model, step) for game, (models, steps) in zip(("duel", "five"), self.games())
                for model, step in zip(models, steps) if step["kind"] == "damage" and amount(step["text"]) == 0]
        self.assertEqual([(game, step["stop"]) for game, _, step in kept], [("five", 2), ("five", 120)])
        for game, model, step in kept:
            target, = step["targets"]
            with self.subTest(stop=step["stop"]):
                self.assertIn("护甲", model["stage"]["lines"][target])
                self.assertEqual([name for name in step["asked"] if "sparks" not in name],
                                 [f"effect slash @{target}", f"effect armor @{target}", f"word 护甲 @{target}"])
                self.assertEqual([name for name in step["asked"] if "sparks" in name], [f"stroke sparks @{target}"] if step["stop"] == 120 else [])
                self.assertEqual(step["heard"], ["slash", "shield"])
                self.assertEqual(step["open"]["told"][target], "spared")

    def test_a_dodge_is_a_dodge_and_no_cut(self):
        """A 闪 in answer to a 杀: the seat's card is asked to dodge and the sound of it -- no burst, no number, neither
        there nor until the use is over.  (Until the second round an effect stood over the seat with it; since then the show
        of a 闪 is its picture alone stepping aside on the canvas, which the bridge -- a page of no place -- cannot hold: what
        the copy does is ``tests/test_shark_show_r2.py``.)  A 杀 played in answer to a 南蛮入侵 is heard, and is no dodge."""
        for (models, steps), (dodges, answers) in zip(self.games(), ((3, 1), (3, 2))):
            seen = [0, 0]
            for index, step in enumerate(steps):
                open_ = step["wasOpen"]
                if (step["kind"] != "response" or not self.another(step, steps[index - 1] if index else None)
                        or not open_ or step["actor"] not in open_["targets"]):
                    continue
                if step["card"] == "shan":
                    seen[0] += 1
                    with self.subTest(stop=step["stop"]):
                        self.assertIn(open_["kind"], ("sha", "sha_fire", "sha_thunder", "arrows"))
                        self.assertEqual(self.effects(step), [])                       # nothing is played over the seat
                        self.assertIn(f"dodging @{step['actor']}", step["moved"])        # the picture alone steps aside
                        self.assertEqual(self.words(step), [])
                        self.assertEqual(step["heard"], ["dodge"])
                        self.assertEqual(step["open"]["told"][step["actor"]], "dodged")
                        after = steps[index + 1:]
                        over = next(at for at, one in enumerate(after) if one["kind"] == "result")
                        self.assertEqual([name for one in after[:over + 1] for name in one["asked"] if name.endswith("@" + step["actor"])], [])
                elif step["card"] in KILLS:
                    seen[1] += 1
                    with self.subTest(stop=step["stop"]):
                        self.assertFalse([name for name in step["asked"] if "dodge" in name or "impact" in name], step["asked"])
            self.assertEqual(seen, [dodges, answers])

    def test_a_trick_is_shown_on_a_seat_when_the_rules_put_it_there(self):
        """A delayed trick is nothing on the seat it is for while it is declared (the cue ``play``: the show waits for the
        rules -- a 无懈可击 may still keep it off); the moon and the fog of a 乐不思蜀 come with the model that has the card
        lying in that seat's judgement area, and with that model only."""
        lying, shown = set(), set()
        for game, (models, steps) in zip(("duel", "five"), self.games()):
            for index, (model, step) in enumerate(zip(models, steps)):
                before = {card["id"] for seat in (seats(models[index - 1]).values() if index else []) for card in seat["judge"]}
                for seat in model["seats"]:
                    for card in seat["judge"]:
                        if card["id"] not in before and card["kind"] in ("indulgence", "lightning", "bingliang"):
                            lying.add((game, step["stop"], seat["id"]))
                if any(name.startswith(("effect moon", "effect fog")) for name in step["asked"]):
                    shown.add((game, step["stop"]))
                    self.assertEqual(step["asked"], [name for name in step["asked"] if name.startswith(("effect moon", "effect fog"))])
                if step["kind"] == "play" and step["card"] in ("indulgence", "lightning", "bingliang"):
                    self.assertEqual(step["asked"], [], step["stop"])
        self.assertEqual(lying, {("duel", 11, "P1"), ("duel", 141, "AI1")})
        self.assertEqual(shown, {("duel", 11), ("duel", 141)})
        for stop, seat in ((11, "P1"), (141, "AI1")):
            self.assertEqual(self.duel_steps[stop]["asked"], [f"effect moon @{seat}", f"effect fog @{seat}"])

    def test_a_nullified_trick_shows_nothing_of_its_effect(self):
        """A 无懈可击 (duel 54, answered while the declaration's wave is still in flight): the barrier and the word at the
        seat it protects, the trick told of that seat, the wave taken back by its tag, and nothing of the trick on the seat
        after -- no burst, no number, its vigour where it was.  A 无懈可击 that answers a 无懈可击 (five 24) puts the trick
        on again: its barrier stands over the stage alone, what was told of the seat is untold, and the blow that follows
        is told as any other."""
        steps = _bridge([self.duel], hold=[52, 53])["steps"]
        self.assertEqual((steps[52]["asked"], steps[54]["taken"]), (["effect wave @P1"], ["effect wave @P1"]))
        self.assertEqual((steps[54]["asked"], steps[54]["heard"], steps[54]["open"]["told"]),
                         (["effect negate @P1", "word 无懈 @P1"], ["shield"], {"P1": "nullified"}))
        after = steps[55:]
        over = next(at for at, one in enumerate(after) if one["kind"] == "result")
        self.assertEqual([(one["asked"], one["heard"]) for one in after[:over + 1]], [([], [])] * (over + 1))
        self.assertEqual((after[over]["open"], after[over]["wasOpen"]["told"]), (None, {"P1": "nullified"}))
        self.assertEqual(len({seats(self.duel[at])["P1"]["hp"] for at in range(51, 57)}), 1)
        again = self.five_steps[24]
        self.assertEqual((again["asked"], again["wasOpen"]["told"], again["open"]["told"], again["open"]["targets"]),
                         (["effect negate"], {"AI2": "answered", "P1": "nullified"}, {"AI2": "answered"}, ["AI2", "P1", "AI4", "AI3"]))
        self.assertEqual(self.five_steps[25]["asked"], ["effect impact @P1", "word " + MINUS + "1 @P1"])

    def test_what_a_judgement_came_to_is_said_by_the_rules_and_never_guessed(self):
        """A card turned over on the stage (the cue ``judgement``): a ring goes out in the colour of what it came out.
        That a phase comes to be skipped stands with the model whose lines of the log say so -- never read off the card
        --, over the seat that was judged, and nowhere else."""
        rings, skipped = [], []
        for game, (models, steps) in zip(("duel", "five"), self.games()):
            judged = None
            for index, step in enumerate(steps):
                if step["kind"] == "judgement":
                    judged = step["actor"]
                    rings.append((game, step["stop"]))
                    self.assertEqual(step["asked"], ["stroke ring"])
                said = any(line["kind"] == "judgement" and "跳过" in line["text"] for line in new_lines(models, index))
                self.assertEqual([name for name in step["asked"] if "跳过" in name], [f"word 跳过阶段 @{judged}"] if said else [],
                                 (game, step["stop"]))
                if said:
                    skipped.append((game, step["stop"], judged))
        self.assertEqual((rings, skipped), ([("duel", 14), ("duel", 143)], [("duel", 15, "P1"), ("duel", 144, "AI1")]))

    def test_the_end_of_a_game_that_is_won_is_held_for_its_show_and_one_that_is_lost_is_not(self):
        """(the design's 8) Won: with the model that has the end the victory plays over the middle of the table and the end
        is held back until it was seen.  Lost: the table stays quiet -- my seat falls, no flash, nothing held."""
        duel, five = self.duel_steps[-1], self.five_steps[-1]
        self.assertEqual((self.duel[-1]["result"]["outcome"], duel["outcome"], duel["held"], duel["asked"], duel["heard"]),
                         ("loss", "loss", False, ["effect faint @P1"], []))
        self.assertEqual((self.five[-1]["result"]["outcome"], five["outcome"], five["held"], five["asked"], five["heard"]),
                         ("win", "win", True, ["effect faint @AI3", "effect victory"], ["awaken"]))
        self.assertEqual([step["held"] for step in self.steps], [False] * (len(self.steps) - 1) + [True])
        for _, steps in self.games():
            self.assertTrue(all(step["outcome"] is None for step in steps[:-1]), "the end stands on the last model alone")

    def test_a_model_drawn_again_shows_nothing_anew_and_another_game_starts_from_nothing(self):
        """The first model of each game is read without the one before it (another game starts from nothing).  A model the
        page is given again -- the pauses of a cue outlast its events, so every third stop or so repeats the model before
        -- is not read again: nothing is asked for and nothing heard; and a model drawn a second time (a click, a resize)
        likewise."""
        self.assertEqual([step for step in self.steps if step["again"]], [])
        repeated = []
        for models, steps in self.games():
            for index, (model, step) in enumerate(zip(models, steps)):
                again = index > 0 and model["seq"] == models[index - 1]["seq"]
                self.assertEqual(step["read"], index > 0 and not again, step["stop"])
                if again:                                   # given again by the wire: the pauses of a cue outlast its events
                    repeated.append(step["stop"])
                    self.assertEqual((step["asked"], step["heard"]), ([], []), step["stop"])
        self.assertEqual((len(repeated), repeated[:6]), (81, [4, 9, 12, 22, 25, 27]))
        self.assertEqual(self.played["sent"], 0)

    def test_every_word_over_a_seat_is_one_of_the_show_s_own(self):
        words = {name[5:].split(" @")[0] for step in self.steps for name in self.words(step)}
        self.assertEqual(words, {MINUS + "1", "+1", "x2", "护甲", "无效", "无懈", "跳过阶段"})
        self.assertTrue(all(WORDS.match(word) for word in words))

    def test_a_theme_without_the_kit_shows_the_game_as_it_did_without_it(self):
        """The form of a theme that has no kit: the numbers and the words stand as they do with it, and nothing else -- no
        effect, no stroke, no sound, and no banner to hold the end for."""
        steps = _bridge([self.duel, self.five], bare=True)["steps"]
        self.assertEqual([name for step in steps for name in step["asked"]], [name for step in self.steps for name in self.words(step)])
        self.assertEqual([step["heard"] for step in steps if step["heard"]], [])
        self.assertFalse(any(step["held"] for step in steps))

    def test_in_极速_and_where_nothing_is_to_move_only_what_says_how_an_action_came_out_stands(self):
        """(the design's 10) 极速 and reduced motion: a blow on me (2) and a phase skipped (15) -- the numbers and the words
        only, with the sounds; no effect, no stroke, and nothing held at a victory."""
        for options in ({"settings": [["mode", "fast"]]}, {"moves": False}):
            steps = _bridge([self.duel[:16]], **options)["steps"]
            self.assertEqual({step["stop"]: (step["asked"], step["heard"]) for step in steps if step["asked"] or step["heard"]}, {
                2: (["word " + MINUS + "1 @P1"], ["thunder", "impact"]), 5: ([], ["card_move"]), 7: ([], ["slash"]),
                10: ([], ["card_move"]), 15: (["word 跳过阶段 @P1"], [])}, options)
        for options in ({"settings": [["mode", "fast"]]}, {"moves": False}):
            self.assertFalse(any(step["held"] for step in _bridge([self.five], **options)["steps"]), options)

    def test_the_branches_the_design_names_that_the_two_games_do_not_reach(self):
        """(the design's 3.1, 3.2 and its list of acceptance; the games of ``BRANCH_SHOWN``, their seeds found by the probe
        of the round's folder)  Pinned as ``tmp/probe_show_branches.py`` printed it.  A 闪电 is nothing on the seat it
        lies on but a breath of fog until it is judged: passed on, it is the fog over the next seat and no blow; striking,
        it is the bolt from above with the burst and the number -- read off the rules' own sentence of the blow (雷属性),
        for no use is open turns after the card was laid on the seat and the stage holds another card.  A 万箭齐发: a
        flight to every target, and each comes out as the rules say of it alone.  A 决斗 (the second round's spec, 3.4): every
        杀 answered asks for nothing on the canvas -- no star between the two --, and the one left without it takes ONE blow: the
        kit's golden star on its own card, the general burst not added.  A 酒: its glow over the seat that used it."""
        for name, (first, last, pinned) in BRANCH_SHOWN.items():
            models = reel(BRANCH_SETUPS[name])
            steps = _bridge([models])["steps"][first:last + 1]
            for step in steps:
                with self.subTest(branch=name, stop=step["stop"]):
                    self.assertEqual((step["asked"], step["heard"]), _shown(pinned.get(step["stop"], "")))
            self.assertEqual([step["taken"] for step in steps if step["taken"]], [], name)
            if name == "lightning":
                judged = lambda at: [seat["id"] for seat in models[at]["seats"] if any(card["kind"] == "lightning" for card in seat["judge"])]
                self.assertEqual([judged(at) for at in (787, 788, 800, 801)], [["AI2"], ["AI3"], ["AI3"], []])
                self.assertEqual([line["text"] for line in models[788]["log"][-1:]], ["闪电传给水晶灯火灵。"])
                self.assertEqual([(step["stop"], step["targets"]) for step in steps if step["kind"] == "damage"], [(801, ["AI3"])])
                strike = models[801]["stage"]
                self.assertEqual((strike["actor"], [card["kind"] for card in strike["cards"]]), (None, ["dismantle"]))   # not what dealt it
                self.assertEqual(strike["lines"], {"AI3": "受到无来源造成的1点雷属性闪电伤害，体力降至3。"})
                self.assertEqual((steps[801 - first]["asked"], steps[801 - first]["heard"]),
                                 (["effect thunder @AI3", "effect impact @AI3", "word " + MINUS + "1 @AI3"], ["thunder", "impact"]))
            elif name == "arrows":
                self.assertEqual(steps[44 - first]["targets"], ["AI3", "P1", "AI1", "AI4"])
                self.assertEqual(steps[49 - first]["wasOpen"]["told"], {"AI3": "dodged", "P1": "struck", "AI1": "dodged", "AI4": "dodged"})
                for at in (45, 47, 48):
                    self.assertEqual(self.words(steps[at - first]), [], at)              # a dodge is no number
                self.assertEqual(self.words(steps[46 - first]), ["word " + MINUS + "1 @P1"])
            elif name == "duel":
                self.assertEqual([(step["stop"], step["actor"], step["heard"]) for step in steps if step["kind"] == "response" and step["read"]],
                                 [(1105, "P1", ["slash"]), (1106, "AI1", ["slash"]), (1107, "AI1", ["slash"]), (1108, "AI1", []),
                                  (1110, "P1", ["slash"])])          # 1108: the pause that brings the line of 华佗's second, nothing anew
                self.assertEqual(steps[1111 - first]["open"]["told"], {"P1": "answered", "AI1": "struck"})
            elif name == "jiu":
                self.assertEqual((steps[969 - first]["name"], steps[969 - first]["targets"], steps[969 - first]["open"]["kind"]),
                                 ("酒", [], "jiu"))

    def test_the_states_of_a_seat_and_what_its_card_and_the_banner_are_asked_to_do(self):
        """(the design's 4, its 5 and its list of 12; the games of ``STATE_SHOWN``, their seeds found by the probes of the
        round's folder)  Pinned as ``tmp/probe_show_states.py`` printed it: at every stop of the windows what is asked for
        on the canvas, what is heard, what motion the card of a seat is asked for (``Show.act``: the class it will wear is
        decided there -- in the bridge the page has no places, so a lunge and a recoil, which need the way from one card to
        another, fall back to ``stung``: lit and not moved) and what banner is asked for, with its small line.  A card is
        turned over and back as the rules turn it; a pile that grows asks nothing at the standard level and a mote at the
        immersive; a hero that changes comes in light; an awaken skill the grand banner; a limited one the banner of the
        middle.  A mission shows nothing while it goes on (its lines are its bookkeeping) and a quiet word when it is lost
        for failing."""
        for name, (setup, windows, pinned) in STATE_SHOWN.items():
            models = reel(setup)
            steps = _bridge([models])["steps"]
            for first, last in windows:
                for step in steps[first:last + 1]:
                    with self.subTest(game=name, stop=step["stop"]):
                        self.assertEqual((step["asked"], step["heard"], step["moved"], step["banners"]), _state(pinned.get(step["stop"], NOTHING)))
            self.assertEqual([step["taken"] for step in steps if step["taken"]], [], name)
            seat = lambda at, who: next(seat for seat in models[at]["seats"] if seat["id"] == who)   # noqa: E731
            banners = [(step["stop"], " / ".join(step["banners"])) for step in steps if step["banners"]]
            if name == "duel":
                self.assertEqual(motions(steps), {"stung": 8, "dodging": 3, "falling": 1})
                self.assertEqual(banners[:4], [(13, "local 制衡"), (23, "local 制衡"), (26, "local 奇袭"), (32, "local 奇袭")])
            elif name == "five":
                self.assertEqual(motions(steps), {"stung": 13, "falling": 2, "dodging": 3})
                self.assertEqual(banners[:4], [(19, "local 专爱"), (29, "local 专爱"), (41, "centre 时律 / local 厚脂"),
                                               (68, "local 升拳 / local 升拳")])
            elif name == "turned":
                self.assertEqual([seat(at, "AI3")["turned"] for at in (146, 147, 193, 194)], [False, True, True, False])
                self.assertEqual(motions(steps), {"dodging": 13, "stung": 21, "falling": 2, "flipping": 2})
            elif name == "pile":
                breath = lambda at: len(next(pile for pile in seat(at, "P1")["piles"] if pile["name"] == "气")["cards"])   # noqa: E731
                self.assertEqual([breath(at) for at in (256, 257, 302, 303)], [1, 2, 2, 3])
                self.assertEqual([(step["stop"], step["asked"]) for step in _bridge([models], settings=[["mode", "cinematic"]])["steps"]
                                  if step["stop"] in (257, 303) and step["asked"]], [(257, ["effect card_summon @P1"]), (303, ["effect card_summon @P1"])])
            elif name == "transform":
                self.assertEqual([seat(at, "AI3")["hero"]["name"] for at in (81, 82)], ["狩猎凤蝶", "索罗亚克"])
            elif name == "awaken":
                spent = lambda at: [skill["id"] for skill in seat(at, "P1")["hero"]["skills"] if skill["spent"]]   # noqa: E731
                self.assertEqual((spent(70), spent(71)), ([], ["menghuo"]))
                self.assertEqual([(step["stop"], " / ".join(step["banners"])) for step in steps if any("理想" in one for one in step["banners"])],
                                 [(109, "centre 理想 (使命未成)")])
                self.assertEqual(sum(1 for model in models for line in model["log"] if line["kind"] == "skill" and "理想" in line["text"]), 9)
            elif name == "limited":
                spent = lambda at, who: [skill["id"] for skill in seat(at, who)["hero"]["skills"] if skill["spent"]]   # noqa: E731
                self.assertEqual((spent(93, "AI2"), spent(94, "AI2"), spent(104, "AI4"), spent(105, "AI4")),
                                 ([], ["shayu"], [], ["buqu"]))
            elif name == "mission":
                self.assertEqual([(step["stop"], " / ".join(step["banners"])) for step in steps if any("理想" in one for one in step["banners"])],
                                 [(503, "centre 理想 (使命未成)")])
                self.assertEqual([("lixiang" in [skill["id"] for skill in seat(at, "P1")["hero"]["skills"]]) for at in (502, 503)], [True, False])
                self.assertEqual(sum(1 for model in models for line in model["log"] if line["kind"] == "skill" and "理想" in line["text"]), 25)


class EngineTests(unittest.TestCase):

    def test_the_engine(self):
        if _node() is None:
            self.skipTest("node is not on the PATH")
        out = _run({"engine": True})["engine"]
        # an effect the kit has not is not asked for; nothing of an effect has begun before its first frame, while the
        # number is written from its first -- with a dark rim under it, never the colour alone
        self.assertEqual(out["nothing"], [None, 0])
        self.assertEqual(out["first"], [2, 0, [["strokeText", "−1", 200, 138, "#152720"], ["fillText", "−1", 200, 138, "#ff9876"]]])
        # an effect is drawn about half the short side of the field (230 at most), and at most 1.75 times the long side of
        # the card it is played on
        self.assertEqual(out["size"], [230, 105, 345])
        # the atlas of the fire has come: it begins with the next frame; the number rises 42 px as it goes
        self.assertEqual((out["begun"], out["rising"], out["over"]), ([["fire", "−1"], 0, 1], [125.17, 100.67], 0))
        # what was tagged is taken back -- and nothing else
        self.assertEqual((out["taken"], out["cleared"]), ([["−1"], 1], 0))
        # an effect whose atlas does not come within a quarter of a second is dropped and counted; each atlas is asked for once
        self.assertEqual((out["wait"], out["waiting"], out["dropped"]), (250, [1, 0], [0, 1]))   # 250 ms of real time
        self.assertEqual(out["atlases"], ["/art/art/fx/atlases/fire.png", "/art/art/fx/atlases/slash.png"])
        # at most twelve effects at once, the oldest giving way; a number never gives way for want of room
        # (lost 3 -> 4 in between: the effect whose atlas was let go of, read just below)
        self.assertEqual((out["cap"], out["words"]), ([12, 3], [14, 4]))
        # 极速 and reduced motion: no effect and no stroke; in 极速 a number is gone in a fifth of a second, where nothing
        # is to move it stands
        self.assertEqual(out["off"], [None, None, 200, None, None, 1])
        self.assertEqual(out["standing"], [1, [138, 138]])
        # the numbers keep the design's size on a desk's field, and shrink with the field and with the card, never under
        # 14 px (the design's 1.1: by the table's container, never a fixed size of the screen)
        self.assertEqual(out["numbers"], [30, 14, 150, 20, 64, 14])
        # the canvas under the cards: what stands crossfades; the life of the table and the particles of a weather or a
        # terrain are drawn only where the field lives, the still texture wherever the dynamic field is on, nothing at all
        # where it is off -- and no frame is asked for once all stands still
        # a canvas of the field with no size on the page draws nothing and throws nothing; one of six pixels draws its rings
        # with no radius under zero; a disposed show asks for no frame
        self.assertEqual((out["nowhere"], out["disposed"]), ([0, 39, 39], [None, None, 1, 2, [None, 0], None, 0]))
        # an effect that had begun and whose atlas was let go of while it played (a page short of memory keeps twelve) ends
        # there: dropped and counted, never drawn without its picture (the canvas throws as a browser does), not asked for
        # again -- a phone-size page hurried to a window threw out of drawImage before
        self.assertEqual(out["evicted"], [[1, 3], 0, 1, 0])
        # nothing the show draws may stop the show: a frame that throws is given up -- what threw is let go (jobs, standing
        # lines), said three times at most, counted; a field that threw draws nothing and asks for no frame until its layers
        # are set again
        self.assertEqual(out["givenUp"], [[0, 0, 1, 1], [4, 3], "the battle's show gave up a frame: The radius provided (-0.136792) is negative.",
                                          [True, False, "undefined"], False])
        under = out["under"]
        both = "weather:sunny_day,terrain:grassy_terrain"
        rain, sun = under["standard"][0], under["standard"][2]
        self.assertEqual((rain[0], rain[2], under["standard"][1], sun[0], sun[2]), ("weather:rain_dance", True, both + ",weather:rain_dance", both, True))
        self.assertGreater(rain[1][0], 30)                                   # the life of the table: rings and motes
        self.assertGreater(sun[1][0], rain[1][0])                            # the sun's dust and the terrain's rings beside it
        self.assertEqual((rain[1][1], sun[1][1]), (1, 1))                    # the texture of what stands is copied
        for name in ("fast", "calm"):
            self.assertEqual(under[name], [["weather:rain_dance", [0, 1], False], both + ",weather:rain_dance", [both, [0, 1], False]])
        self.assertEqual(under["still"], [["weather:rain_dance", [0, 0], False], both + ",weather:rain_dance", [both, [0, 0], False]])
        # the sounds: none without a context (the page's first touch makes one, and none while the page is muted); two of a
        # kind 70 ms apart at the least; six voices at once at most, counted from the moment one is asked for; what cannot
        # be read is not had and the rest still are; asked for by the address the kit gives
        self.assertEqual((out["silent"], out["noContext"]), (False, None))
        self.assertEqual(out["asked"], [True, False, True, False, True])
        self.assertEqual(out["read"], [2, 2, 2, ["slash", "impact", "broken"],
                                       ["/art/art/fx/sfx/slash.wav", "/art/art/fx/sfx/impact.wav", "/art/art/fx/sfx/broken.wav"]])
        self.assertEqual(out["voices"], [True, True, True, True, False, False])
        self.assertEqual((out["capped"], out["ended"], out["cooled"], out["muted"]), ([6, 7], [0, True], True, False))
        self.assertEqual((out["closed"], out["hushed"]), ([None, 0, False], None))

    def test_a_mission_shows_only_when_it_settles(self):
        """(the design's 5: a mission's lines while it goes on are its bookkeeping -- a mark laid, a mark spent, at about
        every card its owner plays: until 2026-12-29 each raised the grand banner and the awaken sound; its show is the one
        it has when it settles: 达成 in light where the rules' line says 使命成功, a quiet word for a failure, and the same
        word where the mission is lost for failing.)"""
        out = _run({"mission": True})["mission"]
        self.assertEqual(out["going"], [["local 雷击"], [], [], ["AI4"]])    # 雷击's line is a skill set off; 理想's is not counted
        self.assertEqual(out["done"], [["grand 使命达成 (雪米)"], ["awaken"], ["effect awaken @P1"]])
        self.assertEqual(out["failed"], [["centre 感恩 (使命未成)"], [], []])
        self.assertEqual(out["lost"], [["centre 理想 (使命未成)"], [], []])
        self.assertEqual(out["fast"], [[], [], []])

    def test_the_settings_are_kept_and_read_back(self):
        if _node() is None:
            self.skipTest("node is not on the PATH")
        out = _run({"settings": True})["settings"]
        # (the design's 10: 标准 / 1× / 动态环境 / 轻受击反馈 where nothing was kept)
        self.assertEqual(out["defaults"], {"mode": "standard", "ambient": True, "shake": True, "mute": False})
        self.assertEqual(out["read"], {"mode": "standard", "word": "标准", "speed": 1, "ambient": True, "shake": True, "mute": False,
                                       "modes": [["standard", "标准"], ["cinematic", "沉浸"], ["fast", "极速"]], "speeds": [1, 2, 4]})
        # kept under the page's own keys, as the speed is; a level there is not falls back to 标准, a key there is not
        # changes nothing, and setting what is already set writes nothing
        kept = {"pokeshark.settings.show_ambient": "0", "pokeshark.settings.show_shake": "0", "pokeshark.settings.show_mute": "1"}
        self.assertEqual(out["kept"], dict(kept, **{"pokeshark.settings.show_mode": "standard"}))
        self.assertEqual(out["readAfter"]["mode"], "standard")
        self.assertEqual(out["readBack"], {"mode": "standard", "ambient": False, "shake": False, "mute": True})
        self.assertEqual(out["keptTwice"], dict(kept, **{"pokeshark.settings.show_mode": "cinematic"}))
        self.assertEqual(out["odd"], {"mode": "standard", "ambient": False, "shake": True, "mute": True})
