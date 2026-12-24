"""坚盾剑怪 (aegislash)."""

from __future__ import annotations

from pokeshark.engine.segments import Declined
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, is_damage_card, register

STANCES = ("jianzi", "dunzi")


@register
class Zhanzi(Skill):
    """战姿: 初始为盾姿。准备阶段，你可选择剑姿或盾姿。"""

    id = "zhanzi"

    def on_game_started(self, g, ev) -> None:
        g.gain(ev.who, "dunzi")                  # the game begins with 盾姿

    def on_preparation(self, g, ev) -> AnyGenerator:
        taken = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="stance"), self.name, "准备阶段，可选择剑姿或盾姿。",
                                     (("jianzi", "获得【剑姿】", "jianzi"), ("dunzi", "获得【盾姿】", "dunzi")), pick="dunzi",
                                     optional=True, want=True)            # the stance is the question: no 是否发动 before it
        if not taken:
            return                                      # 不发动: the stance stays as it is
        for skill_id in STANCES:
            if skill_id != taken:
                g.lose(ev.who, skill_id)
        g.gain(ev.who, taken)


@register
class Jianzi(Skill):
    """剑姿 (a stance 战姿 gives): 锁定技，你使用技能造成的伤害均+1，你受到的伤害均+1。"""

    id = "jianzi"
    kind = "locked"

    def mod_damage_amount(self, g, ev) -> int:
        if ev.target == ev.source:
            return ev.value
        if ev.source == ev.who and ev.by is not None and g.applies(self, ev.who, ev.target):
            return int(ev.value) + 1
        if ev.target == ev.who and ev.source is not None and g.applies(self, ev.who, ev.source):
            return int(ev.value) + 1
        return ev.value


@register
class Dunzi(Skill):
    """盾姿 (a stance 战姿 gives): 锁定技，你被杀命中时，使用者需额外丢弃一张手牌，否则伤害-1。"""

    id = "dunzi"
    kind = "locked"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        if ev.target != ev.who or ev.kind != "sha" or ev.source in (None, ev.who) or not g.applies(self, ev.who, ev.source):
            return
        if g.environment_kind(ev.who, "aura") == "haze":
            return                      # 黑雾 keeps its own lowering of what it takes: nothing is asked of the user
        if not g.hand(ev.source):
            ev.amount = max(0, int(ev.amount) - 1)
            return
        lost = yield from g.ask_cards(ev.source, g.prompt_of(self, ev.source, step="pay"), self.name,
                                      f"击中了{g.name(ev.who)}：须额外弃置一张手牌，否则伤害-1。", g.hand(ev.source),
                                      category="discard", optional=True, word="伤害-1", pick="least")
        if lost:
            g.say(self, ev.who, f"{g.name(ev.source)}弃置{g.named(lost)}", lost)
            yield from g.discard_of(ev.source, lost)
        else:
            ev.amount = max(0, int(ev.amount) - 1)


@register
class Yingqiu(Skill):
    """影球: 每回合限一次，出牌阶段主动使用的伤害牌结算后，你可弃置一张黑色牌，视为对其一名目标使用
    【杀】（不计次数）。若造成伤害，获得【影袭】至回合结束。"""

    id = "yingqiu"
    offensive = True

    def on_card_resolved(self, g, ev) -> AnyGenerator:
        """The card and whom, as the text says (2026-12-22, the user's rule: 遵从技能的顺序逻辑): for the person
        both in one 段 -- the card, the target, 确定 -- and 取消 before that and nothing was paid.  A computer seat
        is asked the card (its way to choose nothing among its options) and then whom, as it always was: the seat's
        place is not on the way where no card was paid."""
        if (ev.player != ev.who or ev.how != "use" or not is_damage_card(ev.kind) or ev.by == self.id
                or not g.in_own_turn(ev.who) or g.times_used(ev.who, self.id, "turn")):
            return
        black = g.cards_of(ev.who, color="black")
        seats = tuple(seat for seat in ev.targets if seat != ev.who and g.alive(seat))
        if not black or not seats:
            return
        try:
            lost, seat = yield from g.ask_segment(
                self, ev.who,
                Slot.cards(f"{self.id}:cost", self.name, "伤害牌结算后，可弃置一张黑色牌，视为对其一名目标使用一张【杀】（不计次数）。",
                           black, category="discard", pick="least",
                           asked={"optional": True, "word": "不发动", "want": True}),
                Slot.seats(f"{self.id}:target", self.name, "视为对其目标之一使用一张【杀】。",
                           lambda before, named: seats if before and before[0] else None, pick="enemy"),
            )
        except Declined:
            return                                              # the person's 取消: nothing was paid
        if not lost:
            return                                              # the computer's 不发动: the turn's use is not spent
        g.count_use(ev.who, self.id, "turn")
        yield from g.discard_of(ev.who, lost, self)
        if seat and g.alive(seat[0]) and g.alive(ev.who):
            hurt = g.hp_of(seat[0])
            yield from g.use_as(ev.who, "sha", (), (seat[0],), skill=self, counted=False)
            # the 杀 hurt (or killed) its target: 影袭 is the hero's until the turn ends.  A skill does not hear of
            # what it does itself while it does it, so it is not waited for from ``dealt_damage``.
            if g.alive(ev.who) and not g.has(ev.who, "yingxi") and (not g.alive(seat[0]) or g.hp_of(seat[0]) < hurt):
                g.gain(ev.who, "yingxi", until=("turn", g.state.turn_number))


@register
class Yingxi(Skill):
    """影袭 (had until the turn ends): 出牌阶段限一次，对攻击范围内一名其他角色造成1点伤害。若其仍存活，
    其对你造成1点伤害。"""

    id = "yingxi"
    limit = "play"
    offensive = True
    ai_value = 60
    ai_feature = "kill"

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return tuple(seat for seat in g.seats(others_of=player_id) if g.in_attack_range(player_id, seat))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        if target_id is None or not g.alive(target_id):
            return
        g.say(self, player_id, f"对{g.name(target_id)}造成1点伤害")
        lived = yield from g.damage(player_id, target_id, 1, skill=self)
        if lived and g.alive(player_id) and g.alive(target_id):
            yield from g.damage(target_id, player_id, 1)
