"""快龙 (dragonite): 神速 strikes at each round's opening and re-arms 多鳞; 多鳞 softens or stops one blow."""

from __future__ import annotations

from pokeshark.engine.segments import Declined
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register


@register
class Shensu(Skill):
    """神速: 每轮开始时，你可弃置一张牌，视为使用无距离限制的普通【杀】。若造成伤害，重置【多鳞】。

    The engine fires ``round_started`` where the round's number moves (the head seat's normal turn beginning);
    the deemed 杀's damage is watched through the resolution the use brings."""

    id = "shensu"
    offensive = True

    def on_round_started(self, g, ev) -> AnyGenerator:
        """The card and whom, as the text says (2026-12-22, the user's rule: 遵从技能的顺序逻辑): for the person
        both in one 段 -- the card, the target, 确定 -- and 取消 before that and nothing was paid; the card is thrown
        away after the 段 is confirmed, with the deemed use.  For a seat the computer answers (and where 段 are not
        asked at all) the questions stay as they always were, the card thrown away between them -- the computer's
        course is what the corpus pins, and it must not move."""
        if g.finished or not g.alive(ev.who) or not g.areas(ev.who):
            return
        targets = tuple(seat for seat in g.seats(others_of=ev.who) if g.alive(seat))
        if not targets:
            return
        if g.opens_for(ev.who):
            try:
                lost, seat = yield from g.ask_segment(
                    self, ev.who,
                    Slot.cards(f"{self.id}:cost", self.name, "每轮开始时，可弃置一张牌，视为使用无距离限制的普通【杀】。",
                               g.areas(ev.who), category="discard", pick="least",
                               asked={"optional": True, "word": "不发动", "want": True}),
                    Slot.seats(f"{self.id}:target", self.name, "此【杀】的目标。",
                               lambda before, named: targets if before and before[0] else None, pick="enemy"),
                )
            except Declined:
                return                                          # the person's 取消: nothing was paid
            if not lost:
                return                                          # 托管's way to choose nothing
            yield from g.discard_of(ev.who, lost, self)
        else:
            lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="cost"), self.name,
                                          "每轮开始时，可弃置一张牌，视为使用无距离限制的普通【杀】。", g.areas(ev.who),
                                          category="discard", pick="least", optional=True, word="不发动", want=True)
            if not lost:
                return
            yield from g.discard_of(ev.who, lost, self)
            seat = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="target"), self.name,
                                          "此【杀】的目标。", targets, least=1, most=1, pick="enemy")
            if not seat:
                return
        before = g.hp_of(seat[0])
        yield from g.use_as(ev.who, "sha", (), (seat[0],), skill=self)
        if g.spent(ev.who, "duolin") and g.hp_of(seat[0]) < before:
            g.reset_use(ev.who, "duolin")
            g.say(self, ev.who, "神速：此杀造成过伤害，重置多鳞")


@register
class Duolin(Skill):
    """多鳞: 限定技，将受到伤害时，你可令伤害-1；若你未受伤，改为防止此次伤害。"""

    id = "duolin"
    kind = "limited"

    def on_before_damage(self, g, ev) -> AnyGenerator:
        # the ask lives here, where the engine may stop for an answer; the queries are facts, not questions
        if (ev.target != ev.who or g.spent(ev.who, self.id) or not g.alive(ev.who) or g.finished
                or int(ev.amount) <= 0):
            return
        if not (yield from g.ask_yes(self, ev.who, "将受到伤害；可令伤害-1（未受伤则改为防止之）。")):
            return
        g.awaken(ev.who, self)
        if g.hp_of(ev.who) == g.max_hp_of(ev.who):
            ev.prevented = True
            g.say(self, ev.who, "多鳞：未受伤，防止此次伤害")
        else:
            ev.amount = int(ev.amount) - 1
            g.say(self, ev.who, "多鳞：此伤害-1")
