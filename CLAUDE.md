# CLAUDE.md

This file gives Claude Code (claude.ai/code) the working knowledge for this repository.

## The project

- PokeShark is a card game of the Three Kingdoms kind (三国杀) for one player against the computer.  It will be re-themed (a Pokémon theme is planned) and runs in two places: on its own, and as a game in the lobby of [Pokemon Battle Env](https://github.com/Rinascere0/Pokemon_Battle_Env), where this repository is mounted at `games/pokeshark`.  The plan of the whole is that repository's `docs/plans/POKESHARK.md`.
- What is here now is the first stage: the rules (`pokeshark/engine/`), the game table (`pokeshark/table.py`) and a command line.  There is no window and no web page yet.
- The rules come from [pixel-sanguosha](https://github.com/Zody-4/pixel-sanguosha) (MIT): `NOTICE.md` says what was taken, `docs/RULES_CORE.md` (Chinese) what was changed and how it is checked.
- Licence: Apache-2.0 (`LICENSE`) for the code written for PokeShark; what was taken from pixel-sanguosha stays under MIT, and `NOTICE.md` names those files.  `NOTICE.md` is the repository's NOTICE file in the sense of section 4(d) of the Apache License.
- Python 3.12 only.  The package needs the standard library alone.  Only other code imports `pokeshark` — the host repository does — never the other way round: nothing in `pokeshark/` may import from outside itself.
- Language: code, comments and commit messages in English; what is under `docs/` in Chinese.  `README.md` and this file are English.

## Commands

From the root, with a Python 3.12 interpreter as `python` (check `python --version` first):

```bash
python -m unittest discover -s tests -t .                      # the whole suite, a few seconds
python -m unittest tests.test_table -v                         # one module, class or test
POKESHARK_CORPUS=all python -m unittest tests.test_corpus      # replays all 1,800 recorded games, half a minute
python tools/corpus.py record --tree . --out /tmp/before.jsonl           # before a change to the rules or the data
python tools/corpus.py compare /tmp/before.jsonl tests/corpus/baseline.jsonl --tree .   # and after it
python -m pokeshark.selfplay --mode duel --seed 20261207       # a game in the terminal
```

There is no linter or formatter configured.

## Layout, and which way dependencies go

```
data/  <-  engine/  <-  table.py  <-  scripted.py, selfplay.py          (tests/ and tools/ read any of them)
```

- `pokeshark/data/`: the cards, the heroes and skills, the modes — identifiers and numbers — and `words.py`, the words of the standard theme.
- `pokeshark/engine/`: `gameplay.py` (the turn engine: a coroutine that stops wherever a person is needed and plays the computer seats itself), `state.py`, `observation.py` (what a seat may see), `ai.py` (the computer's play), `match.py` (laying a game out from a seed), `stage1_match.py` (upstream's small test-play card slice, used by `tests/test_stage1_gameplay.py` only), `actions.py`, `kinds.py`, `random_stream.py`.  It imports the standard library and `data/` only: no Qt, no window, no network, no JSON.
- `pokeshark/table.py`: `Table`.  Four kinds of numbered request (`play`, `prompt`, `present`, `spectate`); an answer is checked as a whole before anything moves (`Refused`); `view(seat)` and `events(seat)` are cut per seat; `record` is the seed, the setup and the answers, and `Table.replay` plays it again.  A page or a server talks to nothing else.
- The rules read identifiers (`sha`, `guanyu`, `lord`), never a word of a language.  `tests/test_rule_keys.py` fails on a Chinese word that the engine compares, looks something up by or cuts a string at.

## Rules of work

- The user's spec for staged delivery applies (`~/agent_delivery_rules.md` on the machine it was written on): scope the task, stage what is not small, deliver a Checkpoint per stage (PREVIEW, REVIEW, READY or BLOCKED), and wait for the user's word between stages.  A Checkpoint says what was run and with what result, and what was not verified.
- Commit only when the user says commit, push only on "push", open a pull request only on "开 PR".  Work on a branch; one pull request per feature, squash-merged by the user.  `git add` named paths, never `-A`.
- A change to the rules or the data that is not meant to change a game has to leave the corpus identical: record before, compare after.  When a difference is intended, write down first which games may differ and why, and add a test that fails without the change.
- The machine is shared: never run two test suites at once, and end only processes you started.
- A problem whose fix fails its verification for the third time is stopped and reported (where it is stuck, what was tried, what is left); the test–fix rounds of a stage are counted from the first run.

## Pitfalls

- The engine keeps only its last 400 log lines.  The table keeps its own copy; anything that reads `engine.logs` of a long game directly loses its beginning.
- The engine seats one person, `"P1"` (`table.HUMAN`), and treats that seat specially in several places.  Requests, answers and views are per seat already; hot seat and network play wait for the engine.
- A game is reproducible from its seed only when nothing draws from the module-level `random` and no draw precedes the game; the tests' scripted player has a generator of its own.
- The corpus's scenarios come from `tools/corpus.py` (seed = base + index, a hero and an identity by index): the same function defines them for the recordings and for `tests/test_corpus.py`.
- `cd` inside a shell call persists in this environment: use a subshell, `( cd ... && ... )`, or absolute paths.
