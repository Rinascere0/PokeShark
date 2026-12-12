"""龙头地鼠 (excadrill)."""

from __future__ import annotations

from pokeshark.engine.skills import Skill, register


@register
class Poge(Skill):
    """破格: 锁定技，每当其他角色对你触发锁定技时，你无视之，并摸一张牌。

    Nothing is done here.  Wherever a locked skill of another player would act on a player, the rules ask ``applies``
    (``rules.py``) whether it reaches it; where that player has 破格 it does not -- the effect is left out, a line is
    said, and a card is drawn for it.
    """

    id = "poge"
    kind = "locked"
