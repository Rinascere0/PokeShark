"""美丽花 (bellossom)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register
from pokeshark.engine.state import Visibility

FLOWER = "flower"


def drop_flower(g, skill, player_id: str, step: str, what: str) -> AnyGenerator:
    """A 花 is discarded for one of 花舞's effects; the card, or None where none was discarded."""
    flowers = g.pile(player_id, FLOWER)
    if not flowers:
        return None
    lost = yield from g.ask_cards(player_id, g.prompt_of(skill, player_id, step=step), skill.name, f"弃置一张【花】：{what}。",
                                  flowers, category="discard", pick="least")
    if not lost:
        return None
    g.say(skill, player_id, f"弃置一张【花】，{what}", lost)
    yield from g.discard(lost)
    return lost[0]


@register
class Shengzhang(Skill):
    """生长: 每当你使用或打出一张梅花基本牌或锦囊牌，你可以摸一张牌并将一张牌置于武将牌上方，称为【花】。"""

    id = "shengzhang"

    def on_card_committed(self, g, ev) -> AnyGenerator:
        if (ev.player != ev.who or not ev.cards or g.card_suit(ev.cards[0]) != "clubs"
                or g.card_category(ev.cards[0]) not in ("basic", "trick") or not g.alive(ev.who)):
            return
        if not (yield from g.ask_yes(self, ev.who, "使用或打出了一张梅花牌；可以摸一张牌，并将一张牌置于武将牌上方，称为【花】。")):
            return
        yield from g.draw(ev.who, 1, self.name)
        if g.areas(ev.who):
            put = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="put"), self.name,
                                         "将一张牌置于武将牌上方，称为【花】。", g.areas(ev.who), category="put", pick="least")
            yield from g.put(self, ev.who, FLOWER, put)


@register
class Maosheng(Skill):
    """茂盛: 觉醒技，回合开始阶段，若你【花】的数量为3张或更多，你须减一点体力上限并获得【花舞】。"""

    id = "maosheng"
    kind = "awaken"

    def on_preparation(self, g, ev) -> AnyGenerator:
        if len(g.pile(ev.who, FLOWER)) < 3 or g.spent(ev.who, self.id):
            return
        g.awaken(ev.who, self)
        g.say(self, ev.who, "减1点体力上限，获得【花舞】")
        g.reduce_max_hp(ev.who, 1)
        g.gain(ev.who, "huawu")


@register
class Huawu(Skill):
    """花舞 (had after 茂盛): 你可于回合内任一阶段弃置一张【花】并发动相应效果：回合开始、结束~摸一张牌；
    判定~替换判定牌；摸牌~少摸一张牌并回复一点体力；出牌~使下一张【杀】造成的伤害+1；弃牌~取消弃牌，并
    视为使用了一张【五谷丰登】。  To replace a judgement card the 花 that is dropped is the card put in its place."""

    id = "huawu"
    offensive = True
    ai_value = 40

    def ready(self, g, player_id: str) -> bool:
        return bool(g.pile(player_id, FLOWER))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        """The play phase's effect: the next 杀 of the turn deals one more."""
        yield from drop_flower(g, self, player_id, "play", "使下一张【杀】造成的伤害+1")
        g.set_flag(player_id, "huawu_kill", True, until="turn")

    def mod_damage_amount(self, g, ev) -> int:
        if ev.source == ev.who and ev.kind == "sha" and g.flag(ev.who, "huawu_kill"):
            g.set_flag(ev.who, "huawu_kill", None)
            return int(ev.value) + 1
        return ev.value

    def _draw_one(self, g, ev) -> AnyGenerator:
        if g.pile(ev.who, FLOWER) and (yield from g.ask_yes(self, ev.who, "可以弃置一张【花】，摸一张牌。")):
            yield from drop_flower(g, self, ev.who, "draw", "摸一张牌")
            yield from g.draw(ev.who, 1, self.name)

    def on_preparation(self, g, ev) -> AnyGenerator:
        yield from self._draw_one(g, ev)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        if ev.player == ev.who:                 # its own turn: every seat's turn ends at this timing
            yield from self._draw_one(g, ev)

    def on_before_judgement(self, g, ev) -> AnyGenerator:
        flowers = g.pile(ev.who, FLOWER)
        if not flowers:
            return
        if (yield from g.ask_yes(self, ev.who, "判定前，可以弃置一张【花】，以之替换判定牌。")):
            chosen = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="judge"), self.name, "以哪张【花】作为判定牌？",
                                            flowers, category="judge", pick="least")
            if chosen:
                g.say(self, ev.who, f"以{g.card_word(chosen[0])}替换判定牌", chosen)
                zone = g.pile_zone(ev.who, FLOWER)
                yield from g._move_with_loss_triggers(chosen[0], "resolving", owner_id=None, controller_id=None,
                                                     visibility=Visibility.PUBLIC, how="moved")
                ev.card = chosen[0]

    def on_draw_phase(self, g, ev) -> AnyGenerator:
        if ev.count <= 0 or not g.pile(ev.who, FLOWER):
            return
        if (yield from g.ask_yes(self, ev.who, "可以弃置一张【花】，少摸一张牌并回复一点体力。")):
            yield from drop_flower(g, self, ev.who, "draw_less", "少摸一张牌并回复一点体力")
            ev.count = int(ev.count) - 1
            yield from g.heal(ev.who, 1)

    def on_discard_phase(self, g, ev) -> AnyGenerator:
        if int(ev.excess) <= 0 or not g.pile(ev.who, FLOWER):
            return
        if (yield from g.ask_yes(self, ev.who, "可以弃置一张【花】，取消弃牌，并视为使用了一张【五谷丰登】。")):
            yield from drop_flower(g, self, ev.who, "discard", "取消弃牌，并视为使用了一张【五谷丰登】")
            ev.cancel = True
            yield from g.use_as(ev.who, "harvest", (), (), skill=self)
