# CLAUDE.md

This file gives Claude Code (claude.ai/code) the working knowledge for this repository.

## The project

- PokeShark is a card game of the Three Kingdoms kind (三国杀) for one player against the computer.  It will be re-themed (a Pokémon theme is planned) and runs in two places: on its own, and as a game in the lobby of [Pokemon Battle Env](https://github.com/Rinascere0/Pokemon_Battle_Env), where this repository is mounted at `games/pokeshark`.  The plan of the whole is that repository's `docs/plans/POKESHARK.md`.
- What is here now: the rules (`pokeshark/engine/`), the game table (`pokeshark/table.py`), the model a page draws with its pacing and its theme (`pokeshark/presenter.py`, `pacing.py`, `themes/`), the desktop page (`pokeshark/ui/`, `run.py`), the web page (`pokeshark/web/`, with `pokeshark/server.py` and `serve.py`) and a command line.  Both pages draw one model, and `tests/test_shark_client_js.py` compares what the web page reads with what the desktop page shows.
- The rules come from [pixel-sanguosha](https://github.com/Zody-4/pixel-sanguosha) (MIT): `NOTICE.md` says what was taken, `docs/RULES_CORE.md` (Chinese) what was changed and how it is checked.  `docs/PRESENTER.md` (Chinese) says how the model, the pacing, the theme and the page work.
- Licence: MIT (`LICENSE`) for the whole repository; what was taken from pixel-sanguosha keeps its own MIT notice too, and `NOTICE.md` names those files.
- Python 3.12 only.  Everything but the desktop page needs the standard library alone; `pokeshark/ui/` needs PyQt5 and is imported by nothing else in the package.  Only other code imports `pokeshark` — the host repository does — never the other way round: nothing in `pokeshark/` may import from outside itself.
- Language: code, comments and commit messages in English; what is under `docs/` in Chinese.  `README.md` and this file are English.

## Commands

From the root, with a Python 3.12 interpreter as `python` (check `python --version` first):

```bash
python run.py                                                  # the window (PyQt5)
python serve.py                                                # the web page on its own: http://127.0.0.1:8765/ (the standard library alone)
python -m unittest discover -s tests -t .                      # the whole suite, about twenty-five seconds
python -m unittest tests.test_shark_ui -v                       # one module, class or test
python -m unittest tests.test_shark_client_js -v                # the web page's script in node (node on the PATH; PyQt5 to compare with the desktop page)
POKESHARK_CORPUS=all python -m unittest tests.test_corpus      # replays all 1,800 recorded games, half a minute
python -m tests.sample_views                                    # says whether tests/shark_views/ are what the code gives
python tools/make_theme.py --check                              # says whether the theme file is what the data gives
python tools/corpus.py record --tree . --out /tmp/before.jsonl           # before a change to the rules or the data
python tools/corpus.py compare /tmp/before.jsonl tests/corpus/baseline.jsonl --tree .   # and after it
python -m pokeshark.selfplay --mode duel --seed 20261207       # a game in the terminal
```

There is no linter or formatter configured.

## Layout, and which way dependencies go

```
data/  <-  engine/  <-  table.py  <-  scripted.py, selfplay.py          (tests/ and tools/ read any of them)
                           ^
                    presenter.py  <-  themes/sanguosha.json             (pure Python: the model a page draws)
                    pacing.py  (the pace hook of a Table),  records.py
                           ^
                      ui/  <-  run.py                                     (PyQt5: the desktop page)
                           ^
             server.py (SharkLink: the messages of a page)  <-  serve.py (its small server),  web/ (the web page)
```

- `pokeshark/data/`: the cards, the heroes and skills, the modes — identifiers and numbers — and `words.py`, the words of the standard theme.
- `pokeshark/engine/`: `gameplay.py` (the turn engine: a coroutine that stops wherever a person is needed and plays the computer seats itself), `state.py`, `observation.py` (what a seat may see), `ai.py` (the computer's play), `match.py` (laying a game out from a seed), `stage1_match.py` (upstream's small test-play card slice, used by `tests/test_stage1_gameplay.py` only), `actions.py`, `kinds.py`, `random_stream.py`.  It imports the standard library and `data/` only: no Qt, no window, no network, no JSON.
- `pokeshark/table.py`: `Table`.  Four kinds of numbered request (`play`, `prompt`, `present`, `spectate`); an answer is checked as a whole before anything moves (`Refused`); `view(seat)` and `events(seat)` are cut per seat; `record` is the seed, the setup and the answers, and `Table.replay` plays it again.  A page or a server talks to nothing else.
- `pokeshark/server.py`: `SharkLink`, the one place that handles what a page and the server say to each other (JSON messages with a version: `open`, `answer`, `leave` from the page; `form`, `table`, `refused`, `status` to it).  It knows nothing of sockets: it talks through the `send` it is given, so `serve.py` and the lobby of Pokemon Battle Env use this one copy.  Nothing a page sends is trusted: the shape of a set-up is checked here, whether the words are known is the table's to say, an answer is checked by the table before anything moves, and each request is answered by its own number.
- `pokeshark/web/`: the web page.  `shark.js` is a classic script on one global (`PokeShark`, no build step) in three parts: `read()` and `readForm()` say what the page shows (pure; nothing looks at an element), `Client` decides what a click or the clock answers, by the page's copy of the rules of a click (`plan`, `Choice`, mirrored from `presenter.py`; it talks through the `send` and the clock it is given), the rest draws a reading into the element and connects the WebSocket.  `mount(element, {ws, embedded, leave})` is how the lobby of Pokemon Battle Env puts it on a page of its own; `index.html` of this directory carries the script with `data-ws`, which mounts the page on its own.  `shark.css` is the desktop page's colours and layout, every rule under `.sk`.  No word of the model is ever parsed as markup: the script has no `innerHTML`.
- `pokeshark/presenter.py`: `game_view(table, theme, seat, after)` is the model both pages draw — data a JSON file can carry, names and words from the theme, the sentences of the rules as the rules wrote them.  It also holds the rules of a click (`Choice`, `plan`, `click_card`, `click_seat`, `click_skill`, `click_button`, `use`, `cancel`): both pages ask it, and `shark.js` carries a copy function by function.  `pacing.py` says how long a cue is held (the `pace` hook of a `Table`: the pauses change nothing in the game).  `themes/sanguosha.json` is written from the data by `tools/make_theme.py`.  `records.py` keeps the games that ended.
- `pokeshark/ui/`: `page.py` holds `SharkPage`, the whole game as one control (the set-up, the table, the end), driven by one `QTimer` on the thread of the window; the other modules are the pieces it shows: `setup_panel`, `table_view` (with the stage and the piles), `seat` (a plate taller than wide), `skills` (the region of my skills), `hand` (the cards one mostly under the next), `card`, `panels` (the line above the table, the log, the end), `action_bar`, `label`, `theme`.  `tests/shark_views/` holds seven samples of the model; `SharkPage.present(model)` draws one with no game behind it.
- The rules read identifiers (`sha`, `guanyu`, `lord`), never a word of a language.  `tests/test_rule_keys.py` fails on a Chinese word that the engine compares, looks something up by or cuts a string at.  A page writes no name of the game either: it takes it from the model.

## Rules of work

- The user's spec for staged delivery applies (`~/agent_delivery_rules.md` on the machine it was written on): scope the task, stage what is not small, deliver a Checkpoint per stage (PREVIEW, REVIEW, READY or BLOCKED), and wait for the user's word between stages.  A Checkpoint says what was run and with what result, and what was not verified.
- Commit only when the user says commit, push only on "push", open a pull request only on "开 PR".  Work on a branch; one pull request per feature, squash-merged by the user.  `git add` named paths, never `-A`.
- A change to the rules or the data that is not meant to change a game has to leave the corpus identical: record before, compare after.  When a difference is intended, write down first which games may differ and why, and add a test that fails without the change.
- A change to the presenter, to the theme or to the rules changes the samples of `tests/shark_views/`.  That is meant to be seen: write the reason in `docs/CHANGELOG.md`, then run `python -m tests.sample_views --write`.
- The page is looked at, not only tested: its pictures are taken offscreen at the sizes the lobby's main area has -- under the head of its page 1136 × 716 at 1440 × 900 and 1062 × 584 at 1366 × 768, the least size 900 × 560, and 720 × 456 where the lobby scrolls -- and no page is called right before they were looked at.  The web page is looked at in a headless browser at 1240 × 820 and at the three phone sizes (390 × 844, 360 × 640, 844 × 390): no horizontal scrollbar, nothing a finger touches under 40 × 40, no box of the page standing on another, and wherever the page is not a column that scrolls, the keys inside the window. Mounted on the web page of the lobby (`.sk-embedded`: the lobby gives the page its element, never smaller than 900 × 560 on a desk), it is looked at there too: the room its page has at 1440 × 900 and 1366 × 768 (1136 × 716 and 1062 × 584), the least window (scrolling), and the three phone sizes.  What the page reads is compared with the desktop page by `tests/test_shark_client_js.py`; what the elements show is looked at, not tested.
- The machine is shared: never run two test suites at once, and end only processes you started.
- A problem whose fix fails its verification for the third time is stopped and reported (where it is stuck, what was tried, what is left); the test–fix rounds of a stage are counted from the first run.

## Pitfalls

- The engine keeps only its last 400 log lines.  The table keeps its own copy; anything that reads `engine.logs` of a long game directly loses its beginning.
- The engine seats one person, `"P1"` (`table.HUMAN`), and treats that seat specially in several places.  Requests, answers and views are per seat already; hot seat and network play wait for the engine.
- A game is reproducible from its seed only when nothing draws from the module-level `random` and no draw precedes the game; the tests' scripted player has a generator of its own.
- The corpus's scenarios come from `tools/corpus.py` (seed = base + index, a hero and an identity by index): the same function defines them for the recordings and for `tests/test_corpus.py`.
- The stage keeps the cards of the action before an action that shows none (how an answer came out), and a pause that shows nothing in particular leaves it as it is: the tests of the presenter say how.
- A `QStackedLayout` gives each of its pages its whole rectangle and keeps no margin: the margin of the page is kept by a layout of the page's own that holds the stack.
- A label whose words wrap is `ui/label.WrappedLabel`.  Qt's way with such a label (`heightForWidth`) comes out short inside a panel that a layout centres and after the label was painted; a `QLabel` asks for that way again at every `setText`; and an explicit `setMinimumHeight` stands in place of the height the layout would read from the label.  The wrapped label measures its words itself and is laid out by its hints.
- After the words of a wrapped label change, Qt takes a few turns of the event loop to give the panel its new height: a test settles the loop before it measures.
- A widget taken out of a layout with `deleteLater()` alone stays drawn until the event loop gets to it: hide it and take it from its parent first (the hand, the action bar and the chips of a seat do).
- Under PyQt an exception raised in a slot ends the process: the slots of the page are `guarded`, which logs it, says so on the page and stops the timer.
- `QIntValidator`'s range and the ids of a `QButtonGroup` must fit in 32 bits.  The page's settings are `QSettings` or a dictionary: a `QSettings` has no `in` and no item assignment (it is asked with `contains`, `value` and `setValue`), and a test that lets the page make its own gives it a file of the test's -- ``QSettings`` in ``ui/page.py`` patched with a subclass -- never the player's.
- A widget is shown only once it has its parent, which is once its layout is in the page (a widget put into a layout that is not in the page yet still has none).  Shown without one it is a window of its own for a moment, and takes the focus from the window the page is on: in the lobby the row that is on then draws without its focus ring (`tests/test_shark_ui.py`, `NoWindowOfItsOwnTests`).
- What depends on a font (a label's height, a button's width, how many rows chips take) differs between machines: a test of the page asserts what a stylesheet fixes or how things stand to each other, not such a number.
- The page is drawn without a display under `QT_QPA_PLATFORM=offscreen` (the tests set it); for pictures with the Chinese words in a real font, `FONTCONFIG_FILE` has to name a font file that has them.
- `cd` inside a shell call persists in this environment: use a subshell, `( cd ... && ... )`, or absolute paths.
- On the web a pause is held by the page: the server's pacer runs at 1× and the page divides `request.ms` by its own speed.  The page answers each request once (`Client.answered`); a refusal of that request number sets it free again.
- The page served by `serve.py` has a policy that forbids `eval`: a Playwright `wait_for_function` takes a function (`() => (…)`), not a bare expression.
- In node there is no `localStorage` (Node 26 warns when it is touched): the script keeps nothing where there is no document, and a test gives the client a `store` of its own.  The script is loaded with `require(path)` and read from `globalThis.PokeShark`.
- A test that drives the client with a clock of its own counts the steps from the model: the first step is the model itself, each `do` one more.
- On the web the page is as tall as the window, or as the room the lobby's page gives it; when the line under the hand needs more (its picture buttons in two rows at the least size) it is taller, and the window (or the lobby's page) scrolls.  The log's view asks for no height of its own (`contain: size`), so that it is what gives way; a phone's column takes that off (`contain: none`).  The desktop page is taller there too: the line under the hand says its least height from what it holds (`ActionBar._share`), the page its least size from the page it shows (`SharkPage._keep_least`), and the window takes it from the page.  A least height set by hand stands in Qt's eyes in place of the one the layout asks for, and a layout never says less than the least size its widget was given and keeps what it said from the last time it laid things out -- so nothing sets one on the page or on the window without saying it again, and the page asks the layout of the page it shows.
- Held sideways (under 560 high) the web page is two blocks from 720 wide -- the table on the left; my plate and skills, the line that answers, the hand and the log on the right, every row as tall as what it holds -- and the column of an upright phone below that.
