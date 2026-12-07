"""The players the tests drive a table with: the scripted player is ``pokeshark.scripted``."""
from __future__ import annotations

from pokeshark.scripted import ScriptedPlayer  # noqa: F401  (the tests import it from here)


def drive(table, player: ScriptedPlayer, until=lambda request: False, limit: int = 20000):
    """Answer request after request until ``until`` holds for one.  Returns that request, or None when the game
    ended first.  The table has to have been started."""
    for _ in range(limit):
        request = table.pending
        if request is None or until(request):
            return request
        table.step(request.id, player.decide(request, table.view(request.seat) if request.seat else None))
    raise AssertionError("the game did not come to the stop asked for")
