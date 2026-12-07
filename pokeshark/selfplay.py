"""Play a game in the terminal, the seat of the person taken by the computer or by a script.

    python -m pokeshark.selfplay                                       # a duel at medium, the computer plays your seat
    python -m pokeshark.selfplay --mode five_player_identity --difficulty hard --hero guanyu --identity rebel
    python -m pokeshark.selfplay --player active --seed 20261207 --record game.json
    python -m pokeshark.selfplay --quiet                               # the result line only
    python -m pokeshark.selfplay --json                                 # the record only

What is printed: the lines of the game as the person's seat may read them, then each request with the
answer it got, and at the end the result.  ``--json`` prints the record (seed, setup, answers, outcome)
instead: ``Table.replay`` plays that game again.  Nothing here waits: pauses are acknowledged at once.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pokeshark.data.heroes import HEROES
from pokeshark.data.modes import MODES, Difficulty, Identity
from pokeshark.scripted import ScriptedPlayer
from pokeshark.table import HUMAN, PLAY, PRESENT, PROMPT, SPECTATE, Table, TableSetup

PLAYERS = ("ai", "active", "passive")


def who_answers(player: str, table: Table):
    """A function from a request to the answer it gets."""
    if player == "ai":
        return table.computer_answer
    scripted = ScriptedPlayer(style=player)
    return lambda request: scripted.decide(request, table.view(request.seat) if request.seat else None)


def describe(request) -> str:
    if request.kind == PRESENT:
        cue = request.present
        return f"show {cue['label']!r} ({cue['event']}, {request.ms} ms)" if cue else f"hold ({request.ms} ms)"
    if request.kind == PLAY:
        return f"the play phase, {len(request.actions)} actions offered"
    if request.kind == SPECTATE:
        return "the person's seat is dead: watch on?"
    options = " | ".join(option["label"] for option in request.options)
    picks = str(request.min_choices) if request.min_choices == request.max_choices else (
        f"{request.min_choices}..{request.max_choices}")
    return f"{request.title}. {request.message} [{picks} of: {options}]"


def play(table: Table, player: str, out, *, quiet: bool = False) -> None:
    """Play ``table`` out, telling ``out`` what happens (the result line only when ``quiet``)."""
    answer = who_answers(player, table)
    told = 0
    transition = table.start()
    while True:
        if not quiet:
            for event in table.events(HUMAN, after=told):
                if event["kind"] == "log":
                    out.write(f"  [{event['turn']}] {'(only you) ' if event['private'] else ''}{event['text']}\n")
                told = event["seq"]
        request = transition.request
        if request is None:
            break
        reply = answer(request)
        if not quiet:
            out.write(f"-> request {request.id} ({request.kind}) to {request.seat or 'everyone'}: {describe(request)}\n")
            out.write(f"   answer: {json.dumps(reply, ensure_ascii=False)}\n")
        transition = table.step(request.id, reply)
    result = transition.result
    out.write(f"{table.setup.mode}, {table.setup.difficulty}, seed {table.setup.seed}: {result.outcome} "
              f"({result.result}, {result.end_reason}) after {result.turns} turns; "
              f"{len(table.record['steps'])} answers.\n")


class _Nowhere:
    """Somewhere to tell nothing to."""

    def write(self, text: str) -> None:
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Play one game of PokeShark in the terminal.")
    parser.add_argument("--mode", choices=[mode.mode_id for mode in MODES], default="duel")
    parser.add_argument("--difficulty", choices=[item.value for item in Difficulty], default="medium")
    parser.add_argument("--hero", choices=[hero.hero_id for hero in HEROES], default=None,
                        help="the hero of the person's seat; drawn from the seed when left out")
    parser.add_argument("--identity", choices=[item.value for item in Identity], default=None,
                        help="in five_player_identity; drawn when left out")
    parser.add_argument("--seed", type=int, default=None, help="left out: drawn, and printed")
    parser.add_argument("--player", choices=PLAYERS, default="ai",
                        help="who takes the person's seat: the computer of the difficulty, or a script")
    parser.add_argument("--quiet", action="store_true", help="the result line only")
    parser.add_argument("--json", action="store_true", help="the record as JSON instead of the game")
    parser.add_argument("--record", type=Path, default=None, help="also write the record to this file")
    args = parser.parse_args(argv)
    table = Table(TableSetup(mode=args.mode, difficulty=args.difficulty, hero=args.hero,
                             identity=args.identity, seed=args.seed))
    if args.json:
        play(table, args.player, _Nowhere(), quiet=True)
    else:
        if not args.quiet:
            setup = table.setup
            out = sys.stdout
            out.write(f"{setup.mode}, {setup.difficulty}, your hero {setup.hero}"
                      f"{'' if setup.identity is None else ' as ' + setup.identity}, seed {setup.seed}; "
                      f"seats: {', '.join(table.seats)}\n")
        play(table, args.player, sys.stdout, quiet=args.quiet)
    record = table.record
    if args.record is not None:
        args.record.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.json:
        sys.stdout.write(json.dumps(record, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
