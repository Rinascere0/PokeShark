"""超梦 (mewtwo): 击破, 威压, and the legendary 逆袭 (the pack L00)."""

from __future__ import annotations

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.skills import SKILLS, AnyGenerator, Skill, Slot, register


def _same_region(g, one: str, other: str) -> bool:
    mine = HERO_BY_ID[g._player(one).hero_id].region
    return mine is not None and mine is HERO_BY_ID[g._player(other).hero_id].region


def _weiya_window(g, holder: str, responder: str) -> AnyGenerator:
    """威压's window (the skill of 超梦's own, knocked on where another seat answered its holder's damage card
    or 【击破】): once a turn the responder discards a card, or the holder draws one.  The windows are the 闪 of a
    杀 (``card_dodged``) and 击破's answer -- the responses of 决斗 and the crowd tricks are not windows yet
    (``docs/PENDING_ISSUES.md``)."""
    if not g.has(holder, "weiya") or g.times_used(holder, "weiya", "turn") or not g.alive(holder):
        return
    hand = g.hand(responder)
    answer = yield from g.ask_one(
        responder, g.prompt_of(SKILLS["weiya"], responder, as_other=True, step="pay"), "威压",
        f"弃置一张牌，或令{g.name(holder)}摸一张牌。",
        (tuple((f"discard:{item}", f"弃置【{g.kind_name(g.card_kind(item))}】", "discard") for item in hand)
         + (("draw", f"令{g.name(holder)}摸一张牌", "pass"),)) if hand else (("draw", f"令{g.name(holder)}摸一张牌", "pass"),))
    g.count_use(holder, "weiya", "turn")
    if isinstance(answer, str) and answer.startswith("discard:"):
        paid = answer.removeprefix("discard:")
        g.say(SKILLS["weiya"], responder, f"弃置【{g.kind_name(g.card_kind(paid))}】", (paid,))
        yield from g.discard((paid,))
    else:
        g.say(SKILLS["weiya"], responder, f"令{g.name(holder)}摸一张牌")
        yield from g.draw(holder, 1, "威压")


@register
class Jipo(Skill):
    """击破: 出牌阶段限一次，展示并弃置一张手牌，令一名其他角色选择：弃置一张同类别的手牌（视为响应），或
    受到你造成的1点伤害。"""

    id = "jipo"
    opens = True
    offensive = True

    def ready(self, g, player_id: str) -> bool:
        return bool(g.hand(player_id)) and not g.times_used(player_id, self.id, "turn")

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        card, seats = yield from g.ask_segment(
            self, player_id,
            Slot.cards(f"{self.id}:card", self.name, "展示并弃置一张手牌。", g.hand(player_id), category="use", pick="least"),
            Slot.seats(f"{self.id}:seat", self.name, "令一名其他角色选择。", g.seats(others_of=player_id), pick="enemy",
                       holds=True),
            seats=(target_id,) if target_id else ())
        if not card or not seats or not g.alive(seats[0]):
            return
        category = g.card_category(card[0])
        g.say(self, player_id, f"展示并弃置【{g.kind_name(g.card_kind(card[0]))}】", (card[0],))
        yield from g.discard((card[0],))
        seat = seats[0]
        theirs = [item for item in g.hand(seat) if g.card_category(item) == category]
        if theirs:
            answer = yield from g.ask_one(seat, g.prompt_of(self, seat, step="answer"), self.name,
                                          "弃置一张同类别的手牌，视为响应；或受到1点伤害。",
                                          tuple((f"discard:{item}", f"弃置【{g.kind_name(g.card_kind(item))}】", "discard")
                                                for item in theirs)
                                          + (("hurt", "受到1点伤害", "pass"),))
            if isinstance(answer, str) and answer.startswith("discard:"):
                paid = answer.removeprefix("discard:")
                g.say(self, seat, f"弃置【{g.kind_name(g.card_kind(paid))}】响应", (paid,))
                yield from g.discard((paid,))
                yield from _weiya_window(g, player_id, seat)
                return
        yield from g.damage(player_id, seat, 1, skill=self)


@register
class Weiya(Skill):
    """威压: 每回合限一次，其他角色响应超梦使用的伤害牌或【击破】后，令其选择弃置一张牌，或令超梦摸一张牌。
    The windows are ``card_dodged`` (the 闪 of a 杀, of a 决斗's contest too) and 击破's answer; the responses of
    决斗 and the crowd tricks are not windows yet (``docs/PENDING_ISSUES.md``)."""
    id = "weiya"
    limit = "turn"

    def on_card_dodged(self, g, ev) -> AnyGenerator:
        if ev.kind != "sha" or ev.source != ev.who:
            return
        yield from _weiya_window(g, ev.who, ev.target)


@register
class Nixi(Skill):
    """逆袭 (传说技): 每轮限一次，其他关都角色受到有来源的伤害后，其可交给你一张牌，然后你可视为对伤害来源
    使用一张无距离限制的【杀】。"""

    id = "nixi"
    kind = "legendary"
    limit = "round"

    def _holder(self, g) -> str | None:
        return next((seat for seat in g.seats() if "nixi" in g.skills_of(seat)), None)

    def on_regional_damage(self, g, ev) -> AnyGenerator:
        holder = self._holder(g)
        if holder is None or not g.leads(holder) or g.times_used(holder, self.id, "round"):
            return
        seat, source = ev.target, ev.source
        if seat == holder or source in (None, holder) or not g.alive(source) or not g.alive(seat) or not _same_region(g, seat, holder):
            return
        hand = g.hand(seat)
        give = None
        if hand:
            answer = yield from g.ask_one(seat, g.prompt_of(self, seat, step="give"), self.name,
                                          f"可交给{g.name(holder)}一张牌。",
                                          tuple((f"give:{item}", f"交给【{g.kind_name(g.card_kind(item))}】", "discard")
                                                for item in hand) + (("pass", "不交给", "pass"),))
            if isinstance(answer, str) and answer.startswith("give:"):
                give = answer.removeprefix("give:")
        if give is None:
            return
        g.say(self, seat, f"将【{g.kind_name(g.card_kind(give))}】交给{g.name(holder)}", (give,))
        yield from g.obtain(holder, (give,))
        g.count_use(holder, self.id, "round")
        if not (yield from g.ask_yes(self, holder, f"可视为对{g.name(source)}使用一张无距离限制的【杀】。")):
            return
        yield from g.use_as(holder, "sha", (), (source,), skill=self)
