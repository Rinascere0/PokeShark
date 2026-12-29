"""The battle's show, its second round (战斗演出第二轮, 2026-12-29): what the web page's script plays by the user's spec of
the second pack (``PokeShark_R2_实施规范.md`` beside ``~/poke/PokeShark_BattleFX_R2``; `docs/PRESENTER.md`, 战斗演出).
The first round's module (``tests/test_shark_show.py``) is the bridge whole: here are the four local effects of the spec's
first batch -- its 3.1, 3.3, 3.4 and 3.5 -- and the counterexamples its list of acceptance names (A01, A02, C01, D01, E01),
each expectation written from what the rules confirm, never from what the script happens to do.

- the landing (3.1): a card another seat took off one by a 过河拆桥 -- or an equipment a skill of another seat made go -- is
  proven to lie on the discard pile by the pile itself (its top is that card, and it was not the top before); then a copy
  flies to the pile and breaks ONCE where it lands, heard once with it; nothing is ever played on the seat it was taken
  from.  Where the pile does not say so (the card lies under another, the top did not move, the card went to another
  seat), nothing breaks -- and never a card that was stolen, nor one its own seat threw away;
- the dodge (3.3): no job stands over the seat; its PICTURE alone steps aside on the canvas over the table -- aside of the
  way, towards the side where it keeps the most room, 24 px at most and a 24th of its width --, half-seen at 95 ms with its
  afterimage, 40 % of the way back at 220, home by 360, and nothing left; a second 闪 while one is on begins anew;
- the duel (3.4): a 杀 answered is no burst (the picture of the one who played it shakes by 3 px); the blow is ONE golden
  star on the card of the seat that took it, the general burst not added; the 决斗 being resolved is kept and let go;
- the recovery (3.5): ``clamp(3 + delta, 4, 8)`` green crosses over the picture, all within 650 ms, the exact number at
  the picture's edge, heard once; no ring, no motion of the card; nothing where nothing was gained, none for a seat that
  stands again or is another hero.

The games are the frozen computer's (``tests/frozen_ai.py``): the bridge of the first round's driver, with a page that
keeps what the page is asked to fly.  The arithmetic and the timeline of a copy -- what needs places -- is run in node on
a canvas that says yes to everything and records what it is asked.  What the elements show is looked at in a headless
browser, not tested.  node has to be on the PATH; without it every test but the kit's is skipped.
"""
from __future__ import annotations

import copy
import json
import subprocess
import unittest
from collections import Counter

from pokeshark.presenter import Theme, codex_view, setup_form

from tests import frozen_ai
from tests.test_shark_show import DUEL, FIVE, LONG_DUEL, MINUS, SCRIPT, _node, reel, seats

