# PokeShark

A card game of the Three Kingdoms kind (三国杀) for one player against the computer.  It is made to be
re-themed later (a Pokémon theme is planned), and to run in two places: on its own, and as a game in the
lobby of [Pokemon Battle Env](https://github.com/Rinascere0/Pokemon_Battle_Env).

**What is here now: the rules, the game table, the desktop page, and the web page.**  A game can be played
in a window (`python run.py`), in a browser (`python serve.py`) or in the terminal.  Both pages draw one model,
and what the web page reads is compared with what the desktop page shows.  The desktop page is one control that
the lobby of Pokemon Battle Env puts on its own page too (that row in the lobby is delivered by the pull request
of Pokemon Battle Env of the same stage).  The web page in the lobby's own page is the next part of the plan,
which is `docs/plans/POKESHARK.md` in Pokemon Battle Env.

## Play in the window

Python 3.12 and PyQt5:

```
pip install -r requirements.txt
python run.py
```

The set-up asks for the mode, the difficulty, the hero and the role (or draws them), and a seed if the same
game is wanted again.  At the table: click a card of the hand, then -- when the card is for a seat --
that seat's plate, then `使用`; `取消` puts back what was clicked.  A prompt is answered the same way, or by the
buttons beside the sentence.  `取消` and `使用` are always on the line under the hand while the page waits for
you; `结束回合` is there in the play phase.  A skill of your hero that is not a locked skill is a button in the
region between your plate and your hand: click it, then the cards and the seats it asks for, then `使用`.
Locked skills are tags there.  `托管` lets the computer play for
you until it is clicked again, `1×`–`4×` is how long each action is held before the game goes on, `认输` and
`离开` are asked for twice.  After the game the end is laid over the table: `再来一局` plays the same set-up
with another seed, `返回开局` goes back to the set-up.

Three modes: `duel` (one against one), `two_heroes` (one against two) and `five_player_identity` (five
players with hidden identities).  Three difficulties: `simple`, `medium`, `hard`.  Twenty-five heroes
and 108 cards.

Each game that ended is kept in `saves/records.jsonl` (one line of JSON: the seed, the set-up and the
answers, so that it can be played again); the set-up shows how many were won, lost and drawn.  The speed
and what was chosen last time are kept by `QSettings` under `PokeShark`.

## Play in the browser

Nothing else to install:

```
python serve.py
```

It prints `PokeShark's page: http://127.0.0.1:8765/`: open that address.  `--port` chooses another port (0
takes a free one) and `--host` another address.  The game runs in that process and the browser is the screen
of the one seat a person plays; the controls are those of the window.  A phone can play too: under 960 × 560
the page is a column that scrolls up and down, never sideways; held sideways and 720 wide or more it is two blocks --
the table on the left, your plate, the line that answers, the hand and the log on the right.  What was chosen last time and the speed are
kept by the browser.  Games that ended are kept in `saves/records.jsonl` as the window keeps them.  Up to
sixteen pages play at once; a page that goes away drops its game (one that had ended was kept).

## Play in the terminal

Nothing else to install:

```
python -m pokeshark.selfplay
python -m pokeshark.selfplay --mode five_player_identity --difficulty hard --hero guanyu --identity rebel
python -m pokeshark.selfplay --player active --seed 20261207 --record game.json
python -m pokeshark.selfplay --help
```

The game is printed as the person's seat may read it, then the result; `--record` writes the game down so
that it can be played again.

## Tests

```
python -m unittest discover -s tests -t .                       # about twenty seconds
python -m unittest tests.test_shark_ui                          # the page alone: it draws without a display
python -m unittest tests.test_shark_client_js                   # the web page's script in node; with PyQt5 it is compared with the desktop page
python -m unittest tests.test_shark_server tests.test_shark_serve   # what the page and the server say to each other, over a real socket
POKESHARK_CORPUS=all python -m unittest tests.test_corpus       # replays all 1,800 recorded games, half a minute
python -m tests.sample_views                                    # says whether the stored samples are what the code gives
python tools/make_theme.py --check                              # says whether the theme file is what the data gives
```

The tests of the page need PyQt5 and are skipped without it; `tests.test_shark_client_js.py` needs `node`
on the PATH (and PyQt5, to be compared with the desktop page); everything else needs the standard library
alone.

## What is where

| Where | What |
|---|---|
| `pokeshark/engine/` | The rules: the turn engine (a coroutine that stops wherever a person is needed), the state, what each seat may see, and the computer's play for the three difficulties |
| `pokeshark/data/` | The cards, the heroes and their skills, the modes: identifiers and numbers, and the words of the standard theme |
| `pokeshark/table.py` | `Table`: the game as the pages and the server talk to it — numbered requests, answers checked as a whole, a view per seat, and the record that plays a game again |
| `pokeshark/presenter.py` | The model a page draws, made from what the table shows: names and words from the theme, everything as data a JSON file can carry -- and the rules of a click (`Choice`, `plan`), which both pages follow |
| `pokeshark/pacing.py` | How long each action is held at which speed; the pauses change nothing in the game |
| `pokeshark/themes/` | The theme packs: `sanguosha.json`, the standard game, written from the data by `tools/make_theme.py` |
| `pokeshark/records.py` | The games that ended, kept as JSON lines |
| `pokeshark/ui/` | The desktop page: one control, `SharkPage`, that runs in a window of its own and on a page of the lobby: the set-up, the table with the plates, the stage and the piles, the region of skills, the hand, the log and the line that answers |
| `pokeshark/server.py` | `SharkLink`: what a page and the server say to each other -- it takes the messages of one page, checks them, hands them to a `Table` and sends the page the model to draw.  The small server of this repository and the lobby of Pokemon Battle Env both use this one copy |
| `pokeshark/web/` | The web page: `shark.js` (what it shows, what a click answers, how it is drawn) and `shark.css`; `index.html` is the page on its own |
| `serve.py` | The small server for the page on its own: the page's three files and one WebSocket, the standard library alone |
| `pokeshark/selfplay.py` | The command line |
| `run.py` | The window |
| `tests/` | The rule tests carried over from the project the rules come from; the tests of the table, of what a seat may see, of the identifiers the rules read, of the 1,800 recorded games; the tests of the presenter, of the pacing and of the desktop page, of the page's script in node (compared with the desktop page), and of the link and of the small server over a real socket |
| `tests/shark_views/` | Seven samples of the model (the set-up, the opening, a play phase, a prompt, a discard, a spectator's stop, the end) that the desktop page and the web page are checked against |
| `tools/corpus.py` | Records and compares the games the computer plays against itself from fixed seeds |
| `tools/make_theme.py` | Writes the default theme from the data |

The rules read identifiers (`sha`, `guanyu`, `lord`), never the words of a language.  Every word a page
shows comes from the theme: a theme can change each of them without a rule noticing.

## Licence

MIT (`LICENSE`) for the whole repository.  The rules and the tests that come from
[pixel-sanguosha](https://github.com/Zody-4/pixel-sanguosha) keep its MIT notice too; `NOTICE.md` says
which files those are.

## Where the rules come from

From [pixel-sanguosha](https://github.com/Zody-4/pixel-sanguosha) (MIT): see `NOTICE.md`, and
`docs/RULES_CORE.md` for what was changed.  The documentation is in Chinese.
