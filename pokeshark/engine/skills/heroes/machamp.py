"""怪力 (machamp): 爆裂 wrecks one area of what its 杀 hurt; 无防 makes the first blow unanswerable."""

from __future__ import annotations

from pokeshark.engine.segments import Declined
from pokeshark.engine.skills import AnyGenerator, Skill, Slot, register


@register
class Baolie(Skill):
    """爆裂: 每回合限一次，【杀】对其他角色造成伤害后，你可弃置其一个区域内至多两张牌（手牌随机）。"""

    id = "baolie"
    offensive = True

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if (ev.source != ev.who or ev.kind != "sha" or not g.alive(ev.target) or not g.alive(ev.who)
                or g.finished or g.times_used(ev.who, f"{self.id}:used", "turn")):
            return
        areas = []
        if g.hand(ev.target):
            areas.append(("hand", "手牌", "area"))
        if g.equipment(ev.target):
            areas.append(("equip", "装备区", "area"))
        if g.judgement_cards(ev.target):
            areas.append(("judge", "判定区", "area"))
        if not areas:
            return
        said = "可弃置其一个区域内至多两张牌（手牌随机）。"
        if len(areas) > 1:
            # which area, then (on the ways of the equipment and the judgement area) which of their cards: one 段
            # for the person (2026-12-22, the user's rule: 遵从技能的顺序逻辑) -- the area (a button on the line),
            # the cards (in the tray: they are another's), 确定 -- and 取消 before that and the turn's use is not
            # spent.  The way of the hand asks for no card: those are drawn at random.  A computer seat is asked the
            # area (its way to choose nothing among its options) and then the cards, as it always was.
            try:
                taken, lost = yield from g.ask_segment(
                    self, ev.who,
                    Slot.one(f"{self.id}:area", self.name, said, tuple(areas), pick="hand",
                             out=("pass", "不发动", "pass"), asked={"optional": True, "want": True}),
                    Slot.cards(f"{self.id}:which", self.name, "弃置其中至多两张牌。",
                               lambda before, named: None if not before or not before[0]
                               else g.equipment(ev.target) if before[0][0] == "equip"
                               else g.judgement_cards(ev.target) if before[0][0] == "judge" else None,
                               category="discard", least=1, most=2, pick="most", asked={"want": True}),
                )
            except Declined:
                return                                  # the person's 取消: the turn's use is not spent
            if not taken:
                return                                  # the computer's 不发动: the turn's use is not spent
            area = taken[0]
            g.count_use(ev.who, f"{self.id}:used", "turn")
            if area != "hand":
                g.say(self, ev.who, f"爆裂：弃置{g.name(ev.target)}的{len(lost)}张牌")
        else:
            area = areas[0][0]
            lost = ()
        if area == "hand":
            if len(areas) == 1:
                # hand cards alone: nothing is left to choose -- the question is yes or no
                if not (yield from g.ask_yes(self, ev.who, said)):
                    return
                g.count_use(ev.who, f"{self.id}:used", "turn")
            cards = tuple(g.hand(ev.target))
            stream = g.state.random_stream
            pool = list(cards)
            lost = []
            while len(pool) > max(0, len(pool) + len(lost) - 2):
                lost.append(pool.pop(pool.index(stream.choice(pool))))
            g.say(self, ev.who, f"爆裂：随机弃置{g.name(ev.target)}的{len(lost)}张手牌")
        elif len(areas) == 1:
            cards = g.equipment(ev.target) if area == "equip" else g.judgement_cards(ev.target)
            lost = yield from g.ask_cards(ev.who, g.prompt_of(self, ev.who, step="which"), self.name,
                                          said, cards, category="discard",
                                          least=1, most=min(2, len(cards)), pick="most", optional=True, want=True)
            if not lost:
                return                                  # 不发动: the turn's use is not spent
            g.count_use(ev.who, f"{self.id}:used", "turn")
            g.say(self, ev.who, f"爆裂：弃置{g.name(ev.target)}的{len(lost)}张牌")
        if lost:
            yield from g.discard_of(ev.who, lost, self)


@register
class Wufang(Skill):
    """无防: 锁定技，出牌阶段首张使用的伤害牌不可被目标响应；你不能响应其他角色使用的伤害牌。

    The first damage card of the hero's play phase is marked at ``card_committed``; the mark lives one
    resolution, and the response queries say what it means.  The own-side half answers the questions asked
    of the hero as a responder."""

    id = "wufang"
    kind = "locked"

    def on_card_committed(self, g, ev) -> None:
        # the phase's FIRST damage card is the marked one; its mark answers this card's resolution alone
        if (ev.player != ev.who or ev.how != "use" or g.finished or g.flag(ev.who, "wufang_first_id")
                or ev.kind not in ("sha", "duel", "barbarians", "arrows")):
            return
        g.set_flag(ev.who, "wufang_first_id", ev.cards[0] if ev.cards else ev.kind, until="play")
        g.set_flag(ev.who, "wufang_armed", True, until="resolution")

    def is_unavoidable(self, g, ev) -> bool:
        if ev.kind != "sha":
            return False
        if ev.source == ev.who and bool(g.flag(ev.who, "wufang_armed")):
            return True                             # the phase's first damage card: its targets cannot answer
        return ev.target == ev.who and ev.source != ev.who and g.alive(ev.who)   # the hero cannot 闪 another's 杀

    def is_kill_unanswerable(self, g, ev) -> bool:
        if ev.source == ev.who and bool(g.flag(ev.who, "wufang_armed")):
            return True                             # 决斗 or 南蛮入侵: the targets cannot answer
        if ev.target == ev.who and ev.source != ev.who and g.alive(ev.who):
            return True                             # the hero cannot answer another's 杀
        return False

    # the target-side half covers the 杀's and the tricks' own answers (the responses of a target); 无懈 is
    # another's say-so, not a target's response, and the query that would close it closes it for everyone
