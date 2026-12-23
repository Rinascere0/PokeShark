"""梦幻 (mew): 动指, the chain of the top of the draw pile."""

from __future__ import annotations

from pokeshark.data.cards import is_kill_kind
from pokeshark.engine.environment import LOCAL_KINDS
from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.skills.kit import AIMED_TRICKS


@register
class Dongzhi(Skill):
    """动指: 出牌阶段限一次，当你使用的牌结算后，你可亮出牌堆顶一张牌：若其类别已记录，弃置之；
    若未记录且可使用（无视次数限制），记录其类别并使用之，重复此流程；若未记录但不可使用，
    令一名角色获得之。未继续使用牌时结束流程，阶段结束时清除记录。

    The chain runs inside its own resolution: the uses it brings are this skill's (by=动指), so the skill
    hears none of their moments and repeats the flow itself.  A 杀 -- a 火杀 and a 雷杀 too -- whose per-phase
    limit is spent may still be used here (the draft: 无视次数限制) -- the reach is asked as it is; a card of the
    军争篇 that names a seat (兵粮寸断, 火攻, 铁索连环) is asked it as the others are (2026-12-23)."""

    id = "dongzhi"

    def on_card_committed(self, g, ev) -> None:
        if ev.player != ev.who or ev.how != "use" or ev.by == self.id or g.finished or not g.alive(ev.who):
            return
        if g.times_used(ev.who, "dongzhi:start", "play"):
            return
        g.count_use(ev.who, "dongzhi:start", "play")
        g.set_flag(ev.who, "dongzhi_kind", ev.kind)
        g.set_flag(ev.who, "dongzhi_card", ev.cards[0] if ev.cards else None)

    def on_card_resolved(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or g.finished or not g.alive(ev.who):
            return
        if ev.kind != g.flag(ev.who, "dongzhi_kind") or (ev.cards and ev.cards[0] != g.flag(ev.who, "dongzhi_card")):
            return
        g.set_flag(ev.who, "dongzhi_kind", None)
        g.set_flag(ev.who, "dongzhi_card", None)
        if not (yield from g.ask_yes(self, ev.who, "可亮出牌堆顶一张牌：未记录的类别记下并可用的就用之，已记录的弃置，不可用的交给大家中一名角色。")):
            return
        seen = list(g.flag(ev.who, "dongzhi_seen") or ())
        while not g.finished and g.alive(ev.who):
            shown = g.reveal_top(1, self.name)
            if not shown:
                return
            card_id = shown[0]
            category = g.card_category(card_id)
            if category in seen:
                g.say(self, ev.who, f"动指：{g.kind_name(g.card_kind(card_id))}的类别已记录，弃置")
                yield from g.discard((card_id,))
                return
            seen.append(category)
            g.set_flag(ev.who, "dongzhi_seen", seen)
            kind_id = g.card_kind(card_id)
            if is_kill_kind(kind_id):
                usable = bool(g.card_targets(ev.who, kind_id, card_id))
            else:
                usable = g.usable_now(ev.who, card_id)
            if not usable:
                g.say(self, ev.who, f"动指：{g.kind_name(kind_id)}不可使用")
                seat = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="give"), self.name,
                                              "令一名角色获得此牌。", g.seats(), least=1, most=1, pick="ally")
                if seat:
                    yield from g.obtain(seat[0], card_id)
                return
            g.say(self, ev.who, f"动指：记录{g.kind_name(kind_id)}的类别并使用之")
            targets = ()
            if is_kill_kind(kind_id):
                seats = g.card_targets(ev.who, kind_id, card_id)
                if seats:
                    targets = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="target"), self.name,
                                                     "此【杀】的目标。", seats, least=1, most=1, pick="enemy")
                    if not targets:
                        yield from g.obtain(ev.who, card_id)
                        return
            elif kind_id in AIMED_TRICKS or kind_id == "borrow_sword" or kind_id in LOCAL_KINDS:
                # a hazard or an aura too (the pack 万象天境, the draft's 7.8): set where it may be set
                targets = yield from g.ask_card_targets(ev.who, g.prompt_of(self, ev.who, step="target"), self.name,
                                                        "此牌的目标。", card_id) or ()
            yield from g.use_card(ev.who, card_id, tuple(targets), skill=self)
