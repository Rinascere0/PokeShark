"""洛托姆 (rotom)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register
from pokeshark.data.words import EQUIPMENT_SLOT_LABELS
from pokeshark.engine.state import Visibility


@register
class Xifa(Skill):
    """戏法: 出牌阶段限一次，你可以指定一名其他角色并选择一项：1.交换你与其装备区里相同位置的牌。若你于
    交换前在此位置没有牌，你需交给一张手牌；2.获得其一张手牌，然后交给其一张手牌。"""

    id = "xifa"
    limit = "play"
    opens = True                             # the button opens it; its 段 asks whom, then which, then their card
    ai_value = 40

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return tuple(seat for seat in g.seats(others_of=player_id) if g.equipment(seat) or g.hand(seat))

    def ai_want(self, view) -> bool:
        return True

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        """Whom, which and (where the two swap a slot) which of their cards, as the text says (2026-12-21, the
        user's rule: 遵从技能的顺序逻辑): for the person all in one 段 -- 点「戏法」, a seat, the choice, their card
        in that slot, 确定 -- and 取消 before that and nothing moved.  The swap or the trade happens once the 段
        is confirmed; the hand card given for it is asked after, as the text says (交给一张手牌).  A computer
        names the seat with the button, as it always did, and is asked the choice and the card."""
        seat = target_id
        if seat is not None and not g.alive(seat):
            return
        # the third place is on the swap way only: where nobody wears anything it is on no way, and the 段 has
        # two places (what each place chose comes back for the places the 段 has, in their order)
        places = yield from g.ask_segment(
            self, player_id,
            Slot.seats(f"{self.id}:seat", self.name, "指定一名其他角色。", lambda before, named: self.targets(g, player_id),
                       holds=True),
            Slot.one(f"{self.id}:choose", self.name, "选择一项。",
                     (("swap", "交换与其装备区里相同位置的牌", "swap"),
                      ("trade", "获得其一张手牌，然后交给其一张手牌", "trade")), pick="swap"),
            Slot.cards(f"{self.id}:slot", self.name, "交换相同位置的牌：选择其装备区的一张牌。",
                       lambda before, named: g.equipment(before[0][0]) if before and before[1] and before[1][0] == "swap"
                       else None,
                       category="take", pick="most"),
            seats=(target_id,) if target_id else ())
        named = places[0] if places else ()
        taken = places[1] if len(places) > 1 else ()
        slot_of = places[2] if len(places) > 2 else ()
        if not named or not taken:
            return
        seat = named[0]
        if taken[0] == "swap" and slot_of and g.alive(seat):
            their_card = slot_of[0]
            slot = g.card_subtype(their_card)
            mine = next((card_id for card_id in g.equipment(player_id) if g.card_subtype(card_id) == slot), None)
            g.say(self, player_id, f"与{g.name(seat)}交换{EQUIPMENT_SLOT_LABELS.get(slot, slot)}位置的牌")
            yield from self._swap(g, seat, player_id, their_card)
            if mine is not None:
                yield from self._swap(g, player_id, seat, mine)
            elif g.hand(player_id):
                given = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="give"), self.name,
                                               f"你在此位置没有牌；交给{g.name(seat)}一张手牌。", g.hand(player_id),
                                               category="give", pick="least")
                if given:
                    g.say(self, player_id, f"交给{g.name(seat)}一张手牌", given, private=True)
                    yield from g.obtain(seat, given)
        elif taken[0] == "trade" and g.hand(seat):
            g.say(self, player_id, f"获得{g.name(seat)}一张手牌，然后交给其一张手牌")
            yield from g.obtain(player_id, (g.state.random_stream.choice(g.hand(seat)),))
            if g.hand(player_id):
                given = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="give"), self.name,
                                               f"交给{g.name(seat)}一张手牌。", g.hand(player_id), category="give", pick="least")
                if given:
                    yield from g.obtain(seat, given)

    @staticmethod
    def _swap(g, holder_id: str, to_id: str, card_id: str) -> AnyGenerator:
        """The card of ``holder_id``'s equipment area goes to ``to_id``'s."""
        zone = g._player(to_id).equipment_zone_id
        yield from g._move_with_loss_triggers(card_id, zone, owner_id=to_id, controller_id=to_id, visibility=Visibility.PUBLIC)


@register
class Guihuo(Skill):
    """鬼火: 回合结束阶段，你可以弃一张牌并进行一次判定：若花色相同，你可指定一名角色，令其在你的下个
    回合开始前对你造成的非火焰伤害-1；否则，你获得判定牌。"""

    id = "guihuo"

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or not g.areas(ev.who):
            return
        lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="cost"), self.name,
                                      "结束阶段，可以弃一张牌并进行一次判定：若花色相同，指定一名其他角色，其在你下个回合开始前首次造成的非火焰伤害-1；否则，获得判定牌。", g.areas(ev.who),
                                      category="discard", pick="least", optional=True, word="不发动", want=True)
        if not lost:
            return
        yield from g.discard_of(ev.who, lost, self)
        card_id = yield from g.judge(ev.who, self.name)
        if card_id is None or g.finished or not lost:
            return
        if g.card_suit(card_id) == g.card_suit(lost[0]):
            seat = yield from self._guihuo_target(g, ev)
            if seat:
                g.set_flag(seat[0], "guihuo", (ev.who, g.state.turn_number))
                g.say(self, ev.who, f"令{g.name(seat[0])}在你下个回合开始前首次造成的非火焰伤害-1")
        elif g.in_resolving(card_id):
            g.say(self, ev.who, f"获得判定牌{g.card_word(card_id)}", (card_id,))
            yield from g.obtain(ev.who, (card_id,))
            return
        if g.in_resolving(card_id):
            yield from g._settle_judgment(ev.who, card_id)        # the judgement card goes to the discard pile, not lost in play

    def on_turn_started(self, g, ev) -> None:
        if ev.player == ev.who:
            for player in g.state.players:
                if g.flag(player.player_id, "guihuo"):
                    g.set_flag(player.player_id, "guihuo", None)

    def mod_damage_amount(self, g, ev) -> int:
        aimed = g.flag(ev.source, "guihuo") if ev.source else None
        if (not aimed or aimed[0] != ev.who or ev.target != ev.who or ev.nature == "fire"
                or not g.applies(self, ev.who, ev.source)):
            return ev.value
        g.set_flag(ev.source, "guihuo", None)          # the first such damage is the one: the ghost fire is spent
        return max(0, int(ev.value) - 1)

    def _guihuo_target(self, g, ev) -> AnyGenerator:
        """Whom the matched judgement marks, as one 段 of its own (2026-12-22, the user's rule: the choice after
        the judge is the 段 the 分水岭 leaves, asked 点名牌 → 确定; the cost and the judge have happened, so the
        段 has no 取消).  A computer seat is asked the seat as it always was."""
        (seat,) = yield from g.ask_segment(
            self, ev.who,
            Slot.seats(g.prompt_of(self, ev.who, step="target"), self.name, "指定一名其他角色。",
                       g.seats(others_of=ev.who), least=1, most=1, pick="enemy"),
            cancel=False,
        )
        return seat
