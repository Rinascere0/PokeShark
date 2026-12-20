"""Player intents and interruption prompts shared by the engine and UI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class ActionIntent:
    actor_id: str
    card_id: str | None = None
    skill_id: str | None = None
    target_ids: tuple[str, ...] = ()
    cost_card_ids: tuple[str, ...] = ()
    choice: str | None = None
    named_targets: bool = False
    """The seats were named with the answer (2026-12-17, the user's word: every multi-target scene names them
    from the first click) -- where a use would ask for seats more (方天画戟's extras, 升拳's), they are not
    asked: the seats on the intent are all of them.  The computer's own intents leave it False and are asked
    as they always were."""


@dataclass(frozen=True, slots=True)
class GameAction:
    action_id: str
    label: str
    intent: ActionIntent
    target_options: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ChoiceOption:
    choice_id: str
    label: str
    category: str
    value: Any = None
    tip: str = ""
    """What the option says at length where its label is short (a button named 背水: 2026-12-20, the user's word -- the
    button says the keyword, what it does is shown when the mouse rests on it)."""


@dataclass(frozen=True, slots=True)
class DecisionRequest:
    kind: str
    player_id: str
    title: str
    message: str
    options: tuple[ChoiceOption, ...]
    min_choices: int = 1
    max_choices: int = 1
    context: tuple[tuple[str, Any], ...] = ()
