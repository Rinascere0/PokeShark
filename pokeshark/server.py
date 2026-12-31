"""The one place that handles what a page and the server say to each other.

The game runs on the server; a page is the screen of the one seat a person plays.  ``SharkLink`` takes the
messages of one page, checks them and hands them to a ``Table``, and sends the page what to draw -- the model
the desktop page draws too (``presenter.game_view``).  It knows nothing of sockets: it talks through the
``send`` it is given, so the small server of ``serve.py``, a test and the lobby of Pokemon Battle Env all use
this one copy.

Messages are JSON objects with a version.  The server to the page: ``form`` (what the set-up offers, the codex beside
it -- the 图鉴 the set-up page opens, ``presenter.codex_view``, 2026-12-17 --, the name of the theme and the games kept), ``table`` (a model of the game; its ``log`` and ``sounds`` hold what is new since the
model before; with ``again`` true -- 2026-12-29 -- the same moment once more, sent after the page set its marks of
identity: nothing moves in the game and the page only draws the model), ``refused`` (which request, and why),
``status`` (a sentence; when a game broke, the form follows and the page is back at the set-up).  The page to the
server::

    {"v": 1, "kind": "open", "mode": ..., "difficulty": ..., "hero": ..., "identity": ..., "seed": ...}
    {"v": 1, "kind": "answer", "request": 12, "answer": {"type": "action", "id": ...}}
    {"v": 1, "kind": "marks", "mode": "auto" | "manual", "roles": {"AI2": "rebel", "AI3": null}}
    {"v": 1, "kind": "leave"}

An answer is one the table takes -- ``presented``, ``next``, ``skip``, ``action``, ``choice``, ``end``,
``pick`` (2026-12-25: the hero of the pick of heroes) or ``resign`` -- or ``{"type": "auto"}``: the computer
answers for the player (托管).

The marks of identity (2026-12-29, the user's word: 标记身份，可选自动 或 手动) are the page's, not the game's: ``open``
says which way the page marks (``marks``: ``auto`` or ``manual``; nothing: ``auto``), and ``marks`` says the way and
the marks the player set by hand -- every one of them, a seat by the role it is marked with (a role that is null, or a
seat left out, is not marked).  The way may change while a game is on (the settings of the game: the user's word of the
same day), and the marks set by hand are kept whatever the way is -- shown by the manual way alone.  They are kept for
the models sent to that page alone (``presenter.RoleMarks``); the table does not hold them, the computer never reads
them and a record does not carry them.  A game being on, the model is sent again with ``again`` true.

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
        "marks": ("v", "kind", "mode", "roles"),
        "ping": ("v", "kind"),
        "leave": ("v", "kind")}
"""The keys of each message of the page, and no others."""
MARKS_MOST = 16
"""How many marked seats a ``marks`` message may name: no game of the rules has more seats than that."""
SETUP_KEYS = ("mode", "difficulty", "hero", "identity", "seed")
"""What a page says of the game it opens."""
OPTIONAL = {"pool", "pick", "marks"}
"""The keys a message may carry beside its own: ``open`` may say ``pool`` (which heroes are drawn from: standard,
wild or all; since 2026-12-15 the wild kingdom with the packs it names on, ``wild+B00+E01``; left out or null:
standard), ``pick`` (2026-12-25: the pick of heroes, ``engine/draft.py``; left out or null: the heroes are drawn,
as they always were) and ``marks`` (2026-12-29: how the page marks the identities it cannot see, ``auto`` or
``manual``; left out or null: ``auto``).  A page of before there were more heroes than twenty-five sends none."""
WENT_WRONG = "这一局没有走通；请重新开局。"
ART_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".ttf": "font/ttf", ".otf": "font/otf",
             ".wav": "audio/wav"}
"""The type each file of a theme's art is given in -- a sound of the kit of the battle's show included (``.wav``, since
2026-12-29: the lobby of Pokemon Battle Env asks this table through ``art_file`` too)."""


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
        self._marks = presenter.RoleMarks()
        """How the page marks the hidden identities and what it marked by hand; its own, not the game's.  None of the
        marks at the opening of a game, and the way the page kept (``marks`` of ``open``); the way and the marks as the
        page says them since (``marks`` of a message).  A mark left on a seat that is not at the table, or whose
        identity lies open, is shown nowhere."""

    @property
    def table(self) -> Table | None:
        """The game on this link, or None when none is."""
        return self._table

    @property
    def data_dir(self) -> Path:
        """Where the games that ended are kept."""
        return self._data_dir

    @property
    def marks(self) -> presenter.RoleMarks:
        """How the page marks the identities it cannot see (``presenter.RoleMarks``)."""
        return self._marks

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
        elif kind == "ping":
            # the page says it is still there (2026-12-29, the user's word: 有一小会没有操作，就显示断连了): answer it, so
            # that the page knows the way is open.  A frame received is life enough for ``serve.py``'s own reckoning
            # of the pages that stopped answering -- the game asks nothing of this
            self._say("pong")
        elif kind == "open":
            self._open(message)
        elif kind == "marks":
            self._set_marks(message)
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
            marks = presenter.RoleMarks(message.get("marks") or presenter.AUTO)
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
        self._table, self._after, self._marks = table, 0, marks
        self._say_table()

    def _set_marks(self, message: Mapping[str, Any]) -> None:
        """Keep how the page marks the hidden identities and what it marked by hand -- the way is the game's settings
        since the user's second word of 2026-12-29, and may change while a game is on --; a game being on, send its
        model again with the marks (``again``: nothing moved in the game)."""
        mode, roles = message["mode"], message["roles"]
        if not isinstance(mode, str) or mode not in presenter.MARKS:
            self._refuse(None, "message", f"identities are marked by {presenter.AUTO} or by {presenter.MANUAL}")
            return
        if not isinstance(roles, Mapping) or len(roles) > MARKS_MOST:
            self._refuse(None, "message", f"roles is an object of at most {MARKS_MOST} seats, each by the role it is marked with")
            return
        for seat_id, role in roles.items():
            if not isinstance(seat_id, str) or not seat_id or len(seat_id) > WORD_LIMIT:
                self._refuse(None, "message", "a mark names a seat by its id")
                return
            if role is not None and (not isinstance(role, str) or len(role) > WORD_LIMIT):
                self._refuse(None, "message", "a mark names a role by its id, or nothing")
                return
        # a role that is null is no mark; the marks set by hand are kept whatever the way is (shown by the manual way
        # alone), so that they stand again where the page comes back to it
        kept = {seat_id: role for seat_id, role in roles.items() if role is not None}
        self._marks = presenter.RoleMarks(mode, kept)
        if self._table is not None:
            self._say_table(again=True)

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
        marks = message.get("marks")
        if marks is not None and (not isinstance(marks, str) or len(marks) > WORD_LIMIT):
            return "marks is a word of the form (how the page marks the identities), or nothing"
        if marks is not None and marks not in presenter.MARKS:
            return f"marks is {presenter.AUTO} or {presenter.MANUAL} (how the page marks the identities), or nothing"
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

    def _say_table(self, *, again: bool = False) -> None:
        """Send the model of the game as it stands (with the page's marks of identity); ``again``: the same moment was
        sent already and only the marks were set since -- the page is told so, and keeps what it answered."""
        table = self._table
        model = presenter.game_view(table, self._theme, after=self._after, marks=self._marks)
        self._after = model["seq"]
        if model["result"] is not None and not again:
            self._keep(table)
        self._say("table", view=model, **({"again": True} if again else {}))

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