DRIVER = r"""
// the bridge of the second round: the first round's (above) with a page that keeps what it is asked to fly to the pile
// (``flyToPile``), that says where the chip of an equipment stood when the test names its card (``slots``), and with the
// two shows that are no job recorded as they are asked for: the dodge of a picture (``afterimage``) and the shake of a
// 决斗's answer (``quiver``)
function bridge2(test) {
    var kept = {}, sent = [], heard = [], client = clientOf(kept, sent);
    (test.settings || []).forEach(function (setting) { client.setShow(setting[0], setting[1]); });
    var flown = [], ghosted = [], moved = [], banners = [];
    var page = {client: client, nodes: {}, plateOf: function () { return null; }, moves: function () { return test.moves !== false; },
                flows: function () { return false; }};
    page.flyToPile = function (card, seat, from, ms, delay) {
        flown.push({card: card.id, seat: seat, box: !!from, ms: ms, delay: delay});
        return true;
    };
    page.slotOf = function (cardId) { return (test.slots || []).indexOf(cardId) >= 0 ? {left: 10, top: 10, width: 64, height: 16} : null; };
    var show = new SHOW.Show(page), out = [], telling = [false], tell = show.tell;
    show.sounds.play = function (name) { if (this.kit && this.kit.sfx[name]) heard.push(name); return false; };
    show.tell = function () { telling[0] = true; return tell.apply(this, arguments); };
    var act = show.act, quiver = show.quiver, after = show.afterimage, banner = show.banner;
    show.act = function (id, kind) { moved.push(kind + ' @' + id); return act.apply(this, arguments); };
    show.quiver = function (id) { ghosted.push('quiver ' + id); return quiver.apply(this, arguments); };
    show.afterimage = function (target, source) { ghosted.push('afterimage ' + target + ' of ' + source); return after.apply(this, arguments); };
    show.banner = function (level, title, name) { banners.push(level + ' ' + title + (name ? ' (' + name + ')' : '')); return banner.apply(this, arguments); };
    /* what a probe may read: the methods ``test.trace`` names, each call with its first arguments and what it came back
       with (a card is named by its id, a seat's state by its keys) */
    var traced = [], plain = function (one) { return one && typeof one === 'object' ? (one.id || 'state of ' + Object.keys(one).length) : one; };
    (test.trace || []).forEach(function (key) {
        var own = show[key];
        show[key] = function () { var back = own.apply(this, arguments); traced.push(key + ' ' + JSON.stringify([].map.call(arguments, plain)) + ' -> ' + JSON.stringify(back)); return back; };
    });
    client.take(Object.assign({v: 1, kind: 'form'}, test.form));
    (test.games || []).forEach(function (models, game) {
        if (game) client.game += 1;
        models.forEach(function (model, at) {
            var before = show.front.jobs.slice(), was = openOf(show.open), cards = model.stage.cards;
            telling[0] = false;
            client.take({v: 1, kind: 'table', view: model});
            show.draw();
            var step = {stop: at, read: telling[0], kind: model.stage.kind, card: cards.length ? cards[cards.length - 1].kind : null,
                        actor: model.stage.actor, targets: model.stage.targets.slice(), text: model.stage.text,
                        asked: show.front.jobs.filter(function (job) { return before.indexOf(job) < 0; }).map(named),
                        heard: heard.splice(0), moved: moved.splice(0), flown: flown.splice(0), ghosted: ghosted.splice(0),
                        banners: banners.splice(0), open: openOf(show.open), wasOpen: was, duels: show.duels.length, over: !!model.result,
                        trace: traced.splice(0)};
            if (test.again) {
                var once = show.front.jobs.slice();
                telling[0] = false;
                show.draw();                               // a model drawn again (a click, a resize): nothing anew
                step.again = show.front.jobs.filter(function (job) { return once.indexOf(job) < 0; }).map(named)
                    .concat(heard.splice(0), flown.splice(0), ghosted.splice(0), moved.splice(0), telling[0] ? ['told again'] : []);
            }
            if (!(test.hold || []).some(function (one) { return one === at; })) aged(show.front, BREATH);
            out.push(step);
        });
    });
    return {steps: out, duels: show.duels.length};
}

// pieces of the engine that need places: on a canvas that says yes to everything and records what it is asked
function pieces(input) {
    var out = {}, calls = [], fills = [], images = [], texts = [], held, quiet;
    function recorder(shared) {
        var stack = [];
        return new Proxy({}, {
            get: function (target, name) {
                var kept;
                if (name === 'canvas') return shared.canvas;
                /* as a real context keeps what a drawing set between ``save`` and ``restore`` (the state of the recorder is one
                 * object: without this the alpha of one drawing was read at the next, which never set its own) */
                if (name === 'save') return function () { stack.push({globalAlpha: shared.globalAlpha, globalCompositeOperation: shared.globalCompositeOperation, fillStyle: shared.fillStyle}); };
                if (name === 'restore') return function () { kept = stack.pop(); if (kept) Object.assign(shared, kept); };
                if (name in shared) return shared[name];
                if (name === 'createLinearGradient' || name === 'createRadialGradient') return function () { return {addColorStop: function () {}}; };
                return function () {
                    calls.push(String(name));
                    if (name === 'fillRect') fills.push([shared.fillStyle, Math.round(arguments[0] * 100) / 100, Math.round(arguments[1] * 100) / 100,
                                                        Math.round(arguments[2] * 100) / 100, Math.round(arguments[3] * 100) / 100]);
                    if (name === 'fillText') texts.push([Math.round(arguments[1] * 100) / 100, Math.round(arguments[2] * 100) / 100]);
                    if (name === 'drawImage') images.push([arguments.length, Math.round(arguments[arguments.length - 4] * 100) / 100,
                                                           Math.round(arguments[arguments.length - 3] * 100) / 100, Math.round(arguments[arguments.length - 2] * 100) / 100,
                                                           Math.round(arguments[arguments.length - 1] * 100) / 100, shared.globalAlpha, shared.globalCompositeOperation]);
                };
            },
            set: function (target, name, value) { shared[name] = value; return true; }
        });
    }
    held = {globalAlpha: 1, fillStyle: '', globalCompositeOperation: 'source-over'};
    quiet = new Proxy({}, {get: function (target, name) {
        if (name === 'createLinearGradient') return function () { return {addColorStop: function () {}}; };
        return function () {};
    }, set: function () { return true; }});
    function canvasOf(width, height, context) {
        var canvas = {width: 0, height: 0, box: {left: 100, top: 50, width: width, height: height}};
        canvas.getBoundingClientRect = function () { return this.box; };
        canvas.getContext = function () { return context; };
        return canvas;
    }
    function state(extra) {
        return Object.assign({mode: 'standard', reduced: false, low: false, quality: 1, ambient: true, mute: false, shake: true, slow: 1,
                              font: 'x', field: {left: 100, top: 50, width: 948, height: 473}, stage: null, mine: null}, extra || {});
    }
    var context = recorder(held), fx = new SHOW.BattleFx(canvasOf(948, 473, context), {manifest: {}}, '/art/', state());
    var at = {left: 300, top: 200, width: 100, height: 80}, plain = new SHOW.BattleFx(null, null, '/art/', state());

    // -- how many crosses a recovery twinkles; none by a theme that has no kit
    out.count = [1, 2, 3, 4, 5, 8, 20, 0].map(function (one) { return fx.crossCount(one); });
    out.noKit = plain.twinkle(at, {amount: 3});

    // -- the crosses in time: how many stand at a moment, in what colours, how large; the same seed at the same places
    function twinkled(amount, times) {
        var job = fx.twinkle(at, {amount: amount, seed: 7}), first = [];
        fx.draw(1000);
        first = fills.splice(0).slice();
        return times.map(function (time) {
            fx.draw(1000 + time);
            var drawn = fills.splice(0), wide = drawn.filter(function (one) { return one[0] !== '#0d7233'; }).map(function (one) { return one[3]; });
            return [time, drawn.length / 4, Array.from(new Set(drawn.map(function (one) { return one[0]; }))).sort(),
                    wide.length ? [Math.min.apply(null, wide), Math.max.apply(null, wide)] : null];
        }).concat([[job === null, first.length / 4]]);
    }
    out.six = twinkled(3, [0, 100, 229.9, 230.1, 450, 629.9, 630.1]);
    fx.clear();                                     // the six are over: the eight are a job of their own
    out.eight = twinkled(5, [450, 649.9, 650.1]);
    fx.clear();
    var small = new SHOW.BattleFx(canvasOf(948, 473, context), {manifest: {}}, '/art/', state());
    small.twinkle({left: 300, top: 200, width: 40, height: 40}, {amount: 1, seed: 1});
    small.draw(1000);
    small.draw(1050);
    out.small = Math.max.apply(null, fills.splice(0).filter(function (one) { return one[0] !== '#0d7233'; }).map(function (one) { return one[3]; }));
    var tall = new SHOW.BattleFx(canvasOf(948, 473, context), {manifest: {}}, '/art/', state());
    tall.twinkle({left: 300, top: 200, width: 200, height: 200}, {amount: 1, seed: 1});
    tall.draw(1000);
    tall.draw(1050);
    out.tall = Math.max.apply(null, fills.splice(0).filter(function (one) { return one[0] !== '#0d7233'; }).map(function (one) { return one[3]; }));
    var again = new SHOW.BattleFx(canvasOf(948, 473, context), {manifest: {}}, '/art/', state());
    fx.twinkle(at, {amount: 2, seed: 11});
    again.twinkle(at, {amount: 2, seed: 11});
    fx.draw(2000);
    var mine = fills.splice(0);
    again.draw(3000);
    out.places = [JSON.stringify(mine) === JSON.stringify(fills.splice(0)), mine.length / 4];

    // -- a job that carries a sound: heard once, as its first frame is drawn, and never again
    var heard = [], landing = new SHOW.BattleFx(canvasOf(948, 473, context), {manifest: {fire: {file: 'art/fx/atlases/fire.png', durationMs: 400, frames: 12,
                                                                                               columns: 4, frameWidth: 256, frameHeight: 256, blend: 'lighter'}}}, '/art/', state());
    landing.onSound = function (name) { heard.push(name); };
    landing.images.fire = {};
    landing.play('fire', {at: at, delay: 200, sound: 'fire'});
    out.sound = [1000, 1199, 1250, 1400].map(function (time) { landing.draw(time); return heard.slice(); });

    // -- one copy of a picture: the dodge and the shake, frame by frame (the canvas's coordinates: the picture stands at 100, 50)
    var page = {client: clientOf({}, []), nodes: {}, plateOf: function () { return null; }, moves: function () { return true; }, flows: function () { return false; }};
    var show = new SHOW.Show(page), box = {left: 200, top: 100, width: 100, height: 80};
    var picture = {image: {naturalWidth: 200, naturalHeight: 160}, part: {getBoundingClientRect: function () { return box; }}, sprite: false};
    globalThis.document = {createElement: function () { return canvasOf(100, 80, quiet); }};
    globalThis.getComputedStyle = function () { return {borderTopLeftRadius: '8px', backgroundImage: 'none'}; };
    function frame(kind, age) {
        images.length = 0;
        calls.length = 0;
        show.ghost(context, {box: {left: 100, top: 50}}, {kind: kind, at: 1000, ms: kind === 'quiver' ? 180 : 360, x: 20, y: 0, picture: picture}, 1000 + age);
        /* the afterimage is its own canvas, drawn whole (five arguments); the copy is cut out of the picture (nine) */
        function drawn(count) { return images.filter(function (one) { return one[0] === count; }).map(function (one) { return [one[1], one[2], Math.round(one[5] * 10000) / 10000]; }); }
        return {after: drawn(5), copy: drawn(9),
                lines: calls.filter(function (one) { return one === 'stroke'; }).length};
    }
    function shown(kind, age) {                      // [the age, what is drawn of the afterimage, of the copy, how many lines]
        var one = frame(kind, age);
        return [age, one.after, one.copy, one.lines];
    }
    out.dodge = [0, 95, 157.5, 220, 359, 360].map(function (age) { return shown('dodge', age); });
    out.quiver = [0, 179, 180].map(function (age) { return shown('quiver', age); });
    var furthest = 0;
    for (var age = 0; age < 180; age += 3) {
        furthest = Math.max(furthest, frame('quiver', age).copy.length ? Math.max(Math.abs(frame('quiver', age).copy[0][0] - 100), Math.abs(frame('quiver', age).copy[0][1] - 50)) : 0);
    }
    out.shake = Math.round(furthest * 100) / 100;

    // -- which way a dodge goes: across the way from the source, towards the side where the picture keeps the most room
    var asked = [], act = show.act;
    show.act = function (id, kind, options) { asked.push([kind, options ? options.x || 0 : 0, options ? options.y || 0 : 0]); return act.apply(this, arguments); };
    show.pictureOf = function () { return null; };              // (no picture decoded: the class alone -- the copy itself is above)
    function hundredths(value) { return Math.round(value * 100) / 100; }
    function dodge(field, top, width, way) {
        show.state.field = field;
        show.way = way ? function () { return way; } : function () { return null; };
        show.pictureBox = function () { return {left: 400, top: top, right: 400 + width, bottom: top + 80, width: width, height: 80}; };
        asked.length = 0;
        show.ghosts = {};
        show.afterimage('AI1', 'P1');
        return [asked[0].map(function (part) { return typeof part === 'number' ? hundredths(part) : part; }),
                show.ghosts.AI1 ? [show.ghosts.AI1.x, show.ghosts.AI1.y].map(hundredths) : null];
    }
    var field = {left: 0, top: 0, width: 1000, height: 300}, fromLeft = {length: 200, x: 200, y: 0};
    out.side = [dodge(field, 20, 100, fromLeft),            // room below: down, 24 px
                dodge(field, 230, 100, fromLeft),           // the foot of the field close: up
                dodge(field, 20, 40, fromLeft),             // a picture 40 wide: a 24th of it
                dodge({left: 0, top: 0, width: 1000, height: 100}, 8, 100, fromLeft),   // little room either way: the more room, as far as it goes
                dodge(field, 20, 100, {length: 282.84, x: 200, y: -200}),                // a blow from below left: across that way
                dodge(field, 20, 100, null)];                                                 // no way known: the class alone, no copy
    show.state.reduced = true;
    out.calm = dodge(field, 20, 100, fromLeft);              // where nothing may move: no copy
    show.state.reduced = false;

    // -- where a word stands: over the middle of the picture, or where it is told to (a recovery's number: the picture's edge)
    show.crest = function () { return {x: 50, y: 60}; };
    show.cardOf = function () { return null; };
    show.edgeOf = function () { return {x: 136, y: 599}; };
    out.wordAt = [show.word('AI1', '+1', {at: show.edgeOf('AI1')}), show.word('AI1', '+1')].map(function (job) { return [job.at.x, job.at.y]; });
    // -- beside which corner of the picture that number rises: the top right one; where the table ends too near it (a plate
    //    of a tall phone's side column), the top left one; where neither side has room, just inside the top right corner
    show.pictureBox = function () { return {left: 400, top: 20, right: 500, bottom: 100, width: 100, height: 80}; };
    show.state.field = field;
    var corner = SHOW.Show.prototype.edgeOf, beside = [corner.call(show, 'AI1')];
    show.state.field = {left: 0, top: 0, width: 502, height: 300};                 // the table ends 2 px past the picture
    beside.push(corner.call(show, 'AI1'));
    show.pictureBox = function () { return {left: 0, top: 20, right: 502, bottom: 100, width: 502, height: 80}; };
    beside.push(corner.call(show, 'AI1'));
    out.edge = beside.map(function (point) { return [point.x, point.y]; });
    show.pictureBox = function () { return {left: 400, top: 20, right: 500, bottom: 100, width: 100, height: 80}; };

    // -- a number whose anchor is the top corner of a picture whose plate stands at the table's edge (a seat of the top row
    //    of a phone: 12 px above it is outside the canvas): it begins just inside the field and, having nothing to rise over,
    //    stands there till it goes
    var raised = new SHOW.BattleFx(canvasOf(948, 473, context), {manifest: {}}, '/art/', state()), low = raised.popup('+1', {x: 300, y: 54}, {size: 18});
    raised.draw(2000);
    texts.length = 0;
    raised.draw(2010);
    out.raised = [texts.slice(), low.size];
    texts.length = 0;
    raised.draw(2510);
    out.raised.push(texts.slice());

    // -- the copy's standing entry: it goes when the copy's time is over (the canvas asks for no frame for nothing), the copy
    //    with it; two 闪 in a row: one copy
    show.ghosts = {AI1: {kind: 'quiver', at: show.time, ms: 180, picture: picture}};
    show.standing(input.model);
    /* what ``busy`` asks of the standing list -- an entry that is not still (the whole of it is true besides: two words of
     * the piece before stand on this canvas and never go) */
    var restless = function () { return show.front.standing.some(function (one) { return !one.still; }); };
    out.standing = [show.front.standing.length, restless()];
    show.time += 181;
    show.front.standing[0].draw(context, show.front, show.time);
    out.ended = [show.front.standing.length, restless(), 'AI1' in show.ghosts];
    show.time += 100;
    show.pictureBox = function () { return {left: 400, top: 20, right: 500, bottom: 100, width: 100, height: 80}; };
    show.pictureOf = function () { return picture; };
    show.afterimage('AI1', 'P1');
    show.time += 100;
    show.afterimage('AI1', 'P1');
    show.standing(input.model);
    out.twice = [Object.keys(show.ghosts).length, show.front.standing.length, show.front.standing[0].key, Math.round(show.ghosts.AI1.at - (show.time - 100))];
    delete globalThis.document;
    delete globalThis.getComputedStyle;
    return out;
}
"""

