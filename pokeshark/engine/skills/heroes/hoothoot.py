"""猫头夜鹰 (hoothoot)."""

from __future__ import annotations

from pokeshark.data.cards import SHA_KINDS
from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.skills.kit import AIMED_TRICKS, seats_at_most
from pokeshark.engine.state import Visibility

FIVE = 5

NAMED = frozenset(AIMED_TRICKS) | SHA_KINDS
"""The cards 立即使用 asks whom they are used at: those that name a seat, a 杀 in its three kinds (火杀 and 雷杀
since 2026-12-23) among them.  铁索连环 names one seat or two where it is (2026-12-24, the user's word)."""


@register
class Bumian(Skill):
    """不眠: 出牌阶段限一次，你可展示所有手牌，依次亮出牌堆顶至多五张牌，获得首张当前可使用的牌，
    其余弃置。若展示时没有可使用的手牌，你可立即使用获得的牌。"""

    id = "bumian"
    limit = "play"
    ai_value = 35

    def ai_want(self, view) -> bool:
        own = next(player for player in view.players if player.player_id == view.viewer_id)
        return own.hand_count <= 2

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        hand = g.hand(player_id)
        nothing_usable = not any(g.usable_now(player_id, card_id) for card_id in hand)
        if hand:
            yield from g.show_hand(player_id)
        shown: list[str] = []
        taken: str | None = None
        while len(shown) < FIVE and not g.finished:
            drawn = g._draw_cards(1, self.name, judgment=True)
            if not drawn:
                break
            card_id = drawn[0]
            g.state.cards[card_id].visibility = Visibility.PUBLIC
            shown.append(card_id)
            g.say(self, player_id, f"亮出{g.card_word(card_id)}", (card_id,))
            yield from g.present("show", player_id, card_ids=(card_id,), label=f"{g.name(player_id)}亮出牌堆顶一张牌")
            if g.usable_now(player_id, card_id):
                taken = card_id
                break
        if shown and g.in_resolving(shown[-1]) and taken is not None:
            yield from g.obtain(player_id, (taken,))
            g.say(self, player_id, f"获得{g.card_word(taken)}，其余{len(shown) - 1}张置入弃牌堆", (taken,), private=True)
            for card_id in shown:
                if card_id != taken and g.in_resolving(card_id):
                    g._discard_card(card_id)
        elif shown:
            for card_id in shown:
                if g.in_resolving(card_id):
                    g._discard_card(card_id)
            g.say(self, player_id, "没有当前可以使用的牌，亮出的牌都置入弃牌堆")
        if taken is not None and nothing_usable and not g.finished and g.usable_now(player_id, taken):
            kind_id = g.card_is(player_id, taken)
            if g.opens_for(player_id) and (kind_id in NAMED or kind_id == "borrow_sword"):
                yield from self._use_gained(g, player_id, taken, kind_id)
                return
            if not (yield from g.ask_yes(self, player_id, "展示的手牌中没有可以使用的牌；可以立即使用获得的牌。")):
                return
            targets = yield from g.ask_card_targets(player_id, g.prompt_of(self, player_id, step="use"), self.name,
                                                    f"将{g.card_word(taken)}用于…", taken)
            if targets is not None:
                yield from g.use_card(player_id, taken, targets, skill=self)

    def _use_gained(self, g, player_id: str, taken: str, kind_id: str) -> AnyGenerator:
        """The person uses the gained card at once: whether it is used at all is the 取消 of the one 段 that names
        whom it is used at (a card that names nobody keeps its 是否 question -- nothing to choose with it)."""
        use_kind = g.prompt_of(self, player_id, step="use")
        try:
            if kind_id == "borrow_sword":
                wielders = g._borrow_sword_wielders(player_id)
                if not wielders:
                    return
                wielder, aim = yield from g.ask_segment(
                    self, player_id,
                    Slot.seats(use_kind, self.name, f"将{g.card_word(taken)}用于…", wielders, pick="enemy"),
                    Slot.seats(f"{use_kind}:aim", self.name, "其【杀】用于…",
                               lambda before, named: g._borrow_sword_targets(before[0][0], player_id)
                               if before and before[0] else None,
                               pick="enemy", prefix="aim:"))
                targets = (wielder[0], aim[0])
            else:
                seats = g.card_targets(player_id, kind_id, taken)
                if not seats:
                    return
                places = yield from g.ask_segment(
                    self, player_id,
                    Slot.seats(use_kind, self.name,
                               f"展示的手牌中没有可以使用的牌；将{g.card_word(taken)}用于…", seats,
                               # 铁索连环 names one or two seats here too (2026-12-24, the user's word), as it does
                               # through ``ask_card_targets`` and in the play phase
                               most=seats_at_most(kind_id),
                               pick="duel" if kind_id == "duel" else "enemy"))
                targets = tuple(places[0])
        except Declined:
            return
        yield from g.use_card(player_id, taken, targets, skill=self)
