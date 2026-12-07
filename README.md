# PokeShark

A card game of the Three Kingdoms kind (三国杀) for one player against the computer.  It is made to be
re-themed later (a Pokémon theme is planned), and to run in two places: on its own, and as a game in the
lobby of [Pokemon Battle Env](https://github.com/Rinascere0/Pokemon_Battle_Env).

**What is here now is the first stage: the rules and the game table.**  There is no window and no web
page yet; a game can be played in the terminal.  The desktop page, the web page and the row in the lobby
come in the next stages (the plan is `docs/plans/POKESHARK.md` in Pokemon Battle Env).

## Run a game in the terminal

Python 3.12, and nothing else to install:

```
python -m pokeshark.selfplay
python -m pokeshark.selfplay --mode five_player_identity --difficulty hard --hero guanyu --identity rebel
python -m pokeshark.selfplay --player active --seed 20261207 --record game.json
python -m pokeshark.selfplay --help
```

Three modes: `duel` (one against one), `two_heroes` (one against two) and `five_player_identity` (five
players with hidden identities).  Three difficulties: `simple`, `medium`, `hard`.  Twenty-five heroes
and 108 cards.  The game is printed as the person's seat may read it, then the result; `--record`
writes the game down so that it can be played again.

## Tests

```
python -m unittest discover -s tests -t .                       # about five seconds
POKESHARK_CORPUS=all python -m unittest tests.test_corpus       # replays all 1,800 recorded games, half a minute
```

## What is where

| Where | What |
|---|---|
| `pokeshark/engine/` | The rules: the turn engine (a coroutine that stops wherever a person is needed), the state, what each seat may see, and the computer's play for the three difficulties |
| `pokeshark/data/` | The cards, the heroes and their skills, the modes: identifiers and numbers, and the words of the standard theme |
| `pokeshark/table.py` | `Table`: the game as the pages and the server will talk to it — numbered requests, answers checked as a whole, a view per seat, and the record that plays a game again |
| `pokeshark/selfplay.py` | The command line |
| `tests/` | The rule tests carried over from the project the rules come from, and the tests of the table, of what a seat may see, of the identifiers the rules read, and of the 1,800 recorded games |
| `tools/corpus.py` | Records and compares the games the computer plays against itself from fixed seeds |

The rules read identifiers (`sha`, `guanyu`, `lord`), never the words of a language: a theme can change
every word without a rule noticing.  A theme is not here yet.

## Licence

Apache License 2.0 (`LICENSE`) for the code written for PokeShark.  The rules and the tests that come from
[pixel-sanguosha](https://github.com/Zody-4/pixel-sanguosha) stay under its MIT licence; `NOTICE.md` says
which files those are.

## Where the rules come from

From [pixel-sanguosha](https://github.com/Zody-4/pixel-sanguosha) (MIT): see `NOTICE.md`, and
`docs/RULES_CORE.md` for what was changed.  The documentation is in Chinese.