RUN = r"""
var INPUT = __CASES__;
var answer = {};
Promise.resolve().then(function () {
    if (INPUT.bridge) answer.bridge = bridge2(INPUT.bridge);
    if (INPUT.pieces) answer.pieces = pieces(INPUT.pieces);
}).then(function () {
    process.stdout.write(JSON.stringify(answer), function () { process.exit(0); });
}).catch(function (error) {
    console.error(error && error.stack || error);
    process.exit(1);
});
"""


def setUpModule():
    """The games the bridge reads are played by the computer of the starting point of the plan of the AI: what is held here is
    what the show makes of what the rules say, not the computer's play."""
    games = frozen_ai.fixed_games()
    games.start()
    unittest.addModuleCleanup(games.stop)


def _program(cases: dict) -> str:
    from tests.test_shark_show import DRIVER as FIRST
    return FIRST + "\n" + DRIVER + "\n" + RUN.replace("__CASES__", json.dumps(cases))


def _run(cases: dict) -> dict:
    result = subprocess.run([_node(), "-", str(SCRIPT)], input=_program(cases), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240, encoding="utf-8")
    if result.returncode != 0:
        raise AssertionError("node failed:\n" + result.stderr[-4000:])
    return json.loads(result.stdout)


def _bridge(games: list[list[dict]], bare: bool = False, **options) -> dict:
    """The bridge of the second round over ``games`` (``again``, ``slots``, ``moves``, ``settings``); ``bare``: the form of a
    theme that has no kit."""
    theme = Theme.load()
    form = {"form": dict(setup_form(theme), fx=None) if bare else setup_form(theme), "codex": codex_view(theme), "stats": None, "name": theme.name}
    return _run({"bridge": dict({"form": form, "games": games}, **options)})["bridge"]


