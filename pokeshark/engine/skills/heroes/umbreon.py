"""月精灵 (umbreon)."""

from __future__ import annotations

from pokeshark.data.cards import CARD_KIND_BY_ID, is_kill_kind
from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Qizha(Skill):
    """欺诈: 【杀】指定目标后，你可令此杀获得其武器技能。若其攻击范围或手牌数大于你，你可改为令此杀对其
    伤害+1。"""

    id = "qizha"
    offensive = True

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or ev.kind != "sha":
            return
        weapon = g.weapon(ev.target)
        borrow = weapon is not None and weapon != g.weapon(ev.who)
        greater = (g.attack_range(ev.target) > g.attack_range(ev.who)
                   or len(g.hand(ev.target)) > len(g.hand(ev.who)))
        if not borrow and not greater:
            return
        if borrow and greater:
            word = CARD_KIND_BY_ID[weapon].name
            taken = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who), self.name,
                                         f"可令此杀获得{g.name(ev.target)}武器【{word}】的效果；其攻击范围或手牌数大于你，也可改为令此杀对其伤害+1。", (
                                             ("lend", f"获得【{word}】的效果", "lend"),
                                             ("raise", "此杀伤害+1", "raise"),
                                             ("pass", "不用", "pass")))
            effect = None if taken in (None, "pass") else taken
        elif borrow:
            if not (yield from g.ask_yes(self, ev.who, f"可令此杀获得{g.name(ev.target)}武器【{CARD_KIND_BY_ID[weapon].name}】的效果。")):
                return
            effect = "lend"
        else:
            if not (yield from g.ask_yes(self, ev.who, f"{g.name(ev.target)}的攻击范围或手牌数大于你；可令此杀对其伤害+1。")):
                return
            effect = "raise"
        if effect == "lend":
            g.lend_weapon(ev.who, weapon)
            g.say(self, ev.who, f"额外发动【{CARD_KIND_BY_ID[weapon].name}】的效果")
        elif effect == "raise":
            g.set_flag(ev.who, "qizha_raise", (ev.cards[0] if ev.cards else None), until="play")
            g.say(self, ev.who, f"此杀对{g.name(ev.target)}伤害+1")

    def on_card_committed(self, g, ev) -> None:
        """The raise is the one of the card being resolved: a new card clears the last one's."""
        if ev.player != ev.who:
            return
        if g.flag(ev.who, "qizha_raise"):
            g.set_flag(ev.who, "qizha_raise", None)

    def on_card_resolved(self, g, ev) -> None:
        if ev.player == ev.who and is_kill_kind(ev.kind):
            g.unlend(ev.who)

    def mod_damage_amount(self, g, ev) -> int:
        raised = g.flag(ev.who, "qizha_raise")
        if ev.source != ev.who or not raised or not ev.cards or raised != ev.cards[0]:
            return ev.value
        if not g.applies(self, ev.who, ev.target):
            return ev.value
        return int(ev.value) + 1


@register
class Yexi(Skill):
    """夜息: 结束阶段，若你本回合未造成伤害，你可弃置一张红色牌，回复1点体力。"""

    id = "yexi"

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source == ev.who:
            g.set_flag(ev.who, "yexi_did", True, until="turn")

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if (ev.player != ev.who or g.flag(ev.who, "yexi_did")
                or g.hp_of(ev.who) >= g.max_hp_of(ev.who)):
            return
        reds = tuple(card_id for card_id in g.areas(ev.who) if g.color(card_id) == "red")
        if not reds:
            return
        card = yield from g.ask_cards(ev.who, f"{self.id}:pay", self.name,
                                      "本回合未造成伤害；可以弃置一张红色牌，回复1点体力。", reds,
                                      category="discard", pick="least", optional=True, word="不发动", want=True)
        if not card:
            return
        if not card or g.finished:
            return
        g.say(self, ev.who, "弃置一张红色牌，回复1点体力", (card[0],))
        yield from g.discard_of(ev.who, (card[0],), skill=self)
        yield from g.heal(ev.who, 1)
