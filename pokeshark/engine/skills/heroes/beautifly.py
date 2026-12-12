"""狩猎凤蝶 (beautifly)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

FEATHER = "feather"
EFFECTS = (("kill", "出牌阶段额外使用一张【杀】"), ("hand", "手牌上限+1"), ("distance", "计算与其他角色的距离-1"))
"""What having 羽 does for the hero; one of the three, the hero's choice."""


def effect_of(g, player_id: str) -> str | None:
    if not g.pile(player_id, FEATHER):
        return None
    return g.flag(player_id, "tuipi_effect")


def choose_effect(g, skill, player_id: str) -> AnyGenerator:
    """After 羽 were gained or lost the hero says again what having them does for it."""
    count = len(g.pile(player_id, FEATHER))
    if count and g.alive(player_id) and (g.flag(player_id, "tuipi_count") != count or not g.flag(player_id, "tuipi_effect")):
        taken = yield from g.ask_one(player_id, g.prompt_of(skill, player_id, step="effect"), skill.name,
                                     f"你有{count}张【羽】；选择一项效果。",
                                     tuple((key, word, key) for key, word in EFFECTS), pick="first")
        g.set_flag(player_id, "tuipi_effect", taken)
    g.set_flag(player_id, "tuipi_count", count)
    if not count:
        g.set_flag(player_id, "tuipi_effect", None)


@register
class Tuipi(Skill):
    """蜕皮: 每回合限一次，回合开始或结束阶段，你可弃置区域内一张牌然后摸一张牌。然后，若被弃置的牌位于装备区
    或判定区，你可以将一张牌置于武将牌上方，称为【羽】。当你有【羽】时，你拥有下列效果之一：1.出牌阶段
    额外使用一张【杀】；2.你的手牌上限+1；3.你计算与其他角色的距离-1。每当你获得（或失去）一张【羽】，
    你可重新选择效果。"""

    id = "tuipi"

    def on_preparation(self, g, ev) -> AnyGenerator:
        yield from self._peel(g, ev.who)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        yield from self._peel(g, ev.who)

    def _peel(self, g, player_id: str) -> AnyGenerator:
        if not g.in_own_turn(player_id) or g.times_used(player_id, self.id, "turn") or not g.areas(player_id, judgement=True):
            return
        if not (yield from g.ask_yes(self, player_id, "可弃置区域内一张牌，然后摸一张牌。")):
            return
        g.count_use(player_id, self.id, "turn")
        mine = g.areas(player_id, judgement=True)
        lost = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="card"), self.name, "弃置区域内一张牌。", mine,
                                      category="discard", pick="least")
        player = g._player(player_id)
        worn = g.where(lost[0]) in (player.equipment_zone_id, player.judgment_zone_id)
        yield from g.discard_of(player_id, lost, self)
        if g.alive(player_id):
            yield from g.draw(player_id, 1, self.name)
        if worn and g.alive(player_id) and g.areas(player_id) and (yield from g.ask_yes(
                self, player_id, "被弃置的牌位于装备区或判定区；可以将一张牌置于武将牌上方，称为【羽】。")):
            put = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="put"), self.name,
                                         "将一张牌置于武将牌上方，称为【羽】。", g.areas(player_id), category="put", pick="least")
            yield from self._feather(g, player_id, put)

    @staticmethod
    def _feather(g, player_id: str, put: tuple[str, ...]) -> AnyGenerator:
        """A 羽 is laid: over the hero's own card, or (after 蝶舞) over any other player's."""
        skill = g.skill_named("tuipi")
        if put and g.flag(player_id, "diewu") and (yield from g.ask_yes(skill, player_id, "可以将之交给任一名其他角色。")):
            seat = yield from g.ask_seats(player_id, g.prompt_of(skill, player_id, step="give"), skill.name, "将【羽】交给一名其他角色。",
                                          g.seats(others_of=player_id), pick="ally")
            if seat:
                yield from g.put(skill, player_id, FEATHER, put, over=seat[0])
                # a feather over another player's card is but a pile there: the effects of 蜕皮 are its hero's
                return
        if put:
            yield from g.put(skill, player_id, FEATHER, put)
        yield from choose_effect(g, skill, player_id)

    def mod_kill_limit(self, g, ev) -> int:
        return int(ev.value) + 1 if ev.player == ev.who and effect_of(g, ev.who) == "kill" else ev.value

    def mod_hand_limit(self, g, ev) -> int:
        return int(ev.value) + 1 if ev.player == ev.who and effect_of(g, ev.who) == "hand" else ev.value

    def mod_distance(self, g, ev) -> int:
        return int(ev.value) - 1 if ev.source == ev.who and effect_of(g, ev.who) == "distance" else ev.value


@register
class Diewu(Skill):
    """蝶舞: 觉醒技，回合开始阶段，若你的【羽】的数量大于或等于3，你须减一点体力上限并获得【轻羽】，且以后
    你于【蜕皮】获得【羽】时，你可将之交给任一名其他角色。"""

    id = "diewu"
    kind = "awaken"
    order = 1                    # after 蜕皮 may have laid this turn's 羽

    def on_preparation(self, g, ev) -> AnyGenerator:
        if len(g.pile(ev.who, FEATHER)) < 3 or g.spent(ev.who, self.id):
            return
        g.awaken(ev.who, self)
        g.say(self, ev.who, "减1点体力上限，获得【轻羽】；此后获得【羽】时可交给任一名其他角色")
        g.reduce_max_hp(ev.who, 1)
        g.set_flag(ev.who, "diewu", True)
        g.gain(ev.who, "qingyu")


@register
class Qingyu(Skill):
    """轻羽 (had after 蝶舞): 回合开始阶段，你可弃置一张【羽】并获得【轻身】、【轻快】直至回合结束。"""

    id = "qingyu"
    order = 2                    # after 蝶舞, which may be what gave it

    def on_preparation(self, g, ev) -> AnyGenerator:
        feathers = g.pile(ev.who, FEATHER)
        if not feathers:
            return
        if not (yield from g.ask_yes(self, ev.who, "回合开始阶段，可弃置一张【羽】并获得【轻身】、【轻快】直至回合结束。")):
            return
        yield from g.discard_of(ev.who, feathers[:1], self)
        g.set_flag(ev.who, "tuipi_count", None)
        yield from choose_effect(g, g.skill_named("tuipi"), ev.who)
        g.gain(ev.who, ("qingshen", "qingkuai"), until=("turn", g.state.turn_number))
