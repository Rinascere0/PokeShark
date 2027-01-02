"""固拉多 (groudon): 日照, 断崖, and the legendary 大地 (the pack L00)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register

SUNNY = ("sunny_day", "sunny")
"""The kinds that count as 晴天: the card of the pack C01 and the virtual weather 日照 sets."""


def _weather(g) -> str | None:
    return g.environment_kind(None, "weather")


def _is_sunny(g) -> bool:
    return _weather(g) in SUNNY


@register
class Richao(Skill):
    """日照: 准备阶段，你可将天气设为晴天；若场上已有其他天气，须弃置一张牌。晴天时，每回合首次造成伤害
    后，你可摸一张牌。"""

    id = "richao"

    def on_preparation(self, g, ev) -> AnyGenerator:
        seat = ev.who
        if _is_sunny(g):
            return
        every = tuple(g.hand(seat)) + tuple(g.equipment(seat))
        if _weather(g) is None:
            if not (yield from g.ask_yes(self, seat, "可将天气设为晴天。")):
                return
            g.say(self, seat, "将天气设为晴天")
            g.set_environment("sunny", seat)
            return
        if not every:
            return                  # another weather stands and no card pays for covering it
        paid = yield from g.ask_cards(seat, g.prompt_of(self, seat, step="set"), self.name,
                                      "场上已有其他天气：须弃置一张牌，将天气设为晴天。", every,
                                      category="discard", pick="least", optional=True, word="不发动", want=True)
        if paid:
            g.say(self, seat, f"弃置【{g.kind_name(g.card_kind(paid[0]))}】，将天气设为晴天", (paid[0],))
            yield from g.discard((paid[0],))
            g.set_environment("sunny", seat)

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or g.times_used(ev.who, self.id, "turn"):
            return
        g.count_use(ev.who, self.id, "turn")        # the first blow of the turn spends the window, sunny or not
        if not _is_sunny(g) or not g.alive(ev.who):
            return
        if not (yield from g.ask_yes(self, ev.who, "晴天：可摸一张牌。")):
            return
        yield from g.draw(ev.who, 1, self.name)


@register
class Duanya(Skill):
    """断崖: 出牌阶段限一次，你可弃置一张红色牌，对距离为1的一名其他角色造成1点伤害。若发动时为晴天，
    伤害结算后其须弃置一张牌。"""

    id = "duanya"
    limit = "play"
    """The text says 出牌阶段限一次: the engine offered it as often as its owner liked (2026-12-28, the user's
    report of 盖欧卡's 根源 of the same shape)."""
    opens = True
    offensive = True

    def ready(self, g, player_id: str) -> bool:
        # how often it was used is the engine's bookkeeping (``may_use``), not this answer's
        return bool([item for item in g.hand(player_id) if g.color(item) == "red"])

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return tuple(seat for seat in g.seats(others_of=player_id)
                     if g.alive(seat) and g.distance(player_id, seat) == 1)

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        reds = [item for item in g.hand(player_id) if g.color(item) == "red"]
        card, seats = yield from g.ask_segment(
            self, player_id,
            Slot.cards(f"{self.id}:card", self.name, "弃置一张红色牌。", reds, category="use", pick="least"),
            Slot.seats(f"{self.id}:seat", self.name, "对距离为1的一名其他角色。", self.targets(g, player_id),
                       pick="enemy", holds=True),
            seats=(target_id,) if target_id else ())
        if not card or not seats or not g.alive(seats[0]):
            return
        seat = seats[0]
        sunny = _is_sunny(g)                     # read where it fires: 伤害结算后 follows the whole settle
        g.say(self, player_id, f"弃置【{g.kind_name(g.card_kind(card[0]))}】，对{g.name(seat)}造成1点伤害", (card[0],))
        yield from g.discard((card[0],))
        yield from g.damage(player_id, seat, 1, skill=self)
        if not sunny or not g.alive(seat):
            return
        theirs = tuple(g.hand(seat)) + tuple(g.equipment(seat))
        if not theirs:
            return
        paid = yield from g.ask_cards(seat, g.prompt_of(self, seat, step="discard"), self.name,
                                      "晴天时被【断崖】命中：须弃置一张牌。", theirs, category="discard", pick="least")
        if paid:
            g.say(self, seat, f"弃置【{g.kind_name(g.card_kind(paid[0]))}】", (paid[0],))
            yield from g.discard((paid[0],))


@register
class Dadi(Skill):
    """大地 (传说技): 每轮限一次，其他丰缘角色执行晴天回复效果时，其可以不弃置手牌。  Until 2027-01-03 the
    window was the 大晴天 ask of the environments: the option was the character's to take, and the use was counted
    here.  The user's new texts of the pack made 大晴天 (and so 晴天) a weather under which every damage is fire and
    its source draws a card -- there is no 晴天回复效果 left whose cost this could waive --, so the skill stands on
    the table with no window until the user says what it is to do (``docs/PENDING_ISSUES.md``)."""

    id = "dadi"
    kind = "legendary"
    limit = "round"