def landed(models: list[dict], steps: list[dict]) -> list[tuple[int, str, str, dict]]:
    """The cues ``effect`` of a 过河拆桥 that show the card it acted on, with the use open: ``(stop, the seat it was taken
    from, where the card lay -- its equipment or its hand --, the card)``.  Read off the models and the use the bridge saw
    open, never off what the show asked for."""
    found = []
    for index, (model, step) in enumerate(zip(models, steps)):
        open_ = step["wasOpen"]
        if step["kind"] != "effect" or not open_ or open_["kind"] != "dismantle" or len(model["stage"]["cards"]) < 2:
            continue
        card = model["stage"]["cards"][-1]
        target, = open_["targets"]
        was = seats(models[index - 1])[target]
        found.append((step["stop"], target, "equipment" if any(one["id"] == card["id"] for one in was["equips"]) else "hand", card))
    return found


def unmade(models: list[dict], steps: list[dict]) -> list[tuple[int, str, dict]]:
    """The stops at which an equipment of a seat that lives on left it for the discard pile by ANOTHER's doing -- 吕布's
    麒麟弓 makes a mount of the seat his 杀 hurt go --: the card it was is the pile's top now, and was not before.
    ``(stop, seat, card)``, read off the models.  Not among them: the cue ``discard``; the cue ``equip`` of the seat itself
    (its model has the old card gone and the new one not in its place yet); a line of the same model that says the seat set
    off a skill of its own (制衡 throws an armour away, 时律 a mount)."""
    found = []
    for index, (model, step) in enumerate(zip(models, steps)):
        top, was_top = model["table"]["discard_top"], models[index - 1]["table"]["discard_top"] if index else None
        if not index or model["stage"]["kind"] == "discard":
            continue
        before = seats(models[index - 1])
        for seat in model["seats"]:
            was, now = before[seat["id"]], {one["id"] for one in seat["equips"]}
            own = [line for line in model["log"] if line["kind"] == "skill" and (line["text"] or "").startswith(was["hero"]["name"])]
            if not (was["alive"] and seat["alive"]) or now - {one["id"] for one in was["equips"]} or own:
                continue
            if model["stage"]["kind"] == "equip" and model["stage"]["actor"] == seat["id"]:
                continue
            found += [(step["stop"], seat["id"], card) for card in was["equips"] if card["id"] not in now
                      and top["id"] == card["id"] and was_top["id"] != card["id"]]
    return found


def recoveries(models: list[dict], steps: list[dict]) -> list[tuple[int, str, int, str | None]]:
    """Every stop at which a seat that lives on as the same character gained vigour: ``(stop, seat, how much, the kind of the
    use that was open -- a 桃's, or none)``."""
    found = []
    for index, (model, step) in enumerate(zip(models, steps)):
        if not index:
            continue
        before = seats(models[index - 1])
        for seat in model["seats"]:
            was = before[seat["id"]]
            if seat["hp"] > was["hp"] and was["alive"] and seat["alive"] and seat["hero"]["id"] == was["hero"]["id"]:
                found.append((step["stop"], seat["id"], seat["hp"] - was["hp"], (step["wasOpen"] or {}).get("kind")))
    return found


def another(models: list[dict], stop: int) -> bool:
    """Whether the stop ``stop`` brings another cue than the stop before (a pause that shows nothing in particular holds the
    last cue: it tells nothing anew) -- read off the stage, cards and all."""
    return stop == 0 or any(models[stop]["stage"][key] != models[stop - 1]["stage"][key] for key in ("kind", "actor", "targets", "text", "cards"))


def crosses(amount: int) -> int:
    """The spec's 3.5: ``clamp(3 + delta, 4, 8)``."""
    return max(4, min(8, 3 + amount))


class Games:
    """The games of the frozen computer and their steps, made once for a class."""

    @classmethod
    def setUpClass(cls):
        if _node() is None:
            raise unittest.SkipTest("node is not on the PATH")
        cls.duel, cls.five, cls.long = reel(DUEL), reel(FIVE), reel(LONG_DUEL)
        cls.steps = _bridge([cls.duel, cls.five, cls.long], again=True)["steps"]
        cls.duel_steps, cls.five_steps, cls.long_steps = cls.steps[:163], cls.steps[163:305], cls.steps[305:]

    def all(self):
        return (self.duel, self.duel_steps), (self.five, self.five_steps), (self.long, self.long_steps)


# ---- 3.1: the landing (A01, A02) ---------------------------------------------------------------------------------------


