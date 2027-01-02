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
  stands again or is another hero;
- the iron chain (3.2; B01, B02): a seat the model chains now is locked once, a seat it lets go is broken once, several
  90 ms apart in the order the rules wrote their names, a seat that is down never; two chain strips stand over each
  chained picture and no line joins two seats; a blow the rules say is carried lands as a hop off the picture of the one
  before -- the one struck first, or the carried victim before that; one that is down lends its last place --, then ONE
  elemental hit and the number: never a second fireball from the one who dealt the first blow; a chain of one seat only
  breaks; a plain 杀 carries nothing;
- the field (the spec's 4; F01): a weather tints the cloth -- source-over, the spec's colour at its strength -- and what
  stands of it is laid once (the band of clouds, the frost, the wall of sand; a terrain its tiles, its glow); what moves
  is the far particles behind the cards, the rays, the sigil, the fog, and the near particles in the AIR over the table, all
  under one budget a frame (220 and 80 on a desk, 70 and 16 on a phone; a terrain's near places first, 10 and 2 at most;
  ``budget``: largest remainder); the air is drawn into a sheet, the places that carry words, a number or a key -- and
  every seat's card whole -- are taken out of THE SHEET, and it is copied before what stands and what is played; where
  nothing may move only what stands; the dynamic field off: nothing; ``Show.field2`` false, or a theme without the second
  pack: the first round's field as it was;
- the seat slots (the spec's 5; F02, F03): a seat's hazard and its aura are tracked instance by instance -- ``(seat, slot,
  visible instance)``, the instance known by its name, its card and who set it --; what stands over the seat is the second
  pack's own picture where the pack lays it, in over 300 ms and out over 300 ms by the clock that really passes, the frame by
  the instance's own age; a toll is shown where the rules say so in as many words AND the loss is confirmed (the hazard's
  strike over the picture, the sandstorm's cloud of dust), a loss of vigour is the number alone -- never a blow's burst --,
  白雾 and 神秘守护 shine for 150 ms where they acted; a picture under 48 px at 0.6; no picture: a shape; ``Show.seats2``
  false or a theme without the second pack: the first round's way.  The models of the counterexample of the spec are made by
  hand, their words the rules's own (``seat_case``);
- the duel's hot-blood state (the spec's 3.4; D01): while a 决斗 is resolved -- from its cue ``play`` until the cue ``result``
  closes it --, flames stand along the top edge of both cards, the frames breathe warm, every other seat's picture is dimmed
  to 0.78 and the table's edge warms; the duel is heard once as it begins (``duel_ignite``); where nothing may move all stands
  still; no flame of the pack: sparks; ``Show.duel2`` false or a theme without the second pack: nothing of it.
- a game's first model on a page (the spec's G01: 重连, looking on): the weather and the terrain that stand already are laid as
  they stand and nothing is played for them; the model after, with the same field, changes nothing; a cue the first model carries
  is not shown; off the table; another game; the first round's field; 极速 and the rest;
- the second round's loops (the spec's 6.1; F01, G01): under the table the weather's own sound and the terrain's, one voice each at
  most (``FxSounds``), over a fake WebAudio: none before the page is let out and nothing held over; the same virtual weather does
  not begin again; let out by the browser and let in again; muted, the dynamic environment off, off the table: they end, and come
  back; 极速 and reduced motion leave them; a sound that cannot be read or that the pack lacks: nothing for it; the show says the
  field of its models to the engine, a game's first model on the page among them.
- the three ways back to the first round are the page's switches where the theme has the second pack (the spec's 1: 保留旧开关，
  可分模块回退): the field, the hazards and auras of the seats, the duel's hot-blood state -- kept under the page's own keys, on
  where nothing was kept; the field's switch takes the loops with it; the show has its gate shut for a module that is back.
- the ladder a slow page takes the second round's field down (the spec's 4.2: 低配依次关闭虚化与尘团、降低前景密度、降低远景密度、静态化循环):
  ``state.step`` 0 to 4 -- a window of ninety frames that came late, or whose show cost more than 8 ms (``FX_FRAME_BUDGET``), takes the page one
  step down before the first round's own ``quality`` gives way; windows that came on time and cost little take it up, more of them after every
  fall; a page short of power from the start begins at 1 --; the cap on the pixels a canvas is drawn on (``FX_CANVAS_MOST``); the caches of
  pictures (what is in use is the floor; on a page short of power the oldest picture that nothing uses is let go of: twelve on the canvas over the
  table, four in the field); the weather's pictures and those of what stands asked for before the kit's common atlases on a page's first model; the
  frame a late picture asks for; what ``data-show`` says of it; and the chains of oval links where the pack's strip cannot be had (the spec's 6.1).
- the ladder a slow page takes the second round's field down (the spec's 4.2: 低配依次关闭虚化与尘团、降低前景密度、降低远景密度、静态化循环 --
  ``state.step`` 0 to 4 -- a window of frames that came late (ninety of them, or -- where the second round's field is drawn -- 1500 ms and
  twelve at least), or whose show cost more than 8 ms (``FX_FRAME_BUDGET``), takes the page one step down before the first round's own
  ``quality`` gives way; windows that came on time and cost little take it up, as many more of them after every failed climb; the last step
  draws nothing, so the page waits there and tries the step above (``Show.rest``), never off the table or hidden; a page short of power from
  the start begins at 1; the cap on the pixels a canvas is drawn on (``FX_CANVAS_MOST``); the caches of pictures (what is in use is the floor;
  on a page short of power the oldest picture that nothing uses is let go of: twelve on the canvas over the table, four in the field); the
  weather's pictures and those of what stands asked for before the kit's common atlases on a page's first model; the frame a late picture asks
  for; what ``data-show`` says of it; and the chains of oval links where the pack's strip cannot be had (the spec's 6.1).

The games are the frozen computer's (``tests/frozen_ai.py``): the bridge of the first round's driver, with a page that
keeps what the page is asked to fly.  The arithmetic and the timeline of a copy -- what needs places -- is run in node on
a canvas that says yes to everything and records what it is asked.  What the elements show is looked at in a headless
browser, not tested.  node has to be on the PATH; without it every test but the kit's is skipped.
"""
from __future__ import annotations

import copy
import json
import re
import subprocess
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from pokeshark import pacing, presenter
from pokeshark.data.cards import ALL_CARD_DEFINITIONS
from pokeshark.presenter import Theme, codex_view, setup_form
from pokeshark.scripted import ScriptedPlayer
from pokeshark.table import Table, TableSetup

from tests import frozen_ai
from tests.test_shark_show import DUEL, FIVE, LONG_DUEL, MINUS, SCRIPT, _node, reel, seats

DRIVER = r"""
// the bridge of the second round: the first round's (above) with a page that keeps what it is asked to fly to the pile
// (``flyToPile``), that says where the chip of an equipment stood when the test names its card (``slots``), and with the
// two shows that are no job recorded as they are asked for: the dodge of a picture (``afterimage``) and the shake of a
// 决斗's answer (``quiver``)
function bridge2(test) {
    var kept = {}, sent = [], heard = [], client = clientOf(kept, sent);
    var flown = [], ghosted = [], moved = [], banners = [];
    var page = {client: client, nodes: {}, plateOf: function () { return null; }, moves: function () { return test.moves !== false; },
                flows: function () { return false; }};
    page.flyToPile = function (card, seat, from, ms, delay) {
        flown.push({card: card.id, seat: seat, box: !!from, ms: ms, delay: delay});
        return true;
    };
    page.slotOf = function (cardId) { return (test.slots || []).indexOf(cardId) >= 0 ? {left: 10, top: 10, width: 64, height: 16} : null; };
    var show = new SHOW.Show(page), out = [], telling = [false], tell = show.tell;
    show.sounds.play = function (name) { if (this.kit && (this.kit.sfx[name] || (this.kit.r2 && this.kit.r2.sfx && this.kit.r2.sfx[name]))) heard.push(name); return false; };
    show.tell = function () { telling[0] = true; return tell.apply(this, arguments); };
    var act = show.act, quiver = show.quiver, after = show.afterimage, banner = show.banner;
    /* the iron chain as it is asked for (the second round's 3.2): the chains of the card aimed, a lock, a break, a batch
       opened and a hop off the seat whose blow it starts from */
    var chain = [], lock = show.chainLock, broke = show.chainBreak, hop = show.hopped, travel = show.travel, carried = show.conducted;
    show.chainLock = function (id, delay) { chain.push('lock ' + id + ' @' + delay); return lock.apply(this, arguments); };
    show.chainBreak = function (id, delay) { chain.push('break ' + id + ' @' + delay); return broke.apply(this, arguments); };
    show.hopped = function (batch, id, lost, nature, delay) {
        chain.push('hop ' + ((batch.origin || batch.first) || {seat: '?'}).seat + '>' + id + ' ' + nature + ' ' + lost + ' @' + delay);
        return hop.apply(this, arguments);
    };
    show.travel = function (kind, source, target, options) {
        if (kind === 'chain') chain.push('aim ' + source + '>' + target + ' @' + ((options && options.delay) || 0));
        return travel.apply(this, arguments);
    };
    show.conducted = function (nature, names) { chain.push('carried ' + nature + ' to ' + names.join('+')); return carried.apply(this, arguments); };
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
    /* the page's switches are pressed AFTER the form came (the ways test pins it: before the pack is known none of the four
       is a setting, so ``settings`` is applied where a page could press them -- after ``secondSettings``) */
    (test.settings || []).forEach(function (setting) { client.setShow(setting[0], setting[1]); });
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
                        trace: traced.splice(0), chain: chain.splice(0),
                        /* the chains that stand over pictures (the first round's joined two seats: ``chain:``; the second round's
                           are a seat's own: ``bound:``) */
                        bound: show.front.standing.map(function (one) { return one.key; }).filter(function (key) { return /^(bound|chain):/.test(key); }),
                        /* what stands over the seats' pictures -- their hazards and their auras (the second round's 5) */
                        slots: show.front.standing.map(function (one) { return one.key; }).filter(function (key) { return /^slot:/.test(key); }),
                        /* the hot-blood state of the duel being resolved (the second round's 3.4) */
                        hot: show.front.standing.map(function (one) { return one.key; }).filter(function (key) { return /^hot:/.test(key); })};
            if (test.again) {
                var once = show.front.jobs.slice();
                telling[0] = false;
                show.draw();                               // a model drawn again (a click, a resize): nothing anew
                step.again = show.front.jobs.filter(function (job) { return once.indexOf(job) < 0; }).map(named)
                    .concat(heard.splice(0), chain.splice(0), flown.splice(0), ghosted.splice(0), moved.splice(0), telling[0] ? ['told again'] : []);
            }
            if (!(test.hold || []).some(function (one) { return one === at; })) aged(show.front, BREATH);
            show.real += BREATH;                   /* the time that really passes runs on by the same breath (what stands over the seats by it) */
            out.push(step);
        });
    });
    return {steps: out, duels: show.duels.length};
}

// pieces of the engine that need places: on a canvas that says yes to everything and records what it is asked
function pieces(input) {
    var out = {}, calls = [], fills = [], images = [], texts = [], held, quiet, points = [];
    function recorder(shared) {
        var stack = [];
        return new Proxy({}, {
            get: function (target, name) {
                var kept;
                if (name === 'canvas') return shared.canvas;
                /* as a real context keeps what a drawing set between ``save`` and ``restore`` (the state of the recorder is one
                 * object: without this the alpha of one drawing was read at the next, which never set its own) */
                if (name === 'save') return function () { stack.push({globalAlpha: shared.globalAlpha, globalCompositeOperation: shared.globalCompositeOperation, fillStyle: shared.fillStyle,
                                                                       tx: shared.tx, ty: shared.ty, turn: shared.turn}); };
                if (name === 'restore') return function () { kept = stack.pop(); if (kept) Object.assign(shared, kept); };
                if (name in shared) return shared[name];
                if (name === 'createLinearGradient' || name === 'createRadialGradient') return function () { return {addColorStop: function () {}}; };
                return function () {
                    calls.push(String(name));
                    if (name === 'fillRect') fills.push([shared.fillStyle, Math.round(arguments[0] * 100) / 100, Math.round(arguments[1] * 100) / 100,
                                                        Math.round(arguments[2] * 100) / 100, Math.round(arguments[3] * 100) / 100]);
                    if (name === 'fillText') texts.push([Math.round(arguments[1] * 100) / 100, Math.round(arguments[2] * 100) / 100]);
                    /* where the context stands: a translation and a turn are kept as ``save`` and ``restore`` give them back */
                    if (name === 'translate') { shared.tx += arguments[0]; shared.ty += arguments[1]; }
                    if (name === 'rotate') shared.turn += arguments[0];
                    /* the ways a stroke is asked to draw and the window a drawing is clipped to, in the coordinates the context
                       has at that moment; and where every picture is drawn (the translation it is given) */
                    if (name === 'moveTo' || name === 'lineTo' || name === 'rect' || name === 'rotate') {
                        points.push([name].concat([].map.call(arguments, function (value) { return Math.round(value * 100) / 100; })));
                    }
                    if (name === 'drawImage') points.push(['drawImage', Math.round(shared.tx * 100) / 100, Math.round(shared.ty * 100) / 100, Math.round(shared.turn * 100) / 100]);
                    if (name === 'drawImage') images.push([arguments.length, Math.round(arguments[arguments.length - 4] * 100) / 100,
                                                           Math.round(arguments[arguments.length - 3] * 100) / 100, Math.round(arguments[arguments.length - 2] * 100) / 100,
                                                           Math.round(arguments[arguments.length - 1] * 100) / 100, shared.globalAlpha, shared.globalCompositeOperation]);
                };
            },
            set: function (target, name, value) { shared[name] = value; return true; }
        });
    }
    held = {globalAlpha: 1, fillStyle: '', globalCompositeOperation: 'source-over', tx: 0, ty: 0, turn: 0};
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

    // -- the iron chain where there ARE places (the second round's 3.2): two seats whose portraits stand apart on a table,
    //    a blow carried from the one to the other, the chains that stand over a picture and the lock's size.  The canvas's
    //    box stands at 100, 50: the first portrait's middle is at 350, 210 of the window (250, 160 of the canvas) and the
    //    second's at 650, 360 (550, 310)
    var plates = {};
    function portrait(id, left, top, sprite) {
        var box = {left: left, top: top, width: 100, height: 120};
        var part = {naturalWidth: 200, naturalHeight: 100, getBoundingClientRect: function () { return box; },
                    classList: {contains: function (what) { return what === 'sk-sprite' && !!sprite; }}};
        plates[id] = {getBoundingClientRect: function () { return box; },
                      querySelector: function (what) { return what === (sprite ? '.sk-sprite' : '.sk-portrait') ? part : null; }};
    }
    portrait('AI1', 300, 150, false);
    portrait('AI3', 600, 300, true);
    var placed = {client: clientOf({}, []), element: {addEventListener: function () {}}, nodes: {fxFront: canvasOf(948, 473, context), fxBack: canvasOf(948, 473, quiet), body: {}},
                  moves: function () { return true; }, flows: function () { return false; }, plateOf: function (id) { return plates[id] || null; }};
    globalThis.document.addEventListener = function () {};         // the show listens for a touch and for the page being seen
    var linked = new SHOW.Show(placed), atlas = {file: 'art/fx/atlases/fire.png', durationMs: 400, frames: 12, columns: 4, frameWidth: 256, frameHeight: 256, blend: 'lighter'};
    linked.front.set({manifest: {fire: atlas, thunder: atlas, impact: atlas}, r2: {atlases: {chain_lock: atlas, chain_break: atlas}, textures: {chain_strip: {}}}}, '/art/');
    linked.state.field = {left: 100, top: 50, width: 948, height: 473};
    linked.sounds.play = function () { return false; };
    linked.act = linked.counted = function () {};
    function where(job) {                      // a job's anchors as the page sees them (none: null)
        return ['at', 'from', 'to'].map(function (key) {
            var point = job[key] ? (typeof job[key] === 'function' ? job[key]() : job[key]) : null;
            return point ? [point.x, point.y] : null;
        });
    }
    function fresh() { calls.length = 0; points.length = 0; images.length = 0; fills.length = 0; texts.length = 0; }
    function drawn() {                         // what one frame drew: the strokes and the pictures, each picture where it stood
        return [calls.filter(function (one) { return one === 'stroke'; }).length,
                points.filter(function (one) { return one[0] === 'drawImage'; }).map(function (one) { return one.slice(1); })];
    }
    /* a blow of ``nature`` carried to AI3 off AI1, as the show asks for it and as the canvas draws it: what was asked (with the
       delay of each) and where each is anchored; the flash's way and the fireball's place half-way through the hop; what is
       left once the hop's 200 ms are over; where the hit is drawn */
    function hop(nature, lost) {
        var batch = {nature: nature, names: ['AI3'], told: {}, first: {seat: 'AI1', nature: nature, centre: linked.figure('AI1')}, origin: null};
        linked.front.jobs = [];
        linked.front.images = {fire: {}, thunder: {}, impact: {}, chain_strip: {}};
        linked.hopped(batch, 'AI3', lost, nature, 0, 'P1', '');
        var asked = linked.front.jobs.map(function (job) { return named(job) + (job.delay ? ' +' + job.delay : ''); }), anchors = linked.front.jobs.map(where);
        fresh();
        linked.front.draw(2000);
        var first = drawn();
        fresh();
        linked.front.draw(2100);
        var way = points.filter(function (one) { return one[0] === 'moveTo' || one[0] === 'lineTo'; }).map(function (one) { return [one[1], one[2]]; });
        return {asked: asked, anchors: anchors, way: [way.length, way[0], way[way.length - 1]], first: first, middle: drawn()};
    }
    function later(time) {                     // the frame at ``time`` of the hop last asked for, and what is left after it
        fresh();
        linked.front.draw(time);
        return drawn().concat([linked.front.jobs.map(named)]);
    }
    out.chainHop = hop('thunder', 1);
    out.chainHop.after = [later(2200.1), later(2300)];
    out.chainHopFire = hop('fire', 2);
    out.chainHopFire.after = [later(2200.1), later(2300)];
    /* what stands over the picture of a chained seat: whole from the first model that has it chained; where the lock was
       seen, nothing for 350 ms, half at 425 and whole by 500; the entry says it is still only when they are whole */
    function strips(time) {
        var entry = linked.front.standing.filter(function (one) { return one.key === 'bound:AI1'; })[0];
        fresh();
        linked.front.draw(time);
        return {still: entry ? entry.still : null, cut: points.filter(function (one) { return one[0] === 'rect'; }),
                turned: points.filter(function (one) { return one[0] === 'rotate'; }).map(function (one) { return one[1]; }),
                tiles: images.map(function (one) { return [one[1], one[2], one[3], one[4], one[5]]; })};
    }
    linked.front.jobs = [];
    linked.bounds = {};
    linked.loose = {};
    linked.standing({seats: [{id: 'AI1', states: [{id: 'chained'}]}]});
    out.chainStrips = [strips(2000)];
    [340, 425, 500].forEach(function (age) { linked.bounds = {AI1: 2000}; out.chainStrips.push(strips(2000 + age)); });
    linked.state.mode = 'fast';
    linked.bounds = {AI1: 2000};
    out.chainStrips.push(strips(2010));
    linked.state.mode = 'standard';
    /* where the page asked that nothing move: no lock and no break is asked for, and the chains stand whole at once */
    linked.state.reduced = true;
    linked.front.jobs = [];
    linked.chainLock('AI1', 0);
    linked.chainBreak('AI3', 0);
    out.chainCalm = [linked.front.jobs.map(named), strips(2020)];
    linked.state.reduced = false;
    /* the lock and the break are drawn 1.8 times the short side of the picture (never under 64 px, never over 230): a
       portrait 100 by 120, and the sprite of the second seat (200 by 100, fitted: 100 by 50) */
    out.chainScale = ['AI1', 'AI3'].map(function (id) {
        var rect = linked.pictureRect(id), scale = linked.chainScale(id), size = linked.front.sizeOf(1, linked.cardOf(id));
        return [Math.round(rect.x), Math.round(rect.y), rect.width, rect.height, Math.round(scale * 1000) / 1000, Math.round(scale * size)];
    });
    /* several seats at once: each in the order the rules wrote their names, 90 ms apart; and a seat let go keeps its chains
       till its break begins -- the break of a second seat 90 ms after the first --, then they go with it */
    linked.front.jobs = [];
    linked.front.standing = [];
    linked.chainOrder = ['AI3', 'AI1'];
    linked.chains(['AI1', 'AI3'], []);
    out.chainAsked = linked.front.jobs.map(function (job) { return named(job) + (job.delay ? ' +' + job.delay : ''); }).concat([linked.front.jobs.map(where)]);
    linked.front.jobs = [];
    linked.time = 5000;
    linked.chains([], ['AI1', 'AI3']);
    var letGo = {seats: [{id: 'AI1', states: []}, {id: 'AI3', states: []}]}, standing = function () {
        linked.standing(letGo);
        return linked.front.standing.map(function (one) { return one.key; });
    };
    out.chainLoose = [linked.front.jobs.map(function (job) { return named(job) + (job.delay ? ' +' + job.delay : ''); }), standing()];
    /* which batch a blow belongs to: the innermost that waits for the seat and is of the blow's own kind; one told is over for
       that seat; a blow of another kind is nobody's hop; a line of release ends the batches it names whole */
    linked.batches = [];
    linked.conducted('fire', ['AI1', 'AI3']);
    var first = linked.batches[0];
    linked.conducted('fire', ['AI4', 'AI3']);
    var inner = linked.batches[1];
    out.chainBatch = [linked.conduction('AI3', 'thunder') === null, linked.conduction('AI3', 'fire') === inner, linked.conduction('AI3') === inner,
                      linked.conduction('AI1', 'fire') === first, linked.conduction('AI2', 'fire') === null];
    inner.told.AI3 = 1;
    out.chainBatch.push(linked.conduction('AI3', 'fire') === first);
    linked.released(['AI4', 'AI3']);
    out.chainBatch.push(linked.batches.length, linked.conduction('AI3', 'fire') === first);
    linked.released(['AI4']);
    out.chainBatch.push(linked.batches.length);
    linked.released(['AI1', 'AI3']);
    out.chainBatch.push(linked.batches.length);
    linked.time = 5089;
    out.chainLoose.push(standing());
    linked.time = 5091;
    out.chainLoose.push(standing(), Object.keys(linked.loose));
    // -- the second round's field (the spec's 4): the budget; what each weather and each terrain lays on the table and what
    //    it lets into the air; the places where no air may be drawn.  The table and every canvas made off it -- the still
    //    part, the sheet -- each keep what they are asked, with what matters of every call (a picture by the name of its
    //    file, a fill or a stroke by its colour, a gradient by where it runs and its stops)
    out.budget = [[[24, 40, 6, 10], 80], [[46, 10, 6], 16], [[24, 40, 6], 14], [[1, 1, 1], 2], [[3, 3], 0], [[], 5], [[90, 70], 220]]
        .map(function (one) { return SHOW.budget(one[0], one[1]); });
    out.classes = SHOW.FX_QUIET;
    var fieldOut = (function () {
        var found = {}, asked = [], made = [], create = globalThis.document.createElement, old = globalThis.Image;
        var widths = [globalThis.innerWidth, globalThis.innerHeight], pack = input.kit;
        globalThis.Image = function () {
            var one = this;
            Object.defineProperty(one, 'src', {set: function (url) { one.url = url; asked.push(one); }});
        };
        function taped() {
            var log = [], kept = {globalAlpha: 1, globalCompositeOperation: 'source-over', fillStyle: '', strokeStyle: '', lineWidth: 1, tx: 0, ty: 0, turn: 0}, stack = [];
            var round = function (value) { return typeof value === 'number' ? Math.round(value * 100) / 100 : value; };
            /* a gradient is named by its kind, where it runs and its stops: ``linear(0,0,948,236.5)`` among the fills, and
               ``['linear', [0, 0, 948, 236.5], stops]`` where a rectangle was filled with it */
            var paint = function (colour) { return colour && colour.stops ? colour.name : colour; };
            var filled = function (colour) { return colour && colour.stops ? [colour.from, colour.at, colour.stops] : colour; };
            var ctx = new Proxy({}, {get: function (target, name) {
                var back;
                if (name === 'save') return function () { stack.push(Object.assign({}, kept)); };
                if (name === 'restore') return function () { back = stack.pop(); if (back) Object.assign(kept, back); };
                if (name === 'createLinearGradient' || name === 'createRadialGradient') {
                    return function () {
                        var at = [].map.call(arguments, round);
                        return {stops: [], from: name === 'createLinearGradient' ? 'linear' : 'radial', at: at,
                                name: (name === 'createLinearGradient' ? 'linear' : 'radial') + '(' + at.join(',') + ')',
                                addColorStop: function (stop, colour) { this.stops.push([stop, colour]); }};
                    };
                }
                if (name in kept) return kept[name];
                return function () {
                    var args = [].map.call(arguments, round), name_ = String(name);
                    var entry = [name_].concat(args);
                    if (name_ === 'translate') { kept.tx += arguments[0]; kept.ty += arguments[1]; }
                    if (name_ === 'rotate') kept.turn += arguments[0];
                    if (name_ === 'fillRect') entry = ['fillRect', filled(kept.fillStyle), kept.globalAlpha, kept.globalCompositeOperation].concat(args);
                    if (name_ === 'drawImage') {
                        entry = ['drawImage', arguments[0] && arguments[0].url ? String(arguments[0].url).split('/').pop().replace('.png', '') : arguments[0],
                                 kept.globalAlpha, kept.globalCompositeOperation, Math.round(kept.tx), Math.round(kept.ty), Math.round(kept.turn * 1000) / 1000].concat(args.slice(-4));
                    }
                    if (name_ === 'stroke') entry = ['stroke', kept.strokeStyle, kept.globalAlpha, kept.globalCompositeOperation, kept.lineWidth];
                    if (name_ === 'fill') entry = ['fill', paint(kept.fillStyle), kept.globalAlpha, kept.globalCompositeOperation];
                    if (name_ === 'rect') entry = ['rect', kept.globalCompositeOperation, kept.globalAlpha].concat(args);
                    log.push(entry);
                };
            }, set: function (target, name, value) { kept[name] = value; return true; }});
            return {ctx: ctx, log: log};
        }
        function tally(taped, named) {        // what a canvas (``taped()``) was asked since it was emptied
            var out = {pictures: {}, fills: {}, strokes: {}, fillRects: [], rects: [], lines: 0};
            taped.log.forEach(function (one) {
                var what = one[1];
                if (one[0] === 'drawImage') {
                    what = typeof what === 'object' ? named(one[1]) : what;
                    out.pictures[what] = (out.pictures[what] || 0) + 1;
                } else if (one[0] === 'fill') out.fills[one[1]] = (out.fills[one[1]] || 0) + 1;
                else if (one[0] === 'stroke') out.strokes[one[1]] = (out.strokes[one[1]] || 0) + 1;
                else if (one[0] === 'fillRect') out.fillRects.push(one.slice(1));
                else if (one[0] === 'rect') out.rects.push(one.slice(1));
                else if (one[0] === 'lineTo') out.lines += 1;
            });
            return out;
        }
        /* a field over a table ``how[0]`` by ``how[1]`` in a window ``how[2]`` by ``how[3]``; its canvas and every canvas made
           off it record what they are asked; ``frame(time, holes, passed)``: a frame at ``time`` of the show's clock and at
           ``passed`` of the clock that really passes (the same where none is given) */
        function open(kit, how, extra) {
            var back = taped();
            globalThis.innerWidth = how[2];
            globalThis.innerHeight = how[3];
            made.length = 0;
            globalThis.document.createElement = function () {
                var tape = taped(), canvas = {width: 0, height: 0, tape: tape};
                canvas.getContext = function () { return tape.ctx; };
                made.push(canvas);
                return canvas;
            };
            var canvas = {width: 0, height: 0, box: {left: 100, top: 50, width: how[0], height: how[1]}};
            canvas.getBoundingClientRect = function () { return this.box; };
            canvas.getContext = function () { return back.ctx; };
            var front = {canvas: canvas, dpr: 1, box: canvas.box};      /* the canvas over the table, as ``drawAir`` is given it */
            var field = new SHOW.FieldFx(canvas, kit, '/art/', state(Object.assign({stage: {left: 100 + how[0] * 0.35, top: 50 + how[1] * 0.3, width: how[0] * 0.3, height: how[1] * 0.4}}, extra || {})));
            function arrive() {                      // every picture that was asked for is here
                asked.splice(0).forEach(function (one) { field.pictures[String(one.url).split('/').pop().replace('.png', '')] = one; });
                field.underKey = '';
            }
            function frame(time, holes, passed) {     // a frame of the table and, where holes are given, a frame of the air over it;
                var plan = field.plan(passed === undefined ? time : passed);     /* ``passed``: the time that really passed */
                /* a canvas made off the page and what it is: ``under`` (the still part) or ``veil`` (the sheet: the fog banks,
                   the rain's clouds over the felt, the air) */
                function named(one) {
                    return one === field.under ? 'under' : one === field.veil ? 'veil' : 'other';
                }
                back.log.length = 0;
                made.forEach(function (one) { one.tape.log.length = 0; });
                field.draw(time, passed);
                if (holes) field.drawAir(front, back.ctx, passed === undefined ? time : passed, holes);
                return {table: tally(back, named), parts: made.reduce(function (parts, one) { parts[named(one)] = tally(one.tape, named); return parts; }, {}),
                        busy: field.busy(), sheets: [made.indexOf(field.under), made.indexOf(field.veil)],
                        plan: {ground: plan.ground.map(function (one) { return [one.name, one.count]; }), air: plan.air.map(function (one) { return [one.name, one.part, one.count]; })}};
            }
            return {field: field, canvas: canvas, arrive: arrive, frame: frame};
        }
        var HOLES = [[300, 200, 50, 20], [100.25, 50.3, 80, 14]];
        [['desk', [948, 473, 1240, 820]], ['phone', [390, 560, 390, 844]]].forEach(function (where) {
            found[where[0]] = {};
            [['sun', 'sunny_day', null], ['rain', 'rain_dance', null], ['snow', 'snowscape', null], ['sand', 'sandstorm', null],
             ['electric', null, 'electric_terrain'], ['grass', null, 'grassy_terrain'], ['psychic', null, 'psychic_terrain'], ['mist', null, 'misty_terrain'],
             ['sand+grass', 'sandstorm', 'grassy_terrain'], ['rain+electric', 'rain_dance', 'electric_terrain']].forEach(function (one) {
                var page = open(pack, where[1]);
                page.field.set(one[1], one[2]);
                var waiting = page.frame(400).table;         // its pictures are not here yet
                if (where[0] === 'desk' && one[0] === 'rain') found.waiting = waiting;
                page.arrive();
                found[where[0]][one[0]] = page.frame(1000, HOLES);
            });
        });
        /* what stands still is laid once: a second frame copies it and draws what moves only */
        var again = open(pack, [948, 473, 1240, 820]);
        again.field.set('rain_dance', 'grassy_terrain');
        again.frame(400);
        again.arrive();
        again.frame(1000);
        found.twice = again.frame(1100);
        /* a crossfade: the rain goes and the snow comes -- both share the budget meanwhile, and each is drawn the weaker for it */
        var crossing = open(pack, [948, 473, 1240, 820]);
        crossing.field.set('rain_dance', null);
        crossing.frame(400);
        crossing.arrive();
        crossing.frame(1000);
        crossing.field.set('snowscape', null);
        crossing.arrive();
        found.crossing = [crossing.frame(1100).plan, crossing.frame(1100).table, crossing.field.layers.map(function (one) { return one.slot + ':' + one.kind; })];
        found.crossed = [crossing.frame(1500).plan, crossing.field.layers.map(function (one) { return one.slot + ':' + one.kind; })];
        /* one layer goes and the other stands as it stood: the weather off leaves the terrain's own drawing whole (no tint, no
           wall, no grain of sand), and the terrain off the weather's */
        var pair = open(pack, [948, 473, 1240, 820]), terrainAlone;
        pair.field.set('sandstorm', 'grassy_terrain');
        pair.frame(400);
        pair.arrive();
        pair.frame(1000);
        pair.field.set(null, 'grassy_terrain');
        terrainAlone = pair.frame(1500);              // the sandstorm is gone 400 ms after it began to go
        pair.field.set('sandstorm', null);
        found.alone = [terrainAlone, pair.frame(2000)].map(function (one) {
            return [one.plan, one.parts.under.pictures, one.parts.under.fillRects.map(function (rect) { return rect[0]; })];
        });
        /* where nothing may move, or the dynamic field is off, or a page three steps down the ladder (what one short of power was given
           before the ladder: ``ladder_thin`` says so) */
        found.fast = open(pack, [948, 473, 1240, 820], {mode: 'fast', low: false});
        found.fast.field.set('sandstorm', 'psychic_terrain');
        found.fast.frame(400);
        found.fast.arrive();
        found.fast = [found.fast.frame(1000, HOLES), found.fast.field.busy()];
        found.calm = open(pack, [948, 473, 1240, 820], {reduced: true});
        found.calm.field.set('snowscape', 'misty_terrain');
        found.calm.frame(400);
        found.calm.arrive();
        found.calm = [found.calm.frame(1000, HOLES).table.pictures, found.calm.field.busy()];
        found.off = open(pack, [948, 473, 1240, 820], {ambient: false});
        found.off.field.set('rain_dance', null);
        found.off.frame(400);
        found.off.arrive();
        found.off = [found.off.frame(1000, HOLES), found.off.field.busy()];
        found.thin = open(pack, [948, 473, 1240, 820], {low: true, step: 3});
        found.thin.field.set('sandstorm', null);
        found.thin.frame(400);
        found.thin.arrive();
        found.thin = found.thin.frame(1000, HOLES).plan;
        /* the way back: the first round's field, as it was -- told so, or a theme that has no second pack */
        var back = open(pack, [948, 473, 1240, 820], {field2: false});
        back.field.set('rain_dance', null);
        found.wayBack = [back.field.second(), back.frame(1000).table.fillRects, back.frame(1000).plan];
        var first = open({textures: pack.textures}, [948, 473, 1240, 820]);
        first.field.set('rain_dance', null);
        found.noPack = [first.field.second(), first.frame(1000).table.fillRects];
        found.empty = open(pack, [948, 473, 1240, 820]).field.busy();
        /* the air comes first on the canvas over the table, before what stands on it and what is played; and it is drawn
           where nothing else is */
        var order = [], fx = new SHOW.BattleFx(canvasOf(948, 473, new Proxy({}, {get: function (target, name) { return function () { order.push(String(name)); }; }})), {manifest: {}}, '/art/', state());
        fx.air = function (context) { context.air(); };
        fx.standing = [{key: 'x', still: true, draw: function (context) { context.standing(); }}];
        fx.popup('1', {x: 10, y: 10});
        fx.draw(1000);
        order.push('--');
        fx.clear();
        fx.standing = [];
        fx.draw(1100);
        found.order = order;
        /* the air covers the table proper and nothing else: where the canvas over the table does not stand where the canvas
           under the cards does, the sheet is copied at the place between them, the table's own size */
        var moved = open(pack, [948, 473, 1240, 820]), over = taped(), last;
        moved.field.set('rain_dance', null);
        moved.frame(400);
        moved.arrive();
        moved.frame(1000);
        moved.field.drawAir({canvas: {}, dpr: 1, box: {left: 80, top: 40, width: 1216, height: 744}}, over.ctx, 1000, HOLES);
        last = over.log[over.log.length - 1];
        found.moved = [[last[0], last[1] === moved.field.veil ? 'veil' : 'other'].concat(last.slice(2)), moved.frame(1000, HOLES).sheets];
        /* the field of the second round keeps time by the clock that really passes: a layer set at 4000 ms of it is a third
           in 100 ms of it and wholly in 400, whatever the show's own clock says (1000 was drawn before it was set) */
        var clock = open(pack, [948, 473, 1240, 820]);
        clock.field.draw(1000, 4000);
        clock.field.set('rain_dance', null);
        clock.arrive();
        found.clock = [clock.field.layers.map(function (one) { return one.at; }), clock.field.plan(4100).ground[0].alpha, clock.field.plan(4400).ground[0].alpha];
        /* a weather a skill sets with the look of the one that stands (a virtual sunny for 大晴天) goes on where that one
           stood: no layer goes, none comes; the first round's field, told so, crosses to another weather as it always did */
        var same = open(pack, [948, 473, 1240, 820]);
        same.field.set('sunny_day', null);
        same.frame(400);
        same.arrive();
        same.frame(1000);
        same.field.set('sunny', null);
        found.sameLook = [same.field.layers.map(function (one) { return [one.kind, one.at, one.going]; }), same.frame(1100).table.pictures];
        same.field.state.field2 = false;
        same.field.set('rainy', null);
        found.sameLook.push(same.field.layers.map(function (one) { return [one.kind, one.at, one.going]; }));
        /* three steps down the ladder under the mist: no bank of it is left out whole -- four of seven stand, three near ones */
        var thinMist = open(pack, [948, 473, 1240, 820], {low: true, step: 3});
        thinMist.field.set('snowscape', 'misty_terrain');
        thinMist.frame(400);
        thinMist.arrive();
        found.thinMist = thinMist.frame(1000, HOLES).plan;
        /* where no air may be drawn: the rectangles of the page that carry words, a number or a key */
        var nodes = [{box: [10, 10, 50, 20]}, {box: [100.26, 50.34, 80, 14.04]}, {box: [0, 0, 0, 14]}, {box: [200, 300, 0, 10]}, {box: [-300, -300, 40, 12]}];
        var whole = {addEventListener: function () {}, querySelectorAll: function () { return nodes; }}, show = new SHOW.Show({client: clientOf({}, []), element: whole, nodes: {}, plateOf: function () { return null; }, moves: function () { return true; }});
        nodes.forEach(function (one) { one.getBoundingClientRect = function () { return {left: one.box[0], top: one.box[1], width: one.box[2], height: one.box[3]}; }; });
        found.quiet = show.reserved();
        /* a frame of the air that throws is given up and counted, the canvas over the table is not, and no air comes again */
        show.back.drawAir = function () { throw new Error('the air is torn'); };
        var kept = show.front.jobs;
        show.front.air(context, 1000);
        show.front.air(context, 1100);
        found.torn = [show.faults, show.back.airless, show.front.jobs === kept];
        show.back.set('rain_dance', null);                     // set again: the air is drawn again from then on
        found.torn.push(show.back.airless);
        globalThis.Image = old;
        globalThis.document.createElement = create;
        globalThis.innerWidth = widths[0];
        globalThis.innerHeight = widths[1];
        return found;
    })();
    Object.keys(fieldOut).forEach(function (key) { out['field_' + key] = fieldOut[key]; });

    // -- the second round's seat slots (the spec's 5): what is tracked over the seats as the models come, what each slot
    //    draws where there ARE places, what the rules' sentences make -- a toll, a loss, 白雾, 神秘守护 --, the sandstorm's
    //    sweep, the strike over a picture, and the first round's way back.  One show of its own on a page whose plates are
    //    boxes: every seat's picture 100 by 120, 300 px apart, in a card 110 by 182; the canvas over the table has its box at
    //    100, 50, as the others of these pieces.  The models are made by hand over one model of a fixed game -- only its shape
    //    is the game's --, the clock that really passes is turned by hand, and no layout is asked for (no document: no plate
    //    wears a class, save where the classes are what is read)
    var seatOut = (function () {
        var found = {}, pack = input.kit, had = globalThis.document, seq = 0;
        var base = input.model, who = base.seats[base.seats.length - 1], NAME = who.hero.name, ID = who.id, MINE = base.seats[0].id;
        var MINE_NAME = base.seats[0].hero.name;
        var KINDS = Object.keys(SHOW.SLOT_KINDS).sort(), SLOT = SHOW.SLOT_KINDS, vigour = who.max_hp;
        var LOSS = NAME + '失去1点体力（当前2）。', MINE_LOSS = MINE_NAME + '失去1点体力（当前2）。';
        var SAID = {spikes: '撒菱：' + NAME + '的装备区没有牌，失去1点体力。', stealth_rock: '隐形岩：' + NAME + '失去1点体力。',
                    toxic_spikes: '毒菱：' + NAME + '没有可弃置的手牌，失去1点体力。',
                    sandstorm: '沙暴：' + NAME + '的体力值为全场最高且高于全场最低体力值，失去1点体力。'};
        delete globalThis.document;
        found.kinds = [KINDS, SHOW.SLOT_STRIKE, SHOW.SLOT_FADE, SHOW.SLOT_SMALL];
        function round(value) { return Math.round(value * 1000) / 1000; }
        function platesOf(portrait) {                 // a card about each seat's picture; ``portrait`` is the picture's size
            var plates = {};
            base.seats.forEach(function (seat, index) {
                var left = 200 + index * 300, top = 100, wide = portrait[0], high = portrait[1], plate = {};
                var part = {getBoundingClientRect: function () { return {left: left, top: top, width: wide, height: high}; },
                            classList: {contains: function () { return false; }, toggle: function () {}}};
                plate.added = [];
                plate.classList = {add: function (name) { plate.added.push(name); }, remove: function () {}, toggle: function () {}};
                plate.style = {setProperty: function () {}};
                plate.getBoundingClientRect = function () { return {left: left - 5, top: top - 31, width: 110, height: 182}; };
                plate.querySelector = function (what) { return what === '.sk-portrait' ? part : null; };
                /* the places of the card that carry words -- its name and its count of the vigour --, as ``cardText`` reads them */
                plate.querySelectorAll = function () {
                    return [{getBoundingClientRect: function () { return {left: left + 155, top: top - 20, width: 150, height: 24}; }},
                            {getBoundingClientRect: function () { return {left: left + 155, top: top + 10, width: 100, height: 16}; }}];
                };
                plates[seat.id] = plate;
            });
            return plates;
        }
        function opened(plates, kit) {
            var page = {client: clientOf({}, []), nodes: {fxFront: canvasOf(948, 473, quiet)}, moves: function () { return true; }, flows: function () { return false; }};
            var show, act, moved = [];
            page.plateOf = function (id) { return plates[id] || null; };
            show = new SHOW.Show(page);
            act = show.act;
            show.act = function (id, kind) {
                var back = act.apply(this, arguments);
                if (!show.state.reduced && show.state.mode !== 'fast') moved.push(kind + ' @' + id);
                return back;
            };
            show.sounds.play = function () { return false; };
            show.moved = moved;
            show.client.fx = kit || pack;
            show.give(kit || pack);
            show.client.game = 1;
            show.front.fit();
            return show;
        }
        function standing(kind, card, setter) {       // an environment over the seat ``ID``, by the kind's own slot
            return {id: SLOT[kind], slot: SLOT[kind], slot_name: '', kind: kind, name: '', card: card ? {id: card, kind: kind, name: ''} : null,
                    text: '', setter: setter || MINE, setter_name: '', target: ID, turns: 2, tip: ''};
        }
        function over(kinds, cards) {                 // the seat ``ID`` has these environments
            return function (model) {
                model.seats.forEach(function (seat) { if (seat.id === ID) seat.environment = kinds.map(function (kind, at) { return standing(kind, cards && cards[at]); }); });
            };
        }
        function down(id) {                           // the seat ``id`` lost one of its vigour with this model
            return function (model) {
                model.seats.forEach(function (seat) { if (seat.id === id) seat.hp = Math.max(1, seat.hp - 1); });
                if (id === ID) vigour = Math.max(1, vigour - 1);
            };
        }
        function up(id) {
            return function (model) {
                model.seats.forEach(function (seat) { if (seat.id === id) seat.hp += 1; });
                if (id === ID) vigour += 1;
            };
        }
        function both(first, second) { return function (model) { (first || function () {})(model); (second || function () {})(model); }; }
        function modelOf(edit, lines, cue) {
            var model = JSON.parse(JSON.stringify(base));
            model.seq += 1000 + (seq += 1);
            model.log = (lines || []).map(function (text, index) {
                return {seq: model.seq - lines.length + index, turn: model.turn, text: text, private: false, parts: [text], kind: 'other', level: 1, owner: null};
            });
            /* ``cue``: the stage tells a loss of the seats it names, as ``lose_hp`` raises it -- ``damage``, with the sentence of the loss */
            model.stage = cue ? {kind: 'damage', text: '−1', actor: cue[0], cards: [], targets: cue.slice(), damage: true, name: null, line: '', lines: {}}
                              : {kind: null, text: '', actor: null, cards: [], targets: [], damage: false, name: null, line: ''};
            model.seats.forEach(function (seat) { delete seat.environment; if (seat.id === ID) seat.hp = vigour; });
            (edit || function () {})(model);
            return model;
        }
        function take(show, model, real) {
            if (real !== undefined) show.real = real;
            show.client.take({v: 1, kind: 'table', view: model});
            show.draw();
            return model;
        }
        function tracked(show) {
            return Object.keys(show.slots).sort().map(function (key) { var one = show.slots[key]; return [key, one.kind, one.card, one.setter, one.since]; });
        }
        function leaving(show) { return show.slotsOut.map(function (one) { return [one.seat, one.slot, one.kind, one.going]; }); }
        function entries(show) {
            return show.front.standing.filter(function (one) { return one.key.indexOf('slot:') === 0; })
                .map(function (one) { return [one.key, one.still]; });
        }
        function jobs(show) {                          // what the canvas over the table holds: [what, the seat, its delay, over a picture, its sweep]
            return show.front.jobs.map(function (job) {
                return [job.effect || job.text || job.stroke || (job.crosses ? 'crosses ' + SHOW.BattleFx.prototype.crossCount(job.crosses) : null),
                        job.seat || null, job.delay || 0, job.rect ? 'picture' : null, job.sweep || null];
            });
        }

        // -- where the pack lays each picture: over a picture 100 by 120, and over its card 110 by 182
        found.place = KINDS.map(function (kind) {
            return [kind, SHOW.slotPlace({x: 100, y: 50, width: 100, height: 120}, kind).map(round), SHOW.slotPlace({x: 95, y: 19, width: 110, height: 182}, kind, SHOW.SLOT_CARD).map(round)];
        });

        // -- what is tracked as the models come, and the standing entries with it
        var show = opened(platesOf([100, 120])), track = {}, first;
        take(show, modelOf(over(['spikes'], ['c1'])), 0);
        first = show.slots[ID + ':hazard'];
        track.come = [tracked(show), entries(show), show.moved.slice()];
        show.draw();                                                        // the same model drawn again (a click, a resize)
        take(show, modelOf(over(['spikes'], ['c1'])), 300);
        track.same = [show.slots[ID + ':hazard'] === first, tracked(show), entries(show)];
        take(show, modelOf(over(['spikes', 'mist'], ['c1', 'c2'])), 1000);
        track.both = [tracked(show), entries(show)];
        take(show, modelOf(over(['stealth_rock', 'mist'], [null, 'c9'])), 1200);
        track.crossed = [tracked(show), leaving(show), entries(show), show.moved.slice()];
        show.real = 1350;
        show.standing(show.client.model);                                   // drawn again half-way: the list is made again
        track.half = entries(show);
        take(show, modelOf(), 1500);
        track.gone = [tracked(show), leaving(show), entries(show)];
        show.front.standing.slice().forEach(function (one) { one.draw(quiet, show.front, show.time); });
        show.real = 1800;                                                   // their time is over as they are drawn: the entries go with it
        show.front.standing.slice().forEach(function (one) { one.draw(quiet, show.front, show.time); });
        track.over = [leaving(show), entries(show), show.front.standing.length, show.front.busy()];
        show.client.game += 1;                                              // another game: nothing of the one before stands
        take(show, modelOf(over(['spikes'], ['c1'])), 2000);
        track.newGame = [tracked(show), entries(show), show.slots[ID + ':hazard'] === first];
        show.client.screen = 'setup';                                       // off the table
        show.draw();
        track.off = [tracked(show), leaving(show), entries(show)];
        // where nothing may move -- 极速, the page's reduced motion, the dynamic field off --: the instance stands whole at
        // once, still, and one that goes is let go at once
        track.calm = [['mode', 'fast'], ['moves', false], ['show', {ambient: false}]].map(function (way) {
            var calm = opened(platesOf([100, 120]));
            if (way[0] === 'mode') calm.client.show = {mode: way[1]};
            if (way[0] === 'moves') calm.page.moves = function () { return false; };
            if (way[0] === 'show') calm.client.show = way[1];
            take(calm, modelOf(over(['spikes'])), 0);
            var come = [entries(calm), calm.back.alive()];
            take(calm, modelOf(), 100);
            return come.concat([leaving(calm), entries(calm)]);
        });
        // the way back: ``Show.seats2`` false, or a theme that has the first kit alone -- nothing is tracked, nothing stands,
        // and the first kit's burst is played as it was
        var thin = JSON.parse(JSON.stringify(pack)), none = JSON.parse(JSON.stringify(pack));
        delete thin.r2.atlases.mist;                                        // the pack without the picture of 白雾
        none.r2.atlases = {};                                               // the pack without any picture of a slot
        track.back = [function (calm) { calm.seats2 = false; }, function (calm) { calm.front.kit = {manifest: pack.manifest}; }].map(function (way) {
            var calm = opened(platesOf([100, 120]));
            way(calm);
            take(calm, modelOf(), 0);
            take(calm, modelOf(over(['spikes', 'mist'])), 100);
            return [calm.secondSeats(), tracked(calm), entries(calm), jobs(calm)];
        });
        // the first kit's burst where a hazard or an aura comes: not where the second pack's picture of it stands; where the
        // pack lacks the picture of one, it is played for that one
        var burst = opened(platesOf([100, 120]));
        take(burst, modelOf(), 0);
        take(burst, modelOf(over(['spikes', 'mist'])), 100);
        track.burst = [burst.secondSeats(), jobs(burst)];
        burst.front.kit = thin;
        take(burst, modelOf(), 200);
        take(burst, modelOf(over(['spikes', 'mist'])), 300);
        track.lacking = [burst.secondSeats(), jobs(burst), tracked(burst)];
        // what a card wears: the corner ticks of a hazard stay; the golden glow of an aura is the first round's, worn only
        // where the second pack's picture of that aura does not stand
        globalThis.document = {};
        burst.pose = function () {};
        function worn() { return [[burst.page.plateOf(MINE).added.slice()], [burst.page.plateOf(ID).added.slice()]]; }
        function wear(kit, seats2) {
            base.seats.forEach(function (seat) { burst.page.plateOf(seat.id).added.length = 0; });
            burst.front.kit = kit;
            burst.seats2 = seats2;
            burst.poseAll(modelOf(over(['spikes', 'mist'])));
            return worn();
        }
        track.worn = [wear(pack), wear(thin), wear(pack, false)];
        delete globalThis.document;
        found.track = track;

        // -- one frame of each picture where there ARE places: the source frame by the instance's age, where it is laid, in what
        //    strength and blend; 黑雾's dimming before its smoke; 神秘守护's ring with the card's inside cut out
        function taped() {
            var log = [], kept = {globalAlpha: 1, globalCompositeOperation: 'source-over', fillStyle: '', strokeStyle: '', tx: 0, ty: 0}, stack = [];
            var ctx = new Proxy({}, {get: function (target, name) {
                if (name === 'save') return function () { stack.push(Object.assign({}, kept)); };
                if (name === 'restore') return function () { var back = stack.pop(); if (back) Object.assign(kept, back); };
                if (name === 'createLinearGradient' || name === 'createRadialGradient') return function () { return {addColorStop: function () {}}; };
                if (name in kept) return kept[name];
                return function () {
                    var args = [].map.call(arguments, function (value) { return typeof value === 'number' ? round(value) : value; });
                    if (name === 'translate') { kept.tx += arguments[0]; kept.ty += arguments[1]; }
                    /* a frame of an atlas (nine: the source, then where it is laid) or a picture whole (five); where the context stands is added */
                    if (name === 'drawImage') log.push(['drawImage', arguments[0].url].concat(arguments.length === 9 ? args.slice(1, 5) : [],
                                                        [round(args[arguments.length === 9 ? 5 : 1] + kept.tx), round(args[arguments.length === 9 ? 6 : 2] + kept.ty)],
                                                        arguments.length === 9 ? args.slice(7) : args.slice(3)).concat([kept.globalAlpha, kept.globalCompositeOperation]));
                    else if (name === 'fill') log.push(['fill', kept.fillStyle, round(kept.globalAlpha)]);
                    else if (name === 'rect' || name === 'clip' || name === 'stroke') log.push([String(name)].concat(args));
                };
            }, set: function (target, name, value) { kept[name] = value; return true; }});
            return {ctx: ctx, log: log};
        }
        function entryOf(show, kind) {
            var key = 'slot:' + ID + ':' + SLOT[kind] + ':' + kind;
            return show.front.standing.filter(function (one) { return one.key === key || one.key === key + ':out'; })[0];
        }
        function painted(show, kind, tape) {
            var entry = entryOf(show, kind);
            tape.log.length = 0;
            if (entry) entry.draw(tape.ctx, show.front, show.time);
            return tape.log.slice();
        }
        var frames = opened(platesOf([100, 120])), tape = taped();
        KINDS.forEach(function (kind) {
            var calm = opened(platesOf([100, 120]));
            calm.client.show = {mode: 'fast'};
            KINDS.forEach(function (one) { frames.front.images[one] = calm.front.images[one] = {url: one}; });
            take(frames, modelOf(over([kind])), 0);
            take(calm, modelOf(over([kind])), 0);
            frames.real = 500;
            (found.frames = found.frames || []).push([kind, painted(frames, kind, tape), painted(calm, kind, tape)]);   // 500 ms in; and where nothing may move
        });
        // the frame follows the instance's own age, and the phase is kept while the same instance stands; another instance
        // of the same name begins again
        take(frames, modelOf(over(['spikes'], ['c7'])), 0);
        found.phase = [300, 500, 1199, 1200, 1201].map(function (real) { frames.real = real; return painted(frames, 'spikes', tape); });
        take(frames, modelOf(over(['spikes'], ['c8'])), 1500);
        frames.real = 1800;
        found.phase.push(painted(frames, 'spikes', tape));
        // a picture under 48 px (a low phone's): all of it at 0.6, that the silhouette stays to be read
        var small = opened(platesOf([40, 40])), smallTape = taped();
        KINDS.forEach(function (one) { small.front.images[one] = {url: one}; });
        take(small, modelOf(over(['spikes', 'safeguard'])), 0);
        small.real = 400;
        found.small = [painted(small, 'spikes', smallTape), painted(small, 'safeguard', smallTape)];
        // where the pack has no picture of a slot, or its file could not be read: the shape that stands for it
        var shapes = opened(platesOf([100, 120]), none), shapeTape = taped();
        KINDS.forEach(function (one) { shapes.front.images[one] = {url: one}; });
        found.shapes = KINDS.map(function (kind) {
            take(shapes, modelOf(over([kind])), 0);
            shapes.real = 400;
            return [kind, painted(shapes, kind, shapeTape)];
        });
        take(shapes, modelOf(over(['spikes'])), 500);
        shapes.real = 900;
        shapes.front.kit = pack;
        shapes.front.failed.spikes = true;                // the file could not be read
        found.failed = painted(shapes, 'spikes', shapeTape);
        delete shapes.front.failed.spikes;                // its picture is still coming: nothing stands for it meanwhile
        delete shapes.front.images.spikes;
        found.coming = painted(shapes, 'spikes', shapeTape);

        // -- the rules' sentences: a hazard's toll is its strike where the loss is confirmed, the sandstorm's is its cloud of
        //    dust, and a loss that no hazard names is the number alone -- never the general burst of a blow
        var told = opened(platesOf([100, 120]));
        function toll(kinds, lines, cue, lost, real) {
            vigour = who.max_hp;                                            // the seat is whole again where each case begins
            take(told, modelOf(), real);                                    // nothing stands over the seat
            take(told, modelOf(over(kinds)), real + 400);                   // the hazard comes to stand
            told.front.jobs.length = 0;
            told.moved.length = 0;
            take(told, modelOf(both(over(kinds), lost), lines, cue), real + 1000);   // the rules speak, and the seat lost
            return [jobs(told), told.moved.slice()];
        }
        /* the hazard's own line and the loss: its strike (the sandstorm's: its cloud of dust), the number, and a light */
        found.toll = [['spikes', [SAID.spikes, LOSS], 'spike_strike'], ['stealth_rock', [SAID.stealth_rock, LOSS], 'rock_strike'],
                      ['toxic_spikes', [SAID.toxic_spikes, LOSS], 'toxic_strike'], ['sandstorm', [SAID.sandstorm, LOSS], 'sand_hit']]
            .map(function (one, index) { return toll(one[0] === 'sandstorm' ? [] : [one[0]], one[1], [ID], down(ID), index * 2000); });
        found.cost = toll([], [LOSS], [ID], down(ID), 9000);                // a skill's cost: no hazard names it
        found.named = toll(['spikes'], [SAID.spikes, MINE_LOSS], [MINE], down(MINE), 11000);   // another seat's loss is told: no strike
        found.unconfirmed = toll(['spikes'], [SAID.spikes], null, null, 13000);            // the hazard's line and no loss told
        found.vigour = toll(['spikes'], [SAID.spikes], null, down(ID), 15000);             // no cue names the seat: its vigour does
        take(told, modelOf(), 17000);
        take(told, modelOf(over(['spikes'])), 17400);
        told.front.jobs.length = 0;
        told.moved.length = 0;
        take(told, modelOf(both(over(['spikes']), down(ID)), [SAID.spikes, LOSS], [ID]), 18000);
        found.once = [jobs(told), told.moved.slice()];
        told.draw();                                                        // drawn again: nothing anew
        found.twice = [[jobs(told), told.moved.slice()], found.once];
        told.client.show = {mode: 'fast'};                                  // 极速: the number alone, nothing played
        found.fast = [['spikes', [SAID.spikes, LOSS]], ['sandstorm', [SAID.sandstorm, LOSS]]].map(function (one, index) {
            var real = 19000 + index * 2000;
            vigour = who.max_hp;
            take(told, modelOf(), real);
            take(told, modelOf(over(one[0] === 'sandstorm' ? [] : [one[0]])), real + 400);
            told.front.jobs.length = 0;
            told.moved.length = 0;
            take(told, modelOf(both(over(one[0] === 'sandstorm' ? [] : [one[0]]), down(ID)), one[1], [ID]), real + 1000);
            return [jobs(told), told.moved.slice(), told.front.standing.filter(function (entry) { return entry.key.indexOf('slot:') === 0; }).map(function (entry) { return [entry.key, entry.still]; })];
        });
        told.client.show = {};
        var quietPack = JSON.parse(JSON.stringify(pack));
        delete quietPack.r2.atlases.spike_strike;                           // the pack has no strike of it, no cloud of dust
        delete quietPack.r2.textures.dust_cloud;
        told.front.kit = quietPack;
        found.noPicture = [['spikes', [SAID.spikes, LOSS]], ['sandstorm', [SAID.sandstorm, LOSS]]].map(function (one, index) {
            var real = 23000 + index * 2000;
            vigour = who.max_hp;
            take(told, modelOf(), real);
            take(told, modelOf(over(one[0] === 'sandstorm' ? [] : [one[0]])), real + 400);
            told.front.jobs.length = 0;
            take(told, modelOf(both(over(one[0] === 'sandstorm' ? [] : [one[0]]), down(ID)), one[1], [ID]), real + 1000);
            return [jobs(told)];
        });
        told.front.kit = pack;
        told.seats2 = false;                                                 // the first round's way: the number alone there too
        vigour = who.max_hp;
        take(told, modelOf(), 28000);
        take(told, modelOf(over(['spikes'])), 28400);
        told.front.jobs.length = 0;
        take(told, modelOf(both(over(['spikes']), down(ID)), [SAID.spikes, LOSS], [ID]), 29000);
        found.firstWay = [told.secondSeats(), jobs(told)];
        // 白雾 calls off a move, 神秘守护 throws a delayed trick out: the aura shines for 150 ms -- the second over the
        // instance that stood at the stop before, for the rules took it with the same model
        var shine = opened(platesOf([100, 120])), shineTape = taped();
        KINDS.forEach(function (one) { shine.front.images[one] = {url: one}; });
        take(shine, modelOf(over(['mist'])), 0);
        take(shine, modelOf(over(['mist']), ['白雾：' + NAME + '取消此次移动。']), 200);
        found.shine = [[0, 149, 150, 400].map(function (age) { shine.real = 200 + age; return painted(shine, 'mist', shineTape).length; }), Object.keys(shine.lit)];
        take(shine, modelOf(over(['safeguard'])), 1000);
        take(shine, modelOf(over([]), ['神秘守护：' + NAME + '弃置判定区的【乐不思蜀】。']), 1200);
        found.shine.push([[0, 149, 150, 299, 300].map(function (age) {
            var drawn;
            shine.real = 1200 + age;
            drawn = painted(shine, 'safeguard', shineTape).filter(function (one) { return one[0] === 'drawImage'; });
            return [drawn.length, drawn.length ? drawn[0][drawn[0].length - 2] : null];
        }), Object.keys(shine.lit), tracked(shine)]);
        // 治愈铃声, a trick since 2027-01-03 (an aura that rang at the preparation of its target until then): used at its
        // target, the hazard goes out; where the seat was hurt it stays so -- the bell recovers nobody now, no number stands
        var bell = opened(platesOf([100, 120]));
        take(bell, modelOf(over(['spikes'], ['c1'])), 0);
        take(bell, modelOf(), 1000);
        found.bell = [[leaving(bell), entries(bell), jobs(bell), tracked(bell)]];
        take(bell, modelOf(over(['spikes'], ['c1'])), 2000);
        take(bell, modelOf(down(ID)), 2100);                                // it was hurt before the bell was used
        bell.front.jobs.length = 0;
        take(bell, modelOf(over([])), 3000);                                // the hazard goes and the seat stays as it was
        found.bell.push([leaving(bell), entries(bell), jobs(bell)]);
        // a seat that is down: what stood over it goes out
        var dead = opened(platesOf([100, 120]));
        take(dead, modelOf(over(['haze'])), 0);
        take(dead, modelOf(function (model) { model.seats.forEach(function (seat) { if (seat.id === ID) { seat.alive = false; seat.hp = 0; } }); }), 100);
        found.dead = [tracked(dead), leaving(dead)];

        // -- the strike over a picture and the sandstorm's sweep, as the canvas over the table draws them (a canvas of its own:
        //    its box at 100, 50, a picture at 500, 100 of the window)
        var canvas = taped(), box = {left: 500, top: 100, width: 100, height: 120};
        var rect = function () { return box; }, struck = new SHOW.BattleFx(canvasOf(948, 473, canvas.ctx), pack, '/art/', state());
        struck.images.spike_strike = {url: 'spike_strike'};
        struck.images.dust_cloud = {url: 'dust_cloud'};
        struck.sweep = function (ctx, job, age) { SHOW.Show.prototype.sandSweep.call({front: struck, state: struck.state}, ctx, job, age); };
        struck.play('spike_strike', {rect: rect});
        found.strike = [1000, 1210, 1419, 1420].map(function (time) {
            canvas.log.length = 0;
            struck.draw(time);
            return canvas.log.slice();
        });
        struck.jobs.push({effect: 'sand_hit', sweep: 'dust_cloud', at: null, from: null, to: null, plate: null, rect: rect, delay: 0, duration: 480,
                          scale: 1, rotation: null, alpha: 1, tag: null, start: null, asked: null, sound: null});
        found.sweep = [0, 80, 240, 267, 400, 479, 480].map(function (age) {
            canvas.log.length = 0;
            struck.draw(2000 + age);
            return canvas.log.slice(2);
        });
        found.swept = [struck.jobs.length, struck.lost];
        // without its picture a sweep waits as an effect waits for its atlas, and is dropped and counted as it is
        var waiting = new SHOW.BattleFx(canvasOf(948, 473, context), pack, '/art/', state());
        waiting.jobs.push({effect: 'sand_hit', sweep: 'dust_cloud', at: null, from: null, to: null, plate: null, rect: rect, delay: 0, duration: 480,
                           scale: 1, rotation: null, alpha: 1, tag: null, start: null, asked: null, sound: null});
        waiting.draw(3000);
        found.waiting = [waiting.jobs.length, waiting.lost];
        waiting.jobs[0].asked = -1000;                                      // it was asked for long before
        waiting.draw(3001);
        found.waiting.push(waiting.jobs.length, waiting.lost);

        // -- what the script makes of the rules' own sentences (given by the test, had from the engine): nothing where the
        //    sentence tells no toll and no act of an aura
        found.sentences = (input.sentences || []).map(function (text) { return [text, SHOW.slotSentence(text)]; });

        globalThis.document = had;
        return found;
    })();
    Object.keys(seatOut).forEach(function (key) { out['seat_' + key] = seatOut[key]; });

    // -- the second round's duel (the spec's 3.4): the hot-blood state while a 决斗 is resolved -- what stands over the table
    //    from its cue ``play`` to the cue ``result``, frame by frame where there ARE places, where nothing may move, on a
    //    phone, the fallback, the way back, and the flames of a card that has marks on it and no room above its top.  One show
    //    of its own on a page whose plates are boxes: every seat's card 310 by 166 with its picture 150 by 150 at its top left (a
    //    desk's broad card), 320 px apart -- or, where the case says so, a card of another shape with the marks the page sets on it
    //    (``SHAPES``) --; the canvas over the table has its
    //    box at 100, 50, as the others of these pieces, and its top is the table's.  The models are made by hand over one model
    //    of a fixed game -- only its shape is the game's --: a 决斗 is played, answered, closed; the clock that really passes
    //    is turned by hand, and no layout is asked for (no document: the corner of a card is 12 px round)
    var hotOut = (function () {
        var found = {}, pack = input.kit, base = input.hot, CARD = input.duel, seq = 0, had = globalThis.document, tall = globalThis.innerHeight, TALL = globalThis.innerHeight;
        if (!base || !CARD) return found;                   // only where the case gives a model of five and the card of a 决斗
        var MINE = base.seats[0].id, OTHERS = base.seats.slice(1).map(function (one) { return one.id; }), FOE = OTHERS[0], THIRD = OTHERS[1], FOURTH = OTHERS[2];
        var FLAME = pack.r2.atlases.flame, FIELD = {left: 100, top: 50, width: 948, height: 473};
        delete globalThis.document;
        globalThis.getComputedStyle = function () { return {borderTopLeftRadius: '12px'}; };
        function round(value) { return Math.round(value * 1000) / 1000; }
        function fine(value) { return Math.round(value * 10000) / 10000; }
        var SHAPES = {
            plain: {card: [310, 166], picture: [5, 8, 150, 150], marks: {}},
            /* a small card of a phone's row: its picture along its top, the badge of its camp at the top left and that of its role at
               the top right, its name under the picture; the broad card of a desk's top row: its picture at the left, its name right
               of it, right under the top */
            small: {card: [104, 77], picture: [0, 1, 104, 21], marks: {'.sk-kingdom': [0.7, 5, 13, 11], '.sk-role': [82, 5, 13, 11], '.sk-plate-name': [3, 24, 98, 11]}},
            broad: {card: [235, 64], picture: [4, 4, 90, 56], marks: {'.sk-kingdom': [4, 5, 18, 18], '.sk-role': [190, 5, 40, 18], '.sk-plate-name': [137, 9, 60, 24]}},
            /* a card of a desk's top row in a game of five (measured on the page, 1240 by 820): the badge of its role at the top right of
               the PICTURE, the name right of the picture -- a third of the card's top is free, between the badges */
            row: {card: [310, 166], picture: [9, 9, 148, 148], marks: {'.sk-kingdom': [11, 11, 23, 22], '.sk-role': [130, 11, 25, 22], '.sk-plate-name': [165, 9, 136, 42]}}
        };
        function platesOf(top, shape) {                 // a card for each seat, its top at ``top`` (the window's coordinates), of the shape named -- or given
            var plates = {}, kind = typeof shape === 'object' && shape ? shape : SHAPES[shape || 'plain'];
            base.seats.forEach(function (seat, index) {
                var left = 200 + index * 320, part = {getBoundingClientRect: function () { return {left: left + kind.picture[0], top: top + kind.picture[1], width: kind.picture[2], height: kind.picture[3]}; },
                                                      classList: {contains: function () { return false; }, toggle: function () {}}};
                var plate = {classList: {add: function () {}, remove: function () {}, toggle: function () {}}, style: {setProperty: function () {}}, added: [], asks: 0}, marks = {};
                plate.classList.add = function (name) { plate.added.push(name); };
                plate.getBoundingClientRect = function () { return {left: left, top: top, width: kind.card[0], height: kind.card[1]}; };
                Object.keys(kind.marks).forEach(function (what) {
                    marks[what] = {getBoundingClientRect: function () {     /* a mark of the card, where the page has it; the show's asks are counted */
                        plate.asks += 1;
                        return {left: left + kind.marks[what][0], top: top + kind.marks[what][1], width: kind.marks[what][2], height: kind.marks[what][3]};
                    }};
                });
                plate.querySelector = function (what) { return what === '.sk-portrait' ? part : marks[what] || null; };
                plate.querySelectorAll = function () { return []; };
                plates[seat.id] = plate;
            });
            return plates;
        }
        function marksOf(shape) {                        // the marks of MY card of that shape on the canvas: [what, left, top, width, height] as ``boxOf`` gives them
            var kind = typeof shape === 'object' && shape ? shape : SHAPES[shape || 'plain'];
            return Object.keys(kind.marks).map(function (what) {
                var box = kind.marks[what];
                return [what, 100 + box[0], box[1], box[2], box[3]];      // the card is at 200, 50 of the window: at 100, 0 of the canvas
            });
        }
        function opened(plates, kit) {
            var page = {client: clientOf({}, []), nodes: {fxFront: canvasOf(948, 473, quiet)}, moves: function () { return true; }, flows: function () { return false; }};
            var show, heard = [];
            page.plateOf = function (id) { return plates[id] || null; };
            show = new SHOW.Show(page);
            show.sounds.play = function (name) { heard.push(name); return false; };
            show.heard = heard;
            show.client.fx = kit || pack;
            show.give(kit || pack);
            show.client.game = 1;
            show.front.fit();
            return show;
        }
        function modelOf(edit, cue) {
            var model = JSON.parse(JSON.stringify(base));
            model.seq += 1000 + (seq += 1);
            model.log = [];
            /* ``cue``: ``['play', who, whom]`` a 决斗 is played; ``['response', who]`` a 杀 is played in answer; ``['result']`` the
               use is over -- as the stage tells them */
            model.stage = !cue ? {kind: null, text: '', actor: null, cards: [], targets: [], damage: false, name: null, line: ''}
                : cue[0] === 'play' ? {kind: 'play', text: '', actor: cue[1], cards: [CARD], targets: cue.slice(2), damage: false, name: null, line: '', lines: {}}
                : cue[0] === 'response' ? {kind: 'response', text: '打出【杀】', actor: cue[1], cards: [{id: 'k1', kind: 'sha', name: '杀', red: false}], targets: [], damage: false, name: '杀', line: '', lines: {}}
                : {kind: 'result', text: '', actor: null, cards: [], targets: [], damage: false, name: null, line: '', lines: {}};
            model.seats.forEach(function (seat) { delete seat.environment; seat.states = []; seat.hp = seat.max_hp; seat.alive = true; });
            (edit || function () {})(model);
            return model;
        }
        function take(show, model, real) {
            if (real !== undefined) show.real = real;
            show.client.take({v: 1, kind: 'table', view: model});
            show.draw();
            return model;
        }
        function keys(show) {                            // what stands of the duel: [key, still]
            return show.front.standing.filter(function (one) { return one.key.indexOf('hot:') === 0; }).map(function (one) { return [one.key, one.still]; });
        }
        function draw(show, key, real) {                 // one frame of the entry ``key``, with every drawing it asks for
            var between = traced(), entry = show.front.standing.filter(function (one) { return one.key === key; })[0];
            if (!entry) return null;
            if (real !== undefined) show.real = real;
            show.state.field = FIELD;                // the table, where the page has none (the edge's bands are laid over it)
            entry.draw(between, show.front, show.time);
            return between.log();
        }
        function traced() {                              // the recording context, saying with each drawing its alpha, colour and blend
            var log = [];
            var between = new Proxy(context, {get: function (target, name) {
                var own = target[name];
                if (typeof own !== 'function') return own;
                if (name === 'createLinearGradient') return function (x0, y0, x1, y1) {
                    var shade = {from: [round(x0), round(y0), round(x1), round(y1)], stops: [],
                                 addColorStop: function (at, colour) { shade.stops.push([at, colour]); }};
                    return shade;
                };
                return function () {
                    var args = Array.prototype.slice.call(arguments), entry;
                    if (name === 'drawImage') entry = ['flame', args[1] / 256 + 4 * args[2] / 256, round(args[5]), round(args[6]), round(args[7]), round(args[8]),
                                                      fine(target.globalAlpha), target.globalCompositeOperation];
                    else if (name === 'fillRect') entry = ['band'].concat([fine(target.globalAlpha), target.fillStyle.from, target.fillStyle.stops], args.map(round));
                    else if (name === 'stroke') entry = ['stroke', fine(target.globalAlpha), target.strokeStyle, target.globalCompositeOperation, target.lineWidth];
                    else if (name === 'fill') entry = ['fill', fine(target.globalAlpha), target.fillStyle, target.globalCompositeOperation];
                    else if (name === 'arc') entry = ['spark', round(args[0]), round(args[1]), round(args[2]), fine(target.globalAlpha)];
                    else return own.apply(target, arguments);
                    log.push(entry);
                    return own.apply(target, arguments);
                };
            }, set: function (target, name, value) { target[name] = value; return true; }});
            between.log = function () { return log.splice(0); };
            return between;
        }
        function duels(show) { return (show.duels || []).map(function (one) { return [one.source, one.targets]; }); }

        // -- the numbers: where the flames stand and how they turn; the pack's flame
        found.shape = [SHOW.HOT_SHARES, SHOW.HOT_MS, SHOW.HOT_STAGGER, SHOW.HOT_FLAME_MS, SHOW.HOT_DIM, SHOW.HOT_EDGE,
                       [FLAME.loop, FLAME.durationMs, FLAME.pivot, FLAME.blend, FLAME.frames, FLAME.columns]];

        // -- a duel is played: what stands from its cue, what is heard, and what nothing more; answered; closed
        var show = opened(platesOf(50)), open = {}, first;
        take(show, modelOf(), 0);
        open.before = [keys(show), show.heard.slice()];
        take(show, modelOf(null, ['play', MINE, FOE]), 0);
        open.played = [keys(show), show.heard.splice(0), duels(show), show.front.standing.map(function (one) { return one.key; })];
        first = show.duels[0];
        show.draw();                                                         // the same model drawn again (a click, a resize)
        open.again = [keys(show), show.heard.slice(), show.duels[0] === first];
        take(show, modelOf(null, ['response', FOE]), 400);
        open.answered = [keys(show), show.heard.splice(0)];
        take(show, modelOf(null, ['result']), 900);
        open.closed = [keys(show), show.heard.splice(0), duels(show), show.front.standing.length];
        take(show, modelOf(null, ['result']), 1000);                        // the pause that holds the cue
        open.held = [keys(show), show.heard.slice()];
        take(show, modelOf(), 1100);
        open.after = [keys(show), show.heard.slice()];
        found.open = open;

        // -- frame by frame: the card of a duelist that stands at the top of the table (no room above it), the other at the
        //    same table; a bystander; the table's edge
        var frames = [], ages = [0, 160, 300, 350, 600, 700];
        show = opened(platesOf(50));
        take(show, modelOf(), 0);
        take(show, modelOf(null, ['play', MINE, FOE]), 0);
        show.front.images.flame = {};
        ages.forEach(function (age) {
            var mine = draw(show, 'hot:' + MINE, age), foe = draw(show, 'hot:' + FOE, age), by = draw(show, 'hot:dim:' + THIRD, age), edge = draw(show, 'hot:edge', age);
            frames.push([age, mine.filter(function (one) { return one[0] !== 'flame'; }), mine.filter(function (one) { return one[0] === 'flame'; }),
                         foe.filter(function (one) { return one[0] === 'flame'; }), by, edge.length, edge.slice(0, 2)]);
        });
        found.frames = frames;
        // where there IS room above the card: the flames stand on its top edge, rising above it
        show = opened(platesOf(300));
        take(show, modelOf(), 0);
        take(show, modelOf(null, ['play', MINE, FOE]), 0);
        show.front.images.flame = {};
        found.room = draw(show, 'hot:' + MINE, 0).filter(function (one) { return one[0] === 'flame'; });

        // -- a phone's page and a low one keep the two corners
        found.small = ['phone', 'low'].map(function (way) {
            var page;
            if (way === 'phone') globalThis.innerHeight = 390;           // laid out as a phone's: under 560 high
            else if (tall === undefined) delete globalThis.innerHeight; else globalThis.innerHeight = tall;
            page = opened(platesOf(50));
            take(page, modelOf(), 0);
            take(page, modelOf(null, ['play', MINE, FOE]), 0);
            if (way === 'low') page.state.low = true;
            page.front.images.flame = {};
            return [page.back.small(), page.state.low, draw(page, 'hot:' + MINE, 0).filter(function (one) { return one[0] === 'flame'; })];
        });
        if (tall === undefined) delete globalThis.innerHeight; else globalThis.innerHeight = tall;

        // -- where nothing may move -- 极速, the page's reduced motion, the dynamic field off --: all stands still
        found.calm = [['mode', 'fast'], ['moves', false], ['show', {ambient: false}]].map(function (way) {
            var calm = opened(platesOf(50));
            if (way[0] === 'mode') calm.client.show = {mode: way[1]};
            if (way[0] === 'moves') calm.page.moves = function () { return false; };
            if (way[0] === 'show') calm.client.show = way[1];
            take(calm, modelOf(), 0);
            take(calm, modelOf(null, ['play', MINE, FOE]), 0);
            calm.front.images.flame = {};
            return [calm.back.alive(), keys(calm).every(function (one) { return one[1]; }), JSON.stringify(draw(calm, 'hot:' + MINE, 0)) === JSON.stringify(draw(calm, 'hot:' + MINE, 700)),
                    draw(calm, 'hot:' + MINE, 0)];
        });

        // -- a card with marks on it and no room above its top (the top row of every table): the flames stand between the card's
        //    widest stretch of its top that no mark takes (a card of a desk's top row: over its picture, between its badges) and
        //    keep their size; where no stretch holds them (a phone's small card: its name under the whole of its top) they stand
        //    between the badges -- on a phone the two of them -- and end above the name; a badge not where its card keeps it
        //    bounds the stretch where it is, a name that stands low and a card without marks count for nothing.  The marks are
        //    measured once while the card and its plate are the same, again for a plate the page lays out anew
        var flamesOf = function (page) { return draw(page, 'hot:' + MINE, 0).filter(function (one) { return one[0] === 'flame'; }); };
        var placed = platesOf(50, 'small'), phone = opened(placed), asked;
        globalThis.innerHeight = 390;                                 // a phone's page: two flames
        take(phone, modelOf(), 0);
        take(phone, modelOf(null, ['play', MINE, FOE]), 0);
        phone.front.images.flame = {};
        asked = [placed[MINE].asks];                                   // the show asked for the card's three marks, once each
        draw(phone, 'hot:' + MINE, 300);
        asked.push(placed[MINE].asks);                                 // the same card and the same plate: not again
        placed[MINE] = platesOf(50, 'small')[MINE];                    // the page lays the card out anew
        draw(phone, 'hot:' + MINE, 600);
        asked.push(placed[MINE].asks);                                 // once each again
        found.marks = [[phone.hotFree(MINE, phone.cardBox(MINE), 2), flamesOf(phone), marksOf('small')], asked];
        if (TALL === undefined) delete globalThis.innerHeight; else globalThis.innerHeight = TALL;
        found.marks.push(['broad', 'row', 'plain', 'both at the left, the name low', 'no mark at all'].map(function (kind, at) {
            var shapes = [null, null, null,
                          {card: [104, 77], picture: [0, 1, 104, 21], marks: {'.sk-kingdom': [0.7, 5, 13, 11], '.sk-role': [15, 5, 13, 11], '.sk-plate-name': [3, 60, 98, 11]}},
                          {card: [104, 77], picture: [0, 1, 104, 21], marks: {}}];
            var desk = opened(platesOf(50, shapes[at] || kind));
            take(desk, modelOf(), 0);
            take(desk, modelOf(null, ['play', MINE, FOE]), 0);
            desk.front.images.flame = {};
            return [kind, desk.back.small(), desk.hotFree(MINE, desk.cardBox(MINE), 3), flamesOf(desk), marksOf(shapes[at] || kind)];
        }));

        // -- the table's edge under a weather: 大晴天 and 雨天 have half of it
        show = opened(platesOf(50));
        take(show, modelOf(), 0);
        take(show, modelOf(null, ['play', MINE, FOE]), 0);
        found.weather = [null, 'sandstorm', 'sunny', 'rain_dance', 'snowscape'].map(function (weather) {
            show.field = {weather: weather, terrain: null};
            return [weather, draw(show, 'hot:edge', 0)];
        });

        // -- the fallback: no picture of the flame in the pack, or one that could not be read: sparks; one still coming: nothing
        var thin = JSON.parse(JSON.stringify(pack));
        delete thin.r2.atlases.flame;
        found.fallback = [function (page) { page.front.kit = thin; }, function (page) { page.front.failed.flame = true; }, function (page) { delete page.front.images.flame; }].map(function (way) {
            var page = opened(platesOf(50));
            take(page, modelOf(), 0);
            take(page, modelOf(null, ['play', MINE, FOE]), 0);
            page.front.images.flame = {};
            way(page);
            return draw(page, 'hot:' + MINE, 160).filter(function (one) { return one[0] === 'flame' || one[0] === 'spark'; });
        });

        // -- a duel within a duel: the innermost is the one in focus; once it is over no use is open and nothing is in focus
        show = opened(platesOf(50));
        take(show, modelOf(), 0);
        take(show, modelOf(null, ['play', MINE, FOE]), 0);
        var within = [keys(show), show.heard.splice(0)];
        take(show, modelOf(null, ['play', THIRD, FOURTH]), 500);
        within.push(keys(show), show.heard.splice(0));
        take(show, modelOf(null, ['result']), 800);
        within.push(keys(show), show.heard.splice(0), duels(show), !!show.open);
        found.within = within;

        // -- a duelist that is down ends it; off the table; another game
        show = opened(platesOf(50));
        take(show, modelOf(), 0);
        take(show, modelOf(null, ['play', MINE, FOE]), 0);
        take(show, modelOf(function (model) { model.seats.forEach(function (seat) { if (seat.id === FOE) { seat.alive = false; seat.hp = 0; } }); }), 300);
        var ended = [keys(show), duels(show)];
        show.client.screen = 'setup';
        show.draw();
        ended.push(keys(show), duels(show));
        show.client.screen = 'game';
        show.client.game += 1;
        take(show, modelOf(), 400);                                         // another game: its first model is the baseline
        ended.push(keys(show));
        take(show, modelOf(null, ['play', MINE, FOE]), 500);
        ended.push(keys(show));
        found.ended = ended;

        // -- the way back: ``Show.duel2`` false, or a theme that has the first kit alone -- nothing stands and nothing is heard
        found.back = [function (page) { page.duel2 = false; }, function (page) { page.front.kit = {manifest: pack.manifest}; page.front.images = {}; }].map(function (way) {
            var page = opened(platesOf(50));
            way(page);
            take(page, modelOf(), 0);
            take(page, modelOf(null, ['play', MINE, FOE]), 0);
            return [page.secondDuel(), keys(page), page.heard.slice(), page.duels.length];
        });
        // what a card wears: nothing of the duel is a class (the state is the canvas's alone)
        found.worn = base.seats.map(function (seat) { return show.page.plateOf(seat.id).added.slice(); });
        delete globalThis.getComputedStyle;
        if (had === undefined) delete globalThis.document; else globalThis.document = had;
        return found;
    })();
    Object.keys(hotOut).forEach(function (key) { out['hot_' + key] = hotOut[key]; });

    // -- a game's FIRST model on a page (the spec's G01: a page that joins a game in progress, comes back to one, or looks on): the
    //    weather and the terrain that stand already are laid as they stand -- the field the show holds and the layers behind the
    //    cards --, and nothing is played for them; the model after, with the same field: the layers as they were; another field: as
    //    always; a cue the first model carries is not shown (it is the baseline); a first model without a field; off the table;
    //    another game; the first round's field; 极速, the page's reduced motion, the dynamic environment off.  A show of these
    //    pieces' own, told what it says to the canvas behind the cards and what it plays
    var laidOut = (function () {
        var found = {}, pack = input.kit, base = input.hot, seq = 0, had = globalThis.document;
        if (!base) return found;
        delete globalThis.document;                        // no page: the show is not told of touches
        var MINE = base.seats[0].id, FOE = base.seats[1].id;
        function opened(kit) {
            var page = {client: clientOf({}, []), nodes: {fxFront: canvasOf(948, 473, quiet)}, moves: function () { return true; }, flows: function () { return false; }};
            var show, played = [], said = [], set;
            page.plateOf = function () { return null; };
            show = new SHOW.Show(page);
            show.sounds.play = function (name) { played.push(name); return false; };
            show.came = function () { played.push('came'); };
            set = show.back.set;
            show.back.set = function (weather, terrain) { said.push([weather, terrain]); return set.call(this, weather, terrain); };
            show.client.fx = kit || pack;
            show.give(kit || pack);
            show.client.game = 1;
            show.front.fit();
            show.played = played;
            show.said = said;
            return show;
        }
        function take(show, weather, terrain, cue) {
            var model = JSON.parse(JSON.stringify(base)), field = [];
            model.seq += 1000 + (seq += 1);
            model.log = [];
            if (weather) field.push({id: 'weather', slot: 'weather', kind: weather});
            if (terrain) field.push({id: 'terrain', slot: 'terrain', kind: terrain});
            model.table = model.table || {};
            model.table.field = field;
            model.stage = cue ? {kind: 'play', text: '吕布使用【杀】', actor: MINE, cards: [{id: 'k1', kind: 'sha', name: '杀', red: false}], targets: [FOE], damage: false, name: '杀', line: '', lines: {}}
                : {kind: null, text: '', actor: null, cards: [], targets: [], damage: false, name: null, line: '', lines: {}};
            show.client.take({v: 1, kind: 'table', view: model});
            show.draw();
        }
        function read(show) {                // what stands of the field, what the canvas behind the cards was told, what is played
            return [show.field, show.back.layers.map(function (one) { return [one.slot, one.kind, one.at, one.going === undefined ? null : one.going]; }),
                    show.front.jobs.length, show.played.splice(0)];
        }
        // a page comes to a table where the rain and the electric terrain stand
        var show = opened();
        take(show, 'rain_dance', 'electric_terrain');
        found.join = read(show).concat([show.said.slice()]);
        take(show, 'rain_dance', 'electric_terrain');              // the model after: the same field
        found.same = read(show).concat([show.said.length]);
        take(show, 'sandstorm', 'electric_terrain');               // the weather changes: as always
        found.changed = read(show);
        // a page comes between two models of a 决斗-like cue: the cue the first model carries is not shown (it is the baseline), the field is
        show = opened();
        take(show, 'snowscape', null, true);
        found.cue = read(show).concat([show.duels.length, show.open]);
        // a page comes to a table with no field, and the weather comes with the model after
        show = opened();
        take(show, null, null);
        found.none = read(show);
        take(show, 'snowscape', null);
        found.arrival = read(show);
        // off the table, and another game whose first model has a field
        show = opened();
        take(show, 'rain_dance', null);
        show.client.screen = 'setup';
        show.draw();
        found.off = read(show);
        show.client.screen = 'game';
        show.client.game += 1;
        take(show, 'sandstorm', 'grassy_terrain');
        found.game = read(show);
        // the first round's field (``Show.field2`` false); 极速; the page's reduced motion; the dynamic environment off
        found.ways = [function (page) { page.client.show = {field2: false}; }, function (page) { page.client.show = {mode: 'fast'}; },
                      function (page) { page.page.moves = function () { return false; }; }, function (page) { page.client.show = {ambient: false} }].map(function (way) {
            var page = opened();
            way(page);
            take(page, 'rain_dance', 'psychic_terrain');
            return read(page).concat([page.state.mode, page.state.reduced, page.state.ambient]);
        });
        if (had === undefined) delete globalThis.document; else globalThis.document = had;
        return found;
    })();
    Object.keys(laidOut).forEach(function (key) { out['laid_' + key] = laidOut[key]; });
    delete globalThis.document;
    delete globalThis.getComputedStyle;
    // -- the ladder a slow page takes the second round's field down (the spec's 4.2: 低配依次关闭虚化与尘团、降低前景密度、降低远景密度、静态化循环),
    //    the cap on a canvas' pixels (控制 DPR 和画布像素总量), the caches of pictures (初始解码优先当前天气和在场状态 … 缓存以当前活跃集合为底线，
    //    回收不活跃资源 … 单独记录常驻角色图集数量), the frame a late picture asks for, and the chains of oval links where the pack's strip
    //    cannot be had (the spec's 6.1).  Nothing is awaited and no sound is made: a fake Image says what was asked for, and the pieces
    //    say when a picture comes
    var ladderOut = (function () {
        var found = {}, pack = input.kit, base = input.hot;
        if (!base || !pack.r2 || !pack.r2.textures) return {none: 'no second pack, or no model of a game asked for'};
        var DESK = [948, 473, 1240, 820], PHONE = [390, 560, 390, 844], widths = [globalThis.innerWidth, globalThis.innerHeight];
        var old = globalThis.Image, asked = [], wakes = 0, came = 0, at, from, was;
        function field(how, extra, kit) {
            globalThis.innerWidth = how[2];
            globalThis.innerHeight = how[3];
            return new SHOW.FieldFx(canvasOf(how[0], how[1], quiet), kit || pack, '/art/', state(extra || {}));
        }
        function sized(plan) {
            return {ground: plan.ground.map(function (one) { return [one.name, one.count]; }), air: plan.air.map(function (one) { return [one.name, one.part, one.count]; })};
        }
        /* a show of its own with the second pack; ``take(edit)`` gives it a model with rain and the grassy terrain on the table and
           nothing over the seats, unless ``edit`` says otherwise; ``flows(value)`` says whether the page is laid out as a phone's */
        function opened(kit) {
            var page = {client: clientOf({}, []), element: {addEventListener: function () {}, removeEventListener: function () {}},
                        nodes: {fxFront: canvasOf(948, 473, quiet), body: null}, moves: function () { return true; }, flows: function () { return flows; }};
            var flows = false, show = new SHOW.Show(page), seq = 0, model;
            page.plateOf = function () { return null; };
            show.client.fx = kit || pack;
            show.give(kit || pack);
            show.client.game = 1;
            show.front.fit();
            show.flows = function (value) { flows = value; };
            show.take = function (edit) {
                model = JSON.parse(JSON.stringify(base));
                model.seq += 1000 + (seq += 1);
                model.log = [];
                model.stage = {kind: null, text: '', actor: null, cards: [], targets: [], damage: false, name: null, line: '', lines: {}};
                model.table = model.table || {};
                model.table.field = [{id: 'weather', kind: 'rain_dance'}, {id: 'terrain', kind: 'grassy_terrain'}];
                model.seats.forEach(function (seat) { delete seat.environment; seat.states = []; });
                (edit || function () {})(model);
                show.client.take({v: 1, kind: 'table', view: model});
                show.draw();
                return model;
            };
            show.again = function () {                           /* the same model once more, as the page draws it after a resize or on coming back */
                show.client.take({v: 1, kind: 'table', view: model});
                show.draw();
            };
            return show;
        }
        /* frames until the window in the page's hand is judged (``Show.learn`` empties it): how many make one is for the page to say
           (``found.windows``) */
        function till(show, cost, real) {
            var count = 0;
            do { show.learn(cost, real); count += 1; } while (show.lens.length);
            return count;
        }
        function windows(show, cost, real, times) {
            for (at = 0; at < times; at += 1) till(show, cost, real);
        }
        /* the page's timers, held: what the show asks for is kept with its delay and nothing runs till ``fire`` lets the last one asked
           for; ``shut`` gives the page its own back */
        function clock() {
            var had = {setTimeout: globalThis.setTimeout, clearTimeout: globalThis.clearTimeout}, kept = [], taken = 0, last = {};
            globalThis.setTimeout = function (what, ms) { last = {what: what, ms: ms, on: true}; kept.push(last); return last; };
            globalThis.clearTimeout = function (one) { if (one && one.on) { one.on = false; taken += 1; } };
            return {ms: function () { return last.ms; }, ask: function () { return kept.length; }, taken: function () { return taken; },
                    fire: function () { var one = kept.filter(function (x) { return x.on; }).pop(); one.on = false; one.what(); },
                    shut: function () { globalThis.setTimeout = had.setTimeout; globalThis.clearTimeout = had.clearTimeout; }};
        }
        /* [the step, the quality, how many calm windows a step up asks, the calm ones counted, the step the page rose to, whether it waits] */
        function where(show) { return [show.state.step, show.state.quality, show.calmMost, show.calm, show.risen, !!show.probing]; }

        /* a fake Image: every picture asked for is kept, and the pieces say when one comes (``arrive``) or cannot be read (``fail``) */
        globalThis.Image = function () { asked.push(this); };
        function file(one) { return String(one.src).split('/').pop().replace('.png', ''); }
        function files() { return asked.slice(from).map(file); }
        function wanted(name) { return asked.filter(function (one) { return file(one) === name; }).pop(); }
        function arrive(name) { came += 1; wanted(name).onload(); }
        function fail(name) { came += 1; wanted(name).onerror(); }

        // the room a frame has at each step of the ladder, on a desk and on a phone
        found.rooms = [DESK, PHONE].map(function (how) {
            function rooms(extra) { var page = field(how, extra); return [page.room('ground'), page.room('air'), page.room('room')]; }
            var line = [0, 1, 2, 3, 4].map(function (step) {
                var page = field(how, {step: step});
                return [step, page.small(), [page.room('ground'), page.room('air'), page.room('room')], page.alive()];
            });
            line.push(['quality 0.75 at the first step', rooms({step: 0, quality: 0.75})]);
            line.push(['quality 0.5, three steps down', rooms({step: 3, quality: 0.5})]);
            line.push(['the fourth step, told to keep the first round\'s field', field(how, {step: 4, field2: false}).alive()]);
            line.push(['the fourth step in 极速', field(how, {step: 4, mode: 'fast'}).alive()]);
            return [how, line];
        });
        found.plans = [DESK, PHONE].map(function (how) {
            return [how, [0, 1, 2, 3, 4].map(function (step) {
                var page = field(how, {step: step});
                page.real = 1000;
                page.set('sandstorm', 'grassy_terrain');
                page.real = 2000;
                return [step, sized(page.plan(2000))];
            })];
        });
        found.thin = (function () {                      // what a page short of power was given before the ladder is its third step
            var page = field(DESK, {step: 3}), sand;
            page.real = 1000;
            page.set('sandstorm', null);
            page.real = 2000;
            sand = sized(page.plan(2000));
            page = field(DESK, {step: 3});
            page.real = 1000;
            page.set('snowscape', 'misty_terrain');
            page.real = 2000;
            return [sand, sized(page.plan(2000))];
        })();
        found.busy = [0, 1, 2, 3, 4].map(function (step) {
            var page = field(DESK, {step: step});
            page.real = 1000;
            page.set('sandstorm', null);
            var now = page.busy();
            page.real = 1500;
            return [step, page.alive(), now, page.busy()];
        });

        // how many frames make a window: ninety as the first round's page judges by, or -- where the second round's field is drawn -- as soon as
        // they have taken 1500 ms and are at least twelve (a page at seven frames a second must not wait twelve seconds for every step)
        found.windows = (function () {
            var mine = opened(), first = opened({manifest: {}}), line = [];
            [16.7, 40, 117, 200].forEach(function (real) { line.push([real, till(mine, 1, real), till(first, 1, real)]); });
            mine.state.field2 = false;
            line.push(['the second pack, told to keep the first round\'s field', till(mine, 1, 200)]);
            return line;
        })();

        // what a page learns of its frames: a window is judged by its middle frame and by what the show's own cost in the middle one
        found.learn = (function () {
            var mine = opened(), line = [], held = clock();
            function read(what) { line.push([what, mine.laddered()].concat(where(mine))); }
            mine.take();                                   /* at a table, with a game on it: a page that can be tried */
            read('a page as it starts');
            windows(mine, 1, 16.7, 7);
            read('seven windows on time, the show costing a millisecond a frame');
            till(mine, 1, 40);
            read('a late window (40 ms): one step down; the first round\'s own measure is untouched');
            till(mine, 8.1, 16.7);
            read('frames on time and the show a hair over the budget of a frame (8.1 ms): down all the same');
            till(mine, 8, 16.7);
            read('eight: at the budget, neither way');
            till(mine, 4, 16.7);
            read('four: neither calm nor over');
            windows(mine, 1, 40, 2);
            read('two late windows: the ladder\'s end, where nothing moves, and the page waits there');
            line.push(['…for as many milliseconds as five calm windows take at sixty frames a second', held.ms()]);
            held.fire();
            read('the wait is over: the step above is tried, and the page stands at a step it rose to');
            till(mine, 1, 40);
            read('late again at once: a failed climb, back at the end');
            line.push(['…and the next wait is twice as long (ms)', held.ms()]);
            held.fire();
            windows(mine, 1, 16.7, 5);
            read('the next try holds five calm windows: not one step up yet (ten are asked)');
            till(mine, 1, 40);
            read('…and a late window then: back at the end, but no failed climb -- five calm windows held');
            line.push(['…the wait is as it was (ms)', held.ms()]);
            held.fire();
            till(mine, 1, 40);
            held.fire();
            till(mine, 1, 40);
            held.fire();
            till(mine, 1, 40);
            held.fire();
            till(mine, 1, 40);
            read('four failed climbs one after the other: the wait is capped');
            line.push(['…(ms)', held.ms()]);
            held.fire();
            windows(mine, 1, 16.7, 79);
            read('the page has room again: seventy-nine calm windows at the step it rose to');
            till(mine, 1, 16.7);
            read('the eightieth: one step up');
            windows(mine, 1, 16.7, 80);
            read('eighty more: the next');
            windows(mine, 1, 16.7, 80);
            read('eighty more: the first step, the page still at a step it rose to');
            windows(mine, 1, 16.7, 159);
            read('at the first step it is not trusted yet');
            till(mine, 1, 16.7);
            read('held twice as long at the step it rose to: trusted again, and the calm a step up asks is halved');
            /* what a slide down that goes on costs: nothing -- a page is not counted step by step */
            mine = opened();
            mine.take();
            windows(mine, 1, 40, 4);
            read('another page, four late windows one after the other');
            line.push(['…its wait (ms)', held.ms()]);
            /* on time, and the show's own share of the frame well within its budget: so many windows in a row take the page one step up */
            windows(mine, 1, 4, 4);
            read('the show at four milliseconds: four calm windows, judged at the last step by hand');
            till(mine, 1, 4);
            read('the fifth: one step up');
            windows(mine, 1, 18.4, 4);
            read('four windows at 18.4 ms, the show cheap: calm');
            windows(mine, 1, 18.5, 1);
            read('one at 18.5: not calm -- the count begins again');
            windows(mine, 1, 4, 5);
            read('five calm: the step above');
            was = held.ask();
            /* not the second round's field that is drawn: the first round's own measure, as it always was */
            mine = opened();
            mine.take();
            mine.state.field2 = false;               /* after the model was read: the settings would set it back */
            read('told to keep the first round\'s field');
            windows(mine, 1, 40, 3);
            read('three late windows: no step, the first round\'s own measure gives way a quarter at a time');
            mine = opened({manifest: {}});
            mine.take();
            read('a theme with the first pack alone');
            windows(mine, 1, 40, 1);
            read('a late window');
            mine = opened();
            mine.take();
            mine.state.reduced = true;
            windows(mine, 1, 40, 4);
            read('a page that asked that nothing move: nothing is learned');
            line.push(['…and no timer was asked for by the three pages since', held.ask() - was]);
            mine.untimer();
            held.shut();
            return line;
        })();

        // the wait at the last step: off the table or hidden the step above is not tried; back at the table, or after a banner ended the wait,
        // the next model read sets it again; and the return to the same game and the same model lays the field again
        found.waits = (function () {
            var mine = opened(), line = [], held, had = globalThis.document, stood;
            function layers(show) { return show.back.layers.map(function (one) { return one.slot + ':' + one.kind; }).sort().join(','); }
            function read(what) { line.push([what, mine.state.step, mine.risen, !!mine.probing]); }
            mine.take();
            held = clock();
            windows(mine, 1, 40, 4);
            line.push(['four late windows: the end, and the wait (ms)'].concat(where(mine).slice(5), [held.ms()]));
            mine.again();
            line.push(['the same model read again as a page draws it after a resize: nothing anew, the wait as it was', mine.field, !!mine.probing, held.ask()]);
            mine.client.screen = 'lobby';
            held.fire();
            line.push(['the wait is over off the table: nothing is tried, the wait begins again (ms)'].concat(where(mine).slice(4), [held.ms()]));
            mine.client.screen = 'game';
            mine.again();
            line.push(['back at the same game while the wait stands: it is left as it is', mine.state.step, !!mine.probing, held.ask()]);
            mine.untimer();
            line.push(['a banner (or leaving the table) ends it with the show\'s other timers', mine.state.step, !!mine.probing, held.taken()]);
            mine.take();
            line.push(['…and the next model read at the table sets it again (ms)', mine.state.step, !!mine.probing, held.ms()]);
            /* off the table for good: the field is let go of with the rest; the same model, read again at the return, lays it as it stands */
            mine.quiet();
            line.push(['off the table: the wait ends with the show\'s other timers, and the weather and the terrain are let go of', mine.state.step, !!mine.probing, mine.field, mine.front.jobs.length]);
            mine.again();
            line.push(['…and back at the same game, the same model read again: the wait is set again (ms), the weather and the terrain are laid as they stand, '
                       + 'and nothing is played for them', mine.state.step, !!mine.probing, held.ms(), mine.field, layers(mine), mine.front.jobs.length]);
            mine.again();
            line.push(['…and drawn again from there, as after a resize: as it was', mine.field, layers(mine), mine.front.jobs.length, held.ask()]);
            globalThis.document = {hidden: true};
            held.fire();
            line.push(['hidden: nothing is tried, the wait begins again (ms)'].concat(where(mine).slice(4), [held.ms()]));
            globalThis.document = {hidden: false};
            held.fire();
            line.push(['seen again, the wait over: the step above is tried'].concat(where(mine)));
            if (had === undefined) delete globalThis.document; else globalThis.document = had;
            mine.dispose();
            line.push(['the page gone: no wait, and none asked for since', mine.state.step, !!mine.probing, held.ask()]);
            held.shut();
            return line;
        })();

        found.low = (function () {                        // a page short of power from the start begins one step down
            var mine = opened(), line = [];
            mine.take();
            line.push(['a page with room', mine.state.step, mine.state.low, mine.state.lowFrom]);
            mine.flows(true);
            mine.take();
            line.push(['laid out as a phone\'s from then on: one step down, once', mine.state.step, mine.state.low, mine.state.lowFrom]);
            mine.flows(false);
            mine.take();
            line.push(['roomy again: a page stays what it was found to be, and so does its step', mine.state.step, mine.state.low]);
            windows(mine, 1, 40, 2);
            line.push(['two late windows', mine.state.step, mine.calmMost]);
            mine = opened();
            windows(mine, 1, 40, 2);
            line.push(['another page, roomy, two late windows', mine.state.step, mine.state.low, mine.state.lowFrom]);
            mine.flows(true);
            mine.take();
            line.push(['…then laid out as a phone\'s: no step for that, it is further down already', mine.state.step, mine.state.lowFrom]);
            return line;
        })();

        // the pixels a canvas is drawn on: at most FX_CANVAS_MOST where the theme has the second pack, whatever the device's density
        found.fit = (function () {
            var density = globalThis.devicePixelRatio, line = [];
            function fitted(kit, width, height, quality, dpr) {
                var canvas = canvasOf(width, height, quiet), page = new SHOW.FieldFx(canvas, kit, '/art/', state({quality: quality}));
                globalThis.devicePixelRatio = dpr;
                page.fit();
                return [page.dpr, canvas.width, canvas.height, Math.round(canvas.width * canvas.height / 1000) / 1000];
            }
            var second = {manifest: {}, r2: {textures: {}}}, first = {manifest: {}};
            line.push([SHOW.FX_CANVAS_MOST, 'a desk\'s table, 948 by 473, density 2, the second pack', fitted(second, 948, 473, 1, 2)]);
            line.push(['the same without the second pack', fitted(first, 948, 473, 1, 2)]);
            line.push(['a window 1840 by 880, density 2, the second pack', fitted(second, 1840, 880, 1, 2)]);
            line.push(['the same without the second pack', fitted(first, 1840, 880, 1, 2)]);
            line.push(['1840 by 880, quality 0.75 (a pixel to a pixel, as the first round does)', fitted(second, 1840, 880, 0.75, 2)]);
            line.push(['2560 by 1440, density 1', fitted(second, 2560, 1440, 1, 1)]);
            line.push(['3840 by 2160, density 1: never under one', fitted(second, 3840, 2160, 1, 1)]);
            line.push(['a phone\'s table, 390 by 560, density 3', fitted(second, 390, 560, 1, 3)]);
            globalThis.devicePixelRatio = density;
            return line;
        })();

        /* a model's edit: spikes over AI1, AI3 chained (``edit`` on top) */
        function seat(edit) {
            return function (model) {
                model.seats.forEach(function (one) {
                    if (one.id === 'AI1') one.environment = [{id: SHOW.SLOT_KINDS.spikes, slot: SHOW.SLOT_KINDS.spikes, slot_name: '', kind: 'spikes', name: '', card: null,
                                                              text: '', setter: 'AI2', setter_name: '', target: 'AI1', turns: 2, tip: ''}];
                    if (one.id === 'AI3') one.states = [{id: 'chained'}];
                });
                (edit || function () {})(model);
            };
        }

        // the cache of the canvas over the table: what is in use stays; on a page that keeps twelve, the oldest that nothing uses goes
        found.front = (function () {
            var kit = {manifest: {}}, line = [], atlas = {durationMs: 400, frames: 12, columns: 4, frameWidth: 256, frameHeight: 256, blend: 'lighter'};
            var thin, kept, desk, count, here = came;
            wakes = 0;
            for (at = 1; at <= 23; at += 1) kit.manifest['p' + at] = Object.assign({file: 'art/p' + at + '.png'}, atlas);
            function page(low) {
                var fx = new SHOW.BattleFx(canvasOf(948, 473, quiet), kit, '/art/', state({low: low}));
                fx.onPicture = function () { wakes += 1; };
                return fx;
            }
            function order(fx) { return fx.order.slice(); }
            thin = page(true);
            thin.standing = [{key: 'slot:AI1:hazard:spikes', picture: 'spikes'}, {key: 'slot:AI2:hazard:spikes', picture: 'spikes'}, {key: 'hot:AI1', picture: 'flame'},
                             {key: 'bound:AI2', picture: 'chain_strip'}, {key: 'way:AI1'}];
            thin.jobs = [{effect: 'p1'}, {effect: 'sand_hit', sweep: 'p2'}, {text: '−1'}];
            line.push(['what is in use: the pictures of the jobs and of what stands; how many different ones what stands draws', thin.floor(), thin.resident()]);
            kept = page(true);
            kept.standing = [{key: 'a', picture: 'p3'}];
            kept.jobs = [{effect: 'p2'}];
            for (at = 1; at <= 13; at += 1) { kept.need('p' + at); arrive('p' + at); }
            line.push(['thirteen pictures came on a page that keeps twelve; p2 is played, p3 stands', order(kept), kept.floor()]);
            for (at = 14; at <= 20; at += 1) { kept.need('p' + at); arrive('p' + at); }
            line.push(['and seven more came', order(kept)]);
            kept.need('p2');
            kept.need('p3');
            kept.need('p21');
            arrive('p21');
            line.push(['p2 and p3 drawn from, then p21 came: the oldest that nothing uses goes', order(kept)]);
            kept.standing = order(kept).filter(function (name) { return name !== 'p2'; }).map(function (name, index) { return {key: 'k' + index, picture: name}; });
            kept.jobs = [{effect: 'p2'}];
            kept.need('p22');
            arrive('p22');
            line.push(['every picture in use, and another came: all stay', order(kept).length, Object.keys(kept.images).length]);
            kept.jobs = [];
            kept.standing = [{key: 'a', picture: 'p22'}];
            kept.need('p23');
            arrive('p23');
            line.push(['nothing uses the others any more, and one more came: twelve again, the oldest first', order(kept)]);
            count = asked.length;
            kept.need('p13');
            kept.need('p13');
            line.push(['p13, let go of above, is asked for again -- once for two asks -- and is not here meanwhile', asked.length - count, order(kept).length, !!kept.images.p13]);
            arrive('p13');
            line.push(['…and is here: the oldest that nothing uses went for it', order(kept)]);
            desk = page(false);
            for (at = 1; at <= 20; at += 1) { desk.need('p' + at); arrive('p' + at); }
            line.push(['a page with room keeps them all', order(desk).length]);
            kit.manifest.bad = Object.assign({file: 'art/bad.png'}, atlas);
            was = wakes;
            desk.need('bad');
            fail('bad');
            count = asked.length;
            desk.need('bad');
            line.push(['a picture that cannot be read: the show is asked for its frame all the same, and it is not asked for again', wakes - was, desk.failed.bad, desk.loading.bad, asked.length - count]);
            line.push(['every picture that came to these pages, and the one that could not be read, asked the show for a frame once', came - here, wakes]);
            return line;
        })();

        // the cache of the field: on a page short of power four pictures of the second pack at most, those of what stands aside
        found.pictures = (function () {
            var line = [], thin = field(DESK, {low: true}), desk = field(DESK, {low: false}), late, here = came;
            wakes = 0;
            function names(page) { return Object.keys(page.pictures).sort(); }
            function gone(page) {                // as ``draw`` does: a layer that began to go is let go 400 ms after
                page.layers = page.layers.filter(function (one) { return one.going === undefined || page.real - one.going < 400; });
            }
            thin.onPicture = desk.onPicture = function () { wakes += 1; };
            from = asked.length;
            thin.ask();
            line.push(['nothing stands: nothing is asked for', asked.length - from, thin.floor(), thin.pictureOrder]);
            from = asked.length;
            thin.real = 1000;
            thin.set('sunny_day', null);
            thin.ask();
            line.push(['the sun is set: its rays are asked for', files(), thin.floor()]);
            arrive('sun_rays');
            from = asked.length;
            thin.real = 2000;
            thin.set('rain_dance', 'grassy_terrain');
            thin.ask();
            arrive('rain_clouds');
            arrive('grass');
            line.push(['rain and grass, both here: three pictures', names(thin), thin.pictureOrder]);
            from = asked.length;
            thin.real = 3000;
            thin.set('snowscape', 'electric_terrain');
            thin.ask();
            line.push(['snow and the electric terrain set: their pictures are asked for', files()]);
            arrive('snowflakes');
            line.push(['the flakes are here: four pictures stay', names(thin), thin.pictureOrder]);
            arrive('electric_grid');
            line.push(['the grid is here, a fifth: the sun\'s rays, that nothing stands on, are let go of', names(thin), thin.pictureOrder, thin.asked.sun_rays]);
            from = asked.length;
            thin.real = 4000;
            thin.set('sunny_day', 'electric_terrain');
            thin.ask();
            line.push(['the sun again while the snow goes out: its rays are asked for again', files()]);
            arrive('sun_rays');
            line.push(['…and here: the rain\'s clouds are let go of, the snow\'s flakes stay while it goes', names(thin), thin.pictureOrder, thin.floor()]);
            thin.real = 4400;
            gone(thin);
            thin.ask();
            line.push(['the snow is gone: two pictures stand on nothing and stay till a fifth comes', names(thin), thin.pictureOrder, thin.floor()]);
            from = asked.length;
            thin.real = 5000;
            thin.set('sandstorm', 'psychic_terrain');
            thin.ask();
            line.push(['the sandstorm and the psychic terrain: dust and sigil are asked for', files()]);
            arrive('dust_cloud');
            arrive('psychic_sigil');
            line.push(['both here: the grass and the flakes, the oldest, are let go of', names(thin), thin.pictureOrder]);
            late = field(DESK, {low: true});
            late.onPicture = thin.onPicture;
            late.real = 1000;
            late.set('rain_dance', null);
            from = asked.length;
            was = wakes;
            late.ask();
            fail('rain_clouds');
            line.push(['the rain asked for, and its picture cannot be read: the show is asked for its frame all the same', asked.length - from, wakes - was, late.missed, names(late)]);
            from = asked.length;
            late.ask();
            line.push(['…and it is not asked for again', asked.length - from]);
            desk.real = 1000;
            desk.set('sunny_day', null);
            desk.ask();
            arrive('sun_rays');
            desk.real = 2000;
            desk.set('rain_dance', 'grassy_terrain');
            desk.ask();
            arrive('rain_clouds');
            arrive('grass');
            desk.real = 3000;
            desk.set('snowscape', 'electric_terrain');
            desk.ask();
            arrive('snowflakes');
            arrive('electric_grid');
            line.push(['a page with room: every picture stays', names(desk).length, desk.pictureOrder]);
            line.push(['every picture that came to these fields, and the one that could not be read, asked the show for a frame once', came - here, wakes]);
            return line;
        })();

        // what is asked for first on a page, and the frame a late picture asks for
        found.first = (function () {
            var mine = opened(), line = [], count;
            mine.front.onPicture = function () { wakes += 1; };       // what the canvas over the table is told by its constructor: the show is asked for a frame
            from = asked.length;
            mine.take(seat());
            line.push(['the first model: rain, the grassy terrain, spikes over AI1, AI3 chained -- the weather\'s pictures, then what stands, then the kit\'s common four', files()]);
            count = asked.length;
            mine.take(seat());
            line.push(['the second model: nothing is asked for again', asked.length - count]);
            mine.front.set(pack, '/art/');                    // the cache of the canvas over the table was emptied
            from = asked.length;
            mine.take(seat());
            line.push(['…what stands asks again as the next model is read; the weather\'s pictures are the field\'s own and stay', files()]);
            wakes = 0;
            arrive('chain_strip');
            arrive('spikes');
            line.push(['two pictures came: a frame is asked for at each', wakes]);
            mine.give(pack);                                   // the show is given the kit anew (another theme's came and went)
            from = asked.length;
            mine.take(seat());
            line.push(['the show given the kit anew: the standing pictures, then the four common ones, again; the weather\'s pictures are the field\'s own and are still here', files()]);
            count = asked.length;
            mine.take(seat());
            line.push(['and once only', asked.length - count]);
            return line;
        })();
        // a canvas that waited for a picture asks the show for a frame when it comes, and when it is known not to come: both canvases are
        // told so by the show's constructor
        found.wake = (function () {
            var mine = opened(), line = [], wake = mine.wake;
            mine.wake = function () { wakes += 1; return wake.apply(this, arguments); };
            wakes = 0;
            mine.front.came();
            mine.back.came();
            line.push(['the canvas over the table and the field each say a picture came', wakes]);
            wakes = 0;
            mine.take(seat());
            line.push(['a model drawn asks for a frame of its own', wakes]);
            return line;
        })();

        // what a probe of the page reads off its element
        found.data = (function () {
            var had = globalThis.document, line = [];
            globalThis.document = {addEventListener: function () {}};
            try {
                var mine = opened(), attribute = [];
                mine.page.element.setAttribute = function (name, value) { attribute.push([name, value]); };
                mine.take(seat());
                line.push(['after the first model, the strip not here yet', attribute[attribute.length - 1][0], JSON.parse(attribute[attribute.length - 1][1])]);
                arrive('chain_strip');
                mine.state.step = 3;
                mine.take(seat());
                line.push(['the strip here, three steps down', JSON.parse(attribute[attribute.length - 1][1])]);
                mine.state.step = 4;
                mine.take(seat());
                line.push(['the last step: nothing moves, and the page waits there for the step above', JSON.parse(attribute[attribute.length - 1][1])]);
                mine.untimer();
            } finally {
                if (had === undefined) delete globalThis.document; else globalThis.document = had;
            }
            return line;
        })();

        // the chains where the pack's strip cannot be had: the same two strips, of oval links of the page's own
        found.links = (function () {
            var line = [], kit = linked.front.kit, log = [], held = {strokeStyle: '', lineWidth: 1, globalAlpha: 1};
            var ctx = new Proxy({}, {get: function (target, name) {
                if (name in held) return held[name];
                return function () { log.push([String(name)].concat([].map.call(arguments, function (value) { return typeof value === 'number' ? Math.round(value * 100) / 100 : value; }))); };
            }, set: function (target, name, value) {
                held[name] = value;
                if (name === 'strokeStyle') log.push(['ink', value]);
                if (name === 'lineWidth') log.push(['width', value]);
                return true;
            }});
            function count(list) { return list.reduce(function (found, one) { found[one] = (found[one] || 0) + 1; return found; }, {}); }
            function drawn() {
                var entry, links, inks;
                linked.front.standing = [];
                linked.standing({seats: [{id: 'AI1', states: [{id: 'chained'}]}, {id: 'AI3', states: [{id: 'chained'}]}]});
                entry = linked.front.standing[0] || {};
                log.length = 0;
                held.globalAlpha = 1;
                linked.front.ctx = ctx;
                linked.front.draw(2200);
                linked.front.ctx = context;
                links = log.filter(function (one) { return one[0] === 'ellipse'; });
                inks = count(log.filter(function (one) { return one[0] === 'ink'; }).map(function (one) { return one[1]; }));
                return {keys: linked.front.standing.map(function (one) { return one.key; }), picture: entry.picture, still: entry.still, alpha: held.globalAlpha,
                        tiles: log.filter(function (one) { return one[0] === 'drawImage'; }).length, links: links.length, first: links.slice(0, 4), last: links.slice(-2),
                        inks: inks, strokes: log.filter(function (one) { return one[0] === 'stroke'; }).length,
                        clips: log.filter(function (one) { return one[0] === 'clip'; }).length,
                        widths: log.filter(function (one) { return one[0] === 'width'; }).slice(0, 4)};
            }
            linked.front.failed = {};
            linked.front.loading = {};
            linked.front.images.chain_strip = {};
            line.push(['the pack\'s strip here', drawn()]);
            delete linked.front.images.chain_strip;
            linked.front.loading.chain_strip = {};
            line.push(['the strip on its way: nothing yet', drawn()]);
            linked.front.loading = {};
            linked.front.failed.chain_strip = true;
            line.push(['the strip cannot be read: links of the page\'s own', drawn()]);
            linked.front.set({manifest: kit.manifest, r2: {atlases: kit.r2.atlases}}, '/art/');
            line.push(['a catalog without the strip: links all the same', drawn()]);
            linked.front.set({manifest: kit.manifest}, '/art/');
            line.push(['a theme with the first pack alone: nothing stands for the chains', drawn()]);
            linked.front.set(kit, '/art/');
            linked.front.standing = [];
            return line;
        })();

        globalThis.Image = old;
        globalThis.innerWidth = widths[0];
        globalThis.innerHeight = widths[1];
        return found;
    })();
    Object.keys(ladderOut).forEach(function (key) { out['ladder_' + key] = ladderOut[key]; });

    // -- the three ways back to the first round are the page's switches (the spec's 1: 保留旧开关，可分模块回退): what the page reads and keeps
    //    for a theme with the second pack and for one without; and a show of its own under the switches -- the field back to the first round
    //    takes the loops with it, the hazards and auras of the seats and the hot-blood state have their gate shut, what stands is read
    //    again and one frame more is asked for.  No sound is made here: what is wanted under the table is read off the engine
    var waysOut = (function () {
        var found = {}, pack = input.kit, base = input.hot;
        if (!base || !pack.r2 || !pack.r2.sfx) return {none: 'no second pack, or no model of a game asked for'};
        var has = function (client) { var reading = PokeShark.readShow(client); return ['second' in reading, reading.second === true]; };
        found.page = (function () {                     // what the page keeps and reads
            var held = {}, line = [], first = clientOf(held, []), alone = clientOf({}, []), again;
            line.push(['a client before the form came', has(first), 'field2' in first.show]);
            first.setShow('field2', false);                                     // not a setting before the pack is known: nothing is written
            line.push(['the key is not a setting yet', 'field2' in first.show, JSON.parse(JSON.stringify(held))]);
            first.fx = pack;                                                    // the form came: the theme has the second pack
            first.secondSettings();
            line.push(['the theme has the second pack: all four on where nothing was kept', has(first), PokeShark.readShow(first), JSON.parse(JSON.stringify(held))]);
            [['field2', false], ['seats2', false], ['duel2', false], ['chain2', false], ['field2', false]].forEach(function (one) { first.setShow(one[0], one[1]); });
            line.push(['the four turned off (the first once more: nothing is written again)', PokeShark.readShow(first), JSON.parse(JSON.stringify(held))]);
            first.setShow('seats2', true);
            line.push(['the hazards and auras on again', PokeShark.readShow(first).seats2, JSON.parse(JSON.stringify(held))]);
            again = clientOf(JSON.parse(JSON.stringify(held)), []);
            again.fx = pack;
            again.secondSettings();
            line.push(['another page of the same browser, after the form came', PokeShark.readShow(again)]);
            alone.setShow('field2', false);
            line.push(['a theme with the first pack alone: no such switches', has(alone), 'field2' in alone.show]);
            return line;
        })();
        found.show = (function () {                     // a show under the three switches
            var page = {client: clientOf({}, []), element: {addEventListener: function () {}, removeEventListener: function () {}},
                        nodes: {fxFront: canvasOf(948, 473, quiet), body: null}, moves: function () { return true; }, flows: function () { return false; }};
            var mine = new SHOW.Show(page), line = [], model, seq = 0, wakes = 0, wake = mine.wake;
            page.plateOf = function () { return null; };
            mine.client.fx = pack;
            mine.give(pack);
            mine.client.game = 1;
            mine.front.fit();
            mine.wake = function () { wakes += 1; return wake.apply(this, arguments); };
            model = JSON.parse(JSON.stringify(base));
            model.log = [];
            model.stage = {kind: null, text: '', actor: null, cards: [], targets: [], damage: false, name: null, line: '', lines: {}};
            model.table = model.table || {};
            model.seats.forEach(function (seat) { delete seat.environment; seat.states = []; });
            function take(weather, terrain) {
                model.seq += 1000 + (seq += 1);
                model.table.field = [].concat(weather ? [{id: 'weather', kind: weather}] : [], terrain ? [{id: 'terrain', kind: terrain}] : []);
                mine.client.take({v: 1, kind: 'table', view: JSON.parse(JSON.stringify(model))});
                mine.draw();
            }
            function read(what) {
                line.push([what, [mine.state.field2, mine.state.seats2, mine.state.duel2, mine.state.chain2], [mine.back.second(), mine.secondSeats(), mine.secondDuel()],
                           JSON.parse(JSON.stringify(mine.sounds.wanted)), mine.field, wakes,
                           mine.back.layers.map(function (one) { return one.slot + ':' + one.kind + (one.texture ? '/' + one.texture : ''); })]);
                wakes = 0;
            }
            take('rain_dance', 'electric_terrain');
            read('the second round, all four on');
            mine.client.show = {field2: false};
            take('rain_dance', 'electric_terrain');
            read('the field back to the first round');
            mine.client.show = {field2: true, seats2: false};
            take('rain_dance', 'electric_terrain');
            read('the field on again, the hazards and auras back');
            mine.client.show = {seats2: false, duel2: false};
            take('rain_dance', 'electric_terrain');
            read('the hot-blood state back too');
            mine.client.show = {duel2: false, chain2: false};
            take('rain_dance', 'electric_terrain');
            read('the chain back to the first round');
            mine.client.show = {};
            take('rain_dance', 'electric_terrain');
            read('all four on again');
            return line;
        })();
        return found;
    })();
    Object.keys(waysOut).forEach(function (key) { out['ways_' + key] = waysOut[key]; });

    // -- 简易版 turns the show off (PENDING 170): the page that draws every card as words asks for no frame -- the canvases
    //    emptied, the loops ended, no motion of the show's own on the cards -- and the show comes back whole when it goes off
    var simpleOut = (function () {
        var found = {}, pack = input.kit, base = input.hot, line = [], flags = {}, model, seq = 0;
        if (!base || !pack.r2) return {none: 'no second pack, or no model of a game asked for'};
        var element = {addEventListener: function () {}, removeEventListener: function () {},
                       classList: {contains: function () { return false; }, toggle: function (key, on) { flags[key] = !!on; }}};
        var page = {client: clientOf({}, []), element: element, nodes: {fxFront: canvasOf(948, 473, quiet), body: null},
                    moves: function () { return true; }, flows: function () { return false; }};
        var mine = new SHOW.Show(page);
        page.plateOf = function () { return null; };
        mine.client.fx = pack;
        mine.give(pack);
        mine.client.game = 1;
        mine.front.fit();
        model = JSON.parse(JSON.stringify(base));
        model.log = [];
        model.stage = {kind: null, text: '', actor: null, cards: [], targets: [], damage: false, name: null, line: '', lines: {}};
        model.table = model.table || {};
        model.seats.forEach(function (seat) { delete seat.environment; seat.states = []; });
        function take(weather, terrain) {
            model.seq += 1000 + (seq += 1);
            model.table.field = [].concat(weather ? [{id: 'weather', kind: weather}] : [], terrain ? [{id: 'terrain', kind: terrain}] : []);
            mine.client.take({v: 1, kind: 'table', view: JSON.parse(JSON.stringify(model))});
            mine.draw();
            mine.real += 1500;
            mine.time += 1500;
            mine.back.real += 1500;
            mine.back.time += 1500;                             /* the clock runs on between the takes -- the field keeps its own
                                                                   (``set`` reads it): what leaves is gone by the next read */
        }
        function read(what) {
            line.push([what, mine.live(), mine.front.jobs.length, mine.front.standing.length,
                       mine.back.layers.map(function (one) { return one.slot + ':' + one.kind; }),
                       JSON.parse(JSON.stringify(mine.sounds.wanted)), flags['has-fx']]);
        }
        take('rain_dance', 'electric_terrain');
        read('the show on');
        mine.client.simple = true;
        take('rain_dance', 'electric_terrain');
        read('简易版 on: the show off');
        mine.client.simple = false;
        take('rain_dance', 'electric_terrain');
        read('简易版 off: the show back');
        found.show = line;
        return found;
    })();
    Object.keys(simpleOut).forEach(function (key) { out['simple_' + key] = simpleOut[key]; });

    // -- the system's 「减少动态」 said while the page waits (PENDING 178): the query's change reads the settings again at
    //    once -- the state, the loops and the card motion follow without a model coming --, and the listener goes when the
    //    show does (``dispose``)
    var motionOut = (function () {
        var found = {}, pack = input.kit, base = input.hot, line = [], flags = {}, queries = {}, model, seq = 0;
        var hadMedia = globalThis.matchMedia;
        if (!base || !pack.r2) return {none: 'no second pack, or no model of a game asked for'};
        globalThis.matchMedia = function (query) {
            return queries[query] || (queries[query] = {matches: false, listeners: [],
                addEventListener: function (kind, fn) { this.listeners.push(fn); },
                removeEventListener: function (kind, fn) { this.listeners = this.listeners.filter(function (one) { return one !== fn; }); },
                fire: function () { this.listeners.slice().forEach(function (fn) { fn({}); }); }});
        };
        try {
            var element = {addEventListener: function () {}, removeEventListener: function () {},
                           classList: {contains: function () { return false; }, toggle: function (key, on) { flags[key] = !!on; }}};
            var page = {client: clientOf({}, []), element: element, nodes: {fxFront: canvasOf(948, 473, quiet), body: null},
                        moves: function () { return !queries['(prefers-reduced-motion: reduce)'].matches; }, flows: function () { return false; }};
            var mine = new SHOW.Show(page);
            page.plateOf = function () { return null; };
            mine.client.fx = pack;
            mine.give(pack);
            mine.client.game = 1;
            mine.front.fit();
            model = JSON.parse(JSON.stringify(base));
            model.log = [];
            model.stage = {kind: null, text: '', actor: null, cards: [], targets: [], damage: false, name: null, line: '', lines: {}};
            model.table = model.table || {};
            model.seats.forEach(function (seat) { delete seat.environment; seat.states = []; });
            function take(weather, terrain) {
                model.seq += 1000 + (seq += 1);
                model.table.field = [].concat(weather ? [{id: 'weather', kind: weather}] : [], terrain ? [{id: 'terrain', kind: terrain}] : []);
                mine.client.take({v: 1, kind: 'table', view: JSON.parse(JSON.stringify(model))});
                mine.draw();
                mine.real += 1500;
                mine.time += 1500;
                mine.back.real += 1500;
                mine.back.time += 1500;                         /* the clock runs on between the takes (the field keeps its own) */
            }
            var query = queries['(prefers-reduced-motion: reduce)'];
            take('rain_dance', 'electric_terrain');
            line.push(['the show listens to the query, and moves', query.listeners.length, mine.state.reduced, flags['has-fx'],
                       JSON.parse(JSON.stringify(mine.sounds.wanted))]);
            query.matches = true;
            query.fire();
            line.push(['the system asks that nothing move, no model came', mine.state.reduced, flags['has-fx'],
                       JSON.parse(JSON.stringify(mine.sounds.wanted))]);
            query.matches = false;
            query.fire();
            line.push(['it allows motion again', mine.state.reduced, flags['has-fx'],
                       JSON.parse(JSON.stringify(mine.sounds.wanted))]);
            mine.dispose();
            line.push(['disposed: the listener went with the show', query.listeners.length]);
            found.show = line;
        } finally {
            if (hadMedia === undefined) delete globalThis.matchMedia; else globalThis.matchMedia = hadMedia;
        }
        return found;
    })();
    Object.keys(motionOut).forEach(function (key) { out['motion_' + key] = motionOut[key]; });

    // -- the second round's loops (the spec's 6.1; F01: 天气重复音; G01: 离桌清理) over a fake WebAudio that says every source it is asked
    //    for, every gain it is told and when each voice stops, with a clock that stands still: under the table the weather's own sound
    //    and the terrain's, each at most one voice; none before the page is let out and nothing held over; the same virtual weather
    //    does not begin again; let out by the browser and let in again; mute and the dynamic environment; a sound the pack lacks or
    //    that cannot be read; and the show of these pieces, fed models whose table has a weather and a terrain -- a game's first
    //    model on the page among them.  Awaited by the end of these pieces
    var loopsOut = (function () {
        var found = {}, pack = input.kit, base = input.hot, cannot = null, lines, walk;
        var had = {audio: globalThis.AudioContext, fetch: globalThis.fetch}, round = function (value) { return Math.round(value * 1000) / 1000; };
        if (!base || !pack.r2 || !pack.r2.sfx) return Promise.resolve({none: 'no second pack, or no model of a game asked for'});      /* these pieces are awaited: a promise always */
        function audio() {                                      // a context that says what it is asked; ``cannot``: the sound it cannot read
            var me = {state: 'suspended', currentTime: 0, destination: {}, sources: [], gains: [], reads: [], bad: cannot || null, log: []};
            me.resume = function () { me.state = 'running'; return Promise.resolve(); };
            me.close = function () { me.state = 'closed'; return Promise.resolve(); };
            me.decodeAudioData = function (data, ok) { me.reads.push(data.name); ok(me.bad === data.name ? null : {name: data.name, duration: 8}); };
            me.createBufferSource = function () {
                var source = {loop: false, buffer: null, started: 0, stopped: null, connect: function (node) { source.to = node; node.from = source; }};
                source.start = function () { source.started += 1; me.log.push(['start', source.buffer.name]); };
                source.stop = function (when) { source.stopped = when; me.log.push(['stop', source.buffer.name]); };
                me.sources.push(source);
                return source;
            };
            me.createGain = function () {
                var gain = {connect: function (node) { gain.to = node; }, from: null};
                gain.log = [];
                gain.gain = {value: 1,                               // as an AudioParam keeps its value on the param
                    setValueAtTime: function (value, at) { gain.log.push(['set', value, at]); this.value = value; },
                    linearRampToValueAtTime: function (value, at) { gain.log.push(['ramp', value, at]); this.value = value; },
                    cancelScheduledValues: function (at) { gain.log.push(['cancel', at]); }
                };
                me.gains.push(gain);
                return gain;
            };
            return me;
        }
        globalThis.fetch = function (url) {                    // every sound is there, and is named by its address
            return Promise.resolve({arrayBuffer: function () { return Promise.resolve({name: url.split('/').pop()}); }});
        };
        globalThis.AudioContext = function () { return audio(); };
        function settled() {                                     // till every promise of the engine has come in
            return new Promise(function (done) { setImmediate(function () { setImmediate(done); }); });
        }
        function state(sound) {                                // what sounds: [the voices, the sources -- name, how many times started, when stopped, whether it loops --]
            return [['weather', 'terrain'].map(function (role) {
                var one = sound.looped[role];
                return one ? one.name : (sound.coming[role] ? sound.coming[role] + ' (coming)' : '-');
            }), sound.context ? sound.context.sources.map(function (one) {
                return [one.buffer.name, one.started, one.stopped === null ? null : round(one.stopped), one.loop];
            }) : null];
        }
        function schedule(context) {                           // what each gain was told since this was last read, in order, under its sound's name
            return context.gains.filter(function (one) { return one.log.length; }).map(function (one) {
                return [one.from.buffer.name, one.log.splice(0).map(function (line) {
                    return line.map(function (value) { return typeof value === 'number' ? round(value) : value; });
                })];
            });
        }
        function sounding(context) {                            // the sources of a context that may sound now: started and not stopped
            return context.sources.filter(function (one) { return one.started && one.stopped === null; }).map(function (one) { return one.buffer.name; });
        }
        function alive(sound) {                                // what may sound now in the sound's context
            return sound.context ? sounding(sound.context) : [];
        }
        walk = async function () {
            var sound = new SHOW.FxSounds('/art/', pack), first, second, third, thin;
            sound.state = {mute: false, ambient: true};
            found.shape = [SHOW.FX_LOOP_FADE, SHOW.FX_LOOP_GAIN, SHOW.LOOP_OF];
            found.files = ['amb_rain', 'amb_wind_sand', 'amb_wind_snow', 'amb_electric'].map(function (name) {
                var file = pack.r2.sfx[name];
                return [name, file.file, file.durationMs, file.loop];
            });
            lines = [];
            sound.loops({weather: 'rain_dance', terrain: 'electric_terrain'});        // wanted before the page is let out
            await settled();
            lines.push(['wanted before the page is touched', state(sound), sound.wanted]);
            sound.state.mute = true;
            sound.unlock();                                                          // a touch while muted: no context
            sound.state.mute = false;
            lines.push(['a touch while the page is muted', state(sound), sound.context]);
            sound.unlock();                                                          // the first touch: what is wanted NOW begins
            await settled();
            lines.push(['the first touch', state(sound), schedule(sound.context)]);
            first = sound.looped.weather.source;
            third = sound.looped.terrain.source;
            found.first = {loop: first.loop, through: !!first.to, to: !!first.to && first.to.to === sound.context.destination};
            for (var at = 0; at < 20; at += 1) sound.loops({weather: 'rain_dance', terrain: 'electric_terrain'});
            await settled();
            lines.push(['the same field said 20 times', state(sound), first === sound.looped.weather.source, third === sound.looped.terrain.source]);
            sound.loops({weather: 'rainy', terrain: 'electric_terrain'});             // the other real weather of the same virtual one
            await settled();
            lines.push(['雨天 for 乞雨: the same virtual weather', state(sound), first === sound.looped.weather.source]);
            sound.loops({weather: 'sandstorm', terrain: null});                       // another weather, and no terrain
            for (at = 0; at < 5; at += 1) sound.again();                              // read again while it is coming
            await settled();
            second = sound.looped.weather.source;
            lines.push(['the sandstorm, and no terrain; read five times while coming', state(sound), schedule(sound.context), alive(sound),
                        sound.context.reads.slice()]);
            sound.state.mute = true;
            sound.again();
            await settled();
            lines.push(['muted', state(sound), schedule(sound.context), alive(sound)]);
            sound.state.mute = false;
            sound.again();
            await settled();
            lines.push(['unmuted', state(sound), schedule(sound.context), alive(sound)]);
            sound.state.ambient = false;
            sound.again();
            await settled();
            lines.push(['the dynamic environment off', state(sound), alive(sound)]);
            sound.state.ambient = true;
            sound.again();
            await settled();
            lines.push(['the dynamic environment on', state(sound), alive(sound)]);
            sound.loops({weather: 'sunny_day', terrain: 'grassy_terrain'});           // 大晴天 and 青草: the pack has no loop of either
            sound.loops({weather: 'snowscape', terrain: null});
            sound.loops(null);                                                       // ... and off the table before its sound is read
            await settled();
            lines.push(['the snow, and off the table before its sound is read', state(sound), alive(sound)]);
            sound.loops({weather: 'snowscape', terrain: null});
            await settled();
            lines.push(['the snow again', state(sound), alive(sound)]);
            sound.loops({weather: 'rain_dance', terrain: null});
            await settled();
            sound.context.state = 'suspended';                                       // the browser lets the page out (it is in the background)
            sound.loops({weather: 'snowscape', terrain: 'electric_terrain'});         // and a model that came meanwhile
            lines.push(['let out: the context suspended, another weather came', state(sound), sound.wanted]);
            sound.unlock();                                                          // a touch when the page is back
            await settled();
            lines.push(['let in again by a touch', state(sound), sound.context.state, alive(sound)]);
            sound.close();
            lines.push(['closed', state(sound), sound.context, sound.wanted]);
            found.walk = lines;
            // a sound that cannot be read, and one the pack lacks: nothing sounds for it, the rest does
            found.cannot = await (async function () {
                var page = new SHOW.FxSounds('/art/', pack), line;
                page.state = {mute: false, ambient: true};
                cannot = 'amb_electric.wav';
                page.unlock();
                page.loops({weather: 'rain_dance', terrain: 'electric_terrain'});
                await settled();
                line = [['the electric terrain cannot be read', state(page), page.context.reads.slice(), alive(page)]];
                page.close();
                cannot = null;
                return line;
            })();
            found.lacking = await (async function () {          // a sound the pack lacks: nothing sounds for it; the kit changes: read again
                var page, line;
                thin = JSON.parse(JSON.stringify(pack));
                delete thin.r2.sfx.amb_wind_snow;
                page = new SHOW.FxSounds('/art/', thin);
                page.state = {mute: false, ambient: true};
                page.unlock();
                page.loops({weather: 'snowscape', terrain: null});
                await settled();
                line = [['the pack has no sound of the snow', state(page), page.context.reads.slice()]];
                page.set(pack, '/art/');
                await settled();
                line.push(['the kit that has it: the snow sounds, said by no one', state(page)]);
                page.loops({weather: 'sandstorm', terrain: null});
                await settled();
                line.push(['then the sandstorm', state(page)]);
                page.close();
                return line;
            })();
            // the show: a game's first model on the page says the loops as it lays the field; the page's mute and the dynamic environment;
            // 极速 and reduced motion end them (PENDING 177); off the table; another game; disposed
            found.show = await (async function () {
                var page = {client: clientOf({}, []), element: {addEventListener: function () {}, removeEventListener: function () {}},
                            nodes: {fxFront: canvasOf(948, 473, quiet), body: null}, moves: function () { return true; }, flows: function () { return false; }};
                var mine = new SHOW.Show(page), line = [], model, seq = 0, first, context;
                page.plateOf = function () { return null; };
                mine.client.fx = pack;
                mine.give(pack);
                mine.client.game = 1;
                mine.front.fit();
                model = JSON.parse(JSON.stringify(base));
                model.log = [];
                model.stage = {kind: null, text: '', actor: null, cards: [], targets: [], damage: false, name: null, line: '', lines: {}};
                model.table = model.table || {};
                model.seats.forEach(function (seat) { delete seat.environment; seat.states = []; });
                function take(weather, terrain) {
                    model.seq += 1000 + (seq += 1);
                    model.table.field = [].concat(weather ? [{id: 'weather', kind: weather}] : [], terrain ? [{id: 'terrain', kind: terrain}] : []);
                    mine.client.take({v: 1, kind: 'table', view: JSON.parse(JSON.stringify(model))});
                    mine.draw();
                }
                take('rain_dance', 'electric_terrain');                              // the game's first model on this page
                await settled();
                line.push(['the first model, with the rain and the electric terrain; the page never touched', state(mine.sounds), mine.sounds.wanted, mine.field]);
                mine.sounds.unlock();
                await settled();
                line.push(['the first touch', state(mine.sounds), schedule(mine.sounds.context)]);
                first = mine.sounds.looped.weather.source;
                take('rainy', 'electric_terrain');
                await settled();
                line.push(['another model: 雨天 for 乞雨, the same virtual weather', state(mine.sounds), first === mine.sounds.looped.weather.source]);
                mine.client.show = {mute: true};
                take('rainy', 'electric_terrain');
                await settled();
                line.push(['muted in the settings of the show', state(mine.sounds), alive(mine.sounds)]);
                mine.client.show = {ambient: false};
                take('rainy', 'electric_terrain');
                await settled();
                line.push(['unmuted, the dynamic environment off', state(mine.sounds), alive(mine.sounds)]);
                take('sandstorm', null);
                await settled();
                line.push(['the sandstorm, and no terrain; the dynamic environment still off', state(mine.sounds), mine.field, alive(mine.sounds)]);
                mine.client.show = {mode: 'fast'};
                take('sandstorm', null);
                await settled();
                line.push(['the dynamic environment on again, 极速', state(mine.sounds), schedule(mine.sounds.context), mine.state.mode]);
                mine.page.moves = function () { return false; };
                take('sandstorm', null);
                await settled();
                line.push(['the page asks that nothing move', state(mine.sounds), alive(mine.sounds), mine.state.reduced]);
                mine.client.show = {mode: 'standard'};
                mine.page.moves = function () { return true; };
                mine.client.screen = 'setup';
                mine.draw();
                await settled();
                line.push(['off the table', state(mine.sounds), mine.sounds.wanted, mine.field, alive(mine.sounds)]);
                mine.client.screen = 'game';
                mine.client.game += 1;
                take('sandstorm', 'grassy_terrain');                                 // another game, whose first model has the sandstorm
                await settled();
                line.push(['another game: its first model', state(mine.sounds), schedule(mine.sounds.context), mine.field]);
                context = mine.sounds.context;
                mine.dispose();
                line.push(['disposed', state(mine.sounds), mine.sounds.context, mine.sounds.wanted, sounding(context), context.state]);
                return line;
            })();
            // thirty models after one another, each drawn twice: the weather changes from one to the next, the terrain now and then; a
            // voice begins for a change alone, and never more than one a role may sound (G01: 常驻累积)
            found.churn = await (async function () {
                var page = {client: clientOf({}, []), element: {addEventListener: function () {}, removeEventListener: function () {}},
                            nodes: {fxFront: canvasOf(948, 473, quiet), body: null}, moves: function () { return true; }, flows: function () { return false; }};
                var mine = new SHOW.Show(page), model, seq = 0, context, began = [], most = 0, had = ['rain_dance', 'rainy', 'sandstorm', 'sunny_day', 'snowscape', 'rain_dance'],
                    terrains = [null, null, 'electric_terrain', null, 'grassy_terrain', 'electric_terrain'], whole;
                page.plateOf = function () { return null; };
                mine.client.fx = pack;
                mine.give(pack);
                mine.client.game = 1;
                mine.front.fit();
                mine.sounds.unlock();
                model = JSON.parse(JSON.stringify(base));
                model.log = [];
                model.stage = {kind: null, text: '', actor: null, cards: [], targets: [], damage: false, name: null, line: '', lines: {}};
                model.table = model.table || {};
                model.seats.forEach(function (seat) { delete seat.environment; seat.states = []; });
                function take(weather, terrain) {
                    model.seq += 1000 + (seq += 1);
                    model.table.field = [].concat(weather ? [{id: 'weather', kind: weather}] : [], terrain ? [{id: 'terrain', kind: terrain}] : []);
                    mine.client.take({v: 1, kind: 'table', view: JSON.parse(JSON.stringify(model))});
                    mine.draw();
                }
                for (var at = 0; at < 30; at += 1) {
                    whole = mine.sounds.context ? mine.sounds.context.sources.length : 0;
                    take(had[at % 6], terrains[at % 6]);
                    await settled();
                    mine.draw();                                                // the same model again
                    await settled();
                    began.push([had[at % 6], terrains[at % 6], (mine.sounds.context ? mine.sounds.context.sources.length : 0) - whole, alive(mine.sounds)]);
                    most = Math.max(most, alive(mine.sounds).length);
                }
                whole = mine.sounds.context.sources.length;
                context = mine.sounds.context;
                mine.dispose();
                return [began, whole, most, [state(mine.sounds), sounding(context), context.state, mine.sounds.wanted]];
            })();
            if (had.audio === undefined) delete globalThis.AudioContext; else globalThis.AudioContext = had.audio;
            if (had.fetch === undefined) delete globalThis.fetch; else globalThis.fetch = had.fetch;
            return found;
        };
        return walk();
    })();

    return loopsOut.then(function (loops) {
        Object.keys(loops).forEach(function (key) { out['loops_' + key] = loops[key]; });
        return out;
    });
}
"""

RUN = r"""
var INPUT = __CASES__;
var answer = {};
Promise.resolve().then(function () {
    if (INPUT.bridge) answer.bridge = bridge2(INPUT.bridge);
    if (INPUT.pieces) return Promise.resolve(pieces(INPUT.pieces)).then(function (out) { answer.pieces = out; });     /* the pieces may be awaited (the loops' sounds are read) */
}).then(function () {
    process.stdout.write(JSON.stringify(answer), function () { process.exit(0); });
}).catch(function (error) {
    console.error(error && error.stack || error);
    process.exit(1);
});
"""


RUN2 = r"""
var INPUT = JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8'));
""" + RUN.replace("var INPUT = __CASES__;", "").replace('"-"', '"-", process.argv[3]')


def _run_cases(cases: dict) -> dict:
    """As ``_run``, for cases too large to be a program's text (whole scripted games): node reads them from a file of their own."""
    from tests.test_shark_show import DRIVER as FIRST
    program = FIRST + "\n" + DRIVER + "\n" + RUN2
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "cases.json"
        path.write_text(json.dumps(cases), encoding="utf-8")
        result = subprocess.run([_node(), "-", str(SCRIPT), str(path)], input=program, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=480, encoding="utf-8")
    if result.returncode != 0:
        raise AssertionError("node failed:\n" + result.stderr[-4000:])
    return json.loads(result.stdout)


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


def _kit() -> dict:
    """The kit of the theme as a page is given it with the set-up's form: the first pack's and the second's."""
    return setup_form(Theme.load())["fx"]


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
        pieces = _run({"pieces": {"model": self.duel[87], "kit": _kit()}})["pieces"]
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
        # the bell over the seat is the model of the day before 2027-01-03 (治愈铃声 is a trick since, set over no seat): what
        # stands over a seat is none of the recovery's, as it was then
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

    def test_a_page_that_comes_in_the_middle_of_a_duel_sees_the_hot_blood(self):
        """(PENDING 176)  The first model a page is given is one where a 决斗 is being resolved: the model says the two
        seats of it (``stage.about``, 2027-01-01) and keeps the 决斗 itself on the stage's left, and the hot-blood state
        stands from THAT model -- the flames on both cards and the edge alight, one use open -- to the end of the
        resolution; the blow's own show comes as it comes.  Before the model said neither seat, and a page that came in
        the middle showed no flames to the resolution's end."""
        window = self.long[24:27]
        steps = _bridge([window])["steps"]
        self.assertEqual([step["kind"] for step in steps], ["response", "damage", "result"])
        self.assertEqual(steps[0]["hot"], ["hot:P1", "hot:AI1", "hot:edge"])
        self.assertEqual(steps[0]["duels"], 1)
        self.assertEqual(steps[1]["hot"], ["hot:P1", "hot:AI1", "hot:edge"])
        self.assertEqual(steps[1]["duels"], 1)
        self.assertEqual(steps[2]["hot"], [])
        self.assertEqual(steps[2]["duels"], 0)
# ---- 3.2: the iron chain (B01, B02) -------------------------------------------------------------------------------------

HUMAN = "P1"
ELEMENTAL = {"card:" + card.definition_id for card in ALL_CARD_DEFINITIONS if card.kind_id in ("sha_fire", "sha_thunder")}
"""the fire and the thunder 杀: a 杀 is one action ``play:kill:<card>``, the card says its attribute"""
CHAIN_SEEDS = {"two": (20261303, "two", 114), "lone": (20261303, "lone", 379), "fire": (20261312, "two", 324), "three": (20261428, "three", 43),
               "deaths": (20261557, "three", 104), "dying": (20261381, "two", 64), "reset": (20261387, "reset", None)}
"""the scripted games of the chain, each from its first model to the stop after the last the tests read (None: the whole game)"""


class ChainPlayer(ScriptedPlayer):
    """The scripted person of the chain's games: neither computer ever leaves a seat chained, so the person chains.  With a
    铁索连环 and an elemental 杀 in hand it chains two other seats (``two``); ``three``: a third with a second card; ``reset``:
    then lets the card toggle one of them off; ``lone``: chains itself alone.  Then it plays the elemental 杀 at a chained
    seat as long as one is; all else is the scripted player's own."""

    def __init__(self, style: str = "two") -> None:
        super().__init__(0, "active")
        self.style, self.view, self.reset = style, None, False

    def decide(self, request, view=None):
        self.view = view
        return super().decide(request, view)

    def _play(self, request):
        acts = list(request.actions or [])
        seats = {seat["id"]: seat for seat in (self.view or {}).get("seats", [])}
        is_chained = lambda one: seats.get(one, {}).get("alive") and "chained" in seats[one]["states"]  # noqa: E731
        chained = [one for one in seats if one != HUMAN and is_chained(one)]
        loose = [one for one in seats if one != HUMAN and seats[one]["alive"] and not is_chained(one)]
        plain = lambda kinds: [a for a in acts if not a.get("skill") and a["id"].split(":")[1] in kinds]  # noqa: E731
        elemental = [a for a in plain(("kill",)) if a["card"] in ELEMENTAL]
        chain = plain(("iron_chain",))
        play = lambda actions: {"type": "action", "id": actions[0]["id"]}  # noqa: E731
        if self.style == "lone":
            alone = [a for a in chain if a["targets"] == [HUMAN] and not is_chained(HUMAN)]
            return play(alone) if alone else {"type": "end"}
        if not chained:
            pair = [a for a in chain if len(a["targets"]) == 2 and not any(is_chained(one) for one in a["targets"])]
            return play(sorted(pair, key=lambda a: a["id"])) if pair and elemental else {"type": "end"}
        if self.style == "three" and len(chained) < 3:
            more = [a for a in chain if len(a["targets"]) == 1 and a["targets"][0] in loose]
            if more:
                return play(more)
        if self.style == "reset" and not self.reset:
            off = [a for a in chain if len(a["targets"]) == 1 and a["targets"][0] in chained]
            if off:
                self.reset = True
                return play(off)
        blow = [a for a in elemental if set(a["targets"]) & set(chained)]
        return play(blow) if blow else {"type": "end"}


def chain_reel(seed: int, style: str, upto: int | None = None) -> list[dict]:
    """The models of a scripted game as a page is told them, from its first model to the stop ``upto`` (the pauses on): the
    person -- P1 -- is the ``ChainPlayer``; every other request is answered by the computer as the tests have it fixed."""
    theme = Theme.load()
    table = Table(TableSetup(mode="five_player_identity", difficulty="medium", seed=seed, hero_pool="standard"), presentation=True, pace=pacing.Pacer())
    player, step, after, models = ChainPlayer(style), table.start(), 0, []
    while step.request is not None and (upto is None or len(models) <= upto):
        model = presenter.game_view(table, theme, seat=HUMAN, after=after)
        after = model["seq"]
        models.append(model)
        request = step.request
        mine = request.seat == HUMAN and request.kind in ("play", "prompt")
        step = table.step(request.id, player.decide(request, table.view(request.seat)) if mine else table.computer_answer(request))
    return models


CARRIED_TEXT = re.compile(r"^连环状态传导此([火雷])伤害至(.+?)。$")
RELEASE_TEXT = re.compile(r"^(.+?)解除连环状态。$")
BOUND_TEXT = re.compile(r"^(.+?)(?:横置武将牌，进入连环状态|重置武将牌，脱离连环状态)。$")


def seats_named(names: str, model: dict) -> list[str]:
    """The seats whose heroes the rules name in ``names``, in the order written."""
    by_name = {seat["hero"]["name"]: seat["id"] for seat in model["seats"]}
    return [by_name[name] for name in re.split(r"[、与]", names) if name in by_name]


def lost(seat: str, amount: int) -> str:
    """The number a blow writes on ``seat``'s card, as the bridge names it."""
    return f"word {MINUS}{amount} @{seat}"


def is_chained(seat: dict) -> bool:
    return any(state["id"] == "chained" for state in seat["states"])


def chain_told(models: list[dict]) -> list[tuple[int, str, list[str], list[str], list[tuple[str, str]]]]:
    """What the rules and the states say of the chain at every stop of a game: ``(stop, what, the seats in the order the rules
    wrote their names, the same seats in the order of the model, the blows carried -- nature, names --)``.  ``what`` is
    ``locked`` (seats chained now), ``released`` (seats living on that lost the chain now), ``fell`` (a chained seat that is
    down now: the states no longer say chained of it) or ``carried``."""
    told = []
    for index in range(1, len(models)):
        before, model = seats(models[index - 1]), models[index]
        names, carried = [], []
        for line in model["log"]:
            text = line["text"] or ""
            found = CARRIED_TEXT.match(text)
            if found:
                carried.append(("fire" if found[1] == "火" else "thunder", seats_named(found[2], model)))
                continue
            found = RELEASE_TEXT.match(text) or BOUND_TEXT.match(text)
            if found:
                names += seats_named(found[1], model)
        locked = [seat["id"] for seat in model["seats"] if seat["alive"] and is_chained(seat) and not is_chained(before[seat["id"]])]
        released = [seat["id"] for seat in model["seats"] if seat["alive"] and not is_chained(seat) and is_chained(before[seat["id"]])]
        fell = [seat["id"] for seat in model["seats"] if not seat["alive"] and is_chained(before[seat["id"]])]
        for what, who in (("locked", locked), ("released", released), ("fell", fell)):
            if who:
                told.append((index, what, sorted(who, key=lambda one: names.index(one) if one in names else len(names)), who, carried))
        if carried and not (locked or released or fell):
            told.append((index, "carried", [], [], carried))
    return told


class ChainTests(unittest.TestCase):
    """The iron chain on seven scripted games (``CHAIN_SEEDS``), as the bridge reads it (a page that has no places: what is
    asked for at every stop) and as the canvas draws it where there are places (``pieces``).  The games: 赵云 chains 华佗 and
    孙尚香, and his 雷杀 at 华佗 is carried to 孙尚香 (``two``: two seats, thunder); 赵云 chains himself alone (``lone``); 大乔
    chains 吕蒙 and 华佗, and 吕蒙's 火杀 at 华佗 is carried to 吕蒙 himself, −2 by his 藤甲 (``fire``); 夏侯惇 chains 刘备,
    华佗 and 孙尚香, and his 雷杀 at 孙尚香 is carried to 刘备 and then to 华佗 (``three``); 曹操 chains 孙尚香, 周瑜 and 张飞, and
    his 火杀 at 张飞 is carried to 孙尚香 and 周瑜 -- 孙尚香 dies of it, and the rules carry the blow on again to 张飞 and
    周瑜 -- (``deaths``); 郭嘉's 雷杀 at the chained 夏侯惇 is carried to 司马懿, who dies of it, and back to 夏侯惇
    (``dying``); and after the chained 司马懿 died of a plain 杀, 铁索连环 lets 夏侯惇 go (``reset``)."""

    @classmethod
    def setUpClass(cls):
        if _node() is None:
            raise unittest.SkipTest("node is not on the PATH")
        cls.games = {name: chain_reel(*spec) for name, spec in CHAIN_SEEDS.items()}
        order = list(CHAIN_SEEDS)
        steps = _run_cases({"bridge": {"form": cls.form(), "games": [cls.games[name] for name in order], "again": True}})["bridge"]["steps"]
        cls.steps, at = {}, 0
        for name in order:
            cls.steps[name] = steps[at:at + len(cls.games[name])]
            at += len(cls.games[name])
        cls.told = {name: chain_told(cls.games[name]) for name in order}

    @classmethod
    def form(cls):
        theme = Theme.load()
        return {"form": setup_form(theme), "codex": codex_view(theme), "stats": None, "name": theme.name}

    def said(self, name, step):
        """What the rules and the states said of the chain at the stop ``step`` of the game ``name``, by ``chain_told``: the
        seats chained now, let go now and down now, each in the order the rules wrote their names."""
        return {what: [seat for stop, kind, order, _, _ in self.told[name] if stop == step and kind == what for seat in order]
                for what in ("locked", "released", "fell")}

    def test_each_seat_chained_now_is_locked_once_and_each_let_go_is_broken_once(self):
        """(B01: 上锁, 解锁)  Where seats gain ``chained``, each is locked once -- the second pack's ``chain_lock`` over its
        picture and its sound once --; where living seats lose it, each is broken once -- ``chain_break`` and its sound once
        --; each group in the order the rules wrote their names (the others first, the one struck first last), 90 ms apart;
        nowhere else, and nothing for a seat that is down."""
        for name, steps in self.steps.items():
            for step in steps:
                said = self.said(name, step["stop"])
                with self.subTest(game=name, stop=step["stop"]):
                    self.assertEqual([one for one in step["chain"] if one.startswith("lock ")], [f"lock {seat} @{at * 90}" for at, seat in enumerate(said["locked"])])
                    self.assertEqual([one for one in step["chain"] if one.startswith("break ")], [f"break {seat} @{at * 90}" for at, seat in enumerate(said["released"])])
                    self.assertEqual([one for one in step["asked"] if "chain_lock" in one], [f"effect chain_lock @{seat}" for seat in said["locked"]])
                    self.assertEqual([one for one in step["asked"] if "chain_break" in one], [f"effect chain_break @{seat}" for seat in said["released"]])
                    self.assertEqual((step["heard"].count("chain_lock"), step["heard"].count("chain_break")), (len(said["locked"]), len(said["released"])))
                    self.assertFalse([one for one in step["chain"] if one.split()[1] in said["fell"]])
        self.assertEqual([(name, stop, self.steps[name][stop]["chain"], self.steps[name][stop]["bound"]) for name, stop in
                          (("two", 39), ("three", 33), ("three", 36), ("deaths", 6), ("two", 113), ("three", 42), ("fire", 323), ("lone", 378), ("reset", 239))],
                         [("two", 39, ["lock AI1 @0", "lock AI3 @90"], ["bound:AI1", "bound:AI3"]),
                          ("three", 33, ["lock AI1 @0", "lock AI3 @90"], ["bound:AI1", "bound:AI3"]),
                          ("three", 36, ["lock AI4 @0"], ["bound:AI4", "bound:AI1", "bound:AI3"]),
                          ("deaths", 6, ["lock AI4 @0"], ["bound:AI1", "bound:AI4", "bound:AI2"]),
                          ("two", 113, ["break AI3 @0", "break AI1 @90"], ["bound:AI1"]),            # 孙尚香与华佗解除连环状态: the others, then the one struck first
                          ("three", 42, ["break AI1 @0", "break AI3 @90", "break AI4 @180"], ["bound:AI3", "bound:AI4"]),
                          ("fire", 323, ["break AI1 @0", "break AI3 @90"], ["bound:AI3"]),
                          ("lone", 378, ["break P1 @0"], []),
                          ("reset", 239, ["break AI2 @0"], [])])

    def test_the_card_aims_its_chain_at_the_seats_it_is_for_and_at_none_other(self):
        """(B01: 指定目标)  The cue ``play`` of 铁索连环 runs the first round's short chain from the one who used the card to
        every seat it is for that is not chained already -- the card is about to let that one go -- and that is not the user's
        own seat, 120 ms apart.  No line between the targets is ever asked for."""
        aimed = []
        for name, steps in self.steps.items():
            models = self.games[name]
            for step in steps:
                if step["kind"] != "play" or step["card"] != "iron_chain":
                    continue
                before = seats(models[step["stop"] - 1])
                fresh = [seat for seat in step["targets"] if not is_chained(before[seat]) and seat != step["actor"]]
                with self.subTest(game=name, stop=step["stop"]):
                    self.assertEqual([one for one in step["chain"] if one.startswith("aim ")], [f"aim {step['actor']}>{seat} @{at * 120}" for at, seat in enumerate(fresh)])
                    self.assertEqual([one for one in step["asked"] if one == "effect chain"], ["effect chain"] * len(fresh))
                aimed.append((name, step["stop"], step["chain"]))
        self.assertEqual(aimed, [("two", 38, ["aim P1>AI1 @0", "aim P1>AI3 @120"]), ("lone", 38, []), ("fire", 156, ["aim P1>AI1 @0", "aim P1>AI3 @120"]),
                                 ("three", 32, ["aim P1>AI1 @0", "aim P1>AI3 @120"]), ("three", 35, ["aim P1>AI4 @0"]),
                                 ("deaths", 2, ["aim P1>AI1 @0", "aim P1>AI2 @120"]), ("deaths", 5, ["aim P1>AI4 @0"]),
                                 ("dying", 51, ["aim P1>AI1 @0", "aim P1>AI2 @120"]),
                                 ("reset", 154, ["aim P1>AI1 @0", "aim P1>AI2 @120"]), ("reset", 238, [])])

    def test_the_fourth_way_back_leaves_the_chain_unshown(self):
        """(PENDING 179; the spec's 1)  ``show_chain2`` off, the same games: the second round's chain is not played -- no lock,
        no standing strips over a chained seat, no hop of a carried blow, no chain sound --, and a carried blow lands as the
        plain blow of the first round (``cut``).  The card's aim is the first round's own and runs as it always did: the same
        aims at the same stops as the test above."""
        order = list(CHAIN_SEEDS)
        steps = _run_cases({"bridge": {"form": self.form(), "games": [self.games[name] for name in order],
                                       "again": True, "settings": [["chain2", False]]}})["bridge"]["steps"]
        off, at = {}, 0
        for name in order:
            off[name] = steps[at:at + len(self.games[name])]
            at += len(self.games[name])
        for name, stop in (("two", 39), ("three", 33), ("three", 36), ("deaths", 6), ("two", 113),
                           ("three", 42), ("fire", 323), ("lone", 378), ("reset", 239)):
            step = off[name][stop]
            with self.subTest(game=name, stop=stop):
                self.assertEqual(step["chain"], [])                    # no lock, no break, no hop, no carried hop
                self.assertEqual(step["bound"], [])                    # no standing strips
                self.assertEqual([one for one in step["heard"] if "chain" in one], [])    # no chain sound
        aimed = []
        for name, steps in off.items():
            models = self.games[name]
            for step in steps:
                if step["kind"] != "play" or step["card"] != "iron_chain":
                    continue
                before = seats(models[step["stop"] - 1])
                fresh = [seat for seat in step["targets"] if not is_chained(before[seat]) and seat != step["actor"]]
                with self.subTest(game=name, stop=step["stop"]):
                    self.assertEqual([one for one in step["chain"] if one.startswith("aim ")],
                                     [f"aim {step['actor']}>{seat} @{at * 120}" for at, seat in enumerate(fresh)])
                aimed.append((name, step["stop"], step["chain"]))
        self.assertEqual(aimed, [("two", 38, ["aim P1>AI1 @0", "aim P1>AI3 @120"]), ("lone", 38, []), ("fire", 156, ["aim P1>AI1 @0", "aim P1>AI3 @120"]),
                                 ("three", 32, ["aim P1>AI1 @0", "aim P1>AI3 @120"]), ("three", 35, ["aim P1>AI4 @0"]),
                                 ("deaths", 2, ["aim P1>AI1 @0", "aim P1>AI2 @120"]), ("deaths", 5, ["aim P1>AI4 @0"]),
                                 ("dying", 51, ["aim P1>AI1 @0", "aim P1>AI2 @120"]),
                                 ("reset", 154, ["aim P1>AI1 @0", "aim P1>AI2 @120"]), ("reset", 238, [])])

    def test_two_seats_a_carried_thunder_blow_is_one_bolt_on_the_carried_seat_and_no_more(self):
        """(B01: 两人雷; X→A→B; never X→B)  赵云's 雷杀 at 华佗 is his own blow as the first round drew it.  The blow carried to
        孙尚香 -- the rules say so in the same model, naming 赵云 as the source -- is ONE bolt on her card and ONE number: no
        bolt of 赵云's dealing on her, no general burst beside it, and none of the first round's links between the two seats
        anywhere in the game.  (The flash from 华佗's picture to hers needs places: the piece below.)"""
        two = self.steps["two"]
        self.assertEqual([(step["kind"], step["targets"], step["chain"], step["asked"], step["heard"]) for step in two[111:114]],
                         [("damage", ["AI1"], [], ["effect thunder @AI1", "effect impact @AI1", lost("AI1", 1)], ["thunder", "impact"]),
                          ("damage", ["AI3"], ["carried thunder to AI3", "hop AI1>AI3 thunder 1 @0"], ["effect thunder @AI3", lost("AI3", 1), "word x2 @P1"], ["thunder", "impact"]),
                          ("result", [], ["break AI3 @0", "break AI1 @90"], ["effect chain_break @AI3", "effect chain_break @AI1"], ["chain_break", "chain_break"])])
        self.assertEqual([(step["stop"], name) for step in two for name in step["asked"] + step["again"]
                          if name.startswith("stroke") or "thunder" in name or "fire" in name],
                         [(2, "effect fire @AI4"), (15, "stroke ring"), (42, "effect fire"),                  # 郭嘉's 火杀; 赵云's, dodged by 华佗
                          (104, "stroke ring"), (110, "stroke ring"), (111, "effect thunder @AI1"), (112, "effect thunder @AI3")])

    def test_three_seats_the_blow_passes_from_one_victim_to_the_next(self):
        """(B01: 三人雷; X→A→B→C; never X→B or X→C)  One 雷杀 at 孙尚香 is carried to 刘备 and then to 华佗, each on its own cue:
        a hop off the victim before -- off 孙尚香 for 刘备, off 刘备 for 华佗 -- and one bolt with one number where each lands."""
        three = self.steps["three"]
        self.assertEqual([(step["kind"], step["targets"], step["chain"], step["asked"]) for step in three[38:43]],
                         [("play", ["AI4"], [], []),
                          ("damage", ["AI4"], [], ["effect thunder @AI4", "effect impact @AI4", lost("AI4", 1)]),
                          ("damage", ["AI1"], ["carried thunder to AI1+AI3", "hop AI4>AI1 thunder 1 @0"], ["effect thunder @AI1", lost("AI1", 1), "word x2 @P1"]),
                          ("damage", ["AI3"], ["hop AI1>AI3 thunder 1 @0"], ["effect thunder @AI3", lost("AI3", 1), "word x3 @P1"]),
                          ("result", [], ["break AI1 @0", "break AI3 @90", "break AI4 @180"],
                           ["effect chain_break @AI1", "effect chain_break @AI3", "effect chain_break @AI4"])])
        self.assertEqual([(step["stop"], name) for step in three for name in step["asked"] + step["again"] if name.startswith("stroke") or "thunder" in name],
                         [(39, "effect thunder @AI4"), (40, "effect thunder @AI1"), (41, "effect thunder @AI3")])

    def test_a_carried_fire_blow_is_dealt_to_the_attacker_himself_and_never_dealt_twice(self):
        """(B01: 两人火; the one carried to is the attacker)  吕蒙's 火杀 at 华佗 is carried to 吕蒙 himself: one burst and the
        number −2 on his card (his 藤甲), and no fireball of his own dealing on himself: the first round sent a second one from
        the attacker -- here the attacker and the target are one seat."""
        fire = self.steps["fire"]
        self.assertEqual([(step["kind"], step["actor"], step["targets"], step["chain"], step["asked"], step["heard"]) for step in fire[321:324]],
                         [("damage", "AI1", ["AI3"], [], ["effect fire @AI3", "effect impact @AI3", lost("AI3", 1)], ["fire", "impact"]),
                          ("damage", "AI1", ["AI1"], ["carried fire to AI1", "hop AI3>AI1 fire 2 @0"], ["effect impact @AI1", lost("AI1", 2)], ["fire", "impact"]),
                          ("result", "AI1", [], ["break AI1 @0", "break AI3 @90"], ["effect chain_break @AI1", "effect chain_break @AI3"], ["chain_break", "chain_break"])])
        self.assertEqual([(step["stop"], name) for step in fire[321:] for name in step["asked"] + step["again"] if "fire" in name or "impact" in name],
                         [(321, "effect fire @AI3"), (321, "effect impact @AI3"), (322, "effect impact @AI1")])

    def test_a_seat_that_dies_is_cleared_and_its_last_place_is_where_the_next_hop_starts(self):
        """(B02: B 阵亡, 一批, 普通死亡; PENDING 171)  In ``deaths`` the blow is carried to 张飞 and 周瑜; 张飞 dies of the
        carried blow and the rules carry it NO further -- one batch, each hop off the victim before it (孙尚香's last place
        for 张飞, 张飞's for 周瑜).  Until 2027-01-01 the dying path of the damage asked no ``_transmitted`` (the living path
        did), so the dying 张飞 carried it on again and 周瑜 took the same blow twice; the traces of that second batch are
        gone.  The fallen (孙尚香 first, then 张飞) are neither locked, broken nor heard for: their falls cleared them.  In
        ``dying`` 司马懿 dies of the carried blow and it comes back to 夏侯惇 from 司马懿's last place; 司马懿 has no break,
        夏侯惇 one."""
        deaths = self.steps["deaths"]
        self.assertEqual(deaths[94]["asked"], ["effect fire @AI4", "effect impact @AI4", lost("AI4", 1)])
        self.assertEqual([(step["stop"], step["targets"], step["chain"], step["asked"], step["moved"]) for step in deaths[95:105] if step["chain"]],
                         [(95, ["AI1"], ["carried fire to AI1+AI2", "hop AI4>AI1 fire 1 @0"], ["effect impact @AI1", lost("AI1", 1), "word x2 @P1"], ["stung @AI1"]),
                          (97, ["AI2"], ["hop AI1>AI2 fire 1 @0"],
                           ["effect impact @AI2", lost("AI2", 1), "word x3 @P1", "effect faint @AI1"], ["stung @AI2", "falling @AI1"]),
                          (100, [], ["break AI2 @0", "break AI4 @90"],
                           ["crosses 4 @AI2", "word +1 @AI2", "effect chain_break @AI2", "effect chain_break @AI4"], [])])
        self.assertEqual((deaths[97]["heard"], deaths[100]["heard"], [one for step in deaths for one in step["chain"] if one.startswith(("break ", "lock "))]),
                         (["fire", "impact"], ["chain_break", "chain_break"], ["lock AI1 @0", "lock AI2 @90", "lock AI4 @0", "break AI2 @0", "break AI4 @90"]))
        dying = self.steps["dying"]
        self.assertEqual([(step["kind"], step["targets"], step["chain"], step["asked"], step["moved"]) for step in dying[60:64]],
                         [("damage", ["AI1"], [], ["effect thunder @AI1", "effect impact @AI1", lost("AI1", 1)], ["stung @AI1"]),
                          ("damage", ["AI2"], ["carried thunder to AI2", "hop AI1>AI2 thunder 1 @0"], ["effect thunder @AI2", lost("AI2", 1), "word x2 @AI4"], ["stung @AI2"]),
                          ("result", [], ["break AI1 @0"], ["effect faint @AI2", "effect chain_break @AI1"], ["falling @AI2"]),
                          ("result", [], [], [], [])])
        self.assertEqual((dying[63]["heard"], dying[63]["bound"]), ([], []))

    def test_a_lone_chain_only_breaks_and_a_plain_blow_carries_nothing(self):
        """(B01: 自己单链, 单链只断; 普通杀不推导属性传播)  赵云 chains himself alone: locked once; 孙尚香's 南蛮入侵 that
        hurts him, a blow of no element, carries nothing -- no hop and no batch anywhere in the game --; 孙权's 雷杀 at him is
        his own blow; the rules unchain him alone and he is broken once."""
        lone = self.steps["lone"]
        self.assertEqual([one for step in lone for one in step["chain"] + step["again"] if one.startswith(("hop ", "carried "))], [])
        self.assertEqual([(step["kind"], step["targets"], step["chain"], step["asked"]) for step in (lone[38], lone[39], lone[138], lone[377], lone[378])],
                         [("play", ["P1"], [], []),
                          ("result", [], ["lock P1 @0"], ["effect chain_lock @P1"]),
                          ("damage", ["P1"], [], ["effect impact @P1", lost("P1", 1)]),
                          ("damage", ["P1"], [], ["effect thunder @P1", "effect impact @P1", lost("P1", 1)]),
                          ("result", [], ["break P1 @0"], ["effect chain_break @P1"])])

    def test_a_chained_seat_that_dies_of_a_plain_blow_is_cleared_in_silence(self):
        """(B02: 普通死亡)  The chained 司马懿 dies of 刘备's plain 杀: the blow is his own as any 杀, nothing is carried, and
        his fall clears him -- no break, no sound, no chain of his left standing."""
        reset = self.steps["reset"]
        self.assertEqual([(step["kind"], step["targets"], step["chain"], step["asked"], step["moved"], step["heard"], step["bound"]) for step in reset[175:178]],
                         [("play", ["AI1"], [], [], [], [], ["bound:AI1", "bound:AI2"]),
                          ("damage", ["AI1"], [], ["effect slash @AI1", "effect impact @AI1", lost("AI1", 1)], ["stung @AI1"], ["slash", "impact"], ["bound:AI1", "bound:AI2"]),
                          ("result", [], [], ["effect faint @AI1"], ["falling @AI1"], [], ["bound:AI2"])])

    def test_the_card_that_lets_a_seat_go_aims_nothing_and_breaks_it_once(self):
        """(B02: 重置)  铁索连环 used at 夏侯惇, who is chained already: the card is about to let him go, so no chain is aimed at
        him; the rules' line of the reset comes with the use's ``result``, and he is broken once there."""
        reset = self.steps["reset"]
        self.assertTrue(is_chained(seats(self.games["reset"][237])["AI2"]))
        self.assertEqual([(step["kind"], step["targets"], step["chain"], step["asked"], step["heard"]) for step in reset[238:240]],
                         [("play", ["AI2"], [], [], ["card_move"]),
                          ("result", [], ["break AI2 @0"], ["effect chain_break @AI2"], ["chain_break"])])

    def test_no_line_joins_two_seats_and_nothing_is_asked_twice(self):
        """(B01: 常驻跨角色线)  While seats are chained, chains stand over THEIR pictures -- one entry a seat, never an entry
        from one seat to another as the first round had -- and over nobody else's, but one whose break was told and has not
        begun yet (the bridge's clock stands still, so a break that waits 90 ms waits for ever there); a model drawn again
        asks nothing anew."""
        for name, steps in self.steps.items():
            waiting = set()
            for step in steps:
                chained = {seat["id"] for seat in self.games[name][step["stop"]]["seats"] if is_chained(seat)}
                waiting |= {one.split()[1] for one in step["chain"] if one.startswith("break ") and not one.endswith(" @0")}
                waiting -= {one.split()[1][1:] for one in step["moved"] if one.startswith("falling ")}
                with self.subTest(game=name, stop=step["stop"]):
                    self.assertFalse([key for key in step["bound"] if key.startswith("chain:")])
                    self.assertEqual({key[6:] for key in step["bound"]}, chained | waiting)
                    self.assertEqual(step["again"], [])

    def test_where_nothing_may_move_the_chain_is_heard_and_not_shown(self):
        """(G02's 极速)  In 极速 no lock and no break is drawn and the chains of the card do not fly, and every seat is still
        heard once; where the theme has no second pack nothing of the chain is shown, heard or left standing."""
        two = self.games["two"][37:41]
        fast = _bridge([two], settings=[["mode", "fast"]], again=True)["steps"]
        self.assertEqual([step["chain"] for step in fast], [[], ["aim P1>AI1 @0", "aim P1>AI3 @120"], ["lock AI1 @0", "lock AI3 @90"], []])
        self.assertEqual(([name for step in fast for name in step["asked"] + step["again"] if "chain" in name], [step["heard"].count("chain_lock") for step in fast]),
                         ([], [0, 0, 2, 0]))
        bare = _bridge([two], bare=True, again=True)["steps"]
        self.assertEqual([name for step in bare for name in step["asked"] + step["again"] + step["heard"] + step["bound"] if "chain" in name], [])

    def test_with_places_the_hop_the_strips_and_the_lock(self):
        """(B01: 传导, 常驻, 上锁 where there ARE places)  Two portraits 100 by 120, 300 px and 150 px apart; the canvas's box
        stands at 100, 50.  A carried blow: the one before is lit by a ring, the blow comes off the middle of ITS picture
        (a flash of lightning, jagged, from 250, 160 to 550, 310 of the canvas; a fireball that rises along its way) in
        200 ms, and exactly one elemental hit lands 200 ms after the hop began with the number 60 ms later; when the hop is
        over only the hit and the number are left.  The chains: two strips across the picture, clipped inside it, at ± the
        angle of its diagonal, 15.36 thick (a 128th of 120) and 81.92 long a tile (512 : 96); whole from the first model
        that has the seat chained, nothing for 350 ms where the lock was seen, half at 425 and whole by 500; whole at once
        in 极速 and where the page asked that nothing move, no lock and no break asked for there; the lock and
        the break are drawn 1.8 times the short side of the picture (180 px for the portrait, 90 for a sprite 100 by 50);
        several seats go 90 ms apart in the order the rules wrote them; a seat let go keeps its chains till its break
        begins."""
        pieces = _run({"pieces": {"model": self.games["two"][39], "kit": _kit()}})["pieces"]
        lit = [[[350, 210], None, None], [None, [350, 210], [650, 360]]]
        hop = pieces["chainHop"]
        self.assertEqual((hop["asked"], hop["anchors"]), (["stroke ring", "stroke arc", "effect thunder @AI3 +200", "word " + MINUS + "1 @AI3 +260"],
                                                         lit + [[[650, 307.5], None, None], [[650, 360], None, None]]))
        self.assertEqual((hop["way"], hop["first"], hop["middle"]), ([14, [250, 160], [550, 310]], [1, []], [3, []]))
        self.assertEqual(hop["after"], [[0, [[550, 257.5, 0]], ["effect thunder @AI3", "word " + MINUS + "1 @AI3"]]] * 2)
        fire = pieces["chainHopFire"]
        self.assertEqual((fire["asked"], fire["anchors"]), (["stroke ring", "effect fire @AI3", "effect impact @AI3 +200", "word " + MINUS + "2 @AI3 +260"],
                                                           lit + [[[650, 360], None, None], [[650, 360], None, None]]))
        self.assertEqual((fire["first"], fire["middle"]), ([1, [[250, 160, 0.23]]], [1, [[400, 214.88, 0.46]]]))
        self.assertEqual(fire["after"], [[0, [[550, 310, 0]], ["effect impact @AI3", "word " + MINUS + "2 @AI3"]]] * 2)
        tile = [[-78.1, -7.68, 81.92, 15.36, 0.94], [3.82, -7.68, 81.92, 15.36, 0.94]]
        whole = {"still": True, "cut": [["rect", 0, 0, 948, 473], ["rect", 200, 100, 100, 120]], "turned": [-0.88, 0.88], "tiles": tile * 2}
        self.assertEqual(pieces["chainStrips"], [whole,
                                                 {"still": False, "cut": [["rect", 0, 0, 948, 473]], "turned": [], "tiles": []},
                                                 dict(whole, still=False, tiles=[one[:4] + [0.47] for one in tile] * 2), whole, whole])
        self.assertEqual(pieces["chainCalm"], [[], whole])            # nothing may move: no lock, no break, the chains whole
        self.assertEqual(pieces["chainScale"], [[200, 100, 100, 120, 0.857, 180], [500, 285, 100, 50, 0.429, 90]])
        self.assertEqual(pieces["chainAsked"], ["effect chain_lock @AI3", "effect chain_lock @AI1 +90", [[[650, 360], None, None], [[350, 210], None, None]]])
        self.assertEqual(pieces["chainLoose"], [["effect chain_break @AI3", "effect chain_break @AI1 +90"], ["bound:AI1"], ["bound:AI1"], [], []])
        # which batch a blow belongs to: the innermost that waits for the seat and is of the blow's own kind -- a blow of
        # another kind is nobody's hop --; one told is over for that seat; a line of release ends the batches it names whole
        self.assertEqual(pieces["chainBatch"], [True] * 6 + [1, True, 1, 0])


# ---- 4: the field (F01) --------------------------------------------------------------------------------------------------

TABLES = {"desk": [948, 473, 1240, 820], "phone": [390, 560, 390, 844]}
"""the table the pieces lay the field over and the window it lies in: a desk's -- the canvas under the cards is 948 by 473
at 1240 by 820 and the canvas over it 1216 by 744, both read off the page -- and a tall phone's"""


def seen(one: dict) -> list:
    """A scenario of the field's pieces as its tests compare it: whether another frame is asked for; which canvases were made
    off the page (the still part, the sheet: by the order they were made, -1 for none); the plan -- what is to be drawn on the
    ground and in the air, ``[what, which kind of it, how many]`` --; what the table was asked, and what the still part and
    the sheet were asked: the pictures by the name of their file, the fills and the strokes by their colour (a gradient by
    where it runs), and the lines; and the rectangles each filled -- ``[colour, or [kind, where it runs, its stops], strength,
    blend, x, y, width, height]``."""
    def ask(tally: dict) -> list:
        return [tally["pictures"], tally["fills"], tally["strokes"], tally["lines"]]

    return [one["busy"], one["sheets"], one["plan"], ask(one["table"]), one["table"]["fillRects"],
            {name: [ask(part), part["fillRects"]] for name, part in sorted(one["parts"].items())}]


class FieldTests(unittest.TestCase):
    """The field the second round's way (the spec's 4; F01): what each weather and each terrain lays on the table under one
    budget, on a desk and on a phone; what stands still is laid once and copied; a crossfade shares the budget; 极速, the
    dynamic field off and a page short of power; the way back; where no air may be drawn.  The pieces draw with recorders
    for contexts -- what the canvases are ASKED, never what they show: that was looked at in a headless browser at the four
    sizes (the round's ``probe_r2_pictures.py`` over the synthetic reel of the environments).  A scenario is made with
    ``FieldFx.set`` as ``Show.changed`` calls it; the pictures of the pack are handed over as they arrive; the frame is drawn
    1000 ms into the show's clock; two rectangles of the window stand for the places ``Show.reserved`` reads."""

    @classmethod
    def setUpClass(cls):
        cls.pieces = _run({"pieces": {"model": reel(DUEL)[87], "kit": _kit()}})["pieces"]

    def test_the_budget_scales_by_largest_remainder_and_leaves_what_fits_alone(self):
        # a sandstorm beside a grass terrain on a desk (24 + 40 + 6 + 10 = 80): it all fits; the rain on a phone: 46 + 10 + 6
        # into 16 -- 11.87, 2.58, 1.55, the two cut off most a place each --; a sandstorm on a phone beside a terrain (14 of
        # 16 left): 4.8, 8, 1.2 -- the spec's own 5 + 8 + 1 + 2; three equal kinds into two places: the first two by index;
        # nothing into no place; no kinds at all; the far particles of two weathers in a crossfade (160 into 220)
        self.assertEqual(self.pieces["budget"], [[24, 40, 6, 10], [12, 3, 1], [5, 8, 1], [1, 1, 0], [0, 0], [], [90, 70]])

    def test_what_a_desk_draws_for_each_weather_and_each_terrain(self):
        pieces = self.pieces
        # every weather alone, every terrain alone, and two of each together.  The weather's tint -- the spec's colour at its
        # strength, source-over, over the whole table -- and what stands of a layer (the band of clouds, the frost, the wall
        # of sand, the tiles, the glow) are LAID ONCE into ``under`` and copied; what moves is drawn every frame: on the table
        # the far particles behind the cards, the rays, the sigil, the life of the grid, and the banks of fog and the clouds
        # over the felt (each drawn in the sheet ``veil`` and copied); in the air the near particles, drawn into the same
        # sheet, the two holes taken out of it there (four rectangles: each grown by 4 px and half out, then quite out), and
        # the sheet copied onto the canvas over the table.  A frame is asked for while a layer stands and the field lives.
        self.assertEqual({name: seen(one) for name, one in pieces['field_desk'].items()}, {
            'electric': [True, [0, 1],
                     {'air': [['electric', 0, 9]], 'ground': [['electric', 6]]},
                     [{'under': 1, 'veil': 1}, {'#ffe68d': 6}, {'#f3d46e': 1}, 5],
                     [],
                     {'under': [[{'electric_grid': 12}, {}, {}, 0],
                            []],
                     'veil': [[{}, {'#000': 2, '#ffe68d': 9}, {}, 0],
                            []]}],
            'grass': [True, [0, 1],
                     {'air': [['grass', 0, 8]], 'ground': [['grass', 0]]},
                     [{'under': 1, 'veil': 1}, {}, {}, 0],
                     [],
                     {'under': [[{'grass': 24}, {}, {}, 0],
                            []],
                     'veil': [[{}, {'#000': 2, '#bfed82': 8}, {}, 0],
                            []]}],
            'mist': [True, [0, 1],
                     {'air': [['mist', 0, 3]], 'ground': [['mist', 7]]},
                     [{'under': 1, 'veil': 2}, {}, {}, 0],
                     [],
                     {'under': [[{}, {}, {}, 0],
                            []],
                     'veil': [[{}, {'#000': 2, 'radial(0,0,0,0,0,212.85)': 3, 'radial(0,0,0,0,0,331.1)': 7}, {}, 0],
                            [[['linear', [0, 0, 113.76, 0], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]], 1, 'destination-out', 0, 0, 113.76, 473],
                            [['linear', [948, 0, 834.24, 0], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]], 1, 'destination-out', 834.24, 0, 113.76, 473],
                            [['linear', [0, 0, 0, 66.22], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]], 1, 'destination-out', 0, 0, 948, 66.22],
                            [['linear', [0, 473, 0, 406.78], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]], 1, 'destination-out', 0, 406.78, 948, 66.22]]]}],
            'psychic': [True, [0, 1],
                     {'air': [['psychic', 0, 8]], 'ground': [['psychic', 0]]},
                     [{'psychic_sigil': 2, 'under': 1, 'veil': 1}, {}, {}, 0],
                     [],
                     {'under': [[{}, {}, {}, 0],
                            [[['radial', [474, 236.5, 264.86, 474, 236.5, 529.72], [[0, 'rgba(197, 160, 238, 0)'], [1, 'rgba(197, 160, 238, 0.2)']]], 1, 'source-over', 0, 0, 948, 473]]],
                     'veil': [[{}, {'#000': 2}, {'#ffcefd': 8}, 10],
                            []]}],
            'rain': [True, [0, 1],
                     {'air': [['rain', 0, 46], ['rain', 1, 10], ['rain', 2, 6]], 'ground': [['rain', 90]]},
                     [{'under': 1, 'veil': 2}, {}, {'#b3d6ff': 90}, 90],
                     [],
                     {'under': [[{'rain_clouds': 2}, {}, {}, 0],
                            [['#102C49', 0.32, 'source-over', 0, 0, 948, 473]]],
                     'veil': [[{'rain_clouds': 2}, {'#000': 2}, {'#ceebff': 60}, 56],
                            [[['linear', [0, 94.6, 0, 236.5], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]], 1, 'destination-out', 0, 0, 948, 236.5]]]}],
            'rain+electric': [True, [0, 1],
                     {'air': [['electric', 0, 9], ['rain', 0, 46], ['rain', 1, 10], ['rain', 2, 6]], 'ground': [['rain', 90], ['electric', 6]]},
                     [{'under': 1, 'veil': 2}, {'#ffe68d': 6}, {'#b3d6ff': 90, '#f3d46e': 1}, 95],
                     [],
                     {'under': [[{'electric_grid': 12, 'rain_clouds': 2}, {}, {}, 0],
                            [['#102C49', 0.32, 'source-over', 0, 0, 948, 473]]],
                     'veil': [[{'rain_clouds': 2}, {'#000': 2, '#ffe68d': 9}, {'#ceebff': 60}, 56],
                            [[['linear', [0, 94.6, 0, 236.5], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]], 1, 'destination-out', 0, 0, 948, 236.5]]]}],
            'sand': [True, [0, 1],
                     {'air': [['sand', 0, 24], ['sand', 1, 40], ['sand', 2, 6]], 'ground': [['sand', 70]]},
                     [{'under': 1, 'veil': 1}, {'#ffe6aa': 35}, {'#ffda90': 35}, 35],
                     [],
                     {'under': [[{}, {}, {}, 0],
                            [['#925E30', 0.28, 'source-over', 0, 0, 948, 473],
                            [['linear', [0, 0, 492.96, 0], [[0, 'rgba(190, 145, 91, 0.62)'], [1, 'rgba(206, 173, 117, 0)']]], 1, 'source-over', 0, 0, 492.96, 473]]],
                     'veil': [[{'dust_cloud': 6}, {'#000': 2, '#ffe6aa': 40}, {'#ffda90': 24}, 24],
                            []]}],
            'sand+grass': [True, [0, 1],
                     {'air': [['grass', 0, 8], ['sand', 0, 24], ['sand', 1, 40], ['sand', 2, 6]], 'ground': [['sand', 70], ['grass', 0]]},
                     [{'under': 1, 'veil': 1}, {'#ffe6aa': 35}, {'#ffda90': 35}, 35],
                     [],
                     {'under': [[{'grass': 24}, {}, {}, 0],
                            [['#925E30', 0.28, 'source-over', 0, 0, 948, 473],
                            [['linear', [0, 0, 492.96, 0], [[0, 'rgba(190, 145, 91, 0.62)'], [1, 'rgba(206, 173, 117, 0)']]], 1, 'source-over', 0, 0, 492.96, 473]]],
                     'veil': [[{'dust_cloud': 6}, {'#000': 2, '#bfed82': 8, '#ffe6aa': 40}, {'#ffda90': 24}, 24],
                            []]}],
            'snow': [True, [0, 1],
                     {'air': [['snow', 0, 40], ['snow', 1, 10]], 'ground': [['snow', 70]]},
                     [{'under': 1, 'veil': 1}, {'#e1f5ff': 70}, {}, 0],
                     [],
                     {'under': [[{}, {}, {}, 0],
                            [['#C9E9FF', 0.2, 'source-over', 0, 0, 948, 473],
                            [['linear', [0, 0, 151.68, 0], [[0, 'rgba(201, 233, 255, 0.42)'], [1, 'rgba(201, 233, 255, 0)']]], 1, 'source-over', 0, 0, 151.68, 473],
                            [['linear', [948, 0, 796.32, 0], [[0, 'rgba(201, 233, 255, 0.42)'], [1, 'rgba(201, 233, 255, 0)']]], 1, 'source-over', 796.32, 0, 151.68, 473],
                            [['linear', [0, 0, 0, 94.6], [[0, 'rgba(201, 233, 255, 0.42)'], [1, 'rgba(201, 233, 255, 0)']]], 1, 'source-over', 0, 0, 948, 94.6],
                            [['linear', [0, 473, 0, 378.4], [[0, 'rgba(201, 233, 255, 0.42)'], [1, 'rgba(201, 233, 255, 0)']]], 1, 'source-over', 0, 378.4, 948, 94.6]]],
                     'veil': [[{'snowflakes': 50}, {'#000': 2}, {}, 0],
                            []]}],
            'sun': [True, [0, 1],
                     {'air': [['sun', 0, 14]], 'ground': [['sun', 40]]},
                     [{'sun_rays': 1, 'under': 1, 'veil': 1}, {'#fff3ba': 40}, {}, 0],
                     [[['radial', [758.4, 94.6, 0, 758.4, 94.6, 36.02], [[0, 'rgba(255, 230, 176, 0.22)'], [1, 'rgba(255, 230, 176, 0)']]], 1, 'lighter', 722.38, 58.58, 72.04, 72.04],
                     [['radial', [568.8, 189.2, 0, 568.8, 189.2, 36.02], [[0, 'rgba(255, 230, 176, 0.22)'], [1, 'rgba(255, 230, 176, 0)']]], 1, 'lighter', 532.78, 153.18, 72.04, 72.04],
                     [['radial', [379.2, 283.8, 0, 379.2, 283.8, 36.02], [[0, 'rgba(255, 230, 176, 0.22)'], [1, 'rgba(255, 230, 176, 0)']]], 1, 'lighter', 343.18, 247.78, 72.04, 72.04]],
                     {'under': [[{}, {}, {}, 0],
                            [['#FFE6B0', 0.16, 'source-over', 0, 0, 948, 473]]],
                     'veil': [[{}, {'#000': 2, '#fff7d0': 14}, {}, 0],
                            []]}],
        })

    def test_what_a_phone_draws(self):
        pieces = self.pieces
        # the smaller budgets of a phone: a terrain keeps two near places and the weather's kinds share the other 14 -- the
        # rain alone is 12 + 3 + 1 and a sandstorm beside a grass terrain 5 + 8 + 1 + 2, as the spec has it; the tiles are
        # smaller (three by three of the grid, two passes of three by three of grass), the band of clouds one tile, two lens
        # spots in the sun

        self.assertEqual({name: seen(one) for name, one in pieces['field_phone'].items()}, {
            'electric': [True, [0, 1],
                     {'air': [['electric', 0, 2]], 'ground': [['electric', 6]]},
                     [{'under': 1, 'veil': 1}, {'#ffe68d': 6}, {'#f3d46e': 1}, 5],
                     [],
                     {'under': [[{'electric_grid': 9}, {}, {}, 0],
                            []],
                     'veil': [[{}, {'#000': 2, '#ffe68d': 2}, {}, 0],
                            []]}],
            'grass': [True, [0, 1],
                     {'air': [['grass', 0, 2]], 'ground': [['grass', 0]]},
                     [{'under': 1, 'veil': 1}, {}, {}, 0],
                     [],
                     {'under': [[{'grass': 18}, {}, {}, 0],
                            []],
                     'veil': [[{}, {'#000': 2, '#bfed82': 2}, {}, 0],
                            []]}],
            'mist': [True, [0, 1],
                     {'air': [['mist', 0, 2]], 'ground': [['mist', 7]]},
                     [{'under': 1, 'veil': 2}, {}, {}, 0],
                     [],
                     {'under': [[{}, {}, {}, 0],
                            []],
                     'veil': [[{}, {'#000': 2, 'radial(0,0,0,0,0,175.5)': 2, 'radial(0,0,0,0,0,392)': 7}, {}, 0],
                            [[['linear', [0, 0, 46.8, 0], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]], 1, 'destination-out', 0, 0, 46.8, 560],
                            [['linear', [390, 0, 343.2, 0], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]], 1, 'destination-out', 343.2, 0, 46.8, 560],
                            [['linear', [0, 0, 0, 78.4], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]], 1, 'destination-out', 0, 0, 390, 78.4],
                            [['linear', [0, 560, 0, 481.6], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]], 1, 'destination-out', 0, 481.6, 390, 78.4]]]}],
            'psychic': [True, [0, 1],
                     {'air': [['psychic', 0, 2]], 'ground': [['psychic', 0]]},
                     [{'psychic_sigil': 2, 'under': 1, 'veil': 1}, {}, {}, 0],
                     [],
                     {'under': [[{}, {}, {}, 0],
                            [[['radial', [195, 280, 170.61, 195, 280, 341.21], [[0, 'rgba(197, 160, 238, 0)'], [1, 'rgba(197, 160, 238, 0.2)']]], 1, 'source-over', 0, 0, 390, 560]]],
                     'veil': [[{}, {'#000': 2}, {'#ffcefd': 2}, 2],
                            []]}],
            'rain': [True, [0, 1],
                     {'air': [['rain', 0, 12], ['rain', 1, 3], ['rain', 2, 1]], 'ground': [['rain', 70]]},
                     [{'under': 1, 'veil': 2}, {}, {'#b3d6ff': 70}, 70],
                     [],
                     {'under': [[{'rain_clouds': 1}, {}, {}, 0],
                            [['#102C49', 0.32, 'source-over', 0, 0, 390, 560]]],
                     'veil': [[{'rain_clouds': 2}, {'#000': 2}, {'#ceebff': 16}, 15],
                            [[['linear', [0, 112, 0, 280], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]], 1, 'destination-out', 0, 0, 390, 280]]]}],
            'rain+electric': [True, [0, 1],
                     {'air': [['electric', 0, 2], ['rain', 0, 11], ['rain', 1, 2], ['rain', 2, 1]], 'ground': [['rain', 66], ['electric', 4]]},
                     [{'under': 1, 'veil': 2}, {'#ffe68d': 4}, {'#b3d6ff': 66, '#f3d46e': 1}, 71],
                     [],
                     {'under': [[{'electric_grid': 9, 'rain_clouds': 1}, {}, {}, 0],
                            [['#102C49', 0.32, 'source-over', 0, 0, 390, 560]]],
                     'veil': [[{'rain_clouds': 2}, {'#000': 2, '#ffe68d': 2}, {'#ceebff': 14}, 13],
                            [[['linear', [0, 112, 0, 280], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]], 1, 'destination-out', 0, 0, 390, 280]]]}],
            'sand': [True, [0, 1],
                     {'air': [['sand', 0, 6], ['sand', 1, 9], ['sand', 2, 1]], 'ground': [['sand', 70]]},
                     [{'under': 1, 'veil': 1}, {'#ffe6aa': 35}, {'#ffda90': 35}, 35],
                     [],
                     {'under': [[{}, {}, {}, 0],
                            [['#925E30', 0.28, 'source-over', 0, 0, 390, 560],
                            [['linear', [0, 0, 202.8, 0], [[0, 'rgba(190, 145, 91, 0.62)'], [1, 'rgba(206, 173, 117, 0)']]], 1, 'source-over', 0, 0, 202.8, 560]]],
                     'veil': [[{'dust_cloud': 1}, {'#000': 2, '#ffe6aa': 9}, {'#ffda90': 6}, 6],
                            []]}],
            'sand+grass': [True, [0, 1],
                     {'air': [['grass', 0, 2], ['sand', 0, 5], ['sand', 1, 8], ['sand', 2, 1]], 'ground': [['sand', 70], ['grass', 0]]},
                     [{'under': 1, 'veil': 1}, {'#ffe6aa': 35}, {'#ffda90': 35}, 35],
                     [],
                     {'under': [[{'grass': 18}, {}, {}, 0],
                            [['#925E30', 0.28, 'source-over', 0, 0, 390, 560],
                            [['linear', [0, 0, 202.8, 0], [[0, 'rgba(190, 145, 91, 0.62)'], [1, 'rgba(206, 173, 117, 0)']]], 1, 'source-over', 0, 0, 202.8, 560]]],
                     'veil': [[{'dust_cloud': 1}, {'#000': 2, '#bfed82': 2, '#ffe6aa': 8}, {'#ffda90': 5}, 5],
                            []]}],
            'snow': [True, [0, 1],
                     {'air': [['snow', 0, 13], ['snow', 1, 3]], 'ground': [['snow', 70]]},
                     [{'under': 1, 'veil': 1}, {'#e1f5ff': 70}, {}, 0],
                     [],
                     {'under': [[{}, {}, {}, 0],
                            [['#C9E9FF', 0.2, 'source-over', 0, 0, 390, 560],
                            [['linear', [0, 0, 62.4, 0], [[0, 'rgba(201, 233, 255, 0.42)'], [1, 'rgba(201, 233, 255, 0)']]], 1, 'source-over', 0, 0, 62.4, 560],
                            [['linear', [390, 0, 327.6, 0], [[0, 'rgba(201, 233, 255, 0.42)'], [1, 'rgba(201, 233, 255, 0)']]], 1, 'source-over', 327.6, 0, 62.4, 560],
                            [['linear', [0, 0, 0, 112], [[0, 'rgba(201, 233, 255, 0.42)'], [1, 'rgba(201, 233, 255, 0)']]], 1, 'source-over', 0, 0, 390, 112],
                            [['linear', [0, 560, 0, 448], [[0, 'rgba(201, 233, 255, 0.42)'], [1, 'rgba(201, 233, 255, 0)']]], 1, 'source-over', 0, 448, 390, 112]]],
                     'veil': [[{'snowflakes': 16}, {'#000': 2}, {}, 0],
                            []]}],
            'sun': [True, [0, 1],
                     {'air': [['sun', 0, 14]], 'ground': [['sun', 40]]},
                     [{'sun_rays': 1, 'under': 1, 'veil': 1}, {'#fff3ba': 40}, {}, 0],
                     [[['radial', [312, 112, 0, 312, 112, 23.2], [[0, 'rgba(255, 230, 176, 0.22)'], [1, 'rgba(255, 230, 176, 0)']]], 1, 'lighter', 288.8, 88.8, 46.4, 46.4],
                     [['radial', [234, 224, 0, 234, 224, 23.2], [[0, 'rgba(255, 230, 176, 0.22)'], [1, 'rgba(255, 230, 176, 0)']]], 1, 'lighter', 210.8, 200.8, 46.4, 46.4]],
                     {'under': [[{}, {}, {}, 0],
                            [['#FFE6B0', 0.16, 'source-over', 0, 0, 390, 560]]],
                     'veil': [[{}, {'#000': 2, '#fff7d0': 14}, {}, 0],
                            []]}],
        })

    def test_what_stands_is_laid_once_and_copied_while_nothing_changes(self):
        pieces = self.pieces
        # rain over a grass terrain, 100 ms after the frame that laid them: the still part (the tint, the band of clouds,
        # the tiles) is not laid again, its canvas is copied; what moves is drawn -- the clouds over the felt, the rain
        self.assertEqual(
            seen(pieces["field_twice"]),
            [True,
             [0, 1],
             {'air': [['grass', 0, 8], ['rain', 0, 46], ['rain', 1, 10], ['rain', 2, 6]],
              'ground': [['rain', 90], ['grass', 0]]},
             [{'under': 1, 'veil': 1}, {}, {'#b3d6ff': 90}, 90],
             [],
             {'under': [[{}, {}, {}, 0], []],
              'veil': [[{'rain_clouds': 2}, {}, {}, 0],
                       [[['linear', [0, 94.6, 0, 236.5], [[0, 'rgba(0, 0, 0, 1)'], [1, 'rgba(0, 0, 0, 0)']]],
                         1,
                         'destination-out',
                         0,
                         0,
                         948,
                         236.5]]]}])
        # before the pictures of the pack are here the rain falls and the still part is copied without them; a picture that
        # cannot be read is not asked for again, and what it would have drawn is left out, nothing else
        self.assertEqual(
            pieces["field_waiting"],
            {'fillRects': [],
             'fills': {},
             'lines': 90,
             'pictures': {'under': 1},
             'rects': [],
             'strokes': {'#b3d6ff': 90}})

    def test_one_layer_off_leaves_the_other_as_it_stood(self):
        # a sandstorm beside a grass terrain, then the weather off: the tiles alone, no tint and no wall of sand left, and no
        # grain of sand planned; then the weather alone where it was off before: the tint and the wall, no tile
        self.assertEqual(
            self.pieces["field_alone"],
            [[{'air': [['grass', 0, 8]], 'ground': [['grass', 0]]}, {'grass': 24}, []],
             [{'air': [['sand', 0, 24], ['sand', 1, 40], ['sand', 2, 6]], 'ground': [['sand', 70]]},
              {},
              ['#925E30',
               ['linear', [0, 0, 492.96, 0], [[0, 'rgba(190, 145, 91, 0.62)'], [1, 'rgba(206, 173, 117, 0)']]]]]])

    def test_a_crossfade_shares_the_budget_between_the_two_weathers(self):
        pieces = self.pieces
        # the rain goes and the snow comes: 100 ms in, both are drawn the weaker for their age and their kinds share ONE
        # budget (40 + 10 + 46 + 10 + 6 = 112 into 80: 29, 7, 33, 7, 4) and so do the far particles (70 + 90 into 220: all);
        # 500 ms in the rain is gone
        crossing, crossed = pieces["field_crossing"], pieces["field_crossed"]
        self.assertEqual(
            (crossing[0], crossing[1]["fills"], crossing[1]["strokes"], crossing[2], crossed),
            ({'air': [['snow', 0, 29], ['snow', 1, 7], ['rain', 0, 33], ['rain', 1, 7], ['rain', 2, 4]],
              'ground': [['snow', 70], ['rain', 90]]},
             {'#e1f5ff': 70},
             {'#b3d6ff': 90},
             ['weather:snowscape', 'weather:rain_dance'],
             [{'air': [['snow', 0, 40], ['snow', 1, 10]], 'ground': [['snow', 70]]}, ['weather:snowscape']]))

    def test_where_nothing_may_move_only_what_stands_and_nothing_where_the_field_is_off(self):
        pieces = self.pieces
        # 极速: the tint, the wall of sand, the glow and the sigil AS IT STANDS are laid once and copied; no sheet is made,
        # no particle is drawn, no frame is asked for
        self.assertEqual(
            [seen(pieces["field_fast"][0]), pieces["field_fast"][1]],
            [[False,
              [0, -1],
              {'air': [['psychic', 0, 8], ['sand', 0, 24], ['sand', 1, 40], ['sand', 2, 6]],
               'ground': [['sand', 70], ['psychic', 0]]},
              [{'under': 1}, {}, {}, 0],
              [],
              {'under': [[{'psychic_sigil': 2}, {}, {}, 0],
                         [['#925E30', 0.28, 'source-over', 0, 0, 948, 473],
                          [['linear',
                            [0, 0, 492.96, 0],
                            [[0, 'rgba(190, 145, 91, 0.62)'], [1, 'rgba(206, 173, 117, 0)']]],
                           1,
                           'source-over',
                           0,
                           0,
                           492.96,
                           473],
                          [['radial',
                            [474, 236.5, 264.86, 474, 236.5, 529.72],
                            [[0, 'rgba(197, 160, 238, 0)'], [1, 'rgba(197, 160, 238, 0.2)']]],
                           1,
                           'source-over',
                           0,
                           0,
                           948,
                           473]]]}],
             False])
        # the page asked that nothing move: the frost of the snow and the banks of the mist stand in the still part
        self.assertEqual(pieces["field_calm"], [{"under": 1}, False])
        # the dynamic field off: nothing at all, neither tint nor particle, and no canvas made off the page
        self.assertEqual(
            [seen(pieces["field_off"][0]), pieces["field_off"][1]],
            [[False,
              [-1, -1],
              {'air': [['rain', 0, 46], ['rain', 1, 10], ['rain', 2, 6]], 'ground': [['rain', 90]]},
              [{}, {}, {}, 0],
              [],
              {}],
             False])
        # three steps down the ladder (what a page short of power was given before the ladder): half the room in the air and on the
        # ground, and no cloud of dust; a terrain keeps three fifths of its own life -- four of the mist's seven banks -- and its near
        # places
        self.assertEqual(pieces["field_thin"], {"air": [["sand", 0, 15], ["sand", 1, 25], ["sand", 2, 0]], "ground": [["sand", 70]]})
        self.assertEqual(
            pieces["field_thinMist"],
            {'air': [['mist', 0, 3], ['snow', 0, 30], ['snow', 1, 7]], 'ground': [['snow', 70], ['mist', 4]]})

    def test_the_field_keeps_time_by_the_clock_that_really_passes(self):
        # a game played faster hurries the one-shot animations, not the weather (the spec's 4.2): a layer set when 4000 ms
        # had really passed is a third in 100 ms of that clock and wholly in 400, whatever the show's own clock says
        self.assertEqual(self.pieces["field_clock"],             [[4000], 0.2857142857142857, 1])

    def test_a_weather_with_the_look_of_the_one_that_stands_goes_on_where_it_stood(self):
        # 大晴天 set, then a skill's virtual sunny (the same look): one layer, the one that stood -- its coming is not
        # shown again and nothing goes; the first round's field, told so, crosses to another weather as it always did
        self.assertEqual(
            self.pieces["field_sameLook"],
            [[['sunny', 0, None]], {'sun_rays': 1, 'under': 1}, [['rainy', 1100, None], ['sunny', 0, 1100]]])

    def test_the_way_back_is_the_first_round_s_field_unchanged(self):
        pieces = self.pieces
        # the show told to keep the first round's field (``Show.field2`` false): its own quiet life is drawn -- the two bands
        # of mist of the first round -- and nothing of the second round's; the same for a theme that has the first pack alone;
        # and with no weather and no terrain no frame is asked for
        self.assertEqual(
            (pieces["field_wayBack"][0], pieces["field_wayBack"][1], pieces["field_noPack"]),
            (False,
             [[['radial',
                [9, 406.78, 0, 9, 406.78, 260.15],
                [[0, 'rgba(170, 200, 190, 0.06)'], [1, 'rgba(170, 200, 190, 0)']]],
               1,
               'source-over',
               0,
               0,
               948,
               473],
              [['radial',
                [942, 94.6, 0, 942, 94.6, 260.15],
                [[0, 'rgba(170, 200, 190, 0.06)'], [1, 'rgba(170, 200, 190, 0)']]],
               1,
               'source-over',
               0,
               0,
               948,
               473]],
             [False, pieces["field_wayBack"][1]]))
        self.assertIs(pieces["field_empty"], False)

    def test_the_air_comes_first_covers_the_table_proper_and_no_place_that_carries_a_word(self):
        pieces = self.pieces
        # on the canvas over the table the air is drawn once the clip is set and before what stands and what is played there
        # -- so that no hit and no number is taken out with it --, and again when nothing else is on it
        self.assertEqual(
            pieces["field_order"],
            ['setTransform', 'clearRect', 'save', 'beginPath', 'rect', 'clip', 'air', 'standing', 'save',
             'strokeText', 'fillText', 'restore', 'restore', '--', 'setTransform', 'clearRect', 'save', 'beginPath',
             'rect', 'clip', 'air', 'restore'])
        # the air is the table's own: copied onto the canvas over it where that stands against the canvas under the cards
        # (20 by 10 px here), the table's size and no more -- it never runs on into the console under the table
        self.assertEqual(
            pieces["field_moved"],
            [['drawImage', 'veil', 1, 'source-over', 0, 0, 0, 20, 10, 948, 473], [0, 1]])
        # the places kept clear: the rectangles of the window where the page carries words, a number or a key -- a seat's
        # card whole among them: the air passes the edge of a picture and never crosses one --, rounded to half a pixel;
        # none for what has no size, none for what lies off the page; every class named is one the page writes
        self.assertEqual(
            pieces["field_quiet"],
            [[10, 10, 50, 20], [100.5, 50.5, 80, 14], [-300, -300, 40, 12]])
        self.assertEqual(
            pieces["classes"],
            ['sk-plate', 'sk-plate-name', 'sk-plate-vigour', 'sk-plate-hand', 'sk-equips', 'sk-skills', 'sk-badge',
             'sk-judge', 'sk-plate-marks', 'sk-plate-foot', 'sk-fallen', 'sk-stage', 'sk-pile-count', 'sk-field',
             'sk-top', 'sk-hint', 'sk-log', 'sk-keys', 'sk-btn', 'sk-banner', 'sk-tray', 'sk-peek', 'sk-waiting',
             'sk-overlay'])
        written = SCRIPT.read_text(encoding="utf-8") + SCRIPT.with_name("shark.css").read_text(encoding="utf-8")
        self.assertEqual([name for name in pieces["classes"] if name not in written], [])

    def test_a_frame_of_the_air_that_throws_is_given_up_counted_and_no_air_comes_again(self):
        # the canvas over the table keeps what stands on it (its jobs are not let go, as they would be by a frame of ITS OWN
        # that throws); the fault is counted once; the second frame asks nothing more of the air; and the field being set
        # again lets the air be drawn again
        self.assertEqual(self.pieces["field_torn"], [1, True, True, False])


# ---- 5: the seat slots (F02, F03) ----------------------------------------------------------------------------------------

SLOT_BASE = 87
"""The stop of the fixed duel whose model the hand-made models of the seats are written over (甘宁 against 孙权, both alive)."""


def _rules_of_the_slots() -> dict:
    """The rules' own words for what stands over a seat, from the engine itself: over a duel of 甘宁 and 孙权 with the pack
    万象天境 on, nothing is played but 治愈铃声 -- the sandstorm and 撒菱 are set by the rules' own way (``set_environment``), a loss
    of vigour that no hazard names is dealt by ``lose_hp`` (a skill's cost), and the preparation and the end of the turn of 孙权
    are run by hand (治愈铃声, an aura until 2027-01-03, is a trick since: the only card played here) --, and
    at each moment the sentences of the log (those the other seat is told too) and what the model carries for what stood
    are kept.  A test that typed a sentence of the rules would only agree with itself."""
    from tests.skill_case import Router, clear_hand, drive, equip, find, give, play, scene

    engine = scene(("ganning", "sunquan"), environments=True)
    theme = Theme.load()
    names = {player.player_id: engine._hero_name(player) for player in engine.state.players}
    sunquan = engine._player("AI1")
    said, stood = {}, {}

    def moment(name, run):
        mark = len(engine.logs)
        run()
        said[name] = [one.text for one in engine.logs[mark:] if not one.private_to]
        stood[name] = {item[0]: presenter.environment_view(item, names, theme) for item in engine.environments_view()}

    def whole_again():
        sunquan.hp = sunquan.max_hp

    moment("weather", lambda: engine.set_environment("sandstorm", "P1", None, card_id=find(engine, "sandstorm")))
    moment("cost", lambda: drive(engine, engine.lose_hp("AI1", 1)))              # 4 -> 3: the sentence says so
    moment("spikes", lambda: engine.set_environment("spikes", "P1", "AI1", card_id=find(engine, "spikes")))
    moment("toll", lambda: drive(engine, engine._hazard_in_preparation(engine.environment_of("AI1", "hazard"), sunquan)))
    whole_again()
    # 治愈铃声, a trick since 2027-01-03: 甘宁 uses it at the seat over a hazard come to stand anew -- its declaration is one
    # stop of the page (the cue ``play``), what it takes off the seat comes with the lines after
    moment("anew", lambda: engine.set_environment("spikes", "P1", "AI1", card_id=find(engine, "spikes")))
    moment("bell", lambda: play(engine, f"play:heal_bell:{give(engine, 'P1', 'heal_bell')[0]}:AI1", Router({})))
    said["rung"], said["bell"] = said["bell"][1:], said["bell"][:1]
    # 隐形岩 over a seat that wears something and keeps it on: the point is lost
    equip(engine, "AI1", "renwang_shield")
    moment("stealth_rock", lambda: engine.set_environment("stealth_rock", "P1", "AI1", card_id=find(engine, "stealth_rock")))
    moment("stone", lambda: drive(engine, engine._hazard_in_preparation(engine.environment_of("AI1", "hazard"), sunquan),
                                  Router({"environment_stealth_rock": "lose"})))
    whole_again()
    # 毒菱 at the end of the turn of a seat that has a card it may not throw away (marked) and but one point left
    moment("toxic_spikes", lambda: engine.set_environment("toxic_spikes", "P1", "AI1", card_id=find(engine, "toxic_spikes")))
    clear_hand(engine, "AI1")
    engine.cut("AI1", give(engine, "AI1", "sha")[0])
    sunquan.hp = 1
    moment("toxic", lambda: drive(engine, engine._environment_end(sunquan)))
    sunquan.alive, sunquan.hp = True, sunquan.max_hp          # the scene's seat was let die there: it stands again
    # 白雾 calls off a skill of another seat that was about to make a card of its owner's leave; 神秘守护 throws a delayed trick out
    moment("mist", lambda: engine.set_environment("mist", "P1", "AI1", card_id=find(engine, "mist")))
    engine._skill_owners.append("P1")
    kept = give(engine, "AI1", "shan")[0]
    moment("kept", lambda: drive(engine, engine._environment_mist_keeps(kept, None), Router({"environment_mist": "cancel"})))
    engine._skill_owners.pop()
    moment("safeguard", lambda: engine.set_environment("safeguard", "P1", "AI1", card_id=find(engine, "safeguard")))
    moment("cleared", lambda: drive(engine, engine._environment_safeguard(sunquan, find(engine, "indulgence")),
                                     Router({"environment_safeguard": "clear"})))
    moment("locked", lambda: (engine.set_environment("spikes", "P1", "AI1", card_id=find(engine, "spikes")),
                              engine.set_environment("haze", "P1", "AI1", card_id=find(engine, "haze"))))
    whole_again()
    engine._player("P1").hp = 2                                # the sandstorm takes from him whose vigour is the highest
    moment("sand", lambda: drive(engine, engine._weather_at_the_end(engine.environment_of(None, "weather"), sunquan)))   # at the end of a turn since 2027-01-03
    card = stood["weather"]["weather"]["card"]["id"]
    tiles = {"weather": [("weather", "sandstorm", card, "P1", None, 1)], "none": []}
    return {"lines": said, "entries": stood, "theme": theme,
            "field": {name: presenter.field_view({"environment": standing}, names, theme) for name, standing in tiles.items()}}


def seat_case(base: dict) -> list[dict]:
    """The models of the counterexample of the spec's 5 (F03), made by hand over ``base`` -- only its shape is the game's:
    the sandstorm and 撒菱 on the table (治愈铃声, the third of the counterexample while it was an aura, is a trick since
    2027-01-03: used at the seat), 孙权 whole and 甘宁 at 2.  A loss of vigour no hazard names (a skill's cost) comes first, then
    撒菱 comes to stand and takes its toll -- and goes for it, as the rules have it since 2027-01-03 --; made whole again,
    撒菱 anew and 治愈铃声 declared at the seat, then what it takes off; then 隐形岩 comes to stand and takes its toll; last the
    sandstorm's toll, and 铁索连环's lock over a seat that has a hazard and an aura.  The sentences are the rules' own
    (``_rules_of_the_slots``), the entries of the model are what the presenter writes for them, and the cue of each loss is
    what ``lose_hp`` raises: ``damage``, with its sentence."""
    rules = _rules_of_the_slots()
    theme, models, seq, vigour = rules["theme"], [], base["seq"], [base["seats"][-1]["max_hp"]]

    def lines_of(texts):                                      # a line of the log as the presenter writes it, by the rules' words
        nonlocal seq
        out = []
        for text in texts:
            seq += 1
            out.append(presenter._log_line({"seq": seq, "turn": base["turn"], "text": text, "private": False, "cards": []}, theme))
        return out

    def model(said, *, tiles="none", environments=None, lost=False, whole_again=False, cue=False):
        """One stop: what the log says, what stands over the table and over 孙权 (``environments``: the moment of the rules whose
        entries are carried), whether he lost one (``lost``; the cue of the stage tells it where ``cue``) or was made whole."""
        nonlocal seq
        seq += 10
        one = copy.deepcopy(base)
        one["seq"], one["log"], one["table"]["field"] = seq, lines_of(said), copy.deepcopy(rules["field"][tiles])
        one["stage"] = {"kind": None, "text": "", "actor": None, "cards": [], "targets": [], "damage": False, "name": None, "line": ""}
        vigour[0] = vigour[0] - 1 if lost else base["seats"][-1]["max_hp"] if whole_again else vigour[0]
        for seat in one["seats"]:
            seat.pop("environment", None)
            seat["states"] = []
            seat["hp"] = seat["max_hp"] - (2 if seat["id"] == "P1" else 0) if seat["id"] == "P1" else vigour[0]
            if seat["id"] == "AI1" and environments:
                seat["environment"] = copy.deepcopy([rules["entries"][environments][slot] for slot in sorted(rules["entries"][environments])
                                                     if slot.endswith((".hazard", ".aura"))])
        if cue:
            sentence = said[-1]
            one["stage"] = {"kind": "damage", "text": MINUS + "1", "actor": "AI1", "cards": [], "targets": ["AI1"], "damage": True, "name": None,
                            "line": sentence, "lines": {"AI1": sentence[len(one["seats"][-1]["hero"]["name"]):]}}
        models.append(one)
        return one

    lines = rules["lines"]
    model([])                                                                   # the table as it stands
    model(lines["weather"], tiles="weather")
    model(lines["cost"], lost=True, cue=True)                                   # a skill's cost: the number alone
    model(lines["spikes"], environments="spikes")                               # 撒菱 comes to stand
    model(lines["toll"], lost=True, cue=True)                                   # its toll: the hazard goes with it
    model(lines["anew"], environments="spikes", whole_again=True)             # made whole again, and 撒菱 comes to stand anew
    model(lines["bell"], environments="spikes")                                # 治愈铃声 is declared at the seat over the hazard
    model(lines["rung"])                                                        # it takes the hazard off
    model(lines["stealth_rock"], environments="stealth_rock")                   # 隐形岩 comes to stand
    model(lines["stone"], environments="stealth_rock", lost=True, cue=True)     # its toll
    model([], environments="stealth_rock", whole_again=True)                    # made whole again
    model(lines["sand"], lost=True, cue=True)                                   # the sandstorm's toll
    locked = model(lines["locked"], environments="locked")                      # a hazard and an aura come to stand over the seat
    locked["seats"][-1]["states"] = [{"id": "chained", "name": "铁索连环"}]         # and the iron chain locks it
    return models

SHOW_SLOTS = {"stealth_rock": "hazard", "spikes": "hazard", "toxic_spikes": "hazard", "sticky_web": "hazard",
              "haze": "aura", "mist": "aura", "safeguard": "aura",
              "tailwind": "aura", "aqua_ring": "aura", "light_screen": "aura", "reflect": "aura"}
"""What the spec's table says of each environment: its slot (钉子 or 光环).  The four auras of 2027-01-03 are the
rules' since the user gave the pack new texts; 治愈铃声, the spec's fourth aura, is a trick since."""
SHOW_UNDRAWN = ["aqua_ring", "light_screen", "reflect", "tailwind"]
"""The auras the second pack has no picture of yet: a shape stands for them (``SLOT_SHAPE``)."""


class SeatTests(unittest.TestCase):
    """The second round's seat slots (the spec's 5; F02, F03): a seat's hazard and its aura are tracked instance by instance --
    ``(seat, slot, visible instance)``, the instance known by its name, its card and who set it --, and what stands over the
    seat is the second pack's own picture where the pack lays it, by the instance's own age on the clock that really passes;
    what the rules say in as many words is shown, and nothing else: a toll where the loss is confirmed (the cue of the stage
    or the vigour), a shine where 白雾 or 神秘守护 acted, the number alone for any other loss; the first round's way is the way
    back.  The arithmetic and the drawings are run in node on shows of their own (``seat_*`` of the pieces); the counterexample
    of the spec is read off the bridge over hand-made models whose words are the rules' own."""

    @classmethod
    def setUpClass(cls):
        base, cls.rules = reel(DUEL)[SLOT_BASE], _rules_of_the_slots()
        cls.said = [text for texts in cls.rules["lines"].values() for text in texts]
        cls.pieces = _run({"pieces": {"model": base, "kit": _kit(), "sentences": cls.said}})["pieces"]
        cls.steps = _bridge([seat_case(base)], again=True)["steps"]

    def test_the_sentences_the_show_reads_are_the_rules_own(self):
        """The show reads the rules' sentences, never the state of the table alone (仅凭在场状态选来源): what the script makes of
        each sentence the engine says of a seat's environments -- the toll of each hazard and of the sandstorm, 白雾's calling
        off a move, 神秘守护's throwing a delayed trick out, and the sentences around them that tell nothing of the kind: what
        was set, what covered what, what was removed, a loss no hazard names --, read off ``slotSentence``.  The sentences are
        the engine's own, had with nothing played (``_rules_of_the_slots``)."""
        self.assertEqual(
            self.pieces["seat_sentences"],
                [
                    ['【沙暴】置于全场的天气槽（甘宁放置，持续至设置者放置后的下个普通回合结束）。', None],
                    ['孙权失去1点体力（当前3）。', None],
                    ['【撒菱】置于孙权的钉子槽（甘宁放置，持续至目标放置后的第二个普通回合结束）。', None],
                    ['撒菱：孙权的装备区没有牌，失去1点体力。', ['toll', 'spikes', '孙权的装备区没有牌，']],
                    ['孙权失去1点体力（当前2）。', None],
                    ['【撒菱】触发后移除，进入弃牌堆。', None],
                    ['【撒菱】置于孙权的钉子槽（甘宁放置，持续至目标放置后的第二个普通回合结束）。', None],
                    ['甘宁使用【治愈铃声】。', None],
                    ['无懈响应链结束，当前目标的锦囊效果生效。', None],
                    ['【撒菱】被【治愈铃声】移除，进入弃牌堆。', None],
                    ['治愈铃声：孙权的【撒菱】被移除。', None],
                    ['【隐形岩】置于孙权的钉子槽（甘宁放置，持续至目标放置后的第二个普通回合结束）。', None],
                    ['隐形岩：孙权失去1点体力。', ['toll', 'stealth_rock', '孙权']],
                    ['孙权失去1点体力（当前3）。', None],
                    ['【隐形岩】触发后移除，进入弃牌堆。', None],
                    ['【毒菱】置于孙权的钉子槽（甘宁放置，持续至目标放置后的第二个普通回合结束）。', None],
                    ['毒菱：孙权的手牌数不小于体力值，失去1点体力。', ['toll', 'toxic_spikes', '孙权的手牌数不小于体力值，']],
                    ['孙权失去1点体力（当前0）。', None],
                    ['孙权阵亡，身份公开。', None],
                    ['【毒菱】随孙权阵亡清除，进入弃牌堆。', None],
                    ['对局结束：玩家阵营胜利。', None],
                    ['【白雾】置于孙权的光环槽（甘宁放置，持续至目标放置后的下个普通回合结束）。', None],
                    ['白雾：孙权取消此次移动。', ['lit', 'mist', '孙权']],
                    ['【白雾】被【神秘守护】覆盖，进入弃牌堆。', None],
                    ['【神秘守护】置于孙权的光环槽（甘宁放置，持续至目标放置后的下个普通回合结束）。', None],
                    ['神秘守护：孙权弃置判定区的【乐不思蜀】。', ['lit', 'safeguard', '孙权']],
                    ['【神秘守护】发动后移除，进入弃牌堆。', None],
                    ['【撒菱】置于孙权的钉子槽（甘宁放置，持续至目标放置后的第二个普通回合结束）。', None],
                    ['【黑雾】置于孙权的光环槽（甘宁放置，持续至目标放置后的下个普通回合结束）。', None],
                    ['沙暴：孙权的体力值为全场最高且高于全场最低体力值，失去1点体力。', ['toll', '沙暴', '孙权的体力值为全场最高且高于全场最低体力值，']],
                    ['孙权失去1点体力（当前3）。', None],])

    def test_the_eleven_environments_of_a_seat_and_where_the_pack_lays_each(self):
        """(F02's list)  The eleven the rules know as a seat's own -- four hazards, seven auras --, each in the slot its card
        says; the picture that plays once over a seat when a hazard takes its toll; how long one is in and out (300 ms); a
        picture under 48 px is seen at 0.6; where the pack lays each over a picture 100 by 120 (the stones above, the
        spikes at the feet, the web at the top left corner) and the one over the whole card 110 by 182.  The pack has a
        picture of seven of the eleven: its eighth, 治愈铃声, was an aura until 2027-01-03 and is a trick since, and the
        four auras of that day have none yet -- laid as 白雾 is, a shape standing for them (``SLOT_SHAPE``)."""
        pieces, pack = self.pieces, _kit()["r2"]["atlases"]
        from pokeshark.data.cards import CARD_KIND_BY_ID
        from pokeshark.engine.environment import LOCAL_KINDS
        kinds, strikes = pieces["seat_kinds"][0], pieces["seat_kinds"][1]
        self.assertEqual((kinds, sorted(LOCAL_KINDS)), (sorted(SHOW_SLOTS), sorted(SHOW_SLOTS)))            # the script's eleven are the rules' eleven
        self.assertEqual({kind: CARD_KIND_BY_ID[kind].subtype for kind in kinds}, SHOW_SLOTS)   # each in the slot its card says
        self.assertEqual(sorted(kind for kind, slot in SHOW_SLOTS.items() if slot == "hazard"), ["spikes", "stealth_rock", "sticky_web", "toxic_spikes"])
        self.assertEqual(sorted(kind for kind, slot in SHOW_SLOTS.items() if slot == "aura"),
                         ["aqua_ring", "haze", "light_screen", "mist", "reflect", "safeguard", "tailwind"])
        # the three hazards that take a vigour have a strike of their own, none for 黏黏网; how long one is in and out; how small a
        # picture is seen less
        self.assertEqual(
            pieces["seat_kinds"][1:],
            [{'spikes': 'spike_strike', 'stealth_rock': 'rock_strike', 'toxic_spikes': 'toxic_strike'}, 300, 48])
        # every picture of a slot loops and draws ``lighter`` save 黑雾; every strike plays once, as long as the spec's table says
        self.assertEqual([(pack[strikes[kind]]["loop"], pack[strikes[kind]]["durationMs"]) for kind in ("stealth_rock", "spikes", "toxic_spikes")],
                         [(False, 450), (False, 420), (False, 480)])
        # the seven the pack has a picture of; its picture of 治愈铃声 is no slot's since 2027-01-03, and the four auras of that
        # day wait for theirs
        drawn = sorted(kind for kind in kinds if kind in pack)
        self.assertEqual((drawn, "heal_bell" in pack, [kind for kind in SHOW_UNDRAWN if kind in pack]),
                         (["haze", "mist", "safeguard", "spikes", "stealth_rock", "sticky_web", "toxic_spikes"], True, []))
        self.assertEqual([(kind, pack[kind]["loop"], pack[kind]["blend"]) for kind in drawn],
                         [(kind, True, "source-over" if kind == "haze" else "lighter") for kind in drawn])
        self.assertEqual(
            pieces["seat_place"],
                [
                    ['aqua_ring', [150, 110, 118, 141.6], [150, 74, 110, 110]],
                    ['haze', [150, 110, 108, 139.2], [150, 74, 110, 110]],
                    ['light_screen', [150, 110, 118, 141.6], [150, 74, 110, 110]],
                    ['mist', [150, 110, 118, 141.6], [150, 74, 110, 110]],
                    ['reflect', [150, 110, 118, 141.6], [150, 74, 110, 110]],
                    ['safeguard', [150, 100, 100, 100], [150, 110, 145.2, 225.68]],
                    ['spikes', [150, 134, 112, 92], [150, 74, 110, 110]],
                    ['stealth_rock', [150, 70.7, 99, 93], [150, 74, 110, 110]],
                    ['sticky_web', [131, 81, 78, 78], [150, 74, 110, 110]],
                    ['tailwind', [150, 110, 118, 141.6], [150, 74, 110, 110]],
                    ['toxic_spikes', [150, 134, 112, 92], [150, 74, 110, 110]],])

    def test_what_is_tracked_as_the_models_come(self):
        """(F02: 同一实例重绘沿用相位；同名覆盖只有在确认实例更替时才交叉淡化；移除或到期按槽位 300 ms 淡出)  An instance is
        known by its name, its card and who set it; the same instance stands on over models drawn again; one that is
        replaced goes out as the other comes in, both half-seen at 150 ms; one the model no longer has goes out over
        300 ms and its entry goes with it (the canvas asks for no frame for nothing); another game and the table left
        clear everything.  Where nothing may move -- 极速, a reduced motion, the dynamic field off -- an instance stands
        whole and still at once, and one that goes is let go at once."""
        track = self.pieces["seat_track"]
        # an instance with the name, its card and who set it; its entry never still where the table has its quiet life
        self.assertEqual(
            track["come"],
                [[['AI1:hazard', 'spikes', 'c1', 'P1', 0]], [['slot:AI1:hazard:spikes', False]], []])
        # the same model drawn again, and the next one with the same instance: the SAME instance (its phase is kept)
        self.assertEqual(
            track["same"],
                [True, [['AI1:hazard', 'spikes', 'c1', 'P1', 0]], [['slot:AI1:hazard:spikes', False]]])
        # a hazard and an aura are two slots: two instances
        self.assertEqual(
            track["both"],
                [
                    [['AI1:aura', 'mist', 'c2', 'P1', 1000], ['AI1:hazard', 'spikes', 'c1', 'P1', 0]],
                    [['slot:AI1:hazard:spikes', False], ['slot:AI1:aura:mist', False]],])
        # both replaced -- the hazard by another name, the fog by the same name set as another card (the rules never set one
        # of the same name over one that stands): the old go out as the new come in
        self.assertEqual(
            track["crossed"],
                [
                    [['AI1:aura', 'mist', 'c9', 'P1', 1200], ['AI1:hazard', 'stealth_rock', None, 'P1', 1200]],
                    [['AI1', 'hazard', 'spikes', 1200], ['AI1', 'aura', 'mist', 1200]],
                    [
                        ['slot:AI1:hazard:stealth_rock', False],
                        ['slot:AI1:aura:mist', False],
                        ['slot:AI1:hazard:spikes:out', False],
                        ['slot:AI1:aura:mist:out', False],],
                    [],])
        self.assertEqual(
            track["half"],
                [
                    ['slot:AI1:hazard:stealth_rock', False],
                    ['slot:AI1:aura:mist', False],
                    ['slot:AI1:hazard:spikes:out', False],
                    ['slot:AI1:aura:mist:out', False],])
        # nothing left: both go out, and their entries with them once their 300 ms are over
        self.assertEqual(
            track["gone"],
            [[],
             [['AI1', 'hazard', 'stealth_rock', 1500], ['AI1', 'aura', 'mist', 1500]],
             [['slot:AI1:hazard:stealth_rock:out', False], ['slot:AI1:aura:mist:out', False]]])
        self.assertEqual(
            track["over"],
            [[], [], 0, False])
        self.assertEqual(
            track["newGame"],
            [[['AI1:hazard', 'spikes', 'c1', 'P1', 2000]], [['slot:AI1:hazard:spikes', False]], False])
        self.assertEqual(
            track["off"],
            [[], [], []])
        # 极速, the page's reduced motion, the dynamic field off
        self.assertEqual(
            track["calm"],
            [[[['slot:AI1:hazard:spikes', True]], False, [], []],
             [[['slot:AI1:hazard:spikes', True]], False, [], []],
             [[['slot:AI1:hazard:spikes', True]], False, [], []]])

    def test_the_way_back_is_the_first_round_s_way(self):
        """(保留原版回退)  ``Show.seats2`` false, or a theme that has the first kit alone: nothing is tracked, nothing stands
        over a seat, and the first kit's burst is played where a hazard or an aura comes as it always was.  With the second
        pack: no burst (its picture comes in in its place), and where the pack lacks the picture of one environment the
        burst is played for that one.  What a card wears: the corner ticks of a hazard stay, the golden glow of an aura is
        the first round's and is not worn where the pack's picture of it stands."""
        track = self.pieces["seat_track"]
        self.assertEqual(
            track["back"],
            [[False, [], [], [['seal', 'AI1', 140, None, None], ['fog', 'AI1', 140, None, None]]],
             [False, [], [], [['seal', 'AI1', 140, None, None], ['fog', 'AI1', 140, None, None]]]])
        self.assertEqual(
            track["burst"],
            [True, []])
        self.assertEqual(
            track["lacking"],
            [True,
             [['fog', 'AI1', 140, None, None]],
             [['AI1:aura', 'mist', None, 'P1', 300], ['AI1:hazard', 'spikes', None, 'P1', 300]]])
        # what the two cards wear -- 甘宁's and 孙权's: the second round's way, the pack without 白雾's picture, the first round's way
        self.assertEqual(
            track["worn"],
            [[[[]], [['has-hazard']]], [[[]], [['has-hazard', 'has-aura']]], [[[]], [['has-hazard', 'has-aura']]]])

    def test_one_frame_of_each_picture_where_there_are_places(self):
        """(F02: 40 px 立绘上先保留轮廓；缺图只降级对应效果：钉子回退几何图形，雾气回退柔团)  At 500 ms of each instance: the frame of
        its own age -- a loop of 1200 ms (撒菱's of 1000) in twelve frames, 256 by 256 in the sheet --, laid where the pack
        lays it (the canvas's box stands at 100, 50; the picture at 200, 100 of the window), in ``lighter`` save 黑雾, which
        first lays a third of black on the picture and draws in ``source-over``; 神秘守护 over the whole card (1.32 by 1.24 of
        it), cut out of the places of the card that carry its words -- its name and its count of vigour here.  Where nothing
        may move: the first frame.  A picture under 48 px: everything at 0.6.  No picture of the pack, or a file that could not be read: stones, spikes, a web, soft drifts -- the four auras of 2027-01-03
        among them, in a colour of each --, a ring;
        a picture still coming: nothing meanwhile."""
        pieces = self.pieces
        self.assertEqual(
            pieces["seat_frames"],
                [
                    [
                        'aqua_ring',
                        [
                            ['fill', 'rgba(130, 205, 240, 0.22)', 0.467],
                            ['fill', 'rgba(130, 205, 240, 0.22)', 0.2],
                            ['fill', 'rgba(130, 205, 240, 0.22)', 0.733],],
                        [
                            ['fill', 'rgba(130, 205, 240, 0.22)', 0.8],
                            ['fill', 'rgba(130, 205, 240, 0.22)', 0.533],
                            ['fill', 'rgba(130, 205, 240, 0.22)', 0.267],],],
                    [
                        'haze',
                        [
                            ['fill', '#000', 0.3],
                            ['drawImage', 'haze', 256, 256, 256, 256, 396, 40.4, 108, 139.2, 1, 'source-over'],],
                        [['fill', '#000', 0.3], ['drawImage', 'haze', 0, 0, 256, 256, 396, 40.4, 108, 139.2, 1, 'source-over']],],
                    [
                        'light_screen',
                        [
                            ['fill', 'rgba(255, 246, 196, 0.24)', 0.467],
                            ['fill', 'rgba(255, 246, 196, 0.24)', 0.2],
                            ['fill', 'rgba(255, 246, 196, 0.24)', 0.733],],
                        [
                            ['fill', 'rgba(255, 246, 196, 0.24)', 0.8],
                            ['fill', 'rgba(255, 246, 196, 0.24)', 0.533],
                            ['fill', 'rgba(255, 246, 196, 0.24)', 0.267],],],
                    [
                        'mist',
                        [['drawImage', 'mist', 256, 256, 256, 256, 391, 39.2, 118, 141.6, 1, 'lighter']],
                        [['drawImage', 'mist', 0, 0, 256, 256, 391, 39.2, 118, 141.6, 1, 'lighter']],],
                    [
                        'reflect',
                        [
                            ['fill', 'rgba(226, 208, 255, 0.24)', 0.467],
                            ['fill', 'rgba(226, 208, 255, 0.24)', 0.2],
                            ['fill', 'rgba(226, 208, 255, 0.24)', 0.733],],
                        [
                            ['fill', 'rgba(226, 208, 255, 0.24)', 0.8],
                            ['fill', 'rgba(226, 208, 255, 0.24)', 0.533],
                            ['fill', 'rgba(226, 208, 255, 0.24)', 0.267],],],
                    [
                        'safeguard',
                        [
                            ['rect', 377.4, -2.84, 145.2, 225.68],
                            ['rect', 555, 30, 150, 24],
                            ['rect', 555, 60, 100, 16],
                            ['clip', 'evenodd'],
                            ['drawImage', 'safeguard', 256, 256, 256, 256, 377.4, -2.84, 145.2, 225.68, 1, 'lighter'],],
                        [
                            ['rect', 377.4, -2.84, 145.2, 225.68],
                            ['rect', 555, 30, 150, 24],
                            ['rect', 555, 60, 100, 16],
                            ['clip', 'evenodd'],
                            ['drawImage', 'safeguard', 0, 0, 256, 256, 377.4, -2.84, 145.2, 225.68, 1, 'lighter'],],],
                    [
                        'spikes',
                        [['drawImage', 'spikes', 512, 256, 256, 256, 394, 88, 112, 92, 1, 'lighter']],
                        [['drawImage', 'spikes', 0, 0, 256, 256, 394, 88, 112, 92, 1, 'lighter']],],
                    [
                        'stealth_rock',
                        [['drawImage', 'stealth_rock', 256, 256, 256, 256, 400.5, 24.2, 99, 93, 1, 'lighter']],
                        [['drawImage', 'stealth_rock', 0, 0, 256, 256, 400.5, 24.2, 99, 93, 1, 'lighter']],],
                    [
                        'sticky_web',
                        [['drawImage', 'sticky_web', 256, 256, 256, 256, 392, 42, 78, 78, 1, 'lighter']],
                        [['drawImage', 'sticky_web', 0, 0, 256, 256, 392, 42, 78, 78, 1, 'lighter']],],
                    [
                        'tailwind',
                        [
                            ['fill', 'rgba(200, 236, 255, 0.2)', 0.467],
                            ['fill', 'rgba(200, 236, 255, 0.2)', 0.2],
                            ['fill', 'rgba(200, 236, 255, 0.2)', 0.733],],
                        [
                            ['fill', 'rgba(200, 236, 255, 0.2)', 0.8],
                            ['fill', 'rgba(200, 236, 255, 0.2)', 0.533],
                            ['fill', 'rgba(200, 236, 255, 0.2)', 0.267],],],
                    [
                        'toxic_spikes',
                        [['drawImage', 'toxic_spikes', 256, 256, 256, 256, 394, 88, 112, 92, 1, 'lighter']],
                        [['drawImage', 'toxic_spikes', 0, 0, 256, 256, 394, 88, 112, 92, 1, 'lighter']],],])
        # the four auras of 2027-01-03 have no picture in the pack: at 500 ms their drifts are what stands (the pack's seven:
        # their own frame)
        self.assertEqual([row[0] for row in pieces["seat_frames"]], sorted(SHOW_SLOTS))
        self.assertEqual([row[0] for row in pieces["seat_frames"] if not any(call[0] == "drawImage" for call in row[1])],
                         sorted(SHOW_UNDRAWN))
        # 300, 500, 1199, 1200 and 1201 ms of one instance: the frame follows its own age and begins again at its loop's
        # end; another instance of the same name (another card) begins at its first frame
        self.assertEqual(
            pieces["seat_phase"],
            [[['drawImage', 'spikes', 768, 0, 256, 256, 394, 88, 112, 92, 1, 'lighter']],
             [['drawImage', 'spikes', 512, 256, 256, 256, 394, 88, 112, 92, 1, 'lighter']],
             [['drawImage', 'spikes', 512, 0, 256, 256, 394, 88, 112, 92, 1, 'lighter']],
             [['drawImage', 'spikes', 512, 0, 256, 256, 394, 88, 112, 92, 1, 'lighter']],
             [['drawImage', 'spikes', 512, 0, 256, 256, 394, 88, 112, 92, 1, 'lighter']],
             [['drawImage', 'spikes', 768, 0, 256, 256, 394, 88, 112, 92, 1, 'lighter']]])
        # the spikes at 0.6 over a picture 40 by 40 (at the feet: 44.8 by 36.8); the ring over the card whole, as large as ever, at 0.6
        self.assertEqual(
            pieces["seat_small"],
            [[['drawImage', 'spikes', 0, 256, 256, 256, 397.6, 65.2, 44.8, 36.8, 0.6, 'lighter']],
             [['rect', 377.4, -2.84, 145.2, 225.68],
              ['rect', 555, 30, 150, 24],
              ['rect', 555, 60, 100, 16],
              ['clip', 'evenodd'],
              ['drawImage', 'safeguard', 0, 256, 256, 256, 377.4, -2.84, 145.2, 225.68, 0.6, 'lighter']]])
        self.assertEqual(
            pieces["seat_shapes"],
                [
                    [
                        'aqua_ring',
                        [
                            ['fill', 'rgba(130, 205, 240, 0.22)', 0.533],
                            ['fill', 'rgba(130, 205, 240, 0.22)', 0.267],
                            ['fill', 'rgba(130, 205, 240, 0.22)', 0.8],],],
                    [
                        'haze',
                        [
                            ['fill', '#000', 0.3],
                            ['fill', 'rgba(40, 20, 60, 0.3)', 0.667],
                            ['fill', 'rgba(40, 20, 60, 0.3)', 0.333],
                            ['fill', 'rgba(40, 20, 60, 0.3)', 1],],],
                    [
                        'light_screen',
                        [
                            ['fill', 'rgba(255, 246, 196, 0.24)', 0.533],
                            ['fill', 'rgba(255, 246, 196, 0.24)', 0.267],
                            ['fill', 'rgba(255, 246, 196, 0.24)', 0.8],],],
                    [
                        'mist',
                        [
                            ['fill', 'rgba(225, 240, 250, 0.16)', 0.533],
                            ['fill', 'rgba(225, 240, 250, 0.16)', 0.267],
                            ['fill', 'rgba(225, 240, 250, 0.16)', 0.8],],],
                    [
                        'reflect',
                        [
                            ['fill', 'rgba(226, 208, 255, 0.24)', 0.533],
                            ['fill', 'rgba(226, 208, 255, 0.24)', 0.267],
                            ['fill', 'rgba(226, 208, 255, 0.24)', 0.8],],],
                    [
                        'safeguard',
                        [
                            ['rect', 377.4, -2.84, 145.2, 225.68],
                            ['rect', 555, 30, 150, 24],
                            ['rect', 555, 60, 100, 16],
                            ['clip', 'evenodd'],
                            ['stroke'],],],
                    ['spikes', [['fill', '#f3cf6a', 1], ['fill', '#f3cf6a', 1], ['fill', '#f3cf6a', 1], ['fill', '#f3cf6a', 1]]],
                    ['stealth_rock', [['fill', '#b48ae0', 1], ['fill', '#b48ae0', 1], ['fill', '#b48ae0', 1]]],
                    [
                        'sticky_web',
                        [['stroke'], ['stroke'], ['stroke'], ['stroke'], ['stroke'], ['stroke'], ['stroke'], ['stroke']],],
                    [
                        'tailwind',
                        [
                            ['fill', 'rgba(200, 236, 255, 0.2)', 0.533],
                            ['fill', 'rgba(200, 236, 255, 0.2)', 0.267],
                            ['fill', 'rgba(200, 236, 255, 0.2)', 0.8],],],
                    [
                        'toxic_spikes',
                        [
                            ['fill', '#cf9be8', 1],
                            ['fill', '#cf9be8', 1],
                            ['fill', '#cf9be8', 1],
                            ['fill', '#cf9be8', 1],
                            ['fill', '#8fe3a0', 0.667],
                            ['fill', '#8fe3a0', 0.333],
                            ['fill', '#8fe3a0', 1],],],])
        self.assertEqual(
            [pieces["seat_failed"], pieces["seat_coming"]],
            [[['fill', '#f3cf6a', 1], ['fill', '#f3cf6a', 1], ['fill', '#f3cf6a', 1], ['fill', '#f3cf6a', 1]], []])

    def test_a_toll_is_shown_where_the_rules_say_so_and_the_loss_is_confirmed(self):
        """(F03; 确认的失去体力: 一个 −N，明确钉子或沙暴来源时再加对应局部效果)  The hazard's own sentence and the loss told by
        the cue: its strike over the picture of the seat, the number and a light -- and never the general burst of a blow.
        A loss no hazard names (a skill's cost): the number alone.  The hazard's sentence with no loss told: nothing; with
        the seat's vigour one lower and no cue naming it: the strike.  A loss of another seat told by the cue while the
        sentence names this one: nothing but that seat's number.  Asked once a model.  In 极速 the number alone, and no
        motion of the card; where the pack has no strike and no cloud of dust, and on the first round's way: the number."""
        pieces = self.pieces
        self.assertEqual(
            pieces["seat_toll"],
            [[[['spike_strike', 'AI1', 0, 'picture', None], ['−1', 'AI1', 0, None, None]], ['stung @AI1']],
             [[['rock_strike', 'AI1', 0, 'picture', None], ['−1', 'AI1', 0, None, None]], ['stung @AI1']],
             [[['toxic_strike', 'AI1', 0, 'picture', None], ['−1', 'AI1', 0, None, None]], ['stung @AI1']],
             [[['sand_hit', 'AI1', 0, 'picture', 'dust_cloud'], ['−1', 'AI1', 0, None, None]], ['stung @AI1']]])
        self.assertEqual(
            pieces["seat_cost"],
            [[['−1', 'AI1', 0, None, None]], ['stung @AI1']])
        self.assertEqual(
            pieces["seat_named"],
            [[['−1', 'P1', 0, None, None]], ['stung @P1']])
        self.assertEqual(
            pieces["seat_unconfirmed"],
            [[], []])
        self.assertEqual(
            pieces["seat_vigour"],
            [[['spike_strike', 'AI1', 0, 'picture', None], ['−1', 'AI1', 0, None, None]], ['stung @AI1']])
        # drawn again: nothing anew
        self.assertEqual(
            pieces["seat_twice"],
            [[[['spike_strike', 'AI1', 0, 'picture', None], ['−1', 'AI1', 0, None, None]], ['stung @AI1']],
             [[['spike_strike', 'AI1', 0, 'picture', None], ['−1', 'AI1', 0, None, None]], ['stung @AI1']]])

    def test_where_nothing_may_move_and_where_the_pack_has_no_picture(self):
        pieces = self.pieces
        self.assertEqual(
            pieces["seat_fast"],
            [[[['−1', 'AI1', 0, None, None]], [], [['slot:AI1:hazard:spikes', True]]],
             [[['−1', 'AI1', 0, None, None]], [], []]])
        self.assertEqual(
            pieces["seat_noPicture"],
            [[[['−1', 'AI1', 0, None, None]]], [[['−1', 'AI1', 0, None, None]]]])
        self.assertEqual(
            pieces["seat_firstWay"],
            [False, [['−1', 'AI1', 0, None, None]]])

    def test_an_aura_shines_where_the_rules_say_it_acted(self):
        """(明确阻止技能移牌时短亮 150 ms；明确挡钉或弃延时牌时边线短亮一次)  「白雾：X取消此次移动。」: the aura's picture is drawn
        twice for 150 ms; 「神秘守护：X弃置判定区的【…】。」: the aura is gone with the same model, and the instance that stood at
        the stop before shines as it goes out."""
        self.assertEqual(
            self.pieces["seat_shine"],
            [[2, 2, 1, 1],
             [],
             [[[2, 1], [2, 0.5033333333333334], [1, 0.5], [1, 0.0033333333333332993], [0, None]], [], []]])

    def test_the_bell_and_a_seat_that_is_down(self):
        """(移除钉子只退出钉子。确认回复后播放十字)  治愈铃声 -- an aura that rang at the preparation of its target until 2027-01-03, a trick
        used at it since -- takes the hazard off: the hazard goes out, the bell stands over nobody, and where the seat had been
        hurt it stays so (no number stands: the bell recovers nobody now).  A seat that is down: what stood over it goes out."""
        self.assertEqual(
            self.pieces["seat_bell"],
                [[[['AI1', 'hazard', 'spikes', 1000]], [['slot:AI1:hazard:spikes:out', False]], [], []], [[], [], []]])
        self.assertEqual(
            self.pieces["seat_dead"],
                [[], [['AI1', 'aura', 'haze', 100]]])

    def test_the_strike_and_the_sweep_as_the_canvas_draws_them(self):
        """(沙暴明确扣体力时可用 `dust_cloud` 向目标短扫并出数值，`sand_hit` 是该组合的逻辑名，没有同名单独图集)  A job laid
        over a picture (``rect``) draws each of its frames as large as the picture is wide and high, by the show's clock; it
        ends with its 420 ms.  The sandstorm's cloud of dust: 1.3 times the picture's long side wide (156 by 95.55), it
        comes from the table's left edge, is whole at 80 ms, arrives at the picture by 45 % of its 480 ms and goes out
        over the rest; ``sand_hit`` is no atlas -- the job waits for the pack's ``dust_cloud`` as an effect waits for its
        atlas, and is dropped and counted where it does not come."""
        pieces = self.pieces
        self.assertEqual(
            pieces["seat_strike"],
            [[['rect', 0, 0, 948, 473],
              ['clip'],
              ['drawImage', 'spike_strike', 0, 0, 256, 256, 400, 50, 100, 120, 1, 'lighter']],
             [['rect', 0, 0, 948, 473],
              ['clip'],
              ['drawImage', 'spike_strike', 512, 256, 256, 256, 400, 50, 100, 120, 1, 'lighter']],
             [['rect', 0, 0, 948, 473],
              ['clip'],
              ['drawImage', 'spike_strike', 768, 512, 256, 256, 400, 50, 100, 120, 1, 'lighter']],
             [['rect', 0, 0, 948, 473], ['clip']]])
        self.assertEqual(
            pieces["seat_sweep"],
            [[['drawImage', 'dust_cloud', 92.4, 62.225, 156, 95.55, 0, 'source-over']],
             [['drawImage', 'dust_cloud', 184.844, 62.225, 156, 95.55, 0.7, 'source-over']],
             [['drawImage', 'dust_cloud', 342, 62.225, 156, 95.55, 0.6363636363636364, 'source-over']],
             [['drawImage', 'dust_cloud', 342, 62.225, 156, 95.55, 0.5647727272727273, 'source-over']],
             [['drawImage', 'dust_cloud', 342, 62.225, 156, 95.55, 0.21212121212121215, 'source-over']],
             [['drawImage', 'dust_cloud', 342, 62.225, 156, 95.55, 0.0026515151515153043, 'source-over']],
             []])
        self.assertEqual(
            [pieces["seat_swept"], pieces["seat_waiting"]],
            [[0, 0], [1, 0, 0, 1]])

    def test_sandstorm_spikes_and_the_bell_together_the_counterexample_of_the_spec(self):
        """(F03: 双槽反例)  沙暴、撒菱、治愈铃声同场 -- the bell a trick since 2027-01-03.  A loses 1 point for a skill's cost: only
        −1.  Next, with 撒菱's own sentence: spike_strike -- and the hazard goes with its toll.  撒菱 anew, then 治愈铃声 is declared
        at the seat and takes it off: the golden spikes go out and no +1 stands.  Independent of any seed: the models are made by
        hand (``seat_case``) and their words are the rules' own."""
        self.assertEqual(
            [[step["asked"], step["moved"], step["heard"], step["bound"], step["slots"]] for step in self.steps],
                [
                    [[], [], [], [], []],
                    [[], [], [], [], []],
                    [['word −1 @AI1'], ['stung @AI1'], [], [], []],
                    [[], [], [], [], ['slot:AI1:hazard:spikes']],
                    [['effect spike_strike @AI1', 'word −1 @AI1'], ['stung @AI1'], [], [], ['slot:AI1:hazard:spikes:out']],
                    [['crosses 5 @AI1', 'word +2 @AI1'], [], ['heal'], [], ['slot:AI1:hazard:spikes']],
                    [[], [], [], [], ['slot:AI1:hazard:spikes']],
                    [[], [], [], [], ['slot:AI1:hazard:spikes:out']],
                    [[], [], [], [], ['slot:AI1:hazard:stealth_rock']],
                    [['effect rock_strike @AI1', 'word −1 @AI1'], ['stung @AI1'], [], [], ['slot:AI1:hazard:stealth_rock']],
                    [['crosses 4 @AI1', 'word +1 @AI1'], [], ['heal'], [], ['slot:AI1:hazard:stealth_rock']],
                    [['effect sand_hit @AI1', 'word −1 @AI1'], ['stung @AI1'], [], [], ['slot:AI1:hazard:stealth_rock:out']],
                    [
                        ['effect chain_lock @AI1'],
                        [],
                        ['chain_lock'],
                        ['bound:AI1'],
                        ['slot:AI1:aura:haze', 'slot:AI1:hazard:spikes'],],])
        # a model drawn again tells nothing anew, anywhere in the case
        self.assertEqual([step["again"] for step in self.steps], [[]] * len(self.steps))


# ---- 6: the duel's hot-blood state (D01) ----

GAMES = [[163,
  160,
  162,
  'AI1',
  ['P1'],
  [[160, 'play', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['duel_ignite', 'card_move'], []],
   [161, 'damage', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['impact'], []],
   [162, 'damage', 0, [], [], []]]],
 [142,
  29,
  31,
  'AI1',
  ['AI4'],
  [[29,
    'play',
    1,
    ['hot:AI1', 'hot:AI4', 'hot:dim:AI2', 'hot:dim:AI3', 'hot:dim:P1', 'hot:edge'],
    ['duel_ignite', 'card_move'],
    []],
   [30, 'damage', 1, ['hot:AI1', 'hot:AI4', 'hot:dim:AI2', 'hot:dim:AI3', 'hot:dim:P1', 'hot:edge'], ['impact'], []],
   [31, 'result', 0, [], [], []],
   [32, 'result', 0, [], [], []]]],
 [142,
  63,
  65,
  'P1',
  ['AI3'],
  [[63, 'play', 1, ['hot:AI3', 'hot:P1', 'hot:dim:AI1', 'hot:dim:AI2', 'hot:edge'], ['duel_ignite', 'card_move'], []],
   [64, 'damage', 1, ['hot:AI3', 'hot:P1', 'hot:dim:AI1', 'hot:dim:AI2', 'hot:edge'], ['impact'], []],
   [65, 'result', 0, [], [], []],
   [66, 'result', 0, [], [], []]]],
 [1286,
  22,
  26,
  'P1',
  ['AI1'],
  [[22, 'play', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['duel_ignite', 'card_move'], []],
   [23, 'play', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], [], []],
   [24, 'response', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['slash'], []],
   [25, 'damage', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['impact'], []],
   [26, 'result', 0, [], [], []],
   [27, 'result', 0, [], [], []]]],
 [1286,
  264,
  266,
  'AI1',
  ['P1'],
  [[264, 'play', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['duel_ignite', 'card_move'], []],
   [265, 'damage', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['impact'], []],
   [266, 'result', 0, [], [], []],
   [267, 'result', 0, [], [], []]]],
 [1286,
  322,
  324,
  'AI1',
  ['P1'],
  [[322, 'play', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['duel_ignite', 'card_move'], []],
   [323, 'damage', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['impact'], []],
   [324, 'result', 0, [], [], []],
   [325, 'result', 0, [], [], []]]],
 [1286,
  614,
  616,
  'AI1',
  ['P1'],
  [[614, 'play', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['duel_ignite', 'card_move'], []],
   [615, 'damage', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['impact'], []],
   [616, 'result', 0, [], [], []],
   [617, 'result', 0, [], [], []]]],
 [1286,
  747,
  750,
  'P1',
  ['AI1'],
  [[747, 'play', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['duel_ignite', 'card_move'], []],
   [748, 'response', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['slash'], []],
   [749, 'damage', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['impact'], []],
   [750, 'result', 0, [], [], []],
   [751, 'result', 0, [], [], []]]],
 [1286,
  935,
  937,
  'P1',
  ['AI1'],
  [[935, 'play', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['duel_ignite', 'card_move'], []],
   [936, 'damage', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['impact'], []],
   [937, 'result', 0, [], [], []],
   [938, 'result', 0, [], [], []]]],
 [1286,
  1102,
  1112,
  'AI1',
  ['P1'],
  [[1102, 'play', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['duel_ignite', 'card_move'], []],
   [1103, 'play', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], [], []],
   [1104, 'play', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], [], []],
   [1105, 'response', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['slash'], []],
   [1106, 'response', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['slash'], []],
   [1107, 'response', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['slash'], []],
   [1108, 'response', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], [], []],
   [1109, 'response', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], [], []],
   [1110, 'response', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['slash'], []],
   [1111, 'damage', 1, ['hot:AI1', 'hot:P1', 'hot:edge'], ['impact'], []],
   [1112, 'result', 0, [], [], []],
   [1113, 'result', 0, [], [], []]]]]
"""the duels of the three fixed games as the probe printed them (tmp/r2/hot_games.txt): per duel ``[the game's length, the stop
of its cue ``play``, the stop of its last, who played it, at whom, the rows of its window]``, a row ``[stop, the cue's kind, the
duels the show holds, the duel's entries that stand, what is heard, what a second drawing asks anew]``"""
HOT_FIVE, HOT_PLAY = 20, 22
"""the stops of the fixed games whose models the pieces of the duel are made over: a game of five where every seat lives (20),
and the play of a 决斗 in the long duel (22: its stage carries the card)"""


def _flame_frame(age: int, at: int) -> int:
    """the frame of a flame at ``age`` ms of the duel: the flame ``at`` (0, 1, 2) is this far behind in its phase (160 ms each),
    on the pack's loop of 600 ms in twelve frames"""
    turn = ((age - at * 160) % 600 + 600) % 600
    return int(turn / 600 * 12) % 12


def _breath(age: int) -> float:
    """0 to 1 and back, one breath in 700 ms"""
    import math
    return 0.5 - 0.5 * math.cos(age * 2 * math.pi / 700)


class HotTests(unittest.TestCase):
    """The second round's duel (the spec's 3.4; D01, and F02's 决斗叠加): from the cue ``play`` of a 决斗 to the cue ``result``
    that closes it, flames stand along the top edge of both cards, the frames breathe warm, every other seat's picture is
    dimmed to 0.78 and the table's edge warms; the duel is heard once as it begins; where nothing may move all stands still;
    no flame of the pack: sparks; ``Show.duel2`` false or a theme without the second pack: nothing of it.  The drawings are run
    in node on a show of its own (``hot_*`` of the pieces: a card 310 by 166 whose top is the table's, its picture 150 by 150 at
    its top left, the canvas over the table at 100, 50 of a table 948 by 473); what the fixed games make of it is read off the
    bridge.  The expectations are what the probes printed (``probe_hot_pieces.py``, ``probe_hot_games.py``)."""

    @classmethod
    def setUpClass(cls):
        five, cls.long = reel(FIVE), reel(LONG_DUEL)
        said = [text for texts in _rules_of_the_slots()["lines"].values() for text in texts]
        cls.pieces = _run({"pieces": {"model": reel(DUEL)[SLOT_BASE], "kit": _kit(), "sentences": said, "hot": five[HOT_FIVE],
                                      "duel": cls.long[HOT_PLAY]["stage"]["cards"][0]}})["pieces"]
        cls.steps = _bridge([reel(DUEL), five, cls.long], again=True)["steps"]

    def test_the_numbers_of_the_state(self):
        """Where the flames stand (18 %, 50 %, 82 % of the card's width), how long a breath is (700 ms), how far apart the
        flames' phases are (160 ms), the flame's loop (600 ms), how much a bystander's picture is dimmed (0.22 of black: 0.78
        of its brightness), the vignette (0.08, of 0.06–0.10), and what the pack says of its flame (a loop of 600 ms, its pivot
        0.5 by 0.82, lighter, twelve frames in four columns)."""
        shape = self.pieces["hot_shape"]
        self.assertEqual(shape,             [[0.18, 0.5, 0.82], 700, 160, 600, 0.22, 0.08, [True, 600, [0.5, 0.82], 'lighter', 12, 4]])
        self.assertEqual(shape[:6], [[0.18, 0.5, 0.82], 700, 160, 600, 0.22, 0.08])
        self.assertEqual(shape[6], [True, 600, [0.5, 0.82], "lighter", 12, 4])

    def test_it_stands_from_the_play_to_the_result_and_is_heard_once(self):
        """(D01: 两席火舌…退出干净; G01: 重复一次性数为 0)  Before the 决斗 is played nothing stands and nothing is heard;
        with its cue ``play`` both duelists' cards and the table's edge stand -- never still: the canvas asks for frames --,
        the pictures of the three other seats -- still --, and ``duel_ignite`` is heard; the same model drawn again: the same
        entries (the same objects), nothing anew; a 杀 in answer: all stands, only the 杀 is heard; the cue ``result`` takes
        it all; the pause that holds that cue and the model after: nothing, and no sound again."""
        opened = self.pieces["hot_open"]
        self.assertEqual(opened,             {'after': [[], []],
             'again': [[['hot:P1', False],
                        ['hot:AI4', False],
                        ['hot:dim:AI3', True],
                        ['hot:dim:AI1', True],
                        ['hot:dim:AI2', True],
                        ['hot:edge', False]],
                       [],
                       True],
             'answered': [[['hot:P1', False],
                           ['hot:AI4', False],
                           ['hot:dim:AI3', True],
                           ['hot:dim:AI1', True],
                           ['hot:dim:AI2', True],
                           ['hot:edge', False]],
                          ['slash']],
             'before': [[], []],
             'closed': [[], [], [], 0],
             'held': [[], []],
             'played': [[['hot:P1', False],
                         ['hot:AI4', False],
                         ['hot:dim:AI3', True],
                         ['hot:dim:AI1', True],
                         ['hot:dim:AI2', True],
                         ['hot:edge', False]],
                        ['duel_ignite', 'card_move'],
                        [['P1', ['AI4']]],
                        ['hot:P1', 'hot:AI4', 'hot:dim:AI3', 'hot:dim:AI1', 'hot:dim:AI2', 'hot:edge']]})
        standing = [["hot:P1", False], ["hot:AI4", False], ["hot:dim:AI3", True], ["hot:dim:AI1", True], ["hot:dim:AI2", True], ["hot:edge", False]]
        self.assertEqual(opened["before"], [[], []])
        self.assertEqual(opened["played"][:2], [standing, ["duel_ignite", "card_move"]])
        self.assertEqual(opened["again"], [standing, [], True])
        self.assertEqual(opened["answered"], [standing, ["slash"]])
        self.assertEqual((opened["closed"], opened["held"], opened["after"]), ([[], [], [], 0], [[], []], [[], []]))

    def test_frame_by_frame_a_card_at_the_top_of_the_table(self):
        """(D01: 双方卡框…平缓呼吸…火舌…沿上边缘 18%、50%、82%…相位错开 160 ms; 旁观者仅立绘亮度约 0.78)  The card of a
        duelist, frame by frame: its frame stroked twice (a wide breath of it, then the line) and warm light on its picture,
        their alphas following one breath of 700 ms (least at 0 and 700 ms, most at 350); three flames as large as 0.30 of the
        card's height (49.8: a card 310 by 166 has no quarter of its width to spare), at 18 %, 50 % and 82 % of its width, each
        on its own phase; where the card stands at the top of the table the flame's ink begins at the card's top edge and
        reaches down into the card, whole (never cut by the top of the canvas).  The other duelist's flames are the same.  A
        bystander: 0.22 of black on its picture, and nothing else.  The table's edge: four bands."""
        frames = self.pieces["hot_frames"]
        self.assertEqual(frames,             [[0,
              [['stroke', 0.1, '#ff9a4a', 'lighter', 6],
               ['stroke', 0.35, '#ff9a4a', 'lighter', 1.5],
               ['fill', 0.08, '#ff9a4a', 'source-over']],
              [['flame', 0, 130.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 8, 230.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 5, 329.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
              [['flame', 0, 450.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 8, 550.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 5, 649.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
              [['fill', 0.22, '#000', 'source-over']],
              4,
              [['band',
                1,
                [0, 0, 0, 66.22],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                948,
                66.22],
               ['band',
                1,
                [0, 473, 0, 406.78],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                406.78,
                948,
                66.22]]],
             [160,
              [['stroke', 0.1693, '#ff9a4a', 'lighter', 6],
               ['stroke', 0.5232, '#ff9a4a', 'lighter', 1.5],
               ['fill', 0.1233, '#ff9a4a', 'source-over']],
              [['flame', 3, 130.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 0, 230.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 8, 329.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
              [['flame', 3, 450.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 0, 550.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 8, 649.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
              [['fill', 0.22, '#000', 'source-over']],
              4,
              [['band',
                1,
                [0, 0, 0, 66.22],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                948,
                66.22],
               ['band',
                1,
                [0, 473, 0, 406.78],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                406.78,
                948,
                66.22]]],
             [300,
              [['stroke', 0.2521, '#ff9a4a', 'lighter', 6],
               ['stroke', 0.7302, '#ff9a4a', 'lighter', 1.5],
               ['fill', 0.175, '#ff9a4a', 'source-over']],
              [['flame', 6, 130.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 2, 230.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 11, 329.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
              [['flame', 6, 450.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 2, 550.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 11, 649.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
              [['fill', 0.22, '#000', 'source-over']],
              4,
              [['band',
                1,
                [0, 0, 0, 66.22],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                948,
                66.22],
               ['band',
                1,
                [0, 473, 0, 406.78],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                406.78,
                948,
                66.22]]],
             [350,
              [['stroke', 0.26, '#ff9a4a', 'lighter', 6],
               ['stroke', 0.75, '#ff9a4a', 'lighter', 1.5],
               ['fill', 0.18, '#ff9a4a', 'source-over']],
              [['flame', 7, 130.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 3, 230.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 0, 329.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
              [['flame', 7, 450.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 3, 550.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 0, 649.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
              [['fill', 0.22, '#000', 'source-over']],
              4,
              [['band',
                1,
                [0, 0, 0, 66.22],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                948,
                66.22],
               ['band',
                1,
                [0, 473, 0, 406.78],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                406.78,
                948,
                66.22]]],
             [600,
              [['stroke', 0.1301, '#ff9a4a', 'lighter', 6],
               ['stroke', 0.4253, '#ff9a4a', 'lighter', 1.5],
               ['fill', 0.0988, '#ff9a4a', 'source-over']],
              [['flame', 0, 130.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 8, 230.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 5, 329.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
              [['flame', 0, 450.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 8, 550.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 5, 649.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
              [['fill', 0.22, '#000', 'source-over']],
              4,
              [['band',
                1,
                [0, 0, 0, 66.22],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                948,
                66.22],
               ['band',
                1,
                [0, 473, 0, 406.78],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                406.78,
                948,
                66.22]]],
             [700,
              [['stroke', 0.1, '#ff9a4a', 'lighter', 6],
               ['stroke', 0.35, '#ff9a4a', 'lighter', 1.5],
               ['fill', 0.08, '#ff9a4a', 'source-over']],
              [['flame', 2, 130.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 10, 230.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 7, 329.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
              [['flame', 2, 450.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 10, 550.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 7, 649.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
              [['fill', 0.22, '#000', 'source-over']],
              4,
              [['band',
                1,
                [0, 0, 0, 66.22],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                948,
                66.22],
               ['band',
                1,
                [0, 473, 0, 406.78],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                406.78,
                948,
                66.22]]]])
        for at, age in enumerate((0, 160, 300, 350, 600, 700)):
            card, light, breath = frames[at][1], frames[at][2], _breath(age)
            with self.subTest(age=age):
                self.assertEqual([one[0] for one in card], ["stroke", "stroke", "fill"])
                self.assertEqual([(one[1], one[2], one[3], one[4]) for one in card[:2]],
                                 [(round(0.1 + 0.16 * breath, 4), "#ff9a4a", "lighter", 6), (round(0.35 + 0.4 * breath, 4), "#ff9a4a", "lighter", 1.5)])
                self.assertEqual(card[2][1:], [round(0.08 + 0.1 * breath, 4), "#ff9a4a", "source-over"])
                self.assertEqual([(round(one[2] + one[4] / 2, 1), one[3] + 0.82 * one[4], one[4], one[5], one[6:]) for one in light],
                                 [(155.8, 35.159, 49.8, 49.8, [0.9, "lighter"]), (255.0, 35.159, 49.8, 49.8, [0.9, "lighter"]), (354.2, 35.159, 49.8, 49.8, [0.9, "lighter"])])
                self.assertEqual([round(one[2], 1) for one in light], [130.9, 230.1, 329.3])                                         # each frame's left
                self.assertEqual([round(one[3] + 29 / 256 * 49.8, 1) for one in light], [0.0, 0.0, 0.0])                             # its ink, from the card's top edge
                self.assertTrue(all(0 <= one[3] + 222 / 256 * 49.8 <= 166 for one in light))                                          # ... down into the card
                self.assertEqual([one[1] for one in light], [_flame_frame(age, at) for at in range(3)])
                self.assertEqual([([one[1]] + one[3:7]) for one in frames[at][3]], [([one[1]] + one[3:7]) for one in light])   # the other duelist: the same
                self.assertEqual([round(one[2] - mine[2], 1) for one, mine in zip(frames[at][3], light)], [320.0] * 3)               # one card further
                self.assertEqual(frames[at][4], [["fill", 0.22, "#000", "source-over"]])
                self.assertEqual((frames[at][5], frames[at][6][0][1:4]), (4, [1, [0, 0, 0, 66.22], [[0, "rgba(255, 154, 74, 0.08)"], [1, "rgba(255, 154, 74, 0)"]]]))
        self.assertEqual([row[1][0][1] for row in frames], [0.1, round(0.1 + 0.16 * _breath(160), 4), round(0.1 + 0.16 * _breath(300), 4), 0.26, 0.1301, 0.1])

    def test_where_there_is_room_above_the_card_the_flame_stands_on_its_top_edge(self):
        """The pack lays a flame with its bottom centre on the edge, rising above it: where the card stands lower on the table
        (300 px down here), each flame's pivot -- 0.82 of the frame -- is on the top edge: the frame reaches 40.84 above it and
        8.96 below."""
        self.assertEqual(self.pieces["hot_room"],             [['flame', 0, 130.9, 209.164, 49.8, 49.8, 0.9, 'lighter'],
             ['flame', 8, 230.1, 209.164, 49.8, 49.8, 0.9, 'lighter'],
             ['flame', 5, 329.3, 209.164, 49.8, 49.8, 0.9, 'lighter']])
        self.assertEqual([(one[4], one[3]) for one in self.pieces["hot_room"]], [(49.8, 209.164)] * 3)                # the side, the frame's top
        self.assertEqual([(round(one[2] + one[4] / 2, 1), round(one[3] + 0.82 * one[4], 3)) for one in self.pieces["hot_room"]],
                         [(155.8, 250.0), (255.0, 250.0), (354.2, 250.0)])                                               # the anchor: on the card's top edge

    def test_a_phone_s_page_and_a_low_one_keep_the_two_corners(self):
        """(手机只保留两角)  On a page laid out as a phone's (under 560 high), and on a low one, the flames at 18 % and 82 % of
        the card's width stand and the one in the middle does not."""
        self.assertEqual(self.pieces["hot_small"],             [[True,
              False,
              [['flame', 0, 130.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 8, 329.3, -5.677, 49.8, 49.8, 0.9, 'lighter']]],
             [False,
              True,
              [['flame', 0, 130.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 8, 329.3, -5.677, 49.8, 49.8, 0.9, 'lighter']]]])
        self.assertEqual([(one[0], one[1]) for one in self.pieces["hot_small"]], [(True, False), (False, True)])
        for one in self.pieces["hot_small"]:
            self.assertEqual([(flame[1], flame[2]) for flame in one[2]], [(0, 130.9), (8, 329.3)])

    def test_a_card_at_the_top_of_the_table_with_marks_on_it(self):
        """(2026-12-30, seen in the round's pictures; F01: nothing of the show covers what is to be read)  Where a duelist's
        card has no room above its top and the page has set marks on it, its flames cover none of them: they stand in the
        widest stretch of the card's top that no mark takes, whole from the top of the canvas.  A card of a desk's top row
        -- the badge of the role at the top right of the picture, the name right of the picture (a game of five), or the name
        right under the top (a broad card) --: the flames stand over the picture, between the badges, and keep their size.
        A small card of a phone's row -- its picture along its top, a badge at each top corner, its name under the picture,
        under the whole of its top --: no stretch holds them; the two flames stand between the badges and end above the
        name.  A badge that is not at its corner bounds the stretch where it is; a name that stands low, or no mark at
        all, nothing.  The marks are asked for once while the card and its plate are the same, and once again for a plate
        laid out anew."""
        small, asked, desk = self.pieces["hot_marks"]
        self.assertEqual(self.pieces["hot_marks"],             [[{'depth': 22, 'left': 15.699999999999989, 'right': 80},
              [['flame', 0, 115.724, -2.633, 23.1, 23.1, 0.9, 'lighter'],
               ['flame', 8, 156.876, -2.633, 23.1, 23.1, 0.9, 'lighter']],
              [['.sk-kingdom', 100.7, 5, 13, 11], ['.sk-role', 182, 5, 13, 11], ['.sk-plate-name', 103, 24, 98, 11]]],
             [0, 3, 3],
             [['broad',
               False,
               {'depth': 21.333333333333332, 'left': 24, 'right': 135},
               [['flame', 0, 134.38, -2.189, 19.2, 19.2, 0.9, 'lighter'],
                ['flame', 8, 169.9, -2.189, 19.2, 19.2, 0.9, 'lighter'],
                ['flame', 5, 205.42, -2.189, 19.2, 19.2, 0.9, 'lighter']],
               [['.sk-kingdom', 104, 5, 18, 18], ['.sk-role', 290, 5, 40, 18], ['.sk-plate-name', 237, 9, 60, 24]]],
              ['row',
               False,
               {'depth': 55.333333333333336, 'left': 36, 'right': 128},
               [['flame', 0, 127.66, -5.677, 49.8, 49.8, 0.9, 'lighter'],
                ['flame', 8, 157.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
                ['flame', 5, 186.54, -5.677, 49.8, 49.8, 0.9, 'lighter']],
               [['.sk-kingdom', 111, 11, 23, 22], ['.sk-role', 230, 11, 25, 22], ['.sk-plate-name', 265, 9, 136, 42]]],
              ['plain',
               False,
               {'depth': 55.333333333333336, 'left': 0, 'right': 310},
               [['flame', 0, 130.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
                ['flame', 8, 230.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
                ['flame', 5, 329.3, -5.677, 49.8, 49.8, 0.9, 'lighter']],
               []],
              ['both at the left, the name low',
               False,
               {'depth': 25.666666666666668, 'left': 30, 'right': 104},
               [['flame', 0, 131.77, -2.633, 23.1, 23.1, 0.9, 'lighter'],
                ['flame', 8, 155.45, -2.633, 23.1, 23.1, 0.9, 'lighter'],
                ['flame', 5, 179.13, -2.633, 23.1, 23.1, 0.9, 'lighter']],
               [['.sk-kingdom', 100.7, 5, 13, 11], ['.sk-role', 115, 5, 13, 11], ['.sk-plate-name', 103, 60, 98, 11]]],
              ['no mark at all',
               False,
               {'depth': 25.666666666666668, 'left': 0, 'right': 104},
               [['flame', 0, 107.17, -2.633, 23.1, 23.1, 0.9, 'lighter'],
                ['flame', 8, 140.45, -2.633, 23.1, 23.1, 0.9, 'lighter'],
                ['flame', 5, 173.73, -2.633, 23.1, 23.1, 0.9, 'lighter']],
               []]]])

        def ink(flame):
            """the ink of a flame as it is drawn -- 55 to 197 of its frame across, 29 to 222 down (the pack's flame, measured)"""
            return (flame[2] + 55 / 256 * flame[4], flame[3] + 29 / 256 * flame[5], flame[2] + 197 / 256 * flame[4], flame[3] + 222 / 256 * flame[5])

        def crosses(one, mark):
            """whether a box (left, top, right, bottom) and a mark of the card (what, left, top, width, height) share a point"""
            return one[0] < mark[1] + mark[3] and one[2] > mark[1] and one[1] < mark[2] + mark[4] and one[3] > mark[2]

        rows = [(small[0], small[1], small[2])] + [(one[2], one[3], one[4]) for one in desk]
        for free, flames, marks in rows:                                 # every flame of every card: whole from the canvas' top, over no mark
            self.assertTrue(flames)
            for flame in flames:
                box = ink(flame)
                self.assertLess(abs(box[1]), 0.1)
                self.assertEqual([mark[0] for mark in marks if crosses(box, mark)], [])
        self.assertEqual((asked, [one[4] for one in small[1]]), ([0, 3, 3], [23.1, 23.1]))              # measured once, not again on the same plate
        self.assertEqual(({key: round(value, 6) for key, value in small[0].items()}, len(small[1]), small[2][2][2]),
                         ({"left": 15.7, "right": 80, "depth": 22}, 2, 24))                           # between the badges, above the name: two (a phone's page)
        self.assertLess(max(ink(flame)[3] for flame in small[1]), 24)
        by = {one[0]: one for one in desk}
        broad = by["broad"]
        self.assertEqual(({key: round(value, 6) for key, value in broad[2].items()}, [one[4] for one in broad[3]], broad[4][2][1]),
                         ({"left": 24, "right": 135, "depth": round(64 / 3, 6)}, [19.2] * 3, 237))     # the name takes the right of the span; the flames keep their size
        self.assertLess(max(ink(flame)[2] for flame in broad[3]), 237)
        row = by["row"]
        self.assertEqual(({key: round(value, 6) for key, value in row[2].items()}, [one[4] for one in row[3]]),
                         ({"left": 36, "right": 128, "depth": round(166 / 3, 6)}, [49.8] * 3))      # over the picture, between the badges: the card's full size
        self.assertTrue(all(100 + 36 <= ink(flame)[0] and ink(flame)[2] <= 100 + 128 for flame in row[3]))
        self.assertEqual(({key: round(value, 6) for key, value in by["both at the left, the name low"][2].items()},
                          {key: round(value, 6) for key, value in by["no mark at all"][2].items()}, by["plain"][4], by["no mark at all"][4]),
                         ({"left": 30, "right": 104, "depth": round(77 / 3, 6)}, {"left": 0, "right": 104, "depth": round(77 / 3, 6)}, [], []))
        self.assertEqual([one[1:] for one in by["plain"][3]], [one[1:] for one in self.pieces["hot_frames"][0][2]])   # a card without marks: as before

    def test_where_nothing_may_move_all_stands_still(self):
        """(G02: 极速、减少动态…静态状态标记可读)  极速, the page's reduced motion, the dynamic field off: every entry is still
        (the canvas asks for no frame for it), and the frame drawn at 0 ms is the frame drawn at 700 ms: the flame's first,
        the light half-way of its breath, the bystander's dim and the edge as ever."""
        calm = self.pieces["hot_calm"]
        self.assertEqual(calm,             [[False,
              True,
              True,
              [['stroke', 0.18, '#ff9a4a', 'lighter', 6],
               ['stroke', 0.55, '#ff9a4a', 'lighter', 1.5],
               ['fill', 0.13, '#ff9a4a', 'source-over'],
               ['flame', 0, 130.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 0, 230.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 0, 329.3, -5.677, 49.8, 49.8, 0.9, 'lighter']]],
             [False,
              True,
              True,
              [['stroke', 0.18, '#ff9a4a', 'lighter', 6],
               ['stroke', 0.55, '#ff9a4a', 'lighter', 1.5],
               ['fill', 0.13, '#ff9a4a', 'source-over'],
               ['flame', 0, 130.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 0, 230.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 0, 329.3, -5.677, 49.8, 49.8, 0.9, 'lighter']]],
             [False,
              True,
              True,
              [['stroke', 0.18, '#ff9a4a', 'lighter', 6],
               ['stroke', 0.55, '#ff9a4a', 'lighter', 1.5],
               ['fill', 0.13, '#ff9a4a', 'source-over'],
               ['flame', 0, 130.9, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 0, 230.1, -5.677, 49.8, 49.8, 0.9, 'lighter'],
               ['flame', 0, 329.3, -5.677, 49.8, 49.8, 0.9, 'lighter']]]])
        for one in calm:
            self.assertEqual(one[:3], [False, True, True])
            self.assertEqual([flame[1] for flame in one[3] if flame[0] == "flame"], [0, 0, 0])

    def test_the_edge_gives_way_under_the_sun_and_the_rain(self):
        """(桌缘暖色渐晕 alpha 0.06–0.10…和晴天、雨天共存时先削弱渐晕)  Four bands -- along the top, the bottom, the left and
        the right edge of the table, each from the colour at the very edge to nothing 66.22 in (0.14 of the table's short
        side) -- at 0.08 under no weather, under 沙暴 and under 雪景, at half of it (0.04) under 大晴天 and 雨天."""
        weather = self.pieces["hot_weather"]
        self.assertEqual(weather,             [[None,
              [['band',
                1,
                [0, 0, 0, 66.22],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                948,
                66.22],
               ['band',
                1,
                [0, 473, 0, 406.78],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                406.78,
                948,
                66.22],
               ['band',
                1,
                [0, 0, 66.22, 0],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                66.22,
                473],
               ['band',
                1,
                [948, 0, 881.78, 0],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                881.78,
                0,
                66.22,
                473]]],
             ['sandstorm',
              [['band',
                1,
                [0, 0, 0, 66.22],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                948,
                66.22],
               ['band',
                1,
                [0, 473, 0, 406.78],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                406.78,
                948,
                66.22],
               ['band',
                1,
                [0, 0, 66.22, 0],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                66.22,
                473],
               ['band',
                1,
                [948, 0, 881.78, 0],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                881.78,
                0,
                66.22,
                473]]],
             ['sunny',
              [['band',
                1,
                [0, 0, 0, 66.22],
                [[0, 'rgba(255, 154, 74, 0.04)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                948,
                66.22],
               ['band',
                1,
                [0, 473, 0, 406.78],
                [[0, 'rgba(255, 154, 74, 0.04)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                406.78,
                948,
                66.22],
               ['band',
                1,
                [0, 0, 66.22, 0],
                [[0, 'rgba(255, 154, 74, 0.04)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                66.22,
                473],
               ['band',
                1,
                [948, 0, 881.78, 0],
                [[0, 'rgba(255, 154, 74, 0.04)'], [1, 'rgba(255, 154, 74, 0)']],
                881.78,
                0,
                66.22,
                473]]],
             ['rain_dance',
              [['band',
                1,
                [0, 0, 0, 66.22],
                [[0, 'rgba(255, 154, 74, 0.04)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                948,
                66.22],
               ['band',
                1,
                [0, 473, 0, 406.78],
                [[0, 'rgba(255, 154, 74, 0.04)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                406.78,
                948,
                66.22],
               ['band',
                1,
                [0, 0, 66.22, 0],
                [[0, 'rgba(255, 154, 74, 0.04)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                66.22,
                473],
               ['band',
                1,
                [948, 0, 881.78, 0],
                [[0, 'rgba(255, 154, 74, 0.04)'], [1, 'rgba(255, 154, 74, 0)']],
                881.78,
                0,
                66.22,
                473]]],
             ['snowscape',
              [['band',
                1,
                [0, 0, 0, 66.22],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                948,
                66.22],
               ['band',
                1,
                [0, 473, 0, 406.78],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                406.78,
                948,
                66.22],
               ['band',
                1,
                [0, 0, 66.22, 0],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                0,
                0,
                66.22,
                473],
               ['band',
                1,
                [948, 0, 881.78, 0],
                [[0, 'rgba(255, 154, 74, 0.08)'], [1, 'rgba(255, 154, 74, 0)']],
                881.78,
                0,
                66.22,
                473]]]])
        self.assertEqual([one[0] for one in weather], [None, "sandstorm", "sunny", "rain_dance", "snowscape"])
        for name, bands in weather:
            with self.subTest(weather=name):
                self.assertEqual([one[4:] for one in bands], [[0, 0, 948, 66.22], [0, 406.78, 948, 66.22], [0, 0, 66.22, 473], [881.78, 0, 66.22, 473]])
                self.assertEqual([one[2] for one in bands], [[0, 0, 0, 66.22], [0, 473, 0, 406.78], [0, 0, 66.22, 0], [948, 0, 881.78, 0]])
                self.assertEqual([one[3][0][1] for one in bands], ["rgba(255, 154, 74, %s)" % (0.08 if name in (None, "sandstorm", "snowscape") else 0.04)] * 4)
                self.assertEqual([one[3][1] for one in bands], [[1, "rgba(255, 154, 74, 0)"]] * 4)

    def test_no_flame_of_the_pack_sparks_and_nothing_while_one_is_coming(self):
        """(7.4: 火舌回退火星; 6.2: 缺图只降级对应效果)  A pack without the flame, or one whose flame could not be read: five
        sparks rise from each of the three anchors (15 in all), each fading as it rises, in the flame's colour; while the
        picture is still coming nothing is drawn in its place (no flash of sparks before the flame)."""
        self.assertEqual(self.pieces["hot_fallback"],             [[['spark', 161.516, 26.925, 1.511, 0.594],
              ['spark', 151.578, 20.75, 1.336, 0.432],
              ['spark', 158.282, 14.575, 1.162, 0.27],
              ['spark', 155.201, 8.4, 0.988, 0.108],
              ['spark', 155.997, 33.1, 1.685, 0.756],
              ['spark', 255, 35.159, 1.743, 0.81],
              ['spark', 256.906, 28.984, 1.569, 0.648],
              ['spark', 251.298, 22.808, 1.394, 0.486],
              ['spark', 260.283, 16.633, 1.22, 0.324],
              ['spark', 248.444, 10.458, 1.046, 0.162],
              ['spark', 360.642, 12.516, 1.104, 0.216],
              ['spark', 346.823, 6.341, 0.93, 0.054],
              ['spark', 346.559, 31.042, 1.627, 0.702],
              ['spark', 362.16, 24.867, 1.453, 0.54],
              ['spark', 346.384, 18.692, 1.278, 0.378]],
             [['spark', 161.516, 26.925, 1.511, 0.594],
              ['spark', 151.578, 20.75, 1.336, 0.432],
              ['spark', 158.282, 14.575, 1.162, 0.27],
              ['spark', 155.201, 8.4, 0.988, 0.108],
              ['spark', 155.997, 33.1, 1.685, 0.756],
              ['spark', 255, 35.159, 1.743, 0.81],
              ['spark', 256.906, 28.984, 1.569, 0.648],
              ['spark', 251.298, 22.808, 1.394, 0.486],
              ['spark', 260.283, 16.633, 1.22, 0.324],
              ['spark', 248.444, 10.458, 1.046, 0.162],
              ['spark', 360.642, 12.516, 1.104, 0.216],
              ['spark', 346.823, 6.341, 0.93, 0.054],
              ['spark', 346.559, 31.042, 1.627, 0.702],
              ['spark', 362.16, 24.867, 1.453, 0.54],
              ['spark', 346.384, 18.692, 1.278, 0.378]],
             []])
        sparks, broken, coming = self.pieces["hot_fallback"]
        self.assertEqual((sparks == broken, len(sparks), coming), (True, 15, []))
        self.assertEqual([round(one[1], 1) for one in sparks[4::5]], [156.0, 248.4, 346.4])              # the lowest of each anchor's sparks
        self.assertTrue(all(one[0] == "spark" and 0 < one[4] < 0.82 for one in sparks))

    def test_a_duel_within_a_duel(self):
        """(3.4: 嵌套决斗以当前最内层为焦点)  A 决斗 played while another is resolved: the inner one's two cards are the duelists
        and every other seat -- the outer duel's two too -- a bystander; the inner one is heard as it begins; its end leaves no
        use open, and nothing is in focus (the show still holds the one before it, as it always did)."""
        within = self.pieces["hot_within"]
        self.assertEqual(within,             [[['hot:P1', False],
              ['hot:AI4', False],
              ['hot:dim:AI3', True],
              ['hot:dim:AI1', True],
              ['hot:dim:AI2', True],
              ['hot:edge', False]],
             ['duel_ignite', 'card_move'],
             [['hot:dim:P1', True],
              ['hot:dim:AI4', True],
              ['hot:AI3', False],
              ['hot:AI1', False],
              ['hot:dim:AI2', True],
              ['hot:edge', False]],
             ['duel_ignite', 'card_move'],
             [],
             ['shield'],
             [['P1', ['AI4']]],
             False])
        self.assertEqual([sorted(one[0] for one in key if not one[0].startswith("hot:dim")) for key in (within[0], within[2])],
                         [["hot:AI4", "hot:P1", "hot:edge"], ["hot:AI1", "hot:AI3", "hot:edge"]])
        self.assertEqual([sorted(one[0] for one in within[2] if one[0].startswith("hot:dim"))], [["hot:dim:AI2", "hot:dim:AI4", "hot:dim:P1"]])
        self.assertEqual((within[1], within[3], within[4], within[7]), (["duel_ignite", "card_move"], ["duel_ignite", "card_move"], [], False))

    def test_a_duelist_that_is_down_off_the_table_another_game(self):
        """(3.4: 死亡终止…断线或跳转后必须撤销)  A duelist that is down ends its duel; off the table nothing stands and no duel
        is held; another game begins from nothing, and its own first 决斗 stands."""
        self.assertEqual(self.pieces["hot_ended"],             [[],
             [],
             [],
             [],
             [],
             [['hot:P1', False],
              ['hot:AI4', False],
              ['hot:dim:AI3', True],
              ['hot:dim:AI1', True],
              ['hot:dim:AI2', True],
              ['hot:edge', False]]])
        self.assertEqual(self.pieces["hot_ended"][:5], [[], [], [], [], []])

    def test_the_way_back_is_the_first_round_s(self):
        """(保留旧开关，可分模块回退)  ``Show.duel2`` false, or a theme that has the first kit alone: nothing stands over the
        table and the duel is not heard."""
        self.assertEqual(self.pieces["hot_back"],             [[False, [], ['card_move'], 1], [False, [], ['card_move'], 1]])
        self.assertEqual(self.pieces["hot_back"], [[False, [], ["card_move"], 1], [False, [], ["card_move"], 1]])

    def test_no_plate_wears_a_class_of_the_duel(self):
        """The state is the canvas's alone: no plate wears a class for it (the shake, the chain and the rest are as they were)."""
        self.assertEqual(self.pieces["hot_worn"],             [[], [], [], [], []])
        self.assertEqual(self.pieces["hot_worn"], [[], [], [], [], []])

    def test_ten_duels_of_three_fixed_games(self):
        """(D01; G01: 重播、迟到音效、常驻累积)  Every 决斗 of the three fixed games -- ten --: nothing stands before its cue
        ``play`` and nothing outside any of them; with it both duelists' cards, the pictures of the other seats that live
        and the table's edge, and ``duel_ignite`` heard; through its answers (the stops 1102 to 1111 of the long duel: six
        杀 in answer, and two more cues of a card played) and on the blow the same; the cue ``result`` that follows takes it
        all -- and the 决斗 that ends the first game is over with the blow that ends the game --; never a sound of it again; a
        model drawn again asks nothing anew anywhere in the three games; no duel is left open at the end of a game."""
        lengths, dims = (163, 142, 1286), {163: [[]], 142: [["AI2", "AI3", "P1"], ["AI1", "AI2"]], 1286: [[]] * 7}
        windows = [(one[0], one[1], one[2]) for one in GAMES]
        self.assertEqual(windows, [(163, 160, 162), (142, 29, 31), (142, 63, 65), (1286, 22, 26), (1286, 264, 266), (1286, 322, 324), (1286, 614, 616), (1286, 747, 750),
                                   (1286, 935, 937), (1286, 1102, 1112)])
        at, heard_all, rows_all = 0, [], []
        for length in lengths:
            rows_all.append(self.steps[at:at + length])
            heard_all.extend(step["heard"] for step in self.steps[at:at + length])
            at += length
        self.assertEqual([[step["again"] for step in rows if step["again"]] for rows in rows_all], [[], [], []])
        self.assertEqual([rows[-1]["duels"] for rows in rows_all], [0, 0, 0])
        self.assertEqual(sum(names.count("duel_ignite") for names in heard_all), 10)
        # nothing of a duel stands outside the duels: every stop that has an entry is inside the window of one of its game
        for at, length in enumerate(lengths):
            inside = [stop for game, first, last, *_ in GAMES if game == length for stop in range(first, last + 1)]
            self.assertEqual([step["stop"] for step in rows_all[at] if step["hot"] and step["stop"] not in inside], [])
        for game, first, last, actor, targets, rows in GAMES:
            with self.subTest(game=game, first=first):
                self.assertEqual(len(targets), 1)
                dim = dims[game].pop(0)
                mine = rows_all[lengths.index(game)]
                self.assertEqual(rows, [[step["stop"], step["kind"], step["duels"], sorted(step["hot"]), step["heard"], step["again"]]
                                        for step in mine[first:min(last + 2, len(mine))]])
                for stop, kind, duels, hot, heard, again in rows:
                    # a duel stands from its cue ``play`` until the cue that closes it -- or, in the game that is lost at the
                    # blow, until the blow that ends the game
                    self.assertEqual((duels, hot), (1, sorted(["hot:" + actor, "hot:" + targets[0], "hot:edge"] + ["hot:dim:" + one for one in dim])) if first <= stop < last
                                     else (0, []), (stop, kind))
                    self.assertEqual(heard.count("duel_ignite"), 1 if stop == first else 0, (stop, heard))
                    self.assertEqual(again, [], (stop, again))
        self.assertEqual((len(GAMES), dims), (10, {163: [], 142: [], 1286: []}))


# ---- 7: a game's first model on a page (G01) ----


class LaidTests(unittest.TestCase):
    """A game's FIRST model on a page (the spec's G01: 重连, 后台返回, looking on): a page that joins a game in progress, comes back to
    one or looks on gets one model first -- the weather and the terrain that stand already are laid as they stand (the field the show
    holds, the layers behind the cards), and nothing is played for them.  Until 2026-12-30 the first model was the baseline alone and
    told the canvases nothing of the field: on such a page a weather that stood was not shown until it changed (seen in a headless
    Chromium: ``tmp/r2/probe_join_page.py``).  A show of its own in node, told what it says to the canvas behind the cards and what it
    plays; the models are made by hand over one model of a fixed game.  The expectations are what the probe printed
    (``probe_laid_pieces.py``)."""

    @classmethod
    def setUpClass(cls):
        five, cls.long = reel(FIVE), reel(LONG_DUEL)
        said = [text for texts in _rules_of_the_slots()["lines"].values() for text in texts]
        cls.pieces = _run({"pieces": {"model": reel(DUEL)[SLOT_BASE], "kit": _kit(), "sentences": said, "hot": five[HOT_FIVE],
                                      "duel": cls.long[HOT_PLAY]["stage"]["cards"][0]}})["pieces"]

    def test_a_page_that_comes_to_a_table_where_a_weather_and_a_terrain_stand_shows_them(self):
        """(G01: 重连、后台返回：状态恢复)  The page's first model has the rain and the electric terrain: the show holds that field,
        both layers stand behind the cards (nothing going out), no job is asked for and nothing is played -- no burst at the middle
        of the stage, no sound.  The model after, with the same field: the same layers, laid at the same moment, nothing played.
        A weather changes with the model after that: as always (the new one stands, the one before goes out, ``came`` is said)."""
        join, same, changed = self.pieces["laid_join"], self.pieces["laid_same"], self.pieces["laid_changed"]
        self.assertEqual(join,             [{'terrain': 'electric_terrain', 'weather': 'rain_dance'},
             [['weather', 'rain_dance', 0, None], ['terrain', 'electric_terrain', 0, None]],
             0,
             [],
             [[None, None], ['rain_dance', 'electric_terrain']]])
        self.assertEqual(same,             [{'terrain': 'electric_terrain', 'weather': 'rain_dance'},
             [['weather', 'rain_dance', 0, None], ['terrain', 'electric_terrain', 0, None]],
             0,
             [],
             3])
        self.assertEqual(changed,             [{'terrain': 'electric_terrain', 'weather': 'sandstorm'},
             [['weather', 'sandstorm', 0, None],
              ['terrain', 'electric_terrain', 0, None],
              ['weather', 'rain_dance', 0, 0]],
             0,
             ['came']])
        self.assertEqual(join[0], {"weather": "rain_dance", "terrain": "electric_terrain"})
        self.assertEqual((join[1], join[2], join[3]), ([["weather", "rain_dance", 0, None], ["terrain", "electric_terrain", 0, None]], 0, []))
        self.assertEqual(join[4], [[None, None], ["rain_dance", "electric_terrain"]])            # said once to the canvas behind the cards
        self.assertEqual((same[1], same[2], same[3], same[4]), (join[1], 0, [], 3))                # the same layers, laid where they were
        self.assertEqual((changed[0], changed[1][:2], changed[3]), ({"weather": "sandstorm", "terrain": "electric_terrain"},
                                                                    [["weather", "sandstorm", 0, None], ["terrain", "electric_terrain", 0, None]], ["came"]))
        self.assertEqual([one[:2] + [one[3] is not None] for one in changed[1][2:]], [["weather", "rain_dance", True]])   # the rain goes out

    def test_the_first_model_stays_the_baseline(self):
        """Nothing that happened before the page came is shown: a cue the first model carries (a 杀 played) asks for no job and no
        sound, opens no use -- the field is laid all the same.  A first model without a field lays nothing; the weather that comes
        with the model after is shown as always."""
        cue, none, arrival = self.pieces["laid_cue"], self.pieces["laid_none"], self.pieces["laid_arrival"]
        self.assertEqual(cue,             [{'terrain': None, 'weather': 'snowscape'}, [['weather', 'snowscape', 0, None]], 0, [], 0, None])
        self.assertEqual(none,             [{'terrain': None, 'weather': None}, [], 0, []])
        self.assertEqual(arrival,             [{'terrain': None, 'weather': 'snowscape'}, [['weather', 'snowscape', 0, None]], 0, ['came']])
        self.assertEqual((cue[0], cue[1], cue[2], cue[3], cue[4], cue[5]),
                         ({"weather": "snowscape", "terrain": None}, [["weather", "snowscape", 0, None]], 0, [], 0, None))
        self.assertEqual(none, [{"weather": None, "terrain": None}, [], 0, []])
        self.assertEqual((arrival[0], arrival[1], arrival[3]), ({"weather": "snowscape", "terrain": None}, [["weather", "snowscape", 0, None]], ["came"]))

    def test_off_the_table_and_another_game(self):
        """Off the table: no field is held and what stood goes out.  Another game whose first model has a field: it is laid as it
        stands, nothing played."""
        off, game = self.pieces["laid_off"], self.pieces["laid_game"]
        self.assertEqual(off,             [None, [['weather', 'rain_dance', 0, 0]], 0, []])
        self.assertEqual(game,             [{'terrain': 'grassy_terrain', 'weather': 'sandstorm'},
             [['weather', 'sandstorm', 0, None],
              ['terrain', 'grassy_terrain', 0, None],
              ['weather', 'rain_dance', 0, 0]],
             0,
             []])
        self.assertEqual((off[0], off[1][0][:2], off[1][0][3] is not None, off[2], off[3]), (None, ["weather", "rain_dance"], True, 0, []))
        self.assertEqual((game[0], [one[:2] for one in game[1][:2]], game[3]), ({"weather": "sandstorm", "terrain": "grassy_terrain"},
                                                                               [["weather", "sandstorm"], ["terrain", "grassy_terrain"]], []))

    def test_under_every_way_the_field_is_laid(self):
        """(规范 4.2: 极速或减少动态时保留色调)  The first round's field (``Show.field2`` false), 极速, the page's reduced motion,
        the dynamic environment off: the first model's field is told to the canvas behind the cards in each."""
        ways = self.pieces["laid_ways"]
        self.assertEqual(ways,             [[{'terrain': 'psychic_terrain', 'weather': 'rain_dance'},
              [['weather', 'rain_dance', 0, None], ['terrain', 'psychic_terrain', 0, None]],
              0,
              [],
              'standard',
              False,
              True],
             [{'terrain': 'psychic_terrain', 'weather': 'rain_dance'},
              [['weather', 'rain_dance', 0, None], ['terrain', 'psychic_terrain', 0, None]],
              0,
              [],
              'fast',
              False,
              True],
             [{'terrain': 'psychic_terrain', 'weather': 'rain_dance'},
              [['weather', 'rain_dance', 0, None], ['terrain', 'psychic_terrain', 0, None]],
              0,
              [],
              'standard',
              True,
              True],
             [{'terrain': 'psychic_terrain', 'weather': 'rain_dance'},
              [['weather', 'rain_dance', 0, None], ['terrain', 'psychic_terrain', 0, None]],
              0,
              [],
              'standard',
              False,
              False]])
        self.assertEqual([one[4:] for one in ways], [["standard", False, True], ["fast", False, True], ["standard", True, True], ["standard", False, False]])
        for way in ways:
            self.assertEqual((way[0], [one[:2] for one in way[1]], way[2], way[3]),
                             ({"weather": "rain_dance", "terrain": "psychic_terrain"}, [["weather", "rain_dance"], ["terrain", "psychic_terrain"]], 0, []))


# ---- 8: the second round's loops (the spec's 6.1; F01, G01) ----


class LoopTests(unittest.TestCase):
    """Under the table the weather's own sound and the terrain's (the spec's 6.1; E1–E4): 天气与场地各最多一路, gains 0.08 / 0.05, a
    fade of 300–500 ms, the same virtual weather does not begin again; the page's gesture unlocks them, mute and the dynamic
    environment and leaving the table end them.  An engine of its own in node over a FAKE WebAudio that says every source it is asked
    for, every gain it is told and when each voice stops, with a clock that stands still -- not a sound as heard; what is heard is
    looked at on the real page (``tmp/r2/probe_loops_page.py``).  The expectations are what the probe printed
    (``probe_loops_pieces.py``).  What a line holds: [what was done, [the two voices -- the weather's, the terrain's: the sound's
    name, ``-`` where none --, the context's sources -- name, how many times started, when stopped, whether it loops --], what
    follows: what each gain was told ([set / ramp / cancel, value, at]), the sources that may sound now, ...]."""

    @classmethod
    def setUpClass(cls):
        five, cls.long = reel(FIVE), reel(LONG_DUEL)
        said = [text for texts in _rules_of_the_slots()["lines"].values() for text in texts]
        cls.pieces = _run({"pieces": {"model": reel(DUEL)[SLOT_BASE], "kit": _kit(), "sentences": said, "hot": five[HOT_FIVE],
                                      "duel": cls.long[HOT_PLAY]["stage"]["cards"][0]}})["pieces"]

    def test_the_pack_holds_four_loops_and_the_engine_knows_what_weather_lays_each(self):
        """(规范 6.1; E1–E4)  Four loops in the second pack, each 8 s; the rain's, the sandstorm's, the snow's, the electric terrain's.
        A voice loops, and goes through its own gain to the page's output.  The fade and the two volumes are the spec's own
        numbers (300–500 ms; 0.08 / 0.05)."""
        shape, files, first = self.pieces["loops_shape"], self.pieces["loops_files"], self.pieces["loops_first"]
        self.assertEqual(shape,             [400,
             {'terrain': 0.05, 'weather': 0.08},
             {'electric': 'amb_electric', 'rain': 'amb_rain', 'sand': 'amb_wind_sand', 'snow': 'amb_wind_snow'}])
        self.assertEqual(shape, [400, {"weather": 0.08, "terrain": 0.05},
                                 {"rain": "amb_rain", "sand": "amb_wind_sand", "snow": "amb_wind_snow", "electric": "amb_electric"}])
        self.assertTrue(300 <= shape[0] <= 500)                                   # the spec's 300–500
        self.assertEqual(files,             [['amb_rain', 'art/fx/r2/sfx/amb_rain.wav', 8000, True],
             ['amb_wind_sand', 'art/fx/r2/sfx/amb_wind_sand.wav', 8000, True],
             ['amb_wind_snow', 'art/fx/r2/sfx/amb_wind_snow.wav', 8000, True],
             ['amb_electric', 'art/fx/r2/sfx/amb_electric.wav', 8000, True]])
        self.assertEqual([one[0] for one in files], ["amb_rain", "amb_wind_sand", "amb_wind_snow", "amb_electric"])
        self.assertEqual([one[2:] for one in files], [[8000, True]] * 4)            # each an 8 s loop (the spec's E1–E4)
        self.assertTrue(all(one[1] == "art/fx/r2/sfx/" + one[0] + ".wav" for one in files))
        self.assertEqual(first,             {'loop': True, 'through': True, 'to': True})
        self.assertEqual(first, {"loop": True, "through": True, "to": True})

    def test_nothing_sounds_before_the_page_is_let_out_and_the_first_touch_begins_what_is_wanted_now(self):
        """(规范 6.1: 遵循用户手势解锁; 解锁前不积压旧声音; G01)  The rain and the electric terrain wanted while the page was never
        touched: wanted, nothing sounding, no context.  A touch while the page is muted makes no context.  The first touch: the
        context runs and what is wanted NOW begins -- the weather's voice brought up to 0.08 and the terrain's to 0.05 over
        400 ms; each one source, looping, never stopped."""
        walk = self.pieces["loops_walk"]
        self.assertEqual(walk,             [['wanted before the page is touched',
              [['-', '-'], None],
              {'terrain': 'amb_electric', 'weather': 'amb_rain'}],
             ['a touch while the page is muted', [['-', '-'], None], None],
             ['the first touch',
              [['amb_rain', 'amb_electric'], [['amb_rain.wav', 1, None, True], ['amb_electric.wav', 1, None, True]]],
              [['amb_rain.wav', [['set', 0, 0], ['ramp', 0.08, 0.4]]],
               ['amb_electric.wav', [['set', 0, 0], ['ramp', 0.05, 0.4]]]]],
             ['the same field said 20 times',
              [['amb_rain', 'amb_electric'], [['amb_rain.wav', 1, None, True], ['amb_electric.wav', 1, None, True]]],
              True,
              True],
             ['雨天 for 乞雨: the same virtual weather',
              [['amb_rain', 'amb_electric'], [['amb_rain.wav', 1, None, True], ['amb_electric.wav', 1, None, True]]],
              True],
             ['the sandstorm, and no terrain; read five times while coming',
              [['amb_wind_sand', '-'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, None, True]]],
              [['amb_rain.wav', [['cancel', 0], ['set', 0.08, 0], ['ramp', 0, 0.4]]],
               ['amb_electric.wav', [['cancel', 0], ['set', 0.05, 0], ['ramp', 0, 0.4]]],
               ['amb_wind_sand.wav', [['set', 0, 0], ['ramp', 0.08, 0.4]]]],
              ['amb_wind_sand.wav'],
              ['amb_rain.wav', 'amb_electric.wav', 'amb_wind_sand.wav']],
             ['muted',
              [['-', '-'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True]]],
              [['amb_wind_sand.wav', [['cancel', 0], ['set', 0.08, 0], ['ramp', 0, 0.4]]]],
              []],
             ['unmuted',
              [['amb_wind_sand', '-'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, None, True]]],
              [['amb_wind_sand.wav', [['set', 0, 0], ['ramp', 0.08, 0.4]]]],
              ['amb_wind_sand.wav']],
             ['the dynamic environment off',
              [['-', '-'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True]]],
              []],
             ['the dynamic environment on',
              [['amb_wind_sand', '-'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, None, True]]],
              ['amb_wind_sand.wav']],
             ['the snow, and off the table before its sound is read',
              [['-', '-'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True]]],
              []],
             ['the snow again',
              [['amb_wind_snow', '-'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_snow.wav', 1, None, True]]],
              ['amb_wind_snow.wav']],
             ['let out: the context suspended, another weather came',
              [['-', '-'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_snow.wav', 1, 0.42, True],
                ['amb_rain.wav', 1, 0.42, True]]],
              {'terrain': 'amb_electric', 'weather': 'amb_wind_snow'}],
             ['let in again by a touch',
              [['amb_wind_snow', 'amb_electric'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, 0.42, True],
                ['amb_wind_snow.wav', 1, 0.42, True],
                ['amb_rain.wav', 1, 0.42, True],
                ['amb_wind_snow.wav', 1, None, True],
                ['amb_electric.wav', 1, None, True]]],
              'running',
              ['amb_wind_snow.wav', 'amb_electric.wav']],
             ['closed', [['-', '-'], None], None, {'terrain': None, 'weather': None}]])
        self.assertEqual(walk[0],
            ['wanted before the page is touched', [['-', '-'], None], {'terrain': 'amb_electric', 'weather': 'amb_rain'}]
        )
        self.assertEqual(walk[1], ['a touch while the page is muted', [['-', '-'], None], None])
        self.assertEqual(walk[2][0], "the first touch")
        self.assertEqual(walk[2][1],
            [['amb_rain', 'amb_electric'], [['amb_rain.wav', 1, None, True], ['amb_electric.wav', 1, None, True]]]
        )
        self.assertEqual(walk[2][2],
            [['amb_rain.wav', [['set', 0, 0], ['ramp', 0.08, 0.4]]],
             ['amb_electric.wav', [['set', 0, 0], ['ramp', 0.05, 0.4]]]]
        )

    def test_the_same_virtual_weather_does_not_begin_again_and_nothing_accumulates(self):
        """(规范 6.1: 天气与场地各最多一路, 同一虚拟天气不重启; 规范 4.1)  The same field said twenty times: the same two sources, each
        started once.  雨天 for 乞雨 (the same virtual weather under another id): the same source.  Another weather: the voices before
        are brought down over the fade and stop just after it, the new one comes up; read five times while its sound is being
        read: it is asked for once and begins once; one source may sound."""
        walk = self.pieces["loops_walk"]
        self.assertEqual([one[0] for one in walk][3:6], ["the same field said 20 times", "雨天 for 乞雨: the same virtual weather",
                                                        "the sandstorm, and no terrain; read five times while coming"])
        self.assertEqual(walk[3][2:], [True, True])
        self.assertEqual(walk[3][1][1][0][1:3], [1, None])          # started once, never stopped
        self.assertEqual(walk[4][2], True)
        self.assertEqual(walk[5][1][0], ['amb_wind_sand', '-'])
        self.assertEqual(walk[5][1][1],
            [['amb_rain.wav', 1, 0.42, True], ['amb_electric.wav', 1, 0.42, True], ['amb_wind_sand.wav', 1, None, True]]
        )
        self.assertEqual(walk[5][2],
            [['amb_rain.wav', [['cancel', 0], ['set', 0.08, 0], ['ramp', 0, 0.4]]],
             ['amb_electric.wav', [['cancel', 0], ['set', 0.05, 0], ['ramp', 0, 0.4]]],
             ['amb_wind_sand.wav', [['set', 0, 0], ['ramp', 0.08, 0.4]]]]
        )
        self.assertEqual(walk[5][3], ['amb_wind_sand.wav'])                              # one voice a role
        self.assertEqual(walk[5][4][-1:], ['amb_wind_sand.wav'])                    # the sandstorm's sound asked for once
        self.assertEqual(walk[5][4].count("amb_wind_sand.wav"), 1)

    def test_mute_and_the_dynamic_environment_end_the_loops_and_let_them_come_back(self):
        """(规范 6.1: 遵循静音、动态环境)  Muted: the voice is brought from where it is down to nought over the fade and its source stops
        just after; nothing may sound.  Unmuted: what stands begins again -- a new voice.  The dynamic environment off: it ends; on:
        it begins again.  大晴天 and 青草场地: the pack has no loop of either, none sounds.  A weather wanted and the table left
        before its sound is read: nothing sounds for it afterwards (nothing is held over); wanted again, it sounds."""
        walk = self.pieces["loops_walk"]
        self.assertEqual([one[0] for one in walk][6:12], ["muted", "unmuted", "the dynamic environment off", "the dynamic environment on",
                                                         "the snow, and off the table before its sound is read", "the snow again"])
        self.assertEqual(walk[6],
            ['muted',
             [['-', '-'],
              [['amb_rain.wav', 1, 0.42, True], ['amb_electric.wav', 1, 0.42, True], ['amb_wind_sand.wav', 1, 0.42, True]]],
             [['amb_wind_sand.wav', [['cancel', 0], ['set', 0.08, 0], ['ramp', 0, 0.4]]]],
             []]
        )
        self.assertEqual(walk[7][1],
            [['amb_wind_sand', '-'],
             [['amb_rain.wav', 1, 0.42, True],
              ['amb_electric.wav', 1, 0.42, True],
              ['amb_wind_sand.wav', 1, 0.42, True],
              ['amb_wind_sand.wav', 1, None, True]]]
        )
        self.assertEqual(walk[7][3], ['amb_wind_sand.wav'])
        self.assertEqual(walk[8][1][0], ['-', '-'])
        self.assertEqual(walk[8][2], [])
        self.assertEqual(walk[9][1][0], ['amb_wind_sand', '-'])
        self.assertEqual(walk[9][2], ['amb_wind_sand.wav'])
        self.assertEqual(walk[10][1][0], ['-', '-'])
        self.assertEqual(walk[10][2], [])
        self.assertEqual(walk[11][1][0], ['amb_wind_snow', '-'])
        self.assertEqual(walk[11][2], ['amb_wind_snow.wav'])

    def test_let_out_by_the_browser_let_in_again_and_closed(self):
        """(G01: 后台返回, 重连; 规范 6.1: 离桌清理)  The browser lets the page out (its context suspended) and another weather comes
        meanwhile: nothing is held as sounding.  A touch when the page is back: the context runs again and what is wanted NOW begins
        -- the weather that came while the page was away, not the one before.  ``close``: nothing sounds, nothing is wanted, no
        context."""
        walk = self.pieces["loops_walk"]
        self.assertEqual([one[0] for one in walk][12:], ["let out: the context suspended, another weather came", "let in again by a touch", "closed"])
        self.assertEqual(walk[12][1][0], ['-', '-'])
        self.assertEqual(walk[12][2], {'terrain': 'amb_electric', 'weather': 'amb_wind_snow'})
        self.assertEqual(walk[13][0], "let in again by a touch")
        self.assertEqual(walk[13][1],
            [['amb_wind_snow', 'amb_electric'],
             [['amb_rain.wav', 1, 0.42, True],
              ['amb_electric.wav', 1, 0.42, True],
              ['amb_wind_sand.wav', 1, 0.42, True],
              ['amb_wind_sand.wav', 1, 0.42, True],
              ['amb_wind_sand.wav', 1, 0.42, True],
              ['amb_wind_snow.wav', 1, 0.42, True],
              ['amb_rain.wav', 1, 0.42, True],
              ['amb_wind_snow.wav', 1, None, True],
              ['amb_electric.wav', 1, None, True]]]
        )
        self.assertEqual(walk[13][2], "running")
        self.assertEqual(walk[13][3], ['amb_wind_snow.wav', 'amb_electric.wav'])
        self.assertEqual(walk[14], ['closed', [['-', '-'], None], None, {'terrain': None, 'weather': None}])

    def test_a_sound_that_cannot_be_read_and_one_the_pack_lacks(self):
        """(规范 6.1: 缺音时静默; G02: 初始资源缺失)  The electric terrain's sound cannot be read: nothing sounds for it, the rain does;
        it is asked for once.  A pack without the snow's sound: nothing sounds for it and nothing is asked; the kit is changed for
        one that has it: the snow sounds, said by no one (the engine reads its voices against the kit it has now); then another
        weather: as always."""
        cannot, lacking = self.pieces["loops_cannot"], self.pieces["loops_lacking"]
        self.assertEqual(cannot,             [['the electric terrain cannot be read',
              [['amb_rain', '-'], [['amb_rain.wav', 1, None, True]]],
              ['amb_rain.wav', 'amb_electric.wav'],
              ['amb_rain.wav']]])
        self.assertEqual(lacking,             [['the pack has no sound of the snow', [['-', '-'], []], []],
             ['the kit that has it: the snow sounds, said by no one',
              [['amb_wind_snow', '-'], [['amb_wind_snow.wav', 1, None, True]]]],
             ['then the sandstorm',
              [['amb_wind_sand', '-'], [['amb_wind_snow.wav', 1, 0.42, True], ['amb_wind_sand.wav', 1, None, True]]]]])
        self.assertEqual(cannot,
            [['the electric terrain cannot be read',
              [['amb_rain', '-'], [['amb_rain.wav', 1, None, True]]],
              ['amb_rain.wav', 'amb_electric.wav'],
              ['amb_rain.wav']]]
        )
        self.assertEqual(lacking[0], ['the pack has no sound of the snow', [['-', '-'], []], []])
        self.assertEqual(lacking[1][1], [['amb_wind_snow', '-'], [['amb_wind_snow.wav', 1, None, True]]])
        self.assertEqual(lacking[2][1][0], ['amb_wind_sand', '-'])

    def test_the_show_says_its_field_to_the_engine(self):
        """(规范 6.1; G01: 重连, 旁观)  A show of its own, given models by hand: the game's FIRST model on the page -- a page that comes
        to a table where the rain and the electric terrain stand -- wants both loops as it lays the field; the page never touched,
        nothing sounds.  The first touch: both begin.  The model after, 雨天 for 乞雨: the same voice.  Muted in the show's own
        settings: both end, nothing may sound.  极速, and the page asked that nothing move: the loops end too now, and neither
        holds a weather over (PENDING 177)."""
        show = self.pieces["loops_show"]
        self.assertEqual(show,             [['the first model, with the rain and the electric terrain; the page never touched',
              [['-', '-'], None],
              {'terrain': 'amb_electric', 'weather': 'amb_rain'},
              {'terrain': 'electric_terrain', 'weather': 'rain_dance'}],
             ['the first touch',
              [['amb_rain', 'amb_electric'], [['amb_rain.wav', 1, None, True], ['amb_electric.wav', 1, None, True]]],
              [['amb_rain.wav', [['set', 0, 0], ['ramp', 0.08, 0.4]]],
               ['amb_electric.wav', [['set', 0, 0], ['ramp', 0.05, 0.4]]]]],
             ['another model: 雨天 for 乞雨, the same virtual weather',
              [['amb_rain', 'amb_electric'], [['amb_rain.wav', 1, None, True], ['amb_electric.wav', 1, None, True]]],
              True],
             ['muted in the settings of the show',
              [['-', '-'], [['amb_rain.wav', 1, 0.42, True], ['amb_electric.wav', 1, 0.42, True]]],
              []],
             ['unmuted, the dynamic environment off',
              [['-', '-'], [['amb_rain.wav', 1, 0.42, True], ['amb_electric.wav', 1, 0.42, True]]],
              []],
             ['the sandstorm, and no terrain; the dynamic environment still off',
              [['-', '-'], [['amb_rain.wav', 1, 0.42, True], ['amb_electric.wav', 1, 0.42, True]]],
              {'terrain': None, 'weather': 'sandstorm'},
              []],
             ['the dynamic environment on again, 极速',
              [['-', '-'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True]]],
              [['amb_rain.wav', [['cancel', 0], ['set', 0.08, 0], ['ramp', 0, 0.4]]],
               ['amb_electric.wav', [['cancel', 0], ['set', 0.05, 0], ['ramp', 0, 0.4]]]],
              'fast'],
             ['the page asks that nothing move',
              [['-', '-'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True]]],
              [],
              True],
             ['off the table',
              [['-', '-'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True]]],
              {'terrain': None, 'weather': None},
              None,
              []],
             ['another game: its first model',
              [['amb_wind_sand', '-'],
               [['amb_rain.wav', 1, 0.42, True],
                ['amb_electric.wav', 1, 0.42, True],
                ['amb_wind_sand.wav', 1, None, True]]],
              [['amb_wind_sand.wav', [['set', 0, 0], ['ramp', 0.08, 0.4]]]],
              {'terrain': 'grassy_terrain', 'weather': 'sandstorm'}],
             ['disposed', [['-', '-'], None], None, {'terrain': None, 'weather': None}, [], 'closed']])
        self.assertEqual(show[0],
            ['the first model, with the rain and the electric terrain; the page never touched',
             [['-', '-'], None],
             {'terrain': 'amb_electric', 'weather': 'amb_rain'},
             {'terrain': 'electric_terrain', 'weather': 'rain_dance'}]
        )
        self.assertEqual(show[1][1],
            [['amb_rain', 'amb_electric'], [['amb_rain.wav', 1, None, True], ['amb_electric.wav', 1, None, True]]]
        )
        self.assertEqual(show[1][2],
            [['amb_rain.wav', [['set', 0, 0], ['ramp', 0.08, 0.4]]],
             ['amb_electric.wav', [['set', 0, 0], ['ramp', 0.05, 0.4]]]]
        )
        self.assertEqual(show[2][0], "another model: 雨天 for 乞雨, the same virtual weather")
        self.assertEqual(show[2][1],
            [['amb_rain', 'amb_electric'], [['amb_rain.wav', 1, None, True], ['amb_electric.wav', 1, None, True]]]
        )
        self.assertEqual(show[2][2], True)
        self.assertEqual(show[3],
            ['muted in the settings of the show',
             [['-', '-'], [['amb_rain.wav', 1, 0.42, True], ['amb_electric.wav', 1, 0.42, True]]],
             []]
        )

    def test_fast_and_reduced_motion_end_them_as_disposed_and_off_the_table_do(self):
        """(规范 6.1; G01: 离桌清理; PENDING 177)  Unmuted with the dynamic environment off: nothing sounds, and a new weather under it is
        not held over.  The dynamic environment on again under 极速: nothing begins -- 极速 ends the loops too now, the first round's
        rule (极速 keeps words and sounds, none of the loops); where the page asks that nothing move, the voice ends as well, and
        neither holds a weather over.  Off the table: it ends, nothing is wanted, no field is held.  Another game, whose first model
        has the sandstorm: it begins.  Disposed: nothing sounds, no source may sound, nothing is wanted, the context is closed."""
        show = self.pieces["loops_show"]
        self.assertEqual([one[0] for one in show][4:], ["unmuted, the dynamic environment off",
                                                      "the sandstorm, and no terrain; the dynamic environment still off",
                                                      "the dynamic environment on again, 极速", "the page asks that nothing move",
                                                      "off the table", "another game: its first model", "disposed"])
        self.assertEqual(show[4][2], [])
        self.assertEqual(show[5][2:], [{'terrain': None, 'weather': 'sandstorm'}, []])
        self.assertEqual(show[6][0], "the dynamic environment on again, 极速")       # the sandstorm is wanted, and nothing begins
        self.assertEqual(show[6][1],
            [['-', '-'],
             [['amb_rain.wav', 1, 0.42, True], ['amb_electric.wav', 1, 0.42, True]]]
        )
        # the two gains' words are the ramp-outs of the environment step, read here for the first time; the sand's gain is never told
        self.assertEqual(show[6][2],
            [['amb_rain.wav', [['cancel', 0], ['set', 0.08, 0], ['ramp', 0, 0.4]]],
             ['amb_electric.wav', [['cancel', 0], ['set', 0.05, 0], ['ramp', 0, 0.4]]]]
        )
        self.assertEqual(show[6][3], "fast")
        self.assertEqual(show[7],
            ['the page asks that nothing move',
             [['-', '-'],
              [['amb_rain.wav', 1, 0.42, True], ['amb_electric.wav', 1, 0.42, True]]],
             [],
             True]
        )
        self.assertEqual(show[8],
            ['off the table',
             [['-', '-'],
              [['amb_rain.wav', 1, 0.42, True], ['amb_electric.wav', 1, 0.42, True]]],      # the sand never began: 极速 kept it off
             {'terrain': None, 'weather': None},
             None,
             []]
        )
        self.assertEqual(show[9][0], "another game: its first model")
        self.assertEqual(show[9][1],
            [['amb_wind_sand', '-'],
             [['amb_rain.wav', 1, 0.42, True],
              ['amb_electric.wav', 1, 0.42, True],
              ['amb_wind_sand.wav', 1, None, True]]]
        )
        self.assertEqual(show[9][2],
            [['amb_wind_sand.wav', [['set', 0, 0], ['ramp', 0.08, 0.4]]]]
        )
        self.assertEqual(show[9][3], {'terrain': 'grassy_terrain', 'weather': 'sandstorm'})
        self.assertEqual(show[10],
            ['disposed', [['-', '-'], None], None, {'terrain': None, 'weather': None}, [], 'closed']
        )

    def test_thirty_models_each_drawn_twice_begin_a_voice_for_a_change_alone(self):
        """(G01: 同停重画 10 次, 常驻累积)  Thirty models after one another, each drawn twice, the weather changing from one to the next
        and the terrain now and then: a voice begins for a change alone -- one where a weather with a loop takes the place of
        another, two where a terrain with a loop comes too, none for the same model again, none for the same virtual weather, none
        where the pack has no loop --; never more than one voice a role may sound; disposed, nothing may sound."""
        churn = self.pieces["loops_churn"]
        self.assertEqual(churn,             [[['rain_dance', None, 1, ['amb_rain.wav']],
              ['rainy', None, 0, ['amb_rain.wav']],
              ['sandstorm', 'electric_terrain', 2, ['amb_wind_sand.wav', 'amb_electric.wav']],
              ['sunny_day', None, 0, []],
              ['snowscape', 'grassy_terrain', 1, ['amb_wind_snow.wav']],
              ['rain_dance', 'electric_terrain', 2, ['amb_rain.wav', 'amb_electric.wav']],
              ['rain_dance', None, 0, ['amb_rain.wav']],
              ['rainy', None, 0, ['amb_rain.wav']],
              ['sandstorm', 'electric_terrain', 2, ['amb_wind_sand.wav', 'amb_electric.wav']],
              ['sunny_day', None, 0, []],
              ['snowscape', 'grassy_terrain', 1, ['amb_wind_snow.wav']],
              ['rain_dance', 'electric_terrain', 2, ['amb_rain.wav', 'amb_electric.wav']],
              ['rain_dance', None, 0, ['amb_rain.wav']],
              ['rainy', None, 0, ['amb_rain.wav']],
              ['sandstorm', 'electric_terrain', 2, ['amb_wind_sand.wav', 'amb_electric.wav']],
              ['sunny_day', None, 0, []],
              ['snowscape', 'grassy_terrain', 1, ['amb_wind_snow.wav']],
              ['rain_dance', 'electric_terrain', 2, ['amb_rain.wav', 'amb_electric.wav']],
              ['rain_dance', None, 0, ['amb_rain.wav']],
              ['rainy', None, 0, ['amb_rain.wav']],
              ['sandstorm', 'electric_terrain', 2, ['amb_wind_sand.wav', 'amb_electric.wav']],
              ['sunny_day', None, 0, []],
              ['snowscape', 'grassy_terrain', 1, ['amb_wind_snow.wav']],
              ['rain_dance', 'electric_terrain', 2, ['amb_rain.wav', 'amb_electric.wav']],
              ['rain_dance', None, 0, ['amb_rain.wav']],
              ['rainy', None, 0, ['amb_rain.wav']],
              ['sandstorm', 'electric_terrain', 2, ['amb_wind_sand.wav', 'amb_electric.wav']],
              ['sunny_day', None, 0, []],
              ['snowscape', 'grassy_terrain', 1, ['amb_wind_snow.wav']],
              ['rain_dance', 'electric_terrain', 2, ['amb_rain.wav', 'amb_electric.wav']]],
             26,
             2,
             [[['-', '-'], None], [], 'closed', {'terrain': None, 'weather': None}]])
        began, sources, most, after = churn
        self.assertEqual(len(began), 30)
        self.assertEqual([one[2] for one in began],
            [1, 0, 2, 0, 1, 2, 0, 0, 2, 0, 1, 2, 0, 0, 2, 0, 1, 2, 0, 0, 2, 0, 1, 2, 0, 0, 2, 0, 1, 2]
        )
        self.assertEqual(sum(one[2] for one in began), sources)
        self.assertEqual((sources, most), (26, 2))
        self.assertEqual(after, [[['-', '-'], None], [], 'closed', {'terrain': None, 'weather': None}])
        self.assertEqual([sorted(one[3]) for one in began][-1:], [['amb_electric.wav', 'amb_rain.wav']])


# ---- 9: the three ways back to the first round are the page's switches (the spec's 1) ----


class WayTests(unittest.TestCase):
    """Where the theme has the second pack, the four ways back to the first round -- the field, the hazards and auras of the seats,
    the duel's hot-blood state, the iron chain (PENDING 179) -- are switches of the show's settings panel (the spec's 1: 保留旧开关，
    可分模块回退).  Read in node: what the page keeps and reads (``readShow``, ``secondSettings``, ``setShow``) and a show of its own
    under the four switches -- no sound is made here: what is WANTED under the table is read off the engine; on the page itself the
    switches are pressed for real (``tmp/show_batch/probe_pieces.py``, this batch's probe).  A line of ``ways_show``: [what was done,
    the four switches as the show holds them (the field's, the seats', the duel's, the chain's), its three gates of the other modules,
    the loops wanted under the table, the field it holds, how many frames were asked for while the model was drawn, the layers behind
    the cards].  Beside them: 简易版 turning the show off (PENDING 170) and the system's 「减少动态」 read the moment it changes
    (PENDING 178) -- ``simple_show`` and ``motion_show``, the same probe's."""

    @classmethod
    def setUpClass(cls):
        five, cls.long = reel(FIVE), reel(LONG_DUEL)
        said = [text for texts in _rules_of_the_slots()["lines"].values() for text in texts]
        cls.pieces = _run({"pieces": {"model": reel(DUEL)[SLOT_BASE], "kit": _kit(), "sentences": said, "hot": five[HOT_FIVE],
                                      "duel": cls.long[HOT_PLAY]["stage"]["cards"][0]}})["pieces"]

    def test_the_page_keeps_the_four_ways_and_reads_them_only_where_the_theme_has_the_second_pack(self):
        """(规范 1: 保留旧开关，可分模块回退)  Before the form came the four are no settings: a key set then writes nothing.  The
        theme has the second pack: all four are on where nothing was kept, and are read with the rest.  Turned off: kept under the
        page's own keys (``show_field2``, ``show_seats2``, ``show_duel2``, ``show_chain2``); the first turned off once more writes
        nothing again; one turned on again is kept so.  Another page of the same browser reads back what was kept.  A theme with the
        first pack alone has no such switches: none is read, none can be set."""
        page = self.pieces["ways_page"]
        self.assertEqual(page,             [['a client before the form came', [False, False], False],
             ['the key is not a setting yet', False, {}],
             ['the theme has the second pack: all four on where nothing was kept',
              [True, True],
              {'ambient': True,
               'chain2': True,
               'duel2': True,
               'field2': True,
               'mode': 'standard',
               'modes': [['standard', '标准'], ['cinematic', '沉浸'], ['fast', '极速']],
               'mute': False,
               'seats2': True,
               'second': True,
               'shake': True,
               'speed': 1,
               'speeds': [1, 2, 4],
               'word': '标准'},
              {}],
             ['the four turned off (the first once more: nothing is written again)',
              {'ambient': True,
               'chain2': False,
               'duel2': False,
               'field2': False,
               'mode': 'standard',
               'modes': [['standard', '标准'], ['cinematic', '沉浸'], ['fast', '极速']],
               'mute': False,
               'seats2': False,
               'second': True,
               'shake': True,
               'speed': 1,
               'speeds': [1, 2, 4],
               'word': '标准'},
              {'pokeshark.settings.show_chain2': '0',
               'pokeshark.settings.show_duel2': '0',
               'pokeshark.settings.show_field2': '0',
               'pokeshark.settings.show_seats2': '0'}],
             ['the hazards and auras on again',
              True,
              {'pokeshark.settings.show_chain2': '0',
               'pokeshark.settings.show_duel2': '0',
               'pokeshark.settings.show_field2': '0',
               'pokeshark.settings.show_seats2': '1'}],
             ['another page of the same browser, after the form came',
              {'ambient': True,
               'chain2': False,
               'duel2': False,
               'field2': False,
               'mode': 'standard',
               'modes': [['standard', '标准'], ['cinematic', '沉浸'], ['fast', '极速']],
               'mute': False,
               'seats2': True,
               'second': True,
               'shake': True,
               'speed': 1,
               'speeds': [1, 2, 4],
               'word': '标准'}],
             ['a theme with the first pack alone: no such switches', [False, False], False]])
        self.assertEqual(page[0][1:], [[False, False], False])
        self.assertEqual(page[1][1:], [False, {}])
        self.assertEqual(page[2][1], [True, True])
        self.assertEqual(page[2][3], {})
        self.assertEqual({key: page[2][2][key] for key in ("second", "field2", "seats2", "duel2")},
            {'second': True, 'field2': True, 'seats2': True, 'duel2': True}
        )
        self.assertEqual(page[3][1],
            {'ambient': True,
             'chain2': False,
             'duel2': False,
             'field2': False,
             'mode': 'standard',
             'modes': [['standard', '标准'], ['cinematic', '沉浸'], ['fast', '极速']],
             'mute': False,
             'seats2': False,
             'second': True,
             'shake': True,
             'speed': 1,
             'speeds': [1, 2, 4],
             'word': '标准'}
        )
        self.assertEqual(page[3][2],
            {'pokeshark.settings.show_chain2': '0',
             'pokeshark.settings.show_duel2': '0',
             'pokeshark.settings.show_field2': '0',
             'pokeshark.settings.show_seats2': '0'}
        )
        self.assertEqual(page[4],
            ['the hazards and auras on again',
             True,
             {'pokeshark.settings.show_chain2': '0',
              'pokeshark.settings.show_duel2': '0',
              'pokeshark.settings.show_field2': '0',
              'pokeshark.settings.show_seats2': '1'}]
        )
        self.assertEqual({key: page[5][1][key] for key in ("field2", "seats2", "duel2", "chain2")},
            {'field2': False, 'seats2': True, 'duel2': False, 'chain2': False}
        )
        self.assertEqual(page[5][1]["second"], True)
        self.assertEqual(page[6], ['a theme with the first pack alone: no such switches', [False, False], False])

    def test_under_the_switches_the_show_takes_each_module_back_to_the_first_round(self):
        """(规范 1: 可分模块回退; 规范 6.1)  All three on: the field, the seats and the duel are the second round's, the rain's and the
        electric terrain's loops wanted.  The field's switch off: the field's gate shuts -- the first round's field is drawn, and no
        loop is wanted (the first round's field has none); the show still holds the model's field.  On again, and the hazards and
        auras off: the seats' gate shuts, the loops wanted again.  The hot-blood state off too: the duel's gate shuts.  All on again:
        the three gates open.  The chain off too: no gate of the others moves and the loops are wanted all the same (the chain
        has no gate of its own among them).  All on again: the three gates open.  Where the hazards and auras or the hot-blood state
        change, one frame more is asked for than the model's own (what stood a way no longer wanted is taken off the canvas)."""
        show = self.pieces["ways_show"]
        self.assertEqual([one[0] for one in show], ["the second round, all four on", "the field back to the first round",
                                                   "the field on again, the hazards and auras back", "the hot-blood state back too",
                                                   "the chain back to the first round", "all four on again"])
        self.assertEqual([one[1] for one in show],
            [[True, True, True, True], [False, True, True, True], [True, False, True, True],
             [True, False, False, True], [True, True, False, False], [True, True, True, True]])
        self.assertEqual([one[2] for one in show],
            [[True, True, True], [False, True, True], [True, False, True], [True, False, False], [True, True, False], [True, True, True]])
        self.assertEqual([one[3] for one in show],
            [{'terrain': 'amb_electric', 'weather': 'amb_rain'}, {'terrain': None, 'weather': None},
             {'terrain': 'amb_electric', 'weather': 'amb_rain'}, {'terrain': 'amb_electric', 'weather': 'amb_rain'},
             {'terrain': 'amb_electric', 'weather': 'amb_rain'}, {'terrain': 'amb_electric', 'weather': 'amb_rain'}])
        self.assertEqual([one[4] for one in show], [{'terrain': 'electric_terrain', 'weather': 'rain_dance'}] * 6)
        self.assertEqual([one[5] for one in show], [1, 2, 3, 2, 2, 2])
        self.assertEqual([one[6] for one in show], [['weather:rain_dance/rain', 'terrain:electric_terrain/electric']] * 6)

    def test_simple_mode_turns_the_show_off_and_back(self):
        """(PENDING 170)  简易版 on: the page draws every card as words and the show is off with it -- no model is read, nothing
        stands on either canvas, no loop is wanted under the table, and the cards keep the motion they always had (``has-fx`` off).
        Off again: the show is back -- the field lays itself from the model, the loops are wanted, the cards move."""
        show = self.pieces["simple_show"]
        self.assertEqual(show,
            [["the show on", True, 0, 0, ["weather:rain_dance", "terrain:electric_terrain"],
              {'terrain': 'amb_electric', 'weather': 'amb_rain'}, True],
             ["简易版 on: the show off", False, 0, 0, ["weather:rain_dance", "terrain:electric_terrain"],
              {'terrain': None, 'weather': None}, False],
             ["简易版 off: the show back", True, 0, 0, ["weather:rain_dance", "terrain:electric_terrain"],
              {'terrain': 'amb_electric', 'weather': 'amb_rain'}, True]])
        self.assertEqual([one[1] for one in show], [True, False, True])                  # the show lives, is off, lives
        self.assertEqual([one[6] for one in show], [True, False, True])                  # has-fx: the cards' own motion with it
        self.assertEqual([one[5] for one in show],
            [{'terrain': 'amb_electric', 'weather': 'amb_rain'}, {'terrain': None, 'weather': None},
             {'terrain': 'amb_electric', 'weather': 'amb_rain'}])
        # the second line's layers are the two that LEAVE (``quiet`` marked them; the field's clock runs on, the next read drops them)

    def test_the_reduced_motion_change_is_read_while_the_page_waits(self):
        """(PENDING 178)  The show listens to the system's 「减少动态」 query once; the query's change reads the settings again at
        once -- the state follows, the loops under the table end (PENDING 177) and the cards' motion stops, all without a model
        coming --; said again the other way, all comes back; and the listener goes with the show (``dispose``)."""
        show = self.pieces["motion_show"]
        self.assertEqual(show,
            [["the show listens to the query, and moves", 1, False, True,
              {'terrain': 'amb_electric', 'weather': 'amb_rain'}],
             ["the system asks that nothing move, no model came", True, False, {'terrain': None, 'weather': None}],
             ["it allows motion again", False, True, {'terrain': 'amb_electric', 'weather': 'amb_rain'}],
             ["disposed: the listener went with the show", 0]])


# ---- 9b: the seats the stage is ABOUT (PENDING 159/176) ----


class AboutTests(unittest.TestCase):
    """The model says, since 2027-01-01, what each action is ABOUT beside its targets (``stage.about``): the seat a
    无懈可击's battle is about (PENDING 159), and the two seats of a 决斗 that is being resolved (PENDING 176, the
    test beside the duel's).  Read in node over a crafted trio of models -- a neutral one laid first, then the play
    of a trick, then the 无懈可击 -- because the barrier and the flames are the show's to place."""

    @classmethod
    def setUpClass(cls):
        if _node() is None:
            raise unittest.SkipTest("node is not on the PATH")
        theme = Theme.load()
        cls.form = {"form": setup_form(theme), "codex": codex_view(theme), "stats": None, "name": theme.name}
        harvest = presenter.card_view("card:hearts_3_standard_2", theme)
        negate = presenter.card_view("card:spades_J_standard_1", theme)
        # real models to stand under the three stages: a hollow model draws nothing for the show to place
        base = copy.deepcopy(reel(LONG_DUEL)[10])
        def built(stage, seq):
            one = copy.deepcopy(base)
            one["stage"] = copy.deepcopy(stage)      # the stages are shared between the trios: each says its own
            one["seq"] = seq
            if one.get("request"):
                one["request"]["ms"] = 1
            return one
        quiet_stage = {"kind": None, "text": "", "actor": None, "cards": [], "targets": [], "damage": False,
                       "name": None, "line": "", "lines": {}, "about": []}
        play = {"kind": "play", "text": "AI1使用【五谷丰登】", "actor": "AI1", "cards": [harvest], "targets": ["P1", "AI2", "AI4"],
                "damage": False, "name": "五谷丰登", "line": "AI1使用【五谷丰登】。", "lines": {}, "about": []}
        said = {"kind": "negate", "text": "无懈可击：抵消原效果", "actor": "P1", "cards": [negate], "targets": [],
                "damage": False, "name": "无懈可击", "line": "", "lines": {}, "about": ["AI2"]}
        cls.trio = [built(quiet_stage, 9000), built(play, 9001), built(said, 9002)]
        silent = built(said, 9003)
        silent["stage"]["about"] = []
        cls.silent = [cls.trio[0], cls.trio[1], silent]

    def test_the_nullification_barrier_stands_where_the_model_says(self):
        """(PENDING 159)  The stage of a 无懈可击 says the seat the battle is about: the barrier stands THERE -- on a
        target of a 五谷丰登, whose window the show could not read before (three targets told nothing, and the card's
        outcomes name none of them) and stood over the stage alone.  A model that says nothing, the show says nothing:
        over the stage still, never a guess."""
        steps = _run({"bridge": {"form": self.form, "games": [self.trio]}})["bridge"]["steps"]
        self.assertEqual([one for one in steps[2]["asked"] if "negate" in one], ["effect negate @AI2"])
        steps = _run({"bridge": {"form": self.form, "games": [self.silent]}})["bridge"]["steps"]
        self.assertEqual([one for one in steps[2]["asked"] if "negate" in one], ["effect negate"])


# ---- 10: the ladder of a slow page, the caches of pictures and the chains' links (the spec's 4.2, 6.1) ----


class LadderTests(unittest.TestCase):
    """A page whose frames come late, or whose show costs more than the budget of a frame, takes the second round's field down a ladder in the
    order of the spec (4.2: 低配依次关闭虚化与尘团、降低前景密度、降低远景密度、静态化循环), and a page that is quiet again takes it up; the last
    step draws nothing, so there the page waits and tries the step above; the canvases
    are capped in pixels (4.2: 控制 DPR 和画布像素总量); the caches of pictures keep what is in use (缓存以当前活跃集合为底线，回收不活跃资源),
    on a page's first model the weather's pictures and those of what stands are asked for before the kit's common atlases (初始解码优先当前天气和
    在场状态), and a picture that comes late asks for the frame that draws it; where the pack's chain strip cannot be had the chains are woven
    oval links (6.1: 锁链回退椭圆链节).  Read in node on fields, canvases and shows of their own, with a fake Image that says what was asked
    for (the pieces say when a picture comes).  The expectations are what the probe printed (``probe_loops_pieces.py`` with
    ``PIECES_PREFIX=ladder``).  On the page itself the links were looked at beside the pack's strip (``tmp/r2/probe_links_page.py``).

    A line of ``ladder_learn``: [what was fed, whether the second round's field is the one drawn, the step, the quality, how many calm windows
    a step up asks, the calm windows counted, the step the page rose to, whether it waits there] -- or the wait, in milliseconds; of
    ``ladder_waits``: what was done and what the page came to; of ``ladder_front`` and ``ladder_pictures``: what was done and what the cache
    holds, in the order it was last used in."""

    @classmethod
    def setUpClass(cls):
        five, cls.long = reel(FIVE), reel(LONG_DUEL)
        said = [text for texts in _rules_of_the_slots()["lines"].values() for text in texts]
        cls.pieces = _run({"pieces": {"model": reel(DUEL)[SLOT_BASE], "kit": _kit(), "sentences": said, "hot": five[HOT_FIVE],
                                      "duel": cls.long[HOT_PLAY]["stage"]["cards"][0]}})["pieces"]

    def test_the_ladder_thins_the_field_in_the_order_of_the_spec(self):
        """(规范 4.2: 低配依次关闭虚化与尘团、降低前景密度、降低远景密度、静态化循环)  Nothing is drawn blurred on this page, so the
        first step takes only the sandstorm's clouds of dust; the second halves the room in the air and the places kept for a terrain;
        the third halves the room on the ground and leaves a terrain three fifths of its own life; on the fourth what loops stands
        still: the field does not live and, a layer once in, asks for no frame.  A desk shares 220 / 80 / 10 and a phone 70 / 16 / 2,
        as the spec says; the first round's own ``quality`` scales them still.  Told to keep the first round's field, the fourth step
        is not the page's.  What a page short of power was given before the ladder is its third step: the field's pieces, pinned
        then and not again, say so."""
        pieces = self.pieces
        self.assertEqual(pieces["ladder_rooms"],             [[[948, 473, 1240, 820],
              [[0, False, [220, 80, 10], True],
               [1, False, [220, 80, 10], True],
               [2, False, [220, 40, 5], True],
               [3, False, [110, 40, 5], True],
               [4, False, [110, 40, 5], False],
               ['quality 0.75 at the first step', [165, 60, 8]],
               ['quality 0.5, three steps down', [55, 20, 3]],
               ["the fourth step, told to keep the first round's field", True],
               ['the fourth step in 极速', False]]],
             [[390, 560, 390, 844],
              [[0, True, [70, 16, 2], True],
               [1, True, [70, 16, 2], True],
               [2, True, [70, 8, 1], True],
               [3, True, [35, 8, 1], True],
               [4, True, [35, 8, 1], False],
               ['quality 0.75 at the first step', [53, 12, 2]],
               ['quality 0.5, three steps down', [18, 4, 1]],
               ["the fourth step, told to keep the first round's field", True],
               ['the fourth step in 极速', False]]]])
        self.assertEqual(pieces["ladder_plans"],             [[[948, 473, 1240, 820],
              [[0,
                {'air': [['grass', 0, 8], ['sand', 0, 24], ['sand', 1, 40], ['sand', 2, 6]],
                 'ground': [['sand', 70], ['grass', 0]]}],
               [1,
                {'air': [['grass', 0, 8], ['sand', 0, 24], ['sand', 1, 40], ['sand', 2, 0]],
                 'ground': [['sand', 70], ['grass', 0]]}],
               [2,
                {'air': [['grass', 0, 5], ['sand', 0, 13], ['sand', 1, 22], ['sand', 2, 0]],
                 'ground': [['sand', 70], ['grass', 0]]}],
               [3,
                {'air': [['grass', 0, 5], ['sand', 0, 13], ['sand', 1, 22], ['sand', 2, 0]],
                 'ground': [['sand', 70], ['grass', 0]]}],
               [4,
                {'air': [['grass', 0, 5], ['sand', 0, 13], ['sand', 1, 22], ['sand', 2, 0]],
                 'ground': [['sand', 70], ['grass', 0]]}]]],
             [[390, 560, 390, 844],
              [[0,
                {'air': [['grass', 0, 2], ['sand', 0, 5], ['sand', 1, 8], ['sand', 2, 1]],
                 'ground': [['sand', 70], ['grass', 0]]}],
               [1,
                {'air': [['grass', 0, 2], ['sand', 0, 5], ['sand', 1, 9], ['sand', 2, 0]],
                 'ground': [['sand', 70], ['grass', 0]]}],
               [2,
                {'air': [['grass', 0, 1], ['sand', 0, 3], ['sand', 1, 4], ['sand', 2, 0]],
                 'ground': [['sand', 70], ['grass', 0]]}],
               [3,
                {'air': [['grass', 0, 1], ['sand', 0, 3], ['sand', 1, 4], ['sand', 2, 0]],
                 'ground': [['sand', 35], ['grass', 0]]}],
               [4,
                {'air': [['grass', 0, 1], ['sand', 0, 3], ['sand', 1, 4], ['sand', 2, 0]],
                 'ground': [['sand', 35], ['grass', 0]]}]]]])
        self.assertEqual(pieces["ladder_busy"],             [[0, True, True, True],
             [1, True, True, True],
             [2, True, True, True],
             [3, True, True, True],
             [4, False, True, False]])
        for where in pieces["ladder_rooms"]:
            line = where[1]
            self.assertEqual([one[0] for one in line[:5]], [0, 1, 2, 3, 4])
            self.assertEqual(line[0][2], line[1][2])              # the first step takes nothing from the room
            self.assertEqual(line[2][2][0], line[0][2][0])         # the ground keeps its room to the third step
            self.assertEqual(line[3][2], line[4][2])
            self.assertEqual([one[3] for one in line[:5]], [True, True, True, True, False])
        self.assertEqual(pieces["ladder_rooms"][0][1][0][2], [220, 80, 10])
        self.assertEqual(pieces["ladder_rooms"][1][1][0][2], [70, 16, 2])
        for where in pieces["ladder_plans"]:
            steps = {one[0]: one[1] for one in where[1]}
            self.assertEqual(steps[1]["ground"], steps[0]["ground"])
            self.assertEqual(steps[1]["air"][-1][:2], ["sand", 2])
            self.assertEqual(steps[1]["air"][-1][2], 0)                # the first step: no cloud of dust
            self.assertEqual(steps[1]["air"][0], steps[0]["air"][0])
            self.assertEqual(steps[2]["air"], steps[3]["air"])
            self.assertEqual(steps[4], steps[3])
        desk, phone = ({one[0]: one[1] for one in where[1]} for where in pieces["ladder_plans"])
        self.assertEqual(desk[1]["air"][1:3], desk[0]["air"][1:3])        # on a desk the weather fits its room: the rest is not scaled for it
        self.assertEqual(sum(one[2] for one in phone[1]["air"][1:]), sum(one[2] for one in phone[0]["air"][1:]))   # on a phone the dust's room goes to the rest
        self.assertEqual(desk[2]["air"][1:], [["sand", 0, 13], ["sand", 1, 22], ["sand", 2, 0]])
        self.assertEqual(pieces["ladder_plans"][0][1][0][1]["air"], [["grass", 0, 8], ["sand", 0, 24], ["sand", 1, 40], ["sand", 2, 6]])
        self.assertEqual(pieces["ladder_plans"][0][1][3][1]["ground"], [["sand", 70], ["grass", 0]])
        self.assertEqual(pieces["ladder_plans"][1][1][3][1]["ground"], [["sand", 35], ["grass", 0]])
        self.assertEqual([one[1:] for one in pieces["ladder_busy"]], [[True, True, True]] * 4 + [[False, True, False]])
        self.assertEqual(pieces["ladder_thin"], [pieces["field_thin"], pieces["field_thinMist"]])

    def test_a_slow_page_steps_down_the_ladder_and_a_quiet_one_up(self):
        """(规范 4.2: 低配依次关闭…; 8 ms 作为演出代码单帧执行预算)  A window of frames is judged by its middle one: one that came
        late (40 ms), or whose show cost more than 8 ms though its frames were on time, takes the page one step down -- before anything of
        the first round's own ``quality`` gives way, and only while the second round's field is the one drawn.  A step up takes calm
        windows in a row: five after a quiet start, twice as many after every failed climb (a page that falls back within five calm
        windows of the step it rose to: ten, twenty, forty, eighty at most -- a page on the edge of its budget does not swing between two
        steps) and half as many once a step up held as long; a slide that goes on is not counted step by step.  Told to keep the first
        round's field, or on a theme with the first pack alone, the first round's rule as it always was; a page that asked that nothing
        move learns nothing.  A page short of power from the start begins one step down, once."""
        learn = self.pieces["ladder_learn"]
        self.assertEqual(learn,             [['a page as it starts', True, 0, 1, 5, 0, None, False],
             ['seven windows on time, the show costing a millisecond a frame', True, 0, 1, 5, 7, None, False],
             ["a late window (40 ms): one step down; the first round's own measure is untouched",
              True,
              1,
              1,
              5,
              0,
              None,
              False],
             ['frames on time and the show a hair over the budget of a frame (8.1 ms): down all the same',
              True,
              2,
              1,
              5,
              0,
              None,
              False],
             ['eight: at the budget, neither way', True, 2, 1, 5, 0, None, False],
             ['four: neither calm nor over', True, 2, 1, 5, 0, None, False],
             ["two late windows: the ladder's end, where nothing moves, and the page waits there",
              True,
              4,
              1,
              5,
              0,
              None,
              True],
             ['…for as many milliseconds as five calm windows take at sixty frames a second', 7500],
             ['the wait is over: the step above is tried, and the page stands at a step it rose to',
              True,
              3,
              1,
              5,
              0,
              3,
              False],
             ['late again at once: a failed climb, back at the end', True, 4, 1, 10, 0, None, True],
             ['…and the next wait is twice as long (ms)', 15000],
             ['the next try holds five calm windows: not one step up yet (ten are asked)', True, 3, 1, 10, 5, 3, False],
             ['…and a late window then: back at the end, but no failed climb -- five calm windows held',
              True,
              4,
              1,
              10,
              0,
              None,
              True],
             ['…the wait is as it was (ms)', 15000],
             ['four failed climbs one after the other: the wait is capped', True, 4, 1, 80, 0, None, True],
             ['…(ms)', 120000],
             ['the page has room again: seventy-nine calm windows at the step it rose to',
              True,
              3,
              1,
              80,
              79,
              3,
              False],
             ['the eightieth: one step up', True, 2, 1, 80, 0, 2, False],
             ['eighty more: the next', True, 1, 1, 80, 0, 1, False],
             ['eighty more: the first step, the page still at a step it rose to', True, 0, 1, 80, 0, 0, False],
             ['at the first step it is not trusted yet', True, 0, 1, 80, 159, 0, False],
             ['held twice as long at the step it rose to: trusted again, and the calm a step up asks is halved',
              True,
              0,
              1,
              40,
              0,
              None,
              False],
             ['another page, four late windows one after the other', True, 4, 1, 5, 0, None, True],
             ['…its wait (ms)', 7500],
             ['the show at four milliseconds: four calm windows, judged at the last step by hand',
              True,
              4,
              1,
              5,
              4,
              None,
              True],
             ['the fifth: one step up', True, 3, 1, 5, 0, 3, False],
             ['four windows at 18.4 ms, the show cheap: calm', True, 3, 1, 5, 4, 3, False],
             ['one at 18.5: not calm -- the count begins again', True, 3, 1, 5, 0, 3, False],
             ['five calm: the step above', True, 2, 1, 5, 0, 2, False],
             ["told to keep the first round's field", False, 0, 1, 5, 0, None, False],
             ["three late windows: no step, the first round's own measure gives way a quarter at a time",
              False,
              0,
              0.5,
              5,
              0,
              None,
              False],
             ['a theme with the first pack alone', False, 0, 1, 5, 0, None, False],
             ['a late window', False, 0, 0.75, 5, 0, None, False],
             ['a page that asked that nothing move: nothing is learned', True, 0, 1, 5, 0, None, False],
             ['…and no timer was asked for by the three pages since', 0]])
        self.assertEqual(self.pieces["ladder_low"],             [['a page with room', 0, False, None],
             ["laid out as a phone's from then on: one step down, once", 1, True, True],
             ['roomy again: a page stays what it was found to be, and so does its step', 1, True],
             ['two late windows', 3, 5],
             ['another page, roomy, two late windows', 2, False, None],
             ["…then laid out as a phone's: no step for that, it is further down already", 2, True]])
        fed = {one[0]: one[1:] for one in learn}
        drawn = [one for one in learn if len(one) == 8]      # [fed, the second round's field drawn, step, quality, calm wanted, calm counted, step risen to, waits]
        for one in drawn:
            self.assertEqual(one[7], one[2] == 4)            # the page waits at the last step, and only there
            if one[1]:
                self.assertEqual(one[3], 1)                  # the ladder goes down before the first round's own measure gives way
            else:
                self.assertEqual(one[2], 0)                  # no ladder: the first round's field keeps its step
        self.assertEqual(fed["a page as it starts"], [True, 0, 1, 5, 0, None, False])
        self.assertEqual(fed["seven windows on time, the show costing a millisecond a frame"], [True, 0, 1, 5, 7, None, False])
        self.assertEqual(fed["a late window (40 ms): one step down; the first round's own measure is untouched"], [True, 1, 1, 5, 0, None, False])
        self.assertEqual(fed["frames on time and the show a hair over the budget of a frame (8.1 ms): down all the same"], [True, 2, 1, 5, 0, None, False])
        self.assertEqual(fed["eight: at the budget, neither way"], fed["four: neither calm nor over"])
        self.assertEqual(fed["two late windows: the ladder's end, where nothing moves, and the page waits there"], [True, 4, 1, 5, 0, None, True])
        self.assertEqual(fed["…for as many milliseconds as five calm windows take at sixty frames a second"], [7500])
        self.assertEqual(fed["the wait is over: the step above is tried, and the page stands at a step it rose to"], [True, 3, 1, 5, 0, 3, False])
        self.assertEqual(fed["late again at once: a failed climb, back at the end"], [True, 4, 1, 10, 0, None, True])
        self.assertEqual(fed["…and the next wait is twice as long (ms)"], [15000])
        self.assertEqual(fed["the next try holds five calm windows: not one step up yet (ten are asked)"], [True, 3, 1, 10, 5, 3, False])
        self.assertEqual(fed["…and a late window then: back at the end, but no failed climb -- five calm windows held"], [True, 4, 1, 10, 0, None, True])
        self.assertEqual(fed["…the wait is as it was (ms)"], [15000])
        capped = fed["four failed climbs one after the other: the wait is capped"]
        self.assertEqual(capped, [True, 4, 1, 80, 0, None, True])
        self.assertEqual(fed["…(ms)"], [capped[3] * 1500])           # as long as eighty calm windows take at sixty frames a second
        self.assertEqual(fed["the page has room again: seventy-nine calm windows at the step it rose to"], [True, 3, 1, 80, 79, 3, False])
        self.assertEqual(fed["the eightieth: one step up"], [True, 2, 1, 80, 0, 2, False])
        self.assertEqual(fed["eighty more: the next"], [True, 1, 1, 80, 0, 1, False])
        top = fed["eighty more: the first step, the page still at a step it rose to"]
        self.assertEqual(top, [True, 0, 1, 80, 0, 0, False])
        self.assertEqual(fed["at the first step it is not trusted yet"], top[:4] + [2 * top[3] - 1, 0, False])
        self.assertEqual(fed["held twice as long at the step it rose to: trusted again, and the calm a step up asks is halved"], top[:3] + [40, 0, None, False])
        slide = fed["another page, four late windows one after the other"]
        self.assertEqual(slide, [True, 4, 1, 5, 0, None, True])         # a slide that goes on is not counted step by step
        self.assertEqual(fed["…its wait (ms)"], [slide[3] * 1500])
        self.assertEqual(fed["the show at four milliseconds: four calm windows, judged at the last step by hand"], [True, 4, 1, 5, 4, None, True])
        self.assertEqual(fed["the fifth: one step up"], [True, 3, 1, 5, 0, 3, False])
        self.assertEqual(fed["four windows at 18.4 ms, the show cheap: calm"], [True, 3, 1, 5, 4, 3, False])
        self.assertEqual(fed["one at 18.5: not calm -- the count begins again"], [True, 3, 1, 5, 0, 3, False])
        self.assertEqual(fed["five calm: the step above"], [True, 2, 1, 5, 0, 2, False])
        self.assertEqual(fed["told to keep the first round's field"], [False, 0, 1, 5, 0, None, False])
        self.assertEqual(fed["three late windows: no step, the first round's own measure gives way a quarter at a time"], [False, 0, 0.5, 5, 0, None, False])
        self.assertEqual(fed["a theme with the first pack alone"], [False, 0, 1, 5, 0, None, False])
        self.assertEqual(fed["a late window"], [False, 0, 0.75, 5, 0, None, False])
        self.assertEqual(fed["a page that asked that nothing move: nothing is learned"], [True, 0, 1, 5, 0, None, False])
        self.assertEqual(fed["…and no timer was asked for by the three pages since"], [0])
        low = self.pieces["ladder_low"]
        self.assertEqual([one[1:3] for one in low[:3]], [[0, False], [1, True], [1, True]])
        self.assertEqual(low[3][1:], [3, 5])
        self.assertEqual(low[4][1], 2)
        self.assertEqual(low[5][1], 2)

    def test_a_window_of_frames_is_over_sooner_where_they_come_late(self):
        """(规范 4.2; a page at seven frames a second must not wait twelve seconds for every step of the ladder)  Where the second round's
        field is drawn a window is over once it has ninety frames, or 1500 ms of them and twelve at least: ninety on a page on time,
        thirty-eight where a frame takes 40 ms, thirteen at 117, twelve at 200.  The first round's page, or one told to keep its field,
        judges by ninety as it always did."""
        windows = self.pieces["ladder_windows"]
        self.assertEqual(windows,             [[16.7, 90, 90],
             [40, 38, 90],
             [117, 13, 90],
             [200, 12, 90],
             ["the second pack, told to keep the first round's field", 90]])
        self.assertEqual([one[0] for one in windows[:4]], [16.7, 40, 117, 200])
        self.assertEqual([one[1] for one in windows], [90, 38, 13, 12, 90])
        self.assertEqual([one[2] for one in windows[:4]], [90] * 4)
        self.assertEqual(windows[4][1], 90)

    def test_the_last_step_waits_and_off_the_table_nothing_is_tried(self):
        """(规范 4.2: 静态化循环; the design's 10: leaving the table ends every timer; 7.2 G01: 后台返回、离桌)  The last step of the
        ladder draws no frame, so nothing would be measured there: the page waits as long as the calm it asks for takes (five windows:
        seven and a half seconds), then tries the step above.  Off the table, or hidden, the step above is not tried -- nothing would be
        measured -- and the wait begins again; back at the same game while the wait stands, it is left as it is.  A banner, or leaving
        the table, ends it with the show's other timers, and the next model read at the table sets it again; a page that is gone waits
        for nothing.

        Coming back to the same game and the same model (7.2 G01: 离桌、后台返回 -- 状态恢复, 重复一次性数为 0): off the table the weather and the
        terrain are let go of with the rest; the same model, read again at the return, lays them as they stand (nothing is played for
        them) and sets the wait again -- until now a model that was told already showed nothing anew, the same model after a return
        included, so the field was not laid again until the next model came (seen on a real page: the page stayed at the third step
        with no frame for 64 s).  A model drawn again from there, as after a resize, is as it was."""
        waits = self.pieces["ladder_waits"]
        self.assertEqual(waits,             [['four late windows: the end, and the wait (ms)', True, 7500],
             ['the same model read again as a page draws it after a resize: nothing anew, the wait as it was',
              {'terrain': 'grassy_terrain', 'weather': 'rain_dance'},
              True,
              1],
             ['the wait is over off the table: nothing is tried, the wait begins again (ms)', None, True, 7500],
             ['back at the same game while the wait stands: it is left as it is', 4, True, 2],
             ["a banner (or leaving the table) ends it with the show's other timers", 4, False, 1],
             ['…and the next model read at the table sets it again (ms)', 4, True, 7500],
             ["off the table: the wait ends with the show's other timers, and the weather and the terrain are let go "
              'of',
              4,
              False,
              None,
              0],
             ['…and back at the same game, the same model read again: the wait is set again (ms), the weather and the '
              'terrain are laid as they stand, and nothing is played for them',
              4,
              True,
              7500,
              {'terrain': 'grassy_terrain', 'weather': 'rain_dance'},
              'terrain:grassy_terrain,terrain:grassy_terrain,weather:rain_dance,weather:rain_dance',
              0],
             ['…and drawn again from there, as after a resize: as it was',
              {'terrain': 'grassy_terrain', 'weather': 'rain_dance'},
              'terrain:grassy_terrain,terrain:grassy_terrain,weather:rain_dance,weather:rain_dance',
              0,
              4],
             ['hidden: nothing is tried, the wait begins again (ms)', None, True, 7500],
             ['seen again, the wait over: the step above is tried', 3, 1, 5, 0, 3, False],
             ['the page gone: no wait, and none asked for since', 3, False, 5]])
        self.assertEqual(waits[0][1:], [True, 7500])
        self.assertEqual(waits[1][1], {"terrain": "grassy_terrain", "weather": "rain_dance"})
        self.assertEqual(waits[1][2:], [True, 1])
        self.assertEqual(waits[2][2:], [True, 7500])
        self.assertEqual(waits[3][1:], [4, True, 2])
        self.assertEqual(waits[4][1:], [4, False, 1])
        self.assertEqual(waits[5][1:], [4, True, 7500])
        gone, back, again = waits[6], waits[7], waits[8]
        self.assertEqual(gone[1:], [4, False, None, 0])
        self.assertEqual(back[1:4], [4, True, 7500])
        self.assertEqual(back[4], waits[1][1])
        self.assertEqual(back[5], "terrain:grassy_terrain,terrain:grassy_terrain,weather:rain_dance,weather:rain_dance")
        self.assertEqual(back[6], 0)
        self.assertEqual(again[1:], [back[4], back[5], 0, 4])
        self.assertEqual(waits[9][2:], [True, 7500])
        self.assertEqual(waits[10][1:], [3, 1, 5, 0, 3, False])
        self.assertEqual(waits[11][1:], [3, False, 5])

    def test_the_canvases_are_capped_in_pixels_where_the_theme_has_the_second_pack(self):
        """(规范 4.2: 控制 DPR 和画布像素总量)  Where the theme has the second pack a canvas is drawn on at most 4,194,304 pixels
        (4096 by 1024), whatever the device's density: a window 1840 by 880 at density 2, 6.48 million pixels as the first round draws
        it, is drawn at 1.61 to a pixel -- 4.19 million; never under one; a desk's table and a phone's are under the cap and are drawn
        as before.  Without the second pack, or with the quality stepped down (a pixel to a pixel), as the first round does."""
        fit = self.pieces["ladder_fit"]
        self.assertEqual(fit,             [[4194304, "a desk's table, 948 by 473, density 2, the second pack", [2, 1896, 946, 1.794]],
             ['the same without the second pack', [2, 1896, 946, 1.794]],
             ['a window 1840 by 880, density 2, the second pack', [1.6094582104625446, 2961, 1416, 4.193]],
             ['the same without the second pack', [2, 3680, 1760, 6.477]],
             ['1840 by 880, quality 0.75 (a pixel to a pixel, as the first round does)', [1, 1840, 880, 1.619]],
             ['2560 by 1440, density 1', [1, 2560, 1440, 3.686]],
             ['3840 by 2160, density 1: never under one', [1, 3840, 2160, 8.294]],
             ["a phone's table, 390 by 560, density 3", [2, 780, 1120, 0.874]]])
        self.assertEqual(fit[0][0], 4194304)
        self.assertEqual(fit[0][2], fit[1][1])
        self.assertEqual(fit[2][1][3], 4.193)
        self.assertLessEqual(fit[2][1][1] * fit[2][1][2], 4194304)
        self.assertEqual(fit[3][1], [2, 3680, 1760, 6.477])
        self.assertEqual(fit[4][1][:2], [1, 1840])
        self.assertEqual([one[1][:2] for one in fit[5:8]], [[1, 2560], [1, 3840], [2, 780]])

    def test_the_caches_keep_what_is_in_use_and_let_the_rest_go_on_a_page_short_of_power(self):
        """(规范 4.2: 缓存以当前活跃集合为底线，回收不活跃资源; 单独记录常驻角色图集数量)  The canvas over the table: in use are the pictures
        of the effects that play or wait, and those of what stands (each standing entry names its picture); on a page that keeps twelve
        the oldest picture that nothing uses is let go of -- never the one that came -- and where every one is in use all stay; a page
        with room keeps them all; a picture let go of is asked for again, once; one that cannot be read is not asked for again.  The
        field: on a page short of power four pictures of the second pack at most, those of what stands and of what is going out aside
        (the floor); the weather's own are asked for again when it comes back.  How many different pictures what stands draws is said
        apart (``resident``).  Every picture that came, and every one that could not be read, asked the show for a frame once."""
        front, pictures = self.pieces["ladder_front"], self.pieces["ladder_pictures"]
        self.assertEqual(front,             [['what is in use: the pictures of the jobs and of what stands; how many different ones what stands draws',
              ['p1', 'p2', 'spikes', 'spikes', 'flame', 'chain_strip'],
              3],
             ['thirteen pictures came on a page that keeps twelve; p2 is played, p3 stands',
              ['p2', 'p3', 'p4', 'p5', 'p6', 'p7', 'p8', 'p9', 'p10', 'p11', 'p12', 'p13'],
              ['p2', 'p3']],
             ['and seven more came',
              ['p2', 'p3', 'p11', 'p12', 'p13', 'p14', 'p15', 'p16', 'p17', 'p18', 'p19', 'p20']],
             ['p2 and p3 drawn from, then p21 came: the oldest that nothing uses goes',
              ['p12', 'p13', 'p14', 'p15', 'p16', 'p17', 'p18', 'p19', 'p20', 'p2', 'p3', 'p21']],
             ['every picture in use, and another came: all stay', 13, 13],
             ['nothing uses the others any more, and one more came: twelve again, the oldest first',
              ['p14', 'p15', 'p16', 'p17', 'p18', 'p19', 'p20', 'p2', 'p3', 'p21', 'p22', 'p23']],
             ['p13, let go of above, is asked for again -- once for two asks -- and is not here meanwhile',
              1,
              12,
              False],
             ['…and is here: the oldest that nothing uses went for it',
              ['p15', 'p16', 'p17', 'p18', 'p19', 'p20', 'p2', 'p3', 'p21', 'p22', 'p23', 'p13']],
             ['a page with room keeps them all', 20],
             ['a picture that cannot be read: the show is asked for its frame all the same, and it is not asked for '
              'again',
              1,
              True,
              None,
              0],
             ['every picture that came to these pages, and the one that could not be read, asked the show for a frame '
              'once',
              45,
              45]])
        self.assertEqual(pictures,             [['nothing stands: nothing is asked for', 0, [], None],
             ['the sun is set: its rays are asked for', ['sun_rays'], ['sun_rays']],
             ['rain and grass, both here: three pictures',
              ['grass', 'rain_clouds', 'sun_rays'],
              ['sun_rays', 'rain_clouds', 'grass']],
             ['snow and the electric terrain set: their pictures are asked for', ['snowflakes', 'electric_grid']],
             ['the flakes are here: four pictures stay',
              ['grass', 'rain_clouds', 'snowflakes', 'sun_rays'],
              ['sun_rays', 'rain_clouds', 'grass', 'snowflakes']],
             ["the grid is here, a fifth: the sun's rays, that nothing stands on, are let go of",
              ['electric_grid', 'grass', 'rain_clouds', 'snowflakes'],
              ['rain_clouds', 'grass', 'snowflakes', 'electric_grid'],
              False],
             ['the sun again while the snow goes out: its rays are asked for again', ['sun_rays']],
             ["…and here: the rain's clouds are let go of, the snow's flakes stay while it goes",
              ['electric_grid', 'grass', 'snowflakes', 'sun_rays'],
              ['grass', 'electric_grid', 'snowflakes', 'sun_rays'],
              ['sun_rays', 'electric_grid', 'snowflakes']],
             ['the snow is gone: two pictures stand on nothing and stay till a fifth comes',
              ['electric_grid', 'grass', 'snowflakes', 'sun_rays'],
              ['grass', 'snowflakes', 'sun_rays', 'electric_grid'],
              ['sun_rays', 'electric_grid']],
             ['the sandstorm and the psychic terrain: dust and sigil are asked for', ['dust_cloud', 'psychic_sigil']],
             ['both here: the grass and the flakes, the oldest, are let go of',
              ['dust_cloud', 'electric_grid', 'psychic_sigil', 'sun_rays'],
              ['sun_rays', 'electric_grid', 'dust_cloud', 'psychic_sigil']],
             ['the rain asked for, and its picture cannot be read: the show is asked for its frame all the same',
              1,
              1,
              {'rain_clouds': True},
              []],
             ['…and it is not asked for again', 0],
             ['a page with room: every picture stays',
              5,
              ['sun_rays', 'rain_clouds', 'grass', 'snowflakes', 'electric_grid']],
             ['every picture that came to these fields, and the one that could not be read, asked the show for a frame '
              'once',
              14,
              14]])
        self.assertEqual(front[0][1], ["p1", "p2", "spikes", "spikes", "flame", "chain_strip"])
        self.assertEqual(front[0][2], 3)
        self.assertEqual(len(front[1][1]), 12)
        self.assertEqual("p1" in front[1][1], False)
        self.assertEqual(front[1][2], ["p2", "p3"])
        self.assertEqual(front[4][1:], [13, 13])
        self.assertEqual(front[6][1:], [1, 12, False])
        self.assertEqual(front[8][1], 20)
        self.assertEqual(front[9][1:], [1, True, None, 0])
        self.assertEqual(front[10][1], front[10][2])
        self.assertEqual(pictures[0][1], 0)
        self.assertEqual(pictures[5][1:3], [["electric_grid", "grass", "rain_clouds", "snowflakes"], ["rain_clouds", "grass", "snowflakes", "electric_grid"]])
        self.assertEqual(pictures[5][3], False)
        self.assertEqual(pictures[7][1], ["electric_grid", "grass", "snowflakes", "sun_rays"])
        self.assertEqual(pictures[11][1:], [1, 1, {"rain_clouds": True}, []])
        self.assertEqual(pictures[12][1], 0)
        self.assertEqual(pictures[13][1], 5)
        self.assertEqual(pictures[14][1], pictures[14][2])

    def test_the_weather_and_what_stands_are_decoded_first_and_a_late_picture_gets_its_frame(self):
        """(规范 4.2: 初始解码优先当前天气和在场状态)  On a page's first model the pictures of the weather and the terrain it lay are
        asked for first, then those of what stands over the seats (the strike a hazard will need, its own picture, the chains' strip),
        and the kit's four common atlases last -- until now these were asked for as the kit was given, before all of those.  The next
        model asks for nothing again; a canvas given its kit anew asks for what stands as the next model is read (the weather's
        pictures are the field's own and stay); the show given the kit anew asks for the common four once more.  A picture that comes,
        or that is known not to come, makes the canvas ask the show for the frame that draws it: where nothing else moves no other
        frame came before the next model.  ``data-show`` says the step and whether the page waits there, how many pictures the canvas
        over the table has decoded, and how many different ones what stands draws."""
        pieces = self.pieces
        self.assertEqual(pieces["ladder_first"],             [["the first model: rain, the grassy terrain, spikes over AI1, AI3 chained -- the weather's pictures, then "
              "what stands, then the kit's common four",
              ['rain_clouds', 'grass', 'spike_strike', 'chain_strip', 'spikes', 'slash', 'dodge', 'heal', 'impact']],
             ['the second model: nothing is asked for again', 0],
             ["…what stands asks again as the next model is read; the weather's pictures are the field's own and stay",
              ['chain_strip', 'spikes']],
             ['two pictures came: a frame is asked for at each', 2],
             ["the show given the kit anew: the standing pictures, then the four common ones, again; the weather's "
              "pictures are the field's own and are still here",
              ['chain_strip', 'spikes', 'slash', 'dodge', 'heal', 'impact']],
             ['and once only', 0]])
        self.assertEqual(pieces["ladder_wake"],             [['the canvas over the table and the field each say a picture came', 2],
             ['a model drawn asks for a frame of its own', 1]])
        self.assertEqual(pieces["ladder_data"],             [['after the first model, the strip not here yet',
              'data-show',
              {'atlases': 0,
               'frames': 0,
               'level': 'standard',
               'longest': 0,
               'lost': 0,
               'playing': 0,
               'quality': 1,
               'resident': 2,
               'step': 0,
               'waiting': False}],
             ['the strip here, three steps down',
              {'atlases': 1,
               'frames': 0,
               'level': 'standard',
               'longest': 0,
               'lost': 0,
               'playing': 0,
               'quality': 1,
               'resident': 2,
               'step': 3,
               'waiting': False}],
             ['the last step: nothing moves, and the page waits there for the step above',
              {'atlases': 1,
               'frames': 0,
               'level': 'standard',
               'longest': 0,
               'lost': 0,
               'playing': 0,
               'quality': 1,
               'resident': 2,
               'step': 4,
               'waiting': True}]])
        first = pieces["ladder_first"]
        self.assertEqual(first[0][1], ["rain_clouds", "grass", "spike_strike", "chain_strip", "spikes", "slash", "dodge", "heal", "impact"])
        self.assertEqual(first[1][1], 0)
        self.assertEqual(first[2][1], ["chain_strip", "spikes"])
        self.assertEqual(first[3][1], 2)
        self.assertEqual(first[4][1], ["chain_strip", "spikes", "slash", "dodge", "heal", "impact"])
        self.assertEqual(first[5][1], 0)
        self.assertEqual(pieces["ladder_wake"], [["the canvas over the table and the field each say a picture came", 2], ["a model drawn asks for a frame of its own", 1]])
        self.assertEqual(pieces["ladder_data"][0][2]["resident"], 2)
        self.assertEqual(pieces["ladder_data"][0][2]["atlases"], 0)
        self.assertEqual([pieces["ladder_data"][0][2][key] for key in ("step", "waiting")], [0, False])
        self.assertEqual(pieces["ladder_data"][1][1], {"atlases": 1, "frames": 0, "level": "standard", "longest": 0, "lost": 0, "playing": 0,
                                                      "quality": 1, "resident": 2, "step": 3, "waiting": False})
        self.assertEqual(pieces["ladder_data"][2][1], {"atlases": 1, "frames": 0, "level": "standard", "longest": 0, "lost": 0, "playing": 0,
                                                      "quality": 1, "resident": 2, "step": 4, "waiting": True})

    def test_the_chains_are_woven_oval_links_where_the_strip_cannot_be_had(self):
        """(规范 6.1: 锁链回退椭圆链节)  Where the theme has the second pack the strips stand over every chained seat whether or not the
        pack's ``chain_strip`` can be had.  Its picture on its way: nothing is drawn yet.  The picture cannot be read, or the catalog
        has none: the same two strips across the picture, at the same 0.94, each a chain of steel ovals with a dark edge, every link
        drawn again where it passes over the one before it (the lower half of their meeting for one link, the upper half for the
        next): 33 ovals to a strip over a portrait 100 by 120 (17 links, 16 of them drawn again over the next), 55 over a
        sprite 100 by 50.  A theme with the first pack alone: nothing
        stands for the chains."""
        links = self.pieces["ladder_links"]
        self.assertEqual(links,             [["the pack's strip here",
              {'alpha': 0.94,
               'clips': 3,
               'first': [],
               'inks': {},
               'keys': ['bound:AI1', 'bound:AI3'],
               'last': [],
               'links': 0,
               'picture': 'chain_strip',
               'still': True,
               'strokes': 0,
               'tiles': 12,
               'widths': []}],
             ['the strip on its way: nothing yet',
              {'alpha': 1,
               'clips': 1,
               'first': [],
               'inks': {},
               'keys': ['bound:AI1', 'bound:AI3'],
               'last': [],
               'links': 0,
               'picture': 'chain_strip',
               'still': True,
               'strokes': 0,
               'tiles': 0,
               'widths': []}],
             ["the strip cannot be read: links of the page's own",
              {'alpha': 0.94,
               'clips': 89,
               'first': [['ellipse', -83.13, 0, 12.9, 6.14, 0, 0, 6.28],
                         ['ellipse', -73.07, 0, 12.9, 6.14, 0, 0, 6.28],
                         ['ellipse', -63.01, 0, 12.9, 6.14, 0, 0, 6.28],
                         ['ellipse', -52.94, 0, 12.9, 6.14, 0, 0, 6.28]],
               'inks': {'#14161c': 176, '#b4bfce': 176},
               'keys': ['bound:AI1', 'bound:AI3'],
               'last': [['ellipse', 46.83, 0, 5.38, 2.56, 0, 0, 6.28], ['ellipse', 51.03, 0, 5.38, 2.56, 0, 0, 6.28]],
               'links': 176,
               'picture': 'chain_strip',
               'still': True,
               'strokes': 352,
               'tiles': 0,
               'widths': [['width', 2.4576000000000002],
                          ['width', 1.10592],
                          ['width', 2.4576000000000002],
                          ['width', 1.10592]]}],
             ['a catalog without the strip: links all the same',
              {'alpha': 0.94,
               'clips': 89,
               'first': [['ellipse', -83.13, 0, 12.9, 6.14, 0, 0, 6.28],
                         ['ellipse', -73.07, 0, 12.9, 6.14, 0, 0, 6.28],
                         ['ellipse', -63.01, 0, 12.9, 6.14, 0, 0, 6.28],
                         ['ellipse', -52.94, 0, 12.9, 6.14, 0, 0, 6.28]],
               'inks': {'#14161c': 176, '#b4bfce': 176},
               'keys': ['bound:AI1', 'bound:AI3'],
               'last': [['ellipse', 46.83, 0, 5.38, 2.56, 0, 0, 6.28], ['ellipse', 51.03, 0, 5.38, 2.56, 0, 0, 6.28]],
               'links': 176,
               'picture': 'chain_strip',
               'still': True,
               'strokes': 352,
               'tiles': 0,
               'widths': [['width', 2.4576000000000002],
                          ['width', 1.10592],
                          ['width', 2.4576000000000002],
                          ['width', 1.10592]]}],
             ['a theme with the first pack alone: nothing stands for the chains',
              {'alpha': 1,
               'clips': 1,
               'first': [],
               'inks': {},
               'keys': [],
               'last': [],
               'links': 0,
               'strokes': 0,
               'tiles': 0,
               'widths': []}]])
        self.assertEqual([one[0] for one in links], ["the pack's strip here", "the strip on its way: nothing yet", "the strip cannot be read: links of the page's own",
                                                    "a catalog without the strip: links all the same", "a theme with the first pack alone: nothing stands for the chains"])
        strip, waiting, woven, catalog, first = (one[1] for one in links)
        self.assertEqual((strip["tiles"], strip["links"]), (12, 0))
        self.assertEqual((waiting["tiles"], waiting["links"], waiting["alpha"]), (0, 0, 1))
        self.assertEqual([one["keys"] for one in (strip, waiting, woven, catalog)], [["bound:AI1", "bound:AI3"]] * 4)
        self.assertEqual(first["keys"], [])
        self.assertEqual(woven, catalog)
        self.assertEqual((woven["links"], woven["strokes"], woven["clips"], woven["tiles"]), (176, 352, 89, 0))
        self.assertEqual(woven["inks"], {"#14161c": 176, "#b4bfce": 176})
        self.assertEqual(woven["first"][0], ["ellipse", -83.13, 0, 12.9, 6.14, 0, 0, 6.28])
        self.assertEqual(woven["last"][-1], ["ellipse", 51.03, 0, 5.38, 2.56, 0, 0, 6.28])
