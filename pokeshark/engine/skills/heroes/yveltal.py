"""伊裴尔塔尔 (yveltal): 归天 and the limited 黑翼 (the pack L00)."""

from __future__ import annotations

from pokeshark.engine.skills import AnyGenerator, Skill, register


@register
class Guitian(Skill):
    """归天: 每回合限一次，当你造成伤害时，若你体力不满，回复1点体力；若你体力值大于目标，获得其一张手牌。"""

    id = "guitian"
    limit = "turn"

    def on_dealt_damage(self, g, ev) -> AnyGenerator:
        if ev.source != ev.who or g.times_used(ev.who, self.id, "turn") or not g.alive(ev.who):
            return
        me, target = g._player(ev.who), g._player(ev.target)
        g.count_use(ev.who, self.id, "turn")
        if me.hp < me.max_hp:
            g.say(self, ev.who, "体力不满，回复1点体力")
            yield from g.heal(ev.who, 1, reason="skill")
        if me.hp > target.hp and g.hand(ev.target):
            card_id = g.state.random_stream.choice(g.hand(ev.target))
            g.say(self, ev.who, f"体力值大于{g.name(ev.target)}，获得其一张手牌")
            yield from g.obtain(ev.who, (card_id,))


@register
class Heiyi(Skill):
    """黑翼: 限定技，进入濒死时，你可令至多两名其他角色依次选择交给你一张【桃】或受到你造成的1点伤害。
    （改稿注 2026-12-23：此结算优先于求桃，拿到的【桃】一定能救自己。）"""

    id = "heiyi"
    kind = "limited"

    def on_dying(self, g, ev) -> AnyGenerator:
        if g.spent(ev.who, self.id):
            return
        others = [seat.player_id for seat in g.live_players() if seat.player_id != ev.who]
        if not others:
            return
        if not (yield from g.ask_yes(self, ev.who, "濒死时，可令至多两名其他角色依次交给你一张【桃】，或受到你造成的1点伤害。")):
            return
        g.awaken(ev.who, self)
        got: list[str] = []
        seats = yield from g.ask_seats(ev.who, g.prompt_of(self, ev.who, step="who"), self.name,
                                       "选择至多两名其他角色。", tuple(others), least=1, most=2, pick="enemy")
        for seat in seats or ():
            # a 【桃】 of the hand (the cards are the answers), or the way out: 1 damage (``docs/CHANGELOG.md``:
            # the draft's 改稿注 -- this runs before the ask for 桃, so a 桃 got here surely saves its holder)
            peaches = tuple(item for item in g.hand(seat) if g.card_kind(item) == "tao")
            given = yield from g.ask_cards(seat, g.prompt_of(self, seat, step="pay"), self.name,
                                           f"交给{g.name(ev.who)}一张【桃】，或受到其造成的1点伤害。", peaches,
                                           category="give", pick="least", optional=True, word="受到1点伤害", want=True)
            if given:
                paid = given[0]
                got.append(paid)
                g.say(self, seat, f"将【桃】交给{g.name(ev.who)}", (paid,))
                yield from g.obtain(ev.who, (paid,))
            else:
                yield from g.damage(ev.who, seat, 1, skill=self)
                if g.finished:
                    return
        if got:
            g.say(self, ev.who, f"收到{len(got)}张【桃】，可用于救援自己")
