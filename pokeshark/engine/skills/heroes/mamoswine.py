"""象牙猪 (mamoswine)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

DAMAGE_KINDS = ("duel", "barbarians", "arrows", "lightning")
"""What counts as a damage card other than the 杀 (厚脂's yin condition)."""


@register
class Bingli(Skill):
    """冰砾: 限定技，其他角色准备阶段开始时，你可移除全部护甲（至少1点），对其造成等量普通伤害。
    若其因此死亡，重置此技能。

    The limit is this skill's own flag, not the framework's ``limit``: the reset on a kill has to clear
    it, and a flag is the one counter the skill can clear."""

    id = "bingli"

    def on_turn_started(self, g, ev) -> AnyGenerator:
        # the preparation of the seat whose turn starts follows here: this is the moment the draft names
        if ev.player == ev.who or not g.alive(ev.who) or g.finished or g.flag(ev.who, "bingli_used"):
            return
        if g.armour_points(ev.who) < 1:
            return
        if not (yield from g.ask_yes(self, ev.who, f"可移除全部护甲（{g.armour_points(ev.who)}点），对{g.name(ev.player)}造成等量伤害。")):
            return
        g.set_flag(ev.who, "bingli_used", True)
        points = g.armour_points(ev.who)
        g.set_armour(ev.who, 0)
        g.say(self, ev.who, f"冰砾：移除全部护甲（{points}点），对{g.name(ev.player)}造成{points}点伤害")
        yield from g.damage(ev.who, ev.player, points, skill=self)
        if not g.alive(ev.player) and not g.finished:
            g.set_flag(ev.who, "bingli_used", None)          # the kill resets the skill
            g.say(self, ev.who, "冰砾重置")


@register
class Houzhi(Skill):
    """厚脂: 转换技，结束阶段，若你自上个结束阶段结束以来：阳，未成为【杀】的目标；阴，未成为其他伤害牌的
    目标，你获得1点护甲。

    The two conditions are marked as the cards name their targets (``card_targeted``); ``since_end``
    answers them from the last end phase on (the first check counts from the game's start).  The toggle
    switches only where the condition held and the armour was gained."""

    id = "houzhi"

    def on_card_targeted(self, g, ev) -> None:
        if ev.target != ev.who or ev.source in (None, ev.who):
            return
        if ev.kind == "sha":
            g.mark_since_end(ev.who, "houzhi_sha")
        elif ev.kind in DAMAGE_KINDS:
            g.mark_since_end(ev.who, "houzhi_other")

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or g.finished or not g.alive(ev.who):
            return
        side = g.toggle_side(ev.who, "houzhi")
        marked, word = (("houzhi_sha", "【杀】") if side == "yang" else ("houzhi_other", "其他伤害牌"))
        if g.since_end(ev.who, marked):
            return
        g.gain_armour(ev.who, 1)
        g.say(self, ev.who, f"厚脂（{'阳' if side == 'yang' else '阴'}）：自上个结束阶段以来未成为{word}的目标，获得1点护甲")
        g.switch_toggle(ev.who, "houzhi")
