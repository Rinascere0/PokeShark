"""烈箭隼 (talonflame)."""

from __future__ import annotations

from pokeshark.data.cards import is_kill_kind
from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Jifeng(Skill):
    """疾风: 每轮限两次，其他角色准备阶段开始或结束阶段结束时，你可对其使用【杀】，同一回合限一次。"""

    id = "jifeng"
    offensive = True

    def on_turn_started(self, g, ev) -> AnyGenerator:
        yield from self._at(g, ev)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        yield from self._at(g, ev)

    def _at(self, g, ev) -> AnyGenerator:
        seat = ev.player
        if (seat == ev.who or not g.alive(seat) or not g.alive(ev.who)
                or g.times_used(ev.who, self.id, "round") >= 2 or g.times_used(ev.who, self.id, "turn")):
            return
        kills = tuple(card_id for card_id in g.hand(ev.who)
                      if is_kill_kind(g.card_kind(card_id)) and g.is_kill_target(ev.who, seat, card_id))
        if not kills:
            return
        chosen = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="card"), self.name,
                                        f"{g.name(seat)}的回合开始或结束；可以对其使用一张【杀】（每轮限两次，同一回合限一次）。", kills,
                                        category="use", pick="least", optional=True, word="不发动", want=True)
        if not chosen:
            return
        if chosen and g.alive(seat) and g.alive(ev.who):
            g.count_use(ev.who, self.id, "round", "turn")
            yield from g.use_card(ev.who, chosen[0], (seat,), said=False)


@register
class Menggong(Skill):
    """猛攻: 每轮限两次，需要使用或打出【杀】且手牌无【杀】时，你可展示手牌并亮出牌堆顶一张牌。若为此次
    可用的【杀】，使用或打出之；否则获得之，本轮此技能失效。"""

    id = "menggong"
    limit = "round"
    limit_times = 2
    offensive = True
    ai_value = 80
    ai_feature = "kill"

    def _free(self, g, player_id: str) -> bool:
        # a flag of 0 is no flag at all, so the round is kept one up: the mark stands for round + 1
        return (g.times_used(player_id, self.id, "round") < 2
                and g.flag(player_id, "menggong_off") != g.state.round_number + 1)

    def _bare(self, g, player_id: str) -> bool:
        return all(not is_kill_kind(g.card_kind(card_id)) for card_id in g.hand(player_id))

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
        if is_kill_kind(g.card_kind(card_id)) and target_id and g.alive(target_id):
            yield from g.use_card(player_id, card_id, (target_id,), said=False)
        elif g.in_resolving(card_id):
            yield from g.obtain(player_id, (card_id,))
            g.set_flag(player_id, "menggong_off", g.state.round_number + 1)
            g.say(self, player_id, "本轮此技能失效")

    def as_response(self, g, player_id: str, kind: str) -> tuple[tuple[str, str], ...]:
        if kind != "sha" or not self._free(g, player_id) or not self._bare(g, player_id):
            return ()
        return ((self.id, "猛攻：展示手牌，亮出牌堆顶一张牌"),)

    def respond(self, g, player_id: str, kind: str, card_id: str) -> AnyGenerator:
        g.count_use(player_id, self.id, "round")
        shown = yield from self._reveal(g, player_id)
        if shown is None:
            return None
        if is_kill_kind(g.card_kind(shown)):
            return shown                  # it lies where a used card lies: the engine pays it as the answer
        yield from g.obtain(player_id, (shown,))
        g.set_flag(player_id, "menggong_off", g.state.round_number + 1)
        g.say(self, player_id, "本轮此技能失效")
        return None
