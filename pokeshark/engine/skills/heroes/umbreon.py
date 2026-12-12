"""月精灵 (umbreon)."""

from __future__ import annotations

from pokeshark.data.cards import CARD_KIND_BY_ID
from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Qizha(Skill):
    """欺诈: 你使用【杀】时，可以额外发动目标角色武器的效果。  For that one 杀 the hero has the target's
    weapon as if it were its own: what the weapon does where its bearer uses a 杀 (青釭剑, 雌雄双股剑, 寒冰剑,
    麒麟弓, 青龙偃月刀, 贯石斧) is done for it too."""

    id = "qizha"
    offensive = True

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or ev.kind != "sha":
            return
        weapon = g.weapon(ev.target)
        if weapon is None or weapon == g.weapon(ev.who):
            return
        if (yield from g.ask_yes(self, ev.who, f"可以额外发动{g.name(ev.target)}的武器【{CARD_KIND_BY_ID[weapon].name}】的效果。")):
            g.lend_weapon(ev.who, weapon)
            g.say(self, ev.who, f"额外发动【{CARD_KIND_BY_ID[weapon].name}】的效果")

    def on_card_resolved(self, g, ev) -> None:
        if ev.player == ev.who and ev.kind == "sha":
            g.unlend(ev.who)
