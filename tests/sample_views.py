"""The sample models the tests and the pages work from, in ``tests/shark_views/``.

    python -m tests.sample_views            # says whether the files are the ones the code gives (exit 1 when not)
    python -m tests.sample_views --write    # writes them

Each sample is one moment of a game from a fixed seed: the first stop of the wanted kind, found by playing the
game the way a page does -- the computer answering every request, the pauses on, the presenter reading the table
after each stop.  The desktop page and the web page draw these same models, so what they show can be compared
line by line.

A change to the presenter, to the theme or to the rules changes a sample.  That is meant to be seen: write the
reason down (``docs/CHANGELOG.md``), then run with ``--write``.

A change to the computer's play changes none of them (2026-12-16): the games are played by the computer of the
starting point of the plan of the AI (``tests/frozen_ai.py``), the one that played them when the samples were
written, whatever ``engine/ai.py`` plays now.

``wild`` (2026-12-11, stage S) is a moment of a game of the wild kingdom -- its heroes drawn from the pool ``wild``
with 重泥挽马 as mine -- where my own skill asks me and the table carries what the skills left on it: a pile on my
plate, a state on another.  The other samples are games of the standard heroes, as before.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VIEWS = HERE / "shark_views"
BASE_SEED = 20261207
SEEDS = 200
"""How many seeds a sample is looked for before the search gives up."""

NAMES = ("setup", "opening", "play", "prompt", "discard", "spectate", "result", "wild",
         "arena_draft", "arena_order", "arena_bench")
"""The samples, in the order the files are read."""
STANDARD = ("opening", "play", "prompt", "discard", "spectate")
"""The samples looked for in games of the standard heroes."""
WILD = ("wild",)
"""The sample looked for in games of the wild kingdom."""
ARENA = ("arena_draft", "arena_order", "arena_bench")
"""The samples looked for in the arena's games (擂台，2026-12-30): the draft while a dark card is still there,
the order being locked, and a battle whose seat carries a bench."""


def _equips(model: dict) -> int:
    return sum(len(seat["equips"]) for seat in model["seats"])


def _wanted() -> dict:
    """What makes a stop the sample of its name: the name and what the model and the request are like there."""
    def is_play(model, request):
        # my play phase once the table has something on it: a card is on the stage and equipment is out.  (The cue of
        # the draw, since 2026-12-18, keeps the cards of the action before -- the presenter's rule --, so the first
        # play request of a turn still has them on the stage of the model.)
        actions = model["request"]["actions"]
        return (request.kind == "play" and bool(model["stage"]["cards"]) and _equips(model) >= 3
                and len(model["hand"]) >= 4
                and any(item["card"] and item["targets"] for item in actions)
                and any(item["card"] and not item["targets"] for item in actions))

    def is_prompt(model, request):
        # asked for a 闪 against a 杀 that was just used
        return request.kind == "prompt" and request.prompt == "flash" and model["stage"]["kind"] == "play"

    def is_discard(model, request):
        return request.kind == "prompt" and request.prompt == "discard" and len(request.options) >= 5

    def is_spectate(model, request):
        return request.kind == "spectate"

    def is_wild(model, request):
        # my own skill asks me (its button in the region of my skills is the answer) once the skills have left
        # something on two seats at least: a pile on one of them, and something else somewhere
        from pokeshark import presenter
        from pokeshark.table import HUMAN
        chips = [seat["chips"] for seat in model["seats"] if seat["chips"]]
        kinds = {chip["kind"] for chips_of_seat in chips for chip in chips_of_seat}
        return (request.kind == "prompt" and request.seat == HUMAN and bool(presenter.yes_of(model["request"]))
                and any(chip["kind"] == "pile" for chips_of_seat in chips for chip in chips_of_seat)
                and len(chips) >= 2 and len(kinds) >= 2)

    def is_arena_draft(model, request):
        # the arena's draft (擂台) while a dark card is still on the table: the request names one of them
        draft = model["draft"]
        return (draft.get("kind") == "arena" and draft["phase"] == "pick"
                and request.kind == "pick" and any(option["id"].startswith("hidden:") for option in request.options))

    def is_arena_order(model, request):
        draft = model["draft"]
        return draft.get("kind") == "arena" and draft["phase"] == "order" and request.kind == "pick"

    def is_arena_bench(model, request):
        # a battle of the arena whose my seat carries a bench of two, at my own play phase
        return (request.kind == "play" and model["mode"] == "arena"
                and any(len(seat.get("bench", ())) == 2 for seat in model["seats"]))

    return {"opening": lambda model, request: True, "play": is_play, "prompt": is_prompt, "discard": is_discard,
            "spectate": is_spectate, "wild": is_wild,
            "arena_draft": is_arena_draft, "arena_order": is_arena_order, "arena_bench": is_arena_bench}


def build(theme=None) -> dict:
    """Every sample, by name: the set-up form, then moments of five-player games (medium) from ``BASE_SEED`` on,
    played by the computer of ``tests/frozen_ai.py``.

    Each moment is the first stop of its kind, in the first game that has one; all of them are looked for in the
    same games, so that no more games are played than the latest of them needs.  ``result`` is how the game of
    ``spectate`` ends once the spectator asks to see the end.
    """
    from tests import frozen_ai
    with frozen_ai.fixed_games():
        return _build(theme)


def _build(theme=None) -> dict:
    from pokeshark import presenter
    theme = theme or presenter.Theme.load()
    wanted = _wanted()
    made = {"setup": presenter.setup_form(theme)}
    spectated = None                        # the seed of the spectate sample and how many answers led to it
    # the arena's samples (擂台): a game of the arena, the wild pool, its draft driven by the seed the way the
    # table's 托管 answers it, at the medium difficulty -- seeds are tried until the three of them are found
    for seed in range(BASE_SEED, BASE_SEED + 40):
        arena = _arena_game(seed)
        transition = arena.start()
        while transition.request is not None:
            model = presenter.game_view(arena, theme, after=0)
            for name in ARENA:
                if name not in made and wanted[name](model, transition.request):
                    made[name] = model
            if all(name in made for name in ARENA) or arena.result is not None:
                break
            transition = arena.step(transition.request.id, arena.computer_answer(transition.request))
        if all(name in made for name in ARENA):
            break
    missing_arena = [name for name in ARENA if name not in made]
    if missing_arena:
        raise ValueError(f"no arena game of 40 has a stop for: {', '.join(missing_arena)}")
    for game_of, names in ((_game, STANDARD), (_wild_game, WILD)):
        for seed in range(BASE_SEED, BASE_SEED + SEEDS):
            table = game_of(seed)
            transition = table.start()
            after = steps = 0
            while transition.request is not None:
                model = presenter.game_view(table, theme, after=after)
                after = model["seq"]
                for name in names:
                    if name not in made and wanted[name](model, transition.request):
                        made[name] = model
                        if name == "spectate":
                            spectated = (seed, steps)
                if all(name in made for name in names):
                    break
                transition = table.step(transition.request.id, table.computer_answer(transition.request))
                steps += 1
            if all(name in made for name in names):
                break
    missing = [name for name in wanted if name not in made]
    if missing:
        raise ValueError(f"no game of {SEEDS} has a stop for: {', '.join(missing)}")
    made["result"] = _the_end(theme, *spectated)
    return made


def _arena_game(seed: int = 20261230):
    """A game of the arena (擂台) at the medium difficulty from ``seed``, its pool the wild kingdom's base pack:
    the draft is the mode's own, driven by the table's 托管 answer, and the battle the arena's."""
    from pokeshark.table import Table, TableSetup
    return Table(TableSetup(mode="arena", difficulty="medium", seed=seed, hero_pool="wild+B00"),
                 presentation=True, pace=lambda kind: 500)


