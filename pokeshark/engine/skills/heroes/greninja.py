"""忍蛙 (greninja): 变幻 reads what its first card of the turn's first play phase was; 牵绊 awakens on its first kill."""

from __future__ import annotations

from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Bianhuan(Skill):
    """变幻: 每回合首个出牌阶段，使用第一张牌时，按类别执行：基本，本回合下一次【杀】伤害或【桃】回复量+1；
    锦囊，结算后可视为使用无距离限制的【顺手牵羊】；装备，结算后可视为使用无距离限制且不计次数的【杀】；
    环境，结算后可令一名角色摸一张牌，然后可将一张局部环境移至另一名合法角色处。本技能生成的牌不计入首牌。

    The branch of the fourth kind (the pack 万象天境, the draft's 7.8: 关闭环境包时仍只有旧三类 -- no environment
    card is in a deck without the pack) is two 段 of one place each: whom to have draw (取消: nobody, and the move
    is not offered either), then which local environment to move and to whom.  A computer gives the draw and moves
    nothing: no rule of the computer's says when a move is worth it (``docs/CHANGELOG.md``).

    The first play phase of the turn is marked at ``play_started`` (an extra play phase of the same turn hears the
    mark and stays out).  Without the awakening only the first card of the phase is covered; awakened (牵绊 ①),
    each category's first card of the turn is.  The 桃 of the boost is one the holder itself brings: the heal
    query says who brought it."""

    id = "bianhuan"

    def on_play_started(self, g, ev) -> None:
        if not g.flag(ev.who, "bianhuan_phase"):
            g.set_flag(ev.who, "bianhuan_phase", True, until="turn")

    def _covered(self, g, player_id: str, category: str) -> bool:
        if not g.flag(player_id, "bianhuan_phase"):
            return False
        if not g.flag(player_id, "bianhuan_spent"):
            return True
        return bool(g.flag(player_id, "qianban_two")) and not g.times_used(player_id, f"bianhuan:{category}", "turn")

    def on_card_committed(self, g, ev) -> None:
        if ev.player != ev.who or ev.how != "use" or ev.by == self.id or g.finished or not g.alive(ev.who):
            return
        category = g.card_category(ev.cards[0]) if ev.cards else None
        if category not in ("basic", "trick", "equipment", "environment") or not self._covered(g, ev.who, category):
            return
        g.count_use(ev.who, f"bianhuan:{category}", "turn")
        g.set_flag(ev.who, "bianhuan_spent", True, until="turn")
        g.set_flag(ev.who, "bianhuan_kind", ev.kind)
        g.set_flag(ev.who, "bianhuan_card", ev.cards[0] if ev.cards else None)
        g.set_flag(ev.who, "bianhuan_pending", category)
        if category == "basic":
            g.set_flag(ev.who, "bianhuan_up", True)

    def mod_damage_amount(self, g, ev) -> int:
        if ev.source != ev.who or ev.kind != "sha" or not g.flag(ev.who, "bianhuan_up"):
            return ev.value
        g.set_flag(ev.who, "bianhuan_up", None)
        g.say(self, ev.who, "变幻：此杀伤害+1")
        return ev.value + 1

    def mod_heal_amount(self, g, ev) -> int:
        if ev.source != ev.who or ev.reason != "tao" or not g.flag(ev.who, "bianhuan_up"):
            return ev.value
        g.set_flag(ev.who, "bianhuan_up", None)
        g.say(self, ev.who, "变幻：此【桃】回复量+1")
        return ev.value + 1

    def on_card_resolved(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or g.finished or not g.alive(ev.who):
            return
        category = g.flag(ev.who, "bianhuan_pending")
        if not category or category == "basic":
            return
        if ev.kind != g.flag(ev.who, "bianhuan_kind") or (ev.cards and ev.cards[0] != g.flag(ev.who, "bianhuan_card")):
            return
        for key in ("bianhuan_pending", "bianhuan_kind", "bianhuan_card"):
            g.set_flag(ev.who, key, None)
        if category == "trick":
            targets = tuple(seat for seat in g.seats(others_of=ev.who)
                            if g.alive(seat) and (g.hand(seat) or g.equipment(seat)))
            if not targets:
                return
            try:
                (seat,) = yield from g.ask_segment(
                    self, ev.who,
                    Slot.seats(g.prompt_of(self, ev.who, step="target"), self.name,
                               "结算后可视为使用无距离限制的【顺手牵羊】。", targets, least=1, most=1, pick="enemy",
                               asked={"optional": True, "want": True}),
                )
            except Declined:
                return
            if seat:
                yield from g.use_as(ev.who, "steal", (), (seat[0],), skill=self)
        elif category == "environment":
            yield from self._environment(g, ev)
        else:
            targets = tuple(seat for seat in g.seats(others_of=ev.who) if g.alive(seat))
            if not targets:
                return
            try:
                (seat,) = yield from g.ask_segment(
                    self, ev.who,
                    Slot.seats(g.prompt_of(self, ev.who, step="target"), self.name,
                               "结算后可视为使用无距离限制且不计次数的【杀】。", targets, least=1, most=1, pick="enemy",
                               asked={"optional": True, "want": True}),
                )
            except Declined:
                return
            if seat:
                yield from g.use_as(ev.who, "sha", (), (seat[0],), skill=self, counted=False)

    def _environment(self, g, ev) -> AnyGenerator:
        """The branch of an environment card: one character draws (取消: none, and nothing is moved)."""
        try:
            (seat,) = yield from g.ask_segment(
                self, ev.who,
                Slot.seats(g.prompt_of(self, ev.who, step="draw"), self.name, "结算后可令一名角色摸一张牌。", g.seats(),
                           least=1, most=1, pick="ally", asked={"optional": True, "word": "不令其摸牌", "want": True}),
            )
        except Declined:
            return
        if not seat or not g.alive(seat[0]):
            return
        g.say(self, ev.who, f"令{g.name(seat[0])}摸一张牌")
        yield from g.draw(seat[0], 1, self.name)
        yield from self._move_environment(g, ev)

    def _move_environment(self, g, ev) -> AnyGenerator:
        """The branch of an environment card, after the draw: one local environment to another character (取消: none).
        What may be moved and where is the engine's (``environment.environments_movable``)."""
        movable = g.environments_movable()
        if not movable:
            return
        try:
            taken = yield from g.ask_segment(
                self, ev.who,
                Slot.one(f"{self.id}:move", self.name, "可将一张局部环境移至另一名合法角色处。",
                         tuple((slot, f"{g.kind_name(kind)}（{g.name(holder)}）", "move") for slot, kind, holder in movable),
                         out=("pass", "不移动", "pass"), asked={"optional": True, "want": False}),
                Slot.seats(f"{self.id}:to", self.name, "移至另一名合法角色处。",
                           lambda before, named: g.environment_move_targets(before[0][0]) if before and before[0] else None,
                           least=1, most=1, pick="enemy", prefix="move:", asked={"optional": True, "word": "不移动", "want": True}),
            )
        except Declined:
            return
        if len(taken) > 1 and taken[0] and taken[1]:
            g.move_environment(taken[0][0], taken[1][0])


@register
class Qianban(Skill):
    """牵绊: 觉醒技，首次杀死一名其他角色后，选择一项：①【变幻】改为前两张，同类别每回合限一次；
    ②加1点体力上限并回复1点体力，此后摸牌阶段多摸一张牌。"""

    id = "qianban"

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if (ev.source != ev.who or g.alive(ev.target) or g.finished or g.flag(ev.who, "qianban_done")
                or not g.alive(ev.who)):
            return
        g.set_flag(ev.who, "qianban_done", True)
        taken = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="what"), self.name, "选择一项。",
                                     (("two", "【变幻】改为前两张，同类别每回合限一次", "awaken"),
                                      ("grow", "加1点体力上限并回复1点体力，此后摸牌阶段多摸一张牌", "awaken")),
                                     pick="grow")
        if taken == "two":
            g.set_flag(ev.who, "qianban_two", True)
            g.say(self, ev.who, "牵绊：【变幻】改为前两张，同类别每回合限一次")
        else:
            g.grow_max_hp(ev.who, 1)
            yield from g.heal(ev.who, 1)
            g.set_flag(ev.who, "qianban_draw", True)
            g.say(self, ev.who, "牵绊：加1点体力上限并回复1点体力，此后摸牌阶段多摸一张牌")

    def on_draw_phase(self, g, ev) -> None:
        if g.flag(ev.who, "qianban_draw"):
            ev.count += 1
            g.say(self, ev.who, "牵绊：摸牌阶段多摸一张牌")
