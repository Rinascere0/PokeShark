"""索罗亚克 (zoroark)."""

from __future__ import annotations

from pokeshark.data.heroes import HERO_BY_ID
from pokeshark.engine.skills import SKILLS, AnyGenerator, Skill, register


@register
class Huanying(Skill):
    """幻影: 选择此武将时，你可以选择分发到的另外一张武将牌作为伪装，并获得其非锁定技。当你第一次受伤后，
    其他角色于其下个回合开始时会被告知场上存在索罗亚克，并可质疑一名角色是否为伪装。若正确，则你失去伪装，
    且此技能失效；若错误，或所有角色均放弃质疑，则伪装无法再次被质疑。
    Here the disguise is the hero dealt after the last one of the game (``match.py``): the hero is not chosen.
    The others see the disguise, in the log as on a page, until it is seen through."""

    id = "huanying"
    offensive = False

    def on_game_started(self, g, ev) -> None:
        """The hero takes the skills of the one it hides behind (``flags["disguise"]``, laid out by ``match.py``):
        those that are not locked and that the rules know.  Nothing is said of it: the disguise is the point."""
        disguise = g.flag(ev.who, "disguise")
        if not disguise:
            return
        g.set_state(ev.who, "disguised", True)
        taken = tuple(skill_id.rsplit(".", 1)[-1] for skill_id in HERO_BY_ID[disguise].skill_ids
                      if skill_id.rsplit(".", 1)[-1] in SKILLS and SKILLS[skill_id.rsplit(".", 1)[-1]].kind != "locked")
        g.gain(ev.who, taken, quiet=True)
        g.set_flag(ev.who, "disguise_skills", taken)

    def on_damaged(self, g, ev) -> None:
        g.set_flag(ev.who, "huanying_known", True)

    def _seen_through(self, g, player_id: str) -> None:
        g.set_flag(player_id, "disguise_over", True)
        g.lose(player_id, tuple(g.flag(player_id, "disguise_skills") or ()))
        g.set_flag(player_id, "huanying_over", True)
        g.set_state(player_id, "disguised", False)

    def on_turn_started(self, g, ev) -> AnyGenerator:
        seat = ev.player
        if (seat == ev.who or not g.flag(ev.who, "disguise") or g.flag(ev.who, "disguise_over")
                or not g.flag(ev.who, "huanying_known") or g.flag(ev.who, "huanying_safe")
                or g.flag(seat, "huanying_asked") or not g.alive(ev.who)):
            return
        g.set_flag(seat, "huanying_asked", True)
        g.note(f"{g.name(seat)}被告知：场上存在伪装的索罗亚克。")
        accused = yield from g.ask_seats(seat, g.prompt_of(self, seat, step="question"), self.name,
                                         "可以质疑一名角色是否为伪装的索罗亚克。", g.seats(others_of=seat),
                                         optional=True, pick="enemy", word="不质疑")
        if not accused:
            others = [other for other in g.seats(others_of=ev.who) if other != seat]
            if all(g.flag(other, "huanying_asked") for other in others):
                g.set_flag(ev.who, "huanying_safe", True)       # all gave up: never to be questioned again
            return
        if accused[0] == ev.who:
            g.note(f"{g.name(seat)}质疑{g.name(ev.who)}：其伪装被识破，是索罗亚克。")
            self._seen_through(g, ev.who)
        else:
            g.set_flag(ev.who, "huanying_safe", True)
            g.note(f"{g.name(seat)}质疑{g.name(accused[0])}：并非伪装。索罗亚克的伪装无法再次被质疑。")


@register
class Dahan(Skill):
    """大喊: 限定技，出牌阶段，你可以对攻击范围内所有角色造成一点伤害。然后，其中体力比你少的角色可依次
    选择视为对你使用一张【杀】。"""

    id = "dahan"
    kind = "limited"
    offensive = True
    ai_value = 90

    def ready(self, g, player_id: str) -> bool:
        return any(g.in_attack_range(player_id, seat) for seat in g.seats(others_of=player_id))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        targets = tuple(seat for seat in g.seats(others_of=player_id) if g.in_attack_range(player_id, seat))
        g.say(self, player_id, "对攻击范围内的角色各造成1点伤害")
        for seat in targets:
            if g.alive(seat) and g.alive(player_id):
                yield from g.damage(player_id, seat, 1, skill=self)
            if g.finished:
                return
        for seat in targets:
            if (g.alive(seat) and g.alive(player_id) and g.hp_of(seat) < g.hp_of(player_id)
                    and (yield from g.ask_yes(self, seat, f"体力比{g.name(player_id)}少；可以视为对其使用一张【杀】。", as_other=True))):
                yield from g.use_as(seat, "sha", (), (player_id,), skill=self, said=False)