class LandingTests(Games, unittest.TestCase):

    def test_a_card_a_dismantle_took_off_a_seat_flies_to_the_pile_and_breaks_once_where_it_lands(self):
        """(A01: a public equipment, a hidden hand)  The cue ``effect`` of a 过河拆桥 shows the card beside the trick; the
        pile has it on top now, and had another card there before.  So: its copy is asked to fly from the stage to the
        pile (220 ms, after 240), ONE burst is asked for -- on no seat: where the pile's card is --, carrying its one
        sound, and nothing is heard before it lands."""
        found = []
        for models, steps in self.all():
            for stop, target, where, card in landed(models, steps):
                step, model = steps[stop], models[stop]
                with self.subTest(stop=stop, game=len(models)):
                    self.assertEqual(model["table"]["discard_top"]["id"], card["id"])                        # the proof the show rests on
                    self.assertNotEqual(models[stop - 1]["table"]["discard_top"]["id"], card["id"])
                    self.assertEqual(step["asked"], ["effect shatter !shatter"])
                    self.assertEqual(step["flown"], [{"card": card["id"], "seat": target, "box": False, "ms": 220, "delay": 240}])
                    self.assertEqual((step["heard"], step["again"]), ([], []))
                found.append((len(models), where, target))
        # the duel: 甘宁's 奇袭 stands six black cards for a 过河拆桥, each taking a card of 华佗's hidden hand; the game of
        # five: 诸葛亮连弩 off 沙漠蜻蜓 and a 酒 out of 耿鬼's hidden hand; the long duel: thirteen, two of them out of my hand
        self.assertEqual(Counter(found), Counter({(163, "hand", "AI1"): 6, (142, "hand", "AI1"): 1, (142, "equipment", "AI3"): 1,
                                                  (1286, "hand", "AI1"): 11, (1286, "hand", "P1"): 2}))
    def test_nothing_breaks_on_a_seat_and_no_other_card_breaks(self):
        """(A01, A02: 立绘碎裂, 新堆顶误碎, 重复音)  In three whole games no burst is ever asked for on a seat's card.  A
        burst is asked for exactly where the models say a card was taken off a seat and is the pile's new top -- at the cue
        of a 过河拆桥 (eight of them), and where an equipment of a seat that lives on left for the pile by another's doing
        (twice in the long game: 吕布's 麒麟弓) -- and nowhere else; its sound is never asked for by itself (it is the
        landing's own, carried by the burst); nothing else is asked to fly to the pile; a stop drawn again asks nothing anew."""
        counts = {}
        for models, steps in self.all():
            expected = {(stop, target, card["id"]) for stop, target, _, card in landed(models, steps)}
            for stop, seat, card in unmade(models, steps):
                self.assertEqual((steps[stop]["asked"][-1:], steps[stop]["flown"]), (["effect shatter !shatter"], [{"card": card["id"], "seat": seat, "box": False, "ms": 220, "delay": 240}]))
                expected.add((stop, seat, card["id"]))
            counts[len(models)] = len(expected)
            for step in steps:
                with self.subTest(stop=step["stop"], game=len(models)):
                    self.assertFalse([name for name in step["asked"] if name.startswith("effect shatter @")], step["asked"])
                    self.assertEqual(any("shatter" in name for name in step["asked"]), any(stop == step["stop"] for stop, _, _ in expected))
                    self.assertEqual(bool(step["flown"]), any(stop == step["stop"] for stop, _, _ in expected))
                    self.assertNotIn("shatter", step["heard"])
                    self.assertEqual(step["again"], [])
        self.assertEqual(counts, {163: 6, 142: 2, 1286: 15})
    def test_where_the_pile_does_not_say_so_nothing_breaks(self):
        """(A02: the card lies under another; the top did not move; the same stop drawn again; 极速 and reduced motion; a theme
        without the kit)  The 过河拆桥 of the game of five that takes 诸葛亮连弩 off 沙漠蜻蜓 (its cue ``play`` at 103, its
        cue ``effect`` at 104) as it is is the control; every other case is the model of one of the two stops, changed."""
        models = self.five[103:105]                                  # its cue ``play`` and its cue ``effect``
        self.assertEqual([(model["stage"]["kind"], model["stage"]["cards"][0]["kind"]) for model in models], [("play", "dismantle"), ("effect", "dismantle")])
        card, top_before = models[1]["table"]["discard_top"], models[0]["table"]["discard_top"]
        before = self.five[102]                                     # what the show reads the cue ``play`` against
        self.assertEqual(card["kind"], "crossbow")

        def play(last, first=None, **options):
            return _bridge([[before, first or copy.deepcopy(models[0]), last]], again=True, **options)["steps"][-1]

        control = play(copy.deepcopy(models[1]))
        self.assertEqual((control["asked"], control["flown"], control["again"]),
                         (["effect shatter !shatter"], [{"card": card["id"], "seat": "AI3", "box": False, "ms": 220, "delay": 240}], []))
        under = copy.deepcopy(models[1])                      # two cards were thrown on the pile at once: another lies over it
        under["table"]["discard_top"], under["table"]["discard_count"] = copy.deepcopy(top_before), models[1]["table"]["discard_count"] + 1
        unmoved = copy.deepcopy(models[0])                     # the page comes back to a pile whose top was already this card
        unmoved["table"]["discard_top"] = copy.deepcopy(card)
        cases = {"under another": play(under), "the top unmoved": play(copy.deepcopy(models[1]), unmoved),
                 "极速": play(copy.deepcopy(models[1]), settings=[["mode", "fast"]]), "nothing may move": play(copy.deepcopy(models[1]), moves=False),
                 "no kit": play(copy.deepcopy(models[1]), bare=True)}
        for name, step in cases.items():
            with self.subTest(case=name):
                self.assertEqual((step["asked"], step["flown"], step["again"]), ([], [], []), name)
        self.assertEqual(cases["极速"]["heard"], ["shatter"])            # nothing moves there: the card is heard as it lands, once
        self.assertEqual(cases["nothing may move"]["heard"], ["shatter"])
        self.assertEqual((cases["under another"]["heard"], cases["the top unmoved"]["heard"], cases["no kit"]["heard"]), ([], [], []))
    def test_a_stolen_card_and_a_seat_s_own_discard_break_nowhere(self):
        """(A02: 获得 / 自弃)  A 顺手牵羊's card goes to the one who takes it: it is drawn across (``pull``) and never
        breaks, though it leave the seat by another's doing; and nothing a seat throws away itself breaks, wherever the pile
        has it: no burst at any cue ``discard`` of three games, nor at any stop where the only open use is a 顺手牵羊."""
        window = _bridge([self.long[586:592]])["steps"]
        stolen = next(step for step in window if step["kind"] == "effect")
        self.assertEqual(stolen["wasOpen"]["kind"], "steal")
        self.assertEqual((stolen["asked"], stolen["flown"]), (["effect pull"], []))
        for models, steps in self.all():
            for index, (model, step) in enumerate(zip(models, steps)):
                thrown = model["stage"]["kind"] == "discard"
                if thrown or (step["wasOpen"] or {}).get("kind") == "steal":
                    with self.subTest(stop=step["stop"], game=len(models)):
                        self.assertFalse([name for name in step["asked"] if "shatter" in name], step["asked"])
                        self.assertEqual(step["flown"], [])

    def test_an_equipment_a_skill_of_another_seat_made_go_breaks_where_the_pile_says_it_lies(self):
        """(``Show.broken``: a card that left a seat's equipment for nowhere on the table by another's doing)  Its copy
        leaves the box its chip had (the page keeps it: ``slotOf``) and breaks once where the pile has it; where the pile's
        top is another card, or the card went into the equipment of another seat, nothing breaks.  No game of the frozen
        computer has two (``test_nothing_breaks_on_a_seat_and_no_other_card_breaks``: 麒麟弓's), neither with the page's
        box of the chip at hand -- the bridge has no places --; so the model of the stop 42 of the game of five is changed
        by hand for that: an equipment has left a seat that lives."""
        first, pause = self.five[41], self.five[42]                   # the cue ``draw`` the stop 42 brings is nothing's show
        self.assertTrue(another(self.five, 42))
        self.assertEqual((first["stage"]["kind"], pause["stage"]["kind"]), ("damage", "draw"))
        holder = next(one for one in pause["seats"] if one["alive"] and one["equips"])
        gone = holder["equips"][0]

        def play(change):
            model = copy.deepcopy(pause)
            change(model)
            return _bridge([[copy.deepcopy(first), model]], again=True, slots=[gone["id"]])["steps"][-1]

        def leaves(model):
            seat = next(one for one in model["seats"] if one["id"] == holder["id"])
            seat["equips"] = [one for one in seat["equips"] if one["id"] != gone["id"]]

        def to_pile(model, top=None):
            leaves(model)
            model["table"]["discard_top"] = copy.deepcopy(top or gone)
            model["table"]["discard_count"] += 1

        def to_another(model):
            leaves(model)
            seat = next(one for one in model["seats"] if one["id"] != holder["id"] and one["alive"])
            seat["equips"] = seat["equips"] + [copy.deepcopy(gone)]

        def kept(model):
            leaves(model)                                      # it left, and the pile says nothing of it
            model["table"]["discard_count"] += 0

        control = play(to_pile)
        self.assertEqual(control["asked"], ["effect shatter !shatter"])
        self.assertEqual(control["flown"], [{"card": gone["id"], "seat": holder["id"], "box": True, "ms": 220, "delay": 240}])
        self.assertEqual((control["again"], control["heard"]), ([], []))
        other = copy.deepcopy(first["table"]["discard_top"])
        self.assertNotEqual(other["id"], gone["id"])
        for name, step, heard in (("another card on top", play(lambda model: to_pile(model, other)), []),
                                  ("gone to another seat", play(to_another), ["equip"]),          # it is another seat's now: heard as put on
                                  ("the pile says nothing", play(kept), [])):
            with self.subTest(case=name):
                self.assertEqual((step["asked"], step["flown"], step["heard"]), ([], [], heard), name)

