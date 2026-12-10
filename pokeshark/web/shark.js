/* The page of PokeShark in a browser: it draws the model the desktop page draws (tests/shark_views/ are samples
   of it) and answers the server.  Loaded by index.html of this directory when the game runs on its own
   (python serve.py) and by the lobby of Pokemon Battle Env, which finds it at /shark/shark.js and mounts it into
   a page of its own with PokeShark.mount(element, {ws, embedded, leave}).

   Three parts, each without the next: read() and readForm() say what the page shows (nothing here looks at an
   element, and tests/test_shark_client_js.py compares it with what the desktop page shows for the same models);
   Client decides what a click or the clock answers (it talks through the send it is given, and waits with the
   clock it is given); the rest draws a reading into the element and connects the WebSocket.

   The rules of what a click comes to -- which cards of the hand, which seats and which skills can be clicked, what
   the line under the hand says, what the keys answer -- are written once in pokeshark/presenter.py for the desktop
   page; plan(), Choice() and the functions around them here are that one, function by function, and
   tests/test_shark_client_js.py holds this copy to it on the same models and the same clicks. */

(function (root) {
    'use strict';

    var VERSION = 1;
    var SPEEDS = [1, 2, 4];
    var SPECTATE_MS = 1100, AUTO_MS = 450, ARM_FOR = 3000, NOTE_FOR = 2600, BUBBLE_FOR = 900, KEEP_LOG = 1500;
    var PLAY = 'play', PROMPT = 'prompt', PRESENT = 'present', SPECTATE = 'spectate';
    var CARD_SIZES = {hand: [78, 110], mini: [52, 74], mid: [84, 118], stage: [104, 146], wide: [128, 180]};
    var PLAYED = ['flash', 'kill', 'negate', 'peach'];
    var PLAYING = '出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。';
    var SEVERAL = '（可以多选：选好以后点「{}」）';
    var OR_A_SEAT = '，或先点一个角色';
    var ONE_SEAT_MORE = '：再点一名角色';
    var WAITING = '等待中…';
    var WATCHING = '你已经阵亡，正在观战。';
    var OVER = '对局结束。';
    var NO_CUE = '对局开始';
    var GAP = '\u3000';             // the full-width space the page writes between two things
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

    function speedTip(speed) {
        return '速度 ' + speed + '×：每个动作停多久再往下走';
    }

    function actionWords(action) {
        return action.label + (action.target_names.length ? '\u3000→ ' + action.target_names.join('、') : '');
    }

    function hasDistance(seat) {
        return !seat.me && seat.distance !== null && seat.distance !== undefined;
    }

    // -- the rules of a click: pokeshark/presenter.py, function by function ------------------------------------------------

    var CARD_ONLY = /^[^\s【（]+ [a-z]+:\S+$/;
    /** An option said as a card with its suit and its rank (``杀 clubs:10``): nothing is left to write beside the picture. */

    function sameSet(one, two) {
        return one.length === two.length && one.every(function (item) { return two.indexOf(item) >= 0; });
    }

    function sameList(one, two) {
        return one.length === two.length && one.every(function (item, index) { return item === two[index]; });
    }

    function cardsOf(action) {
        return (action.card ? [action.card.id] : []).concat(action.cost.map(function (card) { return card.id; }));
    }

    /** The actions of a play that are exactly what is chosen: ``cards``, the cards of the hand that are down; or, with
     * no card, the skill ``skill``. */
    function offers(request, cards, skill) {
        var found = [];
        request.actions.forEach(function (action) {
            var used = cardsOf(action);
            if (cards.length) {
                if (sameSet(used, cards)) found.push(action);
            } else if (skill !== null && skill !== undefined && !used.length && action.skill === skill) {
                found.push(action);
            }
        });
        return found;
    }

    /** ``cards`` once ``cardId`` of the hand is clicked in the play phase. */
    function cardsAfter(request, cards, cardId) {
        if (cards.indexOf(cardId) >= 0) return cards.filter(function (card) { return card !== cardId; });
        var more = cards.concat([cardId]);
        if (cards.length && offers(request, more).length) return more;
        return [cardId];
    }

    function seatsOf(actions) {
        var found = [];
        actions.forEach(function (action) {
            action.targets.forEach(function (seat) {
                if (found.indexOf(seat) < 0) found.push(seat);
            });
        });
        return found;
    }

    function namesOf(model) {
        var names = {};
        model.seats.forEach(function (seat) { names[seat.id] = seat.hero.name; });
        return names;
    }

    function aimedAt(actions, targets) {
        return actions.filter(function (action) { return sameSet(action.targets, targets); });
    }

    /** The one way a prompt can be declined -- its option of the category ``pass`` -- when there is exactly one. */
    function declineOf(request) {
        var passes = request.options.filter(function (option) { return option.category === 'pass'; });
        return passes.length === 1 ? passes[0] : null;
    }

    /** The yes of a prompt that asks a question (是否发动观星, 是否发动八卦阵). */
    function yesOf(request) {
        if (!request || request.kind !== PROMPT || request.options.length !== 2) return null;
        var first = request.options[0], second = request.options[1];
        if (first.category === 'pass' && second.category !== 'pass' && !second.card) return second;
        if (second.category === 'pass' && first.category !== 'pass' && !first.card) return first;
        return null;
    }

    /** What the key that confirms says: 使用, 弃置 or 确定. */
    function confirmWord(request) {
        if (request.kind === PLAY) return '使用';
        var played = false, thrown = request.options.length > 0;
        request.options.forEach(function (option) {
            if (PLAYED.indexOf(option.category) >= 0) played = true;
            if (option.category !== 'pass' && option.category !== 'discard') thrown = false;
        });
        if (thrown) return '弃置';
        return played ? '使用' : '确定';
    }

    function escapeRe(text) {
        return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    }

    /** What is written beside the picture of a card among a prompt's answers: what is done with the card when the label
     * says it (打出, 使用, 弃置手牌, ...).  The card's suit and rank are not written again, nor is the card's own name
     * where the label only repeats it; another card's name stays, as in 武圣当【杀】. */
    function optionWords(label, card) {
        var words = label.split(/[（(]/)[0];
        var name = card ? card.name : null;
        if (name) {
            words = words.split('【' + name + '】').join('');
            words = words.replace(new RegExp('[：:\\s]*' + escapeRe(name) + '\\s+\\S+:\\S+\\s*$'), '');
        } else if (CARD_ONLY.test(label)) {
            return '';
        }
        words = words.replace(/^[：:\s]+/, '').replace(/[：:\s]+$/, '');
        return name && words === name ? '' : words;
    }

    /** Whether the page can choose an action of the play by clicking: it takes no card, or every card it takes lies in
     * the hand. */
    function ofTheHand(model, action) {
        var hand = {};
        model.hand.forEach(function (card) { hand[card.id] = true; });
        return cardsOf(action).every(function (cardId) { return hand[cardId]; });
    }

    /** Whether a prompt is a skill's own: the rules name it by the skill, or by its name in the title, or one of its
     * answers is the skill's. */
    function asksOf(request, skillId, name) {
        if (request.prompt.indexOf(skillId) === 0 || request.title === name) return true;
        return request.options.some(function (option) { return option.id === skillId || option.id.indexOf(skillId + ':') === 0; });
    }

    function seatsNeeded(actions) {
        var most = 0;
        actions.forEach(function (action) { most = Math.max(most, action.targets.length); });
        return most;
    }

    function seatWords(count) {
        return count === 1 ? '要指定的角色' : (count === 2 ? '两名角色' : count + '名角色');
    }

    /** What there is left to click once a skill is chosen in the play phase. */
    function skillHint(actions) {
        var withCards = actions.filter(function (action) { return cardsOf(action).length; });
        if (withCards.length) {
            var count = cardsOf(withCards[0]).length, number = count === 1 ? '一' : (count === 2 ? '两' : String(count));
            return '点' + number + '张手牌' + (seatsNeeded(withCards) ? '，再点' + seatWords(seatsNeeded(withCards)) : '');
        }
        if (seatsNeeded(actions)) return '点' + seatWords(seatsNeeded(actions));
        return actions.length ? actions[0].label : '';
    }

    /** One skill of the region (``skillsShown``) as it stands now. */
    function skillEntry(model, choice, skill) {
        var request = model.request || null, me = mine(model);
        var entry = {id: skill.id, name: skill.name, text: skill.text, lord: !!skill.lord, locked: !!skill.locked, kind: 'tag',
                     on: false, active: false, option: null, hint: '', tip: ''};
        var lord = !!model.identities && me.role === 'lord';
        if (!skill.locked && !(skill.lord && !lord)) {
            entry.kind = 'button';
            if (waitsForPerson(model)) {
                if (request.kind === PLAY) {
                    var actions = request.actions.filter(function (action) {
                        return action.skill === skill.id && ofTheHand(model, action);
                    });
                    entry.on = !!actions.length;
                    entry.active = choice.skill === skill.id;
                    entry.hint = skillHint(actions);
                } else if (asksOf(request, skill.id, skill.name)) {
                    entry.active = true;                       // its prompt is the one waited with
                    var yes = yesOf(request);
                    var own = yes ? null : request.options.find(function (option) { return option.id === skill.id; });
                    entry.option = yes ? yes.id : (own ? own.id : null);
                    entry.on = entry.option !== null;
                }
            }
        }
        entry.tip = '【' + skill.name + '】' + skill.text + (entry.hint ? '\n' + entry.hint : '');
        return entry;
    }

    /** What the region of my skills shows: one entry for each skill of my hero, in the order the hero has them -- and,
     * in the play phase, for the skill of what I have equipped that the play offers (丈八蛇矛), after them. */
    function skillsShown(model, choice) {
        var me = mine(model), request = model.request || null;
        var entries = me.hero.skills.map(function (skill) { return skillEntry(model, choice, skill); });
        if (waitsForPerson(model) && request.kind === PLAY) {
            var known = {}, seen = [];
            entries.forEach(function (entry) { known[entry.id] = true; });
            request.actions.forEach(function (action) {
                if (action.skill && seen.indexOf(action.skill) < 0) seen.push(action.skill);
            });
            seen.forEach(function (skillId) {
                if (known[skillId]) return;
                // the skill of what I have equipped: its name and what it does are the card's
                var first = request.actions.find(function (action) { return action.skill === skillId; });
                var slot = me.slots.find(function (item) { return item.card && item.card.kind === skillId; });
                var card = slot ? slot.card : null;
                entries.push(skillEntry(model, choice, {id: skillId, name: card ? card.name : first.skill_name,
                                                         text: card ? card.text : first.skill_text, lord: false, locked: false}));
            });
        }
        return entries;
    }

    /** The actions of a play that are chosen among now: those of the skill that was chosen; or, with no skill, what
     * can be done without one -- unless nothing can be done with the cards that are down but by a skill. */
    function scopeOf(request, choice) {
        var actions = request.actions;
        if (choice.skill !== null) return actions.filter(function (action) { return action.skill === choice.skill; });
        var plain = actions.filter(function (action) { return !action.skill; });
        if (choice.cards.length && !plain.some(function (action) { return sameSet(cardsOf(action), choice.cards); })) {
            return actions.slice();
        }
        return plain;
    }

    /** What the player clicked for the request the page waits with now (``presenter.Choice``). */
    function Choice() {
        this.reset();
    }

    Choice.prototype.reset = function () {
        this.asked = null;                 // the request the rest is for
        this.cards = [];                   // the cards of the hand that are down in the play phase
        this.skill = null;                 // the skill chosen in the play phase
        this.by_skill = false;             // ... by its button: the hand is the skill's until 取消
        this.targets = [];                 // the seats chosen
        this.chosen = [];                  // the options of a prompt that are down
        this.default = null;               // ... and the one the page put down itself
    };

    Choice.prototype.data = function () {
        return {asked: this.asked, cards: this.cards.slice(), skill: this.skill, by_skill: this.by_skill,
                targets: this.targets.slice(), chosen: this.chosen.slice(), default: this.default};
    };

    /** Drop what was chosen for another request, or for a time the page answers by itself. */
    Choice.prototype.sync = function (model) {
        var request = model.request || null;
        var asked = waitsForPerson(model) ? request.id : null;
        if (asked === this.asked) return;
        this.reset();
        this.asked = asked;
        var yes = yesOf(request);
        if (yes) {
            this.chosen = [yes.id];
            this.default = yes.id;
        }
    };

    /** Whether nothing of the play phase is chosen on purpose. */
    Choice.prototype.isEmpty = function () {
        return !(this.cards.length || this.skill !== null || this.targets.length);
    };

    /** What the page shows for what is chosen now (``presenter.plan``).  The choice is put right first: what the
     * model no longer offers is dropped. */
    function plan(model, choice) {
        var request = model.request || null;
        var view = {asked: waitsForPerson(model), context: '', buttons: [], word: '使用', use: false, useOn: false, useTip: '',
                    cancel: false, cancelOn: false, cancelTip: '', end: false, skip: false, answer: null, decline: null,
                    targetable: [], targeted: [], skills: [], clickable: [], dim: []};
        view.skills = model.seats ? skillsShown(model, choice) : [];
        if (isOver(model)) {
            view.context = OVER;
        } else if (!request) {
            view.context = WAITING;
        } else if (!view.asked) {
            if (spectating(model)) {
                view.context = WATCHING;
                view.skip = true;
            } else {
                view.context = model.current_name + '　' + model.phase_name + (model.stage.text ? '：' + model.stage.text : '');
            }
        } else if (request.kind === PLAY) {
            planPlay(model, choice, view);
        } else {
            planPrompt(model, choice, view);
        }
        return view;
    }

    function planPlay(model, choice, view) {
        var request = model.request;
        var names = {};
        model.hand.forEach(function (card) { names[card.id] = card.name; });
        var skills = view.skills, ids = skills.map(function (entry) { return entry.id; });
        if (choice.skill !== null && ids.indexOf(choice.skill) < 0) choice.skill = null;
        choice.by_skill = choice.by_skill && choice.skill !== null;
        var every = request.actions.filter(function (action) { return ofTheHand(model, action); });
        var scope = scopeOf(request, choice).filter(function (action) { return ofTheHand(model, action); });
        var kept = choice.cards.filter(function (cardId) {
            return scope.some(function (action) { return cardsOf(action).indexOf(cardId) >= 0; });
        });
        if (!sameList(kept, choice.cards)) {
            choice.cards = kept;
            choice.targets = [];
        }
        var skill = skills.find(function (entry) { return entry.id === choice.skill; }) || null;
        var takesCards = skill !== null && every.some(function (action) {
            return action.skill === skill.id && cardsOf(action).length;
        });
        var wanted = choice.cards;
        var offering = takesCards && !choice.cards.length ? []                // a skill that takes a card has it before its seats
            : scope.filter(function (action) { return sameSet(cardsOf(action), wanted); });
        var targetable = seatsOf(offering);
        choice.targets = choice.targets.filter(function (seatId) { return targetable.indexOf(seatId) >= 0; });
        var theOne = aimedAt(offering, choice.targets)[0] || null;            // one action at the most
        view.answer = theOne ? {type: 'action', id: theOne.id} : null;
        view.useOn = theOne !== null;
        view.useTip = theOne ? actionWords(theOne) : '';
        view.use = view.cancel = true;                                        // the two keys are always on the line in the play phase
        view.cancelOn = !choice.isEmpty();
        view.end = true;
        view.targetable = targetable;
        view.targeted = choice.targets.slice();
        // which cards of the hand can be clicked now: only those of the skill chosen by its button, or every card that
        // is something by itself or by one skill alone
        if (skill !== null && !takesCards) {                                  // a seat is chosen for a skill that takes no card
            view.clickable = [];
            view.dim = [];
        } else {
            var pool = {};
            (choice.by_skill ? scope : every).forEach(function (action) {
                if (choice.by_skill || !action.skill || cardsOf(action).length === 1) {
                    cardsOf(action).forEach(function (cardId) { pool[cardId] = true; });
                }
            });
            view.clickable = Object.keys(names).filter(function (cardId) { return pool[cardId]; });
            view.dim = Object.keys(names).filter(function (cardId) { return !pool[cardId]; });
        }
        var lead = skill ? '【' + skill.name + '】' : '';
        var what = choice.cards.map(function (cardId) { return '【' + names[cardId] + '】'; }).join('');
        var seatNames = namesOf(model);
        var whom = choice.targets.map(function (seatId) { return seatNames[seatId] !== undefined ? seatNames[seatId] : seatId; }).join('、');
        if (skill !== null && !takesCards) {
            view.context = choice.targets.length ? lead + '→ ' + whom : lead + '点要指定的角色';
        } else if (!choice.cards.length) {
            view.context = skill ? lead + skill.hint : PLAYING;
        } else if (choice.targets.length && !theOne) {                        // one of two seats chosen
            view.context = lead + '已选' + what + '→ ' + whom + ONE_SEAT_MORE;
        } else if (choice.targets.length) {
            view.context = lead + '已选' + what + '→ ' + whom;
        } else if (!offering.length) {
            view.context = lead + '已选' + what + '：再点一张手牌和它一起用';
        } else if (theOne) {
            view.context = lead + '已选' + what + '：点「使用」' + (targetable.length ? OR_A_SEAT : '');
        } else {
            view.context = lead + '已选' + what + '：点' + seatWords(seatsNeeded(offering));
        }
    }

    function planPrompt(model, choice, view) {
        var request = model.request;
        var ids = request.options.map(function (option) { return option.id; });
        choice.chosen = choice.chosen.filter(function (optionId) { return ids.indexOf(optionId) >= 0; });
        if (choice.default !== null && choice.chosen.indexOf(choice.default) < 0) {
            choice.default = null;                                            // the player took it up, or put another in its place
        }
        var inHand = {}, others = {}, held = {}, labels = {};
        model.hand.forEach(function (card) {
            if (card.option) inHand[card.option] = card.id;
        });
        model.seats.forEach(function (seat) {
            if (!seat.me) others[seat.id] = true;
        });
        view.skills.forEach(function (entry) {
            if (entry.option) held[entry.option] = true;
        });
        request.options.forEach(function (option) { labels[option.id] = option.label; });
        var decline = declineOf(request);
        view.word = confirmWord(request);
        view.context = [request.title, request.message].filter(Boolean).join('　')
            + (request.max > 1 ? SEVERAL.replace('{}', view.word) : '');
        request.options.forEach(function (option) {
            var down = choice.chosen.indexOf(option.id) >= 0;
            if (decline && option.id === decline.id) return;                  // 取消 is the way to decline
            if (held[option.id]) return;                                       // the skill's button is the way to choose it
            if (option.id in inHand) {
                view.clickable.push(inHand[option.id]);                       // a card of the hand is clicked in the hand
                return;
            }
            if (option.seat != null && others[option.seat]) {                 // a seat is clicked on its plate
                view.targetable.push(option.seat);
                if (down) view.targeted.push(option.seat);
                return;
            }
            view.buttons.push({id: option.id, text: option.card ? optionWords(option.label, option.card) : option.label,
                               card: option.card || null, look: option.category === 'pass' ? 'Pass' : '',
                               checked: down, tip: tooltipOfCard(option.card)});
        });
        view.useOn = request.min <= choice.chosen.length && choice.chosen.length <= request.max;
        view.answer = view.useOn ? {type: 'choice', ids: choice.chosen.slice()} : null;
        view.useTip = view.useOn ? choice.chosen.map(function (optionId) { return labels[optionId]; }).join('；') : '';
        view.use = view.cancel = true;                                        // the two keys are always on the line in a prompt
        view.decline = decline ? {type: 'choice', ids: [decline.id]} : null;
        view.cancelOn = decline !== null || (choice.chosen.length > 0 && !sameList(choice.chosen, [choice.default]));
        view.cancelTip = decline ? decline.label : '';
    }

    /** A prompt: an option was clicked.  It comes up when it was down; a prompt that takes several answers keeps what
     * is down until it has that many; one that takes a single answer has it in place of the one that was down. */
    function pick(request, choice, optionId) {
        if (!request.options.some(function (option) { return option.id === optionId; })) return;
        var at = choice.chosen.indexOf(optionId);
        if (at >= 0) {
            choice.chosen.splice(at, 1);
        } else if (request.max > 1) {
            if (choice.chosen.length >= request.max) choice.chosen.shift();
            choice.chosen.push(optionId);
        } else {
            choice.chosen = [optionId];
        }
        if (choice.default !== null && choice.chosen.indexOf(choice.default) < 0) choice.default = null;
    }

    /** The cards of the hand that stand as down, from left to right. */
    function cardsDown(model, choice) {
        var request = model.request || null;
        if (!request || !waitsForPerson(model)) return [];
        if (request.kind === PLAY) {
            var down = {};
            choice.cards.forEach(function (cardId) { down[cardId] = true; });
            return model.hand.filter(function (card) { return down[card.id]; }).map(function (card) { return card.id; });
        }
        var chosen = {};
        choice.chosen.forEach(function (optionId) { chosen[optionId] = true; });
        return model.hand.filter(function (card) { return card.option && chosen[card.option]; }).map(function (card) { return card.id; });
    }

    // -- what the page shows ----------------------------------------------------------------------------------------

    /** What stands for the cards in the judgement area of ``seat``: the first letter of each; when there are more than
     * two, the last one counts those that have no letter. */
    function judgeLetters(seat) {
        var letters = seat.judge.map(function (card) { return card.name.charAt(0); });
        if (letters.length > 2) letters = letters.slice(0, 1).concat(['+' + (letters.length - 1)]);
        return letters;
    }

    /** One seat as the page draws it: a plate taller than it is wide.  ``view`` is the plan of what is chosen now (it
     * says which seats can be clicked). */
    function readPlate(seat, model, page, view) {
        var bubble = page.bubbles[seat.id] || '';
        var role = seat.role_name || '';
        var roleKind = role ? 'named' : (model.identities && !seat.me ? 'unknown' : 'none');
        if (roleKind === 'unknown') role = '？';
        var right = bubble || (!seat.alive ? '阵亡' : (hasDistance(seat) ? '距离 ' + seat.distance : ''));
        return {
            id: seat.id, order: seat.order, dead: !seat.alive, current: !!seat.current, bubble: bubble,
            name: seat.hero.name, kingdom: seat.hero.kingdom_name, colour: seat.hero.colour, you: !!seat.me,
            dying: seat.alive && seat.hp <= 0,                   // the name is written in the colour of danger then
            role: roleKind === 'none' ? '' : role, roleKind: roleKind, roleColour: seat.role_colour || '#9aa7b9',
            hp: seat.hp, maxHp: seat.max_hp,
            tally: seat.max_hp > 4 ? [String(seat.hp), '/' + seat.max_hp] : [],   // more than four points: x/y, no dots
            slots: seat.slots.map(function (slot) {
                return {name: slot.card ? slot.card.name : slot.name, filled: !!slot.card,
                        tip: slot.card ? '装备：' + cardWords(slot.card) : slot.name};
            }),
            hand: seat.hand,
            judge: judgeLetters(seat).map(function (letter, index) {
                var card = seat.judge[Math.min(index, seat.judge.length - 1)];
                return {letter: letter, tip: '判定区：' + cardWords(card)};
            }),
            right: right, danger: right === '阵亡' || !!bubble,
            // the rules never name my own seat as the one an action or an answer is for, and my plate is not clicked
            targetable: !seat.me && view.targetable.indexOf(seat.id) >= 0, targeted: !seat.me && view.targeted.indexOf(seat.id) >= 0,
            tip: tooltipOfSeat(seat).split('\n')
        };
    }

    /** What the game shows for the model the page holds (``page`` is a Client, or what one keeps of its state). */
    function read(page) {
        var model = page.model;
        var over = isOver(model), watching = spectating(model);
        var choice = page.choice;
        choice.sync(model);
        var view = plan(model, choice);
        var me = mine(model);
        var role = me.role_name && model.identities ? me.role_name : '';
        var stage = model.stage;
        var targets = stage.targets.map(function (target) {
            var seat = model.seats.find(function (item) { return item.id === target; });
            return seat ? seat.hero.name : target;
        });
        var cards = stage.cards.length ? stage.cards.slice(0, 3) : (stage.kind === null ? [] : page.stageCards);
        var line = stageTargets(stage, targets);
        var down = {};
        cardsDown(model, choice).forEach(function (cardId) { down[cardId] = true; });
        var asking = !!model.request && model.request.kind === PROMPT;
        return {
            top: {
                title: page.embedded ? '' : 'PokeShark',
                mode: model.mode_name + GAP + model.difficulty_name,
                turn: over ? '对局结束' : '第 ' + model.turn + ' 回合' + GAP + model.phase_name + GAP + '·' + GAP + model.current_name,
                me: '你：' + me.hero.name + '（' + me.hero.kingdom_name + '）' + (role ? GAP + role : ''),
                auto: me.alive && !over, autoOn: page.auto, resign: !over && !watching,
                armed: page.armed === 'resign' ? '确认认输' : (page.armed === 'leave' ? '确认离开' : ''),
                resignText: page.armed === 'resign' ? '确认认输' : '认输',
                leaveText: page.armed === 'leave' ? '确认离开' : '离开',
                speed: page.speed,
                tips: {auto: TIPS.auto, speed: speedTip(page.speed), resign: TIPS.resign, leave: TIPS.leave}
            },
            seats: model.seats.filter(function (seat) { return !seat.me; }).sort(function (a, b) { return a.order - b.order; })
                .map(function (seat) { return readPlate(seat, model, page, view); }),
            me: readPlate(me, model, page, view),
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
            skills: view.skills.map(function (entry) {
                return {id: entry.id, text: entry.name, kind: entry.kind === 'button' ? 'Skill' : 'SkillTag',
                        on: entry.kind === 'button' && entry.on, active: entry.active, tip: entry.tip};
            }),
            hand: model.hand.map(function (card) {
                var offered = asking && !!card.option;
                return {id: card.id, name: card.name,
                        clickable: view.clickable.indexOf(card.id) >= 0, dim: view.dim.indexOf(card.id) >= 0,
                        chosen: !!down[card.id], offered: offered, tip: tooltipOfCard(card)};
            }),
            bar: {
                context: view.context,
                buttons: view.buttons.map(function (entry) {
                    return {id: entry.id, text: entry.text, card: !!entry.card, look: entry.look, checked: entry.checked, tip: entry.tip};
                }),
                word: view.word, use: view.use, useOn: view.useOn, useTip: view.useTip,
                cancel: view.cancel, cancelOn: view.cancelOn, cancelTip: view.cancelTip,
                end: view.end, skip: view.skip, note: page.note || page.status || ''
            },
            log: page.lines.map(function (line) { return '[' + line.turn + '] ' + line.text; }),
            overlay: over ? {
                title: model.result.title, text: model.result.text,
                facts: '打了 ' + model.result.turns + ' 回合' + GAP + '·' + GAP + '种子 ' + model.seed, status: page.status,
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
        this.choice = new Choice();             // what was clicked for the request waited with now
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
        this.choice.reset();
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
        this.answered = -1;
        this.model = view;
        this.screen = 'game';
        this.warn = '';
        this.choice.sync(view);                  // what was chosen for another request does not stand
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
        this.choice.reset();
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

    // what is clicked on the table: what it comes to is presenter.py's rule (plan() and its kind); an answer is
    // given to the server, a choice that changed is shown

    /** A card of the hand was clicked.  In a prompt its answer goes down or comes up.  In the play phase a card is
     * what it is: what can be done with it without a skill is chosen, or, when only one skill can use it, that skill
     * with it.  While a skill chosen by its button stands, the card is chosen within it.  Nothing is answered at once. */
    Client.prototype.clickCard = function (cardId) {
        var model = this.model;
        if (!model || !waitsForPerson(model)) return this.cameTo(null);
        var request = model.request, choice = this.choice;
        if (request.kind === PROMPT) {
            var card = model.hand.find(function (item) { return item.id === cardId; }) || null;
            if (card && card.option) pick(request, choice, card.option);
            return this.cameTo(null);
        }
        var view = plan(model, choice);                       // puts the choice right, and says which cards can be clicked
        if (view.clickable.indexOf(cardId) < 0) return this.cameTo(null);
        if (choice.by_skill) {
            choice.cards = cardsAfter(Object.assign({}, request, {actions: scopeOf(request, choice)}), choice.cards, cardId);
        } else {
            var ids = view.skills.map(function (entry) { return entry.id; });
            var own = request.actions.filter(function (action) {           // a card two of them are used as one comes by its button
                return cardsOf(action).indexOf(cardId) >= 0 && ofTheHand(model, action) && cardsOf(action).length === 1;
            });
            if (choice.cards.indexOf(cardId) >= 0) {          // clicked again: it comes up, and leaves the skill it led into
                choice.skill = null;
                choice.cards = [];
            } else {
                var skills = own.filter(function (action) { return action.skill; }).map(function (action) { return action.skill; });
                choice.skill = own.some(function (action) { return !action.skill; }) ? null
                    : skills.reduce(function (first, skillId) {            // the first in the region, were there several
                        return ids.indexOf(skillId) < ids.indexOf(first) ? skillId : first;
                    });
                choice.cards = [cardId];
            }
        }
        choice.targets = [];
        return this.cameTo(null);
    };

    /** A seat's plate was clicked: in the play phase the seat is chosen for what is down, or let go; in a prompt the
     * option that names the seat goes down or comes up. */
    Client.prototype.clickSeat = function (seatId) {
        var model = this.model;
        if (!model || !waitsForPerson(model)) return this.cameTo(null);
        var request = model.request, choice = this.choice;
        if (request.kind === PROMPT) {
            var option = request.options.find(function (item) { return item.seat === seatId; }) || null;
            if (option) pick(request, choice, option.id);
            return this.cameTo(null);
        }
        var view = plan(model, choice);                       // puts the choice right, and says which seats can be clicked
        if (view.targetable.indexOf(seatId) < 0) return this.cameTo(null);
        var offering = scopeOf(request, choice).filter(function (action) { return sameSet(cardsOf(action), choice.cards); });
        if (choice.targets.indexOf(seatId) >= 0) {
            choice.targets = choice.targets.filter(function (other) { return other !== seatId; });
        } else {
            var more = choice.targets.concat([seatId]);
            var building = offering.some(function (action) {
                return action.targets.length > choice.targets.length && action.targets.every(function (seat) { return more.indexOf(seat) >= 0; });
            });
            if (!choice.targets.length || aimedAt(offering, more).length || building) choice.targets = more;
            else choice.targets = [seatId];
        }
        return this.cameTo(null);
    };

    /** One of the buttons on the line was clicked: the answer of a prompt it stands for goes down or comes up. */
    Client.prototype.clickButton = function (buttonId) {
        var model = this.model;
        if (!model || !waitsForPerson(model) || model.request.kind !== PROMPT) return this.cameTo(null);
        pick(model.request, this.choice, buttonId);
        return this.cameTo(null);
    };

    /** A button of the region of skills was clicked.  In a prompt the skill's answer goes down or comes up.  In the
     * play phase the skill is chosen, and what it takes is clicked after it (a card of the hand, then the seats); one
     * that takes nothing is played at once (苦肉), and one chosen already comes up. */
    Client.prototype.clickSkill = function (skillId) {
        var model = this.model;
        if (!model || !waitsForPerson(model)) return this.cameTo(null);
        var request = model.request, choice = this.choice;
        var entry = skillsShown(model, choice).find(function (item) { return item.id === skillId; }) || null;
        if (entry === null || !entry.on) return this.cameTo(null);
        if (request.kind === PROMPT) {
            pick(request, choice, entry.option);
            return this.cameTo(null);
        }
        var actions = request.actions.filter(function (action) {
            return action.skill === skillId && ofTheHand(model, action);
        });
        if (choice.skill === skillId && !choice.cards.length) {         // clicked again: it comes up
            choice.skill = null;
            choice.targets = [];
            choice.by_skill = false;
            return this.cameTo(null);
        }
        choice.cards = [];
        choice.targets = [];
        choice.skill = null;
        choice.by_skill = false;
        var nothing = actions.every(function (action) { return !action.targets.length && !cardsOf(action).length; });
        if (nothing) return this.cameTo({type: 'action', id: actions[0].id});   // nothing is left to choose: it is played at once
        choice.skill = skillId;
        choice.by_skill = true;
        return this.cameTo(null);
    };

    /** What the key that confirms (使用, 弃置, 确定) answers now. */
    Client.prototype.use = function () {
        var model = this.model;
        if (!model || !waitsForPerson(model)) return this.cameTo(null);
        return this.cameTo(plan(model, this.choice).answer);
    };

    /** What 取消 answers now.  What was chosen on purpose is put back first -- a skill chosen with the rest; a prompt
     * is declined only when nothing of it was (what the page put down itself does not keep the prompt from being
     * declined). */
    Client.prototype.cancel = function () {
        var model = this.model;
        if (!model) return;
        var choice = this.choice, view = plan(model, choice);
        if (view.decline !== null && !(choice.chosen.length && !sameList(choice.chosen, [choice.default]))) {
            return this.cameTo(view.decline);
        }
        choice.cards = [];
        choice.skill = null;
        choice.targets = [];
        choice.chosen = [];
        choice.default = null;
        choice.by_skill = false;
        return this.cameTo(null);
    };

    /** Go on with what a click came to: an answer is given to the server; a choice that changed is shown (and what was
     * said of a refusal goes with the line that is drawn again, as on the desktop page). */
    Client.prototype.cameTo = function (answer) {
        if (answer !== null) return this.answer(answer);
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
        plan: plan, Choice: Choice, cardsDown: cardsDown,          // the page's copy of the presenter's rules
        waitsForPerson: waitsForPerson, tooltipOfCard: tooltipOfCard, cardWords: cardWords
    };

    // -- drawing a reading into an element ---------------------------------------------------------------------------

    var SVG = 'http://www.w3.org/2000/svg';
    var ICON = [39, 55];
    var PLATE = [116, 124], ACROSS = 124, TWO_ROWS = 256, SHORT = 150, PILES = [118, 94], HAND = [78, 110];
    /** The measures of the desktop page's table (ui/seat.py, ui/table_view.py, ui/hand.py): the page lays its own table
     * out by the same rules, so that the seats, the stage, the piles and the hand stand where they do there. */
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

    /** One card, or an empty slot (``card`` null) with the word ``slot`` in it.  ``state.strip``: a card of the hand that the
     * next one lies over -- it keeps its suit and its rank on one line at the top of the strip that shows of it, and its
     * name under them, two letters on a line (ui/card.py, ``_paint_strip``). */
    function cardNode(card, size, state) {
        state = state || {};
        var width = (size === 'icon' ? ICON : CARD_SIZES[size])[0];
        var height = (size === 'icon' ? ICON : CARD_SIZES[size])[1];
        var unit = height / 110;
        var node = document.createElement(state.clickable ? 'button' : 'div');
        node.className = 'sk-card sk-card--' + size + (state.dim ? ' is-dim' : '') + (state.chosen ? ' is-chosen' : '')
            + (state.offered ? ' is-offered' : '') + (state.clickable ? ' is-clickable' : '') + (state.strip ? ' is-strip' : '');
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
        rank.style.fontSize = Math.max(6, Math.round((state.strip ? 15 : 17) * unit)) + 'px';
        var suit = suitNode(card.suit, (state.strip ? 11.5 : 12.5) * unit, card.red ? 'var(--sk-red-suit)' : 'var(--sk-black-suit)');
        if (state.strip) {
            corner.appendChild(suit);
            corner.appendChild(rank);
        } else {
            corner.appendChild(rank);
            corner.appendChild(suit);
        }
        face.appendChild(corner);
        var name = el('div', 'sk-card-name', card.name || '');
        name.style.fontSize = (state.strip ? Math.max(6, Math.round(12 * unit))
            : Math.max(6, Math.floor(Math.min(16 * unit, (width - 9 * unit) / Math.max((card.name || '').length, 1))))) + 'px';
        face.appendChild(name);
        if (card.tag && unit >= 0.8 && !state.strip) {
            var tag = el('div', 'sk-card-tag', card.tag);
            tag.style.fontSize = Math.max(6, Math.round(9.5 * unit)) + 'px';
            face.appendChild(tag);
        }
        return node;
    }

    /** One seat: a plate taller than it is wide (ui/seat.py).  While a seat can be clicked for what is chosen, its plate is
     * a button. */
    function plateNode(plate) {
        var node = document.createElement(plate.targetable ? 'button' : 'div');
        node.className = 'sk-plate' + (plate.dead ? ' is-dead' : '') + (plate.current ? ' is-current' : '')
            + (plate.targetable ? ' is-targetable' : '') + (plate.targeted ? ' is-targeted' : '');
        if (plate.targetable) {
            node.type = 'button';
            node.dataset.act = 'seat';
            node.dataset.id = plate.id;
        }
        node.title = plate.tip.join('\n');
        node.style.setProperty('--kingdom', plate.colour);
        node.style.setProperty('--role', plate.roleColour);
        var head = el('span', 'sk-plate-head');
        head.appendChild(el('span', 'sk-plate-kingdom', plate.kingdom));
        head.appendChild(el('span', 'sk-plate-name' + (plate.dying ? ' is-dying' : ''), plate.name));
        if (plate.role) {
            head.appendChild(el('span', 'sk-plate-role' + (plate.roleKind === 'unknown' ? ' is-unknown' : ''), plate.role));
        }
        node.appendChild(head);
        var rows = el('span', 'sk-plate-rows');
        var hp = el('span', 'sk-plate-hp');
        if (plate.tally.length) {
            var count = el('span', 'sk-hp-count' + (plate.hp <= 0 ? ' is-down' : ''));
            count.appendChild(el('b', 'sk-hp-now', plate.tally[0]));
            count.appendChild(el('span', 'sk-hp-most', plate.tally[1]));
            hp.appendChild(count);
        } else {
            var dots = el('span', 'sk-hp');
            for (var index = 0; index < plate.maxHp; index += 1) {
                dots.appendChild(el('i', 'sk-dot' + (index < Math.max(plate.hp, 0) ? ' is-on' : '')));
            }
            hp.appendChild(dots);
        }
        rows.appendChild(hp);
        var slots = el('span', 'sk-plate-slots');
        plate.slots.forEach(function (slot) {
            var shown = el('span', 'sk-slot' + (slot.filled ? ' is-filled' : ''), slot.name);
            shown.title = slot.tip;
            slots.appendChild(shown);
        });
        rows.appendChild(slots);
        node.appendChild(rows);
        var foot = el('span', 'sk-plate-foot');
        foot.appendChild(el('i', 'sk-hand-icon'));
        foot.appendChild(el('span', 'sk-plate-hand', String(plate.hand)));
        plate.judge.forEach(function (card) {
            var shown = el('span', 'sk-judge', card.letter);
            shown.title = card.tip;
            foot.appendChild(shown);
        });
        if (plate.right) {
            foot.appendChild(el('span', 'sk-plate-right' + (plate.danger ? ' is-danger' : '') + (plate.bubble ? ' is-bubble' : ''), plate.right));
        }
        node.appendChild(foot);
        return node;
    }

    /** One skill of the region of my skills (ui/skills.py): a button that stands pressed while the skill is being used, or a
     * tag for a skill that is never chosen. */
    function skillNode(skill) {
        var node;
        if (skill.kind === 'Skill') {
            node = button('sk-btn-skill', 'skill', skill.text);
            node.dataset.id = skill.id;
            node.disabled = !skill.on;
            node.classList.toggle('is-on', skill.active);
            node.setAttribute('aria-pressed', skill.active ? 'true' : 'false');
        } else {
            node = el('span', 'sk-skill-tag', skill.text);
        }
        node.title = skill.tip;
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
        this.game = -1;
        this.inDraw = false;
        this.build();
        if (root.ResizeObserver) {
            var page = this;
            this.watching = new ResizeObserver(function () { page.resized(); });
            this.watching.observe(this.nodes.table);
            this.watching.observe(this.nodes.stage);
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
        // the table: the other seats' plates and the stage and the piles are placed by layoutTable() on a desk
        nodes.table = el('div', 'sk-table');
        nodes.centre.appendChild(nodes.table);
        nodes.seats = el('div', 'sk-seats');
        nodes.table.appendChild(nodes.seats);
        nodes.stage = el('div', 'sk-stage');
        nodes.stageText = el('p', 'sk-stage-text');
        nodes.stage.appendChild(nodes.stageText);
        nodes.stageCards = el('div', 'sk-stage-cards');
        nodes.stage.appendChild(nodes.stageCards);
        nodes.stageTargets = el('p', 'sk-stage-targets');
        nodes.stage.appendChild(nodes.stageTargets);
        nodes.table.appendChild(nodes.stage);
        nodes.piles = el('div', 'sk-piles');
        nodes.table.appendChild(nodes.piles);
        // under the table: my plate, the region of my skills, and my hand
        nodes.strip = el('div', 'sk-strip');
        nodes.centre.appendChild(nodes.strip);
        nodes.mine = el('div', 'sk-mine');
        nodes.strip.appendChild(nodes.mine);
        nodes.skills = el('div', 'sk-skills');
        nodes.strip.appendChild(nodes.skills);
        nodes.hand = el('div', 'sk-hand');
        nodes.strip.appendChild(nodes.hand);
        nodes.log = el('aside', 'sk-log');
        nodes.body.appendChild(nodes.log);
        nodes.log.appendChild(el('div', 'sk-hint', '战报'));
        nodes.logView = el('div', 'sk-log-view');
        nodes.log.appendChild(nodes.logView);

        // the line that answers: the sentence, and beside it the buttons that choose with; at the right the keys
        nodes.bar = el('div', 'sk-bar');
        nodes.game.appendChild(nodes.bar);
        nodes.barLeft = el('div', 'sk-bar-left');
        nodes.bar.appendChild(nodes.barLeft);
        nodes.line = el('div', 'sk-bar-line');
        nodes.barLeft.appendChild(nodes.line);
        nodes.context = el('p', 'sk-context');
        nodes.line.appendChild(nodes.context);
        nodes.flow = el('div', 'sk-flow');
        nodes.line.appendChild(nodes.flow);
        nodes.note = el('p', 'sk-note');
        nodes.barLeft.appendChild(nodes.note);
        nodes.keys = el('div', 'sk-bar-keys');
        nodes.bar.appendChild(nodes.keys);
        nodes.end = button('', 'end', '结束回合');
        nodes.keys.appendChild(nodes.end);
        nodes.cancel = button('sk-btn-cancel', 'cancel', '取消');
        nodes.keys.appendChild(nodes.cancel);
        nodes.use = button('sk-primary', 'use', '使用');
        nodes.keys.appendChild(nodes.use);
        nodes.skip = button('', 'skip', '直接看结局');
        nodes.keys.appendChild(nodes.skip);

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
        else if (act === 'seat') client.clickSeat(target.dataset.id);
        else if (act === 'skill') client.clickSkill(target.dataset.id);
        else if (act === 'button') client.clickButton(target.dataset.id);
        else if (act === 'use') client.use();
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
        this.inDraw = true;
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
        this.region('seats', reading.seats, nodes.seats, function (holder, seats) {
            seats.forEach(function (seat) { holder.appendChild(plateNode(seat)); });
        });
        this.region('mine', reading.me, nodes.mine, function (holder, me) { holder.appendChild(plateNode(me)); });
        this.layoutTable();
        var stage = reading.stage, stageSize = this.stageSize(), stageKey = JSON.stringify([stage, stageSize]);
        if (this.drawn.stage !== stageKey) {               // the stage keeps its three parts: they are drawn into
            this.drawn.stage = stageKey;
            nodes.stage.classList.toggle('is-damage', !!stage.damage);
            nodes.stageText.textContent = stage.words[0];
            nodes.stageCards.replaceChildren();
            stage.cards.forEach(function (item) {
                var card = findCard(client, item.id);
                if (card) nodes.stageCards.appendChild(cardNode(card, stageSize));
            });
            nodes.stageTargets.textContent = stage.targets;
            nodes.stageTargets.hidden = !stage.targets;
        }
        this.region('piles', reading.piles, nodes.piles, function (holder, piles) {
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
        var last = reading.hand.length - 1;
        this.region('hand', reading.hand, nodes.hand, function (holder, hand) {
            hand.forEach(function (shown, index) {
                var card = client.model.hand.find(function (item) { return item.id === shown.id; });
                if (card) holder.appendChild(cardNode(card, 'hand', Object.assign({}, shown, {strip: index < last})));
            });
            holder.dataset.count = hand.length;
        });
        this.layoutHand();
        this.region('skills', reading.skills, nodes.skills, function (holder, skills) {
            skills.forEach(function (skill) { holder.appendChild(skillNode(skill)); });
        });
        var bar = reading.bar, barKey = JSON.stringify(bar);
        if (this.drawn.bar !== barKey) {
            this.drawn.bar = barKey;
            nodes.context.textContent = bar.context;
            nodes.flow.replaceChildren();
            bar.buttons.forEach(function (option) {
                var node = button(option.look === 'Pass' ? 'sk-pass' : 'sk-option', 'button', '');
                node.dataset.id = option.id;
                node.title = option.tip;
                if (option.card) {
                    var found = client.model.request.options.find(function (item) { return item.id === option.id; });
                    if (found) node.appendChild(cardNode(found.card, 'icon'));
                }
                node.appendChild(el('span', 'sk-option-text', option.text));
                node.classList.toggle('is-checked', option.checked);
                node.setAttribute('aria-pressed', option.checked ? 'true' : 'false');
                nodes.flow.appendChild(node);
            });
            nodes.flow.hidden = !bar.buttons.length;
            nodes.note.textContent = bar.note;
            nodes.note.hidden = !bar.note;
            nodes.end.hidden = !bar.end;
            nodes.cancel.hidden = !bar.cancel;
            nodes.cancel.disabled = !bar.cancelOn;
            nodes.cancel.title = bar.cancelTip;
            nodes.use.hidden = !bar.use;
            nodes.use.disabled = !bar.useOn;
            nodes.use.textContent = bar.word;
            nodes.use.title = bar.useTip;
            nodes.skip.hidden = !bar.skip;
        }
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
        this.drawnSize = this.layoutKey();
        this.inDraw = false;
    };

    /** Draw ``value`` into ``holder`` when it differs from what was drawn there last. */
    Page.prototype.region = function (name, value, holder, draw) {
        var key = JSON.stringify(value);
        if (this.drawn[name] === key) return;
        this.drawn[name] = key;
        holder.replaceChildren();
        draw(holder, value);
    };

    /** Whether the style sheet lays the table out in rows that wrap (a phone); on a desk the page places everything. */
    Page.prototype.flows = function () {
        return !!root.getComputedStyle && getComputedStyle(this.nodes.centre).getPropertyValue('--sk-table-flow').trim() === '1';
    };

    /** Whether the stage is too short to have the sentence over its cards and the targets under them. */
    Page.prototype.short = function () {
        return this.nodes.stage.classList.contains('is-short');
    };

    /** The size of a card on the stage, by the room there is (``Stage._size`` of the desktop page). */
    Page.prototype.stageSize = function () {
        var stage = this.nodes.stage, width = stage.clientWidth, height = stage.clientHeight, short = this.short();
        var room = short ? width : width - (width < 470 ? 134 : 0);       // the corner the piles stand in is kept clear
        var names = !short && height >= 270 ? ['wide', 'stage', 'mid', 'hand'] : ['stage', 'mid', 'hand'];
        if (short) return 'mini';
        var found = names.find(function (name) {
            return room >= CARD_SIZES[name][0] + 30 && height >= CARD_SIZES[name][1] + 90;
        });
        return found || 'mini';
    };

    /** What the table was drawn for: when the sizes it was laid out by change, it is drawn again. */
    Page.prototype.layoutKey = function () {
        var table = this.nodes.table, stage = this.nodes.stage;
        return [table.clientWidth, table.clientHeight, stage.clientWidth, stage.clientHeight, this.stageSize(), this.flows()].join(' ');
    };

    /** Place the seats' plates, the stage and the piles as the desktop page does (``TableView._relayout``), by the width
     * and the height the table has now: the seats in a column on each side of the stage, packed and centred -- the seat
     * after mine at the bottom of the left one -- one other seat over the middle, two one on each side, and on a table too
     * short for two seats over each other a row along the top with the piles at its right end.  On a phone the style
     * sheet lays them out in rows, and nothing is placed here. */
    Page.prototype.layoutTable = function () {
        var nodes = this.nodes, table = nodes.table, stage = nodes.stage, piles = nodes.piles;
        var plates = nodes.seats.children;
        if (this.flows()) {
            Array.prototype.forEach.call(plates, function (node) { node.style.cssText = ''; });
            stage.style.cssText = '';
            piles.style.cssText = '';
            stage.classList.remove('is-short');
            return;
        }
        var width = table.clientWidth, height = table.clientHeight, count = plates.length;
        if (!width || !height) return;
        var between = count === 2 || (count >= 3 && height >= TWO_ROWS), under = between ? 0 : PLATE[1] + 8;
        var places = [], index;
        if (count === 1) {
            places = [[Math.floor((width - PLATE[0]) / 2), 0]];
        } else if (count === 2) {
            var middle = Math.floor((height - PLATE[1]) / 2);
            places = [[0, middle], [width - PLATE[0], middle]];
        } else if (between) {
            // the seats after mine on the left, the first of them at the bottom; those before mine on the right, from the top
            var afterMe = Math.floor((count + 1) / 2), rest = count - afterMe;
            var leftTop = Math.floor((height - (afterMe * PLATE[1] + (afterMe - 1) * 8)) / 2);
            var rightTop = Math.floor((height - (rest * PLATE[1] + (rest - 1) * 8)) / 2);
            for (index = 0; index < count; index += 1) {
                places.push(index < afterMe ? [0, leftTop + (afterMe - 1 - index) * (PLATE[1] + 8)]
                                            : [width - PLATE[0], rightTop + (index - afterMe) * (PLATE[1] + 8)]);
            }
        } else {
            for (index = 0; index < count; index += 1) places.push([index * ACROSS, 0]);
        }
        for (index = 0; index < count; index += 1) {
            plates[index].style.left = places[index][0] + 'px';
            plates[index].style.top = places[index][1] + 'px';
        }
        var left = between ? ACROSS : 0, stageWidth = width - (between ? 2 * ACROSS : 0), stageHeight = height - under;
        var short = stageHeight < SHORT;
        stage.style.left = left + 'px';
        stage.style.top = under + 'px';
        stage.style.width = stageWidth + 'px';
        stage.style.height = stageHeight + 'px';
        stage.style.paddingRight = (!short && stageWidth < 470 ? 134 : 6) + 'px';   // the piles' corner is kept clear
        stage.classList.toggle('is-short', short);
        var x, y;
        if (under && count * ACROSS + PILES[0] <= width) {           // the right end of the row the seats stand in
            x = width - PILES[0] - 8;
            y = Math.floor((PLATE[1] - PILES[1]) / 2);
        } else {                                                     // a corner of the stage
            x = Math.max(left, left + stageWidth - 1 - PILES[0] - 8);
            y = Math.max(under, under + stageHeight - 1 - PILES[1] - 8);
        }
        piles.style.left = x + 'px';
        piles.style.top = y + 'px';
    };

    /** The cards of the hand in a row along the bottom, each under the next, the row centred and never wider than the
     * room there is (``HandView._relayout``); the strips grow narrower when the hand is long, down to ``--sk-hand-least``
     * -- and on a phone, where that is the least a finger reaches, the hand goes on in a second row.  A card that is not
     * the last of its row is drawn as the strip that shows of it. */
    Page.prototype.layoutHand = function () {
        var holder = this.nodes.hand, cards = holder.children, count = cards.length;
        if (!count) return;
        var style = root.getComputedStyle(holder);
        var cap = parseFloat(style.getPropertyValue('--sk-hand-cap')) || 36;
        var least = parseFloat(style.getPropertyValue('--sk-hand-least')) || 4;
        var width = Math.max(holder.clientWidth, 200), cardWidth = HAND[0];
        var step = count <= 1 ? Math.min(36, cap) : Math.min(cap, Math.max(least, (width - 12 - cardWidth) / (count - 1)));
        var perRow = Math.max(1, Math.floor((width - 12 - cardWidth) / step) + 1);
        var rows = Math.ceil(count / perRow);
        holder.style.height = ((rows - 1) * 130 + 128) + 'px';
        for (var index = 0; index < count; index += 1) {
            var row = Math.floor(index / perRow), inRow = index - row * perRow, inThis = Math.min(perRow, count - row * perRow);
            var left = Math.round((width - (cardWidth + step * (inThis - 1))) / 2);
            cards[index].style.left = Math.max(6, left + Math.round(inRow * step)) + 'px';
            cards[index].style.top = (row * 130 + (cards[index].classList.contains('is-chosen') ? 0 : 12)) + 'px';
            cards[index].classList.toggle('is-strip', inRow < inThis - 1);
        }
    };

    /** The table, the stage or the hand was made another size: all is placed again, and drawn again when what a card
     * or a seat shows depends on it. */
    Page.prototype.resized = function () {
        var client = this.client;
        if (this.inDraw || !client.model || client.screen !== 'game') return;
        this.layoutTable();
        this.layoutHand();
        if (this.layoutKey() !== this.drawnSize) this.drawGame();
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
