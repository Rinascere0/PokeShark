"""索罗亚克 (zoroark)."""

from __future__ import annotations

from pokeshark.data.heroes import COPYABLE_SKILLS, HERO_BY_ID
from pokeshark.engine.segments import Declined, Slot
from pokeshark.engine.skills import SKILLS, AnyGenerator, Skill, register


def unmask(g, player_id: str) -> None:
    """The disguise comes off: the copied skills go, the state and the flags with them."""
    g.set_flag(player_id, "disguise_over", True)
    g.lose(player_id, tuple(g.flag(player_id, "disguise_skills") or ()))
    g.set_flag(player_id, "huanying_over", True)
    g.set_state(player_id, "disguised", False)
    g.note(f"{g.name(player_id)}解除伪装，露出索罗亚克的真身。")


def _copyable_of(g, player_id: str) -> tuple[str, ...]:
    """The disguise's skills the hero may copy: on the whitelist and not locked (幻影 takes one of them)."""
    disguise = g.flag(player_id, "disguise")
    if not disguise:
        return ()
    return tuple(skill_id.rsplit(".", 1)[-1] for skill_id in HERO_BY_ID[disguise].skill_ids
                 if skill_id.rsplit(".", 1)[-1] in COPYABLE_SKILLS
                 and SKILLS[skill_id.rsplit(".", 1)[-1]].kind != "locked"
                 and skill_id.rsplit(".", 1)[-1] not in g.skills_of(player_id))


@register
class Huanying(Skill):
    """幻影: 选将时，你可选择另一张分发给你的武将牌作为伪装，并复制其一项可复制的非锁定技至解除伪装。
    首次受到伤害后，公开场上存在幻影；每名其他角色于其下个准备阶段可质疑一名其他存活角色：猜中则解除
    伪装、质疑者摸一张牌；猜错则质疑者弃置一张手牌。你也可于出牌阶段主动解除伪装。
    Here the disguise is the hero dealt after the last one of the game (``match.py``): the hero is not chosen,
    and the copy is chosen at the hero's first preparation (the game's start asks nobody).  The others see the
    disguise, in the log as on a page, until it is seen through."""

    id = "huanying"
    offensive = False
    ai_value = 5

    def on_game_started(self, g, ev) -> None:
        """The hero stands behind the one it hides behind (``flags["disguise"]``, laid out by ``match.py``).
        Nothing is said of it: the disguise is the point."""
        if g.flag(ev.who, "disguise"):
            g.set_state(ev.who, "disguised", True)

    def ready(self, g, player_id: str) -> bool:
        return bool(g.flag(player_id, "disguise")) and g.in_state(player_id, "disguised") \
            and not g.flag(player_id, "disguise_over")

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        g.say(self, player_id, "主动解除伪装")
        unmask(g, player_id)

    def on_preparation(self, g, ev) -> AnyGenerator:
        """The hero's first preparation copies one of the disguise's copyable, unlocked skills."""
        offers = _copyable_of(g, ev.who)
        if not offers or g.flag(ev.who, "huanying_taken"):
            return
        skill_id = yield from g.ask_one(ev.who, g.prompt_of(self, ev.who, step="skill"), self.name,
                                        "可复制伪装的一项可复制的非锁定技，至解除伪装。",
                                        tuple((item, f"复制【{SKILLS[item].name}】", item) for item in offers), pick="first",
                                        optional=True, want=True)
        g.set_flag(ev.who, "huanying_taken", True)     # 不发动: the one offer of the game is spent all the same
        g.set_flag(ev.who, "huanying_taken", True)
        if skill_id not in offers:
            return
        taken = (skill_id,)
        g.gain(ev.who, taken, quiet=True)
        g.set_flag(ev.who, "disguise_skills", taken)

    def on_damaged(self, g, ev) -> None:
        if not g.flag(ev.who, "huanying_known"):
            g.set_flag(ev.who, "huanying_known", True)
            g.note("有人察觉：场上存在伪装的索罗亚克。")

    def on_turn_started(self, g, ev) -> AnyGenerator:
        seat = ev.player
        if (seat == ev.who or not g.flag(ev.who, "disguise") or g.flag(ev.who, "disguise_over")
                or not g.flag(ev.who, "huanying_known") or g.flag(seat, "huanying_asked") or not g.alive(ev.who)):
            return
        g.set_flag(seat, "huanying_asked", True)
        g.note(f"{g.name(seat)}被告知：场上存在伪装的索罗亚克。")
        try:
            (accused,) = yield from g.ask_segment(
                self, seat,
                Slot.seats(g.prompt_of(self, seat, step="question"), self.name,
                           "可以质疑一名角色是否为伪装的索罗亚克。", g.seats(others_of=seat),
                           least=1, most=1, pick="enemy", asked={"optional": True, "word": "不质疑"}),
            )
        except Declined:
            return
        if not accused:
            return
        if accused[0] == ev.who:
            g.note(f"{g.name(seat)}质疑{g.name(ev.who)}：其伪装被识破，是索罗亚克。")
            unmask(g, ev.who)
            yield from g.draw(seat, 1, self.name)
        else:
            g.note(f"{g.name(seat)}质疑{g.name(accused[0])}：并非伪装，质疑者弃置一张手牌。")
            hand = g.hand(seat)
            if hand:
                lost = yield from g.ask_cards(seat, g.prompt_of(self, seat, step="penalty"), self.name,
                                              "质疑错了；弃置一张手牌。", hand, category="discard", pick="least")
                yield from g.discard_of(seat, lost)


@register
class Dahan(Skill):
    """大喊: 限定技，出牌阶段，你可先解除伪装，对攻击范围内所有其他角色各造成1点伤害。随后其中体力小于你的
    存活角色可依次视为对你使用无距离限制的【杀】。"""

    id = "dahan"
    kind = "limited"
    offensive = True
    ai_value = 90

    def ready(self, g, player_id: str) -> bool:
        return any(g.in_attack_range(player_id, seat) for seat in g.seats(others_of=player_id))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        if g.flag(player_id, "disguise") and g.in_state(player_id, "disguised") and not g.flag(player_id, "disguise_over"):
            g.say(self, player_id, "先解除伪装")
            unmask(g, player_id)
        targets = tuple(seat for seat in g.seats(others_of=player_id) if g.in_attack_range(player_id, seat))
        g.say(self, player_id, "对攻击范围内的角色各造成1点伤害")
        for seat in targets:
            if g.alive(seat) and g.alive(player_id):
                yield from g.damage(player_id, seat, 1, skill=self)
            if g.finished:
                return
        for seat in targets:
            if (g.alive(seat) and g.alive(player_id) and g.hp_of(seat) < g.hp_of(player_id)
                    and (yield from g.ask_yes(self, seat, f"体力比{g.name(player_id)}少；可以视为对其使用一张无距离限制的【杀】。",
                                              as_other=True))):
                yield from g.use_as(seat, "sha", (), (player_id,), skill=self, said=False)
