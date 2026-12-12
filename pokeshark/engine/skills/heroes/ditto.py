"""百变怪 (ditto)."""

from __future__ import annotations

from pokeshark.engine.skills import SKILLS, AnyGenerator, Skill, register


def copyable(g, player_id: str) -> tuple[tuple[str, str], ...]:
    """The skills the player may take: of other heroes alive, written in the rules (the twenty-five standard heroes'
    are not: they are the engine's own), not awaken ones, and not had already -- each with whose it is."""
    had = set(g.skills_of(player_id))
    found = []
    for seat in g.seats(others_of=player_id):
        for skill_id in g.skills_of(seat):
            if skill_id not in SKILLS or SKILLS[skill_id].kind == "awaken" or skill_id in had:
                continue
            found.append((seat, skill_id))
            had.add(skill_id)
    return tuple(found)


@register
class Bianshen(Skill):
    """变身: 回合开始阶段，你可以获得场上任一个武将的一个技能。  The skill it took before goes when it takes
    another: it is one other hero that it is."""

    id = "bianshen"

    def on_preparation(self, g, ev) -> AnyGenerator:
        offers = copyable(g, ev.who)
        if not offers:
            return
        if not (yield from g.ask_yes(self, ev.who, "回合开始阶段，可以获得场上一名武将的一个技能。")):
            return
        seats = tuple(dict.fromkeys(seat for seat, _ in offers))
        seat = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="hero"), self.name, "选择一名武将。",
                                      seats, pick="ally")
        if not seat:
            return
        skill_id = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="skill"), self.name, "获得其一个技能。",
                                        tuple((item, f"获得【{SKILLS[item].name}】", item) for other, item in offers
                                              if other == seat[0]), pick="first")
        if skill_id not in {item for _, item in offers}:
            return
        before = g.flag(ev.who, "bianshen")
        if before and before not in ("xuqi",):
            g.lose(ev.who, before)
        g.gain(ev.who, skill_id)
        g.set_flag(ev.who, "bianshen", skill_id)


@register
class Tidai(Skill):
    """替代: 当你成为某张牌或某个技能的目标时，你可以获得来源的一个技能直至结算完成。"""

    id = "tidai"

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if ev.target != ev.who or ev.source in (None, ev.who):
            return
        offers = tuple(item for item in g.skills_of(ev.source) if item in SKILLS and item not in g.skills_of(ev.who))
        if not offers:
            return
        if not (yield from g.ask_yes(self, ev.who, f"成为了{g.name(ev.source)}的目标；可以获得其一个技能，直至结算完成。")):
            return
        skill_id = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="skill"), self.name, "获得其一个技能。",
                                        tuple((item, f"获得【{SKILLS[item].name}】", item) for item in offers), pick="first")
        if skill_id in offers:
            g.gain(ev.who, skill_id, until=("resolution",))