def _wild_game(seed: int):
    """A five-player game of medium difficulty from ``seed`` with the heroes of the wild kingdom: 重泥挽马 is mine,
    the others are drawn from the pool ``wild``."""
    from pokeshark.table import Table, TableSetup
    return Table(TableSetup(mode="five_player_identity", difficulty="medium", hero="mudsdale", seed=seed,
                            hero_pool="wild"), presentation=True, pace=lambda kind: 500)


def _game(seed: int):
    """A five-player game of medium difficulty from ``seed``, shown (the pauses on)."""
    from pokeshark.table import Table, TableSetup
    return Table(TableSetup(mode="five_player_identity", difficulty="medium", seed=seed),
                 presentation=True, pace=lambda kind: 500)


def _the_end(theme, seed: int, steps: int) -> dict:
    """How the game of ``seed`` ends, as the spectator sees it after ``steps`` answers: the game is played again
    up to that stop (the computer answering, as before) and the spectator then asks to see the end."""
    from pokeshark import presenter
    table = _game(seed)
    transition = table.start()
    after = 0
    for _ in range(steps):
        model = presenter.game_view(table, theme, after=after)
        after = model["seq"]
        transition = table.step(transition.request.id, table.computer_answer(transition.request))
    assert table.pending.kind == "spectate", "the game does not stop for a spectator here"
    transition = table.step(table.pending.id, {"type": "skip"})
    while transition.request is not None:           # a game may stop again after a skip; the spectator goes on
        transition = table.step(transition.request.id, {"type": "skip"})
    return presenter.game_view(table, theme, after=after)


def stored() -> dict:
    """What the files hold now; a missing file is None."""
    return {name: json.loads((VIEWS / f"{name}.json").read_text(encoding="utf-8"))
            if (VIEWS / f"{name}.json").is_file() else None for name in NAMES}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    made = build()
    if "--write" in argv:
        from pokeshark import presenter
        VIEWS.mkdir(parents=True, exist_ok=True)
        for name in NAMES:
            (VIEWS / f"{name}.json").write_text(presenter.dump(made[name]), encoding="utf-8")
        print(f"wrote {len(NAMES)} samples to {VIEWS}")
        return 0
    files = stored()
    other = [name for name in NAMES if files.get(name) != made[name]]
    print(f"{len(NAMES) - len(other)} of {len(NAMES)} samples are the ones the code gives"
          + (f"; differ: {', '.join(other)}" if other else ""))
    return 1 if other else 0


if __name__ == "__main__":
    raise SystemExit(main())
