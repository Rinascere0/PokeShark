"""莱希拉姆 (reshiram): 真实, 青焰, and the legendary 真理 (the pack L00)."""

from __future__ import annotations

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register

FORBIDDEN = "forbidden_response"
"""The cards a seat may not answer the resolution going on with (青焰's group, 真理's revealed card): the flash
ask reads it beside the hand it offers, the conversions of a forbidden card among them.  Set for one resolution
(``until="resolution"``)."""


def _same_region(g, one: str, other: str) -> bool:
    mine = HERO_BY_ID[g._player(one).hero_id].region
    return mine is not None and mine is HERO_BY_ID[g._player(other).hero_id].region


def _forbid(g, seat: str, cards) -> None:
    kept = tuple(g.flag(seat, FORBIDDEN, ()) or ())
    g.set_flag(seat, FORBIDDEN, tuple(dict.fromkeys((*kept, *cards))), until="resolution")


@register
class Zhenzhi(Skill):
    """真实: 出牌阶段限一次，你可展示所有手牌并指定一名其他角色，令其选择：①展示所有手牌；②令你摸两张牌。"""

    id = "zhenzhi"
    opens = True
    limit = "play"
    """Where a use counts (``run_skill`` counts it there): the draft's 出牌阶段限一次 -- nothing counted it
    before (2026-12-26, the user's word: the skill went round any number of times), for the skill said no scope."""

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return g.seats(others_of=player_id)

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        seats, = yield from g.ask_segment(
            self, player_id,
            Slot.seats(f"{self.id}:seat", self.name, "指定一名其他角色。", self.targets(g, player_id),
                       pick="enemy", holds=True),
            seats=(target_id,) if target_id else ())
        if not seats or not g.alive(seats[0]):
            return
        seat = seats[0]
        yield from g.show_hand(player_id)
        answer = yield from g.ask_one(seat, g.prompt_of(self, seat, step="answer"), self.name,
                                      "选择其一。",
                                      (("show", "①展示所有手牌", "show"),
                                       ("give", f"②令{g.name(player_id)}摸两张牌", "give")))
        if answer == "show":
            yield from g.show_hand(seat)
        elif answer == "give":
            yield from g.draw(player_id, 2, self.name)


@register
class Qingyan(Skill):
    """青焰: 每回合限一次，当你使用【杀】指定目标后，你可令其中一名有手牌的目标展示任意张手牌，然后选择其
    展示或未展示的全部手牌（至少一张）。若其中红色牌数不少于黑色牌数，此杀对其伤害+1；若其中黑色牌数不少
    于红色牌数，其不能以所选牌响应此杀（含转化）。"""

    id = "qingyan"
    limit = "turn"

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if ev.kind != "sha" or ev.source != ev.who or not g.alive(ev.who) or not g.alive(ev.target):
            return
        if g.times_used(ev.who, self.id, "turn"):
            return
        hand = g.hand(ev.target)
        if not hand:
            return
        if not (yield from g.ask_yes(self, ev.who,
                                     f"可令{g.name(ev.target)}展示任意张手牌，然后你选择其展示或未展示的全部手牌。")):
            return
        g.count_use(ev.who, self.id, "turn")
        shown = yield from g.ask_cards(ev.target, g.prompt_of(self, ev.target, step="show"), self.name,
                                       "展示任意张手牌。", tuple(hand), least=0, most=len(hand), optional=True,
                                       category="show", pick="least")
        shown = tuple(shown or ())
        if shown:
            g.say(self, ev.target, f"展示{len(shown)}张手牌", shown)
        rest = tuple(item for item in hand if item not in shown)
        if not shown or not rest:
            group = shown or rest           # one of the two is empty: the other is the whole of it
        else:
            # the two are the answers of one question (2026-12-26, the user's word: 选择一项--展示或未展示): the
            # 未展示 had the category ``pass``, which a page has as its 取消 -- the choice stood in the way out's
            # place and the button row showed the 展示 alone
            answer = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="pick"), self.name,
                                          "选择其展示或未展示的全部手牌。",
                                          (("shown", "其展示的手牌", "show"), ("hidden", "其未展示的手牌", "hidden")))
            group = shown if answer == "shown" else rest
        reds = sum(1 for item in group if g.color(item) == "red")
        blacks = len(group) - reds
        words = []
        if reds >= blacks:
            g.set_flag(ev.who, "qingyan_bonus", ev.target, until="resolution")
            words.append("红色不少于黑色，此【杀】对其伤害+1")
        if blacks >= reds:
            _forbid(g, ev.target, group)
            words.append("黑色不少于红色，其不能以所选牌响应此【杀】")
        g.say(self, ev.who, "；".join(words), group)

    def mod_damage_amount(self, g, ev):
        if ev.source == ev.who and g.flag(ev.who, "qingyan_bonus") == ev.target and int(ev.value) > 0:
            return int(ev.value) + 1
        return ev.value


@register
class Zhenli(Skill):
    """真理 (传说技): 每轮限一次，其他合众角色使用牌指定唯一其他角色为目标后，其可展示所有手牌，令你展示
    目标一张手牌。若其手牌中有与该牌同名的牌，其摸一张牌，且目标不能以所展示的牌响应此牌。"""

    id = "zhenli"
    kind = "legendary"
    limit = "round"

    def on_card_committed(self, g, ev) -> AnyGenerator:
        holder = next((seat for seat in g.seats() if "zhenli" in g.skills_of(seat)), None)
        if holder is None or not g.leads(holder) or g.times_used(holder, self.id, "round"):
            return
        if getattr(ev, "how", "") != "use":
            return
        targets = tuple(getattr(ev, "targets", ()) or ())
        user = ev.player
        if user == holder or len(targets) != 1 or targets[0] == user or targets[0] == holder:
            return
        if not g.alive(user) or not g.alive(targets[0]) or not _same_region(g, user, holder):
            return
        seat = targets[0]
        if not (yield from g.ask_yes(self, user, f"可展示所有手牌，令{g.name(holder)}展示{g.name(seat)}一张手牌。")):
            return
        g.count_use(holder, self.id, "round")
        yield from g.show_hand(user)
        theirs = g.hand(seat)
        if not theirs:
            g.say(self, holder, f"{g.name(seat)}没有手牌可展示")
            return
        shown = g.state.random_stream.choice(theirs)     # a hidden hand: the card comes out by lot
        yield from g.reveal(seat, shown)
        kind = g.card_kind(shown)
        if not any(g.card_kind(item) == kind for item in g.hand(user)):
            g.say(self, holder, f"{g.name(user)}的手牌中没有与所展示牌同名的牌")
            return
        g.say(self, holder, f"{g.name(user)}手牌中有同名牌，摸一张牌；{g.name(seat)}不能以所展示的牌响应此牌")
        yield from g.draw(user, 1, self.name)
        _forbid(g, seat, (shown,))