# ---- 3.3: the dodge (C01) ---------------------------------------------------------------------------------------------


class DodgeTests(Games, unittest.TestCase):

    def test_a_dodge_is_the_picture_alone_and_no_job(self):
        """(C01: 杀闪)  At every 闪 that answers a card one gets out of the way of: no job stands over the seat -- the seat's
        card is asked to dodge and the picture's step aside is asked of the source's way --, the sound is heard, and no
        number.  (A fireball that passes over the seat that got out of its way is the first round's own, and on no seat; the
        word of the second 闪 in a turn is the first round's too.)  A pause that holds the cue asks nothing anew."""
        seen = []
        for models, steps in self.all():
            for index, step in enumerate(steps):
                open_ = step["wasOpen"]
                if (step["kind"] != "response" or step["card"] != "shan" or not open_ or step["actor"] not in open_["targets"]
                        or not another(models, index)):
                    continue
                actor = step["actor"]
                with self.subTest(stop=step["stop"], game=len(models)):
                    self.assertIn(open_["kind"], ("sha", "sha_fire", "sha_thunder", "arrows"))
                    self.assertIn("dodge", step["heard"])
                    self.assertFalse([name for name in step["asked"] if "dodge" in name], step["asked"])
                    self.assertEqual([name for name in step["asked"] if "fire" in name], ["effect fire"] if open_["kind"] == "sha_fire" else [])
                    self.assertLessEqual([name for name in step["asked"] if name.startswith("word ")], [f"word 连续闪避 @{actor}"])
                    self.assertIn(f"dodging @{actor}", step["moved"])
                    self.assertEqual(step["ghosted"], [f"afterimage {actor} of {open_['source']}"])
                    self.assertEqual(step["open"]["told"][actor], "dodged")
                    for pause in steps[index + 1:]:                # the pauses that hold this cue: nothing more
                        if another(models, pause["stop"]):
                            break
                        self.assertEqual(([name for name in pause["asked"] if name.endswith("@" + actor)], pause["ghosted"]), ([], []))
                seen.append(len(models))
        self.assertEqual(Counter(seen), Counter({163: 3, 142: 3, 1286: 33}))
    def test_two_dodges_in_a_row_are_two_copies_apart_and_one_at_a_time(self):
        """(C01: 连续闪避)  Two 闪 of one seat in one turn, one after the other (the stops 68 and 69 of the long duel): each
        is asked for by its own cue, and at the second the word of the run stands; the picture of the seat has one copy at
        a time (``pieces``: ``twice``)."""
        first, second = self.long_steps[68], self.long_steps[69]
        self.assertEqual((first["kind"], first["card"], second["kind"], second["card"]), ("response", "shan", "response", "shan"))
        self.assertEqual((first["ghosted"], second["ghosted"]), (["afterimage AI1 of P1"], ["afterimage AI1 of P1"]))
        self.assertEqual([name for step in (first, second) for name in step["asked"]], ["word 连续闪避 @AI1"])

    def test_the_copy_s_timeline_and_its_way(self):
        """(C01; the spec's 3.3, its table)  A picture 100 x 80 whose copy steps 20 px aside: at 0 it stands whole with its
        afterimage at 0.34; at 95 it is as far as it goes, half-seen, the afterimage 0.18 and two lines of speed; at 220
        it is 40 % of the way back at 0.80 and the afterimage is gone; at 360 nothing is left.  The shake of a 决斗's answer
        stays within 3 px for its 180 ms.  Which way: across the way from the source, towards the room -- down where the
        field is open below, up where its foot is close, a 24th of a picture 40 wide (9.6 px), as far as the room goes where
        there is little; where nothing may move no copy is made.  The crosses: ``clamp(3 + delta, 4, 8)``, 80 ms apart at
        most, each 230 ms, the last over by 650 ms, in the two greens, of a side by the picture's height (8 to 19 px); the
        same seed at the same places.  A job's sound is heard once, as its first frame is drawn."""
        pieces = _run({"pieces": {"model": self.duel[87]}})["pieces"]
        self.assertEqual(pieces["count"], [4, 5, 6, 7, 8, 8, 8, 4])
        self.assertIsNone(pieces["noKit"])
        six, eight = pieces["six"], pieces["eight"]
        self.assertEqual([one[:2] for one in six[:7]], [[0, 1], [100, 2], [229.9, 3], [230.1, 2], [450, 3], [629.9, 1], [630.1, 0]])
        self.assertEqual(six[7], [False, 1])                       # a job was given, and one cross stands as it begins
        self.assertEqual([one[2] for one in six[:6]], [["#0d7233", "#87ffab"]] * 6)                # a rim of dark green under the green
        self.assertEqual(six[6][2], [])                                                           # and nothing at all once they are over
        for one in six[:6] + eight[:2]:                                                             # its long bar: a 16th of 80 px (12.8), breathing by a 19th
            self.assertTrue(10 <= one[3][1] <= 16, one)
            self.assertTrue(2.5 <= one[3][0] <= 4.2, one)                                           # its short one: a quarter of it, with the rim
        self.assertEqual([one[:2] for one in eight[:3]], [[450, 4], [649.9, 1], [650.1, 0]])         # all of them over by 650 ms
        self.assertEqual((six[7], eight[3]), ([False, 1], [False, 1]))
        self.assertTrue(9 <= pieces["small"] <= 9.7 and 22 <= pieces["tall"] <= 22.6, (pieces["small"], pieces["tall"]))   # a side of 8 px at least, and of 19 at most
        self.assertEqual(pieces["places"], [True, 1])                     # and one cross standing as they begin
        self.assertEqual(pieces["sound"], [[], [], ["fire"], ["fire"]])
        self.assertEqual(pieces["wordAt"], [[136, 599], [50, 60]])          # a number rises where it is told to, else over the middle
        self.assertEqual(pieces["edge"], [[502, 24], [398, 24], [488, 24]])  # beside the top right corner; the left one where the table ends
        # there (a plate of a tall phone's side column); inside where neither side has room
        # a number anchored at the top corner of a plate that stands at the table's edge (the top row of a phone) is written
        # 18 px in size, its middle half its size and 2 px under the top of the field, and rises not: nothing is left to rise over
        self.assertEqual(pieces["raised"], [[[200, 11]], 18, [[200, 11]]])
        self.assertEqual(pieces["dodge"], [
            [0, [[100, 50, 0.34]], [[100, 50, 1]], 0],
            [95, [[100, 50, 0.18]], [[120, 50, 0.5]], 2],
            [157.5, [[100, 50, 0.09]], [[114, 50, 0.65]], 2],       # the afterimage goes out evenly from 0.18 to nothing by 220
            [220, [], [[108, 50, 0.8]], 0],
            [359, [], [[100.06, 50, 0.9986]], 0],
            [360, [], [], 0]])
        # 3 px under where it stood at the first frame, going out in a spiral that loses its reach, home and whole by 180
        self.assertEqual(pieces["quiver"], [[0, [], [[100, 53, 1]], 0], [179, [], [[100, 50, 1]], 0], [180, [], [], 0]])
        self.assertLessEqual(pieces["shake"], 3)
        self.assertEqual([one[0] for one in pieces["side"]], [["dodging", 0, 24], ["dodging", 0, -24], ["dodging", 0, 9.6],
                                                             ["dodging", 0, 12], ["dodging", 16.97, 16.97], ["dodging", 0, 0]])
        self.assertEqual([one[1] for one in pieces["side"]], [[0, 24], [0, -24], [0, 9.6], [0, 12], [16.97, 16.97], None])
        self.assertEqual(pieces["calm"], [["dodging", 0, 0], None])
        self.assertEqual((pieces["standing"], pieces["ended"], pieces["twice"]), ([1, True], [0, False, False], [1, 1, "ghost:AI1", 100]))


