"""How long a page holds each action it shows, so that a person can follow the game.

The rules never look at a clock.  A game that is shown stops wherever ``Table`` asks a ``present`` request, and
how long that stop lasts is decided here: by the kind of the action shown and by the speed chosen.  A game that is
not shown has no stops at all.
"""

from __future__ import annotations

SPEEDS = (1, 2, 4)
"""The speeds a player can choose from.  A stop at speed 2 lasts half of its time at speed 1, at speed 4 a quarter."""

HOLD_MS: dict[str | None, int] = {
    "play": 950,               # a card is used
    "response": 700,           # a card is played in answer to one
    "result": 420,             # how the answer came out
    "harvest": 700,            # 五谷丰登's cards are shown before the windows and the picks
    "effect": 700,             # the card a trick acted on, beside the trick (过河拆桥's, 顺手牵羊's)
    "equip": 700,              # a card goes into an equipment slot
    "damage": 650,             # a seat loses vigour
    "negate": 800,             # 无懈可击 cancels an effect
    "judgement": 900,          # a judgement card is turned over
    "judgement_replace": 700,  # a judgement card is changed for another
    "rescue": 750,             # a seat is saved while dying
    "draw": 700,               # the draw phase: the backs of the drawn cards fly to their seats
    "discard": 750,            # the discard phase: the discarded cards fly to the pile
    None: 160,                 # a stop that shows nothing in particular
}
UNKNOWN_HOLD_MS = 600
"""A cue of a kind this module does not know."""

SPECTATE_MS = 1100
"""How long the page of a spectator holds a stop before it asks to go on."""

AUTO_MS = 450
"""How long the page waits before it lets the computer answer for the player (托管)."""


def hold_ms(kind: str | None, speed: int = 1) -> int:
    """How long a cue of ``kind`` is held at ``speed``, in milliseconds."""
    if speed not in SPEEDS:
        raise ValueError(f"unknown speed: {speed!r}; one of {SPEEDS}")
    return HOLD_MS.get(kind, UNKNOWN_HOLD_MS) // speed


class Pacer:
    """The ``pace`` hook of a ``Table``: called with the kind of the cue shown, it answers the hold in milliseconds.
    The speed may change while the game goes on; the next stop is held at the speed of that moment."""

    def __init__(self, speed: int = 1) -> None:
        self.speed = speed

    def __call__(self, kind: str | None) -> int:
        return hold_ms(kind, self.speed)
