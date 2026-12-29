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

Since 2026-12-11 there is a second kingdom, the wild kingdom, with its skills written on a
framework of skills (`pokeshark/engine/skills/`, `docs/SKILLS.md`): a skill names the moments it acts at and
the engine calls every skill that does.  A game is laid out from a pool of heroes: those of the wild kingdom
(seventy-two since 2026-12-15, eighty-five since 2026-12-24 with the pack of the thirteen legendaries, 七域传说), named after Pokémon (宝可梦), or the twenty-five of the Three Kingdoms (三国).  The set-up offers the two and
chooses 宝可梦 where nothing was kept.  Since 2026-12-15 the heroes of the wild kingdom come in packs
(`data/packs.py`, the design draft's section 6): the base pack 初始伙伴 of 27, five expansions of 9 and -- since 2026-12-24 -- 七域传说 (L00) of the thirteen
legendaries, whose 传说技 act for the lord alone until leaders can be designated (`docs/PENDING_ISSUES.md` 124).  The set-up
has a key for each under the row of 角色, and a game is laid out from the packs that are on -- the base pack alone
where nothing was kept.

## Play in the window

Python 3.12 and PyQt5:

```
pip install -r requirements.txt
python run.py
```

The set-up asks for the mode, the difficulty, and 角色 -- the pool the heroes come from (宝可梦 or 三国; the list
next to the two offers the heroes of the pool; under them, for 宝可梦, the packs of the wild kingdom, 2026-12-15:
a key for each, ticked is in the pool) and the hero -- then the role (or draws
them), and a seed if the same game is wanted again.  At the table: click a card of the hand, then -- when the card is for a seat --
that seat's plate, then `使用`; `取消` puts back what was clicked.  A prompt that is about cards -- discarding, a
response, a cost, 五谷丰登, 观星, 过河拆桥 -- is answered in a tray over the table, where the cards are shown in
full: click one, then `确定`, beside the hand.  In 观星 (two rows, the top of the deck and the bottom)
clicking two cards swaps them, and clicking the clear part of a row sends the marked card there; 过河拆桥 shows
the slots of the seat (its hand, weapon, armour, the two horses and the judgement area), and an empty one cannot
be chosen; in 五谷丰登 the tray holds every card that was revealed, the ones taken already dimmed.  Other prompts are
answered like a card of the hand, or by the buttons beside the sentence.  借刀杀人 names two seats, both chosen
before the card is played: click the card, then the seat that holds the weapon, then the seat its 杀 is aimed at
(where that is your own seat, as in a duel, click your own plate); `使用` can be pressed only once both are chosen.
  `使用`, `取消`
and -- in the play phase -- `结束回合` stand beside the hand, at its upper right and one under the other -- the key that
confirms (`使用`, `弃置` or `确定`) on top -- while the page waits for you (the hand is in the console under the table, where
the hint over it has the sentence and the buttons).  A skill of your hero that is not a locked skill is a button in the
region between your plate and your hand: click it, then the cards and the seats it asks for, then `使用`.
Locked skills are tags there, and so is a limited skill that was used in this game or an awaken skill that
happened (`已用`); a skill the seat gained from another says `获得`.  What the skills leave on a seat -- a
pile of cards over its plate (泥, 气, 花, ...), a state, a card turned over, a card marked 切裂 that can no
longer be used -- is drawn as a row of small plates at the foot of its portrait; the mouse on one says what it
is.  is.  A plate is led by its hero's portrait, with the kingdom and the role as badges over its corners; under
the portrait its name, its vigour as a row of dots and how many cards it holds, then what it has equipped --
a chip for each card (its suit, rank and name; the slot's name is what the mouse says), nothing where a slot
is empty --, and over the foot of the portrait its judgement cards and its marks (how far the seat is is
said by the mouse, not written on the plate; when a seat loses vigour, what the rules said of it stands for
a moment on a dark band over the portrait; a seat that has fallen says 阵亡 over its portrait).  The seat
whose turn it is has a golden edge, a seat that what is chosen can be for a blue outline, a chosen one a
mark.  In an identity game the hidden identities can be MARKED (since 2026-12-29): the line above the table has a
`设置` key while the game is on, with one setting, `标记身份`: `自动` / `手动`, switchable at any moment and kept
for the games to come.  By `自动` the badge of a hidden seat shows what the computer infers of it from what was
done at the table, read again as the game goes (`反贼？`; the mouse's tip says how sure); by `手动` a click on the
badge of any seat whose identity is hidden opens four small boxes by it (`???`, `忠臣`, `反贼`, `内奸`, the first
lying over the badge) where you mark it yourself -- a note to your own eye: nothing of the game reads it. A prompt whose answers are cards of a pile of your own shows that pile in the tray.  `托管` lets the computer play for
you until it is clicked again, `1×`–`4×` is how long each action is held before the game goes on, `认输` and
`离开` are asked for twice.  After the game the end is laid over the table: `再来一局` plays the same set-up
with another seed, `返回开局` goes back to the set-up.

Three modes: `duel` (one against one), `two_heroes` (one against two) and `five_player_identity` (five
players with hidden identities).  Three difficulties: `simple`, `medium`, `hard`.  Twenty-five heroes of the Three Kingdoms and fifty of the wild
kingdom, and 160 cards (the 108 of the standard game and, since 2026-12-23, the 52 of the 军争 expansion).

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
python -m unittest discover -s tests -t .                       # about a minute
python -m unittest tests.test_shark_ui                          # the page alone: it draws without a display
python -m unittest tests.test_shark_client_js                   # the web page's script in node; with PyQt5 it is compared with the desktop page
python -m unittest tests.test_shark_server tests.test_shark_serve   # what the page and the server say to each other, over a real socket
POKESHARK_CORPUS=all python -m unittest tests.test_corpus       # replays all 1,800 recorded games, half a minute
python -m unittest tests.test_skills_registry tests.test_skills_core   # the skills: data and rules agree, the framework's own behaviour
python -m unittest tests.test_skill_weavile tests.test_skill_absol    # one module for each hero of the wild kingdom
python -m tests.sample_views                                    # says whether the stored samples are what the code gives
python tools/make_theme.py --check                              # says whether the theme file is what the data gives
python tools/make_art.py --from <a checkout of pixel-sanguosha> --check   # whether the portraits of the heroes are the ones it may use (Pillow)
python tools/make_faces.py --check                                # whether the faces of the cards and the UI kit's table and card back are what their file says, and with --from / --ui the files given, byte for byte (Pillow)
python tools/make_font.py --check                                # whether the font of the theme has every letter the page writes in it (fontTools)
python tools/ai_arena.py league --tree . --games 500             # whether the computer plays better: the difficulties against each other on paired games
python tools/ai_arena.py report --tree . --games 100             # what the computer was offered, took and asked, and what it never plays
```

The tests of the page need PyQt5 and are skipped without it; `tests.test_shark_client_js.py` needs `node`
on the PATH (and PyQt5, to be compared with the desktop page); everything else needs the standard library
alone.

## What is where

| Where | What |
|---|---|
| `pokeshark/engine/` | The rules: the turn engine (a coroutine that stops wherever a person is needed), the state, what each seat may see, and the computer's play for the three difficulties |
| `pokeshark/engine/skills/` | The skills of the wild kingdom: `base.py` (what a skill is: the moments and the questions it may be asked about), `rules.py` and `kit.py` (what the engine keeps, asks and does for a skill), and `heroes/`, one module for each hero; the twenty-five standard heroes' skills are in the turn engine itself, as they were taken over |
| `pokeshark/data/` | The cards, the heroes and their skills, the modes, the packs the heroes of the wild kingdom come in (`packs.py`): identifiers and numbers, and the words of the standard theme |
| `pokeshark/table.py` | `Table`: the game as the pages and the server talk to it — numbered requests, answers checked as a whole, a view per seat, and the record that plays a game again |
| `pokeshark/presenter.py` | The model a page draws, made from what the table shows: names and words from the theme, everything as data a JSON file can carry -- and the rules of a click (`Choice`, `plan`), which both pages follow |
| `pokeshark/pacing.py` | How long each action is held at which speed; the pauses change nothing in the game |
| `pokeshark/themes/` | The theme packs: `sanguosha.json`, the standard game, written from the data by `tools/make_theme.py`; and `sanguosha/art/`, what the theme has to show -- the portraits of the heroes, the faces of the cards (`card/`, each the whole front of a card, with `faces.json` saying where the page writes on it: the suit and the rank at the top left, what a weapon reaches or a mount adds in its seal), the table and the back of a card (the UI kit 翡翠秘境, since 2026-12-20) and a font for names, found by their names (`presenter.find_art`) |
| `pokeshark/records.py` | The games that ended, kept as JSON lines |
| `pokeshark/ui/` | The desktop page: one control, `SharkPage`, that runs in a window of its own and on a page of the lobby: the set-up, the table with the plates, the stage and the piles, the region of skills, the top bar with the turn and the phases of it, the hand (whole cards side by side while they fit; where they do not, overlapped -- each strip shows the left of its card's face with the suit, the rank and the name where there is room for them --, and only the last card shows its whole face), the console under the table (your card, the region of skills, the hint over the hand and the keys that answer), the log by turns (each card it names with its suit's sign and rank), the motion (`fx.py`: a card flies to the stage and a line shows its target, a number rises from a card that lost vigour), and the tray over the table in which a prompt about cards is answered (`tray.py`); `art.py` holds the pictures and the font of the theme and gives them to whatever part of the page asks |
| `pokeshark/server.py` | `SharkLink`: what a page and the server say to each other -- it takes the messages of one page, checks them, hands them to a `Table` and sends the page the model to draw.  The small server of this repository and the lobby of Pokemon Battle Env both use this one copy |
| `pokeshark/web/` | The web page: `shark.js` (what it shows, what a click answers, how it is drawn) and `shark.css`; `index.html` is the page on its own |
| `serve.py` | The small server for the page on its own: the page's three files, the pictures of the theme (under `/art/`) and one WebSocket, the standard library alone |
| `pokeshark/selfplay.py` | The command line |
| `run.py` | The window |
| `tests/` | The rule tests carried over from the project the rules come from; the tests of the table, of what a seat may see, of the identifiers the rules read, of the 1,800 recorded games; the tests of the presenter, of the pacing and of the desktop page, of the page's script in node (compared with the desktop page), and of the link and of the small server over a real socket; of the skills: the registry (data and rules agree), the framework (`test_skills_core.py`) and one module for each hero of the wild kingdom (`test_skill_<hero>.py`, on `skill_case.py`) |
| `tests/shark_views/` | Eight samples of the model (the set-up, the opening, a play phase, a prompt, a discard, a spectator's stop, the end, and the opening of a game of the wild kingdom) that the desktop page and the web page are checked against |
| `tests/corpus/` | The recorded games the rules are compared with: `baseline.jsonl` (1,800 games of the standard heroes, which never change) and `skills.jsonl` (games of the wild kingdom, which hold each skill's present ruling) |
| `tools/corpus.py` | Records and compares the games the computer plays against itself from fixed seeds |
| `tools/ai_arena.py` | Says whether the computer plays better: leagues between the difficulties on paired games (or against another tree), a report of what the computer was offered, took and asked, and the time its decisions take (`docs/plans/AI_OPTIMIZATION.md`, Chinese) |
| `tools/make_theme.py` | Writes the default theme from the data |
| `tools/make_art.py` | Makes the portraits of the heroes of the default theme from pictures whose licence was declared, and checks them |
| `tools/make_faces.py` | Takes the faces of the cards from the folder they are given in, finds the blanks in each (the pill, the seal) and writes `faces.json`; takes the table and the card back from the folder of the UI kit (`--ui`); with `--check` says whether what is here is what was given |
| `tools/make_font.py` | Cuts the font of the default theme down to the letters the page writes with it, and checks it |

The rules read identifiers (`sha`, `guanyu`, `lord`), never the words of a language.  Every word a page
shows comes from the theme, and so does every picture: a theme can change each of them without a rule
noticing.  A card or a hero the theme has no picture for is drawn without one.

## Licence

MIT (`LICENSE`) for the code.  The rules and the tests that come from
[pixel-sanguosha](https://github.com/Zody-4/pixel-sanguosha) keep its MIT notice too; the portraits of the heroes
come from the same project under CC-BY-4.0 and need its attribution; the font of the theme is under the SIL Open Font
License.  The faces of the cards are a pack given to the project whose licence its README does not name; so are the
table and the back of a card, two pictures of a UI kit.  `NOTICE.md` says which files those are and what to keep.

## Where the rules come from

From [pixel-sanguosha](https://github.com/Zody-4/pixel-sanguosha) (MIT): see `NOTICE.md`, and
`docs/RULES_CORE.md` for what was changed, and `docs/SKILLS.md` for the framework of skills and every ruling
made on the wild kingdom's heroes.  The documentation is in Chinese.
