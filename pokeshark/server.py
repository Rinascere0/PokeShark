"""The one place that handles what a page and the server say to each other.

The game runs on the server; a page is the screen of the one seat a person plays.  ``SharkLink`` takes the
messages of one page, checks them and hands them to a ``Table``, and sends the page what to draw -- the model
the desktop page draws too (``presenter.game_view``).  It knows nothing of sockets: it talks through the
``send`` it is given, so the small server of ``serve.py``, a test and the lobby of Pokemon Battle Env all use
this one copy.

Messages are JSON objects with a version.  The server to the page: ``form`` (what the set-up offers, the codex beside
it -- the 图鉴 the set-up page opens, ``presenter.codex_view``, 2026-12-17 --, the name of the theme and the games kept), ``table`` (a model of the game; its ``log`` and ``sounds`` hold what is new since the
model before), ``refused`` (which request, and why), ``status`` (a sentence; when a game broke, the form follows
and the page is back at the set-up).  The page to the server::

    {"v": 1, "kind": "open", "mode": ..., "difficulty": ..., "hero": ..., "identity": ..., "seed": ...}
    {"v": 1, "kind": "answer", "request": 12, "answer": {"type": "action", "id": ...}}
    {"v": 1, "kind": "leave"}

An answer is one the table takes -- ``presented``, ``next``, ``skip``, ``action``, ``choice``, ``end``,
``pick`` (2026-12-25: the hero of the pick of heroes) or ``resign`` -- or ``{"type": "auto"}``: the computer
answers for the player (托管).

Nothing the page sends is trusted.  The set-up has to be one of the form's; a request is answered by its own
number; the table checks every answer before anything moves (``Refused``: the game, its random numbers and its
log are as they were); ``auto`` is taken for the player's own play or prompt only.  Pauses are held by the page
(it is told ``request.ms``) and acknowledged with ``presented``.  One link has one game at a time: ``open``
drops the game that was on, ``leave`` drops it and sends the form again, and a game that did not end is not kept.
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Mapping

from pokeshark import pacing, presenter, records
from pokeshark.table import HUMAN, PICK, PLAY, PROMPT, Refused, Table, TableSetup

LOG = logging.getLogger("pokeshark.server")
VERSION = 1
"""The version of the messages; a page and a server that do not have the same one do not talk."""
WORD_LIMIT = 64
"""How long a word of the set-up may be (a mode, a difficulty, a hero, an identity)."""
SEED_TOP = 10 ** 9 - 1
"""The largest seed; the same as the set-up's field on the desktop."""
AUTO = "auto"
"""The answer by which the page asks the computer to answer for the player."""
KEYS = {"open": ("v", "kind", "mode", "difficulty", "hero", "identity", "seed"),
        "answer": ("v", "kind", "request", "answer"),
        "leave": ("v", "kind")}
"""The keys of each message of the page, and no others."""
SETUP_KEYS = ("mode", "difficulty", "hero", "identity", "seed")
"""What a page says of the game it opens."""
OPTIONAL = {"pool", "pick"}
"""The keys a message may carry beside its own: ``open`` may say ``pool`` (which heroes are drawn from: standard,
wild or all; since 2026-12-15 the wild kingdom with the packs it names on, ``wild+B00+E01``; left out or null:
standard) and ``pick`` (2026-12-25: the pick of heroes, ``engine/draft.py``; left out or null: the heroes are
drawn, as they always were).  A page of before there were more heroes than twenty-five sends none."""
WENT_WRONG = "这一局没有走通；请重新开局。"
ART_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".ttf": "font/ttf", ".otf": "font/otf"}
"""The type each file of a theme's art is given in."""


