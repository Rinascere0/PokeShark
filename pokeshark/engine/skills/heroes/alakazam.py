"""胡地 (alakazam): 魔守 gates the damage it receives; 强念 reads a 杀's target."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

KINDS_ALLOWED = ("sha", "duel")
"""The kinds of damage 魔守 may receive: a 杀's and a 决斗's."""


@register
class Moshou(Skill):
    """魔守: 锁定技，你只能受到【杀】或【决斗】造成的伤害。"""

    id = "moshou"
    kind = "locked"

    def is_damage_prevented(self, g, ev) -> bool:
        """The engine asks and announces: a damage of another kind does not land (a skill's damage has no kind)."""
        if ev.target != ev.who or ev.kind in KINDS_ALLOWED:
            return False
        if ev.source is not None and ev.source != ev.target and not g.applies(self, ev.who, ev.source):
            return False
        return True


@register
class Qiangnian(Skill):
    """强念: 每回合限一次，当你使用【杀】指定一名目标时，你可各展示你与其一张手牌。
    若颜色相同，弃置这两张牌且此杀对其伤害+1；否则，你获得其展示的牌。"""

    id = "qiangnian"
    offensive = True

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if (ev.source != ev.who or ev.kind != "sha" or not g.alive(ev.target)
                or g.times_used(ev.who, "qiangnian:used", "turn") or not g.alive(ev.who)
                or not g.hand(ev.who) or not g.hand(ev.target)):
            return
        mine = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="show"), self.name,
                                      "可以各展示你与其一张手牌：同色则弃置且此杀伤害+1，异色则获得其展示的牌。", g.hand(ev.who),
                                      category="show", pick="least", optional=True, word="不发动", want=True)
        if not mine:
            return                                              # nothing shown: the turn's use is not spent
        g.count_use(ev.who, "qiangnian:used", "turn")
        theirs = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="theirs"), self.name,
                                        "展示其一张手牌。", g.hand(ev.target), category="show", pick="most")
        yield from g.reveal(ev.who, mine[0])
        yield from g.reveal(ev.target, theirs[0])
        same = g.color(mine[0]) == g.color(theirs[0])
        if same:
            g.set_flag(ev.who, "qiangnian_boost", ev.target, until="resolution")
            yield from g.discard((mine[0], theirs[0]))
            g.say(self, ev.who, f"强念：同色，此杀对{g.name(ev.target)}伤害+1")
        else:
            g.say(self, ev.who, f"强念：异色，获得{g.name(ev.target)}展示的牌")
            yield from g.obtain(ev.who, theirs[0])
            g.take_back(ev.who, mine[0])

    def mod_damage_amount(self, g, ev) -> int:
        if ev.source != ev.who or ev.kind != "sha" or g.flag(ev.who, "qiangnian_boost") != ev.target:
            return ev.value
        return ev.value + 1
