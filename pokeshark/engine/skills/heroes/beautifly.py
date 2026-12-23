"""狩猎凤蝶 (beautifly)."""

from __future__ import annotations

from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills import AnyGenerator, Skill, register

FEATHER = "feather"
EFFECTS = (("kill", "出牌阶段额外使用一张【杀】"), ("hand", "手牌上限+1"), ("distance", "计算与其他角色的距离-1"))
"""What having 羽 does for its holder; one of the three, the holder's choice."""


def effect_of(g, player_id: str) -> str | None:
    if not g.pile(player_id, FEATHER):
        return None
    return g.flag(player_id, "tuipi_effect")


def choose_effect(g, skill, player_id: str) -> AnyGenerator:
    """After the feathers over the player's card were gained or lost the player says again what having them
    does for it."""
    count = len(g.pile(player_id, FEATHER))
    if count and g.alive(player_id) and (g.flag(player_id, "tuipi_count") != count or not g.flag(player_id, "tuipi_effect")):
        taken = yield from g.ask_one(player_id, g.prompt_of(skill, player_id, step="effect"), skill.name,
                                     f"你有{count}张【羽】；选择一项增益。",
                                     tuple((key, word, key) for key, word in EFFECTS), pick="first")
        g.set_flag(player_id, "tuipi_effect", taken)
    g.set_flag(player_id, "tuipi_count", count)
    if not count:
        g.set_flag(player_id, "tuipi_effect", None)


@register
class Tuipi(Skill):
    """蜕皮: 每回合限一次，准备或结束阶段，你可弃置区域内一张牌并摸一张牌。若弃置装备区或判定区的牌，可将
    摸到的牌置为【羽】。每局首次获得【羽】时，额外摸一张牌。有【羽】的角色选择一项增益：出牌阶段额外使用
    一张【杀】、手牌上限+1、计算距离-1；【羽】数量变化时可重选。"""

    id = "tuipi"

    def on_preparation(self, g, ev) -> AnyGenerator:
        yield from self._peel(g, ev.who)

    def on_turn_ended(self, g, ev) -> AnyGenerator:
        yield from self._peel(g, ev.who)

    def _peel(self, g, player_id: str) -> AnyGenerator:
        if not g.in_own_turn(player_id) or g.times_used(player_id, self.id, "turn") or not g.areas(player_id, judgement=True):
            return
        mine = g.areas(player_id, judgement=True)
        lost = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="card"), self.name,
                                      "可弃置区域内一张牌，然后摸一张牌。", mine,
                                      category="discard", pick="least", optional=True, word="不发动", want=True)
        if not lost:
            return                                              # nothing dropped: the turn's use is not spent
        g.count_use(player_id, self.id, "turn")
        player = g._player(player_id)
        worn = g.where(lost[0]) in (player.equipment_zone_id, player.judgment_zone_id)
        yield from g.discard_of(player_id, lost, self)
        if not g.alive(player_id):
            return
        drawn = yield from g.draw(player_id, 1, self.name)
        if not drawn or not worn or not g.alive(player_id):
            return
        if not g.flag(player_id, "diewu") or not g.opens_for(player_id):
            if not (yield from g.ask_yes(self, player_id, "被弃置的牌位于装备区或判定区；可将摸到的牌置为【羽】。")):
                return
            if not g.flag(player_id, "tuipi_first_feather"):
                g.set_flag(player_id, "tuipi_first_feather", True)
                g.say(self, player_id, "本局首次获得【羽】，额外摸一张牌")
                yield from g.draw(player_id, 1, self.name)
        # after 蝶舞 the person names whose card the 【羽】 is laid over in one 段 (``_feather``): whether it is
        # made a 【羽】 at all is the 段's 取消, and the first 【羽】's extra card is drawn once it is made
        yield from self._feather(g, player_id, drawn)

    @staticmethod
    def _feather(g, player_id: str, put: tuple[str, ...]) -> AnyGenerator:
        """The drawn card is laid: over the hero's own card, or (after 蝶舞) over any character's.  The holder
        of the feathers says what having them does."""
        skill = g.skill_named("tuipi")
        if not put:
            return
        holder = player_id
        if g.flag(player_id, "diewu"):
            if g.opens_for(player_id):
                # the person: whether the card is made a 【羽】 at all is the 取消 of the one 段 that names whose
                # card it is laid over -- the hero's own card is among the seats
                try:
                    # what comes back is what the one place chose: the seat, in a tuple of its own (until 2026-12-24
                    # it was read as the seat itself, and the 【羽】 was laid over what was not a seat)
                    seat, = yield from g.ask_segment(
                        skill, player_id,
                        Slot.seats(g.prompt_of(skill, player_id, step="give"), skill.name,
                                   "可将摸到的牌置为【羽】，置于任意角色处；取消则不置为【羽】。", g.seats(),
                                   pick="ally", asked={"optional": True, "word": "置于自己武将牌上", "want": True}))
                except Declined:
                    return
                if seat:
                    holder = seat[0]
                if not g.flag(player_id, "tuipi_first_feather"):
                    g.set_flag(player_id, "tuipi_first_feather", True)
                    g.say(skill, player_id, "本局首次获得【羽】，额外摸一张牌")
                    yield from g.draw(player_id, 1, skill.name)
            else:
                seat = yield from g.ask_seats(player_id, g.prompt_of(skill, player_id, step="give"), skill.name,
                                              "可将【羽】置于任意角色处。", g.seats(), pick="ally",
                                              optional=True, word="置于自己武将牌上", want=True)
                if seat:
                    holder = seat[0]                        # 不发动: the feather is laid over the hero's own card, as before
        yield from g.put(skill, player_id, FEATHER, put, over=holder)
        yield from choose_effect(g, skill, holder)

    def mod_kill_limit(self, g, ev) -> int:
        return int(ev.value) + 1 if effect_of(g, ev.player) == "kill" else ev.value

    def mod_hand_limit(self, g, ev) -> int:
        return int(ev.value) + 1 if effect_of(g, ev.player) == "hand" else ev.value

    def mod_distance(self, g, ev) -> int:
        return int(ev.value) - 1 if effect_of(g, ev.source) == "distance" else ev.value


