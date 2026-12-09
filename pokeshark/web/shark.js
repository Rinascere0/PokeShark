/* The page of PokeShark in a browser: it draws the model the desktop page draws (tests/shark_views/ are samples
   of it) and answers the server.  Loaded by index.html of this directory when the game runs on its own
   (python serve.py) and by the lobby of Pokemon Battle Env, which finds it at /shark/shark.js and mounts it into
   a page of its own with PokeShark.mount(element, {ws, embedded, leave}).

   Three parts, each without the next: read() and readForm() say what the page shows (nothing here looks at an
   element, and tests/shark_client_js.py compares it with what the desktop page shows for the same models);
   Client decides what a click or the clock answers (it talks through the send it is given, and waits with the
   clock it is given); the rest draws a reading into the element and connects the WebSocket. */

(function (root) {
    'use strict';

    var VERSION = 1;
    var SPEEDS = [1, 2, 4];
    var SPECTATE_MS = 1100, AUTO_MS = 450, ARM_FOR = 3000, NOTE_FOR = 2600, BUBBLE_FOR = 900, KEEP_LOG = 1500;
    var PLAY = 'play', PROMPT = 'prompt', PRESENT = 'present', SPECTATE = 'spectate';
    var CARD_SIZES = {hand: [78, 110], mini: [52, 74], mid: [84, 118], stage: [104, 146], wide: [128, 180]};
    var CARD_ONLY = /^[^\s【（]+ [a-z]+:\S+$/;
    var PLAYING = '出牌阶段：点一张手牌，再点它要做的事。';
    var SEVERAL = '（可以多选：选好以后点「确定」）';
    var WAITING = '等待中…';
    var NO_CUE = '对局开始';
    var WENT_AWAY = '和服务器的连接断了；请刷新页面。';
    var OTHER_VERSION = '页面和服务器不是同一个版本；请刷新页面。';
    var TIPS = {
        auto: '让电脑替你出牌，直到你再点一次',
        resign: '认输：这一局按你输了记',
        leave: '离开这一局；没有打完的一局不记录',
        again: '同样的设置，另起一局',
        back: '回到开局的页面，换模式、武将或身份'
    };
    var SETTINGS = ('mode', 'difficulty', 'hero', 'identity', 'speed').split(' ');

    // -- what the model says ----------------------------------------------------------------------------------------

    function requestOf(model) {
        return model ? model.request : null;
    }

    function waitsForPerson(model) {
        var request = requestOf(model);
        return !!request && (request.kind === PLAY || request.kind === PROMPT) && request.seat === model.me;
    }

    function isOver(model) {
        return !!model && model.result !== null;
    }

    function spectating(model) {
        var request = requestOf(model);
        return !!request && request.kind === SPECTATE;
    }

    function isPause(model) {
        var request = requestOf(model);
        return !!request && request.kind === PRESENT && !isOver(model);
    }

    function mine(model) {
        for (var index = 0; index < model.seats.length; index += 1) {
            if (model.seats[index].me) return model.seats[index];
        }
        return null;
    }

    function rankOf(card) {
        return card.rank ? String(card.rank) : '';
    }

    function tooltipOfCard(card) {
        if (!card) return '';
        var head = (card.name + '\u3000' + (card.suit_name || '') + ' ' + rankOf(card)).replace(/\s+$/, '');
        return head + (card.text ? '\n' + card.text : '');
    }

    function cardWords(card) {
        var suit = ((card.suit_name || '') + ' ' + rankOf(card)).trim();
        return card.name + (suit ? '（' + suit + '）' : '') + (card.text ? '：' + card.text : '');
    }

    function tooltipOfSeat(seat) {
        var hero = seat.hero;
        var lines = [hero.name + '\u3000' + hero.kingdom_name + (seat.role_name ? '\u3000' + seat.role_name : ''),
                     '体力 ' + seat.hp + '/' + seat.max_hp + '\u3000手牌 ' + seat.hand
                     + (!seat.me && seat.distance !== null && seat.distance !== undefined ? '\u3000距离 ' + seat.distance : '')];
        var skills = hero.skills.map(function (skill) {
            return '【' + skill.name + '】' + (skill.lord ? '主公技，' : '') + skill.text;
        });
        if (skills.length) lines.push(skills.join('\n'));
        [['装备', seat.equips], ['判定区', seat.judge]].forEach(function (pair) {
            if (pair[1].length) {
                lines.push(pair[1].map(function (card) { return pair[0] + '：' + cardWords(card); }).join('\n'));
            }
        });
        return lines.join('\n');
    }

    function optionWords(label) {
        return CARD_ONLY.test(label) ? '' : label.split(/[【（]/)[0];
    }

    function speedTip(speed) {
        return '速度 ' + speed + '×：每个动作停多久再往下走';
    }

    function actionWords(action) {
        return action.label + (action.target_names.length ? '\u3000→ ' + action.target_names.join('、') : '');
    }

    function hasDistance(seat) {
        return !seat.me && seat.distance !== null && seat.distance !== undefined;
    }

    // -- what the page shows ----------------------------------------------------------------------------------------

    function readPlate(seat, model, page) {
        var bubble = page.bubbles[seat.id] || '';
        var role = seat.role_name || '';
        var roleKind = role ? 'named' : (model.identities && !seat.me ? 'unknown' : 'none');
        if (roleKind === 'unknown') role = '？';
        var words = [seat.hero.name, seat.hero.kingdom_name];
        if (seat.me) words.push('你');
        if (roleKind !== 'none') words.push(role);
        words.push(String(seat.hand));
        var right = bubble || (!seat.alive ? '阵亡' : (hasDistance(seat) ? '距离 ' + seat.distance : ''));
        if (right) words.push(right);
        return {
            id: seat.id, order: seat.order, words: words, dead: !seat.alive, current: !!seat.current, bubble: bubble,
            name: seat.hero.name, kingdom: seat.hero.kingdom_name, colour: seat.hero.colour, you: !!seat.me,
            role: roleKind === 'none' ? '' : role, roleKind: roleKind, roleColour: seat.role_colour || '#9aa7b9',
            hp: seat.hp, maxHp: seat.max_hp, hand: seat.hand, right: right,
            chips: seat.equips.concat(seat.judge).map(function (card, index) {
                var judge = index >= seat.equips.length;
                return {name: card.name, judge: judge, tip: (judge ? '判定区：' : '装备：') + cardWords(card)};
            }),
            tip: tooltipOfSeat(seat).split('\n')
        };
    }

    function readBar(model, page, status) {
        var request = model.request;
        var bar = {context: '', options: [], ok: false, okOn: false, cancel: false, end: false, skip: false, note: page.note || status || ''};
        var add = function (option) {
            bar.options.push(option);
        };
        var skills = function () {
            request.actions.forEach(function (action) {
                if (action.card || action.cost.length) return;
                add({id: action.id, text: actionWords(action), card: false, look: 'Skill', checked: false,
                     tip: action.skill_text ? '【' + action.skill_name + '】' + action.skill_text : ''});
            });
        };
        if (isOver(model)) {
            bar.context = '对局结束。';
        } else if (!request) {
            bar.context = WAITING;
        } else if (request.kind === PLAY) {
            bar.context = PLAYING;
            if (page.selected === null) {                   // 结束回合 is always there, and the skills of my hero
                bar.end = true;
                skills();
            } else {                                        // a card of the hand is chosen: what can be done with it
                bar.cancel = true;
                request.actions.forEach(function (action) {
                    var used = (action.card ? [action.card] : []).concat(action.cost);
                    if (used.some(function (card) { return card.id === page.selected; })) {
                        add({id: action.id, text: actionWords(action), card: false, look: '', checked: false,
                             tip: used.map(tooltipOfCard).join('\n')});
                    }
                });
                skills();
            }
        } else if (request.kind === PROMPT) {
            var several = request.max > 1;
            bar.context = [request.title, request.message].filter(Boolean).join('\u3000') + (several ? SEVERAL : '');
            request.options.forEach(function (option) {
                add({id: option.id, text: option.card ? optionWords(option.label) : option.label, card: !!option.card,
                     look: !option.card && option.category === 'pass' ? 'Pass' : '',
                     checked: several && page.chosenIds.indexOf(option.id) >= 0,
                     tip: option.card ? tooltipOfCard(option.card) : ''});
            });
            if (several) {
                var count = page.chosenIds.length;
                bar.ok = true;
                bar.okOn = request.min <= count && count <= request.max;
                bar.cancel = true;
            }
        } else if (spectating(model)) {
            bar.context = '你已经阵亡，正在观战。';
            bar.skip = true;
        } else {
            bar.context = model.current_name + '\u3000' + model.phase_name + (model.stage.text ? '：' + model.stage.text : '');
        }
        return bar;
    }

    /** What the game shows for the model the page holds (``page`` is a Client, or what one keeps of its state). */
    function read(page) {
        var model = page.model;
        var over = isOver(model), watching = spectating(model);
        var me = mine(model);
        var role = me.role_name && model.identities ? me.role_name : '';
        var stage = model.stage;
        var targets = stage.targets.map(function (target) {
            var seat = model.seats.find(function (item) { return item.id === target; });
            return seat ? seat.hero.name : target;
        });
        var cards = stage.cards.length ? stage.cards.slice(0, 3) : (stage.kind === null ? [] : page.stageCards);
        var line = stageTargets(stage, targets);
        return {
            top: {
                title: page.embedded ? '' : 'PokeShark',
                mode: model.mode_name + '\u3000' + model.difficulty_name,
                turn: over ? '对局结束' : '第 ' + model.turn + ' 回合\u3000' + model.phase_name + '\u3000·\u3000' + model.current_name,
                me: '你：' + me.hero.name + '（' + me.hero.kingdom_name + '）' + (role ? '\u3000' + role : ''),
                auto: me.alive && !over, autoOn: page.auto, resign: !over && !watching,
                armed: page.armed === 'resign' ? '确认认输' : (page.armed === 'leave' ? '确认离开' : ''),
                resignText: page.armed === 'resign' ? '确认认输' : '认输',
                leaveText: page.armed === 'leave' ? '确认离开' : '离开',
                speed: page.speed,
                tips: {auto: TIPS.auto, speed: speedTip(page.speed), resign: TIPS.resign, leave: TIPS.leave}
            },
            seats: model.seats.filter(function (seat) { return !seat.me; }).sort(function (a, b) { return a.order - b.order; })
                .map(function (seat) { return readPlate(seat, model, page); }),
            me: readPlate(me, model, page),
            stage: {
                words: line ? [stage.text || NO_CUE, line] : [stage.text || NO_CUE],
                cards: cards.map(function (card) { return {id: card.id, name: card.name}; }),
                text: stage.text, targets: line, damage: !!stage.damage
            },
            piles: {
                words: ['牌堆 ' + model.table.deck, '弃牌 ' + model.table.discard_count],
                top: model.table.discard_top ? {id: model.table.discard_top.id, name: model.table.discard_top.name} : null,
                tip: '牌堆还剩 ' + model.table.deck + ' 张；弃牌堆 ' + model.table.discard_count + ' 张'
            },
            hand: model.hand.map(function (card) {
                var offered = !!card.option;
                var playing = !!model.request && model.request.kind === PLAY;
                var asking = !!model.request && model.request.kind === PROMPT;
                return {id: card.id, name: card.name,
                        clickable: (playing && card.usable) || (asking && offered),
                        dim: playing && !card.usable, chosen: card.id === page.selected, offered: asking && offered,
                        tip: tooltipOfCard(card)};
            }),
            bar: readBar(model, page, page.status),
            log: page.lines.map(function (line) { return '[' + line.turn + '] ' + line.text; }),
            overlay: over ? {
                title: model.result.title, text: model.result.text,
                facts: '打了 ' + model.result.turns + ' 回合\u3000·\u3000种子 ' + model.seed, status: page.status,
                tips: {again: TIPS.again, back: TIPS.back}
            } : null
        };
    }

    function stageTargets(stage, targets) {
        if (stage.damage) return targets.concat([stage.text]).join('\u3000').trim();
        return targets.length ? '→ ' + targets.join('、') : '';
    }

    /** What the set-up shows before a game (``page`` as for ``read``). */
    function readForm(page) {
        var form = page.form;
        if (!form) return null;
        var mode = page.mode(), difficulty = page.difficulty();
        var heroFound = page.chosen.hero ? form.heroes.findIndex(function (item) { return item.id === page.chosen.hero; }) : -1;
        var roleFound = mode.identities && page.chosen.identity
            ? form.roles.findIndex(function (item) { return item.id === page.chosen.identity; }) : -1;
        var heroIndex = heroFound + 1;                   // the first choice is 随机武将
        var roleIndex = roleFound + 1;
        var hero = heroFound >= 0 ? form.heroes[heroFound] : null;
        var stats = page.stats;
        return {
            title: page.embedded ? '' : 'PokeShark', subtitle: page.themeName,
            modes: form.modes.map(function (item) { return [item.id, item.name, item.id === mode.id]; }),
            note: mode.note,
            difficulties: form.difficulties.map(function (item) { return [item.id, item.name, item.id === difficulty.id]; }),
            heroes: [['', '随机武将']].concat(form.heroes.map(function (item) {
                return [item.id, item.kingdom_name + '\u3000' + item.name + '（' + item.hp + '）'];
            })),
            hero: heroIndex,
            roles: [['', '随机身份']].concat(form.roles.map(function (item) { return [item.id, item.name]; })),
            role: roleIndex, rolesOn: !!mode.identities,
            heroNote: hero ? [hero.kingdom_name + '\u3000' + hero.name + '\u3000' + hero.hp + ' 点体力'].concat(
                hero.skills.map(function (skill) { return '【' + skill.name + '】' + (skill.lord ? '主公技，' : '') + skill.text; }))
                : ['每局从 ' + form.heroes.length + ' 个武将里抽一个。'],
            seedTip: '留空就每局不同', warn: page.warn || page.status, start: '开始对局', lobby: !!page.embedded,
            stats: stats && stats.games ? '已记录 ' + stats.games + ' 局：胜 ' + stats.win + '\u3000负 ' + stats.loss + '\u3000平 '
                + stats.draw + '\u3000未打完 ' + stats.unfinished : ''
        };
    }

    // -- what a click or the clock answers ---------------------------------------------------------------------------

    function memory() {
        var kept = {};
        return {get: function (key) { return key in kept ? kept[key] : null; }, set: function (key, value) { kept[key] = value; }};
    }

    function storage() {
        if (!root.document) return memory();
        try {
            var box = root.localStorage;
            box.setItem('__shark__', '1');
            box.removeItem('__shark__');
            return {get: function (key) { return box.getItem(key); }, set: function (key, value) { box.setItem(key, String(value)); }};
        } catch (error) {
            return memory();                               // a window that keeps nothing, or a page not allowed to
        }
    }

    function Client(send, options) {
        options = options || {};
        this.send = send;
        this.embedded = !!options.embedded;
        this.leaveTo = options.leave || null;
        this.changed = options.changed || null;
        this.clock = options.clock || {set: function (fn, ms) { return setTimeout(fn, ms); }, clear: function (id) { clearTimeout(id); }};
        this.store = options.store || storage();
        this.timers = {};
        this.screen = 'setup';
        this.form = null;
        this.stats = null;
        this.themeName = '';
        this.model = null;
        this.selected = null;                   // the card of the hand chosen in the play phase
        this.chosenIds = [];                    // the options that are down in a prompt that takes several
        this.armed = '';                        // the button that waits for its second click: resign or leave
        this.note = '';                         // why a step was refused
        this.warn = '';                         // why a game could not be started
        this.status = '';                       // what the server says of itself, or that it is gone
        this.stageCards = [];                   // the cards of the action shown before this one
        this.bubbles = {};                      // how much vigour a seat lost, for a moment, by seat
        this.lines = [];                        // the log as it is shown
        this.lastSetup = null;
        this.answered = -1;                     // the request answered last, until the next model comes
        this.game = 0;                          // counts the games begun: the log is a new one each time
        this.seed = '';                         // what stands in the field of the seed (the page's, not the game's)
        this.auto = false;
        this.gone = false;                      // the server is no longer there
        var page = this;
        this.speed = this.read('speed', 1);
        this.speed = SPEEDS.indexOf(Number(this.speed)) >= 0 ? Number(this.speed) : 1;
        this.chosen = {};
        ['mode', 'difficulty', 'hero', 'identity'].forEach(function (key) {
            var kept = page.read(key, '');
            page.chosen[key] = kept === null || kept === undefined ? '' : String(kept);
        });
    }

    Client.prototype.touch = function () {
        if (this.changed) this.changed();
    };

    Client.prototype.read = function (key, fallback) {
        var value = null;
        try {
            value = this.store.get('pokeshark.settings.' + key);
        } catch (error) {
            return fallback;
        }
        return value === null || value === undefined || value === '' ? fallback : value;
    };

    Client.prototype.keep = function (key, value) {
        try {
            if (String(this.read(key, '')) !== String(value)) this.store.set('pokeshark.settings.' + key, value);
        } catch (error) {
            // the game goes on without the memory
        }
    };

    Client.prototype.stop = function (name) {
        if (this.timers[name] !== null && this.timers[name] !== undefined) {
            this.clock.clear(this.timers[name]);
            this.timers[name] = null;
        }
    };

    Client.prototype.stopTimers = function () {
        var page = this;
        ['wait', 'arm', 'note', 'bubble'].forEach(function (name) { page.stop(name); });
    };

    Client.prototype.after = function (name, ms, fn) {
        var page = this;
        this.stop(name);
        this.timers[name] = this.clock.set(function () { page.timers[name] = null; fn(); }, ms);
    };

    /** One message of the server, as JSON decoded it. */
    Client.prototype.take = function (message) {
        if (!message || typeof message !== 'object') return;
        if (message.v !== VERSION) {
            this.say(OTHER_VERSION);
            return;
        }
        if (message.kind === 'form') this.gotForm(message);
        else if (message.kind === 'table') this.gotTable(message.view);
        else if (message.kind === 'refused') this.gotRefused(message);
        else if (message.kind === 'status') this.say(message.text || '');
    };

    Client.prototype.say = function (text) {
        this.status = text;
        this.touch();
    };

    Client.prototype.gotForm = function (message) {
        this.form = message.form;
        this.stats = message.stats || null;
        this.themeName = message.name || '';
        this.screen = 'setup';
        this.model = null;
        this.selected = null;
        this.chosenIds = [];
        this.armed = '';
        this.note = '';
        this.auto = false;
        this.stopTimers();
        this.touch();
    };

    Client.prototype.gotTable = function (view) {
        if (!view || view.view !== VERSION) {
            this.say(OTHER_VERSION);
            return;
        }
        var playing = !!view.request && view.request.kind === PLAY;
        this.answered = -1;
        this.model = view;
        this.screen = 'game';
        this.warn = '';
        if (!playing) this.selected = null;
        this.chosenIds = [];
        this.note = '';
        this.stop('note');
        if (view.stage.cards.length) this.stageCards = view.stage.cards.slice(0, 3);
        else if (view.stage.kind === null) this.stageCards = [];
        this.bubbles = {};
        if (view.stage.damage) {
            var bubbles = this.bubbles;
            view.stage.targets.forEach(function (seat) { bubbles[seat] = view.stage.text; });
        }
        this.stop('bubble');
        if (view.stage.damage) this.after('bubble', BUBBLE_FOR, this.bubblesGone.bind(this));
        var lines = this.lines;
        view.log.forEach(function (line) { lines.push({turn: line.turn, text: line.text, private: !!line.private}); });
        if (lines.length > KEEP_LOG) this.lines = lines.slice(lines.length - KEEP_LOG);
        if (isOver(view) || spectating(view)) this.disarm();
        this.arm();
        this.touch();
    };

    Client.prototype.bubblesGone = function () {
        this.bubbles = {};
        this.touch();
    };

    Client.prototype.gotRefused = function (message) {
        if (message.reason === 'setup' && this.screen === 'setup') {
            this.warn = '这样开不了一局：' + message.detail;
        } else {
            if (message.request === this.answered) this.answered = -1;     // the request is still waited for
            this.note = '这一步不行：' + (message.detail || message.reason);
            this.after('note', NOTE_FOR, this.noteGone.bind(this));
        }
        this.touch();
    };

    Client.prototype.noteGone = function () {
        this.note = '';
        this.touch();
    };

    /** The page has no server any more: nothing is answered by itself. */
    Client.prototype.lost = function () {
        this.stopTimers();
        this.armed = '';
        this.gone = true;
        this.say(WENT_AWAY);
    };

    // the clock

    Client.prototype.arm = function () {
        this.stop('wait');
        var model = this.model, request = requestOf(model);
        if (this.gone || !request || request.id === this.answered) return;   // nothing is waited for of a request answered
        var wait;
        if (isPause(model)) wait = Math.floor((request.ms || 0) / this.speed);
        else if (spectating(model)) wait = Math.floor(SPECTATE_MS / this.speed);
        else if (waitsForPerson(model) && this.auto) wait = Math.floor(AUTO_MS / this.speed);
        else return;
        this.after('wait', Math.max(0, wait), this.timeIsUp.bind(this));
    };

    Client.prototype.timeIsUp = function () {
        var model = this.model, request = requestOf(model);
        if (!request) return;
        if (request.kind === PRESENT) this.answer({type: 'presented'});
        else if (request.kind === SPECTATE) this.answer({type: 'next'});
        else if (waitsForPerson(model) && this.auto) this.answer({type: 'auto'});
        else this.arm();
    };

    /** Give the server an answer to the request the page shows; False when that one was answered already. */
    Client.prototype.answer = function (payload) {
        var request = requestOf(this.model);
        if (this.gone || !request || request.id === this.answered) return false;
        this.answered = request.id;
        this.send({v: VERSION, kind: 'answer', request: request.id, answer: payload});
        return true;
    };

    Client.prototype.disarm = function () {
        if (!this.armed) return;
        this.stop('arm');
        this.armed = '';
        this.touch();
    };

    // the set-up

    Client.prototype.choose = function (key, id) {
        this.chosen[key] = id;
        this.touch();
    };

    /** ``chosen``: mode, difficulty, hero (empty: drawn), identity (empty: drawn) and seed (a whole number, or
     *  null when left empty -- and 0 is as good as empty, as on the desktop). */
    Client.prototype.start = function (chosen) {
        if (this.gone || !this.form) return;            // nothing to choose from: no game
        this.game += 1;
        this.screen = 'setup';                   // the table comes with the first model of the game
        this.model = null;
        var setup = {mode: chosen.mode, difficulty: chosen.difficulty, hero: chosen.hero || null,
                     identity: chosen.identity || null, seed: chosen.seed ? chosen.seed : null};
        this.warn = '';
        this.status = '';
        this.lastSetup = {mode: setup.mode, difficulty: setup.difficulty, hero: setup.hero, identity: setup.identity, seed: null};
        var page = this;
        ['mode', 'difficulty', 'hero', 'identity'].forEach(function (key) { page.keep(key, chosen[key] || ''); });
        this.selected = null;
        this.chosenIds = [];
        this.lines = [];
        this.stageCards = [];
        this.bubbles = {};
        this.answered = -1;
        this.note = '';
        this.stopTimers();
        this.send({v: VERSION, kind: 'open', mode: setup.mode, difficulty: setup.difficulty, hero: setup.hero,
                   identity: setup.identity, seed: setup.seed});
        this.touch();
    };

    /** The mode that is chosen, or the first when what was kept is one the form no longer has. */
    Client.prototype.mode = function () {
        var chosen = this.chosen.mode, modes = this.form ? this.form.modes : [];
        return modes.find(function (item) { return item.id === chosen; }) || modes[0];
    };

    Client.prototype.difficulty = function () {
        var chosen = this.chosen.difficulty, items = this.form ? this.form.difficulties : [];
        return items.find(function (item) { return item.id === chosen; }) || items[0];
    };

    Client.prototype.again = function () {
        if (this.lastSetup) this.start(this.lastSetup);
    };

    /** The button 返回大厅 of the set-up: back to where the page was opened from. */
    Client.prototype.toLobby = function () {
        if (this.leaveTo) this.leaveTo();
    };

    // what is clicked on the table

    Client.prototype.clickCard = function (cardId) {
        var model = this.model;
        if (!model || !waitsForPerson(model)) return;
        if (model.request.kind === PLAY) {
            this.selected = this.selected === cardId ? null : cardId;
            this.stop('note');
            this.note = '';
            this.touch();
            return;
        }
        var card = model.hand.find(function (item) { return item.id === cardId; });
        if (card && card.option) this.pick(card.option);
    };

    Client.prototype.clickOption = function (optionId) {
        var model = this.model;
        if (!model || !waitsForPerson(model)) return;
        if (model.request.kind === PLAY) this.answer({type: 'action', id: optionId});
        else this.pick(optionId);
    };

    /** A prompt: one of its options.  One that takes several keeps the options that are down until 确定. */
    Client.prototype.pick = function (optionId) {
        var request = this.model.request;
        if (request.max > 1) {
            if (!request.options.some(function (option) { return option.id === optionId; })) return;
            var at = this.chosenIds.indexOf(optionId);
            if (at >= 0) this.chosenIds.splice(at, 1);
            else this.chosenIds.push(optionId);
            this.touch();
        } else {
            this.answer({type: 'choice', ids: [optionId]});
        }
    };

    Client.prototype.ok = function () {
        var model = this.model;
        if (this.chosenIds.length && model && model.request && model.request.kind === PROMPT) {
            this.answer({type: 'choice', ids: this.chosenIds.slice()});
        }
    };

    Client.prototype.cancel = function () {
        if (!this.model) return;
        this.selected = null;
        this.chosenIds = [];
        this.stop('note');
        this.note = '';
        this.touch();
    };

    Client.prototype.end = function () {
        var request = requestOf(this.model);
        if (request && request.kind === PLAY) this.answer({type: 'end'});
    };

    Client.prototype.skip = function () {
        if (this.model && spectating(this.model)) this.answer({type: 'skip'});
    };

    /** 认输 and 离开 are asked for twice: the first click arms the button for a moment, the second does it. */
    Client.prototype.twoStep = function (which) {
        if (this.screen !== 'game') return;                  // the buttons are on the table only
        if (which === 'resign' && !readResign(this)) return;
        if (this.armed === which) {
            this.disarm();
            if (which === 'resign') {
                if (this.model && this.model.result === null) this.answer({type: 'resign'});
            } else {
                this.leaveGame();
            }
            return;
        }
        this.disarm();
        this.armed = which;
        this.after('arm', ARM_FOR, this.disarm.bind(this));
        this.touch();
    };

    /** Leave the game that is on (one that had ended was kept when it ended): the server drops it and tells the
     * set-up again. */
    Client.prototype.leaveGame = function () {
        if (!this.gone) this.send({v: VERSION, kind: 'leave'});
    };

    function readResign(page) {
        var model = page.model;
        return !!model && model.result === null && !spectating(model);
    }

    Client.prototype.setSpeed = function (speed) {
        speed = SPEEDS.indexOf(speed) >= 0 ? speed : 1;
        this.speed = speed;
        this.keep('speed', speed);
        if (this.model) this.arm();
        this.touch();
    };

    Client.prototype.setAuto = function (on) {
        this.auto = !!on;
        if (this.model) this.arm();
        this.touch();
    };

    root.PokeShark = {
        version: VERSION, read: read, readForm: readForm, Client: Client,
        waitsForPerson: waitsForPerson, tooltipOfCard: tooltipOfCard, cardWords: cardWords
    };

    // -- drawing a reading into an element ---------------------------------------------------------------------------

    var SVG = 'http://www.w3.org/2000/svg';
    var ICON = [39, 55];
    /** The sign of a suit in a 12 by 12 box; an unknown suit is a small ring. */
    var SUITS = {
        hearts: [['path', {d: 'M6 11.2C-2.6 5.2 0.5 0 6 3.5 11.5 0 14.6 5.2 6 11.2Z'}]],
        spades: [['path', {d: 'M6 0.3C11.2 5.4 13.2 8.7 9.3 8.7L6.9 8.2 7.9 11.7 4.1 11.7 5.1 8.2 2.7 8.7C-1.2 8.7 0.8 5.4 6 0.3Z'}]],
        diamonds: [['path', {d: 'M6 0.4 10.9 6 6 11.6 1.1 6Z'}]],
        clubs: [['circle', {cx: 6, cy: 3.1, r: 2.9}], ['circle', {cx: 3, cy: 7.5, r: 2.9}], ['circle', {cx: 9, cy: 7.5, r: 2.9}],
                ['path', {d: 'M4.6 8 7.4 8 8.5 11.7 3.5 11.7Z'}]],
        none: [['circle', {cx: 6, cy: 6, r: 3.4, fill: 'none', stroke: 'currentColor', 'stroke-width': 1.2}]]
    };

    function el(tag, className, text) {
        var node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined && text !== null) node.textContent = text;
        return node;
    }

    function button(className, act, text) {
        var node = el('button', 'sk-btn' + (className ? ' ' + className : ''), text);
        node.type = 'button';
        node.dataset.act = act;
        return node;
    }

    function suitNode(suit, side, colour) {
        var svg = document.createElementNS(SVG, 'svg');
        svg.setAttribute('viewBox', '-0.2 -0.2 12.4 12.4');
        svg.setAttribute('width', side);
        svg.setAttribute('height', side);
        svg.setAttribute('class', 'sk-suit');
        svg.setAttribute('focusable', 'false');
        (SUITS[suit] || SUITS.none).forEach(function (shape) {
            var node = document.createElementNS(SVG, shape[0]);
            Object.keys(shape[1]).forEach(function (key) { node.setAttribute(key, shape[1][key]); });
            if (suit in SUITS) node.style.fill = colour;
            svg.appendChild(node);
        });
        return svg;
    }

    /** One card, or an empty slot (``card`` null) with the word ``slot`` in it. */
    function cardNode(card, size, state) {
        state = state || {};
        var width = (size === 'icon' ? ICON : CARD_SIZES[size])[0];
        var height = (size === 'icon' ? ICON : CARD_SIZES[size])[1];
        var unit = height / 110;
        var node = document.createElement(state.clickable ? 'button' : 'div');
        node.className = 'sk-card sk-card--' + size + (state.dim ? ' is-dim' : '') + (state.chosen ? ' is-chosen' : '')
            + (state.offered ? ' is-offered' : '') + (state.clickable ? ' is-clickable' : '');
        node.style.setProperty('--u', unit);
        node.style.width = width + 'px';
        node.style.height = height + 'px';
        if (state.clickable) {
            node.type = 'button';
            node.dataset.act = 'card';
            node.dataset.id = card.id;
        }
        var face = el('div', 'sk-card-face');
        node.appendChild(face);
        if (!card) {
            node.classList.add('is-slot');
            if (state.slot) face.appendChild(el('span', 'sk-card-slot', state.slot));
            return node;
        }
        node.title = tooltipOfCard(card);
        node.setAttribute('aria-label', tooltipOfCard(card).split('\n')[0]);
        var frame = el('div', 'sk-card-frame');          // the frame inside the face, in the colour of the card
        frame.style.setProperty('--frame', card.colour || '#9a9a9a');
        face.appendChild(frame);
        var corner = el('div', 'sk-card-corner');
        var rank = el('span', 'sk-card-rank', rankOf(card));
        rank.style.fontSize = Math.max(6, Math.round(17 * unit)) + 'px';
        corner.appendChild(rank);
        corner.appendChild(suitNode(card.suit, 12.5 * unit, card.red ? 'var(--sk-red-suit)' : 'var(--sk-black-suit)'));
        face.appendChild(corner);
        var name = el('div', 'sk-card-name', card.name || '');
        name.style.fontSize = Math.max(6, Math.floor(Math.min(16 * unit, (width - 9 * unit) / Math.max((card.name || '').length, 1)))) + 'px';
        face.appendChild(name);
        if (card.tag && unit >= 0.8) {
            var tag = el('div', 'sk-card-tag', card.tag);
            tag.style.fontSize = Math.max(6, Math.round(9.5 * unit)) + 'px';
            face.appendChild(tag);
        }
        return node;
    }

    function plateNode(plate) {
        var node = el('div', 'sk-plate' + (plate.dead ? ' is-dead' : '') + (plate.current ? ' is-current' : ''));
        node.title = plate.tip.join('\n');
        node.style.setProperty('--kingdom', plate.colour);
        node.style.setProperty('--role', plate.roleColour);
        var head = el('div', 'sk-plate-head');
        head.appendChild(el('span', 'sk-plate-name', plate.name));
        head.appendChild(el('span', 'sk-plate-kingdom', plate.kingdom));
        if (plate.you) head.appendChild(el('span', 'sk-plate-you', '你'));
        if (plate.role) {
            head.appendChild(el('span', 'sk-plate-role' + (plate.roleKind === 'unknown' ? ' is-unknown' : ''), plate.role));
        }
        var body = el('div', 'sk-plate-body');
        var hp = el('span', 'sk-hp');
        for (var index = 0; index < plate.maxHp; index += 1) {
            hp.appendChild(el('i', 'sk-dot' + (index < Math.max(plate.hp, 0) ? ' is-on' : '')));
        }
        body.appendChild(hp);
        body.appendChild(el('span', 'sk-hand-icon'));
        body.appendChild(el('span', 'sk-plate-hand', String(plate.hand)));
        if (plate.right) {
            var danger = plate.right === '阵亡' || !!plate.bubble;
            body.appendChild(el('span', 'sk-plate-right' + (danger ? ' is-danger' : '') + (plate.bubble ? ' is-bubble' : ''), plate.right));
        }
        node.appendChild(head);
        node.appendChild(body);
        if (plate.chips.length) {
            var chips = el('div', 'sk-chips');
            plate.chips.forEach(function (chip) {
                var shown = el('span', 'sk-chip' + (chip.judge ? ' is-judge' : ''), chip.name);
                shown.title = chip.tip;
                chips.appendChild(shown);
            });
            node.appendChild(chips);
        }
        return node;
    }

    function findCard(client, cardId) {
        var cards = client.model ? client.model.stage.cards.concat(client.stageCards) : [];
        for (var index = 0; index < cards.length; index += 1) {
            if (cards[index].id === cardId) return cards[index];
        }
        return null;
    }

    function Page(element, client) {
        this.element = element;
        this.client = client;
        this.drawn = {};
        this.nodes = {};
        this.lines = 0;
        this.build();
        if (root.ResizeObserver) {
            this.watching = new ResizeObserver(this.layoutHand.bind(this));
            this.watching.observe(this.nodes.hand);
        }
    }

    Page.prototype.build = function () {
        var nodes = this.nodes, element = this.element;
        element.classList.add('sk');
        // the set-up
        nodes.setup = el('section', 'sk-setup');
        element.appendChild(nodes.setup);
        // the table
        nodes.game = el('section', 'sk-game');
        element.appendChild(nodes.game);
        nodes.top = el('header', 'sk-top');
        nodes.game.appendChild(nodes.top);
        nodes.title = el('span', 'sk-title', 'PokeShark');
        nodes.top.appendChild(nodes.title);
        nodes.mode = el('span', 'sk-top-mode');
        nodes.top.appendChild(nodes.mode);
        nodes.turn = el('span', 'sk-top-turn');
        nodes.top.appendChild(nodes.turn);
        nodes.me = el('span', 'sk-top-me');
        nodes.top.appendChild(nodes.me);
        nodes.top.appendChild(el('span', 'sk-top-space'));
        nodes.auto = button('sk-toggle', 'auto', '托管');
        nodes.auto.title = TIPS.auto;
        nodes.auto.setAttribute('aria-pressed', 'false');
        nodes.top.appendChild(nodes.auto);
        nodes.speeds = SPEEDS.map(function (speed) {
            var node = button('sk-speed', 'speed', speed + '×');
            node.dataset.id = speed;
            node.setAttribute('aria-pressed', 'false');
            nodes.top.appendChild(node);
            return node;
        });
        nodes.resign = button('sk-danger', 'resign', '认输');
        nodes.resign.title = TIPS.resign;
        nodes.top.appendChild(nodes.resign);
        nodes.leave = button('', 'leave', '离开');
        nodes.leave.title = TIPS.leave;
        nodes.top.appendChild(nodes.leave);

        nodes.body = el('div', 'sk-body');
        nodes.game.appendChild(nodes.body);
        nodes.centre = el('div', 'sk-centre');
        nodes.body.appendChild(nodes.centre);
        nodes.table = el('div', 'sk-table');
        nodes.centre.appendChild(nodes.table);
        nodes.seats = el('div', 'sk-seats');
        nodes.table.appendChild(nodes.seats);
        nodes.stage = el('div', 'sk-stage');
        nodes.table.appendChild(nodes.stage);
        nodes.piles = el('div', 'sk-piles');
        nodes.table.appendChild(nodes.piles);
        nodes.strip = el('div', 'sk-strip');
        nodes.centre.appendChild(nodes.strip);
        nodes.mine = el('div', 'sk-mine');
        nodes.strip.appendChild(nodes.mine);
        nodes.hand = el('div', 'sk-hand');
        nodes.strip.appendChild(nodes.hand);
        nodes.log = el('aside', 'sk-log');
        nodes.body.appendChild(nodes.log);
        nodes.log.appendChild(el('div', 'sk-hint', '战报'));
        nodes.logView = el('div', 'sk-log-view');
        nodes.log.appendChild(nodes.logView);

        nodes.bar = el('div', 'sk-bar');
        nodes.game.appendChild(nodes.bar);
        nodes.barLeft = el('div', 'sk-bar-left');
        nodes.bar.appendChild(nodes.barLeft);
        nodes.barRight = el('div', 'sk-bar-right');
        nodes.bar.appendChild(nodes.barRight);

        // the end of a game, over all of it
        nodes.overlay = el('div', 'sk-overlay');
        nodes.overlay.hidden = true;
        element.appendChild(nodes.overlay);
        nodes.overlayTitle = el('div', 'sk-overlay-title');
        nodes.overlay.appendChild(nodes.overlayTitle);
        nodes.overlayText = el('p', 'sk-overlay-text');
        nodes.overlay.appendChild(nodes.overlayText);
        nodes.overlayFacts = el('p', 'sk-overlay-facts');
        nodes.overlay.appendChild(nodes.overlayFacts);
        nodes.overlayStatus = el('p', 'sk-note sk-overlay-status');
        nodes.overlay.appendChild(nodes.overlayStatus);
        var actions = el('div', 'sk-actions');
        nodes.again = button('sk-primary', 'again', '再来一局');
        nodes.again.title = TIPS.again;
        actions.appendChild(nodes.again);
        nodes.back = button('', 'back', '返回开局');
        nodes.back.title = TIPS.back;
        actions.appendChild(nodes.back);
        nodes.overlay.appendChild(actions);

        var page = this;
        element.addEventListener('click', function (event) {
            var target = event.target.closest('[data-act]');
            if (!target || !element.contains(target)) return;
            page.clicked(target.dataset.act, target);
        });
        element.addEventListener('change', function (event) {
            var field = event.target.dataset.field;
            if (field === 'hero' || field === 'identity') page.client.choose(field, event.target.value);
        });
    };

    Page.prototype.clicked = function (act, target) {
        var client = this.client;
        if (act === 'card') client.clickCard(target.dataset.id);
        else if (act === 'option') client.clickOption(target.dataset.id);
        else if (act === 'ok') client.ok();
        else if (act === 'cancel') client.cancel();
        else if (act === 'end') client.end();
        else if (act === 'skip') client.skip();
        else if (act === 'resign') client.twoStep('resign');
        else if (act === 'leave') client.twoStep('leave');
        else if (act === 'auto') client.setAuto(!client.auto);
        else if (act === 'speed') client.setSpeed(Number(target.dataset.id));
        else if (act === 'mode' || act === 'difficulty') client.choose(act, target.dataset.id);
        else if (act === 'start') this.start();
        else if (act === 'lobby') client.toLobby();
        else if (act === 'again') client.again();
        else if (act === 'back') client.leaveGame();
    };

    /** 开始对局: what the widgets of the set-up say, as the desktop's ``SetupPanel.setup()`` gives it. */
    Page.prototype.start = function () {
        var client = this.client, mode = client.mode();
        var seed = this.nodes.seed.value.trim();
        client.start({mode: mode.id, difficulty: client.difficulty().id, hero: client.chosen.hero,
                      identity: mode.identities ? client.chosen.identity : '',
                      seed: /^\d+$/.test(seed) ? Number(seed) : null});
    };

    Page.prototype.draw = function () {
        var client = this.client;
        this.nodes.setup.hidden = client.screen !== 'setup';
        this.nodes.game.hidden = client.screen !== 'game';
        // the end of a game stands over the table only: back at the set-up (返回开局 after the end) it goes with
        // the table, or it would stay over the set-up and take what is pressed there
        this.nodes.overlay.hidden = client.screen !== 'game';
        if (client.screen === 'setup') this.drawSetup();
        else if (client.model) this.drawGame();
    };

    // the set-up

    Page.prototype.drawSetup = function () {
        var reading = readForm(this.client), nodes = this.nodes;
        var key = reading ? JSON.stringify([reading.title, reading.subtitle, reading.modes, reading.difficulties, reading.heroes, reading.roles]) : '';
        if (this.drawn.form !== key) {
            this.drawn.form = key;
            nodes.setup.replaceChildren();
            if (!reading) {
                nodes.setup.appendChild(el('p', 'sk-waiting', '正在连接…'));
                return;
            }
            this.buildSetup(reading);
        }
        if (!reading) return;
        nodes.setupWarn.textContent = reading.warn || '';
        nodes.setupWarn.hidden = !reading.warn;
        nodes.setupNote.textContent = reading.note;
        nodes.setupStats.textContent = reading.stats;
        nodes.setupRoles.disabled = !reading.rolesOn;
        nodes.setupHeroes.value = reading.heroes[reading.hero][0];
        nodes.setupRoles.value = reading.roles[reading.role][0];
        var heroNote = nodes.setupHero;
        heroNote.replaceChildren();
        reading.heroNote.forEach(function (line) {
            var paragraph = el('p', 'sk-hero-line');
            var end = line.charAt(0) === '【' ? line.indexOf('】') + 1 : 0;
            if (end > 0) {
                paragraph.appendChild(el('b', '', line.slice(0, end)));
                paragraph.appendChild(document.createTextNode(line.slice(end)));
            } else {
                paragraph.textContent = line;
            }
            heroNote.appendChild(paragraph);
        });
        reading.modes.forEach(function (item, index) { this.setOn(nodes.setupModes[index], item[2]); }, this);
        reading.difficulties.forEach(function (item, index) { this.setOn(nodes.setupDifficulties[index], item[2]); }, this);
    };

    Page.prototype.setOn = function (node, on) {
        node.classList.toggle('is-on', !!on);
        node.setAttribute('aria-pressed', on ? 'true' : 'false');
    };

    Page.prototype.buildSetup = function (reading) {
        var nodes = this.nodes, panel = el('div', 'sk-panel'), page = this.client;
        nodes.setup.appendChild(panel);
        nodes.setupTitle = el('div', 'sk-title', reading.title);
        nodes.setupTitle.hidden = !!this.client.embedded;
        panel.appendChild(nodes.setupTitle);
        if (reading.subtitle) panel.appendChild(el('div', 'sk-subtitle', reading.subtitle));
        var row = function (label) {
            var line = el('div', 'sk-row');
            line.appendChild(el('span', 'sk-label', label));
            var holder = el('div', 'sk-row-body');
            line.appendChild(holder);
            panel.appendChild(line);
            return holder;
        };
        var choices = function (holder, items, act, list) {
            items.forEach(function (item) {
                var node = button('sk-choice', act, item[1]);
                node.dataset.id = item[0];
                holder.appendChild(node);
                list.push(node);
            });
        };
        nodes.setupModes = [];
        choices(row('模式'), reading.modes, 'mode', nodes.setupModes);
        nodes.setupNote = el('p', 'sk-hint sk-setup-note');
        panel.appendChild(nodes.setupNote);
        nodes.setupDifficulties = [];
        choices(row('难度'), reading.difficulties, 'difficulty', nodes.setupDifficulties);
        var heroes = row('武将');
        nodes.setupHeroes = el('select', 'sk-select');
        nodes.setupHeroes.dataset.field = 'hero';
        reading.heroes.forEach(function (item) {
            var option = el('option', '', item[1]);
            option.value = item[0];
            nodes.setupHeroes.appendChild(option);
        });
        heroes.appendChild(nodes.setupHeroes);
        nodes.setupHero = el('div', 'sk-hint sk-setup-hero');
        panel.appendChild(nodes.setupHero);
        var roles = row('身份');
        nodes.setupRoles = el('select', 'sk-select');
        nodes.setupRoles.dataset.field = 'identity';
        reading.roles.forEach(function (item) {
            var option = el('option', '', item[1]);
            option.value = item[0];
            nodes.setupRoles.appendChild(option);
        });
        roles.appendChild(nodes.setupRoles);
        var seed = row('种子');
        nodes.seed = el('input', 'sk-input');
        nodes.seed.type = 'text';
        nodes.seed.inputMode = 'numeric';
        nodes.seed.autocomplete = 'off';
        nodes.seed.placeholder = reading.seedTip;
        nodes.seed.maxLength = 9;
        nodes.seed.setAttribute('aria-label', '种子');
        seed.appendChild(nodes.seed);
        nodes.seed.addEventListener('input', function () { page.seed = nodes.seed.value; });
        nodes.setupWarn = el('p', 'sk-note sk-setup-warn');
        panel.appendChild(nodes.setupWarn);
        var actions = el('div', 'sk-actions');
        if (reading.lobby) {
            var lobby = button('', 'lobby', '返回大厅');
            actions.appendChild(lobby);
        }
        actions.appendChild(el('span', 'sk-actions-space'));
        var start = button('sk-primary', 'start', reading.start);
        actions.appendChild(start);
        panel.appendChild(actions);
        nodes.setupStats = el('p', 'sk-hint');
        panel.appendChild(nodes.setupStats);
        if (this.client.seed) nodes.seed.value = this.client.seed;
    };

    // the table

    Page.prototype.drawGame = function () {
        var reading = read(this.client), nodes = this.nodes, client = this.client;
        // the line above the table
        nodes.title.hidden = !!client.embedded;
        nodes.mode.textContent = reading.top.mode;
        nodes.turn.textContent = reading.top.turn;
        nodes.me.textContent = reading.top.me;
        nodes.auto.disabled = !reading.top.auto;
        nodes.auto.classList.toggle('is-on', reading.top.autoOn);
        nodes.auto.setAttribute('aria-pressed', reading.top.autoOn ? 'true' : 'false');
        nodes.speeds.forEach(function (node) {
            var on = Number(node.dataset.id) === reading.top.speed;
            node.classList.toggle('is-on', on);
            node.title = reading.top.tips.speed;
            node.setAttribute('aria-pressed', on ? 'true' : 'false');
        });
        nodes.resign.disabled = !reading.top.resign;
        nodes.resign.textContent = reading.top.resignText;
        nodes.resign.classList.toggle('is-armed', client.armed === 'resign');
        nodes.leave.textContent = reading.top.leaveText;
        nodes.leave.classList.toggle('is-armed', client.armed === 'leave');
        // the rest: a part is drawn again when what it shows changed
        var page = this;
        this.region('seats', reading.seats, function (holder, seats) {
            page.nodes.table.dataset.count = seats.length;
            seats.forEach(function (seat) { holder.appendChild(plateNode(seat)); });
        });
        this.region('mine', reading.me, function (holder, me) { holder.appendChild(plateNode(me)); });
        this.drawnStageSize = this.stageSize();
        this.region('stage', [reading.stage, this.drawnStageSize], function (holder, shown) {
            var stage = shown[0];
            holder.className = 'sk-stage' + (stage.damage ? ' is-damage' : '');
            holder.appendChild(el('p', 'sk-stage-text', stage.words[0]));
            if (stage.cards.length) {
                var cards = el('div', 'sk-stage-cards');
                stage.cards.forEach(function (item) {
                    var card = findCard(client, item.id);
                    if (card) cards.appendChild(cardNode(card, shown[1]));
                });
                holder.appendChild(cards);
            }
            if (stage.targets) holder.appendChild(el('p', 'sk-stage-targets', stage.targets));
        });
        this.region('piles', reading.piles, function (holder, piles) {
            holder.title = piles.tip;
            var deck = el('div', 'sk-pile');
            deck.appendChild(el('div', 'sk-deck'));
            deck.appendChild(el('span', 'sk-pile-count', piles.words[0]));
            holder.appendChild(deck);
            var discard = el('div', 'sk-pile');
            var card = client.model.table.discard_top;
            discard.appendChild(card ? cardNode(card, 'mini') : cardNode(null, 'mini'));
            discard.appendChild(el('span', 'sk-pile-count', piles.words[1]));
            holder.appendChild(discard);
        });
        this.region('hand', reading.hand, function (holder, hand) {
            hand.forEach(function (shown) {
                var card = client.model.hand.find(function (item) { return item.id === shown.id; });
                if (card) holder.appendChild(cardNode(card, 'hand', shown));
            });
            holder.dataset.count = hand.length;
        });
        this.layoutHand();
        this.region('bar', reading.bar, function (holder, bar) {
            var left = el('div', 'sk-bar-left'), right = el('div', 'sk-bar-right');
            left.appendChild(el('p', 'sk-context', bar.context));
            if (bar.options.length) {
                var flow = el('div', 'sk-flow');
                bar.options.forEach(function (option) {
                    var look = option.look === 'Skill' ? 'sk-skill' : (option.look === 'Pass' ? 'sk-pass' : 'sk-option');
                    var node = button(look, 'option', '');
                    node.dataset.id = option.id;
                    node.title = option.tip;
                    if (option.card) {
                        var found = client.model.request.options.find(function (item) { return item.id === option.id; });
                        if (found) node.appendChild(cardNode(found.card, 'icon'));
                    }
                    node.appendChild(el('span', 'sk-option-text', option.text));
                    node.classList.toggle('is-checkable', bar.ok);
                    node.classList.toggle('is-checked', option.checked);
                    node.setAttribute('aria-pressed', option.checked ? 'true' : 'false');
                    flow.appendChild(node);
                });
                left.appendChild(flow);
            }
            if (bar.note) left.appendChild(el('p', 'sk-note', bar.note));
            holder.appendChild(left);
            var pair = el('div', 'sk-pair');
            if (bar.ok) {
                var ok = button('', 'ok', '确定');
                ok.disabled = !bar.okOn;
                pair.appendChild(ok);
            }
            if (bar.cancel) pair.appendChild(button('', 'cancel', '取消'));
            if (pair.children.length) right.appendChild(pair);
            if (bar.end) right.appendChild(button('', 'end', '结束回合'));
            if (bar.skip) right.appendChild(button('', 'skip', '直接看结局'));
            holder.appendChild(right);
        });
        // the log: what is new is put under what is there
        var view = nodes.logView;
        if (this.game !== client.game) {                 // another game: the log is a new one
            view.replaceChildren();
            this.lines = 0;
            this.game = client.game;
        }
        for (; this.lines < client.lines.length; this.lines += 1) {
            var line = client.lines[this.lines];
            var shownLine = el('div', 'sk-log-line' + (line.private ? ' is-private' : ''));
            shownLine.appendChild(el('span', 'sk-log-turn', '[' + line.turn + ']'));
            shownLine.appendChild(document.createTextNode(' ' + line.text));
            view.appendChild(shownLine);
        }
        view.scrollTop = view.scrollHeight;
        // the end of the game
        var overlay = reading.overlay, wasHidden = nodes.overlay.hidden;
        nodes.overlay.hidden = !overlay;
        if (overlay) {
            if (wasHidden && nodes.overlay.scrollIntoView && nodes.overlay.getBoundingClientRect().height > root.innerHeight) {
                nodes.overlay.scrollIntoView({block: 'center'});     // a phone: the page is longer than its window
            }
            nodes.overlayTitle.textContent = overlay.title;
            nodes.overlayText.textContent = overlay.text;
            nodes.overlayFacts.textContent = overlay.facts;
            nodes.overlayStatus.textContent = overlay.status;
            nodes.overlayStatus.hidden = !overlay.status;
        }
    };

    /** Draw ``value`` into the part called ``name`` when it differs from what was drawn there last. */
    Page.prototype.region = function (name, value, draw) {
        var key = JSON.stringify(value), holder = this.nodes[name];
        if (this.drawn[name] === key) return;
        this.drawn[name] = key;
        holder.replaceChildren();
        draw(holder, value);
    };

    /** The cards of the hand side by side, closer when there is no room (as the desktop lays them). */
    /** The size of a card on the stage by the room there is (a phone's stage is narrow). */
    Page.prototype.stageSize = function () {
        var width = this.nodes.stage.clientWidth;
        return width && width < 420 ? 'mid' : 'stage';
    };

    Page.prototype.layoutHand = function () {
        if (this.client.model && this.stageSize() !== this.drawnStageSize) {
            this.drawGame();                              // the stage was made narrower or wider: its cards follow
            return;
        }
        var holder = this.nodes.hand, cards = holder.children, count = cards.length;
        if (!count) return;
        var width = Math.max(holder.clientWidth, 200), cardWidth = CARD_SIZES.hand[0];
        var step = count <= 1 ? 70 : Math.min(70, Math.max(25, (width - 16 - cardWidth) / (count - 1)));
        var left = Math.round((width - (cardWidth + step * (count - 1))) / 2);
        for (var index = 0; index < count; index += 1) {
            cards[index].style.left = Math.max(8, left + Math.round(index * step)) + 'px';
        }
    };

    Page.prototype.close = function () {
        if (this.watching) this.watching.disconnect();
        this.element.replaceChildren();
        this.element.classList.remove('sk');
        delete this.element.pokeShark;
    };

    /** Build the page into ``element`` and connect it to ``options.ws`` (the path of the WebSocket).  ``embedded``:
     *  the page is on a page of the lobby (no title of its own); ``leave``: what the button 返回大厅 calls.  The
     *  handle has the ``client``, whose state ``PokeShark.read`` reads, and ``close``. */
    function mount(element, options) {
        options = options || {};
        var socket = null, closed = false;
        var client = new Client(function (message) {
            if (socket && socket.readyState === 1) socket.send(JSON.stringify(message));
        }, {embedded: options.embedded, leave: options.leave, store: options.store, clock: options.clock});
        if (options.embedded) element.classList.add('sk-embedded');
        var page = new Page(element, client);
        client.changed = function () { page.draw(); };
        if (options.ws) {
            socket = new root.WebSocket(/^\w+:/.test(options.ws) ? options.ws
                : root.location.origin.replace(/^http/, 'ws') + options.ws);
            socket.onmessage = function (event) {
                var message = null;
                try {
                    message = JSON.parse(event.data);
                } catch (error) {
                    return;                                // not a message of this page: nothing is done with it
                }
                client.take(message);
            };
            socket.onclose = function () {
                if (!closed) client.lost();
            };
        }
        client.touch();
        var handle = {
            element: element, client: client,
            close: function () {
                closed = true;
                client.stopTimers();
                client.changed = null;
                if (socket) {
                    socket.onclose = null;
                    socket.close();
                }
                page.close();
                element.classList.remove('sk-embedded');
            }
        };
        element.pokeShark = handle;
        return handle;
    }

    root.PokeShark.mount = mount;

    // on its own: index.html of this directory carries the script with the path of the WebSocket in data-ws
    if (typeof document !== 'undefined' && document.currentScript && document.currentScript.dataset.ws) {
        mount(document.getElementById('shark'), {ws: document.currentScript.dataset.ws});
    }
})(typeof window !== 'undefined' ? window : globalThis);
