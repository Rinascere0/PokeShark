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


@register
class Shizu(Skill):
    """始祖 (传说技): 每轮限一次，其他关都角色使用其出牌阶段第二种类别的牌结算后，其可亮出牌堆顶一张牌。
    若为本阶段尚未使用的类别，其可立即使用之；若未使用，你获得此牌。

    The second category of the play phase is kept on a flag as the seat commits its cards (``shizu_cats``, the
    second the one that made two distinct); it lives as long as the play phase (``until="play"``).  The use of
    the revealed card is asked for its targets the way 动指 asks, and counts as the seat's."""

    id = "shizu"
    kind = "legendary"
    limit = "round"

    def on_card_committed(self, g, ev) -> None:
        if getattr(ev, "how", "") != "use" or ev.by == self.id or not g.in_own_turn(ev.player):
            return
        cats = list(g.flag(ev.player, "shizu_cats", ()) or ())
        from pokeshark.data.cards import CARD_KIND_BY_ID

        kind = CARD_KIND_BY_ID.get(ev.kind)
        if kind is None:
            return
        category = kind.category.value
        if category in cats:
            return
        cats.append(category)
        g.set_flag(ev.player, "shizu_cats", tuple(cats), until="play")
        if len(cats) == 2:
            g.set_flag(ev.player, "shizu_second", category, until="play")

    def on_card_resolved(self, g, ev) -> AnyGenerator:
        if getattr(ev, "how", "") != "use" or ev.by == self.id or not g.alive(ev.player):
            return
        if g.flag(ev.player, "shizu_second") != self._category_of(ev.kind):
            return
        holder = next((seat for seat in g.seats() if "shizu" in g.skills_of(seat)), None)
        if holder is None or not g.leads(holder) or g.times_used(holder, self.id, "round"):
            return
        seat = ev.player
        if seat == holder or not g.alive(holder) or not self._same_region(g, seat, holder):
            return
        if not (yield from g.ask_yes(self, seat, "可亮出牌堆顶一张牌。")):
            return
        g.count_use(holder, self.id, "round")
        shown = g.reveal_top(1, self.name)
        if not shown:
            return
        card_id = shown[0]
        kind_id = g.card_kind(card_id)
        cats = tuple(g.flag(seat, "shizu_cats", ()) or ())
        if self._category_of(kind_id) not in cats:
            if not (yield from g.ask_yes(self, seat, f"【{g.kind_name(kind_id)}】是本阶段尚未使用的类别：可立即使用之。")):
                g.say(self, holder, f"{g.name(seat)}未使用，{g.name(holder)}获得此牌", (card_id,))
                yield from g.obtain(holder, card_id)
                return
            g.say(self, seat, f"立即使用【{g.kind_name(kind_id)}】")
            targets = yield from self._targets_of(g, seat, kind_id, card_id)
            if targets is None:
                g.say(self, holder, f"{g.name(seat)}未使用，{g.name(holder)}获得此牌", (card_id,))
                yield from g.obtain(holder, card_id)
                return
            yield from g.use_card(seat, card_id, tuple(targets), skill=self)
            return
        g.say(self, holder, f"【{g.kind_name(kind_id)}】的类别本阶段已使用，{g.name(holder)}获得此牌", (card_id,))
        yield from g.obtain(holder, card_id)

    @staticmethod
    def _category_of(kind_id: str) -> str | None:
        from pokeshark.data.cards import CARD_KIND_BY_ID

        kind = CARD_KIND_BY_ID.get(kind_id)
        return kind.category.value if kind is not None else None

    def _same_region(self, g, one: str, other: str) -> bool:
        from pokeshark.data.heroes import HERO_BY_ID

        mine = HERO_BY_ID[g._player(one).hero_id].region
        return mine is not None and mine is HERO_BY_ID[g._player(other).hero_id].region

    def _targets_of(self, g, seat: str, kind_id: str, card_id: str) -> AnyGenerator:
        if kind_id == "sha":
            seats = g.card_targets(seat, "sha", card_id)
            if not seats:
                return None
            answer = yield from g.ask_seats(seat, g.prompt_of(self, seat, step="target"), self.name,
                                            "此【杀】的目标。", seats, least=1, most=1, pick="enemy")
            return answer or None
        if kind_id in AIMED_TRICKS or kind_id == "borrow_sword" or kind_id in LOCAL_KINDS:
            # as 动指 asks: every trick that names a seat, a hazard or an aura of 万象天境 too.  The 军争篇's three (兵粮寸断,
            # 火攻, 铁索连环) are among them since the pack of 2026-12-23 -- until 2026-12-29 this place named the five
            # older ones alone and gave the engine no target for the rest, and it came apart on the first of them
            # (PENDING 143: the seat said 立即使用 to a revealed 火攻 and the settlement read ``targets[0]`` of nothing)
            answer = yield from g.ask_card_targets(seat, g.prompt_of(self, seat, step="target"), self.name,
                                                   "此牌的目标。", card_id)
            return answer or None
        return ()
