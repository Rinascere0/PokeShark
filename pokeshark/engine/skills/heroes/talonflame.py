"""烈箭隼 (talonflame)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Jifeng(Skill):
    """疾风: 其他角色回合开始或结束时，你可以对其使用一张【杀】。"""

    id = "jifeng"
    offensive = True

    def on_turn_started(self, g, ev) -> AnyGenerator:
        yield from self._at(g, ev)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        yield from self._at(g, ev)

    def _at(self, g, ev) -> AnyGenerator:
        seat = ev.player
        if seat == ev.who or not g.alive(seat) or not g.alive(ev.who):
            return
        kills = tuple(card_id for card_id in g.hand(ev.who)
                      if g.card_kind(card_id) == "sha" and g.is_kill_target(ev.who, seat, card_id))
        if not kills:
            return
        if not (yield from g.ask_yes(self, ev.who, f"{g.name(seat)}的回合开始或结束；可以对其使用一张【杀】。")):
            return
        chosen = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="card"), self.name, f"对{g.name(seat)}使用一张【杀】。",
                                        kills, category="use", pick="least")
        if chosen and g.alive(seat) and g.alive(ev.who):
            yield from g.use_card(ev.who, chosen[0], (seat,), said=False)


@register
class Menggong(Skill):
    """猛攻: 每回合限一次，当你需要使用或打出【杀】时，你可以展示所有手牌。若其中没有【杀】，则你可以亮出
    牌堆顶一张牌。若此牌为【杀】，你立刻将其使用或打出；否则，你获得之。"""

    id = "menggong"
    limit = "turn"
    offensive = True
    ai_value = 80
    ai_feature = "kill"

    def _free(self, g, player_id: str) -> bool:
        return g.times_used(player_id, self.id, "turn") == 0

    def _bare(self, g, player_id: str) -> bool:
        return all(g.card_kind(card_id) != "sha" for card_id in g.hand(player_id))

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        if not self._free(g, player_id) or not self._bare(g, player_id) or not g._can_use_kill(player_id):
            return ()
        return g.card_targets(player_id, "sha")

    def _reveal(self, g, player_id: str) -> AnyGenerator:
        """The hand is shown; the top card of the draw pile is turned over and lies where a used card lies."""
        if g.hand(player_id):
            yield from g.show_hand(player_id)
        shown = g.reveal_top(1, self.name)
        return shown[0] if shown else None

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        card_id = yield from self._reveal(g, player_id)
        if card_id is None or not g.alive(player_id):
            return
        if g.card_kind(card_id) == "sha" and target_id and g.alive(target_id):
            yield from g.use_card(player_id, card_id, (target_id,), said=False)
        elif g.in_resolving(card_id):
            yield from g.obtain(player_id, (card_id,))

    def as_response(self, g, player_id: str, kind: str) -> tuple[tuple[str, str], ...]:
        if kind != "sha" or not self._free(g, player_id) or not self._bare(g, player_id):
            return ()
        return ((self.id, "猛攻：展示所有手牌，亮出牌堆顶一张牌"),)

    def respond(self, g, player_id: str, kind: str, card_id: str) -> AnyGenerator:
        g.count_use(player_id, self.id, "turn")
        shown = yield from self._reveal(g, player_id)
        if shown is None:
            return None
        if g.card_kind(shown) == "sha":
            return shown                  # it lies where a used card lies: the engine pays it as the answer
        yield from g.obtain(player_id, (shown,))
        return None