# ---- 3.5: the recovery (E01) ------------------------------------------------------------------------------------------


class RecoveryTests(Games, unittest.TestCase):

    def test_vigour_that_came_back_is_crosses_and_one_number_heard_once(self):
        """(E01: 桃, 技能)  At every stop at which a seat that lives on as the same character gains vigour: the crosses --
        ``clamp(3 + delta, 4, 8)`` of them -- over its picture, ONE number that says exactly how much, and no ring and no
        motion of its card anywhere in the game.  The sound of a recovery is heard once for each: with the card's own cue
        where a 桃 is open (nothing at the stop itself), at the stop where a skill or the rules brought it back."""
        found, heard = [], 0
        for models, steps in self.all():
            events = recoveries(models, steps)
            for stop, seat, amount, open_kind in events:
                step = steps[stop]
                with self.subTest(stop=stop, game=len(models)):
                    self.assertEqual([name for name in step["asked"] if f"@{seat}" in name and (name.startswith("crosses") or name.startswith("word +"))],
                                     [f"crosses {crosses(amount)} @{seat}", f"word +{amount} @{seat}"])
                    self.assertEqual(step["heard"].count("heal"), 0 if open_kind == "tao" else 1)
                found.append((len(models), open_kind))
            heard += sum(step["heard"].count("heal") for step in steps)
            for step in steps:
                with self.subTest(stop=step["stop"], game=len(models)):
                    self.assertFalse([name for name in step["asked"] if "heal" in name], step["asked"])
                    self.assertNotIn("recovering", step["moved"])
        self.assertEqual(Counter(found), Counter({(163, "tao"): 1, (142, "tao"): 2, (1286, "tao"): 17, (1286, None): 19}))
        self.assertEqual(heard, sum(count for (_, kind), count in Counter(found).items()))

    def test_how_much_came_back_says_how_many_crosses_and_the_number(self):
        """(E01: 实回 1 / 3 / 5, 溢出)  The 桃 火焰鸡 uses on itself at the stop 44 of the game of five (it has 1 of 4): the
        model of the stop after is changed by hand to give back 3, 5 and more than it lacked -- as many as it lacked, never
        more: the most holds it."""
        played = copy.deepcopy(self.five[44])
        self.assertEqual(next(one for one in played["seats"] if one["id"] == "P1")["hp"], 1)
        for offered, most, shown in ((1, 4, (4, "+1")), (3, 4, (6, "+3")), (5, 4, (6, "+3")), (9, 4, (6, "+3")), (5, 6, (8, "+5")), (9, 6, (8, "+5"))):
            last = copy.deepcopy(self.five[45])
            seat = next(one for one in last["seats"] if one["id"] == "P1")
            seat["max_hp"], seat["hp"] = most, min(most, 1 + offered)             # a most of 6 for the last two: room for five
            gained = seat["hp"] - 1                                   # what really came back (the most holds it)
            step = _bridge([self.five[42:44] + [played, last]], again=True)["steps"][-1]
            with self.subTest(offered=offered):
                self.assertEqual(step["asked"], [f"crosses {crosses(gained)} @P1", f"word +{gained} @P1"])
                self.assertEqual((step["heard"], step["moved"], step["again"]), ([], [], []))
                self.assertEqual((crosses(gained), f"+{gained}"), shown, offered)
    def test_where_nothing_came_back_nothing_is_shown_and_a_net_loss_is_a_number_alone(self):
        """(E01: 满血 +0, 同停净差)  The cue of the 桃 came and the vigour did not move: nothing -- no crosses, no number, no
        second sound.  A stop in which more was lost than came back shows the difference alone, as a loss: the number, and
        no crosses (what came and went inside one stop cannot be told apart)."""
        played = copy.deepcopy(self.five[44])
        for hp, asked, moved in ((1, [], []), (0, [f"word {MINUS}1 @P1"], ["stung @P1"])):
            last = copy.deepcopy(self.five[45])
            next(one for one in last["seats"] if one["id"] == "P1")["hp"] = hp
            step = _bridge([self.five[42:44] + [played, last]])["steps"][-1]
            with self.subTest(hp=hp):
                self.assertEqual((step["asked"], step["heard"], step["moved"]), (asked, [], moved))    # a loss lights the card (the first round's)
    def test_a_seat_that_stands_again_or_is_another_hero_is_no_recovery(self):
        """(E01: 复活误判; the spec's 2.2)  A seat that was down and stands again is said so and shows no crosses and no
        number; one whose hero is another comes in light, the same.  A seat at its end that is saved back is a recovery,
        with the word 绝处逢生; one whose most grew as it gained is one too (a most that moved can only have taken)."""
        def play(first_change, last_change):
            first, last = copy.deepcopy(self.five[44]), copy.deepcopy(self.five[45])
            first_change(next(one for one in first["seats"] if one["id"] == "P1"))
            last_change(next(one for one in last["seats"] if one["id"] == "P1"))
            return _bridge([self.five[42:44] + [first, last]])["steps"][-1]

        down = play(lambda one: one.update(alive=False, hp=0), lambda one: one.update(alive=True, hp=1))
        self.assertEqual((down["asked"], down["banners"], down["heard"]), ([], ["local 绝处逢生"], []))
        other = play(lambda one: None, lambda one: one["hero"].update(id="latias"))
        self.assertEqual([name for name in other["asked"] if "crosses" in name or "+1" in name], [])
        self.assertIn("effect awaken @P1", other["asked"])
        saved = play(lambda one: one.update(hp=0), lambda one: None)
        self.assertEqual((saved["asked"], saved["banners"]), ([f"crosses {crosses(2)} @P1", "word +2 @P1"], ["local 绝处逢生"]))
        grown = play(lambda one: None, lambda one: one.update(max_hp=one["max_hp"] + 1))
        self.assertEqual(grown["asked"], [f"crosses {crosses(1)} @P1", "word +1 @P1"])
    def test_what_brought_it_back_changes_nothing_and_where_nothing_may_move_the_number_stays(self):
        """(E01: 青草, 铃声; 减少动态)  A recovery by the grassy terrain over the table and 治愈铃声 over the seat (the model
        of the two stops changed by hand to carry both, before and after, so that neither is news): the same crosses and
        the same number.  Where nothing may move the crosses are not asked for and the exact number stands; a theme without
        the kit shows the number alone."""
        field, bell = [{"id": "terrain", "kind": "grassy_terrain"}], [{"slot": "aura", "kind": "heal_bell"}]

        def play(change, **options):
            first, last = copy.deepcopy(self.five[44]), copy.deepcopy(self.five[45])
            change(first, last)
            return _bridge([self.five[42:44] + [first, last]], **options)["steps"][-1]

        def standing(first, last):
            for model in (first, last):
                model["table"]["field"] = copy.deepcopy(field)
                next(one for one in model["seats"] if one["id"] == "P1")["environment"] = copy.deepcopy(bell)

        both = play(standing)
        self.assertEqual((both["asked"], both["heard"]), ([f"crosses {crosses(1)} @P1", "word +1 @P1"], []))
        calm = play(lambda first, last: None, moves=False)
        self.assertEqual((calm["asked"], calm["heard"]), (["word +1 @P1"], []))
        bare = play(lambda first, last: None, bare=True)
        self.assertEqual((bare["asked"], bare["heard"]), (["word +1 @P1"], []))