def art_file(address: Any, theme: presenter.Theme | None = None) -> tuple[Path, str] | None:
    """The file of the theme's art that ``address`` names, and the type to give it in; None when the theme has no such
    file.  Both servers give the pictures through this one -- ``serve.py`` under ``/art/`` and the lobby of Pokemon
    Battle Env under ``/shark/art/`` -- and the address is looked up among the theme's own (``Theme.art_path``),
    never joined to a directory: what a page asks for cannot be anything but a picture the theme has."""
    found = (theme if theme is not None else presenter.Theme.load()).art_path(address if isinstance(address, str) else None)
    if found is None:
        return None
    return found, ART_TYPES.get(found.suffix.lower(), "application/octet-stream")


class Gone(Exception):
    """The page is no longer there: what was sent to it could not be sent."""


class SharkLink:
    """What one page says to the server, and what it is told back.

    ``send`` takes a message (a dictionary) and gives it to the page.  ``data_dir`` is where the games that ended
    are kept (``saves/`` of the repository by default) and ``where`` is written into each record (``standalone``,
    ``lobby``).  ``theme`` is the words of the page (the default theme).
    """

    def __init__(self, send: Callable[[Mapping[str, Any]], None], *, data_dir=None, where: str = "standalone",
                 theme: presenter.Theme | None = None) -> None:
        self._send = send
        self._data_dir = Path(data_dir) if data_dir is not None else Path(__file__).resolve().parents[1] / "saves"
        self._where = where
        self._theme = theme if theme is not None else presenter.Theme.load()
        self._table: Table | None = None
        self._after = 0                      # the seq of the last model sent: what comes after is new

    @property
    def table(self) -> Table | None:
        """The game on this link, or None when none is."""
        return self._table

    @property
    def data_dir(self) -> Path:
        """Where the games that ended are kept."""
        return self._data_dir

    def hello(self) -> None:
        """The page is here: tell it what the set-up offers."""
        self._say_form()

    def handle(self, message: Any) -> None:
        """One message of the page, as JSON decoded it.  Nothing a page sends raises out of here except ``Gone``:
        what is wrong is refused, and what breaks in the game is logged, said, and the game is dropped."""
        try:
            self._take(message)
        except Gone:
            raise
        except Exception:                              # noqa: BLE001 - the page must not be able to stop the server
            LOG.exception("what the page sent did not go through")
            self._drop()
            self._say("status", text=WENT_WRONG)
            self._say_form()                              # the page is back at the set-up, the sentence still on it

    def close(self) -> None:
        """The page is gone: the game is dropped (one that had ended was kept when it ended)."""
        self._drop()

    def refuse(self, detail: str) -> None:
        """Say that what the page sent is not a message at all (a transport says so for what it cannot decode)."""
        self._refuse(None, "message", detail)

    # -- the messages -----------------------------------------------------------------------------------------

    def _take(self, message: Any) -> None:
        if not isinstance(message, Mapping):
            self._refuse(None, "message", "a message is an object")
            return
        version, kind = message.get("v"), message.get("kind")
        if type(version) is not int or version != VERSION or not isinstance(kind, str) or kind not in KEYS:
            self._refuse(None, "message", f"a message is one of {', '.join(KEYS)} of version {VERSION}")
            return
        if set(message) - (OPTIONAL if kind == "open" else set()) != set(KEYS[kind]):
            self._refuse(None, "message", f"a message of kind {kind} has the keys {', '.join(KEYS[kind])}")
            return
        if kind == "leave":
            self._drop()
            self._say_form()
        elif kind == "open":
            self._open(message)
        else:
            self._answer(message)

    def _open(self, message: Mapping[str, Any]) -> None:
        """Begin a game as the page asks; the game that was on is dropped (kept already if it had ended)."""
        wrong = self._setup_problem(message)
        if wrong is not None:
            self._refuse(None, "setup", wrong)
            return
        try:
            table = Table(TableSetup(**{key: message[key] for key in SETUP_KEYS},
                                     hero_pool=message.get("pool") or "standard",
                                     pick=bool(message.get("pick"))), presentation=True,
                          pace=pacing.Pacer())
            table.start()
        except ValueError as error:                    # what the table says of a set-up it does not know
            self._refuse(None, "setup", str(error))
            return
        except Exception:                              # noqa: BLE001 - said to the page, logged here
            LOG.exception("a game could not be begun")
            self._drop()
            self._say("status", text=WENT_WRONG)
            self._say_form()                              # the page is back at the set-up, the sentence still on it
            return
        self._drop()
        self._table, self._after = table, 0
        self._say_table()

    def _setup_problem(self, message: Mapping[str, Any]) -> str | None:
        """Why the set-up of an ``open`` cannot even be tried, or None when its shape is right (whether the words
        are ones the game knows is the table's to say)."""
        for key in ("mode", "difficulty"):
            word = message[key]
            if not isinstance(word, str) or not word or len(word) > WORD_LIMIT:
                return f"{key} is a word of the form"
        for key in ("hero", "identity", "pool"):
            word = message.get(key)
            if word is not None and (not isinstance(word, str) or len(word) > WORD_LIMIT):
                return f"{key} is a word of the form, or nothing"
        pick = message.get("pick")
        if pick is not None and not isinstance(pick, bool):
            return "pick is true or false, or nothing"
        seed = message["seed"]
        if seed is not None and (type(seed) is not int or not 0 <= seed <= SEED_TOP):
            return f"seed is a whole number from 0 to {SEED_TOP}, or nothing"
        return None

    def _answer(self, message: Mapping[str, Any]) -> None:
        table = self._table
        number = message["request"]
        if type(number) is not int:
            self._refuse(None, "message", "request is the number of the request answered")
            return
        if table is None or table.pending is None:
            self._refuse(number, "no_request", "no game is waiting for an answer")
            return
        pending = table.pending
        if number != pending.id:
            self._refuse(number, "stale_request", f"waiting for {pending.id}, not {number}")
            return
        answer = message["answer"]
        if isinstance(answer, Mapping) and answer.get("type") == AUTO:
            if pending.kind not in (PLAY, PROMPT, PICK) or pending.seat != HUMAN:
                self._refuse(number, "not_allowed", "the computer answers for the player's own play, prompt or pick only")
                return
            answer = table.computer_answer()
        try:
            table.step(number, answer, seat=HUMAN)
        except Refused as error:                       # the table's own check: nothing has moved
            self._refuse(error.request_id, error.reason, error.detail)
            return
        except Exception:                              # noqa: BLE001 - said to the page, logged here
            LOG.exception("an answer the table took did not play")
            self._drop()
            self._say("status", text=WENT_WRONG)
            self._say_form()                              # the page is back at the set-up, the sentence still on it
            return
        self._say_table()

    # -- what is sent -----------------------------------------------------------------------------------------

    def _say_form(self) -> None:
        try:
            stats = records.summary(self._data_dir)
        except OSError as error:
            LOG.warning("the records in %s could not be read: %s", self._data_dir, error)
            stats = None
        self._say("form", form=presenter.setup_form(self._theme), codex=presenter.codex_view(self._theme), stats=stats,
                  name=self._theme.name)

    def _say_table(self) -> None:
        table = self._table
        model = presenter.game_view(table, self._theme, after=self._after)
        self._after = model["seq"]
        if model["result"] is not None:
            self._keep(table)
        self._say("table", view=model)

    def _keep(self, table: Table) -> None:
        """Write the record of a game that ended."""
        record = dict(table.record, written=datetime.now().isoformat(timespec="seconds"), where=self._where)
        try:
            records.append(self._data_dir, record)
        except OSError as error:
            LOG.warning("the record of the game could not be written to %s: %s", self._data_dir, error)
            self._say("status", text="这一局的战绩没有记下来。")

    def _refuse(self, request: int | None, reason: str, detail: str = "") -> None:
        self._say("refused", request=request, reason=reason, detail=detail or reason)

    def _say(self, kind: str, **fields: Any) -> None:
        try:
            self._send({"v": VERSION, "kind": kind, **fields})
        except Exception as error:                     # noqa: BLE001 - how it failed is the transport's story
            raise Gone(type(error).__name__) from None

    def _drop(self) -> None:
        self._table, self._after = None, 0
