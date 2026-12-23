"""盖欧卡 (kyogre): 降雨, 根源, and the legendary 汪洋 (the pack L00)."""

from __future__ import annotations

from pokeshark.data.cards import CARD_KIND_BY_ID, CardCategory
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register

RAINY = ("rain_dance", "rainy")
"""The kinds that count as 雨天: the card of the pack C01 and the virtual weather 降雨 sets."""


def _weather(g) -> str | None:
    return g.environment_kind(None, "weather")


def _is_rainy(g) -> bool:
    return _weather(g) in RAINY


@register
class Jiangyu(Skill):
    """降雨: 准备阶段，你可将天气设为雨天；若场上已有其他天气，须弃置一张牌。雨天时，每回合首次使用非
    延时锦囊结算后，你摸一张牌。"""

    id = "jiangyu"

    def on_preparation(self, g, ev) -> AnyGenerator:
        seat = ev.who
        if _is_rainy(g):
            return
        every = tuple(g.hand(seat)) + tuple(g.equipment(seat))
        if _weather(g) is None:
            if not (yield from g.ask_yes(self, seat, "可将天气设为雨天。")):
                return
            g.say(self, seat, "将天气设为雨天")
            g.set_environment("rainy", seat)
            return
        if not every:
            return
        answer = yield from g.ask_one(seat, g.prompt_of(self, seat, step="set"), self.name,
                                      "场上已有其他天气：须弃置一张牌，将天气设为雨天。",
                                      tuple((f"set:{item}", f"弃置【{g.kind_name(g.card_kind(item))}】", "discard")
                                            for item in every) + (("pass", "不发动", "pass"),))
        if isinstance(answer, str) and answer.startswith("set:"):
            paid = answer.removeprefix("set:")
            g.say(self, seat, f"弃置【{g.kind_name(g.card_kind(paid))}】，将天气设为雨天", (paid,))
            yield from g.discard(paid)
            g.set_environment("rainy", seat)

    def on_card_resolved(self, g, ev) -> AnyGenerator:
        if ev.player != ev.who or g.times_used(ev.who, self.id, "turn"):
            return
        kind = CARD_KIND_BY_ID.get(ev.kind)
        if kind is None or kind.category is not CardCategory.TRICK or kind.subtype != "immediate":
            return
        g.count_use(ev.who, self.id, "turn")     # the first immediate trick of the turn spends the window
        if not _is_rainy(g) or not g.alive(ev.who):
            return
        g.say(self, ev.who, "雨天：摸一张牌")
        yield from g.draw(ev.who, 1, self.name)


@register
class Genyuan(Skill):
    """根源: 出牌阶段限一次，你可弃置一张黑色牌，视为使用一张【南蛮入侵】。若发动时为雨天，此牌结算后，
    你可令其中一名未受到此牌伤害的角色交给你一张手牌。"""

    id = "genyuan"
    opens = True
    offensive = True
    ai_feature = "barbarians"

    def ready(self, g, player_id: str) -> bool:
        return bool([item for item in g.hand(player_id) if g.color(item) == "black"]) \
            and not g.times_used(player_id, self.id, "turn")

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return ()

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        blacks = [item for item in g.hand(player_id) if g.color(item) == "black"]
        cards, = yield from g.ask_segment(
            self, player_id,
            Slot.cards(f"{self.id}:card", self.name, "弃置一张黑色牌，视为【南蛮入侵】。", blacks,
                       category="use", pick="least"))
        if not cards:
            return
        card = cards[0]
        rain = _is_rainy(g)
        g.say(self, player_id, f"弃置【{g.kind_name(g.card_kind(card))}】，视为使用【南蛮入侵】", (card,))
        stood = {seat: (g._player(seat).hp, g.armour_points(seat)) for seat in g.seats(others_of=player_id)
                 if g.alive(seat)}
        yield from g.use_as(player_id, "barbarians", card, (), skill=self)
        if not rain:
            return
        untouched = tuple(seat for seat, (hp, armour) in stood.items()
                          if g.alive(seat) and (g._player(seat).hp, g.armour_points(seat)) == (hp, armour))
        if not untouched:
            return
        answer = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="take"), self.name,
                                      "雨天：可令其中一名未受到此牌伤害的角色交给你一张手牌。",
                                      tuple((f"take:{seat}", g.name(seat), "target") for seat in untouched)
                                      + (("pass", "不发动", "pass"),))
        if not (isinstance(answer, str) and answer.startswith("take:")):
            return
        seat = answer.removeprefix("take:")
        hand = g.hand(seat)
        if not hand:
            return                              # nothing the seat could hand over
        give = yield from g.ask_one(seat, g.prompt_of(self, seat, step="give"), self.name,
                                    f"交给{g.name(player_id)}一张手牌。",
                                    tuple((f"give:{item}", f"交给【{g.kind_name(g.card_kind(item))}】", "discard")
                                          for item in hand))
        if isinstance(give, str) and give.startswith("give:"):
            paid = give.removeprefix("give:")
            g.say(self, seat, f"将【{g.kind_name(g.card_kind(paid))}】交给{g.name(player_id)}", (paid,))
            yield from g.obtain(player_id, (paid,))


@register
class Wangyang(Skill):
    """汪洋 (传说技): 每轮限一次，其他丰缘角色通过雨天摸牌后，其可额外摸一张牌，然后交给你一张牌。  The
    window is the 求雨 draw of the environments (``engine/environment.py``); the use is counted there."""

    id = "wangyang"
    kind = "legendary"
    limit = "round"