# ---- 3.4: the duel (D01) ----------------------------------------------------------------------------------------------


class DuelTests(Games, unittest.TestCase):

    def windows(self, models: list[dict], steps: list[dict]) -> list[list[int]]:
        """Every 决斗 of a game: the stops from its cue ``play`` to the cue ``result`` that closes it, or to the end of the
        game where none comes (a game that is lost at the blow)."""
        found, opened = [], None
        for step in steps:
            if step["kind"] == "play" and step["card"] == "duel" and another(models, step["stop"]):
                opened = step["stop"]
            elif opened is not None and step["kind"] == "result" and another(models, step["stop"]):
                found.append(list(range(opened, step["stop"] + 1)))
                opened = None
        if opened is not None:
            found.append(list(range(opened, len(steps))))
        return found
    def test_a_duel_s_blow_is_one_star_on_the_seat_that_took_it_and_an_answer_no_burst(self):
        """(D01: 至少三次响应后一次伤害)  In every 决斗 of three games: a 杀 played in answer asks for nothing on the
        canvas -- no star between the two --, and the picture of the one who played it is asked to shake; the blow is ONE
        golden star on the card of the seat that took it and one number, the general burst not added; nothing dodges in a
        决斗.  Ten 决斗, ten blows, six answers (the stops 1102 to 1111 of the long duel: answered four times -- twice by
        a 桃 a skill stands for a 杀 --, then the blow)."""
        answers, blows, lengths = [], [], []
        for models, steps in self.all():
            for window in self.windows(models, steps):
                lengths.append((len(models), len(window)))
                for at in window:
                    step = steps[at]
                    if not another(models, at):
                        with self.subTest(stop=at, game=len(models)):
                            self.assertEqual(step["ghosted"], [])                 # a pause that holds the cue shakes nothing anew
                        continue
                    with self.subTest(stop=at, game=len(models)):
                        self.assertFalse([name for name in step["asked"] if "duel" in name and "@" not in name], step["asked"])   # no midpoint star
                        self.assertFalse([name for name in step["ghosted"] if name.startswith("afterimage")], step["ghosted"])
                        if step["kind"] == "response" and "打出【杀】" in (step["text"] or ""):       # by the rules' own words: a card may stand for a 杀
                            answers.append(at)
                            self.assertEqual(step["ghosted"], [f"quiver {step['actor']}"])
                            self.assertEqual([name for name in step["asked"] if "impact" in name or name.startswith("word " + MINUS)], [])
                        if step["kind"] == "damage":
                            blows.append(at)
                            for target in step["targets"]:
                                self.assertEqual([name for name in step["asked"] if name.startswith("effect ") and name.endswith("@" + target)], [f"effect duel @{target}"])
                                self.assertEqual([name for name in step["asked"] if name.startswith("word " + MINUS) and name.endswith("@" + target)], [f"word {MINUS}1 @{target}"])
                            self.assertEqual([name for name in step["asked"] if name.startswith("effect ") and "duel" not in name], [])
        self.assertEqual((lengths, answers, blows),
                         ([(163, 3), (142, 3), (142, 3)] + [(1286, one) for one in (5, 3, 3, 3, 4, 3, 11)], [24, 748, 1105, 1106, 1107, 1110],
                          [161, 30, 64, 25, 265, 323, 615, 749, 936, 1111]))
    def test_the_duel_being_resolved_is_kept_while_it_is_resolved_and_let_go(self):
        """(D01: 退出干净, 取消后残留)  One 决斗 is held exactly while its use is open -- from its cue ``play`` until the cue
        ``result`` closes it --, and none before, after, at the end of each game, or in the long stretches of a game without
        one; a 决斗 that a 无懈可击 takes back mid-way is let go with its use and no star of it is played afterwards."""
        for models, steps in self.all():
            played = sum(1 for step in steps if step["kind"] == "play" and step["card"] == "duel" and another(models, step["stop"]))
            with self.subTest(game=len(models)):
                self.assertEqual([step["duels"] for step in steps],
                                 [1 if (step["open"] or {}).get("kind") == "duel" and not step["over"] else 0 for step in steps])
                self.assertEqual((played, steps[-1]["duels"]), ({163: 1, 142: 2, 1286: 7}[len(models)], 0))
        self.assertEqual(_bridge([self.long])["duels"], 0)
        # the long duel cut short: after 吕布's first 杀 (the stop 1105) a 无懈可击 takes the 决斗 back, and its use is over
        window = copy.deepcopy(self.long[1101:1106])
        negated = next(step for step in self.long_steps if step["kind"] == "negate" and another(self.long, step["stop"]))
        over = next(step for step in self.long_steps if step["kind"] == "result" and another(self.long, step["stop"]))
        self.assertNotIn("恢复", negated["text"] or "")
        for model, cue in ((window[3], negated), (window[4], over)):       # the pauses of the play cue give way to the two cues
            model["stage"] = copy.deepcopy(self.long[cue["stop"]]["stage"])
        steps = _bridge([window])["steps"]                                 # 1101: the stop before, that the play cue be read
        self.assertEqual([step["duels"] for step in steps], [0, 1, 1, 1, 0])
        self.assertEqual((steps[3]["kind"], [name for step in steps for name in step["asked"] if "duel" in name]), ("negate", []))