"""妖火红狐 (delphox)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Moshu(Skill):
    """魔术: 出牌阶段限一次，你可以弃置所有手牌，然后从每名体力不小于你的角色依次获得一张手牌。"""

    id = "moshu"
    limit = "play"
    ai_value = 50

    def ready(self, g, player_id: str) -> bool:
        return any(g.hp_of(seat) >= g.hp_of(player_id) and g.hand(seat) for seat in g.seats(others_of=player_id))

    def ai_want(self, view) -> bool:
        own = next(player for player in view.players if player.player_id == view.viewer_id)
        return own.hand_count < own.hp + 1

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        hand = g.hand(player_id)
        if hand:
            yield from g.discard_of(player_id, hand, self)
        for seat in g.seats(others_of=player_id):
            if g.hp_of(seat) >= g.hp_of(player_id) and g.hand(seat) and g.alive(player_id):
                yield from g.obtain(player_id, (g.state.random_stream.choice(g.hand(seat)),))
