"""烈咬陆鲨 (garchomp)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register

LIN = "lin"
CAP = 2


def scales_of(g, player_id: str) -> int:
    return int(g.flag(player_id, "lin") or 0)


def _gain_scale(g, player_id: str) -> None:
    g.set_flag(player_id, "lin", scales_of(g, player_id) + 1)
    g.set_state(player_id, LIN, True)


def _strip_scales(g, skill, player_id: str) -> int:
    """All the character's 【鳞】 come off; how many they were."""
    count = scales_of(g, player_id)
    if count:
        g.set_flag(player_id, "lin", 0)
        g.set_state(player_id, LIN, False)
        g.say(skill, player_id, f"移除{g.name(player_id)}的{count}枚【鳞】")
    return count


@register
class Shepi(Skill):
    """蛇皮: 锁定技，每回合限一次，受到其他角色造成的伤害后，其选择失去1点体力或获得一枚【鳞】（每人
    至多两枚）。有【鳞】的角色手牌上限-1。"""

    id = "shepi"
    kind = "locked"

    def on_damaged(self, g, ev) -> AnyGenerator:
        if ev.source in (None, ev.who) or not g.alive(ev.source) or g.times_used(ev.who, self.id, "turn") or g.finished:
            return
        scales = scales_of(g, ev.source)
        choices = (("vigour", f"失去1点体力", "vigour"),)
        if scales < CAP:
            choices += ((LIN, "获得一枚【鳞】", LIN),)
        g.count_use(ev.who, self.id, "turn")
        taken = yield from g.ask_one(ev.source, g.prompt_of(self, ev.source, step="pay"), self.name,
                                     f"{g.name(ev.who)}的蛇皮：失去1点体力，或获得一枚【鳞】。", choices,
                                     pick=LIN if scales < CAP else "vigour")
        if taken == LIN:
            _gain_scale(g, ev.source)
            g.say(self, ev.who, f"{g.name(ev.source)}获得一枚【鳞】（{scales + 1}/{CAP}）")
        elif taken == "vigour":
            g.say(self, ev.who, f"{g.name(ev.source)}失去1点体力")
            yield from g.lose_hp(ev.source, 1, self.name)

    def mod_hand_limit(self, g, ev) -> int:
        return int(ev.value) - 1 if scales_of(g, ev.player) else ev.value


@register
class Nilin(Skill):
    """逆鳞: 出牌阶段限一次，选择一名有【鳞】的其他角色，移除其全部【鳞】并弃置其等量的牌。然后选择一项：
    ①对其造成1点伤害，然后翻面；②额外选择至多两名有【鳞】的角色，仅执行移鳞与弃牌。背水：失去此技能。
    The 背水 cost is the skill itself: paid, both options run in order (the draft's 背水 says the two options
    then run one after the other)."""

    id = "nilin"
    limit = "play"
    """The text says 出牌阶段限一次: the engine offered it as often as its owner liked (2026-12-28, the user's
    report of 盖欧卡's 根源 of the same shape)."""
    offensive = True

    def targets(self, g, player_id: str) -> tuple[str, ...]:
        return tuple(seat for seat in g.seats(others_of=player_id) if scales_of(g, seat))

    def use(self, g, player_id: str, target_id: str | None = None) -> AnyGenerator:
        if target_id is None or not scales_of(g, target_id):
            return
        count = _strip_scales(g, self, target_id)
        mine = g.areas(target_id)
        if mine and count:
            lost = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="discard"), self.name,
                                          f"弃置{g.name(target_id)}的{count}张牌。", mine,
                                          least=min(count, len(mine)), most=min(count, len(mine)),
                                          category="discard", pick="least")
            yield from g.discard_of(target_id, lost)
        option = yield from g.ask_one(player_id, g.prompt_of(self, player_id, step="what"), self.name,
                                      "选择一项；背水则两样都做，并失去【逆鳞】。",
                                      (("hurt", "造成1点伤害，然后翻面", "hurt"),
                                       ("more", "额外移至多两名有【鳞】角色的【鳞】并弃牌", "more"),
                                       # the third is the 背水: the button says the keyword, its sentence is the tip
                                       # (2026-12-20, the user's word)
                                       ("both", "背水", "both", "两样都做；失去【逆鳞】。")), pick="hurt")
        if option == "both":
            g.lose(player_id, self.id)
            g.say(self, player_id, "背水：失去【逆鳞】")
            yield from self._hurt(g, player_id, target_id)
            yield from self._more(g, player_id)
        elif option == "hurt":
            yield from self._hurt(g, player_id, target_id)
        elif option == "more":
            yield from self._more(g, player_id)

    def _hurt(self, g, player_id: str, target_id: str) -> AnyGenerator:
        if g.alive(target_id) and g.alive(player_id):
            yield from g.damage(player_id, target_id, 1, skill=self)
        if g.alive(player_id) and not g.finished:
            g.turn_over(player_id)

    def _more(self, g, player_id: str) -> AnyGenerator:
        stripped = 0
        while not g.finished and stripped < 2:
            seats = tuple(seat for seat in g.seats(others_of=player_id) if scales_of(g, seat))
            if not seats:
                return
            seat = yield from g.ask_seats(player_id, g.prompt_of(self, player_id, step="more"), self.name,
                                          "移至多两名有【鳞】角色的【鳞】；不再选择则结束。", seats,
                                          optional=True, pick="enemy", word="不再选择")
            if not seat:
                return
            stripped += 1
            count = _strip_scales(g, self, seat[0])
            mine = g.areas(seat[0])
            if mine and count:
                lost = yield from g.ask_cards(player_id, g.prompt_of(self, player_id, step="discard"), self.name,
                                              f"弃置{g.name(seat[0])}的{count}张牌。", mine,
                                              least=min(count, len(mine)), most=min(count, len(mine)),
                                              category="discard", pick="least")
                yield from g.discard_of(seat[0], lost)
