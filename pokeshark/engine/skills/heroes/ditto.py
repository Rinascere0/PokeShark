"""百变怪 (ditto)."""

from __future__ import annotations

from pokeshark.data.heroes import COPYABLE_SKILLS
from pokeshark.engine.segments import Declined
from pokeshark.engine.skills import SKILLS, AnyGenerator, Skill, Slot, register


def copyable(g, player_id: str) -> tuple[tuple[str, str], ...]:
    """The skills the player may take: of other heroes alive, on the whitelist the data keeps (``COPYABLE_SKILLS``),
    and not had already -- each with whose it is."""
    had = set(g.skills_of(player_id))
    found = []
    for seat in g.seats(others_of=player_id):
        for skill_id in g.skills_of(seat):
            if skill_id not in COPYABLE_SKILLS or skill_id in had:
                continue
            found.append((seat, skill_id))
            had.add(skill_id)
    return tuple(found)


@register
class Bianshen(Skill):
    """变身: 准备阶段，你可复制一名其他角色的一项可复制技能，替换此前以此法获得的技能，至下个回合开始。
    The copy of last turn went when that turn ended (``until``), so there is nothing of it to replace here."""

    id = "bianshen"

    def on_preparation(self, g, ev) -> AnyGenerator:
        """Whom, then which of their skills, as the text says (2026-12-22, the user's rule: 遵从技能的顺序逻辑):
        for the person both in one 段 -- the seat, the skill (a button on the line), 确定 -- and 取消 before that
        and nothing was copied.  A computer seat is asked whom (its way to choose none) and then which, as it
        always was: the skill's place is not on the way where no seat was named."""
        offers = copyable(g, ev.who)
        if not offers:
            return
        seats = tuple(dict.fromkeys(seat for seat, _ in offers))
        try:
            seat, skill_id = yield from g.ask_segment(
                self, ev.who,
                Slot.seats(f"{self.id}:hero", self.name, "准备阶段，可复制一名其他角色的一项可复制技能，至下个回合开始。",
                           seats, pick="ally", asked={"optional": True, "want": True}),
                Slot.one(f"{self.id}:skill", self.name, "复制其一项技能。",
                         lambda before, named: None if not before or not before[0]
                         else tuple((item, f"复制【{SKILLS[item].name}】", item) for other, item in offers
                                    if other == before[0][0])),
            )
        except Declined:
            return                                              # the person's 取消: nothing was copied
        if not seat:
            return                                              # the computer's way to choose none
        skill_id = skill_id[0] if skill_id else None
        if skill_id not in {item for _, item in offers}:
            return
        before = g.flag(ev.who, "bianshen")
        if before and before in g.skills_of(ev.who):
            g.lose(ev.who, before)                      # 替换: one copied skill at a time
        g.gain(ev.who, skill_id, until=("turn", g.state.turn_number))
        g.set_flag(ev.who, "bianshen", skill_id)


@register
class Tidai(Skill):
    """替代: 每回合限一次，成为其他角色的牌或技能目标后、效果结算前，你可复制来源的一项可复制技能，至此次
    对你的效果结算完成。"""

    id = "tidai"

    def on_card_targeted(self, g, ev) -> AnyGenerator:
        if ev.target != ev.who or ev.source in (None, ev.who) or g.times_used(ev.who, self.id, "turn"):
            return
        offers = tuple(item for item in g.skills_of(ev.source)
                       if item in COPYABLE_SKILLS and item not in g.skills_of(ev.who))
        if not offers:
            return
        skill_id = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="skill"), self.name,
                                        f"成为了{g.name(ev.source)}的目标；可复制其一项可复制技能，直至结算完成。",
                                        tuple((item, f"复制【{SKILLS[item].name}】", item) for item in offers), pick="first",
                                        optional=True, want=True)
        if skill_id in offers:
            g.count_use(ev.who, self.id, "turn")         # 不发动: the turn's use is not spent
            g.gain(ev.who, skill_id, until=("resolution",))
