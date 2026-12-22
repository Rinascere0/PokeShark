"""火焰鸡 (blaziken): 升拳, the growing kill, and 加速, the charged growth of its numbers."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register

CAP = 3
"""Each of X, Y, Z grows at most twice from its 1 (加速's 每项至多强化两次)."""


@register
class Shengquan(Skill):
    """升拳: 出牌阶段限X次，你可将一张牌当不计入次数的【杀】使用，指定至多Y名体力不小于你的角色。
    若此杀造成过伤害，你摸Z张牌。（X、Y、Z初始均为1）

    The draft names no distance limit for the 杀: any eligible seat may be named (a ruling of 2026-12-15,
    stage 4).  The use does not count against the 杀 of the phase.  The seats are named from the first click
    (2026-12-17, the user's word): where the answer names them all there is no ask for seats more -- the
    single-target way still asks, as it always did."""

    id = "shengquan"
    opens = True                             # the button opens it; its 段 asks for the card, then the seats
    offensive = True
    ai_value = 42

    def _left(self, g, player_id: str) -> bool:
        return g.times_used(player_id, "shengquan:uses", "play") < g.parameter(player_id, "shengquan_x")

    def ready(self, g, player_id: str) -> bool:
        return bool(g.areas(player_id)) and self._left(g, player_id) and bool(self.targets(g, player_id))

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return tuple(seat for seat in g.seats(others_of=player_id)
                     if g.alive(seat) and g.hp_of(seat) >= g.hp_of(player_id))

    def most_targets(self, g, player_id: str) -> int:
        return max(1, int(g.parameter(player_id, "shengquan_y")))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        yield from self._use(g, player_id, (target_id,) if target_id else ())

    def use_seats(self, g, player_id: str, target_ids: tuple[str, ...]) -> AnyGenerator:
        """The seats came named with the action (2026-12-17, the user's word: the targets are named from the
        first click): the tuple is all of them, in the order they were clicked -- none more is asked."""
        yield from self._use(g, player_id, tuple(dict.fromkeys(seat for seat in target_ids if g.alive(seat))))

    def _use(self, g, player_id: str, seats: tuple[str, ...]) -> AnyGenerator:
        """The card first and the seats after it, as the text says (2026-12-21, the user's rule: 遵从技能的顺序逻辑):
        for the person one 段 -- a card, then one to Y seats -- and 取消 before 确定 and nothing is used.  A computer names its seat with the button, as it always did, and is asked for the card
        and then for the seats more.  The use is counted once the card and the seats are chosen."""
        if seats and not g.alive(seats[0]):
            return
        if not self._left(g, player_id) or not g.areas(player_id):
            return
        most = max(1, int(g.parameter(player_id, "shengquan_y")))
        card, targets = yield from g.ask_segment(
            self, player_id,
            Slot.cards(g.prompt_of(self, player_id, step="card"), self.name, "将一张牌当不计入次数的【杀】使用。",
                       g.areas(player_id), category="use", pick="most"),
            Slot.seats(f"{self.id}:seat", self.name, f"指定{'1' if most == 1 else f'1至{most}'}名体力不小于你的角色。",
                       lambda before, named: self.targets(g, player_id),
                       most=most, pick="enemy", holds=True,
                       more=(g.prompt_of(self, player_id, step="more"), "至多再指定几名体力不小于你的角色。", False)),
            seats=seats)
        if not card or not targets:
            return
        g.count_use(player_id, "shengquan:uses", "play")
        yield from self._strike(g, player_id, targets, card)

    def _strike(self, g, player_id: str, targets: tuple[str, ...], material: tuple[str, ...]) -> AnyGenerator:
        g.set_flag(player_id, "shengquan_armed", True)
        g.set_flag(player_id, "shengquan_hit", None)
        g.say(self, player_id, f"升拳：将一张牌当不计入次数的【杀】对{('、'.join(g.name(seat) for seat in targets))}使用")
        yield from g.use_as(player_id, "sha", material[0], targets, skill=self, counted=False)
        g.set_flag(player_id, "shengquan_armed", None)
        z = g.parameter(player_id, "shengquan_z")
        if g.flag(player_id, "shengquan_hit") and z and g.alive(player_id) and not g.finished:
            yield from g.draw(player_id, z, self.name)
        g.set_flag(player_id, "shengquan_hit", None)

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source == ev.who and ev.kind == "sha" and g.flag(ev.who, "shengquan_armed"):
            g.set_flag(ev.who, "shengquan_hit", True)


@register
class Jiasu(Skill):
    """加速: 蓄力技（3/3），结束阶段，你可失去1点体力或减1点体力上限，并消耗1点蓄力点，
    令【升拳】的一项数值+1（每项至多强化两次）。"""

    id = "jiasu"

    def on_game_started(self, g, ev) -> None:
        g.add_charges(ev.who, self.id, 3, cap=3)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or g.finished or not g.alive(ev.who):
            return
        if g.charges(ev.who, self.id) < 1:
            return
        grows = tuple((key, f"【升拳】的{word}成长为{g.parameter(ev.who, f'shengquan_{key}') + 1}", "grow")
                      for key, word in (("x", "X"), ("y", "Y"), ("z", "Z"))
                      if g.parameter(ev.who, f"shengquan_{key}") < CAP)
        if not grows:
            return
        paid = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="pay"), self.name,
                                    f"可失去1点体力或减1点体力上限，并消耗1点蓄力点（{g.charges(ev.who, self.id)}点），令【升拳】的一项数值+1。",
                                    (("hp", "失去1点体力", "pay"), ("max", "减1点体力上限", "pay")), pick="max",
                                    optional=True, want=True)
        if not paid:
            return                                      # 不发动: the charge is kept
        g.spend_charges(ev.who, self.id, 1)
        if paid == "hp":
            yield from g.lose_hp(ev.who, 1, self.name)
            if g.finished or not g.alive(ev.who):
                return
        else:
            g.reduce_max_hp(ev.who, 1)
        taken = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="which"), self.name, "哪一项数值+1？",
                                     grows, pick=grows[0][0])
        value = g.grow_parameter(ev.who, f"shengquan_{taken}", cap=CAP)
        word = {"x": "X", "y": "Y", "z": "Z"}[taken]
        g.say(self, ev.who, f"加速：升拳的{word}成长为{value}")