@register
class Diewu(Skill):
    """蝶舞: 觉醒技，准备阶段，若有至少两张【羽】，减1点体力上限并获得【轻羽】。此后获得【羽】时，可将其
    置于任意角色处。"""

    id = "diewu"
    kind = "awaken"
    order = 1                    # after 蜕皮 may have laid this turn's 羽

    def on_preparation(self, g, ev) -> AnyGenerator:
        if len(g.pile(ev.who, FEATHER)) < 2 or g.spent(ev.who, self.id):
            return
        g.awaken(ev.who, self)
        g.say(self, ev.who, "减1点体力上限，获得【轻羽】；此后获得【羽】时可置于任意角色处")
        g.reduce_max_hp(ev.who, 1)
        g.set_flag(ev.who, "diewu", True)
        g.gain(ev.who, "qingyu")


@register
class Qingyu(Skill):
    """轻羽 (had after 蝶舞): 准备阶段，你可弃置一张【羽】，获得【轻身】、【轻快】至回合结束。"""

    id = "qingyu"
    order = 2                    # after 蝶舞, which may be what gave it

    def on_preparation(self, g, ev) -> AnyGenerator:
        feathers = g.pile(ev.who, FEATHER)
        if not feathers:
            return
        if not (yield from g.ask_yes(self, ev.who, "准备阶段，可弃置一张【羽】，获得【轻身】、【轻快】至回合结束。")):
            return
        yield from g.discard_of(ev.who, feathers[:1], self)
        g.set_flag(ev.who, "tuipi_count", None)
        yield from choose_effect(g, g.skill_named("tuipi"), ev.who)
        g.gain(ev.who, ("qingshen", "qingkuai"), until=("turn", g.state.turn_number))
