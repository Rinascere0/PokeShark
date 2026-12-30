/* The page of PokeShark in a browser: it draws the model the desktop page draws (tests/shark_views/ are samples
   of it) and answers the server.  Loaded by index.html of this directory when the game runs on its own
   (python serve.py) and by the lobby of Pokemon Battle Env, which finds it at /shark/shark.js and mounts it into
   a page of its own with PokeShark.mount(element, {ws, embedded, leave}).

   Three parts, each without the next: read(), readForm() and readCodex() say what the page shows (nothing here looks at
   an element, and tests/test_shark_client_js.py compares it with what the desktop page shows for the same models);
   Client decides what a click or the clock answers (it talks through the send it is given, and waits with the
   clock it is given); the rest draws a reading into the element and connects the WebSocket.

   The rules of what a click comes to -- which cards of the hand, which seats and which skills can be clicked, what
   the hint over the hand says, what the keys answer -- are written once in pokeshark/presenter.py for the desktop
   page; plan(), Choice() and the functions around them here are that one, function by function, and
   tests/test_shark_client_js.py holds this copy to it on the same models and the same clicks. */

(function (root) {
    'use strict';

    var VERSION = 1;
    var SPEEDS = [1, 2, 4];
    var SPECTATE_MS = 1100, AUTO_MS = 450, ARM_FOR = 3000, NOTE_FOR = 2600, BUBBLE_FOR = 900, KEEP_LOG = 1500;
    var PLAY = 'play', PROMPT = 'prompt', PRESENT = 'present', SPECTATE = 'spectate', PICK = 'pick';
    var TABLE = 'table';               // where a dragged card of the hand is let go on the middle of the table (presenter.TABLE)
    var RESPONSES = ['flash', 'kill', 'negate', 'peach'];
    /* the categories of the options that answer by playing a card -- a 闪 for a 杀, a 杀 for a 决斗, a 无懈可击, a 桃 (what
       RESPONSES of engine/skills/rules.py names; presenter.RESPONSES) --: what a drag of the hand answers in a prompt of these
       (2026-12-26, the user's word: 响应出牌（如响应杀出闪，响应决斗出杀），也加上拖动功能。拖到牌桌松开即为打出).  A prompt of
       cost -- 弃置, give, show -- is answered in the hand by the click and the key that confirms, as it was */
    var CARD_SIZES = {hand: [104, 146], small: [92, 129], mini: [52, 74], mid: [84, 118], stage: [104, 146], wide: [128, 180]};
    /* a card of the hand is as large as one on the stage (until 2026-12-11 it was 78 x 110: the user's UI review asked for
       larger cards, whole while they fit) */
    var PLAYED = ['flash', 'kill', 'negate', 'peach'];
    var PLAYING = '出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。';
    var SEVERAL = '（可以多选：选好以后点「{}」）';
    var EXACTLY = ['（要选{0}张，选好以后点「{1}」）', '（要选{0}名角色，选好以后点「{1}」）', '（要选{0}项，选好以后点「{1}」）'];
    var OR_A_SEAT = '，或先点一个角色';
    var ONE_SEAT_MORE = '：再点一名角色';
    var WAITING = '等待中…';
    var WATCHING = '你已经阵亡，正在观战。';
    var OVER = '对局结束。';
    /* the hint by the keys and the line under it (presenter.py): a short line by the state of the game -- what to do
       next --, and what is chosen or what the prompt says of it under it; ``context`` stays the whole sentence */
    var HINT_PLAY = '请选择要使用的手牌或技能', HINT_SKILL_SEATS = '请选择【{}】的目标', HINT_CARD_SEATS = '请选择{}的目标';
    var HINT_READY = '已选{}{}', HINT_MORE_CARDS = '已选{}：再点一张手牌和它一起用', HINT_USE = '点「使用」';
    var HINT_OR_SEAT = '，或先点一个角色', HINT_CHANGE_SEAT = '，或换一名角色', HINT_ANOTHER_SEAT = '再点一名角色';
    var HINT_CLICK_SEATS = '点{}', HINT_ONE_MORE_SEAT = '，或再点一名角色', HINT_WAITING = '{}的{}';
    var HINT_CHANGE_CARD = '，或换一张牌', HINT_CHANGE_ITEM = '，或换一项', HINT_ONE_MORE_CARD = '，或再点一张牌';
    // what the set-up says under the row of the heroes while 随机武将 stands in the list -- the same sentence the
    // desktop page writes (ui/setup_panel.py, ``DRAWN_NOTE``): the drawn hero asks the pick of heroes (2026-12-29,
    // the user's word: 取消选将按钮，其效果由"随机武将"条目继承)
    var DRAWN_NOTE = '随机武将：开局按模式抽候选武将，你和电脑各选一名（身份局先抽身份再选，主公先选，并额外抽3个传说宝可梦）。';
    // what a place of a 段 says of taking another, or one more, by what it chooses (presenter.CHANGE_OF_SORT / MORE_OF_SORT)
    var CHANGE_OF_SORT = {seats: HINT_CHANGE_SEAT, cards: HINT_CHANGE_CARD, one: HINT_CHANGE_ITEM},
        MORE_OF_SORT = {seats: HINT_ONE_MORE_SEAT, cards: HINT_ONE_MORE_CARD, one: ''};
    var LOG_TITLE = '对战记录', LOG_LEVELS = ['战斗', '全部'];
    /* the two levels of the log (the user's UI review of 2026-12-11): 0 the battle -- cards played, damage, healing,
       equipment, skills --, 1 everything the rules say; the rules have no third, more detailed level */
    var SPRITE_ALIASES = {porygonz: 'porygon-z', landorus: 'landorus-therian', hooh: 'ho-oh'};
    /* the heroes of the wild kingdom whose sprite the host keeps under another name (ui/seat.py): 土地云 here is
       the therian form -- the assets keep the incarnate form under the bare name --; 凤王 is Ho-Oh in the assets */
    var NO_CUE = '对局开始';
    var GAP = '\u3000';             // the full-width space the page writes between two things
    /* between the number of a turn and whose it was, over the lines of a turn in the log: the desktop page writes it into rich
     * text, and Qt folds a full-width space there into a plain one (ui/panels.py, ``_head``) -- so both pages write these two */
    var HEAD_GAP = '\u00a0 ';
    var WENT_AWAY = '和服务器的连接断了；请刷新页面。';
    var OTHER_VERSION = '页面和服务器不是同一个版本；请刷新页面。';
    var HEARTBEAT_MS = 30000;
    /** How often the page says to the server that it is still there (2026-12-29, the user's word: 有一小会没有操作，就显示
     *  断连了): a message of its own every so often, answered by the server's pong.  The traffic of it keeps the way the
     *  page and the server talk open where it would be cut while both are silent -- a router or a firewall drops a
     *  connection nothing crosses for a while, and the server then gives the page up for gone --, and the server keeps
     *  its own reckoning of the pages that stopped answering (``serve.py``, ``IDLE_SECONDS``): a page that is heard is
     *  kept, one that is not is dropped, so nothing is held for ever.  ``HEARTBEATS_GONE``: how many such words may go
     *  by with nothing heard back before the page says the connection is gone (a tab held in the background sends its
     *  words sparsely -- throttled --, so only the words SENT without an answer are counted, never the time alone). */
    var HEARTBEATS_GONE = 3;
    var TIPS = {
        auto: '让电脑替你出牌，直到你再点一次',
        simple: '简易版：牌面不画图，只写字；点一下换回来',
        resign: '认输：这一局按你输了记',
        leave: '离开这一局；没有打完的一局不记录',
        again: '同样的设置，另起一局',
        back: '回到开局的页面，换模式、武将或身份',
        full: '全屏显示：再点一次回到窗口',
        log: '收起或展开右边的对战记录',
        settings: '这一局的设置',
        shut: '收起对战记录',
        open: '展开对战记录',
        battle: '只列出出牌、伤害、回复、装备和技能',
        everything: '列出规则说的每一句'
    };
    var SETTINGS = ('mode', 'difficulty', 'hero', 'identity', 'pool', 'pick', 'speed', 'marks').split(' ');
    var AUTO = 'auto', MANUAL = 'manual';
    /** The two ways a page marks the identities it cannot see (presenter.AUTO and presenter.MANUAL, 2026-12-29, the user's word:
     *  标记身份（可选自动 或 手动）): by what is inferred of a seat from what was done in public, read again at every model, or by
     *  what the player says of it.  A mark is for the eye alone: nothing of the game reads it. */
    var MARK_TIP = '点一下，在身份牌旁边选一个身份标上（只是给自己看的记号）';
    var BELIEFS = '电脑的判断：';
    var SETTINGS_WORD = '设置';
    /** The word of the option that clears a mark where a model written before there were settings of a game has none (the model's is
     *  ``marks.none``: presenter.NONE). */
    var NO_MARK = '???';

    // -- what the model says ----------------------------------------------------------------------------------------

    function requestOf(model) {
        return model ? model.request : null;
    }

    function waitsForPerson(model) {
        var request = requestOf(model);
        // the hero of the pick of heroes (选将, ``engine/draft.py``) is the person's to answer as well
        return !!request && (request.kind === PLAY || request.kind === PROMPT || request.kind === PICK)
            && request.seat === model.me;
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

    /** The seat ``id`` of the model: my own, or one of the others (null where the model has none). */
    function seatOf(model, id) {
        if (model.me === id) return mine(model);
        for (var index = 0; index < model.seats.length; index += 1) {
            if (model.seats[index].id === id) return model.seats[index];
        }
        return null;
    }

    function rankOf(card) {
        return card.rank ? String(card.rank) : '';
    }

    var SIGNS = {spades: '♠', hearts: '♥', clubs: '♣', diamonds: '♦'};
    /** How a page writes the suit of a card in a sentence: its sign, never its word (presenter.SUIT_SIGNS). */
    function signOf(suit) {
        return SIGNS[suit] || '';
    }

    function pointOf(card) {
        return signOf(card.suit) + rankOf(card);
    }

    function tooltipOfCard(card) {
        if (!card) return '';
        var head = (card.name + '\u3000' + pointOf(card)).replace(/\s+$/, '');
        return head + (card.text ? '\n' + card.text : '');
    }

    function cardWords(card) {
        var point = pointOf(card);
        return card.name + (point ? '（' + point + '）' : '') + (card.text ? '：' + card.text : '');
    }

    /** How sure the automatic mark of a seat is, in words: nothing where the model says nothing of it. */
    function sureWords(sure) {
        return sure === undefined || sure === null ? '' : ' ' + Math.round(sure * 100) + '%';
    }

    /** What a mark of identity says in the line of a seat (``mark_words`` of ui/seat.py): by the player's hand it is the mark, by the
     *  automatic way a guess -- the word of the role and how sure it is. */
    function markWords(mark) {
        return mark.how === MANUAL ? '标记：' + mark.name : '推测：' + mark.name + sureWords(mark.sure);
    }

    /** What is believed of a seat by the automatic marks of identity (``beliefs`` of the model), the likeliest role first; nothing
     *  where the model says nothing of it. */
    function beliefsWords(beliefs) {
        return beliefs && beliefs.length ? BELIEFS + beliefs.map(function (item) { return item.name + sureWords(item.sure); }).join('\u3000') : '';
    }

    /** What a seat says when the mouse rests on its plate (``tooltip_of`` of ui/seat.py): its hero, its vigour and its
     * cards, its skills, its equipment and its judgement area -- and, at the end, the chips of it that say more than
     * their word (a pile's cards).  A mark of identity stands where the role of a seat whose role is known does, and what the
     *  automatic way believes of the seat is the last line. */
    function tooltipOfSeat(seat) {
        var hero = seat.hero, mark = seat.mark || null;
        var lines = [hero.name + '\u3000' + hero.kingdom_name + (hero.region ? '\u3000' + hero.region : '')
                     + (seat.role_name ? '\u3000' + seat.role_name : mark ? '\u3000' + markWords(mark) : ''),
                     '体力 ' + seat.hp + '/' + seat.max_hp + (seat.armour ? '\u3000护甲 ' + seat.armour : '') + '\u3000手牌 ' + seat.hand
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
        // what the skills of the wild kingdom left on the seat: the chips that say more than their word (a pile's cards)
        // -- unless what a chip says begins with its own word (an environment set over the seat, the pack 万象天境:
        // 撒菱（…放置，剩余2个回合）：…), as ``tooltip_of`` of ui/seat.py writes it
        var told = (seat.chips || []).filter(function (chip) { return chip.tip && chip.tip !== chip.name; });
        if (told.length) lines.push(told.map(function (chip) { return chip.tip.indexOf(chip.name) === 0 ? chip.tip : chip.name + '：' + chip.tip; }).join('\n'));
        var believed = beliefsWords(seat.beliefs);
        if (believed) lines.push(believed);
        return lines.join('\n');
    }

    /** What the key of the speed says: the speed the page has, and which one a click goes on to (the one key of
     *  2026-12-18 took the place of the three: 1x, 2x and 4x). */
    function speedTip(speed) {
        var after = SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length];
        return '速度 ' + speed + '×：每个动作停多久再往下走' + (after !== speed ? '；点一下换成 ' + after + '×' : '');
    }

    function actionWords(action) {
        return action.label + (action.target_names.length ? '\u3000→ ' + action.target_names.join('、') : '');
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
    function howMany(request, word) {
        // the note at the end of what a prompt says about how it is answered (how_many of presenter.py): nothing for one
        // answer; SEVERAL; or, where it takes exactly as many as its least AND may be declined (a cost of exactly two:
        // 冰魄, 突袭), EXACTLY -- the key that confirms stays dark for fewer, and the way out is 取消
        if (request.max <= 1) return '';
        if (request.min === request.max && declineOf(request) !== null) {
            var answers = request.options.filter(function (option) { return option.category !== 'pass'; });
            var kind = answers.length && answers.every(function (option) { return !!option.card; }) ? 0
                : answers.length && answers.every(function (option) { return !!option.seat; }) ? 1 : 2;
            return EXACTLY[kind].replace('{0}', request.min).replace('{1}', word);
        }
        return SEVERAL.replace('{}', word);
    }

    function yesOf(request) {
        if (!request || request.kind !== PROMPT || request.options.length !== 2) return null;
        var first = request.options[0], second = request.options[1];
        if (first.category === 'pass' && second.category !== 'pass' && !second.card) return second;
        if (second.category === 'pass' && first.category !== 'pass' && !first.card) return first;
        return null;
    }

    /** What the key that confirms says (presenter.confirmWord): 使用 in the play phase, and in a prompt whose answers play a
     * card of the hand in answer to another (闪, 无懈可击, 桃) or whose answers are all to pass or to use; 弃置 when what is
     * chosen is thrown away (the discard phase, 制衡); 确定 for any other choice. */
    function confirmWord(request) {
        if (request.kind === PLAY) return '使用';
        var thrown = request.options.length > 0, played = false, usable = true;
        request.options.forEach(function (option) {
            if (PLAYED.indexOf(option.category) >= 0) played = true;
            if (option.category !== 'pass' && option.category !== 'discard') thrown = false;
            if (option.category !== 'pass' && option.category !== 'use') usable = false;
        });
        if (thrown) return '弃置';
        return played || usable ? '使用' : '确定';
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

    /** One skill of the region (``skillsShown``) as it stands now (presenter._skill_entry). */
    function skillEntry(model, choice, skill) {
        var request = model.request || null, me = mine(model);
        var spent = !!skill.spent;
        var entry = {id: skill.id, name: skill.name, text: skill.text, lord: !!skill.lord, locked: !!skill.locked, kind: 'tag',
                     on: false, active: false, option: null, hint: '', tip: '',
                     // ``tag``: the word written beside the name (锁定技, 已用, 限定技, 觉醒技, 获得; the model says it of the skill);
                     // ``spent``: a limited skill that was used or an awaken one that happened -- a tag, never a button again;
                     // ``sk_kind``: what the data says the skill is -- a page tells the kind by the border (2026-12-18)
                     tag: skill.tag || '', spent: spent,
                     sk_kind: skill.kind || 'common', gained: !!skill.gained};
        var lord = !!model.identities && me.role === 'lord';
        if (!skill.locked && !spent && !(skill.lord && !lord)) {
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
                                                         text: card ? card.text : first.skill_text, lord: false, locked: false, kind: 'common'}));
            });
        }
        return entries;
    }

    /** The actions of a play that are chosen among now: those of the skill that was chosen; or, with no skill, what
     * can be done without one -- unless nothing can be done with the cards that are down but by a skill. */
    var PLAIN_KIND_OF = {kill: 'sha', tao: 'tao', jiu: 'jiu'};
    /** The kind a plain action of the play phase is of, by the head of its id (王牌's menu, 2026-12-23). */
    var KIND_ORDER = ['sha_fire', 'sha_thunder', 'sha', 'jiu', 'tao'];
    /** The menu's order: the user's list (火杀 雷杀 杀 酒 桃). */
    function ownKindOf(model, wanted) {
        var actions = (model.request || {}).actions || [];
        for (var i = 0; i < actions.length; i += 1) {
            if (!actions[i].skill && !actions[i].choice && sameSet(cardsOf(actions[i]), wanted)) {
                return PLAIN_KIND_OF[actions[i].id.split(':')[1]] || null;
            }
        }
        return null;
    }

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
        this.order = null;                 // the tray that arranges (观星): every card, those on top first
        this.split = 0;                    // ... and how many of them are on top
        this.mark = null;                  // the card of it that was clicked and waits for the one it swaps with
        this.note = null;                  // the tray of a seat's slots: the card clicked in the area chosen
        this.asKind = null;                // the kind a menu of kinds picked for the cards chosen (王牌)
    };

    Choice.prototype.data = function () {
        return {asked: this.asked, cards: this.cards.slice(), skill: this.skill, by_skill: this.by_skill,
                targets: this.targets.slice(), chosen: this.chosen.slice(), default: this.default,
                as_kind: this.asKind};
    };

    /** Another choice with the same fields, its lists of its own: what a dragged card would come to is tried on one
     *  (``dragOf``), and the choice itself is touched only where the card is let go somewhere it can be used
     *  (``Client.prototype.dropCard``). */
    Choice.prototype.copy = function () {
        var made = new Choice();
        made.asked = this.asked;
        made.cards = this.cards.slice();
        made.skill = this.skill;
        made.by_skill = this.by_skill;
        made.targets = this.targets.slice();
        made.chosen = this.chosen.slice();
        made.default = this.default;
        made.order = this.order === null ? null : this.order.slice();
        made.split = this.split;
        made.mark = this.mark;
        made.note = this.note;
        made.asKind = this.asKind;
        return made;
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
        var view = {asked: waitsForPerson(model), context: '', hint: '', detail: '', buttons: [], word: '使用', use: false,
                    useOn: false, useTip: '', cancel: false, cancelOn: false, cancelTip: '', end: false, skip: false, answer: null,
                    decline: null, targetable: [], targeted: [], skills: [], clickable: [], dim: [], loans: [], tray: null,
                    queue: []};
        view.skills = model.seats ? skillsShown(model, choice) : [];
        if (isOver(model)) {
            view.context = view.hint = OVER;
        } else if (!request) {
            view.context = view.hint = WAITING;
        } else if (!view.asked) {
            if (spectating(model)) {
                view.context = view.hint = WATCHING;
                view.skip = true;
            } else {
                view.context = model.current_name + '　' + model.phase_name + (model.stage.text ? '：' + model.stage.text : '');
                view.hint = HINT_WAITING.replace('{}', model.current_name).replace('{}', model.phase_name);
                // what is chosen's line says what is shown: for a loss the sentence the rules said, for the cue's word is only
                // how much was lost (ui/presenter.py, ``plan``)
                view.detail = (model.stage.damage && model.stage.line) || model.stage.text || '';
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
        if (choice.asKind !== null) {
            // the menu picked a kind: only the actions of that kind are chosen among now (王牌, 2026-12-23; the
            // 重铸 beside a weather's or a terrain's own use, 2026-12-27 -- the kind of a plain action is what its
            // id says where no map has it)
            scope = scope.filter(function (action) {
                return action.choice === choice.asKind
                    || (!action.skill && !action.choice
                        && (PLAIN_KIND_OF[action.id.split(':')[1]] === choice.asKind
                            || action.id.split(':')[1] === choice.asKind));
            });
        }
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
        var everySeat = seatsOf(offering);
        choice.targets = choice.targets.filter(function (seatId) { return everySeat.indexOf(seatId) >= 0; });
        var targetable = everySeat;
        var multi = offering.length ? Math.max.apply(null, offering.map(function (action) { return action.most || 1; })) : 1;
        if (choice.targets.length && !aimedAt(offering, choice.targets).length && multi <= 1) {
            // a seat is chosen already and the choice is not a whole action: what is left to click is a seat that completes
            // an action with what is chosen -- an action that names two seats (借刀杀人: who holds the weapon, then whom its
            // 杀 is aimed at; 离间) is not completed by any seat the cards could name, only by one that pairs with the first
            // (2026-12-11: until then every seat stayed outlined, and one that did not pair began the choice again).  Once
            // the choice is whole every seat is outlined again: another one clicked begins the choice again, as before
            // -- presenter._plan_play
            targetable = seatsOf(offering.filter(function (action) {
                return choice.targets.every(function (seatId) { return action.targets.indexOf(seatId) >= 0; });
            }));
        } else if (choice.targets.length && multi > 1) {
            // a use that names several seats: every seat stays clickable while more may join (2026-12-17)
            targetable = choice.targets.length < multi ? everySeat : choice.targets.slice();
        }
        var multi = offering.length ? Math.max.apply(null, offering.map(function (action) { return action.most || 1; })) : 1;
        var theOne = aimedAt(offering, choice.targets)[0] || null;            // one action at the most
        if (theOne === null && multi > 1 && choice.targets.length) {
            theOne = offering.find(function (action) {
                return action.targets.length && action.targets[0] === choice.targets[0];
            }) || null;
        }
        if (theOne !== null && multi > 1) view.answer = {type: 'action', id: theOne.id, targets: choice.targets.slice()};
        else view.answer = theOne ? {type: 'action', id: theOne.id} : null;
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
        // the hint and the line under it (presenter._plan_play): what to do next by what is chosen
        var ready = function (after) { return HINT_READY.replace('{}', what).replace('{}', after); };
        if (skill !== null && !takesCards) {
            view.context = choice.targets.length ? lead + '→ ' + whom : lead + '点要指定的角色';
            view.hint = HINT_SKILL_SEATS.replace('{}', skill.name);
            view.detail = choice.targets.length ? '已选 ' + whom : '';
        } else if (!choice.cards.length) {
            view.context = skill ? lead + skill.hint : PLAYING;
            view.hint = HINT_PLAY;
            view.detail = skill ? lead + skill.hint : '';
        } else if (choice.targets.length && !theOne) {                        // one of two seats chosen
            view.context = lead + '已选' + what + '→ ' + whom + ONE_SEAT_MORE;
            view.hint = ready('→ ' + whom);
            view.detail = HINT_ANOTHER_SEAT;
        } else if (choice.targets.length) {
            view.context = lead + '已选' + what + '→ ' + whom;
            view.hint = ready('→ ' + whom);
            view.detail = HINT_USE + (targetable.length ? HINT_CHANGE_SEAT : '');
        } else if (!offering.length) {
            view.context = lead + '已选' + what + '：再点一张手牌和它一起用';
            view.hint = HINT_MORE_CARDS.replace('{}', what);
            view.detail = '';
        } else if (theOne) {
            view.context = lead + '已选' + what + '：点「使用」' + (targetable.length ? OR_A_SEAT : '');
            view.hint = ready('');
            view.detail = HINT_USE + (targetable.length ? HINT_OR_SEAT : '');
        } else {
            view.context = lead + '已选' + what + '：点' + seatWords(seatsNeeded(offering));
            view.hint = HINT_CARD_SEATS.replace('{}', what);
            view.detail = HINT_CLICK_SEATS.replace('{}', seatWords(seatsNeeded(offering)));
        }
        // a skill and the cards chosen that several kinds answer offer the menu of them (王牌, 2026-12-23,
        // the user's word: 点哪个变哪个 -- nothing is answered while it stands): the card's own use among
        // them.  The menu is the skill's question: it stands only where the skill itself turns the cards into
        // several kinds (2026-12-26, the user's word: 舞步's one conversion asks no 当作哪种牌 -- its card
        // goes to the seats as the conversion; the card's own use is had without the skill)
        var menu = [];
        if (choice.skill !== null && choice.asKind === null && !choice.targets.length && choice.cards.length) {
            var kinds = {};
            scope.forEach(function (action) {
                if (!sameSet(cardsOf(action), choice.cards)) return;
                var kindId = action.choice || PLAIN_KIND_OF[action.id.split(':')[1]];
                if (kindId && kinds[kindId] === undefined) kinds[kindId] = action.label.replace('使用', '');
            });
            if (Object.keys(kinds).length >= 2) {          // the skill turns the cards into several: which of them
                every.forEach(function (action) {
                    if (action.skill || !sameSet(cardsOf(action), choice.cards)) return;
                    var kindId = action.choice || PLAIN_KIND_OF[action.id.split(':')[1]];
                    if (kindId && kinds[kindId] === undefined) kinds[kindId] = action.label.replace('使用', '');
                });
            }
            var names = Object.keys(kinds);
            if (names.length >= 2) {
                names.sort(function (one, two) {
                    return (KIND_ORDER.indexOf(one) < 0 ? 99 : KIND_ORDER.indexOf(one))
                         - (KIND_ORDER.indexOf(two) < 0 ? 99 : KIND_ORDER.indexOf(two));
                });
                menu = names.map(function (kindId) {
                    return {id: 'as_kind:' + kindId, text: kinds[kindId], card: null, look: '', checked: false, tip: ''};
                });
                view.buttons = menu;
                view.answer = null; view.useOn = false; view.targetable = []; view.targeted = [];
                view.hint = '选择当作哪种牌';
                view.detail = menu.map(function (item) { return item.text; }).join('、');
            }
        } else if (choice.skill === null && choice.asKind === null && !choice.targets.length && choice.cards.length) {
            // the card's own two ways that no seat tells apart -- the use of a weather or a terrain beside its
            // 重铸 (2026-12-27, the user's word: 所有环境牌均可重铸): the menu of them stands, 点哪个算哪个.  Where
            // a seat tells them apart -- the 铁索连环's recast, a hazard's or an aura's -- no menu stands: 使用
            // with nothing chosen is the recast, as it always was (presenter._plan_play)
            var plainKinds = {};
            scope.forEach(function (action) {
                if (action.skill || action.targets.length || !sameSet(cardsOf(action), choice.cards)) return;
                var head = action.id.split(':')[1];
                var kindId = action.choice || PLAIN_KIND_OF[head] || head;
                if (plainKinds[kindId] === undefined) plainKinds[kindId] = action.label.replace('使用', '');
            });
            var plainNames = Object.keys(plainKinds);
            if (plainNames.length >= 2) {
                menu = plainNames.map(function (kindId) {
                    return {id: 'as_kind:' + kindId, text: plainKinds[kindId], card: null, look: '', checked: false, tip: ''};
                });
                view.buttons = menu;
                view.answer = null; view.useOn = false; view.targetable = []; view.targeted = [];
                view.hint = '选择当作哪种牌';
                view.detail = menu.map(function (item) { return item.text; }).join('、');
            }
        }
    }

    // -- a 段 -------------------------------------------------------------------------------------------------
    //
    // What a person chooses between two effects of a skill is one question with ONE 确定 and 取消 for the whole (the
    // user's word of 2026-12-21; engine/segments.py): its places in the order the skill's text puts them, each lighting
    // what may be chosen in it after the way the places before were filled.  How a click comes to it is said here as
    // presenter.py says it (segmentOf, segmentWhere, segmentPick, _segmentWords).

    /** The places of a 段, in their order; null where the request is not one (presenter.segmentOf).  Each says what it
     * asks (kind, title, message, least, most) and ``after``: what may be chosen in it after each way the places before
     * were filled. */
    function segmentOf(request) {
        if (!request || request.kind !== PROMPT) return null;
        return (request.context || {}).segment || null;
    }

    /** The places of the 段 that settles a 过河拆桥, a 顺手牵羊, or one discard of the 寒冰剑
     * (presenter.SETTLEMENT_PROMPTS). */
    var SETTLEMENT_PROMPTS = ["dismantle_area", "steal_area", "dismantle_visible_card", "steal_visible_card",
                              "card_choice_area", "card_choice_visible_card"];

    /** Whether the 段 of ``request`` is a settlement -- a 过河拆桥, a 顺手牵羊, or one discard of the 寒冰剑:
     * every place of it is a pick of the thing acting (presenter.settling_segment). */
    function settlingSegment(request) {
        var told = segmentOf(request);
        if (!told || !told.length) return false;
        return told.every(function (place) { return SETTLEMENT_PROMPTS.indexOf(place.kind) >= 0; });
    }

    /** The way the places before one were filled, as its ``after`` names it. */
    function segmentKey(picks) {
        var ids = [];
        picks.forEach(function (here) { here.forEach(function (optionId) { ids.push(optionId); }); });
        ids.sort();
        return ids.length ? ids.join(' ') : '*';
    }

    /** What a place offers after ``picks``; null (or undefined) where it is not on that way. */
    function segmentOffered(place, picks) {
        var key = segmentKey(picks), after = place.after;
        return after[key] !== undefined ? after[key] : after['*'];
    }

    /** Where a 段 stands for what is down (presenter.segment_where): ``picks`` what is chosen in each place -- an
     * entry for every place, empty where the place is not on the way the 段 went --, ``at`` the place chosen in now
     * (the first ON THE WAY with fewer than it takes; null: every place is satisfied), ``open`` the options that can
     * be clicked now and the place each is chosen in, ``left`` what is down that no place takes on the way the 段
     * went. */
    function segmentWhere(request, chosen) {
        var told = segmentOf(request) || [], picks = [], rest = chosen.slice(), at = null, open = {};
        told.forEach(function (place) {
            var offered = segmentOffered(place, picks), here;
            if (offered === null || offered === undefined) {
                picks.push([]);                       // the place is not on that way: nothing is chosen in it
                return;
            }
            if (at !== null) return;
            here = rest.filter(function (optionId) { return offered.indexOf(optionId) >= 0; });
            picks.push(here);
            rest = rest.filter(function (optionId) { return here.indexOf(optionId) < 0; });
        });
        told.forEach(function (place, k) {
            var way = picks.slice(0, k);
            if (at === null && segmentOffered(place, way) != null && picks[k].length < place.least) at = k;
        });
        picks.forEach(function (here, k) {
            if (at !== null && k > at) return;
            (segmentOffered(told[k], picks.slice(0, k)) || []).forEach(function (optionId) {
                if (here.indexOf(optionId) >= 0 || here.length < told[k].most || told[k].most === 1) {
                    if (open[optionId] === undefined) open[optionId] = k;
                }
            });
        });
        return {picks: picks, at: at, open: open, left: rest};
    }

    /** What is down in a 段 that its places take on the way it went (presenter.segment_kept). */
    function segmentKept(request, chosen) {
        return chosen.filter(function (optionId) { return segmentWhere(request, chosen).left.indexOf(optionId) < 0; });
    }

    /** A 段: an option was clicked (presenter.segment_pick).  It goes down in its place, or comes up; a place that takes
     * one has the click in place of what was down in it, and one that takes several keeps what is down until it has that
     * many.  Nothing is answered at once: 确定 sends the whole. */
    function segmentPick(request, choice, optionId) {
        var told = segmentOf(request), where = segmentWhere(request, choice.chosen), here, at;
        if (where.open[optionId] === undefined) return;
        at = where.open[optionId];
        here = where.picks[at];
        if (choice.chosen.indexOf(optionId) >= 0) {
            choice.chosen.splice(choice.chosen.indexOf(optionId), 1);
        } else {
            if (here.length && here.length >= Math.max(1, told[at].most)) choice.chosen.splice(choice.chosen.indexOf(here[0]), 1);
            choice.chosen.push(optionId);
        }
        choice.chosen = segmentKept(request, choice.chosen);
        if (choice.default !== null && choice.chosen.indexOf(choice.default) < 0) choice.default = null;
    }

    /** What a place of a 段 says on the way the places before it were filled (presenter.segment_says); ``message``
     * where it says the same on every way. */
    function segmentSays(place, picks) {
        var says = place.says || {}, said = says[segmentKey(picks)];
        return said !== undefined ? said : place.message;
    }

    /** What the page says of a 段 and whether 确定 answers (presenter._segment_words). */
    /** The options of a 段 that carry a card, on the way the 段 goes -- those chosen now; where none is, those its places
     * may still offer after what was chosen (the ways of ``after`` whose picks include what is down).  The key that confirms
     * says 使用 or 弃置 by them, and 确定 where the way takes no card (presenter.segment_cards). */
    function segmentCards(request, told, where, choice) {
        var chosen = request.options.filter(function (option) {
            return !!option.card && choice.chosen.indexOf(option.id) >= 0;
        });
        if (chosen.length) return chosen;
        var found = {};
        told.forEach(function (place, k) {
            var before = {};
            where.picks.slice(0, k).forEach(function (here) {
                here.forEach(function (optionId) { before[optionId] = true; });
            });
            Object.keys(place.after).forEach(function (way) {
                var offered = place.after[way];
                var onWay = way === '*' || Object.keys(before).every(function (optionId) {      // every way while nothing is down
                    return way.split(' ').indexOf(optionId) >= 0;
                });
                if (offered && onWay) offered.forEach(function (optionId) { found[optionId] = true; });
            });
        });
        return request.options.filter(function (option) { return !!option.card && found[option.id]; });
    }

    function segmentWords(model, request, told, where, choice, view) {
        var byId = {}, names = {}, seats = namesOf(model);
        var soFar, lead = '【' + request.title + '】', last, more, parts = [];
        function asks(place, before) {
            // what the place offers, as the request carries it: the note says 要选N张 where it takes exactly N (the
            // 段's 取消 is the way out of its places), 要选N项 where what it takes is neither card nor seat
            var offered = {}, ids = [];
            Object.keys(place.after).forEach(function (way) {
                (place.after[way] || []).forEach(function (optionId) { offered[optionId] = true; });
            });
            var options = [{category: 'pass'}].concat(request.options.filter(function (option) { return offered[option.id]; }));
            return segmentSays(place, before) + howMany({min: place.least, max: place.most, options: options}, view.word);
        }
        function lastReal() {
            var found = 0;
            told.forEach(function (place, k) {
                if (segmentOffered(place, where.picks.slice(0, k)) != null) found = k;
            });
            return found;
        }
        request.options.forEach(function (option) { byId[option.id] = option; });
        model.hand.concat(view.loans).forEach(function (card) { names[card.id] = card.name; });
        request.options.forEach(function (option) {             // a card neither in the hand nor on loan: 戏法's slot takes one of theirs
            if (option.card) names[option.card.id] = option.card.name;
        });
        where.picks.forEach(function (here, k) {
            var bySeat = false, words = [];
            if (!here.length || segmentOffered(told[k], where.picks.slice(0, k)) == null) return;
            here.forEach(function (optionId) {
                var entry = byId[optionId];
                if (entry.card) words.push('【' + names[entry.card.id] + '】');
                else if (entry.seat != null) {
                    bySeat = true;
                    words.push(seats[entry.seat] !== undefined ? seats[entry.seat] : entry.seat);
                } else words.push(entry.words || entry.label);
            });
            parts.push(bySeat ? words.join('、') : words.join(''));
        });
        soFar = parts.join('→ ');                                       // 【杀】→ 关羽, or 弃置一张牌→ 【杀】→ 关羽
        if (!choice.chosen.length) {
            view.context = [request.title, asks(told[0], [])].filter(Boolean).join('　');
            view.hint = request.title;                        // what it asks is the skill's name; under it what the place says
            view.detail = asks(told[0], []);
        } else if (where.at === null) {
            view.context = lead + '已选' + soFar;
            view.hint = '已选' + soFar;
            last = lastReal();
            more = Object.keys(where.open).filter(function (optionId) {
                return where.open[optionId] === last && where.picks[last].indexOf(optionId) < 0;
            });
            view.detail = '点「' + view['word'] + '」' + (!more.length ? '' :
                (told[last].most === 1 ? CHANGE_OF_SORT[told[last].sort] || HINT_CHANGE_SEAT
                                       : MORE_OF_SORT[told[last].sort] || HINT_ONE_MORE_SEAT));
        } else {
            view.context = lead + '已选' + soFar + '：' + asks(told[where.at], where.picks.slice(0, where.at));
            view.hint = '已选' + soFar;
            view.detail = asks(told[where.at], where.picks.slice(0, where.at));
        }
        // the key that confirms answers once every place has what it takes; 取消 is the whole 段 not used, at any step
        view.useOn = where.at === null;
        view.answer = view.useOn ? {type: 'choice', ids: choice.chosen.slice()} : null;
        view.useTip = view.useOn ? choice.chosen.map(function (optionId) { return byId[optionId].words; }).join('；') : '';
        // the cards of the hand that cannot be clicked now are dimmed: those that are no answer, and those of a place that is full
        view.dim = model.hand.filter(function (card) { return where.open[card.option] === undefined; }).map(function (card) { return card.id; });
    }

    function planPrompt(model, choice, view) {
        var request = model.request;
        var told = segmentOf(request), where = null;
        if (told === null) {
            var ids = request.options.map(function (option) { return option.id; });
            choice.chosen = choice.chosen.filter(function (optionId) { return ids.indexOf(optionId) >= 0; });
        } else {
            choice.chosen = segmentKept(request, choice.chosen);             // a 段: what no longer fits the way it went is dropped
            where = segmentWhere(request, choice.chosen);
        }
        if (choice.default !== null && choice.chosen.indexOf(choice.default) < 0) {
            choice.default = null;                                            // the player took it up, or put another in its place
        }
        var inHand = {}, ofHand = {}, seats = {}, held = {}, labels = {};
        model.hand.forEach(function (card) {
            if (card.option) inHand[card.option] = card.id;
            ofHand[card.id] = true;
        });
        // the answer that is a seat is clicked on the plate of that seat, the person's own included (2026-12-12, the user's
        // sixth list: until then the person's own seat was a button on the line)
        model.seats.forEach(function (seat) {
            seats[seat.id] = true;
        });
        view.skills.forEach(function (entry) {
            if (entry.option) held[entry.option] = true;
        });
        request.options.forEach(function (option) { labels[option.id] = option.words; });   // a suit as its sign, never its word
        var decline = declineOf(request), inTray = {};
        if (told !== null) {
            // what the key that confirms says by the cards the 段 uses on the way it goes (使用 where they are used, 弃置
            // where they are thrown away; segmentCards): the seats say nothing of it, and 确定 where the way takes no card
            var used = segmentCards(request, told, where, choice);
            view.word = used.length ? confirmWord(Object.assign({}, request, {options: used})) : '确定';
        } else {
            view.word = confirmWord(request);
        }
        view.context = [request.title, request.message].filter(Boolean).join('　') + howMany(request, view.word);
        // the hint is what the prompt asks (its title), and under it what it says of it -- the rules' own words
        view.hint = request.title || request.message;
        view.detail = (request.title ? request.message : '') + howMany(request, view.word);
        view.tray = trayOf(model, choice);
        // a prompt whose cards are all the person's own has no tray: it is answered in the hand, where the cards that are no
        // answer are dimmed, and the cards of mine that are not in the hand stand in its row on loan (2026-12-12, the user's
        // sixth list: the tray showed the hand a second time)
        view.loans = view.tray ? [] : loansOf(model);
        if ((Object.keys(inHand).length || view.loans.length) && told === null) {   // a prompt about cards of mine: those of the hand that cannot answer are dimmed
            view.dim = model.hand.filter(function (card) { return !card.option; }).map(function (card) { return card.id; });
        }
        var onLoan = {};
        view.loans.forEach(function (entry) { onLoan[entry.id] = entry.option; });
        if (view.tray) {
            view.tray.zones.forEach(function (zone) {
                zone.items.forEach(function (item) { if (item.option !== null) inTray[item.option] = true; });
            });
        }
        request.options.forEach(function (option) {
            var down = choice.chosen.indexOf(option.id) >= 0, cardId = option.card ? option.card.id : null;
            if (where !== null && where.open[option.id] === undefined) return;   // a 段: another place's to choose, or one more than the place takes
            if (decline && option.id === decline.id) return;                  // 取消 is the way to decline
            if (held[option.id]) return;                                       // the skill's button is the way to choose it
            if (option.id in inHand) {
                view.clickable.push(inHand[option.id]);                       // a card of the hand is clicked in the hand
                return;
            }
            if (cardId !== null && ofHand[cardId]) return;                    // another way that card answers: it is clicked in the hand, with the first
            if (cardId !== null && onLoan[cardId] !== undefined) {
                if (onLoan[cardId] === option.id) view.clickable.push(cardId);   // a card of mine on loan in the row of the hand is clicked there
                return;
            }
            if (view.tray && (option.card || option.id in inTray)) return;    // the tray shows this answer: its cards are chosen there
            if (option.seat != null && seats[option.seat]) {                  // a seat is clicked on its plate
                view.targetable.push(option.seat);
                if (down) view.targeted.push(option.seat);
                return;
            }
            view.buttons.push({id: option.id, text: option.card ? optionWords(option.label, option.card) : option.label,
                               card: option.card || null, look: option.category === 'pass' ? 'Pass' : '',
                               // what the option says at length where its label is a keyword (背水), else the card's
                               checked: down, tip: option.tip || tooltipOfCard(option.card)});
        });
        if (told !== null) {
            segmentWords(model, request, told, where, choice, view);
            view.use = view.cancel = true;                                   // the two keys are always on the line in a prompt, a 段 too
            view.decline = decline ? {type: 'choice', ids: [decline.id]} : null;   // 取消 is the whole 段 not used, picks and all
            view.cancelOn = decline !== null;
            view.cancelTip = decline ? decline.words : '';
            return;
        }
        // the key that confirms is on only where what is down is an answer -- and in a prompt that can be declined
        // only once something is down (取消 is the way then: it sends no empty choice; presenter._planPrompt)
        view.useOn = request.min <= choice.chosen.length && choice.chosen.length <= request.max
            && (choice.chosen.length > 0 || decline === null);
        view.answer = view.useOn ? {type: 'choice', ids: choice.chosen.slice()} : null;
        view.useTip = view.useOn ? choice.chosen.map(function (optionId) { return labels[optionId]; }).join('；') : '';
        view.use = view.cancel = true;                                        // the two keys are always on the line in a prompt
        view.decline = decline ? {type: 'choice', ids: [decline.id]} : null;
        view.cancelOn = decline !== null || (choice.chosen.length > 0 && !sameList(choice.chosen, [choice.default]));
        view.cancelTip = decline ? decline.words : '';
        if (view.tray && (view.tray.layout === 'order' || view.tray.layout === 'areas')
            && (view.tray.layout === 'order' || view.useOn)) {
            // one arrangement of the tray is several answers to the rules: the key that confirms sends the first and the
            // page sends the rest as the requests come (``queue``; ``followed`` says when)
            var steps = traySteps(model, choice, view.tray);
            if (steps.length) {
                view.answer = steps[0].answer;
                view.queue = steps.slice(1);
                view.useOn = true;
                view.useTip = '';
            }
        }
    }

    // -- the tray ---------------------------------------------------------------------------------------------
    //
    // A prompt that is about cards is answered in a tray: a box over the table with the cards in full (the user asked for
    // it, 2026-12-11).  What it holds and what a click in it comes to are said here, as presenter.py says it (trayOf,
    // clickTray, clickTrayRow, traySteps, followed); the keys that confirm it and cancel it are those of the box beside
    // the hand (drawGame: .sk-keys).

    var ORDER_PROMPTS = ['guanxing_order', 'guanxing_bottom_order'];
    /* the prompts of 观星: the order of the top, then of the bottom */
    var AREA_PROMPTS = ['dismantle_area', 'steal_area', 'card_choice_area'];
    /* the prompts that ask for an area of a seat: 过河拆桥, 顺手牵羊 and 寒冰剑 */
    var TRAY_LABELS = {hand: '手牌', equip: '装备', shown: '展示牌', top: '牌堆顶', bottom: '牌堆底', judge: '判定区'};
    /* what says where a card of mine on loan in the row of the hand lies: what I have equipped, what lies in my judgement
       area (a card of a pile of mine is marked with the pile's word) */
    var LOAN_LABELS = {equip: '装备', judge: '判定'};

    /** The tray a prompt is answered in (presenter.trayOf); null where a prompt is answered elsewhere (nothing of it is a
     * card: its answers are buttons, seats or the skill's own; or every card it offers is the person's own: it is answered in
     * the hand, ``loansOf``).  ``layout`` is pick, order or areas. */
    function trayOf(model, choice) {
        var request = model.request || null;
        if (!request || request.kind !== PROMPT || !waitsForPerson(model)) return null;
        var layout, zones;
        var told = segmentOf(request), where = told !== null ? segmentWhere(request, choice.chosen) : null;
        var open = where ? where.open : null;
        // which place of a 段 is asked in now (the last on the way where every place is satisfied) says how the tray
        // is laid: a place whose kind asks for an area of a seat is answered in its slots, another place in the pick
        // (2026-12-22: the settlement of 过河拆桥 and 顺手牵羊 is one 段, its area then its card)
        var asked = null;
        if (told !== null) {
            asked = where.at !== null ? where.at : told.reduce(function (found, place, k) {
                return segmentOffered(place, where.picks.slice(0, k)) != null ? k : found;
            }, 0);
        }
        if (ORDER_PROMPTS.indexOf(request.prompt) >= 0) {
            layout = 'order';
            zones = orderZones(model, choice);
        } else if (told !== null && AREA_PROMPTS.indexOf(told[asked].kind) >= 0) {
            layout = 'areas';
            zones = [areasZone(model, choice)];
        } else if (told === null && AREA_PROMPTS.indexOf(request.prompt) >= 0) {
            layout = 'areas';
            zones = [areasZone(model, choice)];
        } else if (elsewhere(model, open)) {
            layout = 'pick';
            zones = pickZones(model, choice, open);
        } else {
            return null;                             // every card of it is the person's own: the hand answers (2026-12-12)
        }
        // a 段's tray says what the place it is asking in asks (a place of the 段 asked in the tray is answered there)
        var message = request.message;
        if (where) {
            message = segmentSays(told[asked], where.picks.slice(0, asked)) || message;
        }
        return {layout: layout, title: request.title, message: message, min: request.min, max: request.max, zones: zones};
    }

    /** Whether the prompt offers, or showed whole, a card that is not the person's own -- one that is neither in their hand,
     * nor their equipment, nor in their judgement area, nor in a pile of theirs: such a prompt is answered in the tray, which
     * shows every card of it (presenter._elsewhere).  ``open`` -- the options a 段 takes now -- narrows what is asked of:
     * no tray where the cards that are not the person's own belong to a place the 段 is not asking in yet. */
    function elsewhere(model, open) {
        var request = model.request, me = mine(model), own = {};
        var options = open === null || open === undefined ? request.options
            : request.options.filter(function (option) { return open[option.id] !== undefined; });
        model.hand.forEach(function (card) { own[card.id] = true; });
        me.slots.forEach(function (slot) { if (slot.card) own[slot.card.id] = true; });
        me.judge.forEach(function (card) { own[card.id] = true; });
        (me.piles || []).forEach(function (pile) { pile.cards.forEach(function (card) { own[card.id] = true; }); });
        if ((request.pool || []).some(function (card) { return !own[card.id]; })) return true;
        return options.some(function (option) { return !!(option.card && !own[option.card.id]); });
    }

    /** The cards of mine a prompt offers that are not in my hand -- what I have equipped, what lies in my judgement area, what
     * my piles hold --, in that order, each as a card of the hand is with the ``option`` it stands for and ``from``, the word
     * that says where it lies (presenter.loans_of): they stand in the row of the hand on loan, marked with where they are. */
    function loansOf(model) {
        var request = model.request || null, me, first = {}, found = [];
        if (!request || request.kind !== PROMPT || !waitsForPerson(model) || elsewhere(model)) return [];
        me = mine(model);
        request.options.forEach(function (option) {            // a card that answers in two ways stands for the first
            if (option.card && first[option.card.id] === undefined) first[option.card.id] = option.id;
        });
        function loan(card, word) { return Object.assign({}, card, {option: first[card.id], from: word}); }
        me.slots.forEach(function (slot) {
            if (slot.card && first[slot.card.id] !== undefined) found.push(loan(slot.card, LOAN_LABELS.equip));
        });
        me.judge.forEach(function (card) {
            if (first[card.id] !== undefined) found.push(loan(card, LOAN_LABELS.judge));
        });
        (me.piles || []).forEach(function (pile) {
            pile.cards.forEach(function (card) {
                if (first[card.id] !== undefined) found.push(loan(card, pile.name));
            });
        });
        return found;
    }

    /** One thing the tray shows: ``option`` is the answer it stands for (null: none, and so not to be chosen -- unless it
     * is ``movable``, a card of the tray that arranges, which is moved and not chosen). */
    function trayItem(option, card, choice, extra) {
        extra = extra || {};
        var item = {option: option === undefined ? null : option, card: card || null,
                    count: extra.count === undefined ? null : extra.count,
                    on: option !== null && option !== undefined && choice.chosen.indexOf(option) >= 0,
                    off: !!extra.off || ((option === null || option === undefined) && !extra.movable),
                    mark: !!extra.mark, locked: !!extra.locked};
        if (extra.name !== undefined) {
            item.id = extra.name;
            item.label = extra.label === undefined ? null : extra.label;
        }
        return item;
    }

    function pickZones(model, choice, open) {
        var request = model.request, hand = {}, equipped = {}, first = {}, zones = [], items = [], revealed = {};
        if (open !== null && open !== undefined) {
            // a 段: what a place the 段 is not asking in yet offers is not in the tray (presenter._pick_zones)
            request = Object.assign({}, request, {options: request.options.filter(function (option) {
                return open[option.id] !== undefined;
            })});
        }
        var me = model.seats.filter(function (seat) { return seat.me; })[0];
        model.hand.forEach(function (card) { hand[card.id] = card; });
        me.slots.forEach(function (slot) { if (slot.card) equipped[slot.card.id] = slot.card; });
        // a card that answers in two ways is shown with the answer of the place asked in now, then of the deepest
        // place that still takes it (presenter._pick_zones; 突袭: the two named are down, and the card is clicked
        // again for the secret pick)
        var ordered = (open !== null && open !== undefined)
            ? request.options.slice().sort(function (a, b) { return open[b.id] - open[a.id]; })
            : request.options;
        ordered.forEach(function (option) {
            if (option.card && !(option.card.id in first)) first[option.card.id] = option.id;
        });
        if (Object.keys(hand).some(function (cardId) { return cardId in first; })) {
            zones.push({id: 'hand', label: TRAY_LABELS.hand,
                        items: Object.keys(hand).map(function (cardId) { return trayItem(cardId in first ? first[cardId] : null, hand[cardId], choice); })});
        }
        Object.keys(first).forEach(function (cardId) {
            if (cardId in equipped) items.push(trayItem(first[cardId], equipped[cardId], choice));
        });
        if (items.length) zones.push({id: 'equip', label: TRAY_LABELS.equip, items: items});
        // a pile of mine the prompt is about (花舞: which 花) is a zone of its own, named by the pile (``pile:<its id>``), between
        // the equipment and the cards shown; its cards are the pile's that answer, in the order the pile has them
        var minePiles = {}, inPile = {};
        (me.piles || []).forEach(function (pile) { pile.cards.forEach(function (card) { minePiles[card.id] = pile; }); });
        Object.keys(minePiles).forEach(function (cardId) {
            var pile = minePiles[cardId];
            if (inPile[pile.id]) return;
            inPile[pile.id] = true;
            var whole = me.piles.filter(function (item) { return item.id === pile.id; })[0];
            var cards = whole.cards.filter(function (card) { return card.id in first; }).map(function (card) {
                return trayItem(first[card.id], card, choice);
            });
            if (cards.length) zones.push({id: 'pile:' + pile.id, label: '【' + whole.name + '】', items: cards});
        });
        // cards shown that are neither in my hand, nor my equipment, nor a pile of mine.  Where the rules said what was
        // revealed whole (``context.pool``: the 展示牌 of 五谷丰登), those come first, in the order they were revealed, and one
        // of them that is no answer -- taken already by another seat -- is dimmed and not to be chosen (2026-12-11, the
        // user asked for the tray to hold every card that was revealed)
        revealed = {};
        (request.pool || []).forEach(function (card) { revealed[card.id] = card; });
        items = (request.pool || []).map(function (card) {
            return trayItem(first[card.id] === undefined ? null : first[card.id], card, choice, {off: !(card.id in first)});
        });
        var elsewhere = request.options.filter(function (option) {
            return option.card && !(option.card.id in hand) && !(option.card.id in equipped) && !(option.card.id in minePiles)
                && !(option.card.id in revealed);
        });
        if (open !== null && open !== undefined) {
            // a 段: a card the places take twice (突袭 names it, then takes one of the named) stands ONCE, with the
            // answer of the place asked in now (presenter._pick_zones; ``first``)
            var shownCards = {};
            elsewhere.forEach(function (option) {
                if (!(option.card.id in shownCards)) shownCards[option.card.id] = option.card;
            });
            items = items.concat(Object.keys(shownCards).map(function (cardId) {
                return trayItem(first[cardId], shownCards[cardId], choice);
            }));
        } else {
            items = items.concat(elsewhere.map(function (option) { return trayItem(option.id, option.card, choice); }));
        }
        if (items.length) zones.push({id: 'shown', label: TRAY_LABELS.shown, items: items});
        return zones;
    }

    function orderZones(model, choice) {
        var request = model.request, pool, placed, cards = {}, top;
        (request.pool || []).forEach(function (card) { cards[card.id] = card; });
        pool = Object.keys(cards);
        placed = ((request.context || {}).top || []).filter(function (cardId) { return pool.indexOf(cardId) >= 0; });
        if (choice.order === null || choice.order.slice().sort().join('\n') !== pool.slice().sort().join('\n')) {
            // the arrangement starts as the cards came, all of them on top -- and, at the order of the bottom, under what is
            // on top already
            choice.order = placed.concat(pool.filter(function (cardId) { return placed.indexOf(cardId) < 0; }));
            choice.split = request.prompt === 'guanxing_order' ? pool.length : placed.length;
            choice.mark = null;
        }
        top = choice.order.slice(0, choice.split);
        function zone(zoneId, ids, offset) {
            return {id: zoneId, label: TRAY_LABELS[zoneId],
                    items: ids.map(function (cardId, index) {
                        return trayItem(null, cards[cardId], choice, {mark: choice.mark === offset + index, locked: placed.indexOf(cardId) >= 0, movable: true});
                    })};
        }
        return [zone('top', top, 0), zone('bottom', choice.order.slice(choice.split), top.length)];
    }

    function areasZone(model, choice) {
        var request = model.request, offered = {}, items = [];
        var seat = model.seats.filter(function (item) { return item.id === (request.context || {}).target_id; })[0] || null;
        request.options.forEach(function (option) { offered[option.id] = true; });
        if (seat) {
            var area = function (areaId, name, label, card, count) {
                var option = offered[areaId] ? areaId : null;
                // the area is chosen; where the player clicked one of several cards of it, that one alone is lit
                var on = option !== null && choice.chosen.indexOf(option) >= 0
                    && (choice.note === null || choice.note === (card ? card.id : null));
                // a slot that holds nothing is not to be chosen, though others of its area are
                var item = trayItem(option, card || null, choice, {count: count === undefined ? null : count, name: name, label: label,
                                                               off: !card && count === undefined});
                item.on = on;
                return item;
            };
            items.push(area('hand', 'hand', TRAY_LABELS.hand, null, seat.hand));
            seat.slots.forEach(function (slot) { items.push(area('equipment', slot.id, slot.name, slot.card || null)); });
            if (seat.judge.length) seat.judge.forEach(function (card) { items.push(area('judgment', 'judge', TRAY_LABELS.judge, card)); });
            else items.push(area('judgment', 'judge', TRAY_LABELS.judge, null));
            // the environments set over the seat (the pack 万象天境), a card each under the word of its slot (钉子, 光环): the area is
            // among the options only for 过河拆桥 (presenter._areas_zone)
            (seat.environment || []).forEach(function (item) { if (item.card) items.push(area('environment', 'environment', item.slot_name, item.card)); });
        }
        return {id: 'areas', label: '', items: items};          // the slots are named over their cards; the seat is said in the sentence
    }

    /** The answers one arrangement of the tray is, in the order the rules ask for them (presenter.traySteps). */
    function traySteps(model, choice, tray) {
        var request = model.request, steps = [], remaining = {}, placed, order, onTop, onBottom;
        if (tray.layout !== 'order') {
            steps.push({prompt: request.prompt, answer: {type: 'choice', ids: choice.chosen.slice()}});
            // the card the player clicked goes down with the area in the settlement itself (2026-12-26): the follow
            // step is only where the card place still waits for its answer -- presenter.tray_steps
            if (choice.chosen.length && (choice.chosen[0] === 'equipment' || choice.chosen[0] === 'judgment' || choice.chosen[0] === 'environment')
                && !choice.chosen.some(function (optionId) { return optionId.indexOf('card:') === 0; })) {
                var cards = tray.zones[0].items.filter(function (item) { return item.option === choice.chosen[0] && item.card; })
                    .map(function (item) { return item.card.id; });
                if (cards.length > 1 && cards.indexOf(choice.note) >= 0) {
                    steps.push({prompt: request.prompt.replace(/_[^_]*$/, '_visible_card'),
                                answer: {type: 'choice', ids: ['card:' + choice.note]}});
                }
            }
            return steps;
        }
        request.options.forEach(function (option) { if (option.card) remaining[option.card.id] = true; });
        placed = tray.zones[0].items.filter(function (item) { return item.locked; }).length;
        order = choice.order.filter(function (cardId) { return remaining[cardId]; });
        onTop = order.slice(0, Math.max(0, choice.split - placed));
        // the arrangement began earlier (the page was loaded anew, say): what is still on top goes where it can
        onBottom = request.prompt === 'guanxing_order' ? order.slice(onTop.length) : order;
        onTop.forEach(function (cardId) { steps.push({prompt: 'guanxing_order', answer: {type: 'choice', ids: ['top:' + cardId]}}); });
        // that the rest is left is said only where the last card was not just put on top: with every card on top the
        // rules go on by themselves, and where nothing is left to place they wait to be told so
        if (request.prompt === 'guanxing_order' && (onBottom.length || !onTop.length)) steps.push({prompt: 'guanxing_order', answer: {type: 'choice', ids: ['done']}});
        onBottom.forEach(function (cardId) { steps.push({prompt: 'guanxing_bottom_order', answer: {type: 'choice', ids: ['bottom:' + cardId]}}); });
        return steps;
    }

    /** An item of the tray was clicked (presenter.click_tray).  Nothing is answered at once. */
    function clickTray(model, choice, zoneId, index) {
        var request = model.request || null, tray, at, item, where, held, note;
        if (!request || !waitsForPerson(model)) return null;
        tray = trayOf(model, choice);
        at = tray ? tray.zones.map(function (zone) { return zone.id; }).indexOf(zoneId) : -1;
        if (at === null || at < 0 || !tray.zones[at].items[index]) return null;
        item = tray.zones[at].items[index];
        if (tray.layout === 'order') {
            if (item.locked) return null;
            where = tray.zones.slice(0, at).reduce(function (sum, zone) { return sum + zone.items.length; }, 0) + index;
            if (choice.mark === null) choice.mark = where;
            else if (choice.mark === where) choice.mark = null;
            else {
                held = choice.order[choice.mark];
                choice.order[choice.mark] = choice.order[where];
                choice.order[where] = held;
                choice.mark = null;
            }
            return null;
        }
        if (item.off) return null;
        if (tray.layout === 'areas') {
            note = item.card ? item.card.id : null;
            if (item.option !== null && choice.chosen.indexOf(item.option) >= 0 && choice.note !== note) {
                choice.note = note;                 // another card of the area chosen already: that is the one to take
                return null;
            }
            choice.note = note;
        }
        pick(request, choice, item.option);
        // the settlement of a 过河拆桥 or a 顺手牵羊: the card clicked is the one to take, so where the area holds
        // several it goes down in the card place too, and one click is the whole settlement (2026-12-26, the user's
        // word: 选择拆对方装备卡时直接拆掉，不弹第二个窗再选一次同一张牌) -- presenter.click_tray
        if (note != null && settlingSegment(request)) {
            var spot = segmentWhere(request, choice.chosen);
            if (spot.at !== null && spot.open['card:' + note] !== undefined)
                pick(request, choice, 'card:' + note);
        }
        // a pick that is a whole answer is answered at once (2026-12-13, the user's seventh list): where one card is
        // all the rules ask for, the click is the confirm -- a tray that takes several, or one that arranges, keeps
        // its key, for what one click means is then the player's to say.  What the arrangement is besides the first
        // answer is left for the page to send as the requests come (``traySteps``: 观星, an area whose cards are several)
        // a 段 is sent whole by 确定 -- but the settlement of 过河拆桥 and 顺手牵羊 is one whose every place is the
        // trick's own pick, and what its last pick completes is sent at once (2026-12-22, the user's word: 在选择目
        // 标的牌后不需要点确定，直接生效) -- presenter.click_tray
        if (segmentOf(request) === null) {
            if (request.max === 1) return plan(model, choice).answer;
        } else if (settlingSegment(request)) {
            return plan(model, choice).answer;          // the settlement's max counts its places, not its answers
        }
        return null;
    }

    /** The clear part of a row of the tray that arranges was clicked (presenter.click_tray_row). */
    function clickTrayRow(model, choice, zoneId) {
        var request = model.request || null, tray, cardId, wasOnTop, rest, cut;
        if (!request || !waitsForPerson(model) || choice.mark === null || choice.order === null) return null;
        tray = trayOf(model, choice);
        if (!tray || tray.layout !== 'order' || (zoneId !== 'top' && zoneId !== 'bottom')) return null;
        cardId = choice.order[choice.mark];
        wasOnTop = choice.mark < choice.split;
        rest = choice.order.filter(function (other) { return other !== cardId; });
        if (zoneId === 'top') {
            cut = choice.split - (wasOnTop ? 1 : 0);                  // the end of the top row once the card is out of it
            choice.order = rest.slice(0, cut).concat([cardId], rest.slice(cut));
            choice.split += wasOnTop ? 0 : 1;
        } else {
            choice.order = rest.concat([cardId]);
            choice.split -= wasOnTop ? 1 : 0;
        }
        choice.mark = null;
        return null;
    }

    /** The answer a page sends at once for the request waited with now, out of what the key that confirm left to send
     * when a tray was several answers to the rules (presenter.followed). */
    function followed(model, queue) {
        var request = model.request || null;
        if (!queue || !queue.length || !request || request.kind !== PROMPT || request.prompt !== queue[0].prompt) return null;
        return queue[0].answer;
    }

    /** A prompt: an option was clicked.  It comes up when it was down; a prompt that takes several answers keeps what
     * is down until it has that many; one that takes a single answer has it in place of the one that was down. */
    function pick(request, choice, optionId) {
        if (!request.options.some(function (option) { return option.id === optionId; })) return;
        if (segmentOf(request) !== null) return segmentPick(request, choice, optionId);   // a 段 goes by its places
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

    /** What a click on an answer that is a word comes to in a prompt that takes ONE answer: the answer itself
     * (presenter.answeredNow; 2026-12-20, the user's word: a button on the line, a seat on its plate and a skill's own
     * button are chosen as they are clicked and nothing is confirmed after them).  null where the prompt takes several
     * answers, and where the click is not the whole answer (an arrangement of the tray). */
    function answeredNow(model, choice, optionId) {
        var request = model.request;
        if (request.max !== 1 || segmentOf(request) !== null) return null;   // a 段 is sent whole by 确定, never by one click
        choice.chosen = [optionId];
        if (choice.default !== null && choice.default !== optionId) choice.default = null;
        var view = plan(model, choice);
        if (view.answer === null || !sameList(view.answer.ids, [optionId])) return null;
        return view.answer;
    }

    /** The cards of the hand that stand as down, from left to right -- and the cards of mine on loan in the row of the hand
     * whose answer is down. */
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
        return model.hand.concat(loansOf(model)).filter(function (card) { return card.option && chosen[card.option]; })
            .map(function (card) { return card.id; });
    }

    /** The option a click on the plate of ``seatId`` answers (presenter.seat_option): the first that names the seat.
     * In a 段 the place being asked in now comes first, then the deepest place that still takes the seat -- 借刀杀人's
     * wielder and the aim of its 杀 can name the same seat (2026-12-21).  Where no place offers the seat the first
     * option that names it comes back: the click is one the 段 does not take. */
    function seatOption(request, choice, seatId) {
        var options = request.options.filter(function (item) { return item.seat === seatId; });
        if (!options.length) return null;
        if (segmentOf(request) === null) return options[0];
        var where = segmentWhere(request, choice.chosen);
        var lit = options.filter(function (item) { return where.open[item.id] !== undefined; });
        if (where.at !== null) {
            var asked = lit.filter(function (item) { return where.open[item.id] === where.at; });
            return asked.length ? asked[0] : (lit.length ? lit[0] : options[0]);
        }
        return lit.length ? lit.reduce(function (deep, item) {
            return where.open[item.id] > where.open[deep.id] ? item : deep;
        }) : options[0];
    }

    // -- what the page shows ----------------------------------------------------------------------------------------

    /** What stands for the cards in the judgement area of ``seat``: the first letter of each; when there are more than
     * two, the last one counts those that have no letter. */
    function judgeLetters(seat) {
        var letters = seat.judge.map(function (card) { return card.name.charAt(0); });
        if (letters.length > 2) letters = letters.slice(0, 1).concat(['+' + (letters.length - 1)]);
        return letters;
    }

    /** The address of art a model carries (null when the theme has none): a page that reads a model written before
     * there was art sees no key there. */
    function artOf(item) {
        return item && item.art ? item.art : null;
    }

    /** What the model says of the blanks of a card's picture, where that picture is the whole front of the card (``presenter.FACES``:
     * null for a card without one, and in a model written before there were faces). */
    function faceOf(item) {
        return item && item.face ? item.face : null;
    }

    /** Where the sprites the host keeps are served from (``PokeShark.mount(el, {sprites})``): with a slash at its end, or
     * null where the host said of none. */
    function spritesAt(base) {
        return base ? String(base).replace(/\/*$/, '/') : null;
    }

    /** The file of the sprite the host keeps for ``hero``, for a hero the theme has no portrait of: the heroes named after
     * Pokemon (their sprites stay out of the game's repository).  The name is the hero's id -- under the name the host's
     * assets keep it where that is another (``SPRITE_ALIASES``) -- and nothing a model or a page carries is taken for it:
     * one that is not a name a file may have has no sprite (ui/seat.py, ``sprite_address`` of the desktop page). */
    function spriteOf(hero, holder) {
        if (!holder.sprites || !/^[a-z0-9_-]{1,40}$/.test(hero.id)) return null;
        return holder.sprites + (SPRITE_ALIASES[hero.id] || hero.id) + '.gif';
    }

    /** One seat as the page draws it: a card led by the portrait of its hero (ui/seat.py).  ``view`` is the plan of what
     * is chosen now (it says which seats can be clicked). */
    function readPlate(seat, model, page, view) {
        var bubble = page.bubbles[seat.id] || '';
        // the role: named where it is known; else the mark of identity (2026-12-29, the user's word: 标记身份), by the automatic way (``auto``)
        // or the player's own (``manual``); else a question mark where the mode hides it (``unknown``), and nothing where the mode has no
        // roles (``none``)
        var mark = seat.mark || null, marks = model.marks ? model.marks.mode : null;
        var role = seat.role_name || '';
        var roleKind = role ? 'named' : mark ? mark.how : (model.identities && !seat.me ? 'unknown' : 'none');
        if (roleKind === 'unknown') role = '？';
        if (!role && mark) role = mark.name + (mark.how === AUTO ? '?' : '');   // a guess carries its sign
        var art = artOf(seat.hero);
        return {
            id: seat.id, order: seat.order, dead: !seat.alive, current: !!seat.current, bubble: bubble,
            name: seat.hero.name, kingdom: seat.hero.kingdom_name, colour: seat.hero.colour, you: !!seat.me,
            art: art,                                           // the portrait the theme has of the hero, if it has one
            sprite: art ? null : spriteOf(seat.hero, page),    // else the sprite the host keeps for it, if it said where
            dying: seat.alive && seat.hp <= 0,                   // the name is written in the colour of danger then
            // its card lies face down: the plate is hatched (its next turn is skipped)
            turned: !!seat.turned,
            role: roleKind === 'none' ? '' : role, roleKind: roleKind, roleColour: seat.role_colour || (mark ? mark.colour : '#9aa7b9'),
            // the marks of identity: whether the seat can be marked (its identity hidden, and not mine), the mark shown -- by which way,
            // and how sure the automatic one is --, what the automatic way believes of the seat, and the way the page marks by (nothing
            // in a model written before there were marks)
            markable: !!seat.markable,
            mark: mark ? {role: mark.role, how: mark.how, sure: mark.sure === undefined ? null : mark.sure} : null,
            beliefs: (seat.beliefs || []).map(function (item) { return item.name + sureWords(item.sure); }),
            marks: marks,
            hp: seat.hp, maxHp: seat.max_hp,
            tally: seat.max_hp > 5 ? [String(seat.hp), '/' + seat.max_hp] : [],   // more points than the column holds as dots (five): x/y
            armour: seat.armour || 0,                           // the pips of armour beside the dots of vigour (the draft's 护甲)
            slots: seat.slots.map(function (slot) {
                // the card in the slot is marked 切裂 (利刃): it does nothing -- its name is struck out
                var cut = !!slot.card && !!seat.cut && seat.cut.id === slot.card.id;
                return {name: slot.card ? slot.card.name : slot.name, filled: !!slot.card, cut: cut,
                        // the card in the slot, as the plate draws it: the sign of its suit, its rank, its name
                        card: slot.card ? {id: slot.card.id, suit: slot.card.suit, red: !!slot.card.red, rank: rankOf(slot.card),
                                           name: slot.card.name, text: slot.card.text || ''} : null,
                        slot: slot.name,                // the word of the slot (武器, 防具, +1 马, -1 马): the tool tip where it holds a card; written in grey on the whole card where it holds none
                        // what the mouse resting on the slot says: the word of the slot, then the card; nothing where it holds none
                        tip: slot.card ? slot.name + '：' + cardWords(slot.card) : ''};
            }),
            // the chips of its line of marks, in the order the model has them: what the skills of the wild kingdom left on
            // the seat (``chips`` of the model) -- the page draws as many as fit, and counts the rest
            chips: (seat.chips || []).map(function (chip) {
                return {id: chip.id, kind: chip.kind, name: chip.name, tip: chip.tip || ''};
            }),
            hand: seat.hand,
            judge: judgeLetters(seat).map(function (letter, index) {
                var card = seat.judge[Math.min(index, seat.judge.length - 1)];
                // what holding the letter down says (``Page.infoPress``): the card itself, by its id, its name and what it does
                return {letter: letter, tip: '判定区：' + cardWords(card),
                        card: {id: card.id, name: card.name, text: card.text || ''}};
            }),
            fallen: !seat.alive,                                // 阵亡 over its portrait
            // the answer of a prompt that is my own seat is clicked on my plate like any other (2026-12-12, the user's sixth
            // list; until then it was a button on the line), and so is an action of the play that names my own seat (借刀杀人:
            // whom the 杀 is aimed at can be the user of the trick, 2026-12-11)
            targetable: view.targetable.indexOf(seat.id) >= 0, targeted: view.targeted.indexOf(seat.id) >= 0,
            tip: tooltipOfSeat(seat).split('\n')
        };
    }

    /** The phases of a turn as the top of the page shows them (ui/panels.py, ``TopBar``), in their order: the one the game
     * is in is ``on``, those before it ``done``, those after it ``next``; a game that is over has none ``on``.  A model written
     * before there were phases has none here. */
    function phasesOf(model) {
        var phases = model.phases || [], at = -1;
        phases.forEach(function (phase, index) { if (phase.id === model.phase) at = index; });
        return phases.map(function (phase, index) {
            return {id: phase.id, name: phase.name, short: phase.name.length >= 4 ? phase.name.slice(0, 2) : phase.name,
                    state: over_(model) || at < 0 ? 'none' : (index === at ? 'on' : (index < at ? 'done' : 'next'))};
        });
    }

    function over_(model) {
        return model.result !== null && model.result !== undefined;
    }

    /** What the line above the table says of the zone over the whole table (``table.field`` of the model; ``Field.tiles`` of
     *  ui/panels.py): for each of its slots -- the weather, the terrain -- its ``id``, its ``words`` as the tile writes them
     *  (the name and how many turns are left; the word of the slot where nothing stands), whether an environment stands there
     *  (``on``), the ``name`` and the ``turns`` apart for the tile to draw, and its ``tip``.  A game laid out without the
     *  environment pack (万象天境) has none: a model written before that pack has no such key. */
    function fieldOf(model) {
        var field = model.table && model.table.field ? model.table.field : [];
        return field.map(function (tile) {
            var on = tile.kind !== null && tile.kind !== undefined;
            return {id: tile.id, words: on ? tile.name + ' ' + tile.turns + '回合' : tile.slot_name, on: on,
                    name: tile.name, turns: tile.turns, slot: tile.slot_name, tip: tile.tip || ''};
        });
    }

    /** What the log shows for ``lines`` at ``level`` (0 the battle, 1 everything), in order (ui/panels.py, ``LogPanel``):
     * over the lines of each turn a head -- ``第 N 回合`` and whose it was, read off the line that opened the turn --, then
     * the lines of it.  The line that opens a turn is never a line of its own. */
    function logBlocks(lines, level) {
        var blocks = [], shownTurn = null;
        lines.forEach(function (line, index) {
            if (!line || line.kind === 'turn' || (level === 0 && line.level === 1)) return;
            if (line.turn !== shownTurn) {
                shownTurn = line.turn;
                var owner = '';
                for (var before = index - 1; before >= 0; before -= 1) {
                    if (lines[before].turn === line.turn && lines[before].owner) { owner = lines[before].owner; break; }
                    if (lines[before].turn !== line.turn) break;
                }
                blocks.push({kind: 'head', turn: line.turn, text: '第 ' + line.turn + ' 回合' + (owner ? HEAD_GAP + owner : '')});
            }
            // the sign of the line's kind stands before its words (``LOG_ICONS`` of the presenter)
            blocks.push({kind: 'line', turn: line.turn, text: (LOG_ICONS[line.kind] || LOG_MARK) + ' ' + line.text, parts: line.parts,
                         of: line.kind || 'other', private: !!line.private});
        });
        return blocks;
    }

    /** What the game shows for the model the page holds (``page`` is a Client, or what one keeps of its state). */
    function read(page) {
        var model = page.model;
        var over = isOver(model), watching = spectating(model);
        var choice = page.choice;
        choice.sync(model);
        var view = plan(model, choice);
        var me = mine(model);
        var stage = model.stage;
        var targets = stage.targets.map(function (target) {
            var seat = model.seats.find(function (item) { return item.id === target; });
            return seat ? seat.hero.name : target;
        });
        var cards = stage.cards.slice(0, 2);    // the model carries the pair of the stage (2026-12-19, at most two)
        // -- what stood before it is the model's to keep, not the page's any more
        var line = stageTargets(stage, targets);
        var down = {};
        cardsDown(model, choice).forEach(function (cardId) { down[cardId] = true; });
        var asking = !!model.request && model.request.kind === PROMPT;
        return {
            // what the theme has for the page itself (the table, the card back, the frames of the keys, its font):
            // addresses, or null for what it has none of
            art: model.art || {table: null, card_back: null, key: null, key_gold: null, font: null},
            top: {
                title: page.embedded ? '' : 'PokeShark',
                mode: model.mode_name + GAP + model.difficulty_name,
                turn: over ? '对局结束' : '第 ' + model.turn + ' 回合',
                turnPhase: over ? '' : model.phase_name,       // written after it where the line is too narrow for the chips
                who: over ? '' : model.current_name,          // the seat whose turn it is (my own card says who I am)
                // the phases of a turn as chips (ui/panels.py): the one the game is in is ``on``, those before it ``done``
                phases: phasesOf(model),
                field: fieldOf(model),                           // the zone over the whole table (the environment pack 万象天境)
                logOpen: page.logOpen !== null && page.logOpen !== undefined ? !!page.logOpen : null,
                logLevel: page.logLevel === 0 ? 0 : 1,
                logTitle: LOG_TITLE, logLevels: LOG_LEVELS.slice(),
                auto: me.alive && !over, autoOn: page.auto, resign: !over && !watching,
                armed: page.armed === 'resign' ? '确认认输' : (page.armed === 'leave' ? '确认离开' : ''),
                resignText: page.armed === 'resign' ? '确认认输' : '认输',
                leaveText: page.armed === 'leave' ? '确认离开' : '离开',
                speed: page.speed,
                simple: !!page.simple,
                tips: {auto: TIPS.auto, speed: speedTip(page.speed), simple: TIPS.simple, resign: TIPS.resign, leave: TIPS.leave,
                       settings: TIPS.settings}
            },
            seats: model.seats.filter(function (seat) { return !seat.me; }).sort(function (a, b) { return a.order - b.order; })
                .map(function (seat) { return readPlate(seat, model, page, view); }),
            me: readPlate(me, model, page, view),
            stage: {
                words: line ? [stage.text || NO_CUE, line] : [stage.text || NO_CUE],
                cards: cards.map(function (card) { return {id: card.id, name: card.name, art: artOf(card), face: faceOf(card)}; }),
                text: stage.text, targets: line, damage: !!stage.damage,
                // the kind of the cue the stage shows (the draw and the discard fly, a judgement turns in): until
                // 2026-12-18 the reading carried none of it, and the page's turned-in animation never fired
                kind: stage.kind === undefined ? null : stage.kind
            },
            piles: {
                words: ['牌堆 ' + model.table.deck, '弃牌 ' + model.table.discard_count],
                top: model.table.discard_top ? {id: model.table.discard_top.id, name: model.table.discard_top.name, art: artOf(model.table.discard_top),
                                              face: faceOf(model.table.discard_top)} : null,
                tip: '牌堆还剩 ' + model.table.deck + ' 张；弃牌堆 ' + model.table.discard_count + ' 张'
            },
            skills: view.skills.map(function (entry) {
                return {id: entry.id, name: entry.name, text: skillWords(entry), kind: entry.kind === 'button' ? 'Skill' : 'SkillTag',
                        sk_kind: entry.sk_kind, gained: !!entry.gained, spent: !!entry.spent,
                        on: entry.kind === 'button' && entry.on, active: entry.active, tip: entry.tip};
            }),
            // the hand, then the cards of mine on loan in its row (the plan's ``loans``), each saying where it lies (``from``)
            hand: model.hand.concat(view.loans).map(function (card) {
                var offered = asking && !!card.option;
                return {id: card.id, name: card.name, art: artOf(card), face: faceOf(card), from: card.from || null,
                        clickable: view.clickable.indexOf(card.id) >= 0, dim: view.dim.indexOf(card.id) >= 0,
                        chosen: !!down[card.id], offered: offered, tip: tooltipOfCard(card)};
            }),
            bar: {
                context: view.context, hint: view.hint, detail: view.detail,
                buttons: view.buttons.map(function (entry) {
                    return {id: entry.id, text: entry.text, card: !!entry.card, look: entry.look, checked: entry.checked, tip: entry.tip};
                }),
                word: view.word, use: view.use, useOn: view.useOn, useTip: view.useTip,
                cancel: view.cancel, cancelOn: view.cancelOn, cancelTip: view.cancelTip,
                end: view.end, skip: view.skip, note: page.note || page.status || ''
            },
            log: logBlocks(page.lines, page.logLevel).map(function (block) { return block.text; }),
            tray: readTray(view.tray, model),
            // the marks of identity, as the model carries them (null in a model without them): the way the page marks by, the roles a player
            // may mark a seat with, and -- since the settings of the game -- what the setting is called, the two ways and the word that
            // clears a mark (``marks_view``)
            marks: model.marks || null,
            // the key of the settings of the game on the line above the table (2026-12-29, the user's word: 手动/自动标记身份的按钮，可以放在
            // 游戏内的设置里切换，而不是在主界面切换): shown where the game has something to set -- its marks -- and it is not over
            // (``Page.showSettings``)
            settings: {word: SETTINGS_WORD, shown: !!(model.marks && !over)},
            overlay: over ? {
                title: model.result.title, text: model.result.text,
                facts: '打了 ' + model.result.turns + ' 回合' + GAP + '·' + GAP + '种子 ' + model.seed, status: page.status,
                tips: {again: TIPS.again, back: TIPS.back}
            } : null
        };
    }

    /** What the tray writes at the left of a zone: the word of a pile of mine alone (a character under a character, as the
     * desktop's tray writes it: the plan names the zone 【泥】, and the pile's word is the model's), else the name the plan
     * gives the zone. */
    function zoneLabel(zone, model) {
        if (!model || zone.id.indexOf('pile:') !== 0) return zone.label;
        var id = zone.id.slice('pile:'.length), me = mine(model);
        var pile = me && (me.piles || []).filter(function (item) { return item.id === id; })[0];
        return pile ? pile.name : zone.label;
    }

    /** What the tray shows (``read``): nothing while it is away; else what it holds -- each thing by the answer it stands
     * for, the card it shows, how many cards a hand seen from outside holds and the name of its slot -- and whether it
     * can be clicked and whether it is dim, chosen or marked, as a card of the hand is told. */
    function readTray(tray, model) {
        if (!tray) return null;
        return {
            layout: tray.layout, title: tray.title, message: tray.message,
            zones: tray.zones.map(function (zone) {
                return {id: zone.id, label: zoneLabel(zone, model), items: zone.items.map(function (item) {
                    var live = !item.off && !item.locked;
                    return {option: item.option, card: item.card ? {id: item.card.id, name: item.card.name} : null, count: item.count,
                            label: item.label === undefined ? null : item.label,
                            clickable: live, dim: !live, chosen: !!(item.on || item.mark), mark: !!item.mark};
                })};
            })
        };
    }

    function stageTargets(stage, targets) {
        if (stage.damage) return targets.concat([stage.text]).join('\u3000').trim();
        return targets.length ? '→ ' + targets.join('、') : '';
    }

    /** What a skill says in the region of my skills: its name, and after it the word that says what it is (锁定技, 已用, 限定技,
     * 觉醒技, 获得; ``tag`` of the plan's entry) where there is one -- as ui/skills.py writes it. */
    function skillWords(entry) {
        return entry.name + (entry.tag ? ' ' + entry.tag : '');
    }

    var PACK_MARK = '+';
    /** What follows the pool's name in a pool of packs: ``wild+B00+E01`` (``data/modes.py``). */

    /** The pool the packs of the wild kingdom belong to: the first of the form's that holds the heroes of the packs;
     * '' in a form that names no pack (2026-12-15). */
    function packsPool(form) {
        var packs = form && form.packs ? form.packs : [], pools = form && form.pools ? form.pools : [];
        var first = packs.find(function (item) { return item.heroes && item.heroes.length; });
        if (!first) return '';
        return (pools.find(function (item) { return item.heroes.indexOf(first.heroes[0]) >= 0; }) || {}).id || '';
    }

    /** Whether the pack of the form is one of cards and not of heroes (万象天境, 2026-12-23): it stands beside any pool of
     * heroes, and no hero is drawn from it. */
    function isCardPack(form, id) {
        return (form && form.packs ? form.packs : []).some(function (item) { return item.id === id && !(item.heroes && item.heroes.length); });
    }

    /** ``presenter.pool_chosen``: what a page shows as chosen, from the pool it kept -- as a set-up writes a pool
     * (``wild+B00+E01``), or as a page kept it from before there were packs (``wild`` alone): the key of the pool that
     * is on and the packs that are on.  Nothing kept, or a pool the page does not offer: the first pool of the form
     * with the base pack alone.  The wild kingdom with no pack named: every pack, as that player had them.  Another
     * pool has no packs of heroes.  A pack the data no longer has is not on; where that leaves none of the heroes, the
     * base pack is.  A pack of cards stands beside any pool and is on where the pool kept names it (``standard+C01``). */
    function poolChosen(kept, form) {
        var pools = form && form.pools ? form.pools : [], packs = form && form.packs ? form.packs : [];
        // the packs as the pool names them (``split_pool``): nothing after the mark names no pack
        var parts = String(kept || '').split(PACK_MARK), pool = parts[0], named = parts.slice(1).filter(Boolean);
        var base = packs.length ? (packs.find(function (item) { return item.base; }) || packs[0]).id : '';
        var ids = packs.map(function (item) { return item.id; });
        var ofHeroes = function (id) { return !isCardPack(form, id); };
        var cards = ids.filter(function (id) { return !ofHeroes(id) && named.indexOf(id) >= 0; });
        var first = pools.length ? pools[0].id : '';
        if (pools.findIndex(function (item) { return item.id === pool; }) < 0) return {pool: first, packs: base ? [base].concat(cards) : []};
        if (pool !== packsPool(form)) return {pool: pool, packs: cards};
        if (!named.length) {
            return {pool: pool, packs: (String(kept).indexOf(PACK_MARK) >= 0 ? [base] : ids.filter(ofHeroes)).concat(cards)};
        }
        var on = ids.filter(function (id) { return named.indexOf(id) >= 0; }), heroes = on.filter(ofHeroes);
        return {pool: pool, packs: (heroes.length ? heroes : [base]).concat(on.filter(function (id) { return !ofHeroes(id); }))};
    }

    /** ``presenter.pool_written``: how a set-up writes what a page chose -- the pool, with the packs that are on (the heroes'
     * where it is the wild kingdom's, a pack of cards beside any pool); the packs in the order the form lists them. */
    function poolWritten(pool, packs, form) {
        var items = form && form.packs ? form.packs : [], theirs = pool === packsPool(form);
        return pool + items.filter(function (item) { return packs.indexOf(item.id) >= 0 && (theirs || isCardPack(form, item.id)); })
            .map(function (item) { return PACK_MARK + item.id; }).join('');
    }

    /** ``presenter.heroes_offered``: the heroes the set-up offers -- those of the pool, as the form lists them; for the
     * wild kingdom those of the packs that are on.  A form that names no pool offers every hero. */
    function heroesOffered(form, pool, packs) {
        var named = form && form.pools ? form.pools : [], heroes = form && form.heroes ? form.heroes : [];
        var found = named.find(function (item) { return item.id === pool; });
        if (!found) return heroes.map(function (item) { return item.id; });
        if (pool !== packsPool(form) || !packs.length) return found.heroes.slice();
        return found.heroes.filter(function (id) { return packs.some(function (item) {
            return (form.packs.find(function (pack) { return pack.id === item; }) || {heroes: []}).heroes.indexOf(id) >= 0; }); });
    }

    /** What the set-up shows before a game (``page`` as for ``read``). */
    function readForm(page) {
        var form = page.form;
        if (!form) return null;
        var mode = page.mode(), difficulty = page.difficulty(), pool = page.pool();
        var pools = page.pools(), offered = page.heroes(), packs = page.packs(), packsOn = page.packsOn();
        var heroFound = page.chosen.hero ? offered.findIndex(function (item) { return item.id === page.chosen.hero; }) : -1;
        var roleFound = mode.identities && page.chosen.identity
            ? form.roles.findIndex(function (item) { return item.id === page.chosen.identity; }) : -1;
        var heroIndex = heroFound + 1;                   // the first choice is 随机武将
        var roleIndex = roleFound + 1;
        var hero = heroFound >= 0 ? offered[heroFound] : null;
        var stats = page.stats;
        return {
            art: form.art || {table: null, card_back: null, key: null, key_gold: null, font: null},   // as for ``read``
            title: page.embedded ? '' : 'PokeShark',
            modes: form.modes.map(function (item) { return [item.id, item.name, item.id === mode.id]; }),
            note: mode.note, camps: mode.camps || '',
            difficulties: form.difficulties.map(function (item) { return [item.id, item.name, item.id === difficulty.id]; }),
            // the pools of heroes: one checkable button for each, saying the pool's name, its note the button's tool tip
            // (ui/setup_panel.py); the heroes offered below are those of the pool chosen
            pools: pools.map(function (item) { return [item.id, item.name, !!pool && item.id === pool.id]; }),
            poolNotes: pools.map(function (item) { return item.note || ''; }),
            // the packs of the wild kingdom: a checkable key for each, on where the pack is in the pool, shown while the
            // heroes named after Pokémon are drawn from (ui/setup_panel.py)
            packs: packs.map(function (item) { return [item.id, item.name, packsOn.indexOf(item.id) >= 0]; }),
            packNotes: packs.map(function (item) { return item.note || ''; }),
            // a key of a pack of cards is on the page beside any pool; one of a pack of heroes while it is their pool
            packShown: packs.map(function (item) { return !!pool && (pool.id === packsPool(form) || isCardPack(form, item.id)); }),
            packsShown: !!packs.length && !!pool && (pool.id === packsPool(form) || packs.some(function (item) { return isCardPack(form, item.id); })),
            heroes: [['', '随机武将']].concat(offered.map(function (item) {
                return [item.id, item.kingdom_name + '\u3000' + item.name + '（' + item.hp + (item.half_heart ? '+½' : '') + '）'];
            })),
            hero: heroIndex,
            roles: [['', '随机身份']].concat(form.roles.map(function (item) { return [item.id, item.name]; })),
            role: roleIndex, rolesOn: !!mode.identities,
            heroNote: hero ? [hero.kingdom_name + (hero.region ? '\u3000' + hero.region : '') + '\u3000' + hero.name + '\u3000'
                              + hero.hp + ' 点体力' + (hero.half_heart ? ' + ½' : '')].concat(
                hero.half_heart ? ['半心：开局选择一项——获得1点护甲，或增加1点体力上限；选择后半心消失。'] : []).concat(
                hero.skills.map(function (skill) { return '【' + skill.name + '】' + (skill.lord ? '主公技，' : '') + skill.text; }))
                : [DRAWN_NOTE],               // 随机武将: the drawn hero asks the pick of heroes (2026-12-29; the key 选将 was its own)
            seedTip: '留空就每局不同', warn: page.warn || page.status, start: '开始对局', lobby: !!page.embedded,
            // the key that opens the codex says its name (the codex's own, from the model); no key where the page has no codex
            codex: page.codex ? page.codex.title : '',
            stats: stats && stats.games ? '已记录 ' + stats.games + ' 局：胜 ' + stats.win + '\u3000负 ' + stats.loss + '\u3000平 '
                + stats.draw + '\u3000未打完 ' + stats.unfinished : ''
        };
    }

    /** Where in the codex the player is: a tab on, a group in it, an entry in that (``codexGo``). */
    Client.prototype.openCodex = function () {
        if (!this.codex) return;
        this.codexOn = true;
        this.touch();
    };

    Client.prototype.closeCodex = function () {
        this.codexOn = false;
        this.touch();
    };

    /** Show another tab of the codex, another group in it or another entry in that (``go_to`` of ui/codex.py): ``view``
     *  names them by their ids, and the first there is wherever one is not named or not in the model -- said here, where
     *  the place is kept, so that what reads the codex (``readCodex``) and what draws it (``Page.drawCodex``) see the same. */
    Client.prototype.codexGo = function (view, atEntry) {
        var has = function (group) { return group.entries.length > 0; };
        var codex = this.codex;
        // what is not named stays as it is: a key of an entry names the entry alone, and keeps the tab and the group
        var wanted = Object.assign({}, this.codexView || {}, view || {});
        var tabs = codex.tabs.filter(function (item) { return item.groups.some(has); });
        var tab = tabs.find(function (item) { return item.id === wanted.tab; }) || tabs[0];
        var groups = tab.groups.filter(has);
        var group = groups.find(function (item) { return item.id === wanted.group; }) || groups[0];
        var entry = group.entries.find(function (item) { return item.id === wanted.entry; }) || group.entries[0];
        this.codexView = {tab: tab.id, group: group.id, entry: entry.id};
        this.atEntry = !!atEntry;
        this.touch();
    };

    /** What the codex shows (图鉴, 2026-12-17; ``Page.drawCodex``): from the model -- ``codex``, beside the form,
     *  ``presenter.codex_view``: tabs of groups of entries -- and from what the page keeps (``codexView``: the tab, the
     *  group in it and the entry in that, shown, by their ids; null where nothing is kept, and the first there is wherever
     *  one of them is not in the model).  The keys of the tabs, of the groups and of the entries with which is on; the entry with its head
     *  (``hero``: the portrait the theme has, or the sprite of the host's -- ``sprite`` -- where it has none; ``card``: a
     *  card as the page draws it), its facts and its lines (``[name, tag, text, the entry its name goes to, inline]``).  Null
     *  where the page has no codex.  The desktop page's is ``CodexPage.reading`` of ui/codex.py; the two are compared. */
    function readCodex(client, view) {
        var codex = client.codex;
        if (!codex) return null;
        var has = function (group) { return group.entries.length > 0; };
        var tabs = codex.tabs.filter(function (tab) { return tab.groups.some(has); });
        if (!tabs.length) return null;
        view = view || client.codexView || {};
        var tab = tabs.find(function (item) { return item.id === view.tab; }) || tabs[0];
        var groups = tab.groups.filter(has);
        var group = groups.find(function (item) { return item.id === view.group; }) || groups[0];
        var entry = group.entries.find(function (item) { return item.id === view.entry; }) || group.entries[0];
        return {
            title: codex.title, back: codex.back, toList: codex.to_list,      // the model carries it as to_list
            tab: tab.id, group: group.id, entry: entry.id,
            tabs: tabs.map(function (item) { return [item.id, item.name, item.id === tab.id]; }),
            groups: groups.map(function (item) { return [item.id, item.name, item.id === group.id, item.note || '']; }),
            entries: group.entries.map(function (item) { return [item.id, item.name, item.id === entry.id, item.colour || '']; }),
            oneGroup: groups.length === 1, note: group.note || '',
            name: entry.name, facts: entry.facts.map(function (fact) { return [fact.text, fact.colour || '']; }),
            head: 'art' in entry ? 'hero' : 'card' in entry ? 'card' : null,
            art: entry.art || null, sprite: 'art' in entry ? spriteOf(entry, client) : null, colour: entry.colour || null,
            card: entry.card || null,
            lines: entry.lines.map(function (line) {
                return [line.name || null, line.tag || '', line.text || '', line.to || null, !!line.inline];
            })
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
        this.playing = options.playing || null;       // what the host is told when a game comes onto the page (``toScreen``)
        this.clock = options.clock || {set: function (fn, ms) { return setTimeout(fn, ms); }, clear: function (id) { clearTimeout(id); }};
        this.store = options.store || storage();
        this.timers = {};
        this.screen = 'setup';
        this.form = null;
        this.codex = null;
        /** The codex (图鉴), beside the form as the server sends it (``presenter.codex_view``): what the set-up's key opens.
         *  Nothing of it reaches the server.  The page keeps where in it the player is -- which tab, group and entry are
         *  shown (``codexView``), whether the codex stands on the page (``codexOn``) and whether an entry stands in place of
         *  the list on a phone held upright (``atEntry``) -- and nothing more: ``readCodex`` reads it, and the page draws it. */
        this.codexOn = false;
        this.codexView = null;
        this.atEntry = false;
        this.stats = null;
        this.themeName = '';
        this.model = null;
        this.choice = new Choice();             // what was clicked for the request waited with now
        this.queue = [];                        // answers still to send of one arrangement of the tray (presenter.followed)
        this.armed = '';                        // the button that waits for its second click: resign or leave
        this.note = '';                         // why a step was refused
        this.warn = '';                         // why a game could not be started
        this.status = '';                       // what the server says of itself, or that it is gone
        this.stageCards = [];                   // the cards of the action shown before this one
        this.bubbles = {};                      // how much vigour a seat lost, for a moment, by seat
        this.vigour = {};                       // the vigour of every seat as the model before showed it
        this.hits = {};                         // what every seat lost (above zero) or gained since then, by seat, until the page shows it
        this.lines = [];                        // the log as it is shown
        this.lastSetup = null;
        this.answered = -1;                     // the request answered last, until the next model comes
        this.game = 0;                          // counts the games begun: the log is a new one each time
        this.seed = '';                         // what stands in the field of the seed (the page's, not the game's)
        this.auto = false;
        this.gone = false;                      // the server is no longer there
        this.art = options.art || '/art/';
        this.sprites = spritesAt(options.sprites);
    /** Where the host keeps sprites for the heroes the theme has no portrait of (``spriteOf``), or null. */
        this.logLevel = Number(this.read('log_level', 1)) === 0 ? 0 : 1;
        this.logOpen = this.read('log_open', null);
        this.logOpen = this.logOpen === null ? null : String(this.logOpen) === 'true';
        /** The level the log is shown at and whether the player last had it open: null where nothing was kept, and the page
         * then has it open on a window wide enough for it and shut to a strip on a narrower one (ui/page.py). */
        /** Where the pictures of the theme are given from (the game's server under /art/, the lobby of Pokemon
         * Battle Env under /shark/art/): an address of art in the model (``art/card/tao.png``) is fetched from
         * ``artUrl(this.art, address)``. */
        var page = this;
        this.speed = this.read('speed', 1);
        this.speed = SPEEDS.indexOf(Number(this.speed)) >= 0 ? Number(this.speed) : 1;
        // 简易版 (2026-12-29, the user's word: 牌面不显示绘画，只有牌名的字): on, every card of the page is drawn as
        // paper -- the words on it, no picture of the theme (``placeFace``; ui/art.py, ``Art.simple``, on the desktop)
        this.simple = String(this.read('simple', '0')) === '1';
        this.chosen = {};
        ['mode', 'difficulty', 'hero', 'identity', 'pool'].forEach(function (key) {
            var kept = page.read(key, '');
            page.chosen[key] = kept === null || kept === undefined ? '' : String(kept);
        });
        // how the page marks the identities it cannot see (2026-12-29): 自动 where nothing was kept
        this.chosen.marks = this.read('marks', AUTO) === MANUAL ? MANUAL : AUTO;
        /** The marks the player set by hand in the game on the page, a seat by the role it is marked with (``Client.mark``): none at the
         *  opening of a game.  The server keeps them for the models it sends (``marks`` of a message): they are not the game's. */
        this.marks = {};
        this.pickedHero = null;
        this.packsKept = [];
        /** The packs that were on last while the heroes named after Pokémon were drawn from: what is on again when the
         * player comes back to that pool (the base pack where there were none). */
    }

    /** A game came onto the page or went off it: the host is told (``mount``'s ``playing``) -- the lobby of Pokemon Battle Env
     *  hides the head of its page while a game is on, as it does for a battle (2026-12-12, the user's sixth list, item 4).
     *  Said when the screen changes, and only then: a game begun again goes from its end to its first model without a
     *  word in between (``start`` changes the screen silently). */
    Client.prototype.toScreen = function (screen) {
        if (screen === this.screen) return;
        this.screen = screen;
        if (this.playing) this.playing(screen === 'game');
    };

    /** The level the log is shown at (0 the battle, 1 everything); ``logShown`` is what stands in it then. */
    Client.prototype.logShown = function () {
        return logBlocks(this.lines, this.logLevel);
    };

    Client.prototype.setLogLevel = function (level) {
        level = Number(level) === 0 ? 0 : 1;
        if (level !== this.logLevel) {
            this.logLevel = level;
            this.keep('log_level', level);
            this.touch();
        }
    };

    /** The player opened or shut the log: it is kept, and it stays so at every width. */
    Client.prototype.setLogOpen = function (on) {
        on = !!on;
        if (on !== this.logOpen) {
            this.logOpen = on;
            this.keep('log_open', on);
            this.touch();
        }
    };

    /** The key of the log on the line above the table was pressed: the log is turned over from the state shown, not only
     * from what was kept.  Where nothing was kept (``logOpen`` null) it stands open on a page ``wide`` enough for it -- the page
     * says whether it is (``LOG_FROM``) -- and shut under that; so the key shuts it there at its first press.  (2026-12-12:
     * until then the first press left it open on a wide page.  The key of the desktop page does the same, ui/page.py,
     * ``_log_toggled``.) */
    Client.prototype.toggleLog = function (wide) {
        this.setLogOpen(!(this.logOpen === null ? !!wide : this.logOpen));
    };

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
        else if (message.kind === 'table') this.gotTable(message.view, !!message.again);
        else if (message.kind === 'refused') this.gotRefused(message);
        else if (message.kind === 'status') this.say(message.text || '');
    };

    Client.prototype.say = function (text) {
        this.status = text;
        this.touch();
    };

    Client.prototype.gotForm = function (message) {
        this.form = message.form;
        this.codex = message.codex || null;
        this.stats = message.stats || null;
        this.themeName = message.name || '';
        // a hero kept that is not in the pool kept (or the form's first) -- among the packs that are on, for the wild
        // kingdom -- gives way to a drawn one, as the desktop's does
        if (this.chosen.hero && !this.heroes().some(function (hero) { return hero.id === this.chosen.hero; }, this)) this.chosen.hero = '';
        // the packs of heroes that are on (a pack of cards is not kept for the pool of the heroes: it is on beside any)
        this.packsKept = this.poolChoice().packs.filter(function (id) { return !isCardPack(this.form, id); }, this);
        this.toScreen('setup');
        this.model = null;
        this.choice.reset();
        this.queue = [];
        this.armed = '';
        this.note = '';
        this.auto = false;
        this.stopTimers();
        this.touch();
    };

    Client.prototype.gotTable = function (view, again) {
        if (!view || view.view !== VERSION) {
            this.say(OTHER_VERSION);
            return;
        }
        if (again && this.model) {
            // the moment shown already, sent again because the marks of identity were set (``Client.mark``): only the model changes.
            // Nothing else is done again -- what the page answered stays answered (to forget it would answer a pause twice), the
            // lines of the log are on the page, and no card flies or shakes once more
            this.model = view;
            this.touch();
            return;
        }
        this.answered = -1;
        this.model = view;
        if (view.draft) {
            // the pick of heroes (选将, ``engine/draft.py``): the game has no table yet, and its screen asks the
            // one answer (``drawDraft``); the log's lines are the picks said so far
            this.toScreen('draft');
            this.pickedHero = null;
            this.warn = '';
            this.note = '';
            this.stop('note');
            this.bubbles = {};
            this.stageCards = [];
            view.log.forEach(function (line) {
                this.lines.push({turn: line.turn, text: shownLog(line), private: !!line.private, parts: line.parts,
                                 kind: line.kind || 'other', level: line.level === 0 ? 0 : 1, owner: line.owner || ''});
            }, this);
            this.arm();
            this.touch();
            return;
        }
        this.toScreen('game');
        this.warn = '';
        this.choice.sync(view);                  // what was chosen for another request does not stand
        this.note = '';
        this.stop('note');
        // ``stageCards``: what the stage showed, for ``findCard`` -- the model itself keeps the pair now
        // (2026-12-19), so this is a plain copy of what the stage carries
        this.stageCards = view.stage.cards.slice(0, 2);
        this.bubbles = {};
        // what every seat lost or gained since the model before (ui/fx.py, ``SharkPage._lost``): a number rises from the card of
        // each on the page, and the card of one that lost shakes.  The figure is read off the two models: the rules say it in a
        // sentence, not as a number
        var was = this.vigour, page_ = this;
        this.vigour = {};
        this.hits = {};
        view.seats.concat([view.me]).forEach(function (seat) {
            page_.vigour[seat.id] = seat.hp;
            if (was[seat.id] !== undefined && was[seat.id] !== seat.hp) page_.hits[seat.id] = was[seat.id] - seat.hp;
        });
        if (view.stage.damage) {
            // what is written on the card of a seat that lost: what the rules said of it, without its own name -- the
            // card is its own (``stage.lines``, 2026-12-13) --, or the word of the action where nothing was said
            // (ui/table_view.py, ``hit_words``)
            var bubbles = this.bubbles;
            view.stage.targets.forEach(function (seat) {
                bubbles[seat] = (view.stage.lines && view.stage.lines[seat]) || view.stage.line || view.stage.text;
            });
        }
        this.stop('bubble');
        if (view.stage.damage) this.after('bubble', BUBBLE_FOR, this.bubblesGone.bind(this));
        var lines = this.lines;
        view.log.forEach(function (line) {
            lines.push({turn: line.turn, text: shownLog(line), private: !!line.private, parts: line.parts,
                        kind: line.kind || 'other', level: line.level === 0 ? 0 : 1, owner: line.owner || ''});
        });
        if (lines.length > KEEP_LOG) this.lines = lines.slice(lines.length - KEEP_LOG);
        if (isOver(view) || spectating(view)) this.disarm();
        var follow = followed(view, this.queue);
        if (follow !== null) {
            // the request is one the tray's arrangement answers: its answer goes at once, and the page is drawn for the
            // request that comes of it
            this.queue.shift();
            this.answer(follow, true);
            return;
        }
        this.queue = [];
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

    /** Give the server an answer to the request the page shows; False when that one was answered already.  An answer
     * that is not one the tray left to send puts an end to those. */
    Client.prototype.answer = function (payload, queued) {
        var request = requestOf(this.model);
        if (this.gone || !request || request.id === this.answered) return false;
        if (!queued) this.queue = [];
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

    /** One of the set-up's choices was made (the button of a mode, a difficulty or a pool of heroes; a hero, a role).
     * Another pool of heroes: the hero chosen stays where it is in this pool, else one is drawn again
     * (``SetupPanel._pool_changed`` of the desktop page). */
    Client.prototype.choose = function (key, id) {
        if (key === 'pool') {
            // the pool as a set-up writes it: with the packs of heroes that were on last where it is theirs (the base
            // pack where there were none -- the draft has the base pack on by default), and the packs of cards that are on
            this.chosen.pool = poolWritten(id, this.cardPacksOn().concat(id === packsPool(this.form) ? this.basePacks() : []), this.form);
        } else if (key === 'pack') {
            var on = this.packsOn().slice(), at = on.indexOf(id), cards = this.cardPacksOn();
            if (isCardPack(this.form, id)) {
                // a pack of cards: on or off as the player pleases, beside any pool, and no hero is drawn from it
                this.chosen.pool = poolWritten(this.poolChoice().pool, at >= 0
                    ? on.filter(function (item) { return item !== id; }) : on.concat([id]), this.form);
                this.touch();
                return;
            }
            on = on.filter(function (item) { return cards.indexOf(item) < 0; });
            if (at >= 0) {
                if (on.length === 1) return;             // the last pack of heroes on stays on: a pool has heroes
                on.splice(on.indexOf(id), 1);
            } else {
                on.push(id);
            }
            this.chosen.pool = poolWritten(this.poolChoice().pool, on.concat(cards), this.form);
            this.packsKept = on;
        } else {
            this.chosen[key] = id;
        }
        if (this.chosen.hero && !this.heroes().some(function (hero) { return hero.id === this.chosen.hero; }, this)) this.chosen.hero = '';
        this.touch();
    };

    /** The packs that were on last, or the base pack alone where there were none. */
    Client.prototype.basePacks = function () {
        if (this.packsKept.length) return this.packsKept.slice();
        var base = this.packs().find(function (item) { return item.base; }) || this.packs()[0];
        return base ? [base.id] : [];
    };

    /** Whether ``heroId`` is one of the heroes of ``pool``. */
    function inPool(heroId, pool) {
        return !!pool && pool.heroes.indexOf(heroId) >= 0;
    }

    /** The pools of heroes the form names (none in a form without them: then every hero is offered and no pool is sent). */
    Client.prototype.pools = function () {
        return this.form && this.form.pools ? this.form.pools : [];
    };

    /** The pool of heroes chosen: the one kept that the form has, else the first of the form; null where the form names none. */
    /** What the page shows as chosen of the pool: the key of the pool that is on and the packs that are on
     * (``presenter.pool_chosen``); ``chosen.pool`` is the pool as a set-up writes it. */
    Client.prototype.poolChoice = function () {
        return poolChosen(this.chosen.pool, this.form);
    };

    /** The pool of heroes chosen: the one kept that the form has, else the first of the form; null where the form names none. */
    Client.prototype.pool = function () {
        var pools = this.pools(), id = this.poolChoice().pool;
        return pools.find(function (item) { return item.id === id; }) || pools[0] || null;
    };

    /** The packs of the wild kingdom the form names (none in a form without them). */
    Client.prototype.packs = function () {
        return this.form && this.form.packs ? this.form.packs : [];
    };

    /** The packs that are on: those of the pool chosen where it is theirs; beside it the keys keep what was on last (as
     * the desktop's do, hidden), and nothing is drawn from them. */
    Client.prototype.packsOn = function () {
        var on = this.poolChoice().packs, pool = this.pool();
        // beside the pool of the packs the keys keep what was on last (hidden); there the packs of cards alone can be on
        return on.length || !pool || pool.id === packsPool(this.form) ? on : this.packsKept;
    };

    /** The packs of cards that are on (``packsOn``): beside any pool of heroes. */
    Client.prototype.cardPacksOn = function () {
        return this.poolChoice().packs.filter(function (id) { return isCardPack(this.form, id); }, this);
    };

    /** The pool as a set-up writes it: the pool chosen, with the packs that are on where it is the wild kingdom's
     * (``presenter.pool_written``); empty where the form names no pool. */
    Client.prototype.poolWritten = function () {
        var pool = this.pool();
        return pool ? poolWritten(pool.id, this.packsOn(), this.form) : '';
    };

    /** The heroes the set-up offers: those of the pool chosen, in the order of the form -- for the wild kingdom those
     * of the packs that are on. */
    Client.prototype.heroes = function () {
        var heroes = this.form ? this.form.heroes : [], pool = this.pool();
        if (!pool) return heroes;
        var offered = heroesOffered(this.form, pool.id, this.packsOn());
        return heroes.filter(function (hero) { return offered.indexOf(hero.id) >= 0; });
    };

    /** ``chosen``: mode, difficulty, hero (empty: drawn), identity (empty: drawn), pool (the pool of heroes drawn from; where
     *  it is not said, the pool chosen now) and seed (a whole number, or null when left empty -- and 0 is as good as empty,
     *  as on the desktop). */
    Client.prototype.start = function (chosen) {
        if (this.gone || !this.form) return;            // nothing to choose from: no game
        this.game += 1;
        this.screen = 'setup';                   // the table comes with the first model of the game
        this.model = null;
        var pool = chosen.pool !== undefined ? chosen.pool : (this.pool() ? this.pool().id : '');
        // the pick of heroes (选将) rides on 随机武将 since 2026-12-29: a game whose hero is drawn asks the
        // candidates at the table (``engine/draft.py``), a named hero does not
        var setup = {mode: chosen.mode, difficulty: chosen.difficulty, hero: chosen.hero || null,
                     identity: chosen.identity || null, seed: chosen.seed ? chosen.seed : null, pool: pool || null,
                     pick: !chosen.hero};
        this.warn = '';
        this.status = '';
        this.lastSetup = {mode: setup.mode, difficulty: setup.difficulty, hero: setup.hero, identity: setup.identity,
                          pool: setup.pool, pick: setup.pick, seed: null};
        var page = this;
        ['mode', 'difficulty', 'hero', 'identity'].forEach(function (key) { page.keep(key, chosen[key] || ''); });
        this.keep('pool', (chosen.pool !== undefined ? chosen.pool : this.chosen.pool) || '');
        this.choice.reset();
        this.lines = [];
        this.stageCards = [];
        this.bubbles = {};
        this.vigour = {};
        this.hits = {};
        this.answered = -1;
        this.note = '';
        this.marks = {};                               // the marks of identity are the game's: none at its opening
        this.stopTimers();
        var opened = {v: VERSION, kind: 'open', mode: setup.mode, difficulty: setup.difficulty, hero: setup.hero,
                      identity: setup.identity, seed: setup.seed};
        if (setup.pool) opened.pool = setup.pool;      // which heroes are drawn from: the pool chosen (a form that names none sends no pool)
        if (setup.pick) opened.pick = true;            // the pick of heroes (选将): the heroes are chosen, not drawn
        // how the page marks the identities (``marks``): said always -- the way kept from the settings of the game before (``Client.setMarks``)
        opened.marks = (chosen.marks !== undefined ? chosen.marks : this.chosen.marks) === MANUAL ? MANUAL : AUTO;
        this.send(opened);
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

    /** The play phase: the card ``cardId`` of the hand is put down as the one chosen -- what a click on a card that is not
     *  down does (``Client.clickCard``), and what a drag of one begins with (``dragOf``, ``Client.dropCard``).  It is what it is:
     *  what can be done with it without a skill, or, when only one skill can use it, that skill with it -- a card two of them
     *  are used as one is not put down alone (``clickCard`` looks that first).  What was down before gives way, the seats chosen
     *  with it included.  ``cardId`` is one of the cards that can be clicked now (``plan``'s ``clickable``). */
    function cardDown(model, choice, cardId) {
        var request = model.request;
        var view = plan(model, choice);                       // puts the choice right, and says in what order the skills stand
        var own = request.actions.filter(function (action) {           // a card two of them are used as one comes by its button
            return cardsOf(action).indexOf(cardId) >= 0 && ofTheHand(model, action) && cardsOf(action).length === 1;
        });
        var ids = view.skills.map(function (entry) { return entry.id; });
        choice.skill = own.some(function (action) { return !action.skill; }) ? null
            : own.map(function (action) { return action.skill; })       // the first in the region, were there several
                .reduce(function (first, skillId) { return ids.indexOf(skillId) < ids.indexOf(first) ? skillId : first; });
        choice.cards = [cardId];
        choice.targets = [];
    }

    /** The card ``cardId`` of the hand is dragged: what letting it go comes to, by where (``presenter.drag_of``).
     *  ``table`` is the answer it comes to on the middle of the table -- a use that names no seat to choose, or the person's own
     *  seat alone --, and null where a seat is to be chosen.  ``seats`` are the seats it can be let go on, each with what that
     *  comes to: the answer, or null where the seat is the first of two an action names (借刀杀人), which then stays chosen for the
     *  second to be clicked.  ``choice`` is not touched.  Null where the card cannot be dragged now. */
    function dragOf(model, choice, cardId) {
        var request = model.request;
        if (!request || !waitsForPerson(model) || choice.by_skill) return null;
        if (plan(model, choice).clickable.indexOf(cardId) < 0) return null;
        if (request.kind === PROMPT) return dragOfPrompt(model, choice, cardId);   // a response: 打出 on the table
        var trial = choice.copy();
        trial.asKind = null;                                  // the drag is a way of its own: the menu of kinds is not behind it
        cardDown(model, trial, cardId);
        var view = plan(model, trial);
        if (!sameList(trial.cards, [cardId]) || view.buttons.length) return null;
        var seats = view.targetable.map(function (seatId) {
            var other = trial.copy();
            clickSeatRules(model, other, seatId);
            return [seatId, plan(model, other).answer];
        });
        return {card: cardId, table: tableAnswer(model, trial), seats: seats};
    }

    /** A prompt waits with (``dragOf``, ``presenter._drag_of_prompt``): what letting the card ``cardId`` of the hand come to --
     *  null where this prompt is not one a drag answers.  A drag answers what the card's click answers (``clickCard`` puts the
     *  card's option down, the key that confirms sends it): it is offered where that option plays the card in answer
     *  (``RESPONSES``), where the card alone is a whole answer to the prompt (a prompt that takes more than the one card, a 段's
     *  places asked in their order, an arrangement of the tray that is several answers, are answered as they always were, by the
     *  click and the key that confirms), and where the card is one of the hand's -- a card of mine on loan in the row of the hand
     *  is answered by its click, as it was.  There are no seats: the middle of the table is the one place. */
    function dragOfPrompt(model, choice, cardId) {
        var request = model.request;
        if (segmentOf(request) !== null) return null;
        var piece = model.hand.find(function (item) { return item.id === cardId; });
        if (!piece || !piece.option) return null;
        var option = request.options.find(function (item) { return item.id === piece.option; });
        if (!option || RESPONSES.indexOf(option.category) < 0) return null;
        var trial = choice.copy();
        pick(request, trial, piece.option);
        var view = plan(model, trial);
        if (view.answer === null || view.queue.length) return null;
        return {card: cardId, table: view.answer, seats: []};
    }

    /** The play phase, ``trial`` a choice with a card of the hand down: what letting it go on the middle of the table comes to
     *  (``presenter._table_answer``) -- the card alone where its use names no seat, and with the person's own seat where it names
     *  that one --, and null where a seat other than the person's is to be chosen. */
    function tableAnswer(model, trial) {
        trial.targets = [];
        var view = plan(model, trial);
        if (view.answer === null && view.targetable.indexOf(model.me) >= 0) {
            trial.targets = [model.me];
            view = plan(model, trial);
        }
        return view.answer;
    }

    /** The card ``cardId`` of the hand, dragged, was let go at ``where`` -- ``TABLE``, the middle of the table, or the id of a
     *  seat: what that comes to (``presenter.drop_card``).  Where the card can be used, what is chosen becomes what a click on
     *  the card and a click on that seat would have made, and the answer is given where the choice is whole; anywhere else
     *  nothing is answered and nothing that was chosen before is touched. */
    function dropCard(model, choice, cardId, where) {
        var drag = dragOf(model, choice, cardId);
        if (drag === null) return null;
        var trial = choice.copy();
        if (model.request.kind === PROMPT) {
            // a response: the middle of the table is the one place; the card's option goes down, as a click's would
            if (where !== TABLE) return null;
            pick(model.request, trial, model.hand.find(function (item) { return item.id === cardId; }).option);
        } else {
            trial.asKind = null;
            cardDown(model, trial, cardId);
            if (where === TABLE) {
                if (drag.table === null) return null;
                tableAnswer(model, trial);                    // puts the person's own seat down where the use is for it
            } else {
                if (!drag.seats.some(function (seat) { return seat[0] === where; })) return null;
                clickSeatRules(model, trial, where);
            }
        }
        choice.asked = trial.asked;
        choice.cards = trial.cards;
        choice.skill = trial.skill;
        choice.by_skill = trial.by_skill;
        choice.targets = trial.targets;
        choice.chosen = trial.chosen;
        choice.default = trial.default;
        choice.asKind = trial.asKind;
        return plan(model, choice).answer;
    }

    /** A card of the hand was clicked.  In a prompt its answer goes down or comes up.  In the play phase a card is
     * what it is: what can be done with it without a skill is chosen, or, when only one skill can use it, that skill
     * with it.  While a skill chosen by its button stands, the card is chosen within it.  Nothing is answered at once:
     * the key that confirms sends what is whole (until 2026-12-25 a trick that named every seat it is for by rule was
     * played the moment its card was clicked: the user's word of that day was that the click chose it and 使用 sent it). */
    Client.prototype.clickCard = function (cardId) {
        var model = this.model;
        if (!model || !waitsForPerson(model)) return this.cameTo(null);
        var request = model.request, choice = this.choice;
        if (request.kind === PROMPT) {
            // a card of the hand, or one of mine on loan in its row
            var card = model.hand.concat(loansOf(model)).find(function (item) { return item.id === cardId; }) || null;
            if (card && card.option) pick(request, choice, card.option);
            return this.cameTo(null);
        }
        var view = plan(model, choice);                       // puts the choice right, and says which cards can be clicked
        if (view.clickable.indexOf(cardId) < 0) return this.cameTo(null);
        if (choice.by_skill) {
            choice.cards = cardsAfter(Object.assign({}, request, {actions: scopeOf(request, choice)}), choice.cards, cardId);
            choice.targets = [];
        } else if (choice.cards.indexOf(cardId) >= 0) {       // clicked again: it comes up, and leaves the skill it led into
            choice.skill = null;
            choice.cards = [];
            choice.targets = [];
        } else {
            cardDown(model, choice, cardId);
        }
        return this.cameTo(null);
    };

    /** A seat's plate was clicked: in the play phase the seat is chosen for what is down, or let go; in a prompt the
     * option that names the seat goes down or comes up -- and where the prompt takes one answer, the click is the
     * answer (``answeredNow``). */
    /** The play phase: the seat ``seatId`` is clicked for what is down -- chosen, or let go where it was chosen
     *  (``presenter.click_seat``, after its checks: the seat is one that can be clicked now). */
    function clickSeatRules(model, choice, seatId) {
        var request = model.request;
        var offering = scopeOf(request, choice).filter(function (action) { return sameSet(cardsOf(action), choice.cards); });
        var multi = Math.max.apply(null, offering.map(function (action) { return action.most || 1; }).concat([1]));
        if (choice.targets.indexOf(seatId) >= 0) {
            choice.targets = choice.targets.filter(function (other) { return other !== seatId; });
        } else {
            var more = choice.targets.concat([seatId]);
            var building = offering.some(function (action) {
                return action.targets.length > choice.targets.length && action.targets.every(function (seat) { return more.indexOf(seat) >= 0; });
            });
            // a use that names several seats takes them from the first click (2026-12-17, the user's word)
            if (!choice.targets.length || aimedAt(offering, more).length || building
                || (multi > 1 && choice.targets.length < multi)) choice.targets = more;
            else choice.targets = [seatId];
        }
    }

    /** A seat's plate was clicked: in the play phase the seat is chosen for what is down, or let go; in a prompt the
     * option that names the seat goes down or comes up -- and where the prompt takes one answer, the click is the
     * answer (``answeredNow``). */
    Client.prototype.clickSeat = function (seatId) {
        var model = this.model;
        if (!model || !waitsForPerson(model)) return this.cameTo(null);
        var request = model.request, choice = this.choice;
        if (request.kind === PROMPT) {
            var option = seatOption(request, choice, seatId);
            if (option) {
                if (segmentOf(request) === null && request.max === 1) return this.cameToWord(answeredNow(model, choice, option.id));
                pick(request, choice, option.id);
            }
            return this.cameTo(null);
        }
        var view = plan(model, choice);                       // puts the choice right, and says which seats can be clicked
        if (view.targetable.indexOf(seatId) < 0) return this.cameTo(null);
        clickSeatRules(model, choice, seatId);
        return this.cameTo(null);
    };

    /** One of the buttons on the line was clicked: the answer of a prompt it stands for goes down or comes up -- and
     * where the prompt takes one answer, the click is the answer (``answeredNow``). */
    Client.prototype.clickButton = function (buttonId) {
        var model = this.model;
        if (!model || !waitsForPerson(model)) return this.cameTo(null);
        if (model.request.kind === PLAY) {
            // the menu of kinds (王牌, 2026-12-23): the kind goes down, and where nothing more is needed
            // the click is the use
            if (buttonId.indexOf('as_kind:') !== 0) return this.cameTo(null);
            var kindId = buttonId.split(':').slice(1).join(':');
            if (kindId === ownKindOf(model, this.choice.cards)) {
                this.choice.skill = null; this.choice.by_skill = false;   // its own kind: the plain use from here on
            }
            this.choice.asKind = kindId;
            var view = plan(model, this.choice);
            if (view.useOn && view.answer !== null && !view.targetable.length) return this.cameToWord(view.answer);
            return this.cameTo(null);
        }
        if (model.request.kind !== PROMPT) return this.cameTo(null);
        if (!model.request.options.some(function (option) { return option.id === buttonId; })) return this.cameTo(null);
        if (segmentOf(model.request) === null && model.request.max === 1) return this.cameToWord(answeredNow(model, this.choice, buttonId));
        pick(model.request, this.choice, buttonId);
        return this.cameTo(null);
    };

    /** A click that may answer at once (``answeredNow``): the answer is given to the server with what an arrangement
     * of the tray left to send, as ``clickTray`` gives it; a click that answered nothing is shown. */
    Client.prototype.cameToWord = function (answer) {
        if (answer === null) return this.cameTo(null);
        this.queue = plan(this.model, this.choice).queue.slice();
        return this.cameTo(answer, true);
    };

    /** An item of the tray was clicked (presenter.click_tray): in the tray that picks, its answer goes down or comes up;
     * in the tray that arranges, a card is marked or two are swapped.  A pick that is a whole answer answers at once
     * (2026-12-13): what the key that confirms does, the rest of the arrangement sent as the requests come. */
    Client.prototype.clickTray = function (zoneId, index) {
        var model = this.model, view;
        if (!model) return this.cameTo(null);
        var answer = clickTray(model, this.choice, zoneId, index);
        if (answer === null) return this.cameTo(null);
        view = plan(model, this.choice);
        this.queue = view.queue.slice();
        return this.cameTo(answer, true);
    };

    /** The clear part of a row of the tray that arranges was clicked (presenter.click_tray_row). */
    Client.prototype.clickTrayRow = function (zoneId) {
        var model = this.model;
        if (!model) return this.cameTo(null);
        clickTrayRow(model, this.choice, zoneId);
        return this.cameTo(null);
    };

    /** A button of the region of skills was clicked.  In a prompt the skill's answer goes down or comes up -- and
     * where the prompt takes one answer, the click is the answer (``answeredNow``).  In the play phase the skill is
     * chosen, and what it takes is clicked after it (a card of the hand, then the seats); one that takes nothing is
     * played at once (苦肉), and one chosen already comes up. */
    Client.prototype.clickSkill = function (skillId) {
        var model = this.model;
        if (!model || !waitsForPerson(model)) return this.cameTo(null);
        var request = model.request, choice = this.choice;
        var entry = skillsShown(model, choice).find(function (item) { return item.id === skillId; }) || null;
        if (entry === null || !entry.on) return this.cameTo(null);
        if (request.kind === PROMPT) {
            if (segmentOf(request) === null && request.max === 1) return this.cameToWord(answeredNow(model, choice, entry.option));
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
        var model = this.model, view;
        if (!model || !waitsForPerson(model)) return this.cameTo(null);
        view = plan(model, this.choice);
        // one arrangement of the tray is several answers to the rules (观星, an area with several cards): this is the
        // first, the rest are sent as the requests come (``gotTable``, ``followed``)
        this.queue = view.answer !== null ? view.queue.slice() : [];
        return this.cameTo(view.answer, true);
    };

    /** What 取消 answers now.  What was chosen on purpose is put back first -- a skill chosen with the rest; a prompt
     * is declined only when nothing of it was (what the page put down itself does not keep the prompt from being
     * declined). */
    Client.prototype.cancel = function () {
        var model = this.model;
        if (!model) return;
        var choice = this.choice, view = plan(model, choice);
        // a 段 is left whole at once, picks and all (2026-12-21, the rule of the 段: docs/PRESENTER.md, section 3); any
        // other prompt is declined only when nothing of it was chosen on purpose
        if (view.decline !== null && (segmentOf(model.request) !== null
                                      || !(choice.chosen.length && !sameList(choice.chosen, [choice.default])))) {
            return this.cameTo(view.decline);
        }
        choice.cards = [];
        choice.skill = null;
        choice.targets = [];
        choice.chosen = [];
        choice.default = null;
        choice.asKind = null;
        choice.by_skill = false;
        choice.order = null;                  // the arrangement of a tray starts over
        choice.mark = null;
        choice.note = null;
        return this.cameTo(null);
    };

    /** Whether the card ``cardId`` of the hand can be dragged now, and what letting it go comes to by where
     *  (``presenter.drag_of``): null where it cannot. */
    Client.prototype.dragOf = function (cardId) {
        if (!this.model) return null;
        return dragOf(this.model, this.choice, cardId);
    };

    /** The card ``cardId`` of the hand, dragged, was let go at ``where`` (``TABLE`` or the id of a seat): what that comes to is
     *  given to the server as a click's answer is (``presenter.drop_card``). */
    Client.prototype.dropCard = function (cardId, where) {
        if (!this.model) return this.cameTo(null);
        return this.cameTo(dropCard(this.model, this.choice, cardId, where));
    };

    /** Go on with what a click came to: an answer is given to the server; a choice that changed is shown (and what was
     * said of a refusal goes with the line that is drawn again, as on the desktop page). */
    Client.prototype.cameTo = function (answer, queued) {
        if (answer !== null) return this.answer(answer, queued);      // ``queued``: one of the answers the tray left to send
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

    // the pick of heroes (选将, ``engine/draft.py``): a candidate is clicked (again, and it comes up), and the key
    // that confirms sends it -- as the desktop's screen answers (``ui/draft.py``)

    /** A candidate of the draft was clicked: it is the one the key that confirms sends.  One another seat's pick
     * has taken (the lord's, before the others choose) is not clickable. */
    Client.prototype.clickCandidate = function (heroId) {
        var model = this.model, request = model && requestOf(model);
        if (!model || !model.draft || !request || request.id === this.answered) return this.cameTo(null);
        if (!request.options.some(function (option) { return option.id === heroId; })) return this.cameTo(null);
        this.pickedHero = this.pickedHero === heroId ? null : heroId;
        this.touch();
    };

    /** The key that confirms of the draft: the hero picked goes to the server. */
    Client.prototype.confirmPick = function () {
        var model = this.model, hero = this.pickedHero;
        if (!model || !model.draft || !hero) return;
        this.pickedHero = null;
        this.answer({type: 'pick', hero: hero});
    };

    /** The way the page marks the identities it cannot see -- 自动 or 手动 --, chosen among the settings of a game (the user's word of
     *  2026-12-29: 手动/自动标记身份的按钮，可以放在游戏内的设置里切换，而不是在主界面切换; until then two keys of the set-up).  Kept,
     *  like the rest of the choice, so that the games to come open by it; and where a game of identities is on the page the server is told
     *  the way at once, with every mark set by hand -- kept whatever the way is --, and sends the model again by it (``again``).  The way a
     *  game marks by is the model's still: nothing is sent where it says this way already, nor where the game has no marks. */
    Client.prototype.setMarks = function (mode) {
        mode = mode === MANUAL ? MANUAL : AUTO;
        this.chosen.marks = mode;
        this.keep('marks', mode);
        var marks = this.model && this.model.marks;
        if (!this.gone && this.screen === 'game' && marks && marks.mode !== mode) {
            this.send({v: VERSION, kind: 'marks', mode: mode, roles: Object.assign({}, this.marks)});
        }
        this.touch();
    };

    /** The player marked the seat ``seatId`` with the role ``roleId`` by hand, or cleared the mark of it (no role).  The marks are
     *  the server's to show: it is told all of them and sends the model again with them (``again``).  Nothing is sent where no game
     *  is on the page, nor where the game on it does not mark by hand (the way is the model's: a game goes on marking its own way
     *  whatever the set-up's keys say since) -- then a label is no list and nothing calls this. */
    Client.prototype.mark = function (seatId, roleId) {
        var marks = this.model && this.model.marks;
        if (this.gone || !this.model || this.screen !== 'game' || !marks || marks.mode !== MANUAL) return;
        if (roleId) this.marks[seatId] = roleId;
        else delete this.marks[seatId];
        this.send({v: VERSION, kind: 'marks', mode: MANUAL, roles: Object.assign({}, this.marks)});
    };

    function readResign(page) {
        var model = page.model;
        return !!model && model.result === null && !spectating(model);
    }

    /** The one key of the speed: on to the next of ``SPEEDS`` (1x, 2x, 4x, 1x). */
    Client.prototype.cycleSpeed = function () {
        this.setSpeed(SPEEDS[(SPEEDS.indexOf(this.speed) + 1) % SPEEDS.length]);
    };

    Client.prototype.setSpeed = function (speed) {
        speed = SPEEDS.indexOf(speed) >= 0 ? speed : 1;
        this.speed = speed;
        this.keep('speed', speed);
        if (this.model) this.arm();
        this.touch();
    };

    /** The key 简易: every card of the page is drawn as paper from now on, or as the theme has it again.  What is on
     *  the page is drawn again whole -- the cards keep their nodes only while what they show is what it was (the stage
     *  keeps them by the id and the size; ``Page.drawGame`` empties what it kept where the mode turned), so a card is
     *  never left drawn as it was. */
    Client.prototype.setSimple = function (on) {
        on = !!on;
        this.simple = on;
        this.keep('simple', on ? '1' : '0');
        this.touch();
    };

    Client.prototype.toggleSimple = function () {
        this.setSimple(!this.simple);
    };

    Client.prototype.setAuto = function (on) {
        this.auto = !!on;
        if (this.model) this.arm();
        this.touch();
    };

    root.PokeShark = {
        version: VERSION, read: read, readForm: readForm, readCodex: readCodex, Client: Client,
        plan: plan, Choice: Choice, cardsDown: cardsDown,          // the page's copy of the presenter's rules
        dragOf: dragOf, dropCard: dropCard, TABLE: TABLE,          // ... of a card dragged to where it is used
        trayOf: trayOf, clickTray: clickTray, clickTrayRow: clickTrayRow, followed: followed,
        waitsForPerson: waitsForPerson, tooltipOfCard: tooltipOfCard, tooltipOfSeat: tooltipOfSeat, cardWords: cardWords,
        markWords: markWords, beliefsWords: beliefsWords, AUTO: AUTO, MANUAL: MANUAL
    };

    // -- drawing a reading into an element ---------------------------------------------------------------------------

    var SVG = 'http://www.w3.org/2000/svg';
    var ICON = [39, 55];
    var PHONE_CARD = [64, 90];
    /* compact card size used in the single-row phone hand (2026-12-13; 2026-12-18 a step smaller, on the user's word:
     * the hand and the skill buttons of a phone give their room to the other seats' cards): keeps the same aspect ratio
     * as ``hand`` (104 x 146), the exposed strip stays >= 40.  No gap between the cards (2026-12-19, the user's word:
     * the cards need no air between them): they stand one against the next, and overlap only once the row is too long */
    var PHONE_HAND_HEIGHT = 104, PHONE_HAND_RAISED = 10, PHONE_HAND_BOTTOM = 4, PHONE_HAND_SIDE = 4, PHONE_HAND_GAP = 0,
        PHONE_LOAN_GAP = 10, PHONE_HAND_LEAST = 40;
    /* a card of the hand dragged to where it is used (2026-12-25, the user's word: 手牌使用拖动法使用; ``Page.dragStart``) */
    var DRAG_SLOP = 8, DRAG_TOUCH_SLOP = 12;
    /* how far the pointer goes, its button or finger down on a card of the hand, before the card is dragged (px): a finger is less exact
       than a mouse */
    var DRAG_LIFT = 0.75;
    /* a finger: the copy of the card stands this share of its height above it, that the seat under the finger is seen */
    var DRAG_BACK_MS = 160;
    /* let go where it is not used: the copy glides back into the hand in this time */
    var DRAG_GLIDE_MS = 120, DRAG_GAP = 8, DRAG_EDGE = 4, DRAG_HIDDEN = 0.35, DRAG_CLICK_MS = 60;
    /* the copy changes where it stands to the pointer -- under it, or beside the card of a seat it is over (``Page.copyAt``) --: it
       glides there in this time (``Page.glide``); ``DRAG_GAP`` is the air between that card and the copy beside it, ``DRAG_EDGE`` the
       air the copy keeps to the sides of the window, ``DRAG_HIDDEN`` over how much of the smaller of the copy and the card of another
       seat the two must cover for that side to hide that card (``Page.docked``), ``DRAG_CLICK_MS`` how long after a drag the click the
       browser may send for its release is kept from being a click on the card (``Page.keepClick``) */
    var SEAT_PAD = 3;
    /* the card of a seat with the room round it (ui/seat.py, ``SPECS`` and ``PAD``): the whole one and the compact one */
    var SEAT = {standard: [140 + 2 * SEAT_PAD, 176 + 2 * SEAT_PAD], compact: [108 + 2 * SEAT_PAD, 108 + 2 * SEAT_PAD]};
    var PLATE = SEAT.standard;
    var SHORT = 150, TOP_ROW = SEAT.standard[1] + 8 + SHORT, PILES = [118, 94], ROW_PILES = 126, LOG_FROM = 1100, TRAY_LEAST = [310, 120];
    /* a stage shorter than ``SHORT`` has its sentence at the left of its cards; how tall the table has to be for a row of
     * whole cards along its top with such a stage under it (``TOP_ROW``); the room the piles take at the end of a row; from
     * what width of the page the log stands open where nothing was kept; how much of a stage the tray needs to stand in it */
    /* the broad card (ui/seat.py, ``broad`` and ``BROAD_FRAME``; 2026-12-20, the user's UI kit, whose own cards are laid so: 角色区域使用横向
     * 信息卡片): the portrait square at the left, as large as the table has room for, and the name, the vigour and the equipment in a
     * column beside it.  What the card is wider than its portrait; how large the portrait is at the least (under it a table has not the
     * room and the seats stand as they did) and at the most; what the pill of the stage's sentence takes over the bare words; the least
     * width of the stage between the two sides of the horseshoe; how many seats one of its sides holds (ui/table_view.py,
     * ``AROUND``); what the widget of a broad card is wider and taller than its portrait (its own frame and its room) */
    var BROAD_FRAME = 156, BROAD_ROOM = BROAD_FRAME + 2 * SEAT_PAD, BROAD_DOWN = 12 + 2 * SEAT_PAD;
    var BROAD_LEAST = 64, BROAD_MOST = 176, BROAD_STEP = 16, PILL = 12, STAGE_SIDE = 300, UP_SIDE = 2;
    /* what the stage keeps over a card it draws and under it (its sentence and its targets; ``stageSize``), how tall it has to be to
     * draw the wide card and to draw the hand's own (ui/table_view.py, ``STAGE_ROOM``, ``STAGE_WIDE`` and ``STAGE_HAND``), and what
     * the horseshoe leaves it under the top row on a table so tall (``stageLeast``): room for the card the hand draws on that page,
     * that the cards of the table and those of the hand are one size (2026-12-20, the user's word: 和牌桌上的对齐) */
    var STAGE_ROOM = 90, STAGE_WIDE = CARD_SIZES.wide[1] + STAGE_ROOM, STAGE_HAND = CARD_SIZES.stage[1] + STAGE_ROOM;
    var HAND = [104, 146], HAND_HEIGHT = 176, HAND_RAISED = 24, HAND_BOTTOM = 6, HAND_SIDE = 6, HAND_GAP = 0;   // no gap between two whole cards (2026-12-19, the user's word), as on the phone
    var LOG_ICONS = {use: '\u2192', response: '\u25c7', damage: '\u25bc', heal: '\u25b2', equip: '\u25c6', skill: '\u2605',
                     judgement: '\u25a1', draw: '\u25b3', discard: '\u25bd', gain: '\u203b', result: '\u25a0'}, LOG_MARK = '\u00b7';
    /* what stands before a line of the log by its kind (presenter.LOG_ICONS, LOG_MARK) */
    var HAND_WHOLE = ['hand', 'small', 'mid'], HAND_SHRUNK = HAND_WHOLE.concat(['mini']), HAND_LEAST = 4, HAND_READABLE = 30;
    /* ... and with the cards of mine on loan in the row too: down to the mini card where they leave the hand no room even as
       narrow as HAND_LEAST (the least a card shows on a desk: --sk-hand-least of shark.css) -- save where that leaves the hand
       less than HAND_READABLE of its cards, where it goes down a size first (ui/hand.py, ``READABLE``) */
    /* the widest card of the hand ('wide', 128 x 180) stands first among the whole sizes on a page at least ``WIDE_LEAST`` tall,
     * in a row of ``WIDE_HEIGHT`` (ui/hand.py, ``WIDE`` and ``WIDE_LEAST``; 2026-12-20, the user's word: the suit and the rank of
     * a card of the hand were too small to read): a card of the hand is a fifth of the page's height in the UI kit, 215 px at
     * most, and the wide card is that on a page of 900.  It is the stage's widest card from the same height (``stageSize``): on a
     * page the cards of the table and those of the hand are one size (the user's word again that day: 和牌桌上的对齐).  Under
     * it the hand is as it was, 104 x 146 at the largest -- and keeps that card as the wide one is kept: a hand too long for the
     * largest card of its page keeps it, one card under the next, while each shows ``WIDE_READABLE`` (``HAND_READABLE``) of itself */
    var WIDE = 'wide', WIDE_LEAST = 760, WIDE_HEIGHT = CARD_SIZES.wide[1] + HAND_RAISED + HAND_BOTTOM, WIDE_ROW = WIDE_HEIGHT + 4;
    /* what each card of a hand too long for the wide card still shows of itself at the wide card, its cards one under the next (``READABLE``
     * of the hand card, as much of the wide one: ui/hand.py, ``WIDE_READABLE``) */
    var WIDE_READABLE = Math.round(HAND_READABLE * CARD_SIZES.wide[0] / CARD_SIZES.hand[0]);
    /* between the cards of the hand and the first of the cards of mine on loan at the right end of the row (ui/hand.py ``LOAN_GAP``) */
    var LOAN_GAP = 16;
    /* the sizes a card of the hand is drawn in while its cards stand side by side, the largest first (ui/hand.py, ``WHOLE``): the
       largest at which the whole hand fits the room is the one drawn; where none fits the hand is overlapped at the largest */
    var TURNED = ['judgement', 'judgement_replace'];
    /* the kinds of action whose card is turned over on the stage (ui/fx.py, ``TURNED``) */
    var SETTLED = ['result', 'draw', 'discard'];
    /* the kinds of action after which the cards on the stage are a settlement that is done, and stand half-seen (2026-12-20,
     * the user's word: 结算完成的牌淡出为半透明; ui/fx.py, ``SETTLED``): ``result`` is the engine's word that the resolution of a
     * card or a skill is over, and what the draw and the discard leave on the stage is over.  A damage is told in the middle of an
     * exchange: the cards stand whole then.  And they stand half-seen whenever the person's own play phase is waited for
     * (``drawGame``), nothing being resolved then. */
    /* the cards of the hand (ui/hand.py): the row they stand in, how far a chosen one stands out of it, the margin at its
     * foot and its sides, and the room between two whole cards */
    var MARK_GAP = 3, SKILL_ENTRY = 28, SKILL_GAP = 4, SKILL_LEAST = 18, SKILL_HEIGHT = 182;
    /** Between two chips of a plate's line of marks (ui/seat.py); the height of one skill in the region of my skills, the
     * gap between two, and a skill's least height where more than four share the region (ui/skills.py). */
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

    /** The browser's own fullscreen (Element.requestFullscreen; web/pbe.js of the host has the same for the battle
     *  window: a copy of this one, web-only -- the desktop page's window has the system's own, ui/panels.py keeps no
     *  key of it).  The state is the page's, not a button's: a click asks in or out, and every button in this page's
     *  element with ``data-fs`` on it is repainted -- Esc and the browser's own menu change the state too, and the
     *  button has to follow.  A browser without the API (an iPhone's Safari) takes none of it: available() is false
     *  and the button stays as it was born, hidden.  Nothing here touches the document before watch(): the script is
     *  read in a browserless page too (tests/test_shark_client_js.py). */
    var fullscreen = (function () {
        var watching = false;                       // watch() ran: the listeners of the change are on
        var scopes = [];                            // the elements whose buttons with data-fs are repainted
        function element() {
            var doc = root.document;
            return doc ? (doc.fullscreenElement || doc.webkitFullscreenElement || null) : null;
        }
        function available() {
            var doc = root.document, top = doc && doc.documentElement;
            return !!(top && (top.requestFullscreen || top.webkitRequestFullscreen));
        }
        function on() { return !!element(); }
        /** The figure of a button: four brackets on the square of 100 (web/setup.js ``expand`` / ``shrink``), to
         *  open to the corners going in, the same pointing back in coming out. */
        function icon(kind) {
            var doc = root.document;
            var svg = doc.createElementNS(SVG, 'svg');
            svg.setAttribute('viewBox', '0 0 100 100');
            svg.setAttribute('width', '14');
            svg.setAttribute('height', '14');
            svg.setAttribute('aria-hidden', 'true');
            svg.setAttribute('focusable', 'false');
            var path = doc.createElementNS(SVG, 'path');
            path.setAttribute('d', kind === 'shrink'
                ? 'M32 14L32 32L14 32M68 14L68 32L86 32M68 86L68 68L86 68M32 86L32 68L14 68'
                : 'M14 32L14 14L32 14M68 14L86 14L86 32M86 68L86 86L68 86M32 86L14 86L14 68');
            path.setAttribute('fill', 'none');
            path.setAttribute('stroke', 'currentColor');
            path.setAttribute('stroke-width', '10');
            path.setAttribute('stroke-linecap', 'round');
            path.setAttribute('stroke-linejoin', 'round');
            svg.appendChild(path);
            return svg;
        }
        function paint() {
            var doc = root.document, full = on();
            if (!doc) return;
            scopes.forEach(function (scope) {
                var buttons = scope.querySelectorAll('[data-fs]');
                for (var i = 0; i < buttons.length; i++) {
                    var node = buttons[i], kind = full ? 'shrink' : 'expand';
                    node.setAttribute('aria-pressed', full ? 'true' : 'false');
                    node.setAttribute('aria-label', full ? '退出全屏' : '进入全屏');
                    node.title = full ? '退出全屏' : TIPS.full;
                    if (node._fsKind === kind) continue;    // painted already: the same figure would be set again
                    node._fsKind = kind;
                    node.replaceChildren(icon(kind));
                }
            });
        }
        function toggle() {
            var doc = root.document, top = doc && doc.documentElement;
            if (!top) return;
            try {
                if (element()) {
                    var out = doc.exitFullscreen || doc.webkitExitFullscreen;
                    if (out) { var left = out.call(doc); if (left && left.catch) left.catch(function () {}); }
                } else {
                    var into = top.requestFullscreen || top.webkitRequestFullscreen;
                    if (into) { var asked = into.call(top); if (asked && asked.catch) asked.catch(function () {}); }
                }
            } catch (error) {
                // a browser that refuses (no user gesture behind the call): nothing happens
            }
        }
        function watch(scope) {                     // the listeners once; every call paints (a button wired after
            if (!root.document) return;             // the first has painted would stay empty)
            if (scopes.indexOf(scope) < 0) scopes.push(scope);
            paint();
            if (watching) return;
            watching = true;
            var changed = function () { paint(); };
            root.document.addEventListener('fullscreenchange', changed);
            root.document.addEventListener('webkitfullscreenchange', changed);
        }
        function forget(scope) {                    // the page is closed (``Page.close``): its element is not
            var at = scopes.indexOf(scope);         // repainted on a change any more
            if (at >= 0) scopes.splice(at, 1);
        }
        return {available: available, on: on, toggle: toggle, watch: watch, forget: forget};
    })();

    /** The class of the name of a card on a chip of equipment, by how many letters the name has: four are written in 10 px
     *  (``is-long``), five in 9 (``is-longer``: the chip says what it can and the tool tip the rest) -- ``equip_font`` and
     *  ``LONG_FONTS`` of ui/seat.py.  In 11 px four did not fit whole (2026-12-12: 诸葛连弩 came out as 诸葛…). */
    function equipFont(name) {
        return name.length >= 5 ? ' is-longer' : name.length === 4 ? ' is-long' : '';
    }

    /** ``rim``: a colour; with one, every shape takes a rim of it, as wide as ``CARD_FACE_RIM`` hundredths of the card's height
     * (``rimWide`` pixels) round its strokes -- the sign is written over the picture of a card's face then -- and the box
     * of the sign is made that much larger that the rim is not cut. */
    function suitNode(suit, side, colour, rim, rimWide) {
        var out = rim ? rimWide * 12.4 / side : 0, box = 12.4 + 2 * out;
        var svg = document.createElementNS(SVG, 'svg');
        svg.setAttribute('viewBox', (-0.2 - out) + ' ' + (-0.2 - out) + ' ' + box + ' ' + box);
        svg.setAttribute('width', side * box / 12.4);
        svg.setAttribute('height', side * box / 12.4);
        svg.setAttribute('class', 'sk-suit');
        svg.setAttribute('focusable', 'false');
        (SUITS[suit] || SUITS.none).forEach(function (shape) {
            var node = document.createElementNS(SVG, shape[0]);
            Object.keys(shape[1]).forEach(function (key) { node.setAttribute(key, shape[1][key]); });
            if (suit in SUITS) node.style.fill = colour;
            if (rim) {
                node.style.stroke = rim;
                node.style.strokeWidth = (2 * rimWide * box / side) + 'px';
                node.style.strokeLinejoin = 'round';
                node.style.paintOrder = 'stroke fill';
            }
            svg.appendChild(node);
        });
        return svg;
    }

    /** Words written over the picture of a face, with a rim round their strokes (ui/card.py, ``write``: a path stroked with the rim,
     * then filled with the ink): the rim is a LAYER OF ITS OWN under the word -- the same lines once more, absolutely over the whole
     * of the word, stroked with the colour of the rim (``.sk-rim`` of shark.css) --, and the word itself above it, filled.  ``lines``:
     * one string a line.  (Until the evening of 2026-12-20 the rim was ``-webkit-text-stroke`` on the word itself with ``paint-order:
     * stroke fill``, which not every browser honours on text: one that paints the stroke OVER the fill drew the rank of every face
     * white, its ink covered by the rim -- at any size, the whole of it on the small cards of a phone.  The user's word, on a phone:
     * 点数全部变成亮白色了.) */
    function rimmed(tag, className, lines) {
        var node = el(tag, className), rim = el(tag, 'sk-rim');
        [node, rim].forEach(function (layer) {
            lines.forEach(function (line, index) {
                if (index) layer.appendChild(document.createElement('br'));
                layer.appendChild(document.createTextNode(line));
            });
        });
        rim.setAttribute('aria-hidden', 'true');
        node.appendChild(rim);
        return node;
    }

    // -- the art of the theme ----------------------------------------------------------------------------------------

    var DISPLAY = 'PokeSharkDisplay';
    /** The name the font of the theme is loaded under (``useFont``): shark.css names it first for the words written large. */

    /** Where a picture of the theme is fetched from: ``base`` is where its server gives the art from, ``address`` is
     * what the model carries (``art/card/tao.png``). */
    function artUrl(base, address) {
        return String(base || '').replace(/\/*$/, '/') + address;
    }

    /** An address for a style sheet (``url("...")``): nothing in it can end the string. */
    function cssUrl(base, address) {
        return 'url("' + artUrl(base, address).replace(/["\\\n\r\f]/g, '') + '")';
    }

    /** Load the font of the theme (``address``, a file of its art) for the page, once; ``done`` is called when it is
     * there (or when there is none to load): the page then writes its large words in it.  Where there is no
     * ``FontFace`` (node, an old browser) or no font, the page keeps its own font. */
    function useFont(base, address, done) {
        if (!address || !root.FontFace || !root.document || !root.document.fonts) return false;
        var face = new root.FontFace(DISPLAY, cssUrl(base, address));
        root.document.fonts.add(face);
        face.load().then(function () { done(); }, function () { /* not loaded: the page keeps its own font */ });
        return true;
    }

    var CARD_SAFE = 8, CARD_GLYPH = 11.5, CARD_RANK = 13, CARD_GAP = 2, CARD_NAME = 16, CARD_LEAST = 14, CARD_STRIP_NAME = 14, CARD_ROW = 15, CARD_TOP = 40, CARD_TAG = 9.5;
    var CARD_WHOLE_NAME = 11;
    /* the least a letter of a name is drawn at when the name goes on one line on a card of the hand that the next one lies
     * over (ui/card.py); under it the name has two letters on a line */
    /* the measures of a card in hundredths of its height: ui/card.py, which says what each is */

    var CARD_FACE_GLYPH = 0.72, CARD_FACE_RANK = 1.1, CARD_FACE_TAIL = 1.5, CARD_FACE_SIDE = 1.0, CARD_FACE_GAP = 1.0,
        CARD_FACE_NAME = 1.8, CARD_FACE_RIM = 0.8,
        CARD_FACE_RANK_LEAST = 9, CARD_FACE_GLYPH_LEAST = 6.5, CARD_SEAL = 1.25, CARD_SEAL_LEAST = 8, CARD_SEAL_WIDE = 1.8,
        CARD_SEAL_SIGN = 0.52, CARD_SEAL_SIGN_GAP = 0.1;
    /* the same for a card whose picture is the whole front of it (ui/card.py: ``FACE_GLYPH`` ... ``SEAL_WIDE``, ``SEAL_SIGN``,
     * ``SEAL_SIGN_GAP``): the sign of the suit and the rank in the pill of the picture, in hundredths of the height of the pill's
     * fill (``CARD_FACE_GLYPH``, ``CARD_FACE_RANK``; or in pixels where the pill is too small for that: ``..._LEAST``),
     * ``CARD_FACE_SIDE`` and ``CARD_FACE_NAME`` in hundredths of the card's height, ``CARD_FACE_RIM`` how wide the rim is round
     * everything written over the picture; the seal in hundredths of the diameter of its disc; the + or the - drawn before what
     * a mount's seal says (shark.css ``.sk-seal-sign``) in hundredths of the size of the digit beside it */

    /** The box nothing is written outside on a card ``width`` wide: ``CARD_SAFE`` from its edges -- or in a strip of the hand,
     * from the card that lies over it, which leaves ``reveal`` seen.  ``[left, right]`` in pixels. */
    function writtenBox(width, reveal, unit) {
        var safe = CARD_SAFE * unit;
        return reveal ? [safe, reveal - 2.5 * unit] : [safe, width - safe];
    }

    /** Pixel [width, height] for any named card size (desktop ``CARD_SIZES``, plus ``icon`` and ``phone``). */
    function cardSide(size) {
        return size === 'icon' ? ICON : size === 'phone' ? PHONE_CARD : CARD_SIZES[size];
    }

    /** Position and size the ``sk-card-from`` loan chip for a card's ``unit`` (height / 110): over the top right corner of the
     * card, or -- on a card whose picture is the whole front of it -- over its bottom left corner, for the top right is where
     * the picture has the card's title (ui/card.py, ``CardFace.from_box``). */
    function placeFromChip(node, unit) {
        var from = node.querySelector('.sk-card-from');
        if (!from) return;
        var word = Math.max(unit, 8 / CARD_TAG);   // never under 8 px
        from.style.fontSize = Math.max(6, Math.round(CARD_TAG * word)) + 'px';
        from.style.lineHeight = Math.round(13 * word) + 'px';
        if (node.classList.contains('has-face')) {
            from.style.top = 'auto';
            from.style.right = 'auto';
            from.style.left = Math.round(8 * unit) + 'px';
            from.style.bottom = Math.round(8 * unit) + 'px';
            return;
        }
        from.style.top = Math.round(8 * unit) + 'px';
        from.style.right = Math.round(8 * unit) + 'px';
    }

    /** A card drawn another size (a name of ``CARD_SIZES``, or ``phone``): the size the style and ``placeFace`` go by. */
    function sizeCard(node, size) {
        var side = cardSide(size), unit = side[1] / 110;
        node.className = node.className.replace(/\bsk-card--\S+/, 'sk-card--' + size);
        node.style.setProperty('--u', unit);
        node.style.width = side[0] + 'px';
        node.style.height = side[1] + 'px';
        node.skSize = size;
        placeFromChip(node, unit);
    }

    /** The first line of a card: the sign of the suit in the colour of the suit, the rank after it in black. */
    function placeCorner(node, card, left, right, unit) {
        var corner = el('div', 'sk-card-corner');
        corner.style.left = left + 'px';
        corner.style.top = left + 'px';
        corner.style.width = Math.max(0, right - left) + 'px';
        corner.style.gap = (CARD_GAP * unit) + 'px';
        if (card.suit) corner.appendChild(suitNode(card.suit, CARD_GLYPH * unit, card.red ? 'var(--sk-red-suit)' : 'var(--sk-black-suit)'));
        if (card.rank) {
            var rank = el('span', 'sk-card-rank', String(card.rank));
            // bold digits are about 0.64 of their size wide each (10 is the widest rank): the size comes down to fit
            var after = left + (card.suit ? (CARD_GLYPH + CARD_GAP) * unit : 0);
            var most = Math.max(5, Math.floor((right - after) / (0.64 * String(card.rank).length)));
            rank.style.fontSize = Math.min(Math.max(6, Math.round(CARD_RANK * unit)), most) + 'px';
            corner.appendChild(rank);
        }
        node.appendChild(corner);
    }

    /** The name of a card under its first line (ui/card.py, ``place``): on a whole face with a picture, or on one of the hand
     * that shows enough for its name on one line (``part``), one line under the suit and the rank -- at the left of what is seen
     * on that one; on paper across the middle, on two lines where one would be under ``CARD_LEAST``; in a strip two letters on a
     * line. */
    function placeName(node, card, left, room, unit, strip, height, part) {
        var name = card.name || '', count = Math.max(name.length, 1);
        var lines, px, lineHeight, top;
        if (strip) {
            var per = 2;
            px = Math.max(6, Math.min(Math.round(CARD_STRIP_NAME * unit), Math.floor(room / per)));
            if (px < Math.round(10 * unit)) per = 1;
            lines = [];
            for (var start = 0; start < Math.min(name.length, 2 * per); start += per) lines.push(name.slice(start, start + per));
            lineHeight = CARD_ROW * unit;
            top = (CARD_SAFE + CARD_GLYPH + 3.5) * unit;
        } else if (card.art || part) {
            lines = [name];
            px = Math.max(6, Math.min(Math.round(CARD_NAME * unit), Math.floor(room / count)));
            lineHeight = 17 * unit;
            top = (CARD_SAFE + CARD_GLYPH + 2) * unit;
        } else {
            var first = Math.floor(count / 2);   // 青龙偃月刀 is 青龙 / 偃月刀: the shorter half comes first
            lines = Math.floor(room / count) >= Math.round(CARD_LEAST * unit) ? [name] : [name.slice(0, first), name.slice(first)];
            var widest = Math.max.apply(null, lines.map(function (line) { return line.length; }));
            px = Math.max(6, Math.min(Math.round(CARD_NAME * unit), Math.floor(room / Math.max(widest, 1))));
            lineHeight = px + 2 * unit;
            top = 42 * unit + (48 * unit - lineHeight * lines.length) / 2;
        }
        var shown = el('div', 'sk-card-name' + (part ? ' is-at-left' : ''));
        shown.style.left = left + 'px';
        shown.style.top = top + 'px';
        shown.style.width = Math.max(0, room) + 'px';
        shown.style.fontSize = px + 'px';
        shown.style.lineHeight = lineHeight + 'px';
        lines.forEach(function (line, index) {
            if (index) shown.appendChild(document.createElement('br'));
            shown.appendChild(document.createTextNode(line));
        });
        node.appendChild(shown);
    }

    /** How wide what a seal says is across its disc (ui/card.py ``seal_spread``): with a sign before the digit -- a mount's +1 or
     * -1 -- that sign is drawn (``CARD_SEAL_SIGN`` of the size of the digit, and a gap), the digit as ``boldWide`` says; digits
     * alone as ``boldWide`` says. */
    function sealWide(words, px) {
        return /^[+-]/.test(words) ? (CARD_SEAL_SIGN + CARD_SEAL_SIGN_GAP) * px + boldWide(words.slice(1), px) : boldWide(words, px);
    }

    /** How wide ``words`` are -- a rank, or what a seal says: digits, and J, Q, K, A -- set in bold at ``px`` pixels, as near as a
     * page can say without measuring: a bold digit is 0.55 to 0.6 of its size wide in the fonts of the page, J about 0.3, K 0.6,
     * A 0.65, Q 0.75 (a little more is said of each, that nothing be cut off where the room is short).  ui/card.py measures the
     * strokes (``spread``). */
    var BOLD_WIDE = {J: 0.45, K: 0.66, A: 0.70, Q: 0.78};

    /** How tall ``words`` paint at ``px`` pixels in bold: a digit about three quarters of its size, a J and a Q about as tall as their
     * size -- their tail hangs under the line (ui/card.py measures it in the font, ``painted``; ``CARD_FACE_TALL`` and
     * ``CARD_FACE_TAILED``).  A fifth more was said of a J and of a Q until the evening of 2026-12-20, and it made them two to three
     * pixels smaller than the desktop page's: measured in the font of this machine -- canvas in headless Chromium, and off a picture
     * at eight pixels a pixel -- a J paints 0.88 to 1.0 of its size and a Q 0.88 to 1.06, as the desktop measures 0.93 to 1.08. */
    var CARD_FACE_TALL = 0.78, CARD_FACE_TAILED = 1.0;
    function boldTall(words, px) {
        return (/[JQ]/.test(words) ? CARD_FACE_TAILED : CARD_FACE_TALL) * px;
    }
    function boldWide(words, px) {
        var wide = 0;
        for (var index = 0; index < words.length; index++) {
            var letter = words.charAt(index);
            wide += (BOLD_WIDE[letter] || (/[A-Z]/.test(letter) ? 0.78 : 0.6)) * px;
        }
        return wide;
    }

    /** A card whose picture is the whole front of it (ui/card.py, ``_place_face``; ``card.face`` is what the model says of the
     * blanks of the picture, ``presenter.FACES``): the picture is the face of the card, as it is -- the class ``has-face`` and, of
     * the card's own, ``--sk-face-picture`` and ``--sk-face-round`` (shark.css) --, and the page writes nothing on it but what goes
     * in its blanks: the sign of the suit and the rank in the pill at the top left, about its middle where the whole card is seen
     * and no further than the card that lies over this one where it is not (the rank made smaller, down to ``CARD_FACE_RANK_LEAST``,
     * then left out; the sign alone, as large as the pill has it); what the seal at the bottom right says (``card.seal``: the reach
     * of a weapon, the value of a mount) on a card that is seen whole and large enough; and where the next card covers the title
     * of the picture, the name under the pill -- on one line, in the font of the theme, where enough shows, else as on paper, two
     * letters on a line.  A card seen whole has no name, no tag and no picture in a window: its picture says what it is. */
    function placeInFace(node, card, size, reveal, base) {
        var side = cardSide(size), width = side[0], height = side[1], unit = height / 110, blank = card.face, name = card.name || '';
        if (reveal >= width) reveal = 0;                 // as much of the card is seen as there is: a whole face
        var pill = blank.corner, left = pill[0] * width, top = pill[1] * height, across = (pill[2] - pill[0]) * width,
            down = (pill[3] - pill[1]) * height;
        var right = reveal ? reveal - 2.5 * unit : width - CARD_SAFE * unit;
        node.classList.remove('has-art');
        node.classList.add('has-face');
        node.style.setProperty('--sk-face-picture', cssUrl(base.art, card.art));
        node.style.setProperty('--sk-face-round', (blank.round * width).toFixed(2) + 'px');
        ['sk-card-art', 'sk-card-corner', 'sk-card-name', 'sk-card-tag', 'sk-card-seal'].forEach(function (kind) {
            var old = node.querySelector('.' + kind);
            if (old) old.remove();
        });
        // -- the sign of the suit and the rank in the pill.  Where the room is short the rank is made smaller, down to its least;
        // under that the two stand from the left of the pill and the rank runs on over the picture past the pill, with its rim (a
        // pill is a certain share of the card, and under 9 pixels a number is not read).  What does not fit what is seen of the
        // card is left out, the rank first, then the sign
        var pad = CARD_FACE_SIDE * unit, room = Math.max(0, across - 2 * pad), edge = Math.max(0, right - left - pad);
        var glyph = Math.max(CARD_FACE_GLYPH_LEAST, CARD_FACE_GLYPH * down);
        var least = Math.max(6, Math.min(CARD_FACE_RANK_LEAST, Math.round(CARD_FACE_RANK * down)));
        // as large as the pill has it by its height -- the index fills the blank --, but no larger than leaves what the rank paints
        // within the pill's height, the tail of a J and of a Q allowed ``CARD_FACE_TAIL`` out of it (ui/card.py, ``FACE_TAIL``,
        // which measures what it paints: ``boldTall`` says it as near as a page can without measuring)
        var most = Math.round(CARD_FACE_RANK * down), rank = String(card.rank || ''), gap = CARD_FACE_GAP * unit;
        var px = Math.max(least, most);
        var tail = /[JQ]/.test(rank) ? CARD_FACE_TAIL * unit : 0;       // any other rank stays within the pill to the pixel
        // (on a mini card's pill the least that reads is taller than the pill: the pill wins, down to 6 pixels)
        while (rank && px > 6 && boldTall(rank, px) > down + tail) px -= 1;
        var wide = rank ? boldWide(rank, px) : 0;
        while (rank && glyph + gap + wide > Math.min(room, edge) + 0.01 && px > least) {
            px -= 1;
            wide = boldWide(rank, px);
        }
        if (rank && glyph + gap + wide > edge + 0.01) rank = '';
        var leastSide = Math.min(CARD_FACE_GLYPH_LEAST, CARD_FACE_GLYPH * down);
        while (card.suit && glyph > edge + 0.01 && glyph > leastSide) glyph = Math.max(leastSide, glyph - 0.25 * down);
        if (card.suit && glyph > edge + 0.01) glyph = 0;
        var rim = CARD_FACE_RIM * unit;
        if (glyph) {
            var shown = glyph + (rank ? gap + wide : 0), seen = Math.min(room, edge);   // of the pill's room, what is seen of it
            var corner = el('div', 'sk-card-corner is-in-pill');
            corner.style.left = (left + pad + (shown <= seen + 0.01 ? (seen - shown) / 2 : 0)) + 'px';
            corner.style.top = (top + down / 2 - 20 * unit) + 'px';
            corner.style.height = (40 * unit) + 'px';
            corner.style.gap = gap + 'px';
            corner.appendChild(suitNode(card.suit, glyph, card.red ? 'var(--sk-face-red)' : 'var(--sk-face-ink)', 'var(--sk-face-rim)', rim));
            if (rank) {
                var number = rimmed('span', 'sk-card-rank', [rank]);
                number.style.fontSize = px + 'px';
                corner.appendChild(number);
            }
            node.appendChild(corner);
        }
        // -- the name, where the next card covers the title of the picture: under the pill, from its left edge to the edge of what
        // is seen.  On one line where ``CARD_WHOLE_NAME`` a letter fits, in the font of the theme; else two letters on a line in the
        // page's own font, one where two would be under 10 hundredths of the card's height, nothing where even that would be under 8
        var roomName = right - left, strip = false;
        var one = name && reveal ? Math.max(6, Math.min(Math.round(CARD_NAME * unit), Math.floor(roomName / name.length))) : 0;
        if (one && one >= Math.round(CARD_WHOLE_NAME * unit)) {
            var whole = rimmed('div', 'sk-card-name is-at-left', [name]);
            whole.style.left = left + 'px';
            whole.style.top = (top + down + CARD_FACE_NAME * unit) + 'px';
            whole.style.width = Math.max(0, roomName) + 'px';
            whole.style.fontSize = one + 'px';
            whole.style.lineHeight = (17 * unit) + 'px';
            node.appendChild(whole);
        } else if (name && reveal) {
            strip = true;
            var per = 2, most = Math.max(6, Math.round(CARD_STRIP_NAME * unit));
            px = Math.max(6, Math.min(most, Math.floor(roomName / per)));
            if (px < Math.round(10 * unit)) per = 1;
            px = Math.max(6, Math.min(most, Math.floor(roomName / per)));
            if (px >= Math.round(8 * unit)) {
                var rows = [];
                for (var start = 0; start < Math.min(name.length, 2 * per); start += per) rows.push(name.slice(start, start + per));
                var lines = rimmed('div', 'sk-card-name is-at-left', rows);
                lines.style.left = left + 'px';
                lines.style.top = (top + down + 2.5 * unit) + 'px';
                lines.style.width = Math.max(0, roomName) + 'px';
                lines.style.fontSize = px + 'px';
                lines.style.lineHeight = (CARD_ROW * unit) + 'px';
                node.appendChild(lines);
            }
        }
        node.classList.toggle('is-strip', strip);
        // -- the seal: what the card is played with, in the disc of the picture, on a card that is seen whole and says it large enough
        var seal = blank.seal, words = card.seal;
        if (seal && words && !reveal) {
            var radius = seal[2] * width, sizeOf = Math.max(6, Math.round(CARD_SEAL * 2 * radius)), said = String(words);
            while (sizeOf > 6 && sealWide(said, sizeOf) > CARD_SEAL_WIDE * radius) sizeOf -= 1;
            if (sizeOf >= CARD_SEAL_LEAST) {
                // the + or the - before a mount's digit is drawn (two bars or one: ``.sk-seal-sign``), for the sign of a font is
                // nearly as wide as a digit and +1 would come out too small to read
                var sign = /^[+-]/.test(said) ? said.charAt(0) : '';
                var mark = el('span', 'sk-card-seal');
                if (sign) mark.appendChild(el('i', 'sk-seal-sign is-' + (sign === '+' ? 'plus' : 'minus')));
                mark.appendChild(document.createTextNode(said.slice(sign.length)));
                mark.style.left = (seal[0] * width - radius) + 'px';
                mark.style.top = (seal[1] * height - radius) + 'px';
                mark.style.width = (2 * radius) + 'px';
                mark.style.height = (2 * radius) + 'px';
                mark.style.fontSize = sizeOf + 'px';
                node.appendChild(mark);
            }
        }
        node.skReveal = reveal;
    }

    /** Everything a card shows and writes on its face, for how much of it is seen: ``reveal`` 0 is a whole face.  A card whose
     * picture is the whole front of it is ``placeInFace``'s.  A card of the hand the next one lies over is told how much of it
     * that leaves seen (``Page.layoutHand``): where enough shows for its name on one line -- ``CARD_WHOLE_NAME`` a letter at the
     * least -- its face is as a whole one's, its name at the left of what is seen and the picture of the theme under it (the next
     * card covers the rest); where little shows it is a strip: paper with words only, its name two letters on a line, whatever
     * picture the theme has (ui/card.py, ``place``; until 2026-12-11 the hand was always strips: the user's UI review asked for
     * whole cards while they fit).  ``base`` is the client: ``base.art`` is where the pictures of the theme come from, and on
     * ``base.simple`` every card is drawn as paper -- the words on it, no picture anywhere on it (ui/art.py, ``Art.simple``). */
    function placeFace(node, card, size, reveal, base) {
        if (!base.simple && card.face && card.art) return placeInFace(node, card, size, reveal, base);
        var side = cardSide(size);
        var width = side[0], height = side[1], unit = height / 110, name = card.name || '';
        if (reveal >= width) reveal = 0;                 // as much of the card is seen as there is: a whole face
        var box = writtenBox(width, reveal, unit), room = box[1] - box[0];
        var one = name ? Math.max(6, Math.min(Math.round(CARD_NAME * unit), Math.floor(room / name.length))) : 0;
        var strip = !!reveal && one < Math.round(CARD_WHOLE_NAME * unit);
        var picture = !strip && card.art && !base.simple ? card.art : null;
        node.classList.toggle('is-strip', strip);
        node.classList.toggle('has-art', !!picture);
        ['sk-card-art', 'sk-card-corner', 'sk-card-name', 'sk-card-tag'].forEach(function (kind) {
            var old = node.querySelector('.' + kind);
            if (old) old.remove();
        });
        // the picture of the card when the theme has one: from 40 hundredths of its height down, in a window of its own
        if (picture) {
            var art = document.createElement('img');
            art.className = 'sk-card-art';
            art.alt = '';
            art.draggable = false;
            art.src = artUrl(base.art, picture);
            art.style.left = (5 * unit) + 'px';
            art.style.top = (CARD_TOP * unit) + 'px';
            art.style.width = (width - 10 * unit) + 'px';
            art.style.height = (height - (CARD_TOP + 5) * unit) + 'px';
            node.appendChild(art);                    // on the card itself, like its words: place() counts from its edges
        }
        placeCorner(node, card, box[0], box[1], unit);
        placeName(node, card, box[0], room, unit, strip, height, !!reveal && !strip);
        if (card.tag && unit >= 0.8 && !reveal) {       // a card the next one lies over has no room for the tag
            var tag = el('div', 'sk-card-tag' + (picture ? ' is-chip' : ''), card.tag);
            tag.style.left = box[0] + 'px';
            tag.style.top = (height - 22 * unit) + 'px';
            tag.style.fontSize = Math.max(6, Math.round(CARD_TAG * unit)) + 'px';
            tag.style.lineHeight = (picture ? 13 : 14) * unit + 'px';
            if (picture) tag.style.minWidth = (25 * unit) + 'px';
            else tag.style.width = Math.max(0, box[1] - box[0]) + 'px';
            node.appendChild(tag);
        }
        node.skReveal = reveal;
    }

    /** One card, or an empty slot (``card`` null) with the word ``slot`` in it.  Where everything on it goes is that of the
     * desktop page (ui/card.py, ``place``; ``placeFace`` here): the sign of the suit and the rank, in black, on the first line;
     * the name under it; nothing nearer to an edge of the card than ``CARD_SAFE``.  ``state.strip`` with ``state.reveal``: a card
     * of the hand that the next one lies over, and how much of it that leaves seen (0 where it is not laid out yet: a whole
     * face until ``Page.layoutHand`` says).  ``base`` is the client: ``base.art`` is where the pictures of the theme come
     * from, and on ``base.simple`` every card is drawn as paper (``placeFace``; ui/art.py, ``Art.simple``). */
    function cardNode(card, size, state, base) {
        state = state || {};
        var side = cardSide(size);
        var width = side[0], height = side[1], unit = height / 110;
        var node = document.createElement(state.clickable ? 'button' : 'div');
        node.className = 'sk-card sk-card--' + size + (state.dim ? ' is-dim' : '') + (state.chosen ? ' is-chosen' : '')
            + (state.offered ? ' is-offered' : '') + (state.clickable ? ' is-clickable' : '');
        node.style.setProperty('--u', height / 110);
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
        node.skCard = card;
        node.skSize = size;
        node.skSimple = !!base.simple;                   // the stage keeps a card's node while these are what they were
        // what a reader that does not see is told: the suit by its word, which it says better than a sign
        node.setAttribute('aria-label', card.name + (card.suit_name && rankOf(card) ? ' ' + card.suit_name + ' ' + rankOf(card) : ''));
        var frame = el('div', 'sk-card-frame');          // the frame inside the face, in the colour of the card
        frame.style.setProperty('--frame', card.colour || '#9a9a9a');
        face.appendChild(frame);
        placeFace(node, card, size, state.strip ? (state.reveal || 0) : 0, base);
        if (card.from && !state.strip) {
            // a card of mine on loan in the row of the hand (presenter.loans_of): over its top right corner (the bottom left on a
            // card whose picture is the whole front of it), on a chip of the card's own paper as the tag of its kind, the word that
            // says where it lies (ui/card.py, ``CardFace.set_from``)
            node.appendChild(el('span', 'sk-card-from', card.from));
            placeFromChip(node, unit);
        }
        return node;
    }

    /** One seat: a card led by the portrait of its hero (ui/seat.py).  While a seat can be clicked for what is chosen, its card
     * is a button.  The portrait is the theme's picture of the hero (``plate.art``), over the whole window of it, or -- for a hero
     * the theme has no portrait of -- a sprite the host keeps (``plate.sprite``), standing whole in the middle of the window; with
     * neither, a ground in the colour of the kingdom.  The kingdom and the role are badges over the corners of the portrait; under
     * it the name, the vigour as a row of dots with how many cards the seat holds at the right of the row, then a chip for each
     * card it has equipped (nothing where a slot holds none); over the foot of the portrait stand the letters of its judgement
     * area and its chips of marks -- the chips of what the skills of the wild kingdom left on it, all of them made here, and
     * ``fitMarks`` keeps those that fit.  A seat that has fallen says 阵亡 over its portrait; one whose card lies face down has
     * its portrait hatched; the name of a card marked 切裂 in its equipment is struck out; what the seat lost stands for a moment
     * on a band over the lower half of its portrait.  Which card it is -- the whole one, the compact one (ui/seat.py, ``SPECS``) or,
     * on a table that has the room since 2026-12-20, the broad one (ui/seat.py, ``broad``: the portrait square at the left and the rows
     * beside it, in one grid; ``--broad`` on the plate is the portrait's side and the plate's own size is the script's) -- is said by
     * the layout, by the classes ``is-compact`` and ``is-broad`` (``Page.layoutTable``). */
    function plateNode(plate, base) {
        var node = document.createElement(plate.targetable ? 'button' : 'div');
        node.className = 'sk-plate' + (plate.dead ? ' is-dead' : '') + (plate.current ? ' is-current' : '')
            + (plate.targetable ? ' is-targetable' : '') + (plate.targeted ? ' is-targeted' : '')
            + (plate.turned ? ' is-turned' : '') + (plate.bubble ? ' has-bubble' : '')
            // its label of role is wider than a role's name (the marks of identity): one that opens the picker, or a guess with its sign
            + (plate.markable && plate.marks === MANUAL || plate.mark && plate.mark.how === AUTO ? ' has-mark' : '');
        // every plate says which seat it is: a number that rises from it (``showLost``), the way shown to it from a card on
        // the stage (``drawTrail``) and a card that comes to its equipment (``flyCards``) look for it by that (``plateOf``).
        // Until 2026-12-11 only a plate that could be chosen had it, and none of those found the others.
        node.dataset.id = plate.id;
        if (plate.targetable) {
            node.type = 'button';
            node.dataset.act = 'seat';
        }
        node.title = plate.tip.join('\n');
        node.style.setProperty('--kingdom', plate.colour);
        node.style.setProperty('--role', plate.roleColour);
        if (plate.art) {
            node.classList.add('has-art');
            node.style.setProperty('--sk-portrait', cssUrl(base, plate.art));    // the veil is the style sheet's
        }
        var card = el('span', 'sk-seat');
        var portrait = el('span', 'sk-portrait');
        if (plate.sprite) {
            // the sprite of the host: where it is not there after all (the assets of this host have none), the ground stays
            var sprite = document.createElement('img');
            sprite.className = 'sk-sprite';
            sprite.alt = '';
            sprite.draggable = false;
            sprite.src = plate.sprite;
            sprite.addEventListener('error', function () { sprite.remove(); });
            portrait.appendChild(sprite);
        }
        portrait.appendChild(el('span', 'sk-badge sk-kingdom', plate.kingdom));
        if (plate.role) {
            // the role is named where it is known; a mark of identity (2026-12-29) is a guess by the automatic way (``is-auto``) or the
            // player's own (``is-manual``).  Where the player marks by hand and the seat can be marked, the label opens a PICKER -- four boxes
            // the size of the label, the first over it (the user's words of that day: 身份标签变为可点击下拉框, then 不需要这么大的下拉框): a
            // click on it opens the marks (``Page.roleMenu``) and is not the click of the plate -- the nearest ``data-act`` wins, be the
            // plate a key that chooses the seat or not
            var markable = plate.markable && plate.marks === MANUAL;
            var badge = el('span', 'sk-badge sk-role' + (plate.roleKind === 'unknown' ? ' is-unknown' : '')
                           + (plate.roleKind === AUTO ? ' is-auto' : '') + (plate.roleKind === MANUAL ? ' is-manual' : '')
                           + (markable ? ' is-mark' : ''), plate.role);
            if (markable) {
                badge.dataset.act = 'role';
                badge.title = MARK_TIP;
                badge.setAttribute('role', 'combobox');
                badge.setAttribute('aria-haspopup', 'listbox');
                badge.setAttribute('aria-expanded', 'false');
                if (!plate.targetable) badge.tabIndex = 0;      // a plate that can be chosen is a key of its own
                // the box a pointer finds: the corner of the portrait round the label (``.sk-role-hit`` of shark.css).  The portrait clips
                // whatever stands outside it, and a label is 13 px tall on a phone: so the box is the seat's child, not the label's
                var hit = el('span', 'sk-role-hit');
                hit.dataset.act = 'role';
                hit.title = MARK_TIP;
                card.appendChild(hit);
            }
            portrait.appendChild(badge);
        }
        if (plate.targeted) portrait.appendChild(el('span', 'sk-target-mark'));
        // over the foot of the portrait (ui/seat.py ``judge_letters`` and ``marks_of``): a letter for every card in the judgement
        // area, then the chips of marks -- its card turned over and a card marked 切裂 in the colour of danger, a pile in the
        // colour of the accent, a state muted -- and a last one counting those that do not fit, which ``fitMarks`` decides once
        // the plate is on the page
        var foot = el('span', 'sk-plate-foot');
        plate.judge.forEach(function (card) {
            var shown = el('span', 'sk-judge', card.letter);
            shown.title = card.tip;
            shown.skCard = card.card || null;                // what holding it down says (``Page.infoPress``)
            foot.appendChild(shown);
        });
        var marks = el('span', 'sk-plate-marks');
        plate.chips.forEach(function (chip) {
            var shown = el('i', 'sk-mark is-' + chip.kind, chip.name);
            if (chip.tip) shown.title = chip.tip;
            marks.appendChild(shown);
        });
        var more = el('i', 'sk-mark is-more', '+0');
        more.hidden = true;
        marks.appendChild(more);
        foot.appendChild(marks);
        portrait.appendChild(foot);
        if (plate.fallen) portrait.appendChild(el('span', 'sk-fallen', '阵亡'));
        card.appendChild(portrait);
        card.appendChild(el('span', 'sk-plate-name' + (plate.dying ? ' is-dying' : ''), plate.name));
        // the vigour (ui/seat.py): a dot for every point the seat has at most, the first ones filled, and x/y once there are more
        // than five (no seat has more); none on a seat that has fallen, which says 阵亡 over its portrait
        var vigour = el('span', 'sk-plate-vigour');
        if (plate.tally.length) {
            var count = el('span', 'sk-hp-count' + (plate.hp <= 0 ? ' is-down' : ''));
            count.appendChild(el('b', 'sk-hp-now', plate.tally[0]));
            count.appendChild(el('span', 'sk-hp-most', plate.tally[1]));
            vigour.appendChild(count);
        } else if (!plate.dead) {
            for (var index = 0; index < plate.maxHp; index += 1) {
                vigour.appendChild(el('i', 'sk-dot' + (index < Math.max(plate.hp, 0) ? ' is-on' : '')));
            }
        }
        // the armour (the draft's 护甲): a square pip for every point, right of the dots of vigour, in steel
        for (var pip = 0; pip < plate.armour; pip += 1) {
            vigour.appendChild(el('i', 'sk-armour'));
        }
        card.appendChild(vigour);
        // how many cards the seat holds: at the right of the row of vigour -- IN the row (2026-12-18: it was the
        // card's own child, placed absolutely, and on a phone its top was pinned by hand for every height a row
        // took; it stood on the vigour row and on the equips of every plate).  On a desk the style sheet still
        // places it absolutely, the card being its positioned ancestor as before
        var hand = el('span', 'sk-plate-hand');
        hand.appendChild(el('i', 'sk-hand-icon'));
        hand.appendChild(document.createTextNode(String(plate.hand)));
        vigour.appendChild(hand);
        // what the seat has equipped: a chip for each card that is there -- the sign of its suit in the colour of the suit as a dark
        // panel shows it, its rank, its name (the word of the slot is said by the tool tip) -- and where none is, the word of
        // the slot in grey (below).  No name is ever written past the card:
        // a name of four letters is written in 10 px and one of five in 9 (``equipFont``, as ``equip_font`` of ui/seat.py), for
        // in 11 px the chip -- 64 wide, with the sign and the rank before the name -- cut 诸葛连弩 to 诸葛… (2026-12-12).
        // While what the seat lost stands over the portrait (``bubble``) the foot is not drawn, as the desktop paints none
        var equips = el('span', 'sk-equips');
        plate.slots.forEach(function (slot) {
            var shown = el('span', 'sk-equip' + (slot.filled ? ' is-filled' : ' is-empty') + (slot.cut ? ' is-cut' : ''));
            if (slot.card) {
                shown.title = slot.tip;
                shown.skCard = slot.card;                    // what holding it down says (``Page.infoPress``)
                shown.appendChild(suitNode(slot.card.suit, 9, slot.card.red ? 'var(--sk-red-suit-lit)' : 'currentColor'));
                shown.appendChild(el('b', 'sk-equip-rank', rankOf(slot.card)));
                shown.appendChild(el('span', 'sk-equip-name' + equipFont(slot.card.name), slot.card.name));
            } else {
                // a slot that holds nothing: the word of the slot in grey, no chip (2026-12-12, the user's sixth list: the empty
                // equipment of a card left an unnatural blank; until 2026-12-11 every empty slot had a line and a word, which
                // the review found untidy).  The compact card has no room for it (ui/seat.py, ``paintEvent``)
                shown.appendChild(el('span', 'sk-equip-slot', slot.slot));
            }
            equips.appendChild(shown);
        });
        card.appendChild(equips);
        node.appendChild(card);
        // when the seat loses vigour, what the rules said of it stands for a moment on a dark band over the lower half of the portrait
        if (plate.bubble) {
            var band = el('span', 'sk-plate-bubble');
            band.appendChild(el('span', 'sk-plate-bubble-text', plate.bubble));
            node.appendChild(band);
        }
        return node;
    }

    /** One skill of the region of my skills (ui/skills.py): a button that stands pressed while the skill is being used, or a
     * tag for a skill that is never chosen (a locked one, a lord's while I am not the lord, a limited one that was used).  What
     * it says is its name and the word that says what it is. */
    function skillNode(skill) {
        var node;
        if (skill.kind === 'Skill') {
            // the name alone, bold (2026-12-18, the user's word: 统一两个字加粗): what the skill is and whether it can
            // be used, a colour of border tells -- locked steel, limited gold, awaken violet (and green once it has
            // happened), a used limited grey, a gained one blue; the tool tip keeps the whole words
            node = button('sk-btn-skill', 'skill', skill.name);
            node.classList.add('is-' + (skill.sk_kind || 'common'));
            if (skill.spent) node.classList.add('is-spent');
            if (skill.gained) node.classList.add('is-gained');
            node.dataset.id = skill.id;
            node.disabled = !skill.on;
            node.classList.toggle('is-on', skill.active);
            node.setAttribute('aria-pressed', skill.active ? 'true' : 'false');
        } else {
            node = el('span', 'sk-skill-tag', skill.name);
            node.classList.add('is-' + (skill.sk_kind || 'common'));
            if (skill.spent) node.classList.add('is-spent');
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
        this.stageIds = [];                         // the cards the stage showed (``flights``)
        this.lastHands = null;                      // the hands the page saw last, by seat (``drawGhosts``, the draw phase)
        this.lastMine = null;                       // the ids of my hand then
        this.logAt = 0;                              // how many blocks of the log are on the page
        this.logGame = -1;                           // the game whose log is on the page
        this.logLevel = null;                        // the level it was drawn at
        this.inDraw = false;
        this.fontAsked = false;                // whether the font of the theme was asked to be loaded
        this.peeked = null;                    // the seat whose skills are shown by a tap on its plate (``Page.peek``)
        this.menuOf = null;                    // the seat whose label of role is opened as a list of the marks (``Page.roleMenu``)
        this.lit = [];                         // the seats whose card a way has been run to and is lit still (``strike``)
        this.codexOn = false;                  // whether the codex stands on the page in place of the set-up (``Page.drawCodex``)
        this.codexView = null;                 // the tab, the group and the entry of the codex shown (``Page.codexGo``)
        this.atEntry = false;                  // on a phone: the entry is shown in place of the list of the group
        this.codexShown = null;                // the entry whose head and lines were put on the page last
        this.press = null;                     // the pointer down on a card of the hand that can be clicked, and where it went down
        this.hearing = null;                   // what hears it going on and coming up meanwhile (``Page.prototype.pointered``, bound)
        this.drag = null;                      // the card being dragged to where it is used (``Page.dragStart``)
        this.swallow = null;                   // what keeps the click the browser sends after a drag from being one
        this.build();
        if (root.ResizeObserver) {
            var page = this;
            this.watching = new ResizeObserver(function () { page.resized(); });
            this.watching.observe(this.element);
            this.watching.observe(this.nodes.table);
            this.watching.observe(this.nodes.stage);
            this.watching.observe(this.nodes.hand);
        }
    }

    /** Draw the tray (``presenter.tray_of``) into ``holder``: its name and what it says, then its zones -- a label at
     * their left and their items after it.  An item is a card whole (``cardNode``), the back of the theme's cards with
     * how many there are (a hand seen from outside), or a slot that holds nothing; one not to be chosen is dimmed, a
     * chosen one lit, a marked one (the tray that arranges) raised.  In the tray of a seat's slots the name of the slot
     * stands over what it holds and over nothing alike, and no item is lifted: the slots are all of one height
     * (2026-12-12, the user's sixth list).  A click on an item is ``tray`` with its zone and its place there; on the
     * clear part of a row of the tray that arranges, ``tray-row`` with the row. */
    function drawTray(holder, tray, client, size) {
        var hasBack = !!(client.model.art && client.model.art.card_back), slots = tray.layout === 'areas';
        size = size || 'hand';                           // the size of its cards: whole, or mini where the table is too short
        holder.replaceChildren();
        holder.className = 'sk-tray is-on sk-tray--' + tray.layout + (size === 'mini' ? ' sk-tray--mini' : '');
        holder.appendChild(el('div', 'sk-tray-title', tray.title));
        if (tray.message) holder.appendChild(el('p', 'sk-tray-message', tray.message));
        tray.zones.forEach(function (zone) {
            var row = el('div', 'sk-tray-zone' + (tray.layout === 'order' ? ' is-order' : ''));
            row.dataset.act = 'tray-row';
            row.dataset.zone = zone.id;
            var label = zoneLabel(zone, client.model);
            if (label) row.appendChild(el('span', 'sk-tray-label', label));
            zone.items.forEach(function (item, index) {
                var node;
                if (item.card || !item.count) {
                    node = el('div', 'sk-tray-item', '');
                    node.appendChild(cardNode(item.card, size, {slot: !item.card && !slots ? item.label : undefined}, client));
                } else {
                    // a hand seen from outside: the back of the theme's cards and how many there are
                    node = el('div', 'sk-tray-item sk-tray-hidden' + (hasBack ? ' has-back' : ''));
                    node.appendChild(el('span', 'sk-tray-count', '×' + item.count));
                }
                if (slots && item.label) {              // every slot of a seat is named over what it holds, or over nothing
                    node.classList.add('has-caption');
                    node.appendChild(el('span', 'sk-tray-caption', item.label));
                }
                if (item.card) node.title = tooltipOfCard(item.card);
                node.dataset.act = 'tray';
                node.dataset.zone = zone.id;
                node.dataset.index = String(index);
                setTrayState(node, item);
                row.appendChild(node);
            });
            holder.appendChild(row);
        });
    }

    /** What a tray holds, without what is chosen or marked in it (presenter.tray_structure): the same, and its cards
     * are those drawn already. */
    function trayStructure(tray) {
        return JSON.stringify([tray.layout, tray.title, tray.message, tray.min, tray.max, tray.zones.map(function (zone) {
            return [zone.id, zone.label, zone.items.map(function (item) {
                return [item.option, item.card ? item.card.id : null, item.count,
                        item.id === undefined ? null : item.id, item.label === undefined ? null : item.label];
            })];
        })]);
    }

    /** Whether an item of the tray is chosen, marked or may be clicked (its card and its caption likewise). */
    function setTrayState(node, item) {
        var card = node.querySelector('.sk-card'), caption = node.querySelector('.sk-tray-caption'), live = !item.off && !item.locked;
        node.classList.toggle('is-mark', !!item.mark);
        node.classList.toggle('is-on', !!item.on);
        node.classList.toggle('is-clickable', live);
        if (card) {
            card.classList.toggle('is-dim', !live);
            card.classList.toggle('is-chosen', !!(item.on || item.mark));
            card.classList.toggle('is-clickable', live);
        }
        if (caption) caption.classList.toggle('is-on', !!item.on);
    }

    /** Draw the tray into its holder.  Drawn anew at every click, its cards would be made again and their pictures
     * loaded once more -- a blink at each click --, so where only what is chosen or marked in it changed the cards stay
     * and their state is set again. */
    Page.prototype.drawTrayRegion = function (tray, client) {
        var holder = this.nodes.tray, key = JSON.stringify(tray), structure, nodes;
        if (this.drawn.tray === key) return;
        this.drawn.tray = key;
        if (!tray) {
            holder.replaceChildren();
            this.drawn.trayStructure = '';
            return;
        }
        structure = trayStructure(tray);
        nodes = holder.querySelectorAll('.sk-tray-item');
        if (this.drawn.trayStructure === structure && nodes.length === tray.zones.reduce(function (sum, zone) { return sum + zone.items.length; }, 0)) {
            var at = 0;
            tray.zones.forEach(function (zone) { zone.items.forEach(function (item) { setTrayState(nodes[at++], item); }); });
            return;
        }
        this.drawn.trayStructure = structure;
        // on a phone the tray floats over the compact table: draw mini (52 x 74, still >= 40 x 40 touch target) directly
        // so 6-slot areas (过河拆桥) and 5-8 card harvests fit in one horizontal row instead of wrapping vertically
        drawTray(holder, tray, client, this.flows() ? 'mini' : 'hand');
    };

    /** The tray is too tall for the table with its cards whole (观星 where the room is low): its cards are mini then, as
     * the desktop page has them (``Tray.card_size`` of ui/tray.py).  It is drawn from whole cards whenever it is drawn
     * anew -- on a resize too -- so that it is whole again where there is room. */
    Page.prototype.fitTray = function (tray, client) {
        var holder = this.nodes.tray;
        if (holder.classList.contains('sk-tray--mini') || holder.hidden) return;
        if (holder.scrollHeight > holder.clientHeight + 1) drawTray(holder, tray, client, 'mini');
    };

    Page.prototype.build = function () {
        var nodes = this.nodes, element = this.element;
        element.classList.add('sk');
        // the set-up
        nodes.setup = el('section', 'sk-setup');
        element.appendChild(nodes.setup);
        // the codex (图鉴, 2026-12-17): opened from the set-up by its key and left by its own; drawn into by ``drawCodex``
        nodes.codex = el('section', 'sk-codex');
        nodes.codex.hidden = true;
        element.appendChild(nodes.codex);
        // the screen of the pick of heroes (选将, 2026-12-25, ``ui/draft.py``): what a game of the pick shows
        // before its table is laid out, drawn into by ``drawDraft``
        nodes.draft = el('section', 'sk-draft');
        nodes.draft.hidden = true;
        element.appendChild(nodes.draft);
        // the table
        nodes.game = el('section', 'sk-game');
        element.appendChild(nodes.game);
        nodes.top = el('header', 'sk-top');
        nodes.game.appendChild(nodes.top);
        nodes.title = el('span', 'sk-title', 'PokeShark');
        nodes.top.appendChild(nodes.title);
        nodes.mode = el('span', 'sk-top-mode');
        nodes.top.appendChild(nodes.mode);
        nodes.top.appendChild(el('span', 'sk-top-space'));
        // the middle of the line (ui/panels.py, ``TopBar``): whose turn and which phase of it -- the phases of a turn as chips
        // (the one the game is in golden), and the seat whose turn it is.  A line too narrow for the chips (the style sheet
        // takes them off) has the phase in words after the number of the turn
        nodes.turn = el('span', 'sk-top-turn');
        nodes.turnWord = el('span', 'sk-top-turn-word');
        nodes.turn.appendChild(nodes.turnWord);
        nodes.turnPhase = el('span', 'sk-top-turn-phase');
        nodes.turn.appendChild(nodes.turnPhase);
        nodes.top.appendChild(nodes.turn);
        nodes.phases = el('span', 'sk-phases');
        nodes.phases.setAttribute('aria-hidden', 'true');
        nodes.top.appendChild(nodes.phases);
        nodes.who = el('span', 'sk-top-who');
        nodes.top.appendChild(nodes.who);
        // the zone over the whole table while the environment pack is on (万象天境; ui/panels.py, ``Field``): a tile for the
        // weather and one for the terrain, drawn by ``drawGame`` -- a DIV, that it is not the last span of the line (the
        // style sheet breaks the tall phone's line after that one: ``.sk-top-space:last-of-type``).  Nothing without the pack
        nodes.field = el('div', 'sk-field');
        nodes.field.hidden = true;
        nodes.top.appendChild(nodes.field);
        nodes.top.appendChild(el('span', 'sk-top-space'));
        nodes.logKey = button('sk-speed', 'log', '战报');
        nodes.logKey.setAttribute('aria-pressed', 'true');
        nodes.top.appendChild(nodes.logKey);
        nodes.auto = button('sk-toggle', 'auto', '托管');
        nodes.auto.title = TIPS.auto;
        nodes.auto.setAttribute('aria-pressed', 'false');
        nodes.top.appendChild(nodes.auto);
        // one key for the speed, not three (2026-12-18, the user's word: 1x/2x/4x 可以直接用一个按钮): it says
        // the speed the page has, and a click goes on to the next (``Client.cycleSpeed``)
        nodes.speed = button('sk-speed', 'cycle-speed', '1×');
        nodes.speed.title = speedTip(1);
        nodes.speeds = [nodes.speed];
        nodes.top.appendChild(nodes.speed);
        // 简易版, beside the speed (ui/panels.py, ``btn_simple``): a key that holds for the whole game
        nodes.simple = button('sk-toggle', 'simple', '简易');
        nodes.simple.title = TIPS.simple;
        nodes.simple.setAttribute('aria-pressed', 'false');
        nodes.top.appendChild(nodes.simple);
        // the browser's fullscreen (shark.js ``fullscreen``, like web/pbe.js of the host): an icon-only key between
        // the speeds and the danger keys.  Born hidden -- it shows only where the browser has the fullscreen at all
        // (an iPhone's Safari takes none) --, its figure is painted by the one painter for every button with data-fs
        // in this page's element
        nodes.full = button('sk-full', 'fullscreen', '');
        nodes.full.title = TIPS.full;
        nodes.full.setAttribute('data-fs', 14);
        nodes.full.hidden = true;
        nodes.top.appendChild(nodes.full);
        if (fullscreen.available()) {
            nodes.full.hidden = false;
            fullscreen.watch(this.element);
        }
        // the settings of the game (2026-12-29, the user's word: 手动/自动标记身份的按钮，可以放在游戏内的设置里切换，而不是在主界面切换): one key
        // among those that hold for the whole game -- on the tall phone in the one row of them, the eighth where
        // 简易 stands too --, shown where the game has
        // something to set (an identity game: the marks of identity) and opening a box under itself (``Page.showSettings``).  Born hidden
        nodes.settings = button('', 'settings', SETTINGS_WORD);
        nodes.settings.title = TIPS.settings;
        nodes.settings.setAttribute('aria-haspopup', 'menu');
        nodes.settings.setAttribute('aria-expanded', 'false');
        nodes.settings.hidden = true;
        nodes.top.appendChild(nodes.settings);
        // (on a phone the row reads 离开, 认输 -- the user's order of 2026-12-18; the style sheet says so by ``order``)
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
        // what letting a dragged card go on the table does, written over the stage's outline meanwhile (``Page.sayDrag``)
        nodes.dropWords = el('span', 'sk-stage-drop-word', '');
        nodes.stage.appendChild(nodes.dropWords);
        nodes.table.appendChild(nodes.stage);
        nodes.piles = el('div', 'sk-piles');
        nodes.table.appendChild(nodes.piles);
        // the tray: over the table while a prompt about cards is answered (drawGame)
        nodes.tray = el('div', 'sk-tray');
        nodes.tray.hidden = true;
        nodes.table.appendChild(nodes.tray);
        // the console under the table (the user's UI review of 2026-12-11 asked for the bottom of the page to be one piece,
        // ui/page.py): my card, the region of my skills, and over my hand the hint of what to do next with the buttons that
        // choose with it; at the right of the hand, one under the other, the keys that answer -- from the top the key that
        // confirms (使用, 弃置 or 确定), 取消, 结束回合 (直接看结局 in its place while the seat has fallen and watches).
        // Held sideways they are a row, put in their order by the style sheet: 结束回合, 取消, the key.
        // The box is always there and always as wide
        // (the style sheet says 96): a box that went and came would move the hand beside it (ui/action_bar.py,
        // AnswerKeys)
        nodes.strip = el('div', 'sk-console');
        nodes.centre.appendChild(nodes.strip);
        nodes.mine = el('div', 'sk-mine');
        nodes.strip.appendChild(nodes.mine);
        nodes.skills = el('div', 'sk-skills');
        nodes.strip.appendChild(nodes.skills);
        nodes.mid = el('div', 'sk-mid');
        nodes.strip.appendChild(nodes.mid);
        // the hint over the hand (ui/action_bar.py, ``ActionBar``): the line that says what to do next and the line under it,
        // and the buttons that choose with beside them
        nodes.bar = el('div', 'sk-bar');
        nodes.mid.appendChild(nodes.bar);
        nodes.hint = el('p', 'sk-hint-line');
        nodes.bar.appendChild(nodes.hint);
        nodes.line = el('div', 'sk-bar-line');
        nodes.bar.appendChild(nodes.line);
        nodes.detail = el('p', 'sk-detail');
        nodes.line.appendChild(nodes.detail);
        nodes.flow = el('div', 'sk-flow');
        nodes.line.appendChild(nodes.flow);
        nodes.note = el('p', 'sk-note');
        nodes.bar.appendChild(nodes.note);
        nodes.hand = el('div', 'sk-hand');
        nodes.mid.appendChild(nodes.hand);
        nodes.keys = el('div', 'sk-keys');
        nodes.keys.setAttribute('role', 'group');
        nodes.keys.setAttribute('aria-label', '应答');
        nodes.strip.appendChild(nodes.keys);
        nodes.use = button('sk-primary', 'use', '使用');
        nodes.keys.appendChild(nodes.use);
        nodes.cancel = button('sk-btn-cancel', 'cancel', '取消');
        nodes.keys.appendChild(nodes.cancel);
        nodes.end = button('', 'end', '结束回合');
        nodes.keys.appendChild(nodes.end);
        nodes.skip = button('', 'skip', '直接看结局');
        nodes.keys.appendChild(nodes.skip);
        // backdrop behind the slide-over log drawer on phones (hidden on desktop by shark.css; tapping it shuts the log)
        nodes.logScrim = el('div', 'sk-log-scrim');
        nodes.logScrim.dataset.act = 'shut';
        nodes.logScrim.hidden = true;
        nodes.body.appendChild(nodes.logScrim);
        // the log beside the table (ui/panels.py, ``LogPanel``): its head -- the name, the keys of its two levels and the key
        // that shuts it --, what it shows, and shut to a strip the key that opens it
        nodes.log = el('aside', 'sk-log');
        nodes.body.appendChild(nodes.log);
        nodes.logHead = el('div', 'sk-log-head');
        nodes.log.appendChild(nodes.logHead);
        nodes.logHead.appendChild(el('span', 'sk-log-title', LOG_TITLE));
        nodes.logLevels = LOG_LEVELS.map(function (word, index) {
            var node = button('sk-level', 'level', word);
            node.dataset.id = String(index);
            node.setAttribute('aria-pressed', 'false');
            return node;
        });
        nodes.logLevels.forEach(function (node) { nodes.logHead.appendChild(node); });
        nodes.logShut = button('sk-shut', 'shut', '');
        nodes.logShut.appendChild(el('span', 'sk-shut-icon', '»'));
        nodes.logShut.appendChild(el('span', 'sk-shut-word', '关闭'));
        nodes.logHead.appendChild(nodes.logShut);
        nodes.logView = el('div', 'sk-log-view');
        nodes.log.appendChild(nodes.logView);
        nodes.logOpenKey = button('sk-shut sk-log-open', 'open', '«');
        nodes.log.appendChild(nodes.logOpenKey);
        // the skills of a seat, shown by a tap on its plate (``Page.peek``, 2026-12-17): a box over the table by the plate.
        // A phone has no mouse to rest on a plate, so what its tool tip says -- the hero's skills -- could not be read
        // in a game; the box is shut by a tap anywhere else and by its own key
        nodes.peek = el('div', 'sk-peek');
        nodes.peek.hidden = true;
        nodes.body.appendChild(nodes.peek);
        // what a card says of itself, shown by holding it down (``Page.infoPress``, 2026-12-29, the user's word:
        // 长按一张牌时，可以显示它的介绍，点击其他位置时就关闭): a phone has no mouse to rest on a card, so what its
        // tool tip says -- the name of it and what the rules say it does -- could not be read.  A tap anywhere else
        // shuts the box, and so does its own key
        nodes.info = el('div', 'sk-info');
        nodes.info.hidden = true;
        nodes.body.appendChild(nodes.info);
        // the picker of the marks of identity (2026-12-29, the user's words of that day: 身份标签变为可点击下拉框; then 不需要这么大的下拉框，
        // 可以用紧凑模式 2x2的小选择框; then 让2x2的左上的选项，正覆盖身份标记框): four boxes the size of the label of a seat whose
        // identity is hidden, opened by a click on the label -- the first lies over the label itself.  A tap anywhere else shuts it
        nodes.roleMenu = el('div', 'sk-role-menu');
        nodes.roleMenu.setAttribute('role', 'listbox');
        nodes.roleMenu.hidden = true;
        nodes.body.appendChild(nodes.roleMenu);
        // the settings of the game: a box under the key of the line above the table (what it holds is the model's: ``marks``)
        nodes.settingsBox = el('div', 'sk-settings');
        nodes.settingsBox.setAttribute('role', 'menu');
        nodes.settingsBox.hidden = true;
        nodes.body.appendChild(nodes.settingsBox);

        // the end of a game, over all of it
        nodes.overlay = el('div', 'sk-overlay');
        nodes.overlay.hidden = true;
        nodes.overlay.setAttribute('aria-live', 'polite');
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
            if (!target || !element.contains(target)) {
                // a tap on the box of a seat's skills shuts it; a tap on a plate that answers no click of the game (one
                // that cannot be chosen now) shows that seat's, or shuts them where they are shown (``Page.peek``)
                var plate = event.target.closest('.sk-plate');
                if (nodes.peek.contains(event.target)) page.peekShut();
                else if (nodes.roleMenu.contains(event.target)) page.menuShut();
                else if (plate && element.contains(plate)) page.peek(plate.dataset.id);
                return;
            }
            page.clicked(target.dataset.act, target);
        });
        // while the skills of a seat are shown, any tap shuts the box before it does what it was for (``Page.peekAway``):
        // one on another plate -- which then shows that seat's --, on a key of the page, or outside the page altogether.
        // It listens in the capture phase, so it runs before the plate's own click above
        this.listening = function (event) { page.infoAway(event); page.peekAway(event); page.menuAway(event); page.settingsAway(event); };
        document.addEventListener('click', this.listening, true);
        // the keyboard opens the picker of the marks where the mouse's click does: Enter or the space bar on the label that opens it
        element.addEventListener('keydown', function (event) {
            var badge = event.target && event.target.dataset ? event.target : null;
            if ((event.key === 'Enter' || event.key === ' ') && badge && badge.dataset.act === 'role' && element.contains(badge)) {
                event.preventDefault();
                page.roleMenu(badge.closest('.sk-plate').dataset.id);
            }
        });
        element.addEventListener('change', function (event) {
            var field = event.target.dataset.field;
            if (field === 'hero' || field === 'identity') page.client.choose(field, event.target.value);
        });
        // the mouse, or a finger, goes down on a card of the hand that can be clicked -- where it goes on and comes up is heard
        // until then, and a card is dragged to where it is used from there (``Page.pressed``, 2026-12-25) --; a finger goes down
        // on ANY card, or a chip of equipment, or a letter of the judgement area -- held down, the box of what it is shows
        // (``Page.infoPress``): a phone reads a card's words no other way
        element.addEventListener('pointerdown', function (event) { page.pressed(event); page.infoPress(event); });
        // while the box of a card is waited for or stands, the browser's own menu of a long press is not wanted
        element.addEventListener('contextmenu', function (event) {
            if ((page.infoHold || !page.nodes.info.hidden) && event.target.closest
                && event.target.closest('.sk-card, .sk-equip, .sk-judge') && element.contains(event.target.closest('.sk-card, .sk-equip, .sk-judge'))) {
                event.preventDefault();
            }
        });
        // the mouse comes onto a card of the hand or leaves it: the card shows its whole face meanwhile (``Page.handOver``)
        [['mouseover', true], ['mouseout', false]].forEach(function (watched) {
            element.addEventListener(watched[0], function (event) {
                var card = event.target.closest ? event.target.closest('.sk-hand .sk-card') : null;
                if (card && element.contains(card) && !(event.relatedTarget && card.contains(event.relatedTarget))) {
                    page.handOver(card, watched[1]);
                }
            });
        });
    };

    /** The mouse came onto the card ``node`` of the hand, or left it (``HandView._relayout`` of ui/hand.py): while it rests on one
     * that can be clicked, that card shows its whole face -- the next one does not lie over it then -- and lies over its
     * neighbours (the stylesheet lifts it); the face is drawn for what is seen again when the mouse leaves. */
    Page.prototype.handOver = function (node, over) {
        if (!node.skCard) return;
        if (over && root.matchMedia && !root.matchMedia('(hover: hover)').matches) return;
        if (over && this.drag) return;                   // the card being dragged is not lifted over its neighbours (``dragStart``)
        var may = node.classList.contains('is-clickable') && !node.classList.contains('is-dim');
        if (over && may) {
            node.classList.add('is-hovered');
            if (node.skReveal !== 0) placeFace(node, node.skCard, node.skSize, 0, this.client);
        } else {
            node.classList.remove('is-hovered');
            var reveal = parseFloat(node.dataset.reveal) || 0;
            if (node.skReveal !== reveal) placeFace(node, node.skCard, node.skSize, reveal, this.client);
        }
    };

    /** The pointer went down on a card of the hand that can be clicked -- the left button of a mouse, or a finger: where it goes on and
     *  where it comes up are heard until it comes up, on the document (it leaves the card at once).  A card is dragged to where it is
     *  used from there (2026-12-25, the user's word: 手牌使用拖动法使用; ``Page.pointered``). */
    Page.prototype.pressed = function (event) {
        var card = event.target.closest ? event.target.closest('.sk-hand .sk-card') : null;
        if (event.button !== 0 || !card || !card.skCard || !this.element.contains(card)) return;
        if (!card.classList.contains('is-clickable') || card.classList.contains('is-dim')) return;
        this.pressEnd();
        var touch = event.pointerType !== 'mouse';
        this.press = {id: event.pointerId, card: card, x: event.clientX, y: event.clientY, touch: touch,
                      slop: touch ? DRAG_TOUCH_SLOP : DRAG_SLOP};
        // the method of the page, bound to it: under its own name (``hearing``) -- the listener is not stored on the method's own
        // name, or the first move would call the listener from the listener for ever (seen in a browser on 2026-12-26: no drag began)
        this.hearing = this.pointered.bind(this);
        document.addEventListener('pointermove', this.hearing);
        document.addEventListener('pointerup', this.hearing);
        document.addEventListener('pointercancel', this.hearing);
    };

    /** Nothing is heard of the pointer that went down on a card of the hand any more (it came up, or the browser took it). */
    Page.prototype.pressEnd = function () {
        if (this.hearing) {
            document.removeEventListener('pointermove', this.hearing);
            document.removeEventListener('pointerup', this.hearing);
            document.removeEventListener('pointercancel', this.hearing);
            this.hearing = null;
        }
        this.press = null;
    };

    /** The pointer that went down on a card of the hand went on, or came up, or was taken by the browser (a scroll it began itself).
     *  Gone further than a drag begins, the card is dragged where it can be (``dragStart``); while it is, where the pointer is says what
     *  the seats and the stage show; come up, it is let go where it is (``dropAt``).  Come up with no drag gone before, it is a click,
     *  the browser's to send. */
    Page.prototype.pointered = function (event) {
        var press = this.press;
        if (!press || event.pointerId !== press.id) return;
        if (event.type === 'pointercancel') {
            this.pressEnd();
            if (this.drag) this.dragEnd(false);          // the browser took the pointer: the drag is given up
            return;
        }
        if (event.type === 'pointerup') {
            this.pressEnd();
            if (this.drag) this.dropAt(event.clientX, event.clientY);
            return;
        }
        if (!this.drag) {
            if (Math.max(Math.abs(event.clientX - press.x), Math.abs(event.clientY - press.y)) < press.slop) return;
            this.dragStart(event.clientX, event.clientY);
            if (!this.drag) return;                      // the card cannot be dragged: what comes of the pointer is a click, or nothing
        }
        this.dragOver(event.clientX, event.clientY);
    };

    /** The drag of the card that the pointer went down on begins (``presenter.drag_of``): a copy of the card stands under the pointer --
     *  under a finger, a little above it -- and the seats and the stage say where it can be let go.  Where the card cannot be dragged
     *  nothing happens. */
    Page.prototype.dragStart = function (x, y) {
        var client = this.client, press = this.press, node = press.card, card = node.skCard;
        var answer = client.model && client.model.request ? dragOf(client.model, client.choice, card.id) : null;
        if (answer === null) return;
        this.peekShut();                                 // the box of a seat's skills (a phone) would stand in the way of the table
        var box = node.getBoundingClientRect(), ghost = document.createElement('div');
        ghost.className = 'sk-drag';
        ghost.style.width = box.width + 'px';
        ghost.style.height = box.height + 'px';
        ghost.appendChild(cardNode(card, node.skSize, null, client));
        this.element.appendChild(ghost);
        this.drag = {card: card.id, node: node, ghost: ghost, answer: answer, asked: client.model.request.id, over: undefined,
                     dx: x - box.left, dy: y - box.top, w: box.width, h: box.height, lift: press.touch ? box.height * DRAG_LIFT : 0};
        node.classList.remove('is-hovered');             // the card of the hand stays where it lay: half-seen, under the copy
        node.classList.add('is-dragging');
        this.element.classList.add('is-dragging');
        try { node.setPointerCapture(press.id); } catch (error) { /* a pointer that is gone already: the document hears it anyway */ }
        this.sayDrag();
    };

    /** The pointer dragging the card is at the viewport's (``x``, ``y``): the copy follows it, and where it is over is said to the seats
     *  and to the stage (``sayDrag``). */
    Page.prototype.dragOver = function (x, y) {
        var drag = this.drag;
        if (!drag) return;
        var place = this.dragPlace(x, y);
        if (place !== drag.over) {                  // another place under the pointer: the copy glides to where it stands there
            drag.over = place;
            this.glide();
            this.sayDrag();
        }
        var at = this.copyAt(x, y, place);
        drag.ghost.style.transform = 'translate(' + at[0].toFixed(1) + 'px, ' + at[1].toFixed(1) + 'px)';
    };

    /** Where the copy of the dragged card has its corner at the top left while the pointer is at the viewport's (``x``, ``y``) over
     *  ``place`` (``dragPlace``): under the pointer -- above a finger, by ``DRAG_LIFT`` of the card, and never off the top of the window --;
     *  over the card of a seat, BESIDE that card, on the side of it that looks to the middle of the table (``docked``): the seat that
     *  goes half-seen, or that is washed in light red and wears the sign that says no, is seen whole.  (Until 2026-12-26 the copy lay
     *  over it: in the pictures of a desk and of a phone the copy hid the portrait with the sign, and on a phone, lifted above the
     *  finger, it stood off the top of the window over the seats of the top row.) */
    Page.prototype.copyAt = function (x, y, place) {
        var drag = this.drag, left = x - drag.dx, top = y - drag.dy - drag.lift;
        if (place !== null && place !== TABLE) {
            var plate = this.element.querySelector('.sk-plate[data-id="' + place + '"]');   // the person's own card wears the id too
            if (plate) return this.docked(plate.getBoundingClientRect(), left, top, drag.w, drag.h);
        }
        return [left, Math.max(DRAG_EDGE, top)];
    };

    /** The corner at the top left of the copy (``w`` × ``h``) of the dragged card put nowhere over the card of a seat (``card``: its
     *  rectangle in the viewport): beyond one of its four sides -- under it, over it, at its right, at its left --, the one that stands
     *  inside the window, that hides the card of no other seat (``DRAG_HIDDEN``: the copy lies over more of a card, or a card lies over
     *  more of the copy, than that share of the smaller), and that is nearest to the middle of the stage, in that order (a side that
     *  stands out of the window is the last taken, and then the one that stands least out of it).  Along the side the copy
     *  follows where the pointer is (``left`` and ``top``: where it would stand under the pointer), kept ``DRAG_EDGE`` inside the
     *  window. */
    Page.prototype.docked = function (card, left, top, w, h) {
        var stage = this.nodes.stage.getBoundingClientRect(), others = [];
        var cx = stage.left + stage.width / 2, cy = stage.top + stage.height / 2, width = root.innerWidth, height = root.innerHeight;
        var inside = function (value, most) { return Math.max(DRAG_EDGE, Math.min(most - DRAG_EDGE, value)); };
        // how much of the smaller of the copy and the card of another seat the two cover, where the copy is at (``x``, ``y``)
        var hidden = function (x, y, box) {
            var across = Math.min(x + w, box.right) - Math.max(x, box.left), down = Math.min(y + h, box.bottom) - Math.max(y, box.top);
            if (across <= 0 || down <= 0) return 0;
            return across * down / Math.min(w * h, box.width * box.height);
        };
        Array.prototype.forEach.call(this.element.querySelectorAll('.sk-plate'), function (plate) {
            var box = plate.getBoundingClientRect();
            if (box.left !== card.left || box.top !== card.top || box.width !== card.width || box.height !== card.height) others.push(box);
        });
        var corners = [
            [inside(left, width - w), card.bottom + DRAG_GAP],           // under the card
            [inside(left, width - w), card.top - DRAG_GAP - h],          // over the card
            [card.right + DRAG_GAP, inside(top, height - h)],            // at its right
            [card.left - DRAG_GAP - w, inside(top, height - h)]          // at its left
        ];
        var best = corners[0], bestKey = null;
        corners.forEach(function (corner) {
            var out = Math.max(DRAG_EDGE - corner[0], corner[0] - (width - w - DRAG_EDGE), DRAG_EDGE - corner[1], corner[1] - (height - h - DRAG_EDGE));
            var covered = 0;
            if (out <= 0) others.forEach(function (box) { if (hidden(corner[0], corner[1], box) > DRAG_HIDDEN) covered++; });
            var key = [out > 0 ? 1 : 0, covered, Math.round(Math.pow(corner[0] + w / 2 - cx, 2) + Math.pow(corner[1] + h / 2 - cy, 2)), out];
            if (bestKey === null || key[0] < bestKey[0] || (key[0] === bestKey[0] && (key[1] < bestKey[1] || (key[1] === bestKey[1] && (
                    key[2] < bestKey[2] || (key[2] === bestKey[2] && key[3] < bestKey[3])))))) {
                bestKey = key;
                best = corner;
            }
        });
        return best;
    };

    /** The place under the pointer changed: the copy of the dragged card glides from where it stood to where it stands now -- for a
     *  moment the style sheet lets its place change smoothly (``is-gliding``); then it follows the pointer at once again.  Nothing of it
     *  where nothing moves on the page. */
    Page.prototype.glide = function () {
        var ghost = this.drag ? this.drag.ghost : null, page = this;
        if (!ghost || !this.moves()) return;
        ghost.classList.add('is-gliding');
        root.clearTimeout(this.gliding);
        this.gliding = root.setTimeout(function () { ghost.classList.remove('is-gliding'); }, DRAG_GLIDE_MS + 40);
    };

    /** What the viewport's (``x``, ``y``) is over of the places a dragged card can be let go on: the id of the seat whose card is there,
     *  ``TABLE`` for the stage -- and for the piles where they stand in it, the middle of the table --, else null.  What follows the
     *  pointer takes nothing (``pointer-events``), so it is not in the way. */
    Page.prototype.dragPlace = function (x, y) {
        var node = document.elementFromPoint(x, y);
        while (node && node !== document.documentElement) {
            if (node === this.nodes.stage || (node === this.nodes.piles && this.pilesInside())) return TABLE;
            if (node.classList.contains('sk-plate')) return node.dataset.id || null;
            node = node.parentElement;
        }
        return null;
    };

    /** Show what the card being dragged can be let go on, and where it is over now (``Page.drag.over``; ``ui/page.py``, ``_say_drag``): a
     *  seat that takes it outlined, half-seen and lit while it is over that (虚化); a seat it is over and that does not take it washed in
     *  light red, with the sign that says no; the stage outlined where the card can be let go on the table, with what that does written over
     *  the outline and lit while it is over it.  With no drag going nothing of it is shown. */
    Page.prototype.sayDrag = function () {
        var drag = this.drag, answer = drag ? drag.answer : null, over = drag ? drag.over : undefined;
        var takes = {}, state = '', words = '', page = this;
        if (answer) answer.seats.forEach(function (seat) { takes[seat[0]] = true; });
        if (answer && answer.table !== null) {
            var label = '', request = this.client.model.request;
            if (answer.table.type === 'choice') {           // a response prompt: the option the card answers by (打出【闪】♥J…)
                var option = request.options.filter(function (one) { return answer.table.ids.indexOf(one.id) >= 0; })[0];
                label = option ? option.words : '';
            } else {
                var action = request.actions.filter(function (one) { return one.id === answer.table.id; })[0];
                label = action ? action.label : '';
            }
            state = over === TABLE ? 'is-over' : 'is-drop';
            words = (over === TABLE ? '松开：' : '') + label;
        }
        this.nodes.stage.classList.toggle('is-drop', state === 'is-drop');
        this.nodes.stage.classList.toggle('is-over', state === 'is-over');
        this.nodes.piles.classList.toggle('is-drop', state === 'is-drop' && this.pilesInside());
        this.nodes.piles.classList.toggle('is-over', state === 'is-over' && this.pilesInside());
        this.nodes.dropWords.textContent = words;
        Array.prototype.forEach.call(this.element.querySelectorAll('.sk-plate'), function (plate) {
            var id = plate.dataset.id, shown = '';
            if (answer && id) {
                if (takes[id]) shown = over === id ? 'is-over' : 'is-drop';
                else if (over === id) shown = 'is-no-drop';
            }
            plate.classList.toggle('is-drop', shown === 'is-drop');
            plate.classList.toggle('is-over', shown === 'is-over');
            plate.classList.toggle('is-no-drop', shown === 'is-no-drop');
        });
    };

    /** The pointer dragging the card came up at the viewport's (``x``, ``y``): let go where the card can be used, what is chosen becomes what
     *  a click on the card and a click there would have made and the answer is given (``Client.dropCard``); anywhere else the drag is
     *  given up and nothing that was chosen before is touched. */
    Page.prototype.dropAt = function (x, y) {
        var drag = this.drag;
        if (!drag) return;
        this.dragOver(x, y);
        var card = drag.card, place = drag.over;
        this.dragEnd(true);
        this.client.dropCard(card, place);
    };

    /** The drag is over: the copy of the card goes -- at once where the card was let go somewhere, gliding back into the hand where it was
     *  given up --, the card stands whole again, the seats and the stage say nothing of a drag, and the click the browser sends after the
     *  pointer that dragged is kept from being a click on the card. */
    Page.prototype.dragEnd = function (taken) {
        var drag = this.drag, page = this;
        if (!drag) return;
        this.drag = null;
        var ghost = drag.ghost;
        root.clearTimeout(this.gliding);
        ghost.classList.remove('is-gliding');
        this.sayDrag();
        drag.node.classList.remove('is-dragging');
        this.element.classList.remove('is-dragging');
        var home = drag.node.isConnected ? drag.node.getBoundingClientRect() : null;
        if (taken || !home || !this.moves() || !root.Element || !Element.prototype.animate) {
            ghost.remove();
        } else {
            var back = ghost.animate([
                {transform: ghost.style.transform, opacity: 0.92},
                {transform: 'translate(' + home.left.toFixed(1) + 'px, ' + home.top.toFixed(1) + 'px)', opacity: 0.5}],
                {duration: this.ms(DRAG_BACK_MS), easing: 'ease-out'});
            back.onfinish = function () { ghost.remove(); };
        }
        this.keepClick();
    };

    /** The pointer that dragged a card came up: the browser may send a click after it -- with the pointer held by the card, to the card
     *  itself --, and that is not a click on the card.  The first click on the page in the moment after is kept from it, and the listener
     *  goes by itself after ``DRAG_CLICK_MS``: the click of the mouse comes at once after its release (heard within 6 ms of it, in headless
     *  Chromium; ``tmp/probe_web_click_after_drag.py`` of the round's folder), a finger that dragged sends none -- and a tap the player
     *  gives next is theirs, for its click comes at the end of its own touch.  Until 2026-12-26 it stood 400 ms: on a phone a tap on a
     *  card or a key right after a drag was let go was lost. */
    Page.prototype.keepClick = function () {
        var page = this;
        if (this.swallow) return;
        var gone = function () {
            document.removeEventListener('click', swallow, true);
            if (page.swallow === swallow) page.swallow = null;
        };
        var swallow = function (event) {
            if (!page.element.contains(event.target)) return;
            event.stopPropagation();                    // the element hears no click of it (``Page.clicked``)
            gone();                                     // one click: the one the browser sent for the pointer that dragged
        };
        this.swallow = swallow;
        document.addEventListener('click', swallow, true);
        root.setTimeout(gone, DRAG_CLICK_MS);           // ... or none comes
    };

    /** Which cards of the hand can be dragged to where it is used now (``Client.dragOf``): said by a class of theirs, that the style
     *  sheet keeps the browser from taking a touch on them its own way -- and says of the hand whether it scrolls, where a finger may
     *  still scroll it sideways. */
    Page.prototype.sayDraggable = function () {
        var client = this.client, holder = this.nodes.hand;
        holder.classList.toggle('is-scrollable', holder.scrollWidth > holder.clientWidth + 1);
        // a play phase, or a prompt that asks for a card to be played in answer (``dragOfPrompt`` says which)
        var asked = client.screen === 'game' && client.model && client.model.request
            && (client.model.request.kind === PLAY || client.model.request.kind === PROMPT);
        Array.prototype.forEach.call(holder.children, function (node) {
            if (node.skCard) node.classList.toggle('is-draggable', !!asked && client.dragOf(node.skCard.id) !== null);
        });
    };

    Page.prototype.clicked = function (act, target) {
        var client = this.client;
        if (act === 'card') client.clickCard(target.dataset.id);
        else if (act === 'seat') client.clickSeat(target.dataset.id);
        else if (act === 'skill') client.clickSkill(target.dataset.id);
        else if (act === 'button') client.clickButton(target.dataset.id);
        else if (act === 'tray') client.clickTray(target.dataset.zone, Number(target.dataset.index));
        else if (act === 'tray-row') client.clickTrayRow(target.dataset.zone);
        else if (act === 'use') client.use();
        else if (act === 'cancel') client.cancel();
        else if (act === 'end') client.end();
        else if (act === 'skip') client.skip();
        else if (act === 'resign') client.twoStep('resign');
        else if (act === 'leave') client.twoStep('leave');
        else if (act === 'auto') client.setAuto(!client.auto);
        // the keys of the log say which way (``open``, ``shut``); its key on the line above the table turns it over from the
        // state shown -- not only from what was kept: where nothing was kept it stands open on a wide page, and the key shuts
        // it there at its first press (``fitLog``; the key of the desktop page does the same, ui/panels.py, ``TopBar``)
        else if (act === 'log' || act === 'open' || act === 'shut') {
            if (act === 'log') client.toggleLog(this.element.clientWidth >= LOG_FROM);
            else client.setLogOpen(act === 'open');                       // the strip's « opens, its » shuts
        }
        else if (act === 'level') client.setLogLevel(Number(target.dataset.id));
        else if (act === 'speed') client.setSpeed(Number(target.dataset.id));
        else if (act === 'cycle-speed') client.cycleSpeed();
        else if (act === 'simple') client.toggleSimple();
        else if (act === 'fullscreen') fullscreen.toggle();
        else if (act === 'mode' || act === 'difficulty' || act === 'pool' || act === 'pack') client.choose(act, target.dataset.id);
        else if (act === 'candidate') client.clickCandidate(target.dataset.id);
        else if (act === 'confirm-pick') client.confirmPick();
        // the marks of identity (2026-12-29): the key of the settings of the game and its two ways (自动 / 手动, ``data-id``); the label
        // of a seat's role that opens the picker; a box of it (``data-seat``: the seat, ``data-id``: the role) and the one that clears
        else if (act === 'settings') this.settingsMenu();
        else if (act === 'marks') { client.setMarks(target.dataset.id); this.settingsShut(); }
        else if (act === 'role') this.roleMenu(target.closest('.sk-plate').dataset.id);
        else if (act === 'mark') { client.mark(target.dataset.seat, target.dataset.id); this.menuShut(); }
        else if (act === 'unmark') { client.mark(target.dataset.seat, ''); this.menuShut(); }
        else if (act === 'start') this.start();
        else if (act === 'lobby') client.toLobby();
        // the codex: its key on the set-up opens it; its own key goes back; a tab, a group of it and an entry of that are
        // shown (on a phone an entry takes the list's place, and 回到列表 brings the list back); the name of a line that goes
        // to another entry is a way there.  All of it is the client's (``Client.codexGo`` says where "the first there is" is),
        // and the page is drawn by the change of state
        else if (act === 'codex') client.openCodex();
        else if (act === 'codex-close') client.closeCodex();
        else if (act === 'codex-tab') client.codexGo({tab: target.dataset.id}, false);
        else if (act === 'codex-group') client.codexGo({group: target.dataset.id}, false);
        else if (act === 'codex-entry') client.codexGo({entry: target.dataset.id}, true);
        else if (act === 'codex-go') client.codexGo({tab: target.dataset.tab, group: target.dataset.group, entry: target.dataset.entry}, true);
        else if (act === 'codex-list') client.codexGo(client.codexView, false);
        else if (act === 'field') this.peek(FIELD_PEEK + target.dataset.id);     // the box of an environment over the whole table
        else if (act === 'peek-shut') this.peekShut();
        // (the box of a card had a 关闭 key of its own until 2026-12-31: the user's word -- a tap outside the box
        // shuts it, and that is the one way)
        else if (act === 'again') client.again();
        else if (act === 'back') client.leaveGame();
    };

    /** Show the skills of the seat ``id`` by its plate, or shut them where they are shown (a tap on the same plate again).
     *  Any plate answers while it cannot be chosen -- a plate that can be chosen answers the click of the game (``clicked``)
     *  --, the person's own included.  (2026-12-17, the user's point: on a phone nothing showed a seat's skills, for a
     *  phone has no mouse to rest on its plate; the desktop page keeps to its tool tip.) */
    Page.prototype.peek = function (id) {
        this.peeked = this.peeked === id ? null : id;
        this.showPeek();
    };

    Page.prototype.peekShut = function () {
        this.peeked = null;
        this.showPeek();
    };

    /** A tap anywhere while the skills of a seat are shown: the box goes before the tap does what it was for.  A tap on
     *  the box itself is left to the box.  One on the plate that is shown -- or on the tile of the zone over the whole table
     *  that is shown -- keeps it in mind, so that ``peek``, which the same tap reaches next, shuts the box instead of opening
     *  it anew. */
    Page.prototype.peekAway = function (event) {
        var peek = this.nodes.peek, target = event.target;
        if (peek.hidden || peek.contains(target)) return;
        var anchor = target && target.closest ? this.peekAnchor(this.peeked) : null;
        if (!(anchor && anchor.contains(target) && this.element.contains(anchor))) this.peeked = null;
        peek.hidden = true;
    };

    var FIELD_PEEK = 'field:';
    /** ``peeked`` names a seat by its id, or an environment that stands over the whole table by ``field:`` and its slot.  This
     *  is the node such a thing is shown by: the plate of the seat, or the tile of the slot (``.sk-field-tile``). */
    Page.prototype.peekAnchor = function (id) {
        if (!id) return null;
        if (id.indexOf(FIELD_PEEK) !== 0) return this.plateOf(id);
        return this.nodes.field.querySelector('.sk-field-tile[data-id="' + id.slice(FIELD_PEEK.length) + '"]');
    };

    /** Draw the box of what is shown (``peeked``) where its node stands -- again at every model (a skill may be gained or
     *  spent meanwhile, an environment may be gone) and wherever the table is laid out anew.  For a seat: its head says the
     *  hero, its kingdom and its role, then a skill a line: its name, the words that say what it is (``tag`` of the model: 锁定技,
     *  获得, 已用, ...; 主公技 for a lord's) and what it does; then an environment set over it (the pack 万象天境) a line, as
     *  its chip's tool tip says it.  For the weather or the terrain over the whole table: its name, its slot, and what the
     *  tile's tool tip says.  Nothing is shown over the end of a game. */
    Page.prototype.showPeek = function () {
        var peek = this.nodes.peek, model = this.client.model;
        var target = this.peeked && model && this.client.screen === 'game' ? this.peekTarget(this.peeked, model) : null;
        if (!target || !this.nodes.overlay.hidden) {
            this.peeked = null;                 // the game is over, or what was shown is gone: a game that follows shows nothing
            peek.hidden = true;
            return;
        }
        peek.replaceChildren();
        var head = el('div', 'sk-peek-head');
        var shut = button('sk-shut sk-peek-shut', 'peek-shut', '关闭');
        shut.title = TIPS.shut;
        if (target.field) {
            var item = target.field;
            head.appendChild(el('span', 'sk-peek-name is-environment', item.name));
            head.appendChild(el('span', 'sk-peek-kingdom', item.slot));
            head.appendChild(shut);
            peek.appendChild(head);
            peek.appendChild(el('div', 'sk-peek-skill', item.tip));
        } else {
            var seat = target.seat, hero = seat.hero, name = el('span', 'sk-peek-name', hero.name);
            name.style.setProperty('--kingdom', hero.colour);
            head.appendChild(name);
            head.appendChild(el('span', 'sk-peek-kingdom', hero.kingdom_name));
            // the role where it is known; else the mark of identity (2026-12-29) as a guess (``is-auto``) or the player's own (``is-manual``)
            var mark = seat.mark || null;
            if (seat.role_name || mark) {
                head.style.setProperty('--role', seat.role_colour || (mark ? mark.colour : '#9aa7b9'));
                head.appendChild(el('span', 'sk-peek-role' + (seat.role_name ? '' : mark.how === AUTO ? ' is-auto' : ' is-manual'),
                                    seat.role_name || markWords(mark)));
            }
            head.appendChild(shut);
            peek.appendChild(head);
            // what the automatic marks believe of the seat: a line under its name
            var believed = beliefsWords(seat.beliefs);
            if (believed) peek.appendChild(el('div', 'sk-peek-skill is-beliefs', believed));
            hero.skills.forEach(function (skill) {
                var line = el('div', 'sk-peek-skill');
                line.appendChild(el('b', 'sk-peek-skill-name', '【' + skill.name + '】'));
                var words = [skill.tag].concat(skill.lord ? ['主公技'] : []).filter(Boolean).join('　');
                if (words) line.appendChild(el('span', 'sk-peek-tag', words));
                line.appendChild(el('span', 'sk-peek-text', skill.text));
                peek.appendChild(line);
            });
            (seat.environment || []).forEach(function (item) {
                peek.appendChild(el('div', 'sk-peek-skill is-environment', item.tip));
            });
        }
        peek.hidden = false;
        this.placePeek();
    };

    // what a card says of itself, shown by holding it down (2026-12-29, the user's word: 长按一张牌时，可以显示它的介绍，
    // 点击其他位置时就关闭).  A phone has no mouse to rest on a card, so what its tool tip says -- the name of it and
    // what the rules say it does -- could not be read.  The finger goes down on the card and stays: after ``LONG_PRESS_MS``
    // the box shows; it moves or comes up sooner, and the tap or the drag it was goes on as it was.  A tap anywhere else
    // shuts the box -- one on the card itself shuts it and does nothing else --, and so does the box's own key.

    /** How long the finger stays on a card before the box of what it is shows. */
    var LONG_PRESS_MS = 500;
    /** The box of the card is shown by the press that opened it coming up: that click is the page's to swallow, not the
     *  game's (a card of the hand would be played by the very press that meant to read it).  It is said by ``infoFresh``,
     *  cleared by the click itself, or by a next press when no click followed (the finger went away, or the browser took
     *  the pointer). */
    var CARDS_OF_INFO = '.sk-card, .sk-equip, .sk-judge';

    /** The pointer went down on something the page says a card's words of: a card anywhere (the hand, the stage, the tray,
     *  a loan), a chip of equipment on a plate, a letter of a judgement area -- each carries its card (``skCard``).  The
     *  pointer is heard until it comes up: gone ``LONG_PRESS_MS`` without a drag's worth of motion, the box shows
     *  (``infoHeld``); gone sooner, or taken by the browser, and nothing of this remains. */
    Page.prototype.infoPress = function (event) {
        if (event.pointerType === 'mouse' && event.button !== 0) return;
        this.infoFresh = false;                          // a press that is not the last one's click, whatever became of it
        var node = event.target.closest ? event.target.closest(CARDS_OF_INFO) : null;
        if (!node || !node.skCard || !this.element.contains(node)) return;
        this.infoCancelPress();
        var page = this;
        this.infoHold = {id: event.pointerId, node: node, x: event.clientX, y: event.clientY,
                         slop: event.pointerType === 'mouse' ? DRAG_SLOP : DRAG_TOUCH_SLOP};
        this.infoTimer = root.setTimeout(function () { page.infoTimer = null; page.infoHeld(); }, LONG_PRESS_MS);
        this.infoHearing = function (moved) { page.infoMoved(moved); };
        document.addEventListener('pointermove', this.infoHearing);
        document.addEventListener('pointerup', this.infoHearing);
        document.addEventListener('pointercancel', this.infoHearing);
    };

    /** Nothing is heard of the pointer that went down on a card any more: the timer and the hearing of it are given up. */
    Page.prototype.infoCancelPress = function () {
        if (this.infoTimer) { root.clearTimeout(this.infoTimer); this.infoTimer = null; }
        if (this.infoHearing) {
            document.removeEventListener('pointermove', this.infoHearing);
            document.removeEventListener('pointerup', this.infoHearing);
            document.removeEventListener('pointercancel', this.infoHearing);
            this.infoHearing = null;
        }
        this.infoHold = null;
    };

    /** The pointer that went down on a card went on, or came up, or was taken by the browser.  Gone further than a drag
     *  begins, or up, or taken: the box is not shown by this press.  Taken while it stands: it is a tap of the page's
     *  then -- the box keeps, the flag of the swallowed click goes. */
    Page.prototype.infoMoved = function (event) {
        var hold = this.infoHold;
        if (!hold || event.pointerId !== hold.id) return;
        if (event.type === 'pointercancel') {
            this.infoFresh = false;
            this.infoCancelPress();
            return;
        }
        if (event.type === 'pointerup' || Math.max(Math.abs(event.clientX - hold.x), Math.abs(event.clientY - hold.y)) >= hold.slop) {
            this.infoCancelPress();
        }
    };

    /** The finger stayed on the card the whole ``LONG_PRESS_MS``: the box of what it is shows, and the press that opened
     *  it is given up -- a card of the hand does not drag from a press that meant to read, and its click, coming with the
     *  finger's coming up, is the page's to swallow (``infoAway``).  Nothing where a game is over. */
    Page.prototype.infoHeld = function () {
        var hold = this.infoHold;
        this.infoCancelPress();
        if (!hold || !this.element.contains(hold.node) || !hold.node.skCard || this.drag) return;
        if (this.nodes.overlay && !this.nodes.overlay.hidden) return;
        this.pressEnd();                       // a card of the hand that was hearing a drag hears it no more
        this.infoOf = hold.node;
        this.infoFresh = true;
        this.showInfo();
    };

    /** Draw the box of what ``infoOf`` says: its name, the suit and the rank beside it, what the rules say it does.
     *  (No key of its own since 2026-12-31, the user's word: 卡牌介绍里不需要关闭按钮 -- a tap anywhere outside the
     *  box shuts it, and that is the one way.) */
    Page.prototype.showInfo = function () {
        var info = this.nodes.info, card = this.infoOf && this.infoOf.skCard;
        if (!card) { this.infoShut(); return; }
        info.replaceChildren();
        var head = el('div', 'sk-info-head');
        head.appendChild(el('span', 'sk-info-name', card.name));
        var point = pointOf(card);
        if (point) head.appendChild(el('span', 'sk-info-point', point));
        info.appendChild(head);
        if (card.text) info.appendChild(el('p', 'sk-info-text', card.text));
        info.hidden = false;
        this.placeInfo();
    };

    /** Put the box by the card it is about -- again at every model and wherever the table is laid out anew, by the node
     *  the card stands in NOW (the hand and the plates are built again while the game goes on): gone, another that says
     *  the same card is looked for; there is none, and the box goes. */
    Page.prototype.placeInfo = function () {
        var info = this.nodes.info;
        if (info.hidden || !this.infoOf) return;
        var at = this.infoAnchor();
        if (!at) { this.infoShut(); return; }
        this.infoOf = at;
        this.placeFloat(info, at);
    };

    /** The node the card the box is about stands in now: its own where it is still on the page, else the first node that
     *  says the same card. */
    Page.prototype.infoAnchor = function () {
        var held = this.infoOf;
        if (!held || !held.skCard) return null;
        if (this.element.contains(held)) return held;
        var found = this.element.querySelectorAll(CARDS_OF_INFO);
        for (var index = 0; index < found.length; index += 1) {
            if (found[index].skCard && found[index].skCard.id === held.skCard.id) return found[index];
        }
        return null;
    };

    /** The box of a card is not shown any more: a press of its own still being held down (a tap that dismisses it, on
     *  the very card) is given up too, or the box would stand again half a second later. */
    Page.prototype.infoShut = function () {
        this.infoOf = null;
        this.infoFresh = false;
        this.infoCancelPress();
        this.nodes.info.hidden = true;
    };

    /** A tap anywhere while the box of a card stands: it goes before the tap does what it was for.  A tap on the box
     *  itself is left to it; the click that ends the very press that opened it is swallowed (``infoFresh``: a card of the
     *  hand would be played by it); one on the card the box is about shuts it and does nothing else; one anywhere else
     *  shuts it and goes on to what it was for (a key of the page, the plate of another seat). */
    Page.prototype.infoAway = function (event) {
        var info = this.nodes.info, target = event.target;
        if (this.infoFresh) {
            this.infoFresh = false;
            event.stopPropagation();
            event.preventDefault();
            return;
        }
        if (info.hidden || info.contains(target)) return;
        if (this.infoOf && this.element.contains(this.infoOf) && target.closest && this.infoOf.contains(target)) {
            event.stopPropagation();
            event.preventDefault();
            this.infoShut();
            return;
        }
        this.infoShut();
    };

    /** Show the picker of the marks of the seat ``id`` by its plate -- four boxes the size of the label of its role, the first over the
     *  label itself --, or shut it where it is shown (a click on the same label again). */
    Page.prototype.roleMenu = function (id) {
        this.menuOf = this.menuOf === id ? null : id;
        if (this.menuOf) {
            if (this.peeked) { this.peeked = null; this.showPeek(); }      // one box by the table at a time
            if (this.settingsOf) this.settingsShut();
        }
        this.showRoleMenu();
    };

    Page.prototype.menuShut = function () {
        this.menuOf = null;
        this.showRoleMenu();
    };

    /** A tap anywhere while the picker of the marks is shown: the picker goes before the tap does what it was for.  A tap on the
     *  picker itself is left to it.  One by the label of the seat whose picker is shown -- outside the picker, which covers the label
     *  itself -- keeps it in mind, so that ``roleMenu``, which the same tap reaches next, shuts the picker instead of opening it anew. */
    Page.prototype.menuAway = function (event) {
        var menu = this.nodes.roleMenu, target = event.target;
        if (!this.menuOf || menu.contains(target)) return;
        var label = target && target.closest ? target.closest('[data-act="role"]') : null;
        if (!label || !this.element.contains(label) || label.closest('.sk-plate').dataset.id !== this.menuOf) this.menuOf = null;
        menu.hidden = true;
    };

    /** Draw the picker of the marks by the plate of the seat whose label was clicked (``menuOf``) -- again at every model and wherever the
     *  table is laid out anew --, for a seat that can be marked and a page that marks by hand (手动): FOUR BOXES, each the size of the label
     *  it is opened from, in a square of two by two -- the word that clears the mark (``marks.none``, the model's: ???), then the roles the
     *  model says a player may mark with, each in the colour of its role and the one the seat is marked with now filled --, read left to
     *  right and top to bottom (the user's word: 四个选项分别为??? 忠臣 反贼 内奸).  THE FIRST LIES OVER THE LABEL (the user's word: 让2x2的左上的
     *  选项，正覆盖身份标记框), and the square goes right and down from it; where its right column would stand past the edge of the centre
     *  -- the table and the console, not the log beside them -- or over ANOTHER seat's plate, it goes left instead (``is-left``: the square
     *  mirrored, the first box its top right one).  Nothing is shown over the end of a game, nor for a seat gone or come to be known. */
    Page.prototype.showRoleMenu = function () {
        var menu = this.nodes.roleMenu, model = this.client.model;
        var seat = this.menuOf && model ? seatOf(model, this.menuOf) : null;
        var marks = model && model.marks ? model.marks : null;
        var plate = seat ? this.plateOf(seat.id) : null;
        var badge = plate ? plate.querySelector('.sk-badge[data-act="role"]') : null;
        if (!seat || !seat.markable || !marks || marks.mode !== MANUAL || !badge || this.nodes.overlay.hidden === false) {
            this.menuOf = null;
            menu.hidden = true;
            return;
        }
        menu.replaceChildren();
        var current = seat.mark && seat.mark.how === MANUAL ? seat.mark.role : '';
        // the size of every box is the label's own, as it stands now -- the wider while it carries its caret: all four are that wide
        var at = badge.getBoundingClientRect();
        menu.style.fontSize = getComputedStyle(badge).fontSize;          // the label's own on this page (13 px on a broad card, 9 on a phone)
        menu.style.setProperty('--box-w', 'auto');                       // measured first: no box narrower than its word
        menu.style.setProperty('--box-h', at.height.toFixed(2) + 'px');
        [{role: '', name: marks.none || NO_MARK, colour: ''}].concat(marks.roles).forEach(function (option) {
            var cell = button('sk-role-cell' + (option.role === current ? ' is-on' : ''), option.role ? 'mark' : 'unmark', '');
            cell.dataset.seat = seat.id;
            if (option.role) cell.dataset.id = option.role;
            if (option.colour) cell.style.setProperty('--role', option.colour);     // set alone where there is a colour: the word that clears falls back
            cell.appendChild(el('span', 'sk-role-box', option.name));
            cell.setAttribute('role', 'option');
            cell.setAttribute('aria-selected', option.role === current ? 'true' : 'false');
            menu.appendChild(cell);
        });
        menu.hidden = false;
        // the size of every box: the label's own as it stands now, or the width of the widest word where that is more (a question mark
        // with its caret is narrower than a role's name)
        var widest = at.width;
        menu.querySelectorAll('.sk-role-box').forEach(function (node) { widest = Math.max(widest, node.getBoundingClientRect().width); });
        menu.style.setProperty('--box-w', Math.ceil(widest) + 'px');
        this.nodes.seats.querySelectorAll('.sk-badge[data-act="role"]').forEach(function (node) {
            node.setAttribute('aria-expanded', node.closest('.sk-plate').dataset.id === seat.id ? 'true' : 'false');
        });
        this.placeRoleMenu(menu, badge, plate);
    };

    /** Put the picker ``menu`` by the label ``badge`` of the plate ``plate``: its first box over the label (their top and left edges one,
     *  mirrored: their top and right edges -- the box is never narrower than the label), the square going right and down from it; where that is no room -- the
     *  square past the right edge of the centre, or its right column over ANOTHER seat's plate --, mirrored (``is-left``) and going left.  The rows of the
     *  seat's own card may stand under the right column (a broad card's name and vigour do: the user's order of the four boxes is kept, and the picker
     *  covers its own card and shuts by any press elsewhere -- never another seat's).  The picker finds no pointer while the place is measured, that the
     *  probe under its right column sees the plate that stands there and not the picker itself. */
    Page.prototype.placeRoleMenu = function (menu, badge, plate) {
        var body = this.nodes.body.getBoundingClientRect(), room = this.nodes.centre.getBoundingClientRect();
        var at = badge.getBoundingClientRect();
        var measure = function (mirrored) {
            menu.classList.toggle('is-left', mirrored);
            var box = menu.querySelector('.sk-role-box').getBoundingClientRect(), whole = menu.getBoundingClientRect();
            var left = (mirrored ? at.right - box.right : at.left - box.left) + whole.left - body.left;
            return {left: left, top: at.top - box.top + whole.top - body.top, right: left + whole.width, width: whole.width, height: whole.height};
        };
        var placed = measure(false), mirrored = placed.right > room.right - body.left - 2;      // past the right edge of the centre
        if (!mirrored) {
            menu.style.pointerEvents = 'none';
            // the middle of the upper box of the right column, in the coordinates of the window (``placed`` are the body's)
            var under = document.elementFromPoint(placed.right + body.left - placed.width * 0.25, placed.top + body.top + placed.height * 0.25);
            menu.style.pointerEvents = '';
            mirrored = !!(under && !plate.contains(under) && under.closest && under.closest('.sk-plate'));
        }
        if (mirrored) placed = measure(true);
        menu.style.left = Math.round(placed.left) + 'px';
        menu.style.top = Math.round(placed.top) + 'px';
    };

    /** Show the settings of the game under the key of the line above the table, or shut them where they are shown (a click on the same
     *  key again). */
    Page.prototype.settingsMenu = function () {
        this.settingsOf = !this.settingsOf;
        if (this.settingsOf) {
            if (this.peeked) { this.peeked = null; this.showPeek(); }      // one box by the table at a time
            if (this.menuOf) this.menuShut();
        }
        this.showSettings();
    };

    Page.prototype.settingsShut = function () {
        this.settingsOf = false;
        this.showSettings();
    };

    /** A tap anywhere while the settings of the game are shown shuts them before the tap does what it was for.  A tap on the box itself is
     *  left to it, and one on its key to ``settingsMenu``, which the same tap reaches next. */
    Page.prototype.settingsAway = function (event) {
        var box = this.nodes.settingsBox, key = this.nodes.settings, target = event.target;
        if (!this.settingsOf || box.contains(target) || key.contains(target)) return;
        this.settingsOf = false;
        box.hidden = true;
    };

    /** The key of the settings and the box under it, from the model (the user's word of 2026-12-29: 手动/自动标记身份的按钮，可以放在游戏内的
     *  设置里切换，而不是在主界面切换): the key is shown where the game has something to set -- its ``marks``: an identity game -- and is
     *  not over; the box says what the setting is called (``marks.title``) and has a key a way (``marks.ways``: 自动, 手动), the one the
     *  game marks by now on.  Drawn again at every model and wherever the page is laid out anew. */
    Page.prototype.showSettings = function () {
        var box = this.nodes.settingsBox, key = this.nodes.settings, model = this.client.model;
        var marks = model && model.marks ? model.marks : null;
        var shown = !!(marks && this.nodes.overlay.hidden !== false);
        key.hidden = !shown;
        if (!shown || !this.settingsOf) {
            this.settingsOf = shown && this.settingsOf;
            box.hidden = true;
            key.setAttribute('aria-expanded', 'false');
            return;
        }
        box.replaceChildren();
        box.appendChild(el('div', 'sk-settings-head', marks.title));
        var list = el('div', 'sk-settings-list');
        (marks.ways || []).forEach(function (way) {
            var on = way.id === marks.mode;
            var option = button('sk-choice sk-settings-option' + (on ? ' is-on' : ''), 'marks', way.name);
            option.dataset.id = way.id;
            option.title = way.note || '';
            option.setAttribute('aria-pressed', on ? 'true' : 'false');
            list.appendChild(option);
        });
        box.appendChild(list);
        box.hidden = false;
        key.setAttribute('aria-expanded', 'true');
        // under the key, centred on it, and inside the page -- the box of a key on the line above the table may stand over the head
        // of the log beside it: ``placeFloat`` keeps a box of the TABLE inside the centre, which drew this one far left of its key
        var body = this.nodes.body.getBoundingClientRect(), at = key.getBoundingClientRect(), edge = 4;
        box.style.left = Math.round(Math.max(edge, Math.min(at.left + at.width / 2 - box.offsetWidth / 2 - body.left,
                                                           body.width - box.offsetWidth - edge))) + 'px';
        box.style.top = Math.round(at.bottom - body.top + edge) + 'px';
    };

    /** What ``peeked`` names in the ``model``: the ``seat`` whose skills are shown, or the ``field`` environment (the pack
     *  万象天境) that stands over the whole table in the slot its tile is; nothing where the seat is gone or the slot is empty. */
    Page.prototype.peekTarget = function (id, model) {
        if (id.indexOf(FIELD_PEEK) === 0) {
            var slot = id.slice(FIELD_PEEK.length);
            var tile = fieldOf(model).filter(function (item) { return item.id === slot && item.on; })[0];
            return tile ? {field: tile} : null;
        }
        var seat = seatOf(model, id);
        return seat ? {seat: seat} : null;
    };

    /** Where the box stands: under the plate of the seat whose skills are shown (or under the line above the table, centred
     *  on the tile of an environment over the whole table), centred on it; over the plate where there is no room under it
     *  (my own card, at the foot of the page).  Where it fits neither way -- the page is low and the skills are long --,
     *  it takes the side that has the more room: under a plate along the top it lies against the foot of the page, over
     *  the console; over my own card it lies against the head of the body, over the table, and my hand stays seen.  Never
     *  past the edge of the centre -- the table and the console, not the log beside them --, and never taller than it:
     *  what does not fit scrolls in the box. */
    Page.prototype.placePeek = function () {
        var peek = this.nodes.peek;
        if (peek.hidden || !this.peeked) return;
        var plate = this.peekAnchor(this.peeked);
        if (!plate) {
            peek.hidden = true;
            return;
        }
        this.placeFloat(peek, plate);
    };

    /** Put the box ``node`` (the skills of a seat) under the node ``plate`` -- under the plate of the seat, centred on it; over the plate
     *  where there is no room under it (my own card, at the foot of the page).  Where it fits neither way -- the page is low and the box
     *  is long --, it takes the side that has the more room.  Never past the edge of the centre -- the table and the console, not the log
     *  beside them --, and never taller than it: what does not fit scrolls in the box. */
    Page.prototype.placeFloat = function (node, plate) {
        // measured from the body (the box is positioned in it) and kept inside the centre -- the table and the console --,
        // so that it never lies over the log beside them on a desk
        var body = this.nodes.body.getBoundingClientRect(), room = this.nodes.centre.getBoundingClientRect();
        var at = plate.getBoundingClientRect(), edge = 4;
        node.style.maxHeight = Math.floor(room.height - 2 * edge) + 'px';   // before it is measured: the box may be the shorter for it
        var width = node.offsetWidth, height = node.offsetHeight;
        var left = at.left + at.width / 2 - width / 2 - body.left;
        left = Math.max(room.left - body.left + edge, Math.min(left, room.right - body.left - width - edge));
        // a tile of the line above the table is over the body: the box stands right under the line there
        var top = Math.max(edge, at.bottom - body.top + edge);
        if (top + height > room.bottom - body.top - edge) {
            var under = room.bottom - body.top - edge - top, over = at.top - body.top - edge;   // the room under the plate, and over it
            top = over >= height ? at.top - body.top - edge - height
                : under >= over ? room.bottom - body.top - edge - height : room.top - body.top + edge;
        }
        node.style.left = Math.round(left) + 'px';
        node.style.top = Math.round(top) + 'px';
    };

    /** 开始对局: what the widgets of the set-up say, as the desktop's ``SetupPanel.setup()`` gives it. */
    Page.prototype.start = function () {
        var client = this.client, mode = client.mode();
        var seed = this.nodes.seed.value.trim();
        client.start({mode: mode.id, difficulty: client.difficulty().id, hero: client.chosen.hero,
                      identity: mode.identities ? client.chosen.identity : '',
                      pool: client.poolWritten(),             // the pool as a set-up writes it: with the packs that are on
                      seed: /^\d+$/.test(seed) ? Number(seed) : null});
    };

    Page.prototype.draw = function () {
        var client = this.client;
        this.element.classList.toggle('is-playing', client.screen === 'game' || client.screen === 'draft');
        if (client.screen !== 'game' && this.drag) this.dragEnd(true);      // no table: the card dragged to it is let go nowhere
        // back at the set-up, the skills of a seat are not shown any more, nor the picker of its marks, nor the settings of the game
        if (client.screen !== 'game' && this.peeked) this.peekShut();
        if (client.screen !== 'game' && !this.nodes.info.hidden) this.infoShut();
        if (client.screen !== 'game' && this.menuOf) this.menuShut();
        if (client.screen !== 'game' && this.settingsOf) this.settingsShut();
        // the codex stands in place of the set-up (nowhere else: a game begun goes before it)
        if (client.screen !== 'setup' && client.codexOn) client.codexOn = false;
        this.nodes.setup.hidden = client.screen !== 'setup' || client.codexOn;
        this.nodes.codex.hidden = !client.codexOn;
        this.nodes.draft.hidden = client.screen !== 'draft';
        this.nodes.game.hidden = client.screen !== 'game';
        // the end of a game stands over the table only: back at the set-up (返回开局 after the end) it goes with
        // the table, or it would stay over the set-up and take what is pressed there
        this.nodes.overlay.hidden = client.screen !== 'game';
        if (client.codexOn) this.drawCodex();
        else if (client.screen === 'setup') this.drawSetup();
        else if (client.screen === 'draft') this.drawDraft();
        else if (client.model) this.drawGame();
    };

    // the set-up

    Page.prototype.drawSetup = function () {
        var reading = readForm(this.client), nodes = this.nodes;
        if (reading) this.drawArt(reading.art);
        var key = reading ? JSON.stringify([reading.title, reading.modes, reading.camps, reading.difficulties, reading.pools,
                                            reading.packsShown, reading.packs.map(function (item) { return item[1]; }),
                                            reading.heroes, reading.roles, reading.codex]) : '';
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
        nodes.setupCamps.textContent = reading.camps;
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
        // the pool of heroes chosen, and what the mouse says of each of them
        reading.pools.forEach(function (item, index) {
            this.setOn(nodes.setupPools[index], item[2]);
            nodes.setupPools[index].title = reading.poolNotes[index];
        }, this);
        // the packs of the wild kingdom, and what the mouse says of each; the row is on the page while it is the pool
        // they belong to that is drawn from
        if (nodes.setupPacksRow) {
            nodes.setupPacksRow.hidden = !reading.packsShown;
            reading.packs.forEach(function (item, index) {
                this.setOn(nodes.setupPacks[index], item[2]);
                nodes.setupPacks[index].title = reading.packNotes[index];
                nodes.setupPacks[index].hidden = reading.packShown && !reading.packShown[index];     // a pack of heroes beside another pool
            }, this);
        }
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
        // (the theme's name stood under it as a subtitle until 2026-12-29: the user's word of that day, 标准：三国杀
        // 这几个字删掉 -- the set-up names the game and nothing more.)
        var row = function (label, kind) {
            var line = el('div', 'sk-row' + (kind ? ' sk-row--' + kind : ''));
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
        choices(row('模式', 'mode'), reading.modes, 'mode', nodes.setupModes);
        // what the mode chosen says of itself, TWO lines under the row (2026-12-30, the user's word: 介绍改成两行 --
        // who sits on which camp first, then what the mode is; the 2026-12-29 word had it in the row of the modes,
        // taken back the same evening: 恢复到固定下一行)
        nodes.setupCamps = el('p', 'sk-hint sk-setup-camps');
        panel.appendChild(nodes.setupCamps);
        nodes.setupNote = el('p', 'sk-hint sk-setup-note');
        panel.appendChild(nodes.setupNote);
        var difficultyRow = row('难度', 'difficulty');
        nodes.setupDifficulties = [];
        choices(difficultyRow, reading.difficulties, 'difficulty', nodes.setupDifficulties);
        // the row of the heroes says which heroes are drawn from, as on the desktop page: a key for each pool the form
        // names, before the list, for the list is the pool's (2026-12-11, what the user asked for: 宝可梦 or 三国 --
        // until then three keys stood on the row of the difficulties after the word 武将池, where they were not seen).
        // A form that names none has no keys, and offers every hero
        var heroes = row('角色', 'hero');
        nodes.setupPools = [];
        if (reading.pools.length) choices(heroes, reading.pools, 'pool', nodes.setupPools);
        nodes.setupHeroes = el('select', 'sk-select');
        nodes.setupHeroes.dataset.field = 'hero';
        reading.heroes.forEach(function (item) {
            var option = el('option', '', item[1]);
            option.value = item[0];
            nodes.setupHeroes.appendChild(option);
        });
        heroes.appendChild(nodes.setupHeroes);
        // (the key of the pick of heroes 选将 stood here at the right of the list until 2026-12-29: the user's word of
        // that day, 取消选将按钮，其效果由"随机武将"条目继承 -- a drawn hero asks the pick of the candidates.)
        // the packs of the wild kingdom (2026-12-15, the draft's section 6): a row of keys under the row of the heroes,
        // as on the desktop page -- a checkable key for each pack, on where the pack is in the pool.  The row is on the
        // page while it is the pool they belong to that is drawn from (drawSetup).  A form that names no pack has none.
        nodes.setupPacks = [];
        if (reading.packs.length) {
            var packs = row('扩展包', 'packs');
            choices(packs, reading.packs, 'pack', nodes.setupPacks);
            nodes.setupPacksRow = packs.parentElement;
            nodes.setupPacksRow.hidden = !reading.packsShown;
        }
        nodes.setupHero = el('div', 'sk-hint sk-setup-hero');
        panel.appendChild(nodes.setupHero);
        var roles = row('身份', 'identity');
        nodes.setupRoles = el('select', 'sk-select');
        nodes.setupRoles.dataset.field = 'identity';
        reading.roles.forEach(function (item) {
            var option = el('option', '', item[1]);
            option.value = item[0];
            nodes.setupRoles.appendChild(option);
        });
        roles.appendChild(nodes.setupRoles);
        // (the marks of identity had two keys here from the morning of 2026-12-29 -- 自动, 手动 at the right of this list --; the way
        // is chosen among the settings of the game since the user's second word of that day: ``Page.showSettings``)
        var seed = row('种子', 'seed');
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
        // the codex (图鉴, 2026-12-17): a key beside 开始对局, in the look of 返回大厅; none where the page has no codex
        if (reading.codex) actions.appendChild(button('', 'codex', reading.codex));
        var start = button('sk-primary', 'start', reading.start);
        actions.appendChild(start);
        panel.appendChild(actions);
        nodes.setupStats = el('p', 'sk-hint');
        panel.appendChild(nodes.setupStats);
        if (this.client.seed) nodes.seed.value = this.client.seed;
    };

    // the codex (图鉴, 2026-12-17): the reference the set-up's key opens -- ui/codex.py is the desktop page's

    Page.prototype.buildCodex = function () {
        var nodes = this.nodes;
        nodes.codexPanel = el('div', 'sk-codex-panel');
        nodes.codex.appendChild(nodes.codexPanel);
        var panel = nodes.codexPanel, head = el('div', 'sk-codex-head');
        panel.appendChild(head);
        nodes.codexTitle = el('span', 'sk-title sk-codex-title');
        head.appendChild(nodes.codexTitle);
        nodes.codexTabs = el('div', 'sk-codex-tabs');
        nodes.codexTabs.setAttribute('role', 'group');
        nodes.codexTabs.setAttribute('aria-label', '图鉴');
        head.appendChild(nodes.codexTabs);
        head.appendChild(el('span', 'sk-actions-space'));
        nodes.codexBack = button('', 'codex-close', '');
        head.appendChild(nodes.codexBack);
        nodes.codexBody = el('div', 'sk-codex-body');
        panel.appendChild(nodes.codexBody);
        // the column of the groups of the tab and the entries of the group
        nodes.codexNav = el('div', 'sk-codex-nav');
        nodes.codexBody.appendChild(nodes.codexNav);
        nodes.codexGroups = el('div', 'sk-codex-groups');
        nodes.codexNav.appendChild(nodes.codexGroups);
        nodes.codexNote = el('p', 'sk-hint sk-codex-note');
        nodes.codexNav.appendChild(nodes.codexNote);
        nodes.codexEntries = el('div', 'sk-codex-entries');
        nodes.codexNav.appendChild(nodes.codexEntries);
        // the entry: on a phone a way back to the list over its head; its portrait or its card, its name and its facts; its lines
        nodes.codexDetail = el('article', 'sk-codex-detail');
        nodes.codexBody.appendChild(nodes.codexDetail);
        nodes.codexToList = button('', 'codex-list', '');
        nodes.codexDetail.appendChild(nodes.codexToList);
        nodes.codexEntry = el('div', 'sk-codex-shown');
        nodes.codexDetail.appendChild(nodes.codexEntry);
        nodes.codexHead = el('div', 'sk-codex-head-entry');
        nodes.codexEntry.appendChild(nodes.codexHead);
        nodes.codexLines = el('div', 'sk-codex-lines');
        nodes.codexEntry.appendChild(nodes.codexLines);
    };

    /** One line of an entry (``ui/codex.py``, ``paragraphs``): its name -- a skill, a phase, a mode, a lead word --, what
     *  stands beside it, and its text under it, or on the same line where the line is inline.  The name of a line that goes to
     *  another entry is a key of its own (``codexGo``). */
    function codexLine(line) {
        var node = el('p', 'sk-codex-line'), name = line[0], word = '【' + name + '】';
        if (name) {
            if (line[3]) {
                var way = button('sk-codex-link', 'codex-go', word);
                way.dataset.tab = line[3].tab;
                way.dataset.group = line[3].group;
                way.dataset.entry = line[3].entry;
                node.appendChild(way);
            } else {
                node.appendChild(el('b', 'sk-codex-word', word));
            }
            if (line[1]) node.appendChild(el('span', 'sk-codex-tag', line[1]));
            if (line[2] && !line[4]) node.appendChild(el('br'));
        }
        if (line[2]) node.appendChild(document.createTextNode(line[2]));
        return node;
    }

    Page.prototype.drawCodex = function () {
        var page = this, client = this.client, nodes = this.nodes, reading = readCodex(client);
        if (!reading) {                                  // no codex after all: the set-up stands as before
            client.codexOn = false;
            nodes.codex.hidden = true;
            nodes.setup.hidden = client.screen !== 'setup';
            if (client.screen === 'setup') this.drawSetup();
            return;
        }
        this.drawArt((client.form && client.form.art) || {});
        if (!nodes.codexPanel) this.buildCodex();
        nodes.codexTitle.textContent = reading.title;
        nodes.codexBack.textContent = reading.back;
        nodes.codexToList.textContent = reading.toList;
        nodes.codexBody.classList.toggle('is-entry', client.atEntry);
        // a key for each of ``[id, name, on]`` (``[id, name, on, colour]``, the colour along its left where ``coloured``)
        var keys = function (className, act, coloured) {
            return function (holder, items) {
                items.forEach(function (item) {
                    var node = button(className, act, item[1]);
                    node.dataset.id = item[0];
                    if (coloured && item[3]) node.style.setProperty('--kingdom', item[3]);
                    page.setOn(node, item[2]);
                    holder.appendChild(node);
                });
            };
        };
        this.region('codexTabs', reading.tabs, nodes.codexTabs, keys('sk-codex-tab', 'codex-tab', false));
        // the groups of the tab on their keys -- none where the tab has one group (玩法) --, each with what it is about as
        // its tool tip; what the group shown is about stands under the keys
        // one group has no keys (玩法); none drawn at all, not only hidden: a key that is not on the page is not found by
        // what looks for the keys of the groups
        this.region('codexGroups', [reading.groups, reading.oneGroup], nodes.codexGroups, function (holder, value) {
            holder.replaceChildren();
            holder.hidden = value[1];
            if (!value[1]) {
                keys('sk-choice sk-codex-group', 'codex-group', false)(holder, value[0]);
                value[0].forEach(function (item, index) { holder.children[index].title = item[3]; });
            }
        });
        nodes.codexNote.textContent = reading.note;
        nodes.codexNote.hidden = !reading.note;
        this.region('codexEntries', reading.entries, nodes.codexEntries, keys('sk-choice sk-codex-entry', 'codex-entry', true));
        // the head of the entry: its portrait (the theme's picture, or the sprite of the host's) or its card, then its name
        // and its facts
        this.region('codexHead', [reading.head, reading.name, reading.facts, reading.art, reading.sprite, reading.colour, reading.card],
                    nodes.codexHead, function (holder, value) {
            holder.replaceChildren();
            if (value[0] === 'hero') {
                var portrait = el('span', 'sk-codex-portrait');
                portrait.style.setProperty('--kingdom', value[5] || '#9a9a9a');
                if (value[3]) {
                    portrait.classList.add('has-art');
                    portrait.style.setProperty('--sk-portrait', cssUrl(client.art, value[3]));
                }
                if (value[4]) {
                    // the sprite of the host: where it is not there after all, the ground stays
                    var sprite = document.createElement('img');
                    sprite.className = 'sk-sprite';
                    sprite.alt = '';
                    sprite.draggable = false;
                    sprite.src = value[4];
                    sprite.addEventListener('error', function () { sprite.remove(); });
                    portrait.appendChild(sprite);
                }
                holder.appendChild(portrait);
            } else if (value[0] === 'card' && value[6]) {
                holder.appendChild(cardNode(value[6], 'hand', {}, client));
            }
            var words = el('div', 'sk-codex-words');
            words.appendChild(el('div', 'sk-codex-name', value[1]));
            holder.appendChild(words);
            if (value[2].length) {
                var facts = el('p', 'sk-hint sk-codex-facts');
                value[2].forEach(function (fact, index) {
                    if (index) facts.appendChild(document.createTextNode(GAP));
                    var word = el('span', '', fact[0]);
                    if (fact[1]) word.style.setProperty('--fact', fact[1]);
                    facts.appendChild(word);
                });
                words.appendChild(facts);
            }
        });
        this.region('codexLines', reading.lines, nodes.codexLines, function (holder, lines) {
            lines.forEach(function (line) { holder.appendChild(codexLine(line)); });
        });
        // another entry: its text starts at its head, not where the one before was scrolled to
        if (this.codexShown !== reading.entry) nodes.codexDetail.scrollTop = 0;
        this.codexShown = reading.entry;
    };

    // the pick of heroes (选将, ``engine/draft.py``)

    /** The screen of the draft (``ui/draft.py``): what the request says, the picks already made -- each with the
     * seat as a line of the log names it --, the candidates as the heroes they are, and the keys.  A candidate is
     * clicked (again, and it comes up); 确定 sends it; 离开 drops the game that has not begun. */
    Page.prototype.drawDraft = function () {
        var client = this.client, model = client.model, draft = model && model.draft;
        if (!draft) return;
        this.drawArt(model.art);
        var key = JSON.stringify([draft.title, draft.message, draft.taken,
                                  draft.candidates.map(function (hero) { return hero.id; }),
                                  draft.unavailable.map(function (hero) { return hero.id; }),
                                  client.pickedHero, model.request ? model.request.id : null]);
        if (this.drawn.draft === key) return;
        this.drawn.draft = key;
        var page = this, root = this.nodes.draft;
        root.replaceChildren();
        var panel = el('div', 'sk-draft-panel');
        root.appendChild(panel);
        var head = el('header', 'sk-draft-head');
        head.appendChild(el('h2', 'sk-draft-title', draft.title));
        if (draft.message) head.appendChild(el('p', 'sk-draft-message', draft.message));
        panel.appendChild(head);
        if (draft.taken.length) {
            var taken = el('div', 'sk-draft-taken');
            draft.taken.forEach(function (entry) {
                taken.appendChild(el('span', 'sk-draft-chip', entry.word + '\u3000【' + entry.hero.name + '】'));
            });
            panel.appendChild(taken);
        }
        var grid = el('div', 'sk-draft-cards');
        draft.candidates.forEach(function (hero) {
            grid.appendChild(page.candidateNode(hero, false, hero.id === client.pickedHero));
        });
        draft.unavailable.forEach(function (hero) {
            grid.appendChild(page.candidateNode(hero, true, false));
        });
        panel.appendChild(grid);
        var foot = el('div', 'sk-draft-foot');
        foot.appendChild(button('', 'back', '离开'));
        foot.appendChild(el('span', 'sk-draft-room', ''));
        var confirm = button('sk-primary', 'confirm-pick', '确定');
        confirm.disabled = !client.pickedHero;
        foot.appendChild(confirm);
        panel.appendChild(foot);
    };

    /** One candidate of the draft, drawn as a seat's card is drawn: the portrait of its hero, its kingdom as a
     * badge over the portrait, its name, its vigour, and the names of its skills (what each does is the tool tip).
     * A candidate another seat's pick has taken is dim and says so; it is not clickable. */
    Page.prototype.candidateNode = function (hero, dim, picked) {
        var base = this.client.art;
        var node = el('button', 'sk-candidate' + (dim ? ' is-dim' : '') + (picked ? ' is-picked' : ''));
        node.type = 'button';
        node.style.setProperty('--kingdom', hero.colour);
        if (!dim) {
            node.dataset.act = 'candidate';
            node.dataset.id = hero.id;
        } else {
            node.disabled = true;
        }
        var art = hero.art, sprite = art ? null : spriteOf(hero, this.client);
        var portrait = el('span', 'sk-candidate-portrait' + (art ? ' has-art' : ''));
        if (art) portrait.style.setProperty('--sk-portrait', cssUrl(base, art));
        else if (sprite) {
            var img = document.createElement('img');
            img.className = 'sk-candidate-sprite';
            img.alt = '';
            img.draggable = false;
            img.src = sprite;
            img.addEventListener('error', function () { img.remove(); });
            portrait.appendChild(img);
        }
        portrait.appendChild(el('span', 'sk-candidate-badge', hero.kingdom_name));
        node.appendChild(portrait);
        node.appendChild(el('span', 'sk-candidate-name', hero.name));
        node.appendChild(el('span', 'sk-candidate-vigour',
                           hero.hp + ' 点体力' + (hero.half_heart ? '+½' : '')));
        var skills = el('span', 'sk-candidate-skills');
        hero.skills.slice(0, 2).forEach(function (skill) {
            skills.appendChild(el('span', 'sk-candidate-skill', skill.name));
        });
        if (hero.skills.length > 2) {
            skills.appendChild(el('span', 'sk-candidate-skill is-more', '等' + hero.skills.length + '个技能'));
        }
        node.appendChild(skills);
        node.title = hero.kingdom_name + '\u3000' + hero.name + '\u3000' + hero.hp + ' 点体力'
            + (hero.half_heart ? '+½' : '') + '\n'
            + hero.skills.map(function (skill) {
                return '【' + skill.name + '】' + (skill.lord ? '（主公技）' : '') + skill.text;
            }).join('\n');
        if (dim) node.appendChild(el('span', 'sk-candidate-taken', '已被选'));
        return node;
    };

    // the table

    Page.prototype.drawGame = function () {
        var reading = read(this.client), nodes = this.nodes, client = this.client;
        if (this.drawnSimple !== client.simple) {
            // 简易 turned or off: what the page holds is drawn again whole, for every card of it shows other things
            // now (``region`` keeps what it drew while the reading is the same -- and it is: the mode is not of the
            // model but of the page).  The cards of the stage keep their nodes by their own rule (``skSimple`` below)
            this.drawnSimple = client.simple;
            this.drawn = {};
        }
        this.drawArt(reading.art);
        this.inDraw = true;
        var handsBefore = this.rememberHands(reading);     // what the page showed last (``drawGhosts``, the draw phase)
        var flights = this.flights(reading),                   // first: where the cards that come onto the stage stood
            turnMs = this.ms(300);                           // a card that was turned over turns for this long
        // the line above the table
        nodes.title.hidden = !!client.embedded;
        nodes.mode.textContent = reading.top.mode;
        nodes.turnWord.textContent = reading.top.turn;
        nodes.turnPhase.textContent = reading.top.turnPhase ? GAP + reading.top.turnPhase : '';
        nodes.who.textContent = reading.top.who;
        // the phases of a turn as chips: which is golden is what the reading says of the one the game is in
        this.region('phases', reading.top.phases, nodes.phases, function (holder, phases) {
            phases.forEach(function (phase) {
                var chip = el('span', 'sk-phase' + (phase.state === 'on' ? ' is-on' : phase.state === 'done' ? ' is-done' : ''), phase.short);
                chip.title = phase.name;
                holder.appendChild(chip);
            });
        });
        // the zone over the whole table: its tiles, as many as the model has (none while the pack is off, and then the zone
        // itself is not on the page); the tiles are drawn whole, the style sheet says how large (a phone writes the count of
        // the turns without its word: ``.sk-field-unit``)
        this.region('field', reading.top.field, nodes.field, function (holder, field) {
            field.forEach(function (tile) {
                var node = el('span', 'sk-field-tile ' + (tile.on ? 'is-on' : 'is-empty'));
                node.dataset.id = tile.id;
                node.title = tile.tip;
                if (tile.on) {
                    node.dataset.act = 'field';              // a tap shows what it does and who set it (``Page.peek``)
                    node.appendChild(el('span', 'sk-field-name', tile.name));
                    var turns = el('span', 'sk-field-turns');
                    turns.appendChild(el('span', 'sk-field-count', String(tile.turns)));
                    turns.appendChild(el('span', 'sk-field-unit', '回合'));
                    node.appendChild(turns);
                } else {
                    node.appendChild(el('span', 'sk-field-name', tile.words));
                }
                holder.appendChild(node);
            });
        });
        nodes.field.hidden = !reading.top.field.length;
        this.fitLog();
        nodes.auto.disabled = !reading.top.auto;
        nodes.auto.classList.toggle('is-on', reading.top.autoOn);
        nodes.auto.setAttribute('aria-pressed', reading.top.autoOn ? 'true' : 'false');
        nodes.speed.textContent = reading.top.speed + '×';
        nodes.speed.title = reading.top.tips.speed;
        nodes.simple.classList.toggle('is-on', reading.top.simple);
        nodes.simple.setAttribute('aria-pressed', reading.top.simple ? 'true' : 'false');
        nodes.simple.title = reading.top.tips.simple;
        nodes.resign.disabled = !reading.top.resign;
        nodes.resign.textContent = reading.top.resignText;
        nodes.resign.classList.toggle('is-armed', client.armed === 'resign');
        nodes.leave.textContent = reading.top.leaveText;
        nodes.leave.classList.toggle('is-armed', client.armed === 'leave');
        // the rest: a part is drawn again when what it shows changed
        var drawn = this.region('seats', reading.seats, nodes.seats, function (holder, seats) {
            var base = client.art;
            seats.forEach(function (seat) { holder.appendChild(plateNode(seat, base)); });
        });
        drawn = this.region('mine', reading.me, nodes.mine, function (holder, me) { holder.appendChild(plateNode(me, client.art)); }) || drawn;
        this.layoutTable();
        if (drawn && this.lit.length) relight(this);     // what a way has lit goes on lit on the plates built anew (``strike``)
        this.showLost();
        if (drawn) {
            // the plates are new on the page: which chips of their line of marks fit is the browser's to say, and a name
            // that would be cut short has less of a font
            this.fitMarks();
            this.fitNames();
        }
        var stage = reading.stage, stageSize = this.stageSize(), stageKey = JSON.stringify([stage, stageSize]);
        if (this.drawn.stage !== stageKey) {               // the stage keeps its three parts: they are drawn into
            this.drawn.stage = stageKey;
            nodes.stage.classList.toggle('is-damage', !!stage.damage);
            // a settlement that is done (2026-12-20, the user's word: 结算完成的牌淡出为半透明): after the engine's word that an
            // action is over, after the discard and through the draw (``SETTLED``), and whenever the person's own play phase is
            // waited for -- nothing is being resolved then.  The cards go half-seen by a transition of the style sheet, as long
            // as anything moves on the page (``--sk-settle-ms``); where nothing moves they change at once
            var playing = !!(client.model && client.model.request && client.model.request.kind === PLAY);
            nodes.stage.style.setProperty('--sk-settle-ms', (this.moves() ? this.ms(450) : 0) + 'ms');
            nodes.stage.classList.toggle('is-settled', SETTLED.indexOf(stage.kind) >= 0 || playing);
            nodes.stageText.textContent = stage.words[0];
            // the cards of the stage are what the reading says, all of it and nothing else (2026-12-19, the user's word: the
            // stage showed too many cards -- every model's cards stood beside the ones before, never taken off); a card that
            // stood on the stage already KEEPS ITS NODE (2026-12-20): whether it is half-seen is then a change that is seen (the
            // transition), not a node that comes as it is
            var kept = Array.prototype.slice.call(nodes.stageCards.children), used = [];
            stage.cards.forEach(function (item) {
                var card = findCard(client, item.id);
                if (!card) return;
                var node = kept.filter(function (old) {
                    return used.indexOf(old) < 0 && old.skCard && old.skCard.id === item.id && old.skSize === stageSize
                        && old.skSimple === !!client.simple;      // not where 简易 turned: the card shows other things now
                })[0];
                if (!node) {
                    node = cardNode(card, stageSize, null, client);
                    // a card that was turned over (a judgement) and came just now turns into place (ui/fx.py, ``turn``)
                    if (TURNED.indexOf(stage.kind) >= 0 && flights.some(function (flight) { return flight.id === item.id; })) {
                        node.classList.add('is-turned');
                        node.style.animationDuration = turnMs + 'ms';
                        node.addEventListener('animationend', function () { node.classList.remove('is-turned'); });
                    }
                }
                used.push(node);
            });
            kept.forEach(function (old) { if (used.indexOf(old) < 0) old.remove(); });
            // in the order of the reading.  A node that is kept and stands in its place already is NOT put in again: a node
            // put into the page anew is one inserted, and on an inserted node a change of style is no transition -- the
            // card snapped to half-seen for as long as every kept node was appended again (seen by the probe of that day)
            used.forEach(function (node, index) {
                if (nodes.stageCards.children[index] !== node) nodes.stageCards.insertBefore(node, nodes.stageCards.children[index] || null);
            });
            nodes.stageTargets.textContent = stage.targets;
            nodes.stageTargets.hidden = !stage.targets;
        }
        this.flyCards(flights);
        this.drawTrail(stage, flights);
        if (stage.kind === 'draw') this.drawGhosts(reading, handsBefore);
        this.region('piles', reading.piles, nodes.piles, function (holder, piles) {
            holder.title = piles.tip;
            var deck = el('div', 'sk-pile');
            deck.appendChild(el('div', client.model.art && client.model.art.card_back ? 'sk-deck has-back' : 'sk-deck'));
            deck.appendChild(el('span', 'sk-pile-count', piles.words[0]));
            holder.appendChild(deck);
            var discard = el('div', 'sk-pile');
            var card = client.model.table.discard_top;
            discard.appendChild(card ? cardNode(card, 'mini', null, client) : cardNode(null, 'mini'));
            discard.appendChild(el('span', 'sk-pile-count', piles.words[1]));
            holder.appendChild(discard);
        });
        var last = reading.hand.length - 1;
        var row = client.model.hand.concat(loansOf(client.model));     // the hand, and the cards of mine on loan in its row
        this.region('hand', reading.hand, nodes.hand, function (holder, hand) {
            hand.forEach(function (shown, index) {
                var card = row.find(function (item) { return item.id === shown.id; });
                if (card) holder.appendChild(cardNode(card, 'hand', Object.assign({}, shown, {strip: index < last && !card.from}), client));
            });
            holder.dataset.count = hand.length;
            holder.dataset.kept = hand.filter(function (shown) { return shown.from; }).length;    // those that stand whole at the right end
        });
        this.layoutHand();
        this.region('skills', reading.skills, nodes.skills, function (holder, skills) {
            // a skill has its height by how many there are (ui/skills.py): four have 28 px each; more -- gained from other
            // heroes -- share the height of the region, down to 18 px each
            var height = skills.length > 4 ? Math.max(SKILL_LEAST, Math.floor((SKILL_HEIGHT - SKILL_GAP * (skills.length - 1)) / skills.length))
                : SKILL_ENTRY;
            holder.style.setProperty('--sk-skill-height', height + 'px');
            skills.forEach(function (skill) { holder.appendChild(skillNode(skill)); });
        });
        // the tray is drawn from what the plan holds, cards whole: ``read`` tells it as the page shows it (for the tests)
        var tray = reading.tray ? plan(client.model, client.choice).tray : null;
        this.drawTrayRegion(tray, client);
        nodes.tray.hidden = !tray;
        if (tray) this.fitTray(tray, client);
        this.placeTray();
        var bar = reading.bar;
        if (this.drawn.bar !== undefined && this.drawn.barPhone !== this.flows()) {
            this.drawn.bar = undefined;                 // the page came onto a phone or left it: a 段's line is drawn anew (``folded``)
        }
        var barKey = JSON.stringify(bar);
        if (this.drawn.bar !== barKey) {
            this.drawn.bar = barKey;
            this.drawn.barPhone = this.flows();
            // the hint says what to do next and the line under it what is chosen or what the prompt says of it; the whole
            // sentence that said where the player is (until 2026-12-11) is the tool tip of the hint
            nodes.hint.textContent = bar.hint || bar.context;
            nodes.hint.title = bar.context;
            nodes.detail.textContent = bar.detail || '';
            nodes.detail.hidden = !bar.detail;
            nodes.flow.replaceChildren();
            var drawn = 0, page = this;
            bar.buttons.forEach(function (option) {
                if (page.folded(option)) return;        // a 段 on a phone: the places before the one asked in now keep what is down alone
                drawn += 1;
                var node = button(option.look === 'Pass' ? 'sk-pass' : 'sk-option', 'button', '');
                node.dataset.id = option.id;
                node.title = option.tip;
                if (option.card) {
                    var found = client.model.request.options.find(function (item) { return item.id === option.id; });
                    if (found) node.appendChild(cardNode(found.card, 'icon', null, client));
                }
                node.appendChild(el('span', 'sk-option-text', option.text));
                node.classList.toggle('is-checked', option.checked);
                node.setAttribute('aria-pressed', option.checked ? 'true' : 'false');
                nodes.flow.appendChild(node);
            });
            nodes.flow.hidden = !drawn;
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
        // the log (ui/panels.py, ``LogPanel``): by turns, each under its head, the lines coloured by their kind, at the level
        // shown; what is new is put under what is there
        var view = nodes.logView, blocks = client.logShown ? client.logShown() : [];
        if (this.logGame !== client.game || this.logLevel !== client.logLevel) {   // another game, or another level
            view.replaceChildren();
            this.logAt = 0;
            this.logGame = client.game;
            this.logLevel = client.logLevel;
        }
        for (; this.logAt < blocks.length; this.logAt += 1) view.appendChild(this.logNode(blocks[this.logAt]));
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
        // last: the line of the hint and the box of a seat's skills, where everything stands now that it has its size
        this.placeHint();
        this.showPeek();
        this.placeInfo();          // the box of a card stands by the card as it stands NOW (the hand and the plates were built again)
        this.showRoleMenu();
        this.showSettings();
        // a card dragged: one come since the drag began ends it; the plates may have been made again meanwhile (the reading changed)
        if (this.drag && (!client.model.request || client.model.request.id !== this.drag.asked)) this.dragEnd(true);
        if (this.drag) this.sayDrag();
        this.sayDraggable();
        this.drawnSize = this.layoutKey();
        this.inDraw = false;
    };

    /** Whether the page moves: where who looks at it did not ask that nothing animate (``prefers-reduced-motion``).  A reader
     * without a window (node, in the tests) has no ``matchMedia`` and moves nothing. */
    Page.prototype.moves = function () {
        return !!root.matchMedia && !root.matchMedia('(prefers-reduced-motion: reduce)').matches;
    };

    /** The point of the edge of ``box`` (4px outside it) on the way from the middle of ``box`` towards the point (``x``,
     * ``y``) (ui/fx.py, ``_edge``). */
    function edgeOf(box, x, y) {
        var cx = box.left + box.width / 2, cy = box.top + box.height / 2, dx = x - cx, dy = y - cy;
        if (!dx && !dy) return [cx, cy];
        var step = Math.min(dx ? (box.width / 2 + 4) / Math.abs(dx) : Infinity, dy ? (box.height / 2 + 4) / Math.abs(dy) : Infinity);
        return [cx + dx * step, cy + dy * step];
    }

    /** How long a motion of ``base`` milliseconds lasts at the speed chosen (ui/fx.py). */
    Page.prototype.ms = function (base) {
        return Math.max(40, Math.round(base / Math.max(1, this.client.speed || 1)));
    };

    /** The cards that came onto the stage with the model now -- played, or put on, or turned over: each with where it stood before on the
     * page (``flyCards``; ui/fx.py, ``SharkPage._leaving``).  One that stood in my hand has its rectangle there; one another seat played has
     * the middle of that seat's card (``stage.actor``).  Asked before anything is drawn again: a card that left the hand is still in it. */
    Page.prototype.flights = function (reading) {
        var shown = reading.stage.cards.map(function (item) { return item.id; }), page = this;
        var fresh = shown.filter(function (id) { return page.stageIds.indexOf(id) < 0; });
        this.stageIds = shown;
        var found = [];
        Array.prototype.forEach.call(this.nodes.hand.children, function (node) {
            if (fresh.indexOf(node.dataset.id) >= 0) {
                found.push({id: node.dataset.id, from: node.getBoundingClientRect(), card: node.skCard, size: node.skSize});
            }
        });
        var model = this.client.model, actor = model && model.stage.actor;
        var plate = fresh.length && actor ? this.plateOf(actor) : null;
        if (plate) {
            var box = plate.getBoundingClientRect(), seat = [box.left + box.width / 2, box.top + box.height / 2];
            fresh.forEach(function (id) {
                if (!found.some(function (flight) { return flight.id === id; })) found.push({id: id, from: null, seat: seat, card: null});
            });
        }
        // the cards that leave the stage with this model, where they stood: one that a seat put on goes on from the stage
        // to the card of that seat (``flyCards``; ui/fx.py, ``SharkPage._gone``)
        var leaving = [];
        Array.prototype.forEach.call(this.nodes.stageCards.children, function (node) {
            if (node.skCard && shown.indexOf(node.skCard.id) < 0) {
                leaving.push({id: node.skCard.id, from: node.getBoundingClientRect(), card: node.skCard, size: node.skSize});
            }
        });
        this.leaving = leaving;
        return found;
    };

    /** The card of the seat ``id`` on the page: my own, or one on the table (null where there is none). */
    Page.prototype.plateOf = function (id) {
        if (this.client.model && this.client.model.me === id) return this.nodes.mine.firstElementChild;
        return this.element.querySelector('.sk-plate[data-id="' + id + '"]');
    };

    /** Where a card lies on the window -- ``{left, top, width, height}`` --, for a copy that flies to it: its box now, save for a card of the
     * stage turned over (``is-turned``: a judgement; ui/fx.py, ``turn``), which stands edge-on at the first frame of its turn and narrow
     * while it turns.  Measured then, it is a line: until 2026-12-29 the copy of every card a judgement turned glided to the corner of the
     * PAGE, not on to the stage, and faded there -- a share by the width of a line is nothing, so the transform of the copy's last frame
     * was not one and the browser kept its first (seen in a headless browser at every judgement; no test drives an element).  Such a card is
     * measured as it will lie: its place in the nearest box that is placed. */
    function boxOf(node) {
        if (!node.classList.contains('is-turned') || !node.offsetParent) return node.getBoundingClientRect();
        var room = node.offsetParent.getBoundingClientRect();
        return {left: room.left + node.offsetLeft, top: room.top + node.offsetTop, width: node.offsetWidth, height: node.offsetHeight};
    }

    /** A copy of each card of ``flights`` glides from where it stood -- the hand, or the card of the seat that played it -- to the card of
     * the stage that shows it, and fades on the way. */
    Page.prototype.flyCards = function (flights) {
        if (!flights.length || !this.moves() || !root.Element || !Element.prototype.animate) return;
        var page = this, ms = this.ms(220);
        // the cards of the discard phase fly on to the pile: the stage shows what was thrown away, and the card
        // goes where it lies now (2026-12-18, the user's word: the phase is to be seen)
        var pileCard = page.client.model && page.client.model.stage.kind === 'discard'
            && page.nodes.piles.children[1] ? page.nodes.piles.children[1].querySelector('.sk-card') : null;
        flights.forEach(function (flight) {
            var stageNode = null;
            Array.prototype.forEach.call(page.nodes.stageCards.children, function (node) {
                if (node.skCard && node.skCard.id === flight.id) stageNode = node;
            });
            var target = stageNode;
            if (pileCard && pileCard.offsetWidth) target = pileCard;    // the discarded card flies to the pile
            if (!target || !target.offsetWidth) return;
            var to = boxOf(target), from = flight.from;
            if (!from || !from.width) {                  // played by another seat: from the middle of its card
                if (!flight.seat) return;
                from = {left: flight.seat[0] - to.width / 2, top: flight.seat[1] - to.height / 2, width: to.width, height: to.height};
            }
            var copy = document.createElement('div');
            copy.className = 'sk-flight';
            copy.style.width = from.width + 'px';
            copy.style.height = from.height + 'px';
            copy.appendChild(cardNode(flight.card || (stageNode && stageNode.skCard),
                                      flight.from ? (flight.size || 'hand') : (stageNode ? stageNode.skSize : 'mini'), null,
                                      page.client));
            page.element.appendChild(copy);
            var glide = copy.animate([
                {transform: 'translate(' + from.left + 'px, ' + from.top + 'px)', opacity: 1},
                {transform: 'translate(' + to.left + 'px, ' + to.top + 'px) scale(' + (to.width / from.width).toFixed(3) + ')', opacity: 0.2}],
                {duration: ms, easing: 'ease-out'});
            glide.onfinish = function () { copy.remove(); };
        });
        // a card a seat put on goes on from the stage to the card of the seat that holds it now, and fades on the way
        var model = this.client.model;
        (this.leaving || []).forEach(function (left) {
            var seat = model && model.seats.filter(function (one) {
                return (one.equips || []).some(function (equip) { return equip.id === left.id; });
            })[0];
            var plate = seat ? page.plateOf(seat.id) : null;
            if (!plate || !left.from.width) return;
            var to = plate.getBoundingClientRect(), copy = document.createElement('div');
            copy.className = 'sk-flight';
            copy.style.width = left.from.width + 'px';
            copy.style.height = left.from.height + 'px';
            copy.appendChild(cardNode(left.card, left.size, null, page.client));
            page.element.appendChild(copy);
            var glide = copy.animate([
                {transform: 'translate(' + left.from.left + 'px, ' + left.from.top + 'px)', opacity: 1},
                {transform: 'translate(' + (to.left + to.width / 2 - left.from.width * 0.25).toFixed(1) + 'px, '
                    + (to.top + to.height / 2 - left.from.height * 0.25).toFixed(1) + 'px) scale(0.5)', opacity: 0.15}],
                {duration: ms, easing: 'ease-out'});
            glide.onfinish = function () { copy.remove(); };
        });
    };

    /** The hands the page shows now, by seat, and the ids of mine: what the model before showed comes back
     * (``drawGhosts`` reads the growth of the draw phase off the two). */
    Page.prototype.rememberHands = function (reading) {
        var before = {hands: this.lastHands, mine: this.lastMine}, now = {}, nowMine = [];
        (reading.seats || []).forEach(function (seat) { now[seat.id] = seat.hand; });
        (reading.hand || []).forEach(function (item) { nowMine.push(item.id); });
        this.lastHands = now;
        this.lastMine = nowMine;
        return before;
    };

    /** The draw phase (2026-12-18, the user's word: 摸牌/弃牌阶段加一个动画，牌移动的效果): the backs of the drawn
     * cards fly from the deck to the card of every seat whose hand grew since the model before -- mine by face, to my
     * hand.  The cue carries no cards (they are private), so the page reads the growth off the two models; the stage
     * keeps the action before (above). */
    Page.prototype.drawGhosts = function (reading, before) {
        if (!this.moves() || !root.Element || !Element.prototype.animate) return;
        var page = this, last = before && before.hands, lastMine = before && before.mine;
        if (!last) return;
        var deck = this.nodes.piles.querySelector('.sk-pile .sk-deck');
        if (!deck || !deck.offsetWidth) return;
        var from = deck.getBoundingClientRect(), ms = this.ms(340), gap = this.ms(90), wait = 0;
        reading.seats.forEach(function (seat) {
            var grew = (seat.hand || 0) - (last[seat.id] || 0);
            if (grew <= 0) return;
            var mine = seat.id === reading.me;
            var fresh = mine ? (reading.hand || []).filter(function (item) { return !lastMine || lastMine.indexOf(item.id) < 0; })
                                    .map(function (item) { return item.id; }) : [];
            var hand = mine && fresh.length && page.nodes.hand.offsetWidth ? page.nodes.hand.getBoundingClientRect() : null;
            if (hand) {
                fresh.slice(0, 3).forEach(function (id, i) {
                    var card = page.client.model.hand.filter(function (one) { return one.id === id; })[0];
                    if (card) page.flyGhost(from, hand, ms, wait + i * gap, cardNode(card, 'mini', null, page.client));
                });
                return;
            }
            var plate = page.plateOf(seat.id);
            if (!plate || !plate.offsetWidth) return;
            var to = plate.getBoundingClientRect();
            for (var i = 0; i < Math.min(grew, 3); i++) page.flyGhost(from, to, ms, wait + i * gap, null);
            wait += gap * 2;
        });
    };

    /** A ghost the size of the deck's card flies from ``from`` to the middle of ``to`` and fades on the way
     * (``node``: the face it carries; none -- the back of the deck). */
    Page.prototype.flyGhost = function (from, to, ms, delay, node) {
        var copy = document.createElement('div');
        copy.className = 'sk-flight';
        copy.style.width = from.width + 'px';
        copy.style.height = from.height + 'px';
        copy.appendChild(node || el('div', 'sk-ghost-back'));
        this.element.appendChild(copy);
        var left = to.left + to.width / 2 - from.width / 2, top = to.top + to.height / 2 - from.height / 2;
        var glide = copy.animate([
            {transform: 'translate(' + from.left + 'px, ' + from.top + 'px)', opacity: 1},
            {transform: 'translate(' + left.toFixed(1) + 'px, ' + top.toFixed(1) + 'px)', opacity: 0.25}],
            {duration: ms, delay: delay, easing: 'ease-out', fill: 'both'});
        glide.onfinish = function () { copy.remove(); };
    };

    /** A line from the card on the stage to the card of each seat the play is for -- seen once the card has come to the
     * stage, for a moment, then gone (ui/fx.py, ``Fx.trail``): the user's UI review of 2026-12-11 asked that the way to
     * the target be shown.  Red while what is shown is a loss, else the colour of what a play can be for. */
    Page.prototype.drawTrail = function (stage, flights) {
        // the seats a play is for, by id: the reading says their names (what the stage writes under its cards)
        var targets = this.client.model && this.client.model.stage.targets || [];
        if (!flights.length || !targets.length || !this.moves() || !root.Element || !Element.prototype.animate) return;
        var page = this, source = null;
        // the line starts at the card of the seat that used the card, not at the stage's (2026-12-19, the user's
        // word: the source was not the real user); the stage's own card stands behind it if the seat is gone
        var actor = this.client.model && this.client.model.stage.actor;
        if (actor) source = this.plateOf(actor);
        if (!source || !source.offsetWidth) {
            Array.prototype.forEach.call(this.nodes.stageCards.children, function (node) {
                if (!source && node.skCard && node.skCard.id === flights[0].id && node.offsetWidth) source = node;
            });
        }
        if (!source) return;
        var from = source.getBoundingClientRect(), ms = this.ms(840), flyMs = this.ms(220);   // half the speed of before
        targets.forEach(function (id) {
            var plate = page.plateOf(id);
            if (!plate) return;
            var to = plate.getBoundingClientRect(), start = edgeOf(from, to.left + to.width / 2, to.top + to.height / 2),
                end = edgeOf(to, from.left + from.width / 2, from.top + from.height / 2);
            var length = Math.hypot(end[0] - start[0], end[1] - start[1]);
            if (length < 1) return;
            var danger = !!stage.damage;
            // the way is a box laid along it, its origin at the start and turned by the way's angle: what the way does is
            // the children of that box (``runTrail``), and all of it goes out with the box
            var line = el('div', 'sk-trail' + (danger ? ' is-danger' : ''));
            line.style.left = start[0].toFixed(1) + 'px';
            line.style.top = (start[1] - 1).toFixed(1) + 'px';
            line.style.width = length.toFixed(1) + 'px';
            line.style.transform = 'rotate(' + Math.atan2(end[1] - start[1], end[0] - start[0]) + 'rad)';
            page.element.appendChild(line);
            runTrail(page, line, id, length, danger, ms, flyMs);
            var shown = line.animate([{opacity: 1}, {opacity: 0}], {duration: ms, delay: flyMs, fill: 'forwards'});
            shown.onfinish = function () { line.remove(); };
        });
    };

    /** What a way does (2026-12-20, the user's word: the trail was right -- 做得更加酷炫一点，比如有点粒子特效; ui/fx.py, ``_Trail``).
     * ``line`` is the box of the way, ``length`` how long it is, ``id`` the seat it is for.  The way is RUN: while
     * a card takes to come to the stage (``flyMs``) the beam grows from the card that played towards the seat with a comet at its
     * head.  Arrived, a ring stands where it meets the seat's card, a ring swells out of that and goes, the card of the seat is
     * lit for a moment, and motes leave the way -- most of them near the seat -- each as its own chance takes it.  All of it goes
     * out with the line (``ms``).  Everything is the line's own child, in its coordinates: along it from 0 to ``length``, across
     * it about its middle.  No mote is waited for: each goes when its own run is over, and all go with the line. */
    function runTrail(page, line, id, length, danger, ms, flyMs) {
        var ease = 'cubic-bezier(.3,.1,.4,1)';
        var beam = line.appendChild(el('div', 'sk-trail-beam'));
        var head = line.appendChild(el('div', 'sk-trail-head'));
        beam.animate([{transform: 'scaleX(0.001)'}, {transform: 'scaleX(1)'}], {duration: flyMs, easing: ease, fill: 'forwards'});
        var run = head.animate([{transform: 'translateX(0)'}, {transform: 'translateX(' + length.toFixed(1) + 'px)'}],
                               {duration: flyMs, easing: ease, fill: 'forwards'});
        run.onfinish = function () {
            head.remove();
            var ring = line.appendChild(el('div', 'sk-trail-ring'));
            ring.style.left = length.toFixed(1) + 'px';
            ring.animate([{transform: 'scale(0.3)', opacity: 0}, {transform: 'scale(1.3)', opacity: 1, offset: 0.6},
                          {transform: 'scale(1)', opacity: 1}], {duration: Math.max(120, ms * 0.26), easing: 'ease-out', fill: 'forwards'});
            var burst = line.appendChild(el('div', 'sk-trail-burst'));
            burst.style.left = length.toFixed(1) + 'px';
            burst.animate([{transform: 'scale(0.5)', opacity: 0.9}, {transform: 'scale(3.4)', opacity: 0}],
                          {duration: Math.max(180, ms * 0.42), easing: 'ease-out', fill: 'forwards'})
                 .onfinish = function () { burst.remove(); };
            strike(page, id, danger, Math.max(180, flyMs * 2));
            for (var index = 0, count = 18; index < count; index += 1) {
                var mote = line.appendChild(el('div', 'sk-trail-mote' + (index % 3 === 0 ? ' is-big' : '')));
                mote.style.left = (length * (index < 12 ? 0.55 + Math.random() * 0.45 : Math.random() * 0.55)).toFixed(1) + 'px';
                var away = Math.random() * Math.PI * 2, reach = 8 + Math.random() * 18;
                mote.animate([
                    {transform: 'translate(0, 0) scale(1)', opacity: 0.95},
                    {transform: 'translate(' + (Math.cos(away) * reach).toFixed(1) + 'px, ' + (Math.sin(away) * reach).toFixed(1) +
                            'px) scale(0.2)', opacity: 0}
                ], {duration: ms * (0.4 + Math.random() * 0.45), delay: Math.random() * ms * 0.12,
                    easing: 'cubic-bezier(.2,.6,.4,1)', fill: 'forwards'});
            }
        };
    }

    /** The card of a seat a way has been run to is lit for ``duration`` ms (``is-struck`` on its plate, shark.css), and goes
     * on lit where the plates are built again meanwhile (``region`` builds them anew whenever their reading changes, and a
     * cue that follows close can do that): the new card of the seat takes the lighting up from where it stood.  ``page.lit``
     * keeps what is lit -- the seat, whether the way deals a blow, when the lighting began, until when. */
    function strike(page, id, danger, duration) {
        var now = Date.now();
        page.lit = page.lit.filter(function (one) { return one.until > now && one.id !== id; });
        page.lit.push({id: id, danger: danger, at: now, duration: duration, until: now + duration});
        light(page, id);
    }

    /** What is lit still is lit again on the plates as they stand now (called after the seats were drawn anew). */
    function relight(page) {
        var now = Date.now();
        page.lit = page.lit.filter(function (one) { return one.until > now; });
        page.lit.forEach(function (one) { light(page, one.id); });
    }

    function light(page, id) {
        var now = Date.now(), one = page.lit.filter(function (one) { return one.id === id; })[0];
        var plate = one && now < one.until && page.plateOf(id);
        if (!plate) return;
        plate.style.setProperty('--sk-struck-ms', one.duration + 'ms');
        plate.style.setProperty('--sk-struck-from', (one.at - now) + 'ms');    // negative once the lighting has begun
        plate.classList.remove('is-struck', 'is-struck-danger');
        void plate.offsetWidth;                                                     // and from there it goes on
        plate.classList.add('is-struck');
        plate.classList.toggle('is-struck-danger', !!one.danger);
        if (plate.skLit) plate.removeEventListener('animationend', plate.skLit);
        plate.skLit = function lit(event) {
            if (event.target !== plate || String(event.animationName).indexOf('sk-struck') !== 0) return;
            plate.classList.remove('is-struck', 'is-struck-danger');
            plate.removeEventListener('animationend', lit);
            plate.skLit = null;
        };
        plate.addEventListener('animationend', plate.skLit);
    }
    /** What the seats lost and gained since the model before (``client.hits``): a number rises from the card of each, and the card
     * of one that lost shakes.  Shown once: what was shown is forgotten. */
    Page.prototype.showLost = function () {
        var page = this, hits = this.client.hits || {}, model = this.client.model, ids = Object.keys(hits);
        if (ids.length) {
            this.client.hits = {};
            if (this.moves()) {
                ids.forEach(function (id) {
                    var mine = !!model && model.me === id;
                    var plate = mine ? page.nodes.mine.firstElementChild
                                    : page.element.querySelector('.sk-plate[data-id="' + id + '"]');
                    if (!plate) return;
                    var lost = hits[id];
                    var number = el('span', 'sk-number' + (lost > 0 ? ' is-lost' : ' is-gained'), (lost > 0 ? '-' : '+') + Math.abs(lost));
                    number.style.animationDuration = page.ms(650) + 'ms';
                    plate.appendChild(number);
                    number.addEventListener('animationend', function () { number.remove(); });
                    if (lost > 0) {
                        plate.style.animationDuration = page.ms(260) + 'ms';
                        plate.classList.add('is-hit');
                        plate.addEventListener('animationend', function (event) {
                            if (event.target === plate) plate.classList.remove('is-hit');
                        });
                    }
                });
            }
        }
    };

    /** The log stands as the player last had it; where nothing was kept, open on a page wide enough for it and shut to a strip
     * on a narrower one (ui/page.py).  Its key on the line above the table says which it is. */
    Page.prototype.fitLog = function () {
        var client = this.client, nodes = this.nodes;
        var open = client.logOpen === null ? this.element.clientWidth >= LOG_FROM : client.logOpen;
        nodes.log.classList.toggle('is-shut', !open);
        if (nodes.logScrim) nodes.logScrim.hidden = !open;
        nodes.logKey.classList.toggle('is-on', open);
        nodes.logKey.setAttribute('aria-pressed', open ? 'true' : 'false');
        nodes.logKey.title = open ? TIPS.shut : TIPS.open;
        nodes.logShut.title = TIPS.shut;
        nodes.logOpenKey.title = TIPS.open;
        nodes.logLevels.forEach(function (node, index) {
            var on = index === client.logLevel;
            node.classList.toggle('is-on', on);
            node.setAttribute('aria-pressed', on ? 'true' : 'false');
            node.title = index === 0 ? TIPS.battle : TIPS.everything;
        });
    };

    /** One block of the log as the page shows it: a head of a turn (``第 N 回合`` and whose it was), or a line of the rules in
     * the colour of its kind, the sign of its kind before it -- with the suit of a card as its sign where the rules wrote its word. */
    Page.prototype.logNode = function (block) {
        if (block.kind === 'head') return el('div', 'sk-log-head-line', block.text);
        var shown = el('div', 'sk-log-line' + (block.private ? ' is-private' : '') + (block.of ? ' is-' + block.of : ''));
        shown.appendChild(el('span', 'sk-log-mark', LOG_ICONS[block.of] || LOG_MARK));
        shown.appendChild(document.createTextNode(' '));
        logPieces(block).forEach(function (piece) {
            if (typeof piece === 'string') {
                shown.appendChild(document.createTextNode(piece));
            } else {
                // the suit and the rank of a card the rules wrote in words: the sign of the suit in the colour of the
                // suit (as a dark panel shows it), the rank after it
                var point = el('span', 'sk-point');
                point.appendChild(el('span', 'sk-point-suit ' + (piece.suit === 'hearts' || piece.suit === 'diamonds' ? 'is-red' : 'is-black'), signOf(piece.suit)));
                if (piece.rank) point.appendChild(el('span', 'sk-point-rank', piece.rank));
                shown.appendChild(point);
            }
        });
        return shown;
    };

    /** Put the art of the theme on the page -- the picture of the table under everything, the back of the cards on the
     * the pile, the frames of the keys, its font -- from what the model (or the form) says the theme has
     * (``read().art``); shark.css reads it off the classes and the variables set here.  Done again only when that
     * changes. */
    Page.prototype.drawArt = function (art) {
        var key = JSON.stringify(art), element = this.element, page = this;
        if (this.drawn.art === key) return;
        this.drawn.art = key;
        element.classList.toggle('has-table', !!art.table);
        element.classList.toggle('has-frames', !!art.key && !!art.key_gold);
        var variables = {table: '--sk-table-picture', card_back: '--sk-card-back-picture', key: '--sk-key-picture',
                         key_gold: '--sk-key-gold-picture'};
        Object.keys(variables).forEach(function (kind) {
            element.style.setProperty(variables[kind], art[kind] ? cssUrl(page.client.art, art[kind]) : 'none');
        });
        if (art.font && !this.fontAsked) {
            this.fontAsked = true;
            // the names are written in the font of the theme once it is there: one that is wider than the page's own may
            // need less of a size still
            useFont(this.client.art, art.font, function () {
                element.classList.add('has-font');
                page.fitNames();
            });
        }
    };

    /** Draw ``value`` into ``holder`` when it differs from what was drawn there last; whether it was drawn anew. */
    Page.prototype.region = function (name, value, holder, draw) {
        var key = JSON.stringify(value);
        if (this.drawn[name] === key) return false;
        this.drawn[name] = key;
        holder.replaceChildren();
        draw(holder, value);
        return true;
    };

    /** Whether the style sheet lays the page out for a phone (``wide`` landscape or ``tall`` portrait); on a desk it is empty. */
    Page.prototype.phoneMode = function () {
        if (!root.getComputedStyle) return '';
        return getComputedStyle(this.nodes.centre).getPropertyValue('--sk-phone-mode').trim();
    };

    /** Whether the button ``option`` (one of the reading's ``bar.buttons``) is not drawn: on a PHONE, in a 段, the line shows
     *  the place asked in now -- the options of the places before it that are not down are left out, and what was chosen in
     *  them stays as one lit button (a tap on it takes the choice up and its place is asked again, with all its options).
     *  Eight buttons on the line of a low phone (恶作's tricks, 2026-12-22) left the table 115 px while the seat it asked
     *  for was to be clicked there; so the table has its room again at that place.  A desk keeps every option (the reading
     *  is the same on both: this is the drawing alone). */
    Page.prototype.folded = function (option) {
        var client = this.client, request = client.model && client.model.request;
        if (!this.flows() || !request || request.kind !== PROMPT || segmentOf(request) === null) return false;
        var told = segmentOf(request), where = segmentWhere(request, client.choice.chosen), asked = where.at, last = 0;
        told.forEach(function (place, k) {
            if (segmentOffered(place, where.picks.slice(0, k)) != null) last = k;
        });
        if (asked === null) asked = last;                // every place has what it takes: the last of them is the one to change
        var mine = request.options.find(function (item) { return item.id === option.id; });
        return !!mine && mine.slot !== undefined && mine.slot !== null && mine.slot < asked && !option.checked;
    };

    /** Whether the style sheet lays the table out in phone mode; on a desk the page places everything. */
    Page.prototype.flows = function () {
        return !!root.getComputedStyle && getComputedStyle(this.nodes.centre).getPropertyValue('--sk-table-flow').trim() === '1';
    };

    /** Whether the stage is too short to have the sentence over its cards and the targets under them. */
    Page.prototype.short = function () {
        return this.nodes.stage.classList.contains('is-short');
    };

    /** Whether the piles stand in the stage (its corner): what the stage shows keeps clear of them then (ui/table_view.py). */
    Page.prototype.pilesInside = function () {
        return this.nodes.piles.classList.contains('is-inside');
    };

    /** The size of a card on the stage, by the room there is (``Stage._size`` of the desktop page). */
    Page.prototype.stageSize = function () {
        var stage = this.nodes.stage, width = stage.clientWidth, height = stage.clientHeight, short = this.short();
        if (this.flows()) {
            if (short || height < 160) return 'mini';
            // the flanked table's stage (``.sk-table.is-flank``) has its piles UNDER what it shows, not in a column at its side:
            // it keeps no width clear, but what it shows can be the pair of the stage (2026-12-19: at most two), and two of the
            // middle size are 160 wide
            var flank = this.nodes.table.classList.contains('is-flank');
            var room = flank ? width - 4 : width - 120, need = flank ? 2 * CARD_SIZES.mid[0] + 12 : CARD_SIZES.mid[0] + 20;
            return room >= need && height >= CARD_SIZES.mid[1] + 64 ? 'mid' : 'mini';
        }
        var room = short ? width : width - (this.pilesInside() ? 126 : 0);       // the corner the piles stand in is kept clear
        // the wide card only where the hand has it too (the page is ``WIDE_LEAST`` tall: 2026-12-20, the user's word, 牌桌上的牌 … 大小合适，但
        // 己方手牌中的则明显偏小，和牌桌上的对齐) -- on a page the cards of the table and those of the hand are one size
        var names = !short && height >= STAGE_WIDE && this.element.clientHeight >= WIDE_LEAST ? ['wide', 'stage', 'mid'] : ['stage', 'mid'];
        if (short) return 'mini';
        var found = names.find(function (name) {
            return room >= CARD_SIZES[name][0] + 30 && height >= CARD_SIZES[name][1] + STAGE_ROOM;
        });
        return found || 'mini';
    };

    /** What the table was drawn for: when the sizes it was laid out by change, it is drawn again. */
    Page.prototype.layoutKey = function () {
        var table = this.nodes.table, stage = this.nodes.stage;
        return [table.clientWidth, table.clientHeight, stage.clientWidth, stage.clientHeight, this.stageSize(), this.flows(), this.phoneMode()].join(' ');
    };

    /** Rows of ``count`` cards ``side`` wide along the top of a table ``width`` wide, as many on a row as fit (``TableView._rows``
     * of ui/table_view.py): how many rows there are, and how many cards stand on a full one. */
    function rowsOf(count, side, width) {
        var perRow = Math.max(1, Math.floor((width + 8) / (side + 8)));
        return {rows: Math.ceil(count / perRow), perRow: Math.min(perRow, count)};
    }

    /** Where ``count`` seats stand on the tall phone's table (``PHONE_SPLIT`` of ui/table_view.py; the cells of ``SEAT_CELLS``):
     * the top row, the right side and the left.  From seven on the top row takes the rest, two on each side. */
    var PHONE_SPLIT = {1: [1, 0, 0], 2: [2, 0, 0], 3: [2, 1, 0], 4: [3, 1, 0], 5: [3, 1, 1], 6: [3, 2, 1]};
    function phoneSplit(count) {
        return count > 6 ? [count - 2 * UP_SIDE, UP_SIDE, UP_SIDE] : PHONE_SPLIT[count];
    }

    /** Every way ``count`` seats can stand round the stage (``horseshoes`` of ui/table_view.py): how many on the top row, at the
     * right and at the left -- up to ``UP_SIDE`` on a side, and the right side never behind the left. */
    function horseshoes(count) {
        var ways = [];
        for (var right = 0; right <= UP_SIDE; right += 1) {
            for (var left = 0; left <= right; left += 1) {
                if (count - right - left >= 1) ways.push([count - right - left, right, left]);
            }
        }
        return ways;
    }

    /** The portrait a broad card has on a table ``width`` by ``height`` with the seats standing ``top`` on the top row, ``right`` and
     * ``left`` on its sides (``_room_of`` of ui/table_view.py, which says what each number is: the same numbers are computed
     * here in the same order). */
    /** How much of a table ``height`` tall the horseshoe leaves the stage under its top row (``stage_least`` of ui/table_view.py, which
     * says what each number is): room for the wide card on a page tall enough for it, else for the hand's own; where that would leave
     * less than the least broad card, room for the middle card, and where even that would, ``SHORT`` and ``PILL``. */
    function stageLeast(height, wide) {
        var names = wide ? ['wide', 'stage', 'mid'] : ['stage', 'mid'];
        for (var i = 0; i < names.length; i += 1) {
            var room = CARD_SIZES[names[i]][1] + STAGE_ROOM;
            if (height - 8 - room - BROAD_DOWN >= BROAD_LEAST) return room;
        }
        return SHORT + PILL;
    }

    function roomOf(top, right, left, width, height, wide) {
        var sides = Math.max(right, left);
        var across = (width - (top - 1) * 8) / top - BROAD_ROOM;
        var underTop = height - 8 - stageLeast(height, wide) - BROAD_DOWN;          // the top row, with the stage under it
        var column = (height - sides * 8) / (sides + 1) - BROAD_DOWN;       // a side: its cards over each other, under the top row
        var between = (width - STAGE_SIDE) / Math.max(1, (right ? 1 : 0) + (left ? 1 : 0)) - BROAD_ROOM - 8;
        return Math.min(across, underTop, column, between);
    }

    /** Where ``count`` seats stand round the stage on a table ``width`` by ``height`` (``around_split`` of ui/table_view.py): the way
     * that leaves the largest portrait for every card -- compared no larger than ``BROAD_MOST`` and in steps of ``BROAD_STEP``
     * (ui/table_view.py says why) --; where more than one way leaves the same, the tall phone's own way, then the one whose
     * sides hold as many as each other, then the one with the most on its top row. */
    function aroundSplit(count, width, height, wide) {
        var phone = phoneSplit(count), best = null, bestKey = null;
        horseshoes(count).forEach(function (way) {
            var key = [-Math.floor(Math.min(roomOf(way[0], way[1], way[2], width, height, wide), BROAD_MOST) / BROAD_STEP),
                       way[0] === phone[0] && way[1] === phone[1] && way[2] === phone[2] ? 0 : 1, Math.abs(way[1] - way[2]), -way[0]];
            var before = bestKey === null || key[0] < bestKey[0]
                || (key[0] === bestKey[0] && (key[1] < bestKey[1]
                || (key[1] === bestKey[1] && (key[2] < bestKey[2] || (key[2] === bestKey[2] && key[3] < bestKey[3])))));
            if (before) { best = way; bestKey = key; }
        });
        return best;
    }

    /** How large the portrait of a broad card is for ``count`` seats on a table ``width`` by ``height`` (``broad_portrait`` of
     * ui/table_view.py): the largest that the best horseshoe leaves whole.  What is left under ``BROAD_LEAST`` says that the
     * table has not the room. */
    function broadPortrait(count, width, height, wide) {
        var way = aroundSplit(count, width, height, wide);
        return Math.floor(roomOf(way[0], way[1], way[2], width, height, wide));
    }

    /** How ``count`` seats stand on a table ``width`` by ``height``, and of which kind their cards are: that of the desktop page
     * (``TableView._choose`` of ui/table_view.py).  On a table that has the room for the least broad card (``broadPortrait``) the
     * seats stand in the horseshoe -- ``around`` -- and what comes back for their kind is how large the portrait of a broad card is
     * (the plates are ``is-broad``, and the script says their size; shark.css).  Else whole cards wherever they fit: ``row``: a row
     * of whole cards along the top, the piles at its right end; ``top``: such a row with the piles in the stage, or rows of compact
     * cards on a table too short for two over each other; ``columns``: two columns; ``sides``: one on each side of the stage;
     * ``beside``: one at the left edge.  Where nothing fits (many seats on a small table) the columns are of compact cards, fanned. */
    Page.prototype.choose = function (count, width, height, wide) {
        if (count) {
            var portrait = broadPortrait(count, width, height, wide);
            if (portrait >= BROAD_LEAST) return ['around', Math.min(portrait, BROAD_MOST)];
        }
        var big = SEAT.standard, small = SEAT.compact;
        var fits = count * big[0] + (count - 1) * 8 <= width;          // a row of whole cards fits the width
        if (height >= TOP_ROW && fits) {
            if (count * big[0] + (count - 1) * 8 + ROW_PILES <= width) return ['row', 'standard'];
            return ['top', 'standard'];
        }
        if (count >= 3) {
            var rows = Math.ceil(count / 2);                           // two columns: as many cards over each other
            if (rows * big[1] + (rows - 1) * 8 <= height) return ['columns', 'standard'];
            if (rows * small[1] + (rows - 1) * 8 <= height) return ['columns', 'compact'];
            if (count * small[0] + (count - 1) * 8 <= width) return ['top', 'compact'];   // too short for two over each other
            if (rowsOf(count, small[0], width).rows * (small[1] + 8) + SHORT <= height) return ['top', 'compact'];
            return ['columns', 'compact'];                              // fanned (``layoutTable``)
        }
        if (count === 2) return ['sides', height >= big[1] ? 'standard' : 'compact'];
        if (count === 1) return ['beside', height >= big[1] ? 'standard' : 'compact'];
        return ['top', 'compact'];
    };

    /** Where each seat stands on the tall phone's table, by how many foes there are: for each plate, in the order the page
     *  reads it (the order of play -- the seat after mine first), the cell it is put in.  I stand at the bottom left of the
     *  table, and the order of play is the circle from my right hand, up and over the top to my left (the rule of
     *  2026-12-16; 2026-12-18, the user's word: 在我右上方的角色却是最后一个结算的，这不符合逆时针结算的顺序):
     *         tl      tm      tr
     *         ml              mr
     *          .     (the stage's room)
     *         bl              br
     *  So the seat nearest my right hand is the first after mine and the one before me again stands at my left.  The top
     *  row holds three; the right column fills from its bottom up and the left one from its top down.  With three foes or
     *  fewer the plates are the two columns of the table's column (``.sk-seats`` of shark.css): the top row holds two and the
     *  third stands at the right under them (``mr``); one alone is centred (``tc``).  From four on the table is the flanked
     *  grid (``.sk-table.is-flank``; the count on the table as ``data-foes``), and a plate of a side column is narrow with
     *  its equipment one under the other (``is-flank``, ``SIDE_CELLS``).
     *  In landscape every plate stands in the one row, its right end being my right; on a desk the places are computed
     *  (``choose``) -- mirrored for the layouts that came before 2026-12-20, which were computed as if the seat after mine stood
     *  at the left; laid out from the first where they stand (the circle, as the phone's reads it) for the horseshoe of broad
     *  cards (``around``), which every table that has the room has had since that day --. */
    var SEAT_CELLS = {
        1: ['tc'],
        2: ['tr', 'tl'],
        3: ['mr', 'tr', 'tl'],
        4: ['mr', 'tr', 'tm', 'tl'],
        5: ['mr', 'tr', 'tm', 'tl', 'ml'],
        6: ['br', 'mr', 'tr', 'tm', 'tl', 'ml'],
        7: ['br', 'mr', 'tr', 'tm', 'tl', 'ml', 'bl']
    };
    /** The cells of the side columns of the flanked table: a narrow plate (``is-flank``). */
    var SIDE_CELLS = {ml: true, mr: true, bl: true, br: true};
    /** How far the line of the hint keeps from a card of the stage on the landscape phone (``clearOfStage``). */
    var CLEAR = 6;

    /** Where the line of the hint stands: in the tall phone on the table itself, along its foot (2026-12-18, the user's
     *  word: 竖屏下…在牌桌里明显更好) -- anywhere else in the bar over the hand, where the style sheet puts it.  The line
     *  is moved from one parent to the other; it is out of the layout in both (absolute), so nothing moves with it. */
    Page.prototype.placeHint = function () {
        var nodes = this.nodes, hint = nodes.hint;
        if (!hint) return;
        var onTable = this.flows() && this.phoneMode() === 'tall';
        var parent = onTable ? nodes.table : nodes.bar;
        if (hint.parentNode !== parent) parent.appendChild(hint);
        hint.classList.toggle('is-on-table', onTable);
        this.clearOfStage(hint, onTable);
    };

    /** The landscape phone (``flows()`` and not ``tall``): the line stands over the console's top edge, off the layout, at the top
     *  right of my own card (shark.css; the user's word of 2026-12-18: 横屏模式…位置是合适的).  A row of buttons on the
     *  console's line makes the console taller and the table shorter, and the stage's cards come down to where the line stands:
     *  on 2026-12-22 every 段 that has buttons on its line (飞盘, 热焰, 戏法, 恶作 -- the second step of the 段) wrote
     *  「已选…」 over the foot of the card on the stage.  Where the line's box would stand on a card of the stage, it is set
     *  with its right edge 6 px short of the leftmost of them and grows left from there (``is-clear``: nothing of it over a
     *  card); anywhere else it stays where the style sheet puts it.  Measured when everything has its size (the end of a draw,
     *  a resize). */
    Page.prototype.clearOfStage = function (hint, onTable) {
        hint.classList.remove('is-clear');
        hint.style.right = '';
        if (onTable || !this.flows() || !hint.textContent) return;
        var left = Infinity, top = Infinity, bottom = -Infinity;
        Array.prototype.forEach.call(this.nodes.stage.querySelectorAll('.sk-card'), function (card) {
            if (!card.offsetParent) return;                 // hidden
            var box = card.getBoundingClientRect();
            left = Math.min(left, box.left);
            top = Math.min(top, box.top);
            bottom = Math.max(bottom, box.bottom);
        });
        if (!isFinite(left)) return;
        var box = hint.getBoundingClientRect();
        if (box.right <= left - CLEAR || box.bottom <= top || box.top >= bottom) return;   // clear of the cards
        var bar = this.nodes.bar.getBoundingClientRect();
        hint.style.right = Math.max(0, Math.round(bar.right - (left - CLEAR))) + 'px';
        hint.classList.add('is-clear');
    };

    /** Place the seats' cards, the stage and the piles as the desktop page does (``TableView._relayout``), by the width and the
     * height the table has now -- the module of the desktop page says how they stand by the room there is.  On a phone the style
     * sheet lays them out in rows, and nothing is placed here. */
    Page.prototype.layoutTable = function () {
        var nodes = this.nodes, table = nodes.table, stage = nodes.stage, piles = nodes.piles;
        var plates = nodes.seats.children, index;
        this.placeHint();
        if (this.flows()) {
            nodes.seats.dataset.count = String(plates.length);
            // 2026-12-18, the user's words (一排角色太多时，在中间的行左右各放一个; 你要排布好每一个角色卡…保证它们都不要有任何
            // 重叠混乱; and that evening: 竖屏调整：建议改成3-2-2的三行格局，第一行放3个，第二/三行左右各放一个).  In the tall
            // phone, from four foes on, the table is the flanked grid: a top row of three and a column at each side of
            // the stage; in landscape one row holds them all.  The style sheet lays it out: the table is ONE GRID
            // there (``.sk-table.is-flank``) and the seats' own box vanishes into it (``display: contents``), so every
            // plate, the stage and the piles are cells of the table's grid, each its own -- none can stand on another.
            // This only says which plate is for which cell (``data-cell``, ``SEAT_CELLS``): the circle from my right hand.
            // (A draft moved the plates in the DOM into cells of their own: ``region`` rebuilds the seats' box from
            // its reading and made the moved plates a second time.  The DOM is never moved.)
            var tall = this.phoneMode() === 'tall', count = plates.length;
            var flank = tall && count >= 4;
            // low phones (360 x 640 and the like): what the tall layout needs is more table than there is -- every piece
            // takes a step down (``is-tight``, shark.css): two columns of plates want their rows at 120, a stage of 84 and
            // the line of the hint; the flanked table its top row, two side plates, the line and the gaps.
            // In landscape one row of 98 px plates always leaves the stage its room: never tight there
            var needed = flank ? 128 * 3 + 27 : Math.ceil(count / 2) * 120 + 104;   // one height for all the flanked plates (2026-12-19; 128 since 2026-12-20)
            var tight = tall && nodes.table.clientHeight > 0 && needed > nodes.table.clientHeight;
            nodes.table.classList.toggle('is-tight', tight);
            nodes.table.classList.toggle('is-flank', flank);
            // the count of foes, for the style sheet (which cells the flanked table fills: ``data-foes``)
            if (flank) nodes.table.dataset.foes = String(count);
            else delete nodes.table.dataset.foes;
            Array.prototype.forEach.call(plates, function (node, at) {
                // clear only desktop coordinates: clearing cssText would wipe --kingdom, --role and --sk-portrait
                node.style.left = '';
                node.style.top = '';
                node.style.width = '';                                // a broad card's size was the script's (``is-broad``): the
                node.style.height = '';                               // style sheet lays the phone's plates out again
                node.style.removeProperty('--broad');
                node.classList.remove('is-broad');
                node.classList.add('is-compact');
                var cell = tall ? (SEAT_CELLS[count] || [])[at] || '' : '';
                node.dataset.cell = cell;
                node.classList.toggle('is-flank', !!SIDE_CELLS[cell]);
            });
            stage.style.cssText = '';
            piles.style.cssText = '';
            nodes.tray.style.cssText = '';
            // in landscape, or a compact portrait, the stage is short: text/targets beside the mini cards.  The
            // flanked table says its own (the stage's words over its card there)
            var shortStage = (this.phoneMode() === 'wide' || !flank
                              && (stage.clientHeight > 0 && stage.clientHeight < 140));
            stage.classList.toggle('is-short', shortStage);
            piles.classList.remove('is-inside');
            return;
        }
        delete nodes.seats.dataset.count;
        delete table.dataset.foes;
        table.classList.remove('is-flank');
        table.classList.remove('is-tight');
        Array.prototype.forEach.call(plates, function (node) {
            node.classList.remove('is-flank');
            node.dataset.cell = '';
        });
        var width = table.clientWidth, height = table.clientHeight, count = plates.length;
        if (!width || !height) return;
        var tall = this.element.clientHeight >= WIDE_LEAST;                 // the page is tall enough for the wide card
        var chosen = this.choose(count, width, height, tall), how = chosen[0], kind = chosen[1];
        var broad = how === 'around';                // the horseshoe: every plate a broad card (``is-broad``), ``kind`` its portrait's side
        var side = broad ? kind + BROAD_FRAME + 2 * SEAT_PAD : SEAT[kind][0];
        var down = broad ? kind + 12 + 2 * SEAT_PAD : SEAT[kind][1];
        var places = [], inside = true, gap = 8, room, rows = 1, stageLeft = 0;
        if (broad) {
            // the horseshoe (ui/table_view.py, ``AROUND``), laid out in its places from the first -- the same rule the phone's table
            // reads by: the first seat after mine at the bottom of my right, that side filling upwards, then over the top from the
            // right to the left, then down my left.  How many stand on the top row and on each side is said by the room there is
            // (``aroundSplit``); the top row is spread whole over the width, each card in the middle of its share (cut the way
            // ui/table_view.py cuts it, that the two pages put a card on the same pixel); the piles stand in the stage's corner
            var split = aroundSplit(count, width, height, tall), onTop = split[0], atRight = split[1], atLeft = split[2];
            for (index = 0; index < count; index += 1) {
                if (index < atRight) {
                    places.push([width - side, height - down - index * (down + gap)]);
                } else if (index < atRight + onTop) {
                    places.push([Math.floor((2 * (onTop - 1 - (index - atRight)) + 1) * width / (2 * onTop) - side / 2 + 0.5), 0]);
                } else {
                    places.push([0, down + gap + (index - atRight - onTop) * (down + gap)]);
                }
            }
            stageLeft = atLeft ? side + gap : 0;
            stage.style.left = stageLeft + 'px';
            stage.style.top = (down + gap) + 'px';
            stage.style.width = (width - (side + gap) * ((atRight ? 1 : 0) + (atLeft ? 1 : 0))) + 'px';
            stage.style.height = (height - down - gap) + 'px';
        } else if (how === 'row' || how === 'top') {
            // rows along the top: in one row of whole cards the seats are spread over the width -- less what the piles take at
            // its left end when they stand there --, the first seat after mine at the right (the order of play reads
            // counter-clockwise on the table, the rule of 2026-12-16); the stage has the rest of the table under them.
            // More seats than a row holds stand in as few rows as fit (``rowsOf``)
            if (how === 'row') {
                inside = count * side + (count - 1) * gap + ROW_PILES > width;
                room = width - (inside ? 0 : ROW_PILES);
                for (index = 0; index < count; index += 1) {
                    places.push([Math.round((index + 0.5) * room / count - side / 2), 0]);
                }
            } else {
                var lined = rowsOf(count, side, width);
                rows = lined.rows;
                for (index = 0; index < count; index += 1) {
                    var row = Math.floor(index / lined.perRow), first = index - row * lined.perRow, onRow = Math.min(lined.perRow, count - row * lined.perRow);
                    places.push([Math.round((first + 0.5) * width / onRow - side / 2), row * (down + gap)]);
                }
            }
            stage.style.left = '0px';
            stage.style.top = (rows * down + rows * gap) + 'px';
            stage.style.width = width + 'px';
            stage.style.height = (height - rows * down - rows * gap) + 'px';
        } else if (how === 'columns') {
            // two columns, each packed and centred: the seats after mine on the right, the first of them at the bottom; those before
            // mine on the left, from the top down.  Where a column is taller than the table the cards are fanned: as far apart
            // as the table allows, so that each is seen
            var afterMe = Math.floor((count + 1) / 2), rest = count - afterMe;
            var tall = down + gap;
            if (afterMe > 1 && afterMe * down + (afterMe - 1) * gap > height) tall = Math.max(1, (height - down) / (afterMe - 1));
            var leftTop = Math.max(0, Math.floor((height - (afterMe * down + (afterMe - 1) * gap)) / 2));
            var rightTop = Math.max(0, Math.floor((height - (rest * down + (rest - 1) * gap)) / 2));
            for (index = 0; index < count; index += 1) {
                places.push(index < afterMe ? [0, Math.round(leftTop + (afterMe - 1 - index) * tall)]
                                            : [width - side, Math.round(rightTop + (index - afterMe) * tall)]);
            }
            stage.style.left = (side + gap) + 'px';
            stage.style.top = '0px';
            stage.style.width = (width - 2 * (side + gap)) + 'px';
            stage.style.height = height + 'px';
        } else if (how === 'sides') {
            var middle = Math.floor((height - down) / 2);          // one on each side, in the middle of the table's height
            places = [[0, middle], [width - side, middle]];
            stage.style.left = (side + gap) + 'px';
            stage.style.top = '0px';
            stage.style.width = (width - 2 * (side + gap)) + 'px';
            stage.style.height = height + 'px';
        } else {
            places = [[0, 0]];                                     // beside: computed at the left edge; mirrored to the right below
            stage.style.left = (side + gap) + 'px';
            stage.style.top = '0px';
            stage.style.width = (width - side - gap) + 'px';
            stage.style.height = height + 'px';
        }
        // The order of play reads counter-clockwise on the table (the rule of 2026-12-16: the seat after mine to my
        // right, as at a real table where play runs counter-clockwise): what the layouts above computed for the left
        // is mirrored here, the stage with them; the piles keep to the mirrored side (ui/table_view.py, ``_relayout``).
        // The horseshoe was laid out in its places from the first: nothing of it is mirrored
        for (index = 0; index < count; index += 1) {
            plates[index].style.left = (broad ? places[index][0] : width - side - places[index][0]) + 'px';
            plates[index].style.top = places[index][1] + 'px';
            plates[index].classList.toggle('is-compact', kind === 'compact');
            // a broad card is as large as the table had room for: the style sheet lays its rows out by --broad, the portrait's side
            plates[index].classList.toggle('is-broad', broad);
            plates[index].style.width = broad ? side + 'px' : '';
            plates[index].style.height = broad ? down + 'px' : '';
            if (broad) plates[index].style.setProperty('--broad', kind + 'px');
            else plates[index].style.removeProperty('--broad');
        }
        if (!broad) stage.style.left = (width - parseInt(stage.style.width, 10) - parseInt(stage.style.left, 10)) + 'px';
        var stageWidth = stage.clientWidth, stageHeight = stage.clientHeight, short = stageHeight < SHORT;
        stage.style.paddingLeft = (inside ? ROW_PILES : 6) + 'px';    // the piles' corner is kept clear (ui/table_view.py, ``content``)
        stage.style.paddingRight = 6 + 'px';
        stage.classList.toggle('is-short', short);
        piles.classList.toggle('is-inside', inside);
        if (inside) {                         // the top left corner of the stage (ui/table_view.py, ``_relayout``): eight columns
            // (the horseshoe's stage stands where it was put: its corner is read off what was set, not off the mirroring)
            piles.style.left = (broad ? stageLeft + 9 : Math.max(0, width - (stage.offsetLeft + stageWidth) + 9)) + 'px';    // short of its last one -- the ninth
            piles.style.top = Math.min(stage.offsetTop + 8, Math.max(0, height - PILES[1])) + 'px';  // is where that column is counted from
        } else {                                                   // the left end of the row, at the top
            piles.style.left = '0px';
            piles.style.top = '0px';
        }
    };

    /** Where the tray stands (ui/page.py, ``SharkPage._place_tray``): over the stage, from its top, while what it holds fits in the
     * stage with its cards whole; else, its cards still whole, at the bottom of the table -- over the foot of the cards of seats
     * that stand in a row along the top, their portraits, names and vigour left seen --; with mini cards (``fitTray``) within the
     * stage where those fit, else at the bottom of the table again.  A stage too small to hold the tray at all gives way to the
     * whole table.  Asked once the tray is drawn -- its height is what it holds -- and whenever the table is laid out again; a
     * phone's column lays the tray out itself (``layoutTable`` clears what was set here). */
    Page.prototype.placeTray = function () {
        var nodes = this.nodes, tray = nodes.tray, table = nodes.table, stage = nodes.stage;
        if (tray.hidden || this.flows() || !table.clientWidth) return;
        var width = table.clientWidth, height = table.clientHeight, stageWidth = stage.clientWidth, stageHeight = stage.clientHeight;
        var gives = stageWidth < TRAY_LEAST[0] || stageHeight < TRAY_LEAST[1];      // the stage gives way to the whole table
        var tall = function (wide) {                       // how tall the tray is at the width ``wide``, when nothing caps it
            tray.style.width = 'min(620px, ' + wide + 'px)';
            tray.style.maxHeight = 'none';
            return tray.offsetHeight;
        };
        var put = function (left, top, wide, most) {
            tray.style.left = left + 'px';
            tray.style.top = top + 'px';
            tray.style.width = 'min(620px, ' + wide + 'px)';
            tray.style.maxHeight = most + 'px';
        };
        var stageLeft = stage.offsetLeft + stageWidth / 2, natural = tall(gives ? width : stageWidth);
        if (!gives && natural <= stageHeight) return put(stageLeft, stage.offsetTop, stageWidth, stageHeight);
        natural = tall(width);
        if (natural <= height) return put(width / 2, height - natural, width, natural);
        put(gives ? width / 2 : stageLeft, gives ? 0 : stage.offsetTop, gives ? width : stageWidth, gives ? height : stageHeight);
    };

    /** The size the cards of the hand are drawn at (``HandView._measure`` of ui/hand.py): side by side, whole, at the largest of
     * ``HAND_WHOLE`` whose cards all fit the room between two cards' side margins; where none does, the largest, overlapped.  On a
     * phone the hand is a single compact row of ``phone`` (74 x 104) cards.  ``tall`` is the height of the page: from ``WIDE_LEAST``
     * on, the wide card stands first among the whole sizes. */
    Page.prototype.handSize = function (count, width, kept, tall) {
        if (this.flows()) return 'phone';
        kept = kept || 0;
        var sizes = tall >= WIDE_LEAST ? [WIDE].concat(HAND_WHOLE) : HAND_WHOLE;
        var room = Math.max(width, 200) - 2 * HAND_SIDE, plain = count - kept;
        // the cards kept whole (those of mine on loan, the last of the row) take their room first: a whole card each, the gap
        // before them included (``HandView._measure`` of ui/hand.py takes ``kept`` as its third number)
        function side(name) {
            var card = CARD_SIZES[name][0];
            return kept * card + Math.max(kept - 1, 0) * HAND_GAP + (kept ? LOAN_GAP : 0);
        }
        function whole(name) {                        // the cards of the hand side by side, whole, and the loans after them
            return plain <= 1 && !kept || plain * CARD_SIZES[name][0] <= room - side(name);
        }
        function strips(name) {                      // ... or each showing HAND_LEAST, and the loans after them
            var span = plain ? (plain - 1) * HAND_LEAST + CARD_SIZES[name][0] : -LOAN_GAP;
            return span + side(name) <= room;
        }
        function readableAt(name, least) {            // ... or each showing ``least``, and the loans after them
            var span = plain > 1 ? (plain - 1) * least + CARD_SIZES[name][0] : (plain ? CARD_SIZES[name][0] : -LOAN_GAP);
            return span + side(name) <= room;
        }
        function readable(name) {
            return readableAt(name, HAND_READABLE);
        }
        var size = sizes.filter(whole)[0];
        // the hand keeps the largest card of its page, one card under the next, where they do not all stand side by side at it (2026-12-20,
        // the user's word: 和牌桌上的对齐): a card of the hand is as large as a card of the table (``stageSize``, ``stageLeast``) -- the
        // wide card on a page that has it, the hand card on any other
        var keep = sizes[0], keepLeast = keep === WIDE ? WIDE_READABLE : HAND_READABLE;
        if (size !== keep && readableAt(keep, keepLeast)) size = keep;
        // the hand goes down a size for the cards on loan (``HandView._measure`` of ui/hand.py): as long as it can be read
        if (!size && kept) size = HAND_SHRUNK.filter(readable)[0];
        if (!size) size = kept ? HAND_SHRUNK.filter(strips)[0] || HAND_SHRUNK[HAND_SHRUNK.length - 1] : sizes[0];
        return size;
    };

    /** How far one card on loan stands from the next in a hand ``width`` wide with ``kept`` of them after the cards of the hand and the gap
     * before them, which take ``before`` (nothing where the hand is empty; ``HandView._loan_step`` of ui/hand.py): a whole card and
     * ``HAND_GAP`` while they all fit; less -- never under the least -- where more are on loan than the room holds. */
    Page.prototype.loanStep = function (kept, width, before, cardWidth) {
        if (kept <= 1) return cardWidth + HAND_GAP;
        return Math.min(cardWidth + HAND_GAP, Math.max(HAND_LEAST, (Math.max(width, 200) - 2 * HAND_SIDE - before - cardWidth) / (kept - 1)));
    };

    /** Single-row phone hand layout (2026-12-13): places ``plain`` hand cards followed by ``kept`` loaned cards (separated by
     * ``PHONE_LOAN_GAP``) in one horizontal row of ``cardWidth`` cards.  Every card stands whole and centred while all fit;
     * otherwise hand cards overlap down to ``least`` (40 px touch strip), keeping loans whole while they fit and overlapping loans
     * down to ``least`` only when needed.  Where the row at ``least`` still exceeds ``width`` (very large hands), it starts at
     * ``PHONE_HAND_SIDE`` and scrolls horizontally inside ``.sk-hand`` -- never wrapping to a second row and never shrinking a
     * card's exposed strip under ``least``. */
    function phoneHandLayout(plain, kept, width, cardWidth, least) {
        cardWidth = cardWidth || PHONE_CARD[0];
        least = least || PHONE_HAND_LEAST;
        var count = plain + kept;
        if (!count) return {lefts: [], reveals: [], span: 0};
        var room = Math.max(width, 160) - 2 * PHONE_HAND_SIDE;
        var gap = PHONE_HAND_GAP, bridge = plain && kept ? PHONE_LOAN_GAP : 0;
        var plainWhole = plain ? (plain - 1) * (cardWidth + gap) + cardWidth : 0;
        var keptWhole = kept ? (kept - 1) * (cardWidth + gap) + cardWidth : 0;
        var plainStep = cardWidth + gap, loanStep = cardWidth + gap;
        if (plainWhole + bridge + keptWhole > room) {
            if (plain > 1) {
                plainStep = Math.min(cardWidth + gap, Math.max(least, (room - bridge - keptWhole - cardWidth) / (plain - 1)));
            }
            var plainNow = plain ? (plain - 1) * plainStep + cardWidth : 0;
            if (kept > 1 && plainNow + bridge + keptWhole > room) {
                loanStep = Math.min(cardWidth + gap, Math.max(least, (room - plainNow - bridge - cardWidth) / (kept - 1)));
            }
        }
        var plainSpan = plain ? (plain - 1) * plainStep + cardWidth : 0;
        var keptSpan = kept ? (kept - 1) * loanStep + cardWidth : 0;
        var span = plainSpan + bridge + keptSpan;
        var start = span <= room ? Math.round((width - span) / 2) : PHONE_HAND_SIDE;
        var lefts = [], reveals = [], index;
        for (index = 0; index < plain; index += 1) {
            lefts.push(start + Math.round(index * plainStep));
            reveals.push(index < plain - 1 && plainStep < cardWidth ? Math.round(plainStep) : 0);
        }
        var loanStart = plain ? start + Math.round(plainSpan) + bridge : start;
        for (index = 0; index < kept; index += 1) {
            lefts.push(loanStart + Math.round(index * loanStep));
            reveals.push(index < kept - 1 && loanStep < cardWidth ? Math.round(loanStep) : 0);
        }
        return {lefts: lefts, reveals: reveals, span: Math.round(span)};
    }

    /** The cards of the hand in a row under the table (``HandView._relayout`` of ui/hand.py): side by side, whole, with ``HAND_GAP``
     * between them, as long as they fit -- at a smaller size where they fit so (``handSize``) --; a hand too long for the room at
     * any size is overlapped at the full size, each card under the next, and each is told how much of it is seen (``placeFace``) --
     * never less than ``--sk-hand-least``.  On a phone the hand is always one compact row of ``phone`` (74 x 104) cards with loans
     * at its right end (``phoneHandLayout``), scrolling horizontally inside ``.sk-hand`` only for very large hands.  The row is
     * centred; a card that is chosen stands raised out of it. */
    Page.prototype.layoutHand = function () {
        var holder = this.nodes.hand, cards = holder.children, count = cards.length;
        var flows = this.flows();
        if (!count) {
            holder.style.height = flows ? PHONE_HAND_HEIGHT + 'px' : '';
            this.fitWords();
            return;
        }
        var style = root.getComputedStyle(holder);
        var least = parseFloat(style.getPropertyValue('--sk-hand-least')) || (flows ? PHONE_HAND_LEAST : 4);
        var kept = Math.min(count, Number(holder.dataset.kept) || 0), plain = count - kept;
        if (flows) {
            var phoneWidth = holder.clientWidth || 280, phoneSide = PHONE_CARD;
            var placed = phoneHandLayout(plain, kept, phoneWidth, phoneSide[0], least);
            holder.style.height = PHONE_HAND_HEIGHT + 'px';
            for (var pIndex = 0; pIndex < count; pIndex += 1) {
                var pNode = cards[pIndex], pReveal = placed.reveals[pIndex];
                pNode.style.left = placed.lefts[pIndex] + 'px';
                pNode.style.top = (PHONE_HAND_HEIGHT - PHONE_HAND_BOTTOM - phoneSide[1]
                                   - (pNode.classList.contains('is-chosen') ? PHONE_HAND_RAISED : 0)) + 'px';
                pNode.style.marginRight = pIndex === count - 1 ? PHONE_HAND_SIDE + 'px' : '';
                pNode.dataset.reveal = pReveal ? String(pReveal) : '';
                var showReveal = pReveal && !pNode.classList.contains('is-hovered') ? pReveal : 0;
                if (pNode.skCard && (pNode.skReveal !== showReveal || pNode.skSize !== 'phone')) {
                    if (pNode.skSize !== 'phone') sizeCard(pNode, 'phone');
                    placeFace(pNode, pNode.skCard, 'phone', showReveal, this.client);
                }
            }
            this.fitWords(holder);
            return;
        }
        // the last ``kept`` cards are those of mine on loan (``dataset.kept`` of the holder, said when it was drawn): on a desk
        // whole, a whole card apart, after a wider gap, at the right of the hand's row -- they take their room first
        var width = Math.max(holder.clientWidth, 200);
        var size = this.handSize(count, width, kept, this.element.clientHeight);
        var cardWidth = CARD_SIZES[size][0], cardHeight = CARD_SIZES[size][1];
        // the row the cards stand in: 176 with a card of 146, the wide card's own where it stands (``WIDE_HEIGHT``), and how far
        // the next row stands under it (``--sk-hand-row`` of shark.css, 4 more)
        var wide = size === WIDE,
            handHeight = wide ? WIDE_HEIGHT : HAND_HEIGHT,
            rowHeight = wide ? WIDE_ROW : parseFloat(style.getPropertyValue('--sk-hand-row')) || HAND_HEIGHT;
        var side = kept ? kept * cardWidth + (kept - 1) * HAND_GAP + LOAN_GAP : 0, room = width - side;
        var step = plain <= 1 ? cardWidth + HAND_GAP
            : Math.min(cardWidth + HAND_GAP, Math.max(least, (room - 2 * HAND_SIDE - cardWidth) / (plain - 1)));
        // how far one card on loan stands from the next (``HandView._loan_step`` of ui/hand.py): where more are on loan than the room
        // holds, even at the size ``handSize`` had left, they stand closer together, and the whole row is centred with them so
        var plainSpan = plain ? (plain - 1) * step + cardWidth : 0, loanStep = this.loanStep(kept, width, plain ? plainSpan + LOAN_GAP : 0, cardWidth);
        if (kept > 1) {
            side = cardWidth + (kept - 1) * loanStep + LOAN_GAP;
            room = width - side;
        }
        var perRow = Math.max(1, Math.floor((room - 2 * HAND_SIDE - cardWidth) / step) + 1);
        var rows = Math.ceil(Math.max(plain, 1) / perRow);
        holder.style.height = ((rows - 1) * rowHeight + handHeight) + 'px';
        for (var index = 0; index < plain; index += 1) {
            var row = Math.floor(index / perRow), inRow = index - row * perRow, inThis = Math.min(perRow, plain - row * perRow);
            var left = Math.round((room - (cardWidth + step * (inThis - 1))) / 2);
            cards[index].style.left = Math.max(HAND_SIDE, left + Math.round(inRow * step)) + 'px';
            cards[index].style.top = (row * rowHeight + handHeight - HAND_BOTTOM - cardHeight
                                      - (cards[index].classList.contains('is-chosen') ? HAND_RAISED : 0)) + 'px';
            cards[index].style.marginRight = '';
            var over = inRow < inThis - 1 && step < cardWidth;   // the next card lies over this one (a whole one does not)
            var reveal = over && !cards[index].classList.contains('is-hovered') ? step : 0;
            cards[index].dataset.reveal = over ? String(step) : '';
            // a card the next one lies over is drawn for how much of it is seen: nothing it writes goes under that card
            // (one the mouse rests on shows its whole face meanwhile); one made another size is drawn anew
            if (cards[index].skCard && (cards[index].skReveal !== reveal || cards[index].skSize !== size)) {
                if (cards[index].skSize !== size) sizeCard(cards[index], size);
                placeFace(cards[index], cards[index].skCard, size, reveal, this.client);
            }
        }
        var end = plain ? parseFloat(cards[plain - 1].style.left) + cardWidth + LOAN_GAP : Math.round((width - (side - LOAN_GAP)) / 2);
        var loanRow = rows - 1;                           // the row of the last card of the hand
        for (var loan = 0; loan < kept; loan += 1) {
            var node = cards[plain + loan], loanLeft = end + Math.round(loan * loanStep);
            node.style.left = loanLeft + 'px';
            node.style.top = (loanRow * rowHeight + handHeight - HAND_BOTTOM - cardHeight
                              - (node.classList.contains('is-chosen') ? HAND_RAISED : 0)) + 'px';
            node.style.marginRight = '';
            // a card on loan is laid over by the next only where more are on loan than the room holds whole; it is then drawn for
            // how much of it is seen, as a card of a long hand is
            var laidOver = loanStep < cardWidth && loan < kept - 1, loanReveal = laidOver ? Math.round(loanStep) : 0;
            node.dataset.reveal = laidOver ? String(Math.round(loanStep)) : '';
            if (node.skCard && (node.skReveal !== loanReveal || node.skSize !== size)) {
                if (node.skSize !== size) sizeCard(node, size);
                placeFace(node, node.skCard, size, loanReveal, this.client);
            }
        }
        this.fitWords(holder);
    };

    /** The marks of each plate on the page (``marks_of`` of ui/seat.py): over the foot of its portrait, after the letters of its
     * judgement area, the chips from the left as far as they fit, and where any is left out a last one counting them (``+N``) --
     * the chip that fits last gives way to the count where the foot has no room for both, and nothing is shown where it has no room
     * even for the count.  How wide a word is, the browser says once the plate is on the page. */
    Page.prototype.fitMarks = function () {
        Array.prototype.forEach.call(this.element.querySelectorAll('.sk-plate-foot'), function (foot) {
            // the room the chips have: the foot without the tiles of the judgement area before them
            var marks = foot.querySelector('.sk-plate-marks');
            if (!marks || !foot.clientWidth) return;
            var chips = marks.children, more = chips[chips.length - 1], left = 0, at = 0, index;
            var count = chips.length - 1, room = foot.clientWidth;
            Array.prototype.forEach.call(foot.querySelectorAll('.sk-judge'), function (tile) { room -= tile.getBoundingClientRect().width + MARK_GAP; });
            if (room <= 0) return;
            var width = function (node) { return node.getBoundingClientRect().width; };
            // every chip is shown before any is measured: the foot is fitted again on plates that are already on the page
            // (``resized`` -- the frame after the first model of a game, a window made another size), and a chip that an
            // earlier fitting left out is hidden and has no width -- counted as one that fits, it brought every chip out
            // over the plate's edge (2026-12-11)
            more.hidden = true;
            for (index = 0; index < count; index += 1) chips[index].hidden = false;
            while (at < count && left + width(chips[at]) <= room) {
                left += width(chips[at]) + MARK_GAP;
                at += 1;
            }
            var leftOut = count - at;
            if (leftOut) {
                more.hidden = false;
                more.textContent = '+' + leftOut;
                while (at > 0 && left + MARK_GAP + width(more) > room) {
                    at -= 1;
                    left -= width(chips[at]) + MARK_GAP;
                    leftOut += 1;
                    more.textContent = '+' + leftOut;
                }
                if (at === 0 && left + MARK_GAP + width(more) > room) leftOut = 0;    // no room even for the count: nothing is shown
            }
            for (index = 0; index < count; index += 1) chips[index].hidden = index >= at;
            more.hidden = !leftOut;
        });
    };

    /** The name of a hero on a plate has the font its length allows (ui/seat.py; shark.css says it by the name's length).
     * Where the browser's font is wider than that and the name would be cut short, it has less of a size, a pixel at a time,
     * down to 9 -- no name is ever cut short. */
    Page.prototype.fitNames = function () {
        Array.prototype.forEach.call(this.element.querySelectorAll('.sk-plate-name'), function (name) {
            if (!name.clientWidth) return;
            name.style.fontSize = '';
            var size = parseFloat(root.getComputedStyle(name).fontSize);
            for (var tries = 0; tries < 8 && name.scrollWidth > name.clientWidth && size > 9; tries += 1) {
                size -= 1;
                name.style.fontSize = size + 'px';
            }
        });
    };

    /** After the cards are on the page: what each card writes is measured as the browser laid it out, and made smaller
     * letter by letter until it is inside the card (``CARD_SAFE`` from its edges; in a strip, in what the card over it leaves
     * seen).  ``cardNode`` leaves room by its sums; this holds them where a font is wider than they assumed -- no words
     * touch or cross the border of a card (the user asked for it, 2026-12-11).
     *
     * A card whose picture is the whole front of it writes nothing in a box from its edges: its index stands in the pill of the
     * picture and its name under the pill (``placeInFace``), so for those the box begins where the pill does, and the rank is held
     * across only -- the pill's height it has from ``placeInFace``.  (Until the evening of 2026-12-20 the rank and the name of every
     * such card of the HAND were made smaller here, to 6 px at last, for they stood nearer to the corner than ``CARD_SAFE``: the
     * sign of the suit, a picture, kept its size beside them, and the rank read like a superscript -- the user's word twice that day,
     * 牌面左上角的花色和点数字体加大，目前在手牌区看不清太小了 and 数字还是特别小，像上标一样.  The stage, the piles and the tray
     * never come here, so their cards were right, and the desktop page has no such pass.) */
    Page.prototype.fitWords = function (holder) {
        var nodes = (holder || this.element).querySelectorAll('.sk-card');
        Array.prototype.forEach.call(nodes, function (node) {
            if (!node.offsetWidth) return;
            var unit = node.offsetHeight / 110, box = node.getBoundingClientRect();
            var reveal = parseFloat(node.dataset.reveal) || 0;
            var face = node.classList.contains('has-face') && node.skCard && node.skCard.face ? node.skCard.face.corner : null;
            var x0 = box.left + (face ? face[0] * box.width : CARD_SAFE * unit);
            var x1 = reveal ? box.left + reveal - 2.5 * unit : box.right - CARD_SAFE * unit;
            var y0 = box.top + (face ? face[3] * box.height : CARD_SAFE * unit);
            var y1 = box.bottom - CARD_SAFE * unit;
            ['sk-card-rank', 'sk-card-name', 'sk-card-tag'].forEach(function (kind) {
                var words = node.querySelector('.' + kind);
                if (!words) return;
                var size = parseFloat(words.style.fontSize) || parseFloat(root.getComputedStyle(words).fontSize);
                for (var tries = 0; tries < 24; tries += 1) {
                    var rect = words.getBoundingClientRect();
                    var inside = rect.right <= x1 + 0.5 && rect.left >= x0 - 0.5 && rect.bottom <= y1 + 0.5
                        && (face && kind === 'sk-card-rank' ? true : rect.top >= y0 - 0.5);
                    if (inside || size <= 6) break;
                    size -= 1;
                    words.style.fontSize = size + 'px';
                }
            });
        });
    };

    /** A line of the log as the page shows it (``presenter.log_parts``): its pieces with the sign of a suit where the
     * rules wrote its word; a line without such a note is shown as it is. */
    function logPieces(line) {
        if (!line.parts) return [' ' + line.text];
        return line.parts.map(function (piece) {
            return typeof piece === 'string' ? piece : {suit: piece.suit, rank: piece.rank || ''};
        });
    }

    /** A line of the log in plain words: what a reader of the page's words sees, the same as the desktop page's log
     * (tests/test_shark_client_js.py compares the two). */
    function shownLog(line) {
        if (!line.parts) return line.text;
        return line.parts.map(function (piece) { return typeof piece === 'string' ? piece : signOf(piece.suit) + (piece.rank || ''); }).join('');
    }

    /** The table, the stage or the hand was made another size: all is placed again, and drawn again when what a card
     * or a seat shows depends on it. */
    Page.prototype.resized = function () {
        var client = this.client;
        if (this.inDraw || !client.model || client.screen !== 'game') return;
        this.layoutTable();
        this.placeTray();
        this.layoutHand();
        this.fitLog();
        this.placePeek();
        this.placeInfo();
        this.showRoleMenu();                             // the picker and the settings are placed again as the table is
        this.showSettings();
        if (this.layoutKey() !== this.drawnSize) {
            this.fitMarks();                             // a page shown where nothing had a size (a hidden page of the lobby)
            this.fitNames();
            this.drawn.tray = undefined;                 // the tray is drawn anew: whole cards, or mini where they do not fit
            this.drawn.trayStructure = '';
            this.drawGame();
        }
    };

    Page.prototype.close = function () {
        if (this.watching) this.watching.disconnect();
        fullscreen.forget(this.element);
        if (this.listening) document.removeEventListener('click', this.listening, true);
        this.pressEnd();
        this.infoCancelPress();
        this.infoShut();
        if (this.drag) this.dragEnd(true);
        if (this.swallow) document.removeEventListener('click', this.swallow, true);
        this.element.replaceChildren();
        this.element.classList.remove('sk', 'is-playing', 'has-table', 'has-frames', 'has-font');
        this.element.style.removeProperty('--sk-table-picture');
        this.element.style.removeProperty('--sk-card-back-picture');
        this.element.style.removeProperty('--sk-key-picture');
        this.element.style.removeProperty('--sk-key-gold-picture');
        delete this.element.pokeShark;
    };

    /** Build the page into ``element`` and connect it to ``options.ws`` (the path of the WebSocket).  ``embedded``:
     *  the page is on a page of the lobby (no title of its own); ``leave``: what the button 返回大厅 calls;
     *  ``playing``: what is told (true or false) when a game comes onto the page or goes off it;
     *  ``art``: where the pictures of the theme are given from (``/art/`` of the game's own server by default; the
     *  lobby gives its own); ``sprites``: where the host keeps sprites for the heroes the theme has no portrait of -- the
     *  heroes named after Pokemon, whose pictures stay out of the game's repository --, a path ending in a slash (the lobby
     *  gives ``/assets/pkm/``, the game's own server ``/sprites/`` when it is told a directory).  The handle has the
     *  ``client``, whose state ``PokeShark.read`` reads, and ``close``. */
    function mount(element, options) {
        options = options || {};
        var socket = null, closed = false, heart = null, sentUnheard = 0;
        var client = new Client(function (message) {
            if (socket && socket.readyState === 1) socket.send(JSON.stringify(message));
        }, {embedded: options.embedded, leave: options.leave, store: options.store, clock: options.clock, art: options.art,
            sprites: options.sprites, playing: options.playing});
        if (options.embedded) element.classList.add('sk-embedded');
        var page = new Page(element, client);
        client.changed = function () { page.draw(); };
        if (options.ws) {
            socket = new root.WebSocket(/^\w+:/.test(options.ws) ? options.ws
                : root.location.origin.replace(/^http/, 'ws') + options.ws);
            socket.onmessage = function (event) {
                sentUnheard = 0;                           // something came back: the way is open (``heart``)
                var message = null;
                try {
                    message = JSON.parse(event.data);
                } catch (error) {
                    return;                                // not a message of this page: nothing is done with it
                }
                client.take(message);
            };
            socket.onclose = function () {
                if (heart) { root.clearInterval(heart); heart = null; }
                if (!closed) client.lost();
            };
            // the heartbeat (``HEARTBEAT_MS``): the page says it is still there, the server answers.  Three words sent
            // with nothing heard back -- the way is cut, or the server is gone --, and the page says so (``Client.lost``),
            // instead of standing on a connection nothing crosses either way any more
            heart = root.setInterval(function () {
                if (!socket || socket.readyState !== 1) return;
                if (sentUnheard >= HEARTBEATS_GONE) {
                    if (heart) { root.clearInterval(heart); heart = null; }
                    if (!closed) client.lost();
                    return;
                }
                sentUnheard += 1;
                client.send({v: VERSION, kind: 'ping'});
            }, HEARTBEAT_MS);
        }
        client.touch();
        var handle = {
            element: element, client: client,
            close: function () {
                closed = true;
                if (heart) { root.clearInterval(heart); heart = null; }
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
        mount(document.getElementById('shark'), {ws: document.currentScript.dataset.ws, art: document.currentScript.dataset.art,
              sprites: document.currentScript.dataset.sprites});
    }
})(typeof window !== 'undefined' ? window : globalThis);
