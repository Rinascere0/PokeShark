"""沙漠蜻蜓 (flygon)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


SAND = "sand"


@register
class Fuyou(Skill):
    """浮游: 锁定技，你不能成为【过河拆桥】的目标。当你处于【沙隐】状态，你亦不能成为【顺手牵羊】的目标。"""

    id = "fuyou"
    kind = "locked"

    def is_untargetable(self, g, ev) -> bool:
        if ev.target != ev.who:
            return False
        if ev.kind == "dismantle":
            return True
        return ev.kind == "steal" and g.in_state(ev.who, "sand_hide")


@register
class Liusha(Skill):
    """流沙: 回合结束阶段，你可以将一张牌置于武将牌上方，称为【沙】，你至多拥有3张【沙】。若你于此回合没有
    造成任何伤害，你进入【沙隐】状态（当你于回合外需要响应【南蛮入侵】或【决斗】而打出【杀】，或响应
    【万箭齐发】或【杀】而打出【闪】时，你可以将一张与伤害牌花色相同的【沙】当作相应的牌打出）。"""

    id = "liusha"

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who:
            return
        sand = g.pile(ev.who, SAND)
        if len(sand) < 3 and (yield from g.ask_yes(self, ev.who, "结束阶段，可以将牌堆顶一张牌置为【沙】（至多三张）。")):
            drawn = g._draw_cards(1, self.name, judgment=True)
            if drawn and not g.finished:
                top = drawn[0]
                g.say(self, ev.who, "将牌堆顶一张牌置为【沙】", private=True)
                yield from g.to_pile(ev.who, SAND, (top,), face_down=True, seen_by=ev.who)
        hidden = not g.times_used(ev.who, "liusha:dealt", "turn")
        if hidden and not g.in_state(ev.who, "sand_hide"):
            g.set_state(ev.who, "sand_hide", True)
            g.say(self, ev.who, "本回合没有造成伤害，进入【沙隐】状态")
        elif not hidden and g.in_state(ev.who, "sand_hide"):
            g.set_state(ev.who, "sand_hide", False)
            g.say(self, ev.who, "本回合造成了伤害，不再是【沙隐】状态")

    def on_turn_started(self, g, ev) -> None:
        if ev.player == ev.who and g.in_state(ev.who, "sand_hide"):
            g.set_state(ev.who, "sand_hide", False)     # the hiding lasts to the hero's next turn's start

    def on_dealt_damage(self, g, ev) -> None:
        if ev.source == ev.who:
            g.count_use(ev.who, "liusha:dealt", "turn")

    def as_response(self, g, player_id: str, kind: str) -> tuple[tuple[str, str], ...]:
        if g.in_own_turn(player_id) or not g.in_state(player_id, "sand_hide") or kind not in ("sha", "shan"):
            return ()
        answered = g.answered_card()
        if answered is None:
            return ()
        return tuple((card_id, f"将【沙】当【{g.kind_name(kind)}】打出") for card_id in g.pile(player_id, SAND)
                     if g.card_suit(card_id) == g.card_suit(answered))


@register
class Shayu(Skill):
    """沙狱: 限定技，你可以弃置全部【沙】并防止一次即将到来的伤害。"""

    id = "shayu"
    kind = "limited"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        sand = g.pile(ev.who, SAND)
        if ev.target != ev.who or not sand or g.spent(ev.who, self.id):
            return
        if not (yield from g.ask_yes(self, ev.who, f"将受到{ev.amount}点伤害；可以弃置全部【沙】（{len(sand)}张）并防止之。")):
            return
        g.awaken(ev.who, self)
        g.say(self, ev.who, f"弃置{len(sand)}张【沙】，防止这次伤害", sand)
        yield from g.discard(sand)
        ev.prevented = True
