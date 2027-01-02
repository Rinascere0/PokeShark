"""A scripted player: decides from what it is shown, the same way every time.

``active`` plays what it can, ``passive`` ends every turn; both answer prompts by the numbers the request
gives.  The tests drive whole games with it and ``python -m pokeshark.selfplay --player active|passive``
plays one in the terminal.  The player has a random generator of its own, so it touches neither the
random numbers of a game nor the module ``random``.
"""
from __future__ import annotations

import random

SHAPE_PROMPTS = frozenset({"axe_payment", "ganglie", "environment_aqua_ring"})   # pass, take the damage, or discard two different cards
PLAYS_PER_TURN = 10                                     # a stop, in case a rule would let a player go round and round


class ScriptedPlayer:
    def __init__(self, seed: int = 0, style: str = "active") -> None:
        self.random = random.Random(seed)
        self.style = style
        self.turn = None
        self.played = 0

    def decide(self, request, view: dict | None = None) -> dict:
        if request.kind == "present":
            return {"type": "presented"}
        if request.kind == "spectate":
            if self.style == "passive" and self.random.random() < 0.25:
                return {"type": "skip"}
            return {"type": "next"}
        if request.kind == "play":
            if view is not None and view["turn"] != self.turn:
                self.turn, self.played = view["turn"], 0
            return self._play(request)
        return self._prompt(request)

    def _play(self, request) -> dict:
        if self.style == "passive" or not request.actions or self.played >= PLAYS_PER_TURN:
            return {"type": "end"}
        self.played += 1
        if self.random.random() < 0.15:
            return {"type": "end"}
        heal = [action for action in request.actions if action["id"].startswith("play:tao:")]
        if heal:
            return {"type": "action", "id": heal[0]["id"]}
        return {"type": "action", "id": self.random.choice(request.actions)["id"]}

    def _prompt(self, request) -> dict:
        options = request.options
        told = (request.context or {}).get("segment")
        if told is not None:
            return self._segment(request, told)
        if request.prompt in SHAPE_PROMPTS:
            shapes = [[option["id"] for option in options if option["category"] == category][:1]
                      for category in ("pass", "damage")]
            discards = [option["id"] for option in options if option["category"] == "discard"]
            if len(discards) >= 2 and request.min_choices <= 2 <= request.max_choices:
                shapes.append(self.random.sample(discards, 2))
            shapes = [shape for shape in shapes if shape and request.min_choices <= len(shape) <= request.max_choices]
            return {"type": "choice", "ids": self.random.choice(shapes)}
        if request.min_choices == 0 and (not options or self.random.random() < 0.1):
            return {"type": "choice", "ids": []}
        count = min(self.random.randint(request.min_choices, request.max_choices), len(options))
        passing = [option["id"] for option in options if option["category"] == "pass"]
        if count == 1 and passing and self.random.random() < 0.6:
            return {"type": "choice", "ids": passing[:1]}
        return {"type": "choice", "ids": self.random.sample([option["id"] for option in options], count)}

    def _segment(self, request, told: list) -> dict:
        """A 段 (``engine/segments.py``, 2026-12-21): what a person chooses between two effects of a skill is ONE
        question, answered place by place -- each place takes as many of what it offers after the places before it as
        it takes, and a place that offers nothing on that way is skipped; 取消 now and then, the whole not used.  What
        the request says of it is what the page is told (``context["segment"]``).  Until 2026-12-22 the script chose
        at random among all the options of the 段, and the table refused it: nine games of 齿轮怪 in sixteen ended on
        「0 chosen for feipan:how; between 1 and 1」."""
        passing = [option["id"] for option in request.options if option["category"] == "pass"]
        if passing and self.random.random() < 0.15:
            return {"type": "choice", "ids": passing[:1]}
        chosen: list[str] = []
        for place in told:
            after = place["after"]
            offered = after.get(" ".join(sorted(chosen)) or "*", after.get("*"))
            if not offered:
                continue                                    # the place is not on the way the places before went
            count = max(place["least"], min(self.random.randint(place["least"], place["most"]), len(offered)))
            chosen += self.random.sample(offered, count)
        return {"type": "choice", "ids": chosen}


def drive(table, player: ScriptedPlayer, until=lambda request: False, limit: int = 20000):
    """Answer request after request until ``until`` holds for one.  Returns that request, or None when the game
    ended first.  The table has to have been started."""
    for _ in range(limit):
        request = table.pending
        if request is None or until(request):
            return request
        table.step(request.id, player.decide(request, table.view(request.seat) if request.seat else None))
    raise AssertionError("the game did not come to the stop asked for")
