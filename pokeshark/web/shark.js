/* The page of PokeShark in a browser: it draws the model the desktop page draws (tests/shark_views/ are samples
   of it) and answers the server.  Loaded by index.html of this directory when the game runs on its own
   (python serve.py) and by the lobby of Pokemon Battle Env, which finds it at /shark/shark.js and mounts it into
   a page of its own with PokeShark.mount(element, {ws, embedded, leave}).

   Three parts, each without the next: read(), readForm() and readCodex() say what the page shows (nothing here looks at
   an element, and tests/test_shark_client_js.py compares it with what the desktop page shows for the same models);
   Client decides what a click or the clock answers (it talks through the send it is given, and waits with the
   clock it is given); the rest draws a reading into the element and connects the WebSocket.

   The battle's show (2026-12-29, the user's kit PokeShark_BattleFX) is a fourth part of the drawing one, with rules of
   its own: Show reads the model and plays, on two canvases and through WebAudio, only what the rules confirmed -- never
   a guess, never a wait.  tests/test_shark_show.py holds it to the kit, to the data and to whole games.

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
    var ARENA_NOTE = '擂台：这一局的 10 张候选卡从所选武将池抽出，双方轮流选走；暗牌的名字只有选走的人知道。';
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
        view.cancel = true;
        // the key that confirms stands where it has an answer (2026-12-31, the user's word: 在非法操作状态下，直接将
        // 使用键不显示 -- presenter._plan_play)
        view.use = view.useOn;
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
                view.answer = null; view.useOn = false; view.use = false; view.targetable = []; view.targeted = [];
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
                view.answer = null; view.useOn = false; view.use = false; view.targetable = []; view.targeted = [];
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
            view.cancel = true;
            view.use = view.useOn;                                           // the key stands where 确定 answers (presenter._plan_prompt)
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
        view.cancel = true;
        view.use = view.useOn;                                                // the key stands where it answers (presenter._plan_prompt)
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
        var plate = {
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
        // the arena (擂台): the heroes that wait to mount my seat, in the order they mount -- my seat alone has
        // any, and the key is there where some do (an empty one would be a reading of nothing)
        if (seat.bench && seat.bench.length) {
            plate.bench = seat.bench.map(function (hero) {
                return {id: hero.id, name: hero.name, kingdom: hero.kingdom_name, colour: hero.colour,
                        art: artOf(hero), hp: hero.hp, half_heart: !!hero.half_heart};
            });
        }
        return plate;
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
        var arena = !!mode && mode.id === 'arena';      // 擂台: the draft is the game's own (``pickForced`` below)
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
                : [arena ? ARENA_NOTE : DRAWN_NOTE],   // 随机武将 asks the pick; the arena (擂台) deals the candidates from the pool
            // the arena (擂台): its draft is the game's own -- no hero is named (``drawSetup`` hides the list)
            pickForced: arena,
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
        this.show = readShowSettings(this);
        /** The show of the battle (2026-12-29, the FX kit; ``Show`` of the drawing part): its level -- 标准, 沉浸 or 极速
         *  (``FX_MODES``) --, whether the field lives (动态环境), whether a blow shakes the card that took it (受击震动) and
         *  whether the page is muted (静音); kept in the page's store, as the speed is, and nothing of it reaches the server */
        this.fx = null;
        /** The kit of the battle's show as the set-up's form gives it (``presenter.fx_view``): null where the theme has none */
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
        /** The mounting order the player has staged but not confirmed yet (擂台's order phase, ``drawArenaDraft``):
         *  THREE places, each a hero id or null -- a click fills the FIRST FREE place, another click empties THAT
         *  place alone (the user's word of 2026-12-31: the later heroes keep their places, none of them steps
         *  forward); the key that confirms sends the first filled place and the page answers the rest itself as
         *  their requests come.  All null where no order is being placed. */
        this.pendingOrder = [null, null, null];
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
        this.fx = (this.form && this.form.fx) || null;
        if (this.fx && this.fx.r2) this.secondSettings();      // the three ways back to the first round are settings where the second pack is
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
            if (view.draft.kind !== 'arena' || view.draft.phase !== 'order') this.pendingOrder = [null, null, null];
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
            // the staged order answers itself once the key that confirms has sent its first pick (``confirmPick``):
            // every new request of the order that comes while any is staged takes the next one, until the three
            // of the order stand placed
            var order = view.draft.kind === 'arena' ? view.draft : null;
            if (order && order.phase === 'order' && this.pendingOrder.some(function (id) { return id; })) {
                var waiting = requestOf(view);
                if (waiting && waiting.kind === 'pick' && waiting.id !== this.answered) {
                    this.answer({type: 'pick', hero: this.stagedPick()});
                }
            }
            return;
        }
        this.toScreen('game');
        this.pendingOrder = [null, null, null];
        this.warn = '';
        this.choice.sync(view);                  // what was chosen for another request does not stand
        this.note = '';
        this.stop('note');
        // ``stageCards``: what the stage showed, for ``findCard`` -- the model itself keeps the pair now
        // (2026-12-19), so this is a plain copy of what the stage carries
        this.stageCards = view.stage.cards.slice(0, 2);
        this.bubbles = {};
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
        // the arena (擂台) names no hero: its own draft deals them (``engine/draft.py`` ``ArenaDraft``), whatever hero
        // the set-up kept for the other modes -- as the desktop's ``SetupPanel.setup()`` says it
        var arena = chosen.mode === 'arena';
        var setup = {mode: chosen.mode, difficulty: chosen.difficulty, hero: !arena && chosen.hero ? chosen.hero : null,
                     identity: chosen.identity || null, seed: chosen.seed ? chosen.seed : null, pool: pool || null,
                     pick: arena || !chosen.hero};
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
    var WHOLE_TRICKS = ['arrows', 'harvest', 'barbarians', 'peach_garden'];
    /** The tricks that name every seat they are for by rule -- 万箭齐发, 五谷丰登, 南蛮入侵, 桃园结义.  A click on the
     *  card uses one at once (2026-12-31, the user's word): no seat is asked, and none of them has another way
     *  (presenter.WHOLE_TRICKS, _whole_trick). */
    function wholeTrick(model, answer) {
        if (!answer || answer.type !== 'action' || answer.targets) return false;
        var action = model.request.actions.find(function (item) { return item.id === answer.id; }) || null;
        return action !== null && !action.targets.length && action.card !== null && action.card !== undefined
            && WHOLE_TRICKS.indexOf(action.card.kind) >= 0;
    }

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
        if (!sameList(choice.cards, [cardId])) {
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
        // the card stands down already (it was clicked, or let go on the first of two seats): what letting it go on a
        // seat comes to is what a click on that seat comes to from the state as it stands (2027-01-01, the user's word
        // for PENDING 136: 拖到第一人时，和点击第一人应该逻辑效果一样 -- a drop names the second of 借刀杀人's two as a
        // click does, it does not begin again)
        var view = plan(model, trial);
        var seats = view.targetable.map(function (seatId) {
            var other = trial.copy();
            clickSeatRules(model, other, seatId);
            return [seatId, plan(model, other).answer];
        });
        return {card: cardId, table: null, seats: seats};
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
            if (!sameList(choice.cards, [cardId])) cardDown(model, trial, cardId);   // down already: the drop is the seat's click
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
            // the whole tricks are used the moment the card is clicked (2026-12-31, the user's word --
            // presenter.click_card): 使用 would send this very answer
            view = plan(model, choice);
            if (!view.buttons.length && view.answer !== null && wholeTrick(model, view.answer)) {
                return this.cameTo(view.answer);
            }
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

    /** The first hero staged from the server's placed ones onwards (the order's next answer), or null where the
     * three places behind the placed ones stand empty; the place is emptied as the hero leaves. */
    Client.prototype.stagedPick = function () {
        var model = this.model;
        if (!model || !model.draft || model.draft.kind !== 'arena'
            || (model.draft.phase !== 'order') || !model.draft.order) return null;
        var placed = model.draft.order.mine.length;
        for (var at = placed; at < 3; at++) {
            if (this.pendingOrder[at]) {
                var hero = this.pendingOrder[at];
                this.pendingOrder[at] = null;
                return hero;
            }
        }
        return null;
    };

    /** A candidate of the draft was clicked: it is the one the key that confirms sends.  One another seat's pick
     * has taken (the lord's, before the others choose) is not clickable.  In the arena's order phase a click
     * instead puts the hero in the first free slot of the order and another click takes it out again (the user's
     * word of 2026-12-30): nothing is sent until the key that confirms is pressed. */
    Client.prototype.clickCandidate = function (heroId) {
        var model = this.model, request = model && requestOf(model);
        if (!model || !model.draft || !request || request.id === this.answered) return this.cameTo(null);
        if (model.draft.kind === 'arena' && model.draft.phase === 'order') {
            var at = this.pendingOrder.indexOf(heroId);
            if (at >= 0) this.pendingOrder[at] = null;
            else if (request.options.some(function (option) { return option.id === heroId; })) {
                for (var free = model.draft.order.mine.length; free < 3; free++) {
                    if (!this.pendingOrder[free]) { this.pendingOrder[free] = heroId; break; }
                }
            }
            this.touch();
            return;
        }
        if (!request.options.some(function (option) { return option.id === heroId; })) return this.cameTo(null);
        this.pickedHero = this.pickedHero === heroId ? null : heroId;
        this.touch();
    };

    /** The key that confirms of the draft: the hero picked goes to the server.  In the arena's order phase it
     * answers only once the three of the order stand in it, and sends the first staged one -- the rest go out
     * by themselves as their requests come (``gotTable``). */
    Client.prototype.confirmPick = function () {
        var model = this.model;
        if (!model || !model.draft) return;
        if (model.draft.kind === 'arena' && model.draft.phase === 'order') {
            var sent = this.stagedPick();
            if (!sent) return;
            this.answer({type: 'pick', hero: sent});
            return;
        }
        var hero = this.pickedHero;
        if (!hero) return;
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

    /** The settings of the show as the page kept them (``Client.show``): its level and the three switches, each what it
     *  was where nothing was kept. */
    function readShowSettings(client) {
        var mode = String(client.read('show_mode', 'standard')), kept = {mode: FX_MODES.indexOf(mode) >= 0 ? mode : 'standard'};
        ['ambient', 'shake', 'mute'].forEach(function (key) {
            kept[key] = String(client.read('show_' + key, key === 'mute' ? '0' : '1')) === '1';
        });
        return kept;
    }

    /** Where the theme has the second pack (``form.fx.r2``): the four ways back to the first round -- the field, the hazards and auras
     *  of the seats, the duel's hot-blood state, the iron chain -- are settings of the show too, kept like the rest and on where nothing
     *  was kept.  Known once the form is: they are read then, each once (what the page kept stands while it lives). */
    Client.prototype.secondSettings = function () {
        ['field2', 'seats2', 'duel2', 'chain2'].forEach(function (key) {
            if (!(key in this.show)) this.show[key] = String(this.read('show_' + key, '1')) === '1';
        }, this);
    };

    Client.prototype.setShow = function (key, value) {
        /** Keep one of the show's settings (``mode``: one of ``FX_MODES``; ``ambient``, ``shake``, ``mute``: true or false) and
         *  draw the page by it. */
        if (!(key in this.show)) return;
        if (key === 'mode') value = FX_MODES.indexOf(value) >= 0 ? value : 'standard';
        else value = !!value;
        if (this.show[key] === value) return;
        this.show[key] = value;
        this.keep('show_' + key, key === 'mode' ? value : value ? '1' : '0');
        this.touch();
    };


    // -- the battle's show: the FX kit ---------------------------------------------------------------------------------
    //
    // (2026-12-29, the user's kit PokeShark_BattleFX; ``docs/PRESENTER.md``, 战斗演出.)  The game is shown, never driven:
    // nothing here is waited for, a cue is held as long as the page always held it, and the state of the game is on the page
    // the moment its model comes.  What the show does is read off what the model says -- the cue of the stage (which card was
    // used, by whom and on whom; a blow and how much was lost; a 无懈可击; a card put on; a judgement), the lines of the log that
    // came with it, and what changed in every seat since the model before (vigour, life, armour, the card turned over, what it
    // holds) -- and only what the rules confirmed is shown: a card that was used is shown flying to the stage with its way lit,
    // and the cut, the dodge or the shield that says how it came out is drawn when the engine says so, never before.
    //
    // Three layers, as the design has them: a canvas BEHIND the seats' cards (``FieldFx``: the field's pattern, the weather and
    // the terrain while the pack 万象天境 has them, the quiet life of the table), the seats' cards themselves (``Show.act``: a
    // lunge, a recoil, a side-step, the breathing of a sprite, the pulse of a seat near its end), and a canvas OVER the table
    // and my own card (``BattleFx``: the kit's 29 atlases and the numbers that rise), with the banner of a skill between them
    // (``Show.banner``).  The sounds are the kit's twelve (``FxSounds``), let out by the first touch on the page.
    //
    // What is played for what is said in three tables by identifier, never by a word -- a card by the id of its kind
    // (``CARD_FX``), a skill by its short id (``SKILL_FX``), a hero by its id (``HERO_FX``) -- and the kit itself comes with the
    // set-up's form (``form.fx``, ``presenter.fx_view``): a theme that has none shows the game as it did before that day.

    var FX_MODES = ['standard', 'cinematic', 'fast'];
    /* the three levels of the show: 标准 the body of it; 沉浸 all of it, larger; 极速 only what says how an action came out
     * -- the number of a blow, the word of a dodge kept from it, a recovery -- standing still and gone in a moment, with
     * the sounds and nothing else that moves (the design's 10) */
    var FX_MODE_WORDS = {standard: '标准', cinematic: '沉浸', fast: '极速'};
    var FX_FIRST = '长按「速度」键打开演出设置：标准 / 沉浸 / 极速、动态环境、受击震动、静音（电脑上也可右键）';
    var FX_FIRST_PHONE = '长按「速度」键打开演出设置';
    /* short: on a phone held sideways (640 x 360) the longer sentence stood over the caption of the stage */
    /* the same word for a phone, where there is no other button of a mouse */
    var SHOW_HINT = '；长按或右键：演出的设置（档次、动态环境、震动、静音）';
    /* what the key of the speed says of the show's settings, after the speed (where the theme has the kit) */
    /* said once, under the line above the table, on the first game a page shows (kept in the page's store): where the
     * settings of the show are */
    var FX_HOLD = 450;
    /* how long the key of the speed must be held down for its settings to open */
    var FX_JOBS_MOST = 12, FX_WAIT = 250;
    /* at most so many short animations at once on the canvas over the table: the oldest gives way; and how long one waits
     * for its atlas before it is dropped and counted -- in real time, at every speed (a file is fetched in real time) */
    var FX_FAULTS_SAID = 3;
    /* how many frames given up (``Show.paint``) are said in the console: the rest are counted only */
    var FX_PARTICLES_MOST = 100, FX_PARTICLES_LOW = 40;
    /* how many particles a layer of the field has at most, and how many on a page that is short of power */
    var FX_PRELOAD = ['slash', 'dodge', 'heal', 'impact'];
    /* asked for as soon as the kit is known; every other atlas when something is first played with it */
    var FX_IMAGES_LOW = 12;
    /* of the second pack's pictures the FIELD keeps decoded on a page short of power, those of what stands aside (the floor) */
    var FX_FIELD_PICTURES_LOW = 4;
    /* atlases kept decoded on a page that is short of power (about 3 MiB each); all of them elsewhere */
    var FX_SIZE_MOST = 230, FX_SIZE_LEAST = 64, FX_SIZE_SHARE = 0.5, FX_SIZE_PLATE = 1.75;
    /* an effect is drawn about half the short side of the field -- 160 to 230 px on a desk, never under 64 on a phone --,
     * and at most so many times the long side of the card it is played on */
    var FX_MINE_ROOM = 48;
    /* how far the field anything is drawn in goes round my own card, which stands in the console under the table */
    var FX_ARC_LEAST = 20, FX_ARC_MOST = 60, FX_ARC_SHARE = 0.12;
    /* a travelling effect rises along a curve: a twelfth of the way, between these */
    var FX_RISE = 42, FX_RISE_MS = 600, FX_TEXT_FIELD = 230, FX_TEXT_LEAST = 14;
    var FX_WORD_ROOM = 14;
    /* the room a number needs beside the picture it rises next to (half of a small one, and a little): where the table has
     * less of it on that side, the number rises on the other */
    /* how far a number rises and how long it stands; the size of an effect on a desk's field, which the design's own sizes of
 * the numbers are for (they shrink with the field and with the card, as an effect does), and the least they keep */
    var FX_LUNGE_MS = 240, FX_RECOIL_MS = 220, FX_DODGE_MS = 300, FX_RECOVER_MS = 450, FX_FAINT_MS = 650, FX_FLIP_MS = 300;
    /* how long each motion of a seat's card takes at speed 1 (the design's 4) */
    var FX_COOL = 70, FX_VOICES = 6;
    var FX_DODGE_R2 = 360, FX_DODGE_TOP = 95, FX_DODGE_BACK = 220, FX_DODGE_GHOST = 0.34, FX_DODGE_FADED = 0.18, FX_DODGE_SEEN = 0.5,
        FX_DODGE_REACH = 24, FX_DODGE_SHARE = 0.24, FX_QUIVER_MS = 180, FX_QUIVER_PX = 3;
    /* the dodge of the second round (the spec's 3.3): 360 ms; aside as far as it goes by 95 and 40 % of the way back by 220; the
     * picture half-seen at the extreme; its afterimage 0.34, then 0.18, gone by 220; at most 24 px, a 24th of the picture's
     * width.  The shake of a 决斗's answer: 180 ms, 3 px */
    var FX_CROSS_MS = 650, FX_CROSS_LIFE = 230, FX_CROSS_GAP = 80, FX_CROSS_MOST = 8, FX_CROSS_LEAST = 4, FX_CROSS_SIDE = 0.16;
    var FX_CROSS_COLOUR = '#87ffab', FX_CROSS_RIM = '#0d7233';
    /* the crosses of a recovery (the spec's 3.5): all of them within 650 ms, each 230 ms, 80 ms apart at most; four at least
     * and eight at most; a 16th of the picture's height, 8 px at least and 19 at most */
    var FX_SCRAP_LEAD = 240, FX_SCRAP_FLY = 220, FX_SCRAP_SIZE = 1.35, FX_SCRAP_SPAN = 0.58, FX_SCRAP_OFF = [-0.035, 0.049];
    /* the landing of a card another seat took off one (the spec's 3.1): its copy leaves where it was shown 240 ms after the
     * cue, flies 220 ms, and the burst SHOWS 1.35 times the width of the pile's card.  The first kit's ``shatter`` fills
     * 58 hundredths of its frame at its widest (148 of 256 px, measured on the atlas) and its middle stands 9 px left of and
     * 12.5 px under the frame's own, so the frame is drawn the larger (``FX_SCRAP_SPAN``) and its anchor is moved the other
     * way (``FX_SCRAP_OFF``): the burst breaks over the middle of the pile's card */
    var FX_HOP_MS = 200, FX_AIM_STEP = 120, FX_CHAIN_STEP = 90, FX_CHAIN_IN = 350, FX_CHAIN_LOCK = 500, FX_CHAIN_SHARE = 1.8;
    /* the iron chain of the second round (the spec's 3.2): a blow it carries flies from one victim's picture to the next in
     * 200 ms (160–260); the chains of the card run to its targets 120 ms apart; the locks and the breaks of several seats
     * stand 90 ms apart; the standing chains of a seat come in 350 ms after its lock and are whole by 500, when the lock is
     * over; the lock and the break are drawn 1.8 times the short side of the picture (their ink fills about three quarters of
     * a frame at its most) */
    var CARRIED_LINE = /^连环状态传导此([火雷])伤害至(.+?)。$/, RELEASE_LINE = /^(.+?)解除连环状态。$/,
        CHAIN_LINE = /^(.+?)(?:横置武将牌，进入连环状态|重置武将牌，脱离连环状态)。$/;
    /* how the rules write the chain: a blow carried to the seats named (of fire or of thunder), a group unchained (the
     * others, then the one struck first), a seat chained by the card or let go by it.  They are read to know WHO is meant and
     * in what order the rules did it; whether a seat is chained is what its states say */
    var CARRIED_AS = {火: 'fire', 雷: 'thunder'};
    var FX_ARC = '#a9c6ff', FX_KIND = {fire: '#ffb46a', thunder: '#a9c6ff'};
    /* the colours of a flash of lightning and of the light on the one a carried blow starts from */
    /* the least time between two sounds of a kind, and how many sound at once at most */
    var FX_VICTORY = 2250;
    /* how long the end of a game that is won is held back for its show at speed 1: the victory's delay (650) and its
     * length (1400) on the show's clock -- which runs at 0.6 for a moment after the last foe falls (the design's 8) -- and
     * a breath after it */
    var FX_WATCH = 90;
    /* frames a step of the page's quality is judged over (by the middle one of them: one long frame decides nothing) */
    var FX_WATCH_LEAST = 12, FX_WATCH_MS = 1500;
    /* where the second round's field is drawn a window is over sooner: its frames have taken this long and are at least so many (a page at
       seven frames a second must not wait twelve seconds for every step of the ladder; one long frame still decides nothing) */
    var FX_STEPS = 4;
    /* how far a page steps the second round's field down when its frames come late or its show costs more than a frame's budget (the spec's
       4.2: 低配依次关闭虚化与尘团、降低前景密度、降低远景密度、静态化循环): 1 no cloud of dust of a sandstorm (nothing is drawn blurred on
       this page), 2 half the room in the air, 3 half the room on the ground and three fifths of a terrain's own life, 4 what loops stands
       still; a page short of power from the start begins at 1 */
    var FX_FRAME_BUDGET = 8;
    /* what a frame of the show's own may cost at most (ms; the spec's 4.2: 8 ms 作为演出代码单帧执行预算): a window of frames whose middle
       one cost more takes the page one step down the ladder, were its frames on time */
    var FX_CALM = 5, FX_CALM_MOST = 80;
    /* how many windows of frames in a row, come on time and costing little, take the page one step up again: five after a quiet start, twice
       as many after every fall (at most eighty: a page on the edge of its budget does not swing between two steps), halved once a step up held */
    var FX_CANVAS_MOST = 4194304;
    /* the pixels a canvas is drawn on at most where the theme has the second pack (4096 by 1024: 16 MiB a canvas), whatever the device's density */
    var FX_FONT = '"Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "Noto Sans SC", "Source Han Sans SC", "WenQuanYi Micro Hei", sans-serif';
    var FX_DAMAGE = '#ff9876', FX_RECOVERED = '#afea99', FX_SHIELD = '#84c9ff', FX_MISSED = '#d3d6cc', FX_OUTLINE = '#152720';
    var FX_GOLD = '#e9cb84', FX_LINK = 'rgba(214, 184, 121, 0.6)';
    /* the colours of what is drawn over the table (the design's 1.1): damage, recovery, a shield, a miss, gold, a chain */
    var FX_SOUNDS = {card_select: 0.2, card_move: 0.2, slash: 0.35, impact: 0.45, fire: 0.35, thunder: 0.35, dodge: 0.3, heal: 0.3,
                     shield: 0.3, equip: 0.25, shatter: 0.25, awaken: 0.4, chain_lock: 0.3, chain_break: 0.3, duel_ignite: 0.3};
    /* the volume each of the kit's sounds is played at (the design's 9) */
    var KILLS = ['sha', 'sha_fire', 'sha_thunder'];
    /* every kind of 杀 */
    var KILL_NATURE = {sha_fire: 'fire', sha_thunder: 'thunder', fire_attack: 'fire'};
    /* the blows that are of fire or of thunder, and what they look like */
    var NATURE_WORDS = {fire: '火属性', thunder: '雷属性'};
    /* how the rules' own sentence of a blow says what it is besides ordinary (``NATURES`` of the engine): the sentence is
     * what decides -- a 闪电 striking at its judgement, a plain 杀 a skill made fire --, the card only where it is silent */
    var DODGEABLE = ['sha', 'sha_fire', 'sha_thunder', 'arrows'];
    /* the cards a seat gets out of with a 闪 */
    var GUARDED = ['sha', 'sha_fire', 'sha_thunder', 'duel', 'arrows', 'barbarians'];
    /* the cards whose target comes out of it hurt, dodging or kept from it: a target that is none of these was kept from
     * it (仁王盾, 藤甲, a 无懈可击, a skill) */
    var PREVENT_WORDS = ['无效', '防止'], RESTORED = '恢复';
    /* what the rules write when a card did nothing to its target, and what the cue of a 无懈可击 says when it answers a
     * 无懈可击 (the trick is on again) */
    var MISSION_DONE = '使命成功';
    /* how the rules' own line of a mission says it settled in success (its failure says 使命失败) */
    var CARD_FX = {
        // -- the basic cards (the design's 3.1)
        sha: {cut: true},
        sha_fire: {cut: true},
        sha_thunder: {cut: true},
        tao: {sound: 'heal'},
        // a 桃 shows no ring while it is declared (the second round): the crosses and the number are where its vigour
        // really comes back (``recovered``)
        jiu: {self: 'fury', tipsy: true},
        // -- the tricks (3.2)
        duel: {duel: true},
        arrows: {volley: 'arrows'},
        barbarians: {wave: 'wave'},
        peach_garden: {centre: 'flower'},
        draw_two: {self: 'card_summon'},
        harvest: {centre: 'card_summon'},
        lightning: {landed: 'fog'},
        indulgence: {landed: 'moon', mist: true},
        bingliang: {landed: 'seal', link: true},
        iron_chain: {aim: true},
        // 铁索连环: the first round's short chain runs from the one who used it to every seat it is for (``aimed``); the lock,
        // the standing chains, the conduction and the break are told by the rules (the second round's 3.2)
        borrow_sword: {mark: 'seal'},
        fire_attack: {cut: true},
        // 过河拆桥 plays nothing where its card was taken from (until the second round the card broke on the seat): the card
        // stands beside the trick on the stage, and where it lies now is the pile's to say (``Show.scrapped``)
        dismantle: {},
        steal: {atEffect: 'pull'},
        defog: {centre: 'wind'},
        rapid_spin: {self: 'wind'},
        // 治愈铃声, a trick since 2027-01-03 (an aura until then, ``flower`` over the seat it stood on): the same flower
        // once over the seat the bell is for; what it takes off that seat goes as 除雾's does (``Show.cleared``)
        heal_bell: {mark: 'flower'},
        // 替身 has no show of its own (2027-01-03): the general sign of a trick
        substitute: {centre: 'card_summon'},
        // -- the environments (the design's 6): the weather and the terrain stand on the canvas behind the cards; a hazard
        // and an aura over one seat
        sunny_day: {weather: true}, rain_dance: {weather: true}, sandstorm: {weather: true}, snowscape: {weather: true},
        electric_terrain: {terrain: true}, grassy_terrain: {terrain: true}, psychic_terrain: {terrain: true},
        misty_terrain: {terrain: true},
        spikes: {over: 'seal', hazard: true}, stealth_rock: {over: 'seal', hazard: true},
        toxic_spikes: {over: 'seal', hazard: true}, sticky_web: {over: 'fog', hazard: true},
        haze: {over: 'fog', aura: true}, mist: {over: 'fog', aura: true}, safeguard: {over: 'armor', aura: true},
        // the four auras of 2027-01-03 (the user's new texts of the pack): the second pack has no picture of them yet
        // (``SLOT_SHAPE``), and what is played as one comes to stand is the first kit's
        tailwind: {over: 'wind', aura: true}, aqua_ring: {over: 'water', aura: true},
        light_screen: {over: 'armor', aura: true}, reflect: {over: 'armor', aura: true},
        // -- a card that has no show of its own: the general sign of a trick at the middle of the stage
        '*': {centre: 'card_summon'}
    };
    /* what is played for a card, by the id of its kind.  While it is DECLARED (the cue ``play``): ``cut`` a 杀 (what its
     * blow looks like is ``KILL_NATURE``); ``self`` over the seat that used it; ``centre`` at the middle of the stage;
     * ``volley`` what flies from the one who used it to every seat it is for; ``wave`` what spreads from it to each of
     * them; ``mark`` over the first seat it is for (the seal of a 借刀杀人); ``link`` a chain between two of them.  When the
     * rules CONFIRM something: ``landed`` over a seat when a delayed trick comes to lie in its judgement area; ``over``
     * when a hazard (``hazard``) or an aura (``aura``) comes to stand on one; ``atEffect`` when the card it acted on is
     * shown (the cue ``effect``: a 顺手牵羊 draws it away), with ``mist`` a breath of fog beside it; ``weather`` and
     * ``terrain`` the layer they stand on.  And ``tipsy``, the weak glow a 酒 leaves; ``sound``, what is heard when it is
     * used -- or, with ``atEffect``, as it acts */
    var OVER_FX = {};
    /* what is played over a seat when a hazard or an aura comes to stand on it, by the id of its kind (``CARD_FX``) */
    Object.keys(CARD_FX).forEach(function (kind) {
        if (CARD_FX[kind].hazard || CARD_FX[kind].aura) OVER_FX[kind] = CARD_FX[kind].over;
    });
    var SKILL_FX = {
        huiguang: {self: 'flower'}, ganen: {self: 'awaken'}, mingxiang: {self: 'psychic'}, huandang: {self: 'gear'},
        feipan: {self: 'gear'}, dongzhi: {self: 'psychic'}, qianban: {self: 'awaken'}, weixia: {self: 'seal'},
        zhadan: {self: 'leaf'}, shengquan: {self: 'fire'}, jiasu: {self: 'fury'}, yueguang: {self: 'moon'},
        wubu: {self: 'psychic'}, jiepai: {self: 'wave'}, zhangsheng: {self: 'seal'}, mixuan: {self: 'slash'},
        jifeng: {self: 'wind'}
    };
    /* what is played where a skill is set off, by its short id (the design's 5, where the kit names a skill the data has:
     * 辉光 of 雪米 is ``shaymin.huiguang``; 突袭 there is 劈斩司令's, ``bisharp.mixuan``); a skill that is not here has
     * what its kind asks for alone (``Show.skill``) */
    var HERO_FX = {
        infernape: {sparks: '#ffab6b'}, blaziken: {sparks: '#ffab6b'},
        medicham: {before: 'psychic'}, clefable: {before: 'psychic'},
        shaymin: {flight: 'leaf', alpha: 0.5}, exeggutor: {flight: 'leaf'},
        greninja: {before: 'dodge', flight: 'water'}, landorus: {flight: 'wave'}
    };
    /* how a hero's own plain 杀 looks (the design's 4: a character's way, never what the damage is -- a fire 杀 is fire for
     * everybody): ``sparks`` the colour of a few sparks where it lands; ``before`` what is played over the hero first;
     * ``flight`` what flies to the target instead of the slashes, at ``alpha`` of its own */
    var WEATHER_FX = {sunny_day: 'sun', rain_dance: 'rain', sandstorm: 'sand', snowscape: 'snow', sunny: 'sun', rainy: 'rain'};
    var TERRAIN_FX = {electric_terrain: 'electric', grassy_terrain: 'grass', psychic_terrain: 'psychic', misty_terrain: 'mist'};
    /* the weathers and the terrains by the id of their card (a weather a skill sets: ``sunny``, ``rainy``) and the texture
     * of the kit each is drawn with */
    var TINT = {rain: 'rgba(83, 150, 190, 0.05)', sand: 'rgba(196, 165, 107, 0.05)', snow: 'rgba(210, 233, 255, 0.04)',
                sun: 'rgba(232, 189, 106, 0.05)'};
    /* what a weather lays over the whole field, very faint */

    // the canvases

    function FxCanvas(canvas) {
        this.canvas = canvas || null;
        this.ctx = canvas ? canvas.getContext('2d') : null;
        this.box = {left: 0, top: 0, width: 0, height: 0};
        this.dpr = 1;
    }

    /** The canvas as it stands on the page: laid out in CSS pixels and drawn at the device's own density (two at most;
     * one where the page is short of power, ``state.quality``).  Asked at every frame anything is drawn: a page that
     * scrolled or was laid out again is followed. */
    FxCanvas.prototype.fit = function () {
        var box = this.canvas.getBoundingClientRect();
        var dpr = this.state.quality < 1 ? 1 : Math.min(root.devicePixelRatio || 1, 2);
        if (this.kit && this.kit.r2 && box.width * box.height * dpr * dpr > FX_CANVAS_MOST) dpr = Math.max(1, Math.sqrt(FX_CANVAS_MOST / (box.width * box.height)));
        /* where the theme has the second pack a canvas is drawn on at most FX_CANVAS_MOST pixels (the spec's 4.2: 控制 DPR 和画布像素总量) */
        var width = Math.max(1, Math.round(box.width * dpr)), height = Math.max(1, Math.round(box.height * dpr));
        this.box = {left: box.left, top: box.top, width: box.width, height: box.height};
        this.dpr = dpr;
        if (this.canvas.width !== width || this.canvas.height !== height) {
            this.canvas.width = width;
            this.canvas.height = height;
        }
    };

    /** The canvas made empty, and its context turned to CSS pixels. */
    FxCanvas.prototype.begin = function () {
        var context = this.ctx;
        context.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
        context.clearRect(0, 0, this.box.width, this.box.height);
        return context;
    };

    /** A point of the page -- the window's own coordinates, as ``getBoundingClientRect`` gives them -- in the canvas's own.
     * ``where`` may be a function: an anchor that follows the seats' cards wherever the layout puts them.  Null where it
     * names nothing (a card that is not on the page). */
    FxCanvas.prototype.point = function (where) {
        var point = typeof where === 'function' ? where() : where;
        return point ? {x: point.x - this.box.left, y: point.y - this.box.top} : null;
    };

    FxCanvas.prototype.boxOf = function (where) {
        var box = typeof where === 'function' ? where() : where;
        return box && box.width ? {left: box.left - this.box.left, top: box.top - this.box.top, width: box.width, height: box.height} : null;
    };

    /** What the kit says of the atlas ``id``: the first kit's manifest, or the atlases of the second pack (``kit.r2``: the
     * catalog's own fields -- its ``kind`` says whether it plays once, loops, or is the snowflakes' twelve styles --, its
     * ``pivot`` where it is anchored).  An id is had once across the two; null where neither has it. */
    function atlasOf(kit, id) {
        return (kit && (kit.manifest[id] || (kit.r2 && kit.r2.atlases && kit.r2.atlases[id]))) || null;
    }

    /** What the kit says of the texture ``id``: the second pack's alone (the first kit's textures are the field's, had by
     * name: ``FieldFx``). */
    function textureOf(kit, id) {
        return (kit && kit.r2 && kit.r2.textures && kit.r2.textures[id]) || null;
    }

    /** The frame of an atlas at ``elapsed`` ms of it: of one that loops, the turn it is in; of one that plays once, none once it
     * is over (−1).  The snowflakes are no animation: a style is chosen (``variant``), never a frame by time. */
    function frameOf(entry, elapsed, variant) {
        var turn;
        if (entry.kind === 'variants') return Math.max(0, Math.min(entry.frames - 1, Math.floor(variant || 0)));
        if (elapsed < 0 || (!entry.loop && elapsed >= entry.durationMs)) return -1;
        turn = (elapsed / entry.durationMs) % 1;
        return Math.floor(turn * entry.frames) % entry.frames;
    }

    /** The canvas over the table and my own card: the kit's atlases, the numbers that rise and a few strokes of its own
     * (the design's 11). */
    function BattleFx(canvas, kit, base, state) {
        FxCanvas.call(this, canvas);
        this.kit = kit || null;
        this.base = base;
        this.state = state;
        this.jobs = [];
        /* what is being played: each ``{effect | text | stroke, at, from, to, plate, delay, duration, scale, rotation, alpha,
         * tag, start}``; ``start`` -- the moment of the show's clock it begins -- is null until its first frame is drawn (an
         * effect waits for its atlas: it begins when the atlas is there, and is dropped when that takes too long) */
        /* the air of the second round's field (the spec's 4.1), drawn before anything else: the show gives it its way in */
        this.images = {};
        /* the atlases decoded, by id, and the order they were last used in (``keep``) */
        this.order = [];
        this.loading = {};
        this.failed = {};
        this.standing = [];
        /* what is drawn every frame while it stands: the chains over the pictures of the seats that are chained, a copy of a */
        /* picture that moves, the way to a seat I chose */
        this.lost = 0;
        /* how many jobs were dropped for want of room or of their atlas: said by a probe of the page */
    }
    BattleFx.prototype = Object.create(FxCanvas.prototype);
    BattleFx.prototype.constructor = BattleFx;

    BattleFx.prototype.set = function (kit, base) {
        this.kit = kit || null;
        this.base = base;
        this.jobs = [];
        this.images = {};
        this.order = [];
        this.loading = {};
        this.failed = {};
    };

    /** Ask for the atlas of ``id`` if it is not here.  A picture is decoded before its first use (``decode``), read once
     * and kept: on a page that is short of power the least recently used are let go of.  One that cannot be read is not
     * asked for again. */
    BattleFx.prototype.need = function (id) {
        var fx = this, entry = atlasOf(this.kit, id) || textureOf(this.kit, id), image;
        if (!entry || !root.Image) return;
        if (this.images[id]) {
            this.order.splice(this.order.indexOf(id), 1);
            this.order.push(id);
            return;
        }
        if (this.loading[id] || this.failed[id]) return;
        image = new Image();
        this.loading[id] = image;
        image.onerror = function () { delete fx.loading[id]; fx.failed[id] = true; fx.came(); };
        image.src = artUrl(this.base, entry.file);
        if (!image.decode) {
            image.onload = function () { delete fx.loading[id]; fx.keep(id, image); };
            return;
        }
        image.decode().then(function () { delete fx.loading[id]; fx.keep(id, image); },
                            function () { delete fx.loading[id]; fx.failed[id] = true; fx.came(); });
    };

    /** The pictures in use now, which stay (the spec's 4.2: 缓存以当前活跃集合为底线): those of the effects that wait for theirs or are
     *  playing, and those of what stands over the table (``picture`` of a standing entry). */
    BattleFx.prototype.floor = function () {
        var floor = [];
        this.jobs.forEach(function (job) { if (job.effect) floor.push(job.sweep || job.effect); });
        this.standing.forEach(function (one) { if (one.picture) floor.push(one.picture); });
        return floor;
    };

    /** How many different pictures what stands over the table draws -- the resident atlases of the seats' states (the spec's 4.2: 单独记录
     *  常驻角色图集数量). */
    BattleFx.prototype.resident = function () {
        var found = [];
        this.standing.forEach(function (one) { if (one.picture && found.indexOf(one.picture) < 0) found.push(one.picture); });
        return found.length;
    };

    BattleFx.prototype.keep = function (id, image) {
        this.images[id] = image;
        this.order.push(id);
        var most = this.state.low ? FX_IMAGES_LOW : Infinity, floor, at;
        while (this.order.length > most) {
            /* the least recently used picture that nothing uses goes -- never the one that came, which was asked for --; where every
               one is in use all stay (the active set is the floor) */
            floor = this.floor();
            floor.push(id);
            for (at = 0; at < this.order.length && floor.indexOf(this.order[at]) >= 0; at += 1) {}
            if (at >= this.order.length) break;
            delete this.images[this.order.splice(at, 1)[0]];
        }
        this.came();
    };

    /** A picture came, or is known not to come: the show is asked for the frame that draws what waited for it (``onPicture``). */
    BattleFx.prototype.came = function () {
        if (this.onPicture) this.onPicture();
    };

    BattleFx.prototype.preload = function (ids) {
        ids.forEach(this.need, this);
    };

    /** Play the effect ``id`` of the kit (its manifest says its frames, how long it lasts and where it is anchored): at
     * ``at``; or from ``from`` to ``to``, turned along the way and rising a little.  The points are anchors -- functions or
     * points, in the window's coordinates -- and ``plate`` the card it is played on, that it be no larger than that card by
     * ``FX_SIZE_PLATE``; ``rect``, where it is given, is a box (the window's coordinates) each frame is laid over whole
     * instead, as large as it is wide and high (a hazard's strike over a seat's picture: the second round's 5).  ``delay`` and
     * ``duration`` are as many milliseconds as at speed 1.  ``scale`` multiplies the size
     * of it, ``alpha`` its own strength, ``rotation`` turns it (null: along the way); ``tag`` names it, that ``cancel`` may
     * take it back (the show of a trick a 无懈可击 stopped).  Nothing where the kit has no such effect, in 极速, or where the
     * page asked that nothing move. */
    BattleFx.prototype.play = function (id, options) {
        var entry = atlasOf(this.kit, id), job;
        options = options || {};
        if (!entry || this.failed[id] || this.state.reduced || this.state.mode === 'fast') return null;
        job = {effect: id, at: options.at || null, from: options.from || null, to: options.to || null, plate: options.plate || null,
               rect: options.rect || null, delay: options.delay || 0, duration: options.duration || entry.durationMs, scale: options.scale || 1,
               rotation: options.rotation === undefined ? null : options.rotation,
               alpha: options.alpha === undefined ? 1 : options.alpha, tag: options.tag || null, start: null, asked: null,
               sound: options.sound || null};
        /* ``sound``: what is heard as the job's first frame is drawn (a burst that lands when a card reaches the pile), once */
        this.jobs.push(job);
        while (this.jobs.length > FX_JOBS_MOST) {
            this.jobs.shift();
            this.lost += 1;
        }
        this.need(id);
        return job;
    };

    /** A number or a word over ``at``, in ``colour``, rising and going out: a damage with its minus, a recovery with its
     * plus, 无效 for a blow that was kept off.  ``size`` in px; ``scale`` over 1 is what a heavy blow comes out at before
     * it settles.  Where nothing is to move it stands and fades; in 极速, where only this is left of the show, it is gone
     * in a fifth of a second. */
    BattleFx.prototype.popup = function (text, at, options) {
        options = options || {};
        /* the size scales with the field and with the card it is about, as an effect's does (``FX_TEXT_FIELD`` is the
         * effect a desk's field draws, where the design's own sizes hold) */
        var size = Math.max(FX_TEXT_LEAST, Math.round((options.size || 30) * Math.min(1, this.sizeOf(1, options.plate || null) / FX_TEXT_FIELD)));
        var job = {text: String(text), at: at || null, delay: options.delay || 0, duration: options.duration || FX_RISE_MS,
                   size: size, scale: options.scale || 1, colour: options.colour || FX_DAMAGE, tag: options.tag || null, start: null};
        if (this.state.mode === 'fast') job.duration = Math.min(job.duration, 200);
        this.jobs.push(job);
        return job;
    };

    /** Green crosses twinkle over the picture at ``at`` -- ``amount`` is what came back: three and as many, four at least and
     * eight at most --, each its 230 ms, the next 80 ms after the one before at most, all within 650 ms; where each stands
     * comes from ``seed``, that a model drawn again shows them at the same places (``Show.crosses``).  ``plate`` bounds them
     * as it bounds an effect.  Nothing where nothing is to move or in 极速: the number alone says what came back. */
    BattleFx.prototype.twinkle = function (at, options) {
        options = options || {};
        if (!this.kit || this.state.reduced || this.state.mode === 'fast') return null;
        var job = {crosses: Math.max(1, Math.floor(options.amount || 1)), seed: options.seed || 0, at: at || null, plate: options.plate || null,
                   delay: options.delay || 0, duration: options.duration || FX_CROSS_MS, tag: options.tag || null, start: null};
        this.jobs.push(job);
        while (this.jobs.length > FX_JOBS_MOST) {
            this.jobs.shift();
            this.lost += 1;
        }
        return job;
    };

    /** How many crosses a recovery of ``amount`` twinkles: three and as many as came back, four at least and eight at
     * most (the spec's 3.5: ``clamp(3 + delta, 4, 8)``). */
    BattleFx.prototype.crossCount = function (amount) {
        return Math.max(FX_CROSS_LEAST, Math.min(FX_CROSS_MOST, 3 + Math.floor(amount)));
    };

    /** One frame of the crosses: ``elapsed`` ms since they began. */
    BattleFx.prototype.crosses = function (context, job, elapsed) {
        var box = this.boxOf(job.at), count = this.crossCount(job.crosses), step = Math.min(FX_CROSS_GAP, 420 / (count - 1)), side, part, u, v, x, y, k;
        if (!box) return;
        side = Math.max(8, Math.min(19, box.height * FX_CROSS_SIDE));
        context.save();
        context.globalCompositeOperation = 'source-over';
        for (var index = 0; index < count; index += 1) {
            part = (elapsed - job.delay - index * step) / FX_CROSS_LIFE;
            if (part < 0 || part > 1) continue;
            u = frac((index * 0.618 + job.seed * 0.373));
            v = frac(index * 0.36 + job.seed * 0.231);
            x = box.left + box.width * (0.18 + 0.64 * u);
            y = box.top + box.height * (0.32 + 0.55 * v - 0.17 * part);
            k = side * (1 + 0.19 * Math.sin(part * 5));
            context.globalAlpha = Math.max(0, Math.min(1, part * 6, (1 - part) * 2.3));
            cross(context, x, y, k, 0.26, FX_CROSS_RIM, 1.5);               // a thin rim of dark green under it
            cross(context, x, y, k, 0.26, FX_CROSS_COLOUR, 0);
        }
        context.restore();
    };

    function cross(context, x, y, k, share, colour, grow) {
        context.fillStyle = colour;
        context.fillRect(x - (k / 2 + grow), y - (k * share / 2 + grow), k + 2 * grow, k * share + 2 * grow);
        context.fillRect(x - (k * share / 2 + grow), y - (k / 2 + grow), k * share + 2 * grow, k + 2 * grow);
    }

    function frac(value) {
        return value - Math.floor(value);
    }

    /** A stroke of the page's own, where the kit has no atlas: ``ring`` (a judgement: a ring round the card turned over,
     * in the colour of what it came out), ``link`` (a chain between two points) or ``sparks`` (a few motes leaving a point
     * one way, ``way`` in radians). */
    BattleFx.prototype.stroke = function (kind, options) {
        options = options || {};
        var job = {stroke: kind, at: options.at || null, from: options.from || null, to: options.to || null, delay: options.delay || 0,
                   duration: options.duration || 500, scale: options.scale || 1, colour: options.colour || null,
                   count: options.count || 10, way: options.way || 0, alpha: options.alpha === undefined ? 1 : options.alpha,
                   tag: options.tag || null, start: null};
        if (!this.kit || this.state.reduced || this.state.mode === 'fast') return null;     // a theme without the kit shows the game as it always did
        this.jobs.push(job);
        return job;
    };

    /** Take back what was played under ``tag`` -- and nothing else: another player's show goes on. */
    BattleFx.prototype.cancel = function (tag) {
        this.jobs = this.jobs.filter(function (job) { return job.tag !== tag; });
    };

    BattleFx.prototype.clear = function () {
        this.jobs = [];
    };

    /** Whether another frame is to be asked for: something is being played, or something that stands moves. */
    BattleFx.prototype.busy = function () {
        return this.jobs.length > 0 || this.standing.some(function (one) { return !one.still; });
    };

    /** How large an effect is drawn (``FX_SIZE_SHARE`` of the field's short side, within ``FX_SIZE_LEAST`` and
     * ``FX_SIZE_MOST``, and by the card it is played on), times ``scale``. */
    BattleFx.prototype.sizeOf = function (scale, plate) {
        var field = this.state.field, side = Math.min(field.width, field.height) || 320;
        var size = Math.min(FX_SIZE_MOST, side * FX_SIZE_SHARE), box = plate ? this.boxOf(plate) : null;
        if (box) size = Math.min(size, Math.max(box.width, box.height) * FX_SIZE_PLATE);
        return Math.max(FX_SIZE_LEAST, size) * scale;
    };

    /** The part of the field anything is drawn in, that nothing stands over the hand, the keys or the log: the table and,
     * where my own card stands in the console under it, that card with ``FX_MINE_ROOM`` round it on every side (an effect
     * played on it is whole, and reaches no further than the empty table above it). */
    BattleFx.prototype.clip = function (context) {
        var field = this.state.field, mine = this.state.mine, box = this.box, room = FX_MINE_ROOM, left, right;
        context.beginPath();
        context.rect(field.left - box.left, field.top - box.top, field.width, field.height);
        if (mine && mine.width && mine.top > field.top + field.height) {
            left = Math.max(field.left, mine.left - room) - box.left;
            right = Math.min(field.left + field.width, mine.left + mine.width + room) - box.left;
            context.rect(left, field.top + field.height - box.top, right - left, mine.top + mine.height + room - field.top - field.height);
        }
        context.clip();
    };

    BattleFx.prototype.draw = function (time) {
        var context, live = [], page = this;
        if (!this.canvas) return;
        this.fit();
        context = this.begin();
        if ((!this.jobs.length && !this.standing.length && !this.air) || !this.state.field.width) return;
        context.save();
        this.clip(context);
        if (this.air) this.air(context, time);
        this.standing.forEach(function (one) { one.draw(context, page, time); });
        /* an atlas is fetched and decoded in REAL time, whatever the speed the page plays at: so an effect waits for its own
         * in real time (``FX_WAIT``), not on the show's clock -- which runs four times as fast at 4× and would have given
         * a lazy atlas a sixteenth of a second */
        var real = root.performance && root.performance.now ? root.performance.now() : Date.now();
        this.jobs.forEach(function (job) {
            if (job.effect && !page.images[job.sweep || job.effect]) {      // a sweep waits for its picture as an effect for its atlas
                /* an effect waits for its atlas, and begins when it comes; one that does not come in ``FX_WAIT`` is
                 * dropped and counted (the kit asks for the common ones before anything is played).  One that has begun and
                 * whose atlas was let go of meanwhile (a page short of memory keeps twelve: ``keep``) ends there: dropped
                 * and counted too, drawn never without its picture, and not asked for again */
                if (job.start !== null) {
                    page.lost += 1;
                    return;
                }
                job.asked = job.asked === null ? real : job.asked;
                if (real - job.asked > FX_WAIT) page.lost += 1;
                else live.push(job);
                return;
            }
            if (job.start === null) job.start = time + job.delay;
            if (time >= job.start + job.duration) return;
            live.push(job);
            if (time < job.start) return;
            if (job.sound) {
                job.sound = null;                   // heard once: as the burst's first frame is drawn
                if (page.onSound) page.onSound(job.effect);
            }
            if (job.text) page.write(context, job, (time - job.start) / job.duration);
            else if (job.stroke) page.sketch(context, job, (time - job.start) / job.duration);
            else if (job.crosses) page.crosses(context, job, time - job.start);
            else if (job.sweep && page.sweep) page.sweep(context, job, time - job.start);      // a sweep is the show's own drawing
            else page.blit(context, job, (time - job.start) / job.duration);
        });
        context.restore();
        this.jobs = live;
    };

    /** One frame of an effect: where it stands on its way (the quadratic curve of the design's 7, up by a twelfth of
     * the way), turned as it goes, in the size of the field; the frame is ``min(11, floor(t * 12))``.  A job with a
     * ``rect`` and no way lays each of its frames over that box, as large as it is wide and high. */
    BattleFx.prototype.blit = function (context, job, t) {
        var entry = atlasOf(this.kit, job.effect), image = this.images[job.effect];
        var from = job.from ? this.point(job.from) : null, to = job.to ? this.point(job.to) : null;
        if (!entry || !image) return;                                      // never a frame without its picture
        var point = job.at ? this.point(job.at) : null, x, y, angle = job.rotation === null ? 0 : job.rotation;
        var laid = job.rect && !from && !to ? this.boxOf(job.rect) : null, size, frame, lift, mx, my, u, wide, high;
        if (from && to) {
            lift = Math.min(FX_ARC_MOST, Math.max(FX_ARC_LEAST, Math.hypot(to.x - from.x, to.y - from.y) * FX_ARC_SHARE));
            mx = (from.x + to.x) / 2;
            /* the crest of the arc stands lift / 2 above the middle of the way: between two seats of the top row, on a
               phone laid wide, that is past the canvas's own top edge and the head of the flight is lost (PENDING 172)
               -- the arc is made as shallow as keeps the crest inside */
            lift = Math.min(lift, Math.max(0, 2 * ((from.y + to.y) / 2 - 6)));
            my = (from.y + to.y) / 2 - lift;
            u = 1 - t;
            x = u * u * from.x + 2 * u * t * mx + t * t * to.x;
            y = u * u * from.y + 2 * u * t * my + t * t * to.y;
            if (job.rotation === null) angle = Math.atan2(u * (my - from.y) + t * (to.y - my), u * (mx - from.x) + t * (to.x - mx));
        } else if (laid) {                                     // over a box of its own: the middle of it
            x = laid.left + laid.width / 2;
            y = laid.top + laid.height / 2;
        } else {
            if (!point) return;
            x = point.x;
            y = point.y;
        }
        size = this.sizeOf(job.scale, job.plate);
        frame = frameOf(entry, t * (job.duration || entry.durationMs), job.variant);
        if (frame < 0) return;
        wide = laid ? laid.width : size;
        high = laid ? laid.height : size;
        context.save();
        context.translate(x, y);
        context.rotate(angle);
        context.globalAlpha = job.alpha;
        context.globalCompositeOperation = entry.blend === 'lighter' ? 'lighter' : 'source-over';
        context.drawImage(image, (frame % entry.columns) * entry.frameWidth, Math.floor(frame / entry.columns) * entry.frameHeight,
                          entry.frameWidth, entry.frameHeight, -(entry.pivot ? entry.pivot[0] : 0.5) * wide, -(entry.pivot ? entry.pivot[1] : 0.5) * high,
                          wide, high);
        context.restore();
    };

    /** One frame of a number: written with a dark rim -- never the colour alone -- 12 px above the middle of the portrait
     * it is about, rising ``FX_RISE`` and going out; where nothing is to move it stands and goes out. */
    BattleFx.prototype.write = function (context, job, t) {
        var point = this.point(job.at), settle = Math.min(1, t * 5), size = job.size, top, start;
        if (!point) return;
        if (job.scale > 1) size = job.size * (1 + (job.scale - 1) * (1 - settle));
        context.save();
        context.font = '700 ' + size.toFixed(1) + 'px ' + this.state.font;
        context.textAlign = 'center';
        context.textBaseline = 'middle';
        context.lineJoin = 'round';
        context.lineWidth = Math.max(3, size * 0.17);
        context.strokeStyle = FX_OUTLINE;
        context.globalAlpha = Math.min(1, (1 - t) * 3);
        /* the number rises ``FX_RISE`` from 12 px above its anchor; where that would begin or end past the top of the field
         * (a seat of the top row of a phone stands at the table's edge, and the anchor of a recovery's number is the top
         * corner of its picture) it begins just inside instead, and rises over what is left to the edge */
        top = this.state.field.top - this.box.top + size / 2 + 2;
        start = Math.max(point.y - 12, top);
        point.y = start - (this.state.reduced ? 0 : Math.max(0, Math.min(FX_RISE, start - top)) * (1 - (1 - t) * (1 - t)));
        context.strokeText(job.text, point.x, point.y);
        context.fillStyle = job.colour;
        context.fillText(job.text, point.x, point.y);
        context.restore();
    };

    BattleFx.prototype.sketch = function (context, job, t) {
        var from = job.from ? this.point(job.from) : null, to = job.to ? this.point(job.to) : null;
        var point = job.at ? this.point(job.at) : null, fade = 1 - t, index, away, reach, life, x, y;
        if (job.stroke === 'sparks' && point) {
            context.save();
            context.globalCompositeOperation = 'lighter';
            context.fillStyle = job.colour || '#ffc180';
            for (index = 0; index < job.count; index += 1) {
                away = job.way + (index / job.count - 0.5) * 2.4;
                reach = (16 + (index * 37) % 26) * job.scale;
                life = Math.min(1, t * (1.4 + (index % 3) * 0.3));
                x = point.x + Math.cos(away) * reach * life;
                y = point.y + Math.sin(away) * reach * life + 26 * life * life;      // they fall as they go out
                context.globalAlpha = fade * 0.9 * job.alpha;
                context.beginPath();
                context.arc(x, y, 1.1 + (index % 3) * 0.6, 0, Math.PI * 2);
                context.fill();
            }
            context.restore();
        } else if (job.stroke === 'ring' && point) {
            context.save();
            context.strokeStyle = job.colour || FX_GOLD;
            context.lineWidth = 2.5;
            context.globalAlpha = Math.min(1, fade * 2.5) * job.alpha;
            context.beginPath();
            var box = job.plate ? this.boxOf(job.plate) : null;
            context.ellipse(point.x, point.y, (box ? box.width / 2 : 52) + 4 + 22 * t, (box ? box.height / 2 : 73) + 4 + 22 * t, 0, 0, Math.PI * 2);
            context.stroke();
            context.restore();
        } else if (job.stroke === 'link' && from && to) {
            this.chain(context, from, to, Math.min(1, t * 4) * Math.min(1, fade * 2.5) * job.alpha, job.colour);
        } else if (job.stroke === 'arc' && from && to) {
            /* a flash of lightning from one picture to the next (the chain's conduction): run in the first quarter of its
             * time, going out in the last */
            this.arc(context, from, to, Math.min(1, t * 4) * Math.min(1, fade * 2.5) * job.alpha, job.colour, Math.floor(t * 8));
        }
    };

    /** A flash of lightning from ``from`` to ``to`` (both in the canvas's coordinates): a jagged line that runs straight on
     * the whole, stepping aside at random -- another step at every ``phase``, that it flickers --, wide and faint under a
     * thin bright one. */
    BattleFx.prototype.arc = function (context, from, to, alpha, colour, phase) {
        var length = Math.hypot(to.x - from.x, to.y - from.y), steps = Math.max(3, Math.round(length / 26)), reach = Math.min(16, length * 0.12);
        var index, share, x, y, aside;
        if (length < 2 || alpha <= 0) return;
        context.save();
        context.globalCompositeOperation = 'lighter';
        context.strokeStyle = colour || FX_ARC;
        context.lineCap = 'round';
        context.lineJoin = 'round';
        for (index = 0; index <= steps; index += 1) {
            share = index / steps;
            x = from.x + (to.x - from.x) * share;
            y = from.y + (to.y - from.y) * share;
            if (index && index < steps) {
                aside = Math.sin(index * 12.9898 + phase * 78.233) * 43758.5453;          // a number of its own per step and phase
                aside = (aside - Math.floor(aside)) * 2 - 1;
                x += -(to.y - from.y) / length * aside * reach;
                y += (to.x - from.x) / length * aside * reach;
            }
            if (index) context.lineTo(x, y);
            else context.moveTo(x, y);
        }
        context.globalAlpha = alpha * 0.35;
        context.lineWidth = 5;
        context.stroke();
        context.globalAlpha = alpha;
        context.lineWidth = 1.6;
        context.stroke();
        context.restore();
    };

    /** A chain from ``from`` to ``to`` (both in the canvas's coordinates): a link every sixteen pixels along a curve that
     * rises a little. */
    BattleFx.prototype.chain = function (context, from, to, alpha, colour) {
        var length = Math.hypot(to.x - from.x, to.y - from.y), mx = (from.x + to.x) / 2;
        var my = (from.y + to.y) / 2 - Math.min(30, length * 0.1), steps = Math.max(2, Math.round(length / 16)), index, t, u, x, y;
        if (length < 2 || alpha <= 0) return;
        context.save();
        context.strokeStyle = colour || FX_LINK;
        context.lineWidth = 1;
        context.globalAlpha = alpha;
        for (index = 0; index <= steps; index += 1) {
            t = index / steps;
            u = 1 - t;
            x = u * u * from.x + 2 * u * t * mx + t * t * to.x;
            y = u * u * from.y + 2 * u * t * my + t * t * to.y;
            context.beginPath();
            context.ellipse(x, y, 5, 2.4, Math.atan2((1 - 2 * t) * (my - from.y) + 2 * t * (to.y - my), (1 - 2 * t) * (mx - from.x) + 2 * t * (to.x - mx)),
                            0, Math.PI * 2);
            context.stroke();
        }
        context.restore();
    };

    /** The canvas behind the seats' cards: the quiet life of the table and, while the pack 万象天境 is on, the weather and
     * the terrain -- two layers of their own, that one is cleared without the other (the design's 6). */
    function FieldFx(canvas, kit, base, state) {
        FxCanvas.call(this, canvas);
        this.kit = kit || null;
        this.base = base;
        this.state = state;
        this.layers = [];
        /* what stands or is going out: ``{slot, kind, texture, at, going?}`` -- ``at`` the moment of the show's clock it
         * came, ``going`` the moment it began to go */
        this.images = {};
        /* the first kit's textures, decoded, by name */
        this.pictures = {};
        /* the second pack's pictures, decoded, by name (kept apart from the first kit's: a ``grass`` is had by both) */
        this.asked = {};
        /* what stands, drawn once into a canvas of its own while nothing changes, and the key of what it holds */
        this.under = null;
        this.underKey = '';
        this.hushed = false;                /* a frame of it threw: nothing is drawn until its layers are set again (``Show.paint``) */
        this.time = 0;
        /* the moment of the show's clock of the frame drawn last */
        this.real = 0;
        /* the time that really passed by that frame: the second round's field keeps time by it -- a game played faster does
         * not make the wind faster (the spec's 4.2) --, the first round's by the show's clock, as it always did */
    }
    FieldFx.prototype = Object.create(FxCanvas.prototype);
    FieldFx.prototype.constructor = FieldFx;

    /** What stands over the table now: ``weather`` and ``terrain``, the ids of their cards (null for none).  What came
     * fades in over 350 ms and what went fades out over 400 (the crossfade of the design's 6). */
    FieldFx.prototype.set = function (weather, terrain) {
        var second = this.second(), page = this, next = [];
        var time = second ? this.real : this.time;                  // each path by its own clock
        /* whether a layer is the one that stands in a slot now: the first round's field knows it by the id of its card; the
         * second round's by what it DRAWS -- a weather a skill sets with the look of the one that stands (a virtual sunny for
         * 大晴天) goes on where that one stood, and neither the picture nor the sound begins again (the spec's 4.1) */
        function stands(layer, slot, kind, texture) {
            return layer.slot === slot && layer.going === undefined && (second ? !!texture && layer.texture === texture : layer.kind === kind);
        }
        this.hushed = false;                // drawn again from this setting on, the field and the air over it
        this.airless = false;
        [['weather', weather], ['terrain', terrain]].forEach(function (one) {
            var texture, was;
            if (!one[1]) return;
            texture = (one[0] === 'weather' ? WEATHER_FX : TERRAIN_FX)[one[1]] || null;
            was = page.layers.find(function (layer) { return stands(layer, one[0], one[1], texture); });
            next.push({slot: one[0], kind: one[1], texture: texture, at: was ? was.at : time});
        });
        this.layers.forEach(function (was) {
            if (was.going === undefined && !next.some(function (one) { return stands(was, one.slot, one.kind, one.texture); })) was.going = time;
        });
        this.layers = next.concat(this.layers.filter(function (was) { return was.going !== undefined && time - was.going < 400; }));
    };

    /** Whether the field lives: the kit is here, the dynamic field is on, the level is not 极速 and the page asked that
     * things may move.  The life of the table and the particles of a weather or a terrain are drawn only then (the design's
     * 10: nothing moves with the dynamic field off, in 极速 or where nothing is to move); what stands -- the texture and the
     * tint -- wherever the dynamic field is on, still; nothing at all where it is off. */
    FieldFx.prototype.alive = function () {
        /* the last step of the ladder too (the spec's 4.2: 静态化循环): what stands is drawn, nothing that loops moves -- the second
           round's field alone; told to keep the first round's, the page has its life as it always did */
        return !!(this.kit && this.state.ambient && this.state.mode !== 'fast' && !this.state.reduced &&
                  ((this.state.step || 0) < FX_STEPS || !this.second()));
    };

    /** Whether another frame is to be asked for: the table's quiet life, or a layer coming or going -- where the field
     * does not live, what stands is drawn once and stays as it is. */
    FieldFx.prototype.busy = function () {
        var time = this.second() ? this.real : this.time;
        if (this.hushed) return false;
        /* the second round's field has no life of its own: a frame is asked for while a weather or a terrain stands and the
         * field lives, or while one comes or goes */
        if (this.second()) {
            return (this.alive() && this.layers.length > 0) ||
                !!(this.state.ambient && this.layers.some(function (one) { return one.going !== undefined || time - one.at < 350; }));
        }
        return this.alive() || !!(this.state.ambient && this.layers.some(function (one) { return one.going !== undefined || time - one.at < 350; }));
    };

    FieldFx.prototype.texture = function (name) {
        var fx = this, entry = this.kit && this.kit.textures[name], image;
        if (!entry || this.images[name] || this.asked[name] || !root.Image) return;
        image = new Image();
        this.asked[name] = true;
        image.onload = function () { fx.images[name] = image; fx.underKey = ''; };
        image.src = artUrl(this.base, entry);
    };

    /** How many of ``most`` particles a layer draws: fewer where the page is short of power or has stepped its show down. */
    FieldFx.prototype.count = function (most) {
        return Math.round(most * (this.state.low ? FX_PARTICLES_LOW / FX_PARTICLES_MOST : 1) * this.state.quality);
    };

    FieldFx.prototype.draw = function (time, passed) {
        var context, alive;
        if (!this.canvas) return;
        this.time = time;
        this.real = passed === undefined ? time : passed;
        if (this.hushed) return;                // a frame of it threw (``Show.paint``): nothing more until its layers are set again
        this.fit();
        if (!this.box.width || !this.box.height) return;
        /* a canvas that has no size on the page -- the table is not shown, or the page was taken off it and a frame was
         * asked for still: nothing is drawn (a ring of the pattern would have been asked for with a radius under zero) */
        context = this.begin();
        this.layers = this.layers.filter(function (one) { return one.going === undefined || time - one.going < 400; });
        if (!this.layers.length && !this.alive()) return;
        if (this.second()) return this.drawSecond(context, this.real);     // the second round's field (the spec's 4), by its own clock
        if (this.state.ambient) this.drawUnder(context, time);
        this.drawLife(context, time);
        alive = this.alive();
        this.layers.forEach(function (one) {
            var fade = one.going === undefined ? 1 : Math.max(0, 1 - (time - one.going) / 400);
            if (alive && fade > 0 && one.texture) (one.slot === 'weather' ? this.drawWeather : this.drawTerrain).call(this, context, one, time, fade);
        }, this);
    };

    /** The texture of what stands, each at half its strength, and the tint of the weather: drawn into a canvas of their
     * own whenever what stands, the size or the crossfade changes, and copied from there each frame. */
    FieldFx.prototype.drawUnder = function (context, time) {
        var page = this, share, alpha;
        var key = JSON.stringify([this.box.width, this.box.height, this.state.quality, this.layers.map(function (one) {
            return [one.slot, one.kind, !!page.images[one.texture], Math.round(Math.min(1, (time - one.at) / 350) * 20) / 20,
                    one.going === undefined ? 1 : Math.round((1 - (time - one.going) / 400) * 20) / 20];
        })]);
        this.layers.forEach(function (one) { if (one.texture) page.texture(one.texture); });
        if (key !== this.underKey) {
            this.underKey = key;
            if (!this.under) this.under = document.createElement('canvas');
            this.under.width = this.canvas.width;
            this.under.height = this.canvas.height;
            var layer = this.under.getContext('2d');
            layer.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
            layer.clearRect(0, 0, this.box.width, this.box.height);
            this.layers.forEach(function (one) {
                var image = page.images[one.texture];
                alpha = Math.min(1, (time - one.at) / 350) * (one.going === undefined ? 1 : 1 - (time - one.going) / 400);
                if (image) {
                    share = Math.max(page.box.width / image.width, page.box.height / image.height);
                    layer.globalAlpha = 0.5 * alpha;
                    layer.drawImage(image, (page.box.width - image.width * share) / 2, (page.box.height - image.height * share) / 2,
                                    image.width * share, image.height * share);
                }
                if (TINT[one.texture]) {
                    layer.globalAlpha = alpha;
                    layer.fillStyle = TINT[one.texture];
                    layer.fillRect(0, 0, page.box.width, page.box.height);
                }
            });
        }
        context.drawImage(this.under, 0, 0, this.box.width, this.box.height);
    };

    /** The middle of the stage in the canvas's coordinates (of the field where the stage is not known): where the
     * pattern and the rings of a terrain stand. */
    FieldFx.prototype.middle = function () {
        var stage = this.state.stage, w = this.box.width, h = this.box.height;
        return stage && stage.width ? {x: stage.left + stage.width / 2 - this.box.left, y: stage.top + stage.height / 2 - this.box.top}
               : {x: w / 2, y: h / 2};
    };

    /** The quiet life of the table (the design's 6): the pattern at its middle turning very slowly, golden dust rising,
     * a thin mist and clouds drifting -- all slower and fainter than anything in front.  Nothing where the page asked that
     * nothing move, in 极速, or with the dynamic field off. */
    FieldFx.prototype.drawLife = function (context, time) {
        if (!this.alive()) return;
        var w = this.box.width, h = this.box.height, side = Math.min(w, h), t = time / 1000, index, x, y, at = this.middle();
        context.save();
        // the pattern: four rings about the middle and a mark every eighth of a turn, a full turn in four minutes
        context.translate(at.x, at.y);
        context.scale(1, 0.6);
        context.rotate(t * 0.026);
        context.strokeStyle = '#b99b48';
        context.lineWidth = 1;
        for (index = 0; index < 4; index += 1) {
            context.globalAlpha = 0.12 - index * 0.014;
            context.beginPath();
            context.arc(0, 0, Math.max(0, side * (0.2 + index * 0.1) + Math.sin(t * 0.7 + index) * 2), 0, Math.PI * 2);
            context.stroke();
        }
        context.globalAlpha = 0.1;
        for (index = 0; index < 8; index += 1) {
            context.rotate(Math.PI / 4);
            context.beginPath();
            context.moveTo(side * 0.2, 0);
            context.lineTo(side * 0.5, 0);
            context.stroke();
        }
        context.restore();
        context.save();
        // golden dust: motes rising slowly, each on its own way
        context.fillStyle = '#e9cb84';
        for (index = 0; index < this.count(26); index += 1) {
            x = ((index * 137.5 + Math.sin(t * 0.4 + index) * 14) % w + w) % w;
            y = h - ((index * 83.7 + t * (5 + index % 4 * 2)) % (h + 8));
            context.globalAlpha = 0.14 + 0.14 * (0.5 + 0.5 * Math.sin(t * 0.9 + index * 1.7));
            context.beginPath();
            context.arc(x, y, 1 + (index % 3) * 0.4, 0, Math.PI * 2);
            context.fill();
        }
        // clouds: three scrolls drifting across the upper part of the field, each at its own pace
        context.strokeStyle = '#d8e6dc';
        context.lineWidth = 1.2;
        context.globalAlpha = 0.07;
        for (index = 0; index < 3; index += 1) {
            x = ((index * 311 + t * (3 + index)) % (w + 220)) - 110;
            y = h * (0.14 + index * 0.1);
            context.beginPath();
            context.moveTo(x, y);
            context.lineTo(x + 70 + index * 26, y);
            [0.22, 0.5, 0.78].forEach(function (share) {
                var left = x + (70 + index * 26) * share;
                context.moveTo(left + 11, y);
                context.arc(left, y - 2, 11, 0, Math.PI, true);
            });
            context.stroke();
        }
        // a thin mist: two soft bands, along the foot of the field and under its top row
        [[h * 0.86, t * 9], [h * 0.2, -t * 6]].forEach(function (band) {
            var left = ((band[1] % w) + w) % w;
            var soft = context.createRadialGradient(left, band[0], 0, left, band[0], side * 0.55);
            soft.addColorStop(0, 'rgba(170, 200, 190, 0.06)');
            soft.addColorStop(1, 'rgba(170, 200, 190, 0)');
            context.fillStyle = soft;
            context.globalAlpha = 1;
            context.fillRect(0, 0, w, h);
        });
        context.restore();
    };

    var RAIN = {stroke: '#83c6e5'}, SAND = {stroke: '#c4a56b'}, SNOW = {fill: '#d2e9ff'}, SUN = {fill: '#e8bd6a'};

    /** The weather (the design's 6): rain slanting down (60 to 100 streaks), sand across, snow drifting slowly, a warm
     * light and dust in the sun -- never over a card's words: all of it faint, and less where the page is short of power. */
    FieldFx.prototype.drawWeather = function (context, layer, time, fade) {
        var w = this.box.width, h = this.box.height, t = time / 1000, index, x, y, glow;
        var alpha = Math.min(1, (time - layer.at) / 350) * fade, kind = layer.texture;
        context.save();
        if (kind === 'sun') {
            glow = context.createRadialGradient(w / 2, h * 0.2, 0, w / 2, h * 0.2, Math.max(w, h) * 0.7);
            glow.addColorStop(0, 'rgba(255, 214, 150, 0.13)');
            glow.addColorStop(1, 'rgba(255, 214, 150, 0)');
            context.fillStyle = glow;
            context.globalAlpha = alpha;
            context.fillRect(0, 0, w, h);
        }
        if (kind === 'rain') {
            context.strokeStyle = RAIN.stroke;
            context.lineWidth = 1;
            context.globalAlpha = alpha * 0.5;
            for (index = 0; index < this.count(72); index += 1) {
                x = ((index * 93.7 + t * 26) % (w + 20) + w + 20) % (w + 20) - 10;
                y = ((index * 51.3 + t * 340) % (h + 20) + h + 20) % (h + 20) - 10;
                context.beginPath();
                context.moveTo(x, y);
                context.lineTo(x - 4, y + 13);
                context.stroke();
            }
        } else if (kind === 'sand') {
            context.strokeStyle = SAND.stroke;
            context.lineWidth = 1.2;
            context.globalAlpha = alpha * 0.26;
            for (index = 0; index < this.count(72); index += 1) {
                x = ((index * 93.7 + t * 150) % (w + 60) + w + 60) % (w + 60) - 30;
                y = (index * 61.9) % h;
                context.beginPath();
                context.moveTo(x, y);
                context.lineTo(x + 16 + index % 3 * 6, y + 1.5);
                context.stroke();
            }
        } else if (kind === 'snow') {
            context.fillStyle = SNOW.fill;
            context.globalAlpha = alpha * 0.6;
            for (index = 0; index < this.count(54); index += 1) {
                x = ((index * 89.3 + Math.sin(t * 0.8 + index) * 12) % w + w) % w;
                y = ((index * 47.9 + t * (22 + index % 3 * 7)) % (h + 10) + h + 10) % (h + 10) - 5;
                context.beginPath();
                context.arc(x, y, 1.3 + (index % 3) * 0.5, 0, Math.PI * 2);
                context.fill();
            }
        } else if (kind === 'sun') {
            context.fillStyle = SUN.fill;
            for (index = 0; index < this.count(40); index += 1) {
                x = ((index * 101.9 + t * 7) % w + w) % w;
                y = h - ((index * 67.1 + t * (9 + index % 3 * 4)) % h);
                context.globalAlpha = alpha * (0.2 + 0.2 * (0.5 + 0.5 * Math.sin(t * 1.3 + index)));
                context.beginPath();
                context.arc(x, y, 1.1 + (index % 3) * 0.5, 0, Math.PI * 2);
                context.fill();
            }
        }
        context.restore();
    };

    var TERRAIN_COLOUR = {grass: '#91c984', electric: '#f3d46e', psychic: '#c5a0ee', mist: '#d8a7d4'};

    /** The terrain (the design's 6): its rings about the middle in its colour; on the electric terrain a small bolt now and
     * then, on the psychic one a wave going out, on the grassy one petals along the edges, on the misty one a soft light. */
    FieldFx.prototype.drawTerrain = function (context, layer, time, fade) {
        var w = this.box.width, h = this.box.height, side = Math.min(w, h), t = time / 1000, index, x, y, at = this.middle();
        var alpha = Math.min(1, (time - layer.at) / 350) * fade, kind = layer.texture, moment, step, wave, edge, soft;
        context.save();
        context.translate(at.x, at.y);
        context.scale(1, 0.54);
        context.strokeStyle = TERRAIN_COLOUR[kind] || '#a0d9ab';
        context.lineWidth = 1.2;
        context.globalAlpha = 0.18 * alpha;
        for (index = 0; index < 4; index += 1) {
            context.beginPath();
            context.arc(0, 0, Math.max(0, side * (0.22 + index * 0.12) + Math.sin(t + index) * 4), 0, Math.PI * 2);
            context.stroke();
        }
        context.restore();
        context.save();
        if (kind === 'electric') {
            // a small bolt every second and a quarter, elsewhere each time, for a fifth of a second
            moment = Math.floor(t / 1.25);
            step = (t - moment * 1.25) / 0.2;
            if (step < 1) {
                x = ((moment * 271) % Math.max(1, w - 80)) + 20;
                y = h * (0.35 + ((moment * 79) % 50) / 100);
                context.strokeStyle = '#f3d46e';
                context.lineWidth = 1.4;
                context.globalAlpha = alpha * (1 - step) * 0.7;
                context.beginPath();
                context.moveTo(x, y);
                for (index = 1; index <= 5; index += 1) context.lineTo(x + ((index * 31 + moment * 17) % 30) - 15, y + index * 7);
                context.stroke();
            }
        } else if (kind === 'psychic') {
            wave = (t * 0.35) % 1;
            context.strokeStyle = '#c5a0ee';
            context.lineWidth = 1;
            context.globalAlpha = alpha * 0.16 * (1 - wave);
            context.beginPath();
            context.ellipse(at.x, at.y, side * (0.15 + wave * 0.5), side * (0.08 + wave * 0.27), 0, 0, Math.PI * 2);
            context.stroke();
        } else if (kind === 'grass') {
            context.fillStyle = '#c9ecb4';
            for (index = 0; index < this.count(14); index += 1) {
                x = index % 2 ? w - 8 - (index * 7) % 40 : 8 + (index * 7) % 40;      // along the left and the right edge
                y = ((index * 97.3 + t * (7 + index % 3 * 3)) % (h + 10)) - 5;
                context.globalAlpha = alpha * (0.25 + 0.2 * (0.5 + 0.5 * Math.sin(t + index)));
                context.beginPath();
                context.ellipse(x + Math.sin(t * 0.9 + index) * 6, y, 3, 1.6, t * 0.6 + index, 0, Math.PI * 2);
                context.fill();
            }
        } else if (kind === 'mist') {
            for (index = 0; index < 3; index += 1) {
                x = w * (0.25 + index * 0.25) + Math.sin(t * 0.2 + index) * 40;
                y = h * (0.3 + index * 0.2);
                soft = context.createRadialGradient(x, y, 0, x, y, side * 0.4);
                soft.addColorStop(0, 'rgba(216, 167, 212, 0.09)');
                soft.addColorStop(1, 'rgba(216, 167, 212, 0)');
                context.fillStyle = soft;
                context.globalAlpha = alpha * (0.7 + 0.3 * Math.sin(t * 0.5 + index * 2));
                context.fillRect(0, 0, w, h);
            }
        }
        context.restore();
    };

    // -- the second round's field (the spec's 4): three layers on the two canvases ---------------------------------------------------

    var FIELD_TINT = {sun: ['#FFE6B0', 0.16], rain: ['#102C49', 0.32], snow: ['#C9E9FF', 0.20], sand: ['#925E30', 0.28]};
    /* what each weather lays over the felt -- its colour and its strength, source-over --, kept while it stands */
    var FIELD_PICTURE = {sun: 'sun_rays', rain: 'rain_clouds', grass: 'grass', electric: 'electric_grid', psychic: 'psychic_sigil'};
    /* the picture of the second pack each layer draws by its first round's name (the snow, the sandstorm and the misty
     * terrain are drawn of the page's own shapes) */
    var FIELD_FAR = {sun: 40, rain: 90, snow: 70, sand: 70};
    /* the far particles of each weather, drawn behind the cards */
    var FIELD_AIR = {sun: [14], rain: [46, 10, 6], snow: [40, 10], sand: [24, 40, 6]};
    /* the near particles of each weather by kind, drawn over the table where no word stands: the sun's bright dust; the rain's
     * middle streaks, its near ones and its splashes; the snow's middle flakes and its near ones; a sandstorm's lines, its
     * grains and its clouds of dust */
    var FIELD_LIFE = {electric: 6, mist: 7};
    /* what moves on the ground of a terrain and counts as its particles: the light points on the electric grid, the fog banks
     * of the mist */
    var TERRAIN_AIR = {grass: 8, electric: 9, psychic: 8, mist: 3};
    /* the near particles of each terrain: leaves, points rising, symbols, banks of fog */
    var FX_FIELD_MOST = {ground: [220, 70], air: [80, 16], room: [10, 2]};
    /* what may be drawn in one frame, on a desk and on a phone: on the ground (behind the cards), in the air (over the table),
     * and the near places kept for the terrain before the weather's are scaled into what is left */
    var FX_QUIET = ['sk-plate', 'sk-plate-name', 'sk-plate-vigour', 'sk-plate-hand', 'sk-equips', 'sk-skills', 'sk-badge', 'sk-judge', 'sk-plate-marks',
                    'sk-plate-foot', 'sk-fallen', 'sk-stage', 'sk-pile-count', 'sk-field', 'sk-top', 'sk-hint', 'sk-log', 'sk-keys', 'sk-btn',
                    'sk-banner', 'sk-tray', 'sk-peek', 'sk-waiting', 'sk-overlay'];
    /* the classes of the page that carry words, a number or a key, and a seat's card whole: nothing of the air is drawn
     * over them (the spec's 4.1: the air sweeps over the decorated felt and past the edge of a picture) */
    var FX_QUIET_ROOM = 4;
    /* how far their rectangles grow before the air keeps clear of them (CSS px) */

    function clamp(value, least, most) {
        return Math.max(least, Math.min(most, value));
    }

    /** How many of each may be drawn when ``counts`` together are more than ``cap``: each its share, what is left over after
     * the whole numbers going to those with the largest part cut off (the first of equals first).  Nothing is scaled where they
     * fit.  So the kinds keep their places from frame to frame, and a particle is there or not by its index (the spec's 4.2). */
    function budget(counts, cap) {
        var total = counts.reduce(function (sum, one) { return sum + one; }, 0), shares, whole, order;
        if (total <= cap) return counts.slice();
        shares = counts.map(function (one) { return cap * one / total; });
        whole = shares.map(Math.floor);
        order = shares.map(function (_, at) { return at; }).sort(function (one, other) {
            return (shares[other] - whole[other]) - (shares[one] - whole[one]) || one - other;
        });
        order.slice(0, cap - whole.reduce(function (sum, one) { return sum + one; }, 0)).forEach(function (at) { whole[at] += 1; });
        return whole;
    }

    /** A number of its own between 0 and 1 for every ``index`` and every ``salt``: how large a particle is, how fast it goes … */
    function lot(index, salt) {
        return frac(Math.sin(index * 12.9898 + salt * 78.233) * 43758.5453);
    }

    /** Where the particle ``index`` of a kind sets out: across and down the table, each its own place. */
    function setOut(index) {
        return [frac(Math.sin(index * 87.423 + 3) * 4237.143 + 0.01), frac(Math.sin(index * 39.75 + 9) * 843.682 + 0.4)];
    }

    function mote(context, x, y, radius) {
        context.beginPath();
        context.arc(x, y, radius, 0, Math.PI * 2);
        context.fill();
    }

    function streak(context, x, y, toX, toY) {
        context.beginPath();
        context.moveTo(x, y);
        context.lineTo(toX, toY);
        context.stroke();
    }

    /** A picture of the second pack by its pivot: the picture's own point (its ``pivot``, from 0 to 1) stands on (x, y), it is
     * drawn ``width`` by ``height``, turned round that point and clipped by ``clip`` where it is given, in its own blend. */
    function stamp(context, image, entry, x, y, width, height, alpha, angle, clip) {
        context.save();
        context.translate(x, y);
        if (clip) clip(context);
        context.rotate(angle || 0);
        context.globalAlpha = alpha;
        context.globalCompositeOperation = entry.blend === 'lighter' ? 'lighter' : 'source-over';
        context.drawImage(image, -(entry.pivot ? entry.pivot[0] : 0.5) * width, -(entry.pivot ? entry.pivot[1] : 0.5) * height, width, height);
        context.restore();
    }

    /** The frame ``at`` of an atlas of the second pack, as ``stamp`` draws a picture. */
    function leaf(context, image, entry, at, x, y, size, alpha, angle) {
        var columns = entry.columns || 1, width = entry.frameWidth, height = entry.frameHeight;
        context.save();
        context.translate(x, y);
        context.rotate(angle || 0);
        context.globalAlpha = alpha;
        context.globalCompositeOperation = entry.blend === 'lighter' ? 'lighter' : 'source-over';
        context.drawImage(image, (at % columns) * width, Math.floor(at / columns) * height, width, height,
                          -(entry.pivot ? entry.pivot[0] : 0.5) * size, -(entry.pivot ? entry.pivot[1] : 0.5) * size, size, size);
        context.restore();
    }

    /** Ask for a picture of the SECOND pack -- its texture ``name``, or its atlas -- as ``texture`` asks for one of the first
     * kit's; it is kept apart from those (a ``grass`` is had by both).  One that cannot be read is not asked for again: what it
     * would have drawn is left out, and nothing else. */
    FieldFx.prototype.picture = function (name) {
        var fx = this, entry = textureOf(this.kit, name) || atlasOf(this.kit, name), image;
        if (!entry || !root.Image) return;
        if (this.pictures[name]) {
            this.touched(name);                                // drawn from: the last used
            return;
        }
        if (this.asked[name]) return;
        image = new Image();
        this.asked[name] = true;
        image.onload = function () { fx.asked[name] = false; fx.pictures[name] = image; fx.underKey = ''; fx.touched(name); fx.came(); };
        image.onerror = function () { fx.missed = fx.missed || {}; fx.missed[name] = true; fx.came(); };
        image.src = artUrl(this.base, entry.file);
    };

    /** ``name`` was drawn from, or has come: it is the last used of the second pack's pictures on this page.  Where the page is short of
     *  power at most ``FX_FIELD_PICTURES_LOW`` of them stay decoded (the spec's 4.2: 回收不活跃资源): the least recently used that no layer
     *  stands on is let go of, and asked for again when one does; those of what stands and of what is going out are the floor (the spec's
     *  4.2: 缓存以当前活跃集合为底线). */
    FieldFx.prototype.touched = function (name) {
        var floor, at;
        this.pictureOrder = this.pictureOrder || [];
        if (this.pictureOrder[this.pictureOrder.length - 1] !== name) {
            this.pictureOrder = this.pictureOrder.filter(function (one) { return one !== name; }).concat([name]);
        }
        if (!this.state.low) return;
        while (this.pictureOrder.length > FX_FIELD_PICTURES_LOW) {
            floor = this.floor();
            floor.push(name);                                  // the one that came, or was drawn from: never the first to go
            for (at = 0; at < this.pictureOrder.length && floor.indexOf(this.pictureOrder[at]) >= 0; at += 1) {}
            if (at >= this.pictureOrder.length) break;        // every picture is in use: all stay
            delete this.pictures[this.pictureOrder.splice(at, 1)[0]];
        }
    };

    /** The pictures of the second pack a layer draws: its own, and the snow's flakes or the sandstorm's clouds of dust.  ``texture`` is
     *  the layer's visual key (``rain``, ``snow`` ...). */
    function picturesOf(texture) {
        var names = FIELD_PICTURE[texture] ? [FIELD_PICTURE[texture]] : [];
        if (texture === 'snow') names.push('snowflakes');
        if (texture === 'sand') names.push('dust_cloud');
        return names;
    }

    /** The pictures of what stands and of what is going out: each layer's own, the snow's flakes, the sandstorm's clouds of dust. */
    FieldFx.prototype.floor = function () {
        var floor = [];
        this.layers.forEach(function (one) { floor = floor.concat(picturesOf(one.texture)); });
        return floor;
    };

    /** Ask for the pictures of what stands and of what is going out: as the field is laid on a page's first model -- before the kit's
     *  common atlases (``Show.draw``; the spec's 4.2: 初始解码优先当前天气) -- and at every frame of its still part. */
    FieldFx.prototype.ask = function () {
        var page = this;
        this.floor().forEach(function (name) { page.picture(name); });
    };

    /** Ask for the pictures of the weather and the terrain ``Show.draw`` is about to lay on a page's first model: before all else that
     *  is decoded for that model -- what stands over the seats, the kit's common atlases (the spec's 4.2: 初始解码优先当前天气).
     *  ``field`` is what ``fieldNow`` read of the model: ``weather`` and ``terrain``, the ids of their cards, null for none. */
    FieldFx.prototype.askAhead = function (field) {
        var page = this;
        [WEATHER_FX[field.weather], TERRAIN_FX[field.terrain]].forEach(function (texture) {
            if (texture) picturesOf(texture).forEach(function (name) { page.picture(name); });
        });
    };

    /** A picture came, or is known not to come: the show is asked for the frame that draws it (``onPicture``). */
    FieldFx.prototype.came = function () {
        if (this.onPicture) this.onPicture();
    };

    /** Whether the field is drawn the second round's way (the spec's 4): the theme has the second pack and the show was not
     * told to keep the first round's field (``Show.field2``: the way back). */
    FieldFx.prototype.second = function () {
        return !!(this.kit && this.kit.r2 && this.kit.r2.textures && this.state.field2 !== false);
    };

    /** Whether the page is laid out as a phone's (under 560 high, or under 900 wide): the spec's smaller budgets are the
     * phone's there. */
    FieldFx.prototype.small = function () {
        return (root.innerHeight || 600) < 560 || (root.innerWidth || 1000) < 900;
    };

    /** The place a frame may take on this page -- ``ground``, ``air`` or ``room`` (the near places kept for a terrain) --, less
     * where the page has stepped the field down its ladder (``step``: the air thinned from its second step, the ground from its third;
     * the spec's 4.2) or has stepped its show down (``quality``). */
    FieldFx.prototype.room = function (name) {
        var step = this.state.step || 0;
        return Math.round(FX_FIELD_MOST[name][this.small() ? 1 : 0] * (name === 'ground' ? (step < 3 ? 1 : 0.5) : (step < 2 ? 1 : 0.5)) * this.state.quality);
    };

    /** How strongly a layer is drawn at ``time``: coming in over 350 ms, going out over 400. */
    FieldFx.prototype.strength = function (one, time) {
        return Math.min(1, (time - one.at) / 350) * (one.going === undefined ? 1 : Math.max(0, 1 - (time - one.going) / 400));
    };

    /** What may be drawn in the frame at ``time`` under the budget (the spec's 4.2): on the ground the far particles of the
     * weather and what moves on a terrain; in the air the terrain's near particles first -- never more than the room kept for
     * them -- and then the weather's kinds, scaled into what is left.  Two weathers in a crossfade share it all.  The ladder of a page whose frames come late (the spec's 4.2; ``step``): it goes
     * without the clouds of dust first, then has half the room in the air, then half the room on the ground and three fifths of a
     * terrain's own life, then nothing that loops moves (``alive``). */
    FieldFx.prototype.plan = function (time) {
        var page = this, plan = {ground: [], air: []}, weather = [], step = this.state.step || 0, thin = step >= 1, spare = step >= 3;
        this.layers.forEach(function (one) {
            var strength = page.strength(one, time), kind = one.texture;
            if (strength <= 0) return;
            if (one.slot === 'weather') {
                plan.ground.push({name: kind, count: FIELD_FAR[kind] || 0, alpha: strength});
                (FIELD_AIR[kind] || []).forEach(function (count, part) {
                    weather.push({name: kind, part: part, count: thin && kind === 'sand' && part === 2 ? 0 : count, alpha: strength});
                });
            } else {
                /* from the ladder's third step three fifths of a terrain's own life and half the room on the ground (``room``) --
                 * a terrain's fog is what shows it, so none of it is left out whole */
                plan.ground.push({name: kind, count: spare ? Math.round((FIELD_LIFE[kind] || 0) * 0.6) : FIELD_LIFE[kind] || 0, alpha: strength});
                if (TERRAIN_AIR[kind]) plan.air.push({name: kind, part: 0, count: Math.min(TERRAIN_AIR[kind], page.room('room')), alpha: strength});
            }
        });
        budget(plan.ground.map(function (one) { return one.count; }), this.room('ground')).forEach(function (count, at) { plan.ground[at].count = count; });
        budget(weather.map(function (one) { return one.count; }), Math.max(0, this.room('air') - plan.air.reduce(function (sum, one) { return sum + one.count; }, 0)))
            .forEach(function (count, at) { weather[at].count = count; });
        plan.air = plan.air.concat(weather);
        return plan;
    };

    /** The sheet the field draws into before it is copied: a layer whose edges fade out, the rain's clouds over the felt, or
     * the air with the places where none may be drawn taken out of it.  A canvas of its own, as large as the canvas under the
     * cards (its coordinates are the sheet's: the air belongs to the table proper and is laid out there), made again when that
     * changes its size.  One is enough: every use of it is over -- emptied, drawn, copied -- before the next begins. */
    FieldFx.prototype.sheet = function () {
        var sheet = this.veil;
        if (!sheet) sheet = this.veil = document.createElement('canvas');
        if (sheet.width !== this.canvas.width || sheet.height !== this.canvas.height) {
            sheet.width = this.canvas.width;
            sheet.height = this.canvas.height;
        }
        return sheet;
    };

    /** A sheet emptied and turned to CSS pixels. */
    function blank(sheet, canvas) {
        var own = sheet.getContext('2d');
        own.setTransform(canvas.dpr, 0, 0, canvas.dpr, 0, 0);
        own.clearRect(0, 0, canvas.box.width, canvas.box.height);
        return own;
    }

    /** A layer's tint over the whole table, source-over. */
    FieldFx.prototype.wash = function (context, colour, alpha) {
        context.save();
        context.globalAlpha = alpha;
        context.globalCompositeOperation = 'source-over';
        context.fillStyle = colour;
        context.fillRect(0, 0, this.box.width, this.box.height);
        context.restore();
    };

    /** The rain's clouds along the top of the table (the spec's 4.1): ``rain_clouds`` tiled from edge to edge -- 1024 by 256,
     * four times as wide as high --, the band a quarter of the table's height (18 to 26 %). */
    FieldFx.prototype.clouds = function (context, alpha) {
        var image = this.pictures.rain_clouds, entry = textureOf(this.kit, 'rain_clouds'), w = this.box.width;
        var high = Math.max(8, Math.round(this.box.height * 0.26)), wide = high * 4, x;
        if (!image || !entry) return;
        context.save();
        context.globalAlpha = alpha * 0.9;
        context.globalCompositeOperation = 'source-over';
        for (x = 0; x < w; x += wide) context.drawImage(image, x, 0, Math.min(wide, w - x), high);
        context.restore();
    };

    /** The rain's clouds over the felt itself: the same picture, large and a third as strong, going across the table as the
     * clouds of a rainy sky pass over ground (a tile's width in 45 s; laid in the sheet, its top fading out).  The band along
     * the top edge is behind the top row of the seats' cards on every layout of the page; these are seen wherever the felt
     * lies open.  Where nothing may move they stand. */
    FieldFx.prototype.drift = function (context, alpha, still) {
        var w = this.box.width, h = this.box.height, image = this.pictures.rain_clouds, entry = textureOf(this.kit, 'rain_clouds');
        var sheet = this.sheet(), own, high = Math.round(h * 0.62), wide = high * 4, slide = still ? 0 : (this.time || 0) / 1000 * wide / 45;
        var x, soft;
        if (!image || !entry) return;
        own = blank(sheet, this);
        own.save();
        own.globalAlpha = alpha * 0.34;
        own.translate(-frac(slide / wide) * wide, Math.round(h * 0.2));
        for (x = 0; x < w + wide; x += wide) own.drawImage(image, x, 0, wide, high);
        own.restore();
        own.save();
        own.globalCompositeOperation = 'destination-out';
        soft = own.createLinearGradient(0, h * 0.2, 0, h * 0.5);
        soft.addColorStop(0, 'rgba(0, 0, 0, 1)');
        soft.addColorStop(1, 'rgba(0, 0, 0, 0)');
        own.fillStyle = soft;
        own.fillRect(0, 0, w, h * 0.5);
        own.restore();
        context.drawImage(sheet, 0, 0, w, h);
    };

    /** The snow's frost: white going out from each of the four edges. */
    FieldFx.prototype.frost = function (context, alpha) {
        var w = this.box.width, h = this.box.height, across = w * 0.16, down = h * 0.2, soft;
        context.save();
        context.globalAlpha = alpha;
        context.globalCompositeOperation = 'source-over';
        [[0, 0, across, 0, 0, 0, across, h], [w, 0, w - across, 0, w - across, 0, across, h],
         [0, 0, 0, down, 0, 0, w, down], [0, h, 0, h - down, 0, h - down, w, down]].forEach(function (one) {
            soft = context.createLinearGradient(one[0], one[1], one[2], one[3]);
            soft.addColorStop(0, 'rgba(201, 233, 255, 0.42)');
            soft.addColorStop(1, 'rgba(201, 233, 255, 0)');
            context.fillStyle = soft;
            context.fillRect(one[4], one[5], one[6], one[7]);
        });
        context.restore();
    };

    /** The sandstorm's wall of sand: thicker at the left edge, gone by the middle of the table. */
    FieldFx.prototype.wall = function (context, alpha) {
        var w = this.box.width, soft = context.createLinearGradient(0, 0, w * 0.52, 0);
        soft.addColorStop(0, 'rgba(190, 145, 91, 0.62)');
        soft.addColorStop(1, 'rgba(206, 173, 117, 0)');
        context.save();
        context.globalAlpha = alpha;
        context.globalCompositeOperation = 'source-over';
        context.fillStyle = soft;
        context.fillRect(0, 0, w * 0.52, this.box.height);
        context.restore();
    };

    /** A terrain's picture tiled square over the table: the grass (220 to 340 px a tile, stronger the larger the tile; half as
     * strong again in the central play area) or the electric grid (240 to 360 px). */
    FieldFx.prototype.tiles = function (context, name, alpha) {
        var w = this.box.width, h = this.box.height, side = Math.min(w, h), grass = name === 'grass';
        var image = this.pictures[name], entry = textureOf(this.kit, name), stage = this.state.stage;
        var size = grass ? clamp(side * 0.6, 220, 340) : clamp(side * 0.65, 240, 360), strength, x, y;
        var centre = stage && stage.width ? [stage.left - this.box.left - 24, stage.top - this.box.top - 24, stage.width + 48, stage.height + 48]
                                         : [w * 0.3, h * 0.25, w * 0.4, h * 0.5];
        function all(context) {
            for (y = -size / 2; y < h; y += size) for (x = -size / 2; x < w; x += size) context.drawImage(image, x, y, size, size);
        }
        function begin(context) {
            context.globalCompositeOperation = entry.blend === 'lighter' ? 'lighter' : 'source-over';
        }
        if (!image || !entry) return;
        strength = (grass ? 0.32 + (size - 220) / 120 * 0.23 : 0.28 + (size - 240) / 120 * 0.16) * alpha;
        context.save();
        if (!grass) {
            begin(context);
            context.globalAlpha = strength;
            all(context);
        } else {
            begin(context);
            context.globalAlpha = strength;
            context.beginPath();                                /* the whole table but the central play area */
            context.rect(0, 0, w, h);
            context.rect(centre[0], centre[1], centre[2], centre[3]);
            context.clip('evenodd');
            all(context);
            context.restore();
            context.save();
            begin(context);
            context.globalAlpha = strength / 2;
            context.beginPath();
            context.rect(centre[0], centre[1], centre[2], centre[3]);
            context.clip();
            all(context);
        }
        context.restore();
    };

    /** The purple glow of the psychic terrain at the edges of the table. */
    FieldFx.prototype.halo = function (context, alpha) {
        var at = this.middle(), reach = Math.hypot(this.box.width, this.box.height) / 2, soft = context.createRadialGradient(at.x, at.y, reach * 0.5, at.x, at.y, reach);
        soft.addColorStop(0, 'rgba(197, 160, 238, 0)');
        soft.addColorStop(1, 'rgba(197, 160, 238, 0.2)');
        context.save();
        context.globalAlpha = alpha;
        context.fillStyle = soft;
        context.fillRect(0, 0, this.box.width, this.box.height);
        context.restore();
    };

    /** The sun's rays (the spec's 4.1): ``sun_rays`` at 0.68, its pivot at the top right corner of the table -- the picture
     * 1.08 times the table wide and 1.38 times its high, as the pack's own scene draws it --, swinging three degrees either
     * way in twelve seconds; two or three lens spots down the diagonal. */
    FieldFx.prototype.rays = function (context, time, alpha, still) {
        var w = this.box.width, h = this.box.height, image = this.pictures.sun_rays, entry = textureOf(this.kit, 'sun_rays');
        var side = Math.hypot(w, h) * 0.68, count = this.small() ? 2 : 3, index, at, x, y, soft;
        if (!image || !entry) return;
        stamp(context, image, entry, w, 0, w * 1.08, h * 1.38, 0.68 * alpha, still ? 0 : 0.0524 * Math.sin(time / 12000 * Math.PI * 2));
        for (index = 0; index < count; index += 1) {
            at = 0.2 + index * 0.2;
            x = w * (1 - at);
            y = h * at;
            soft = context.createRadialGradient(x, y, 0, x, y, side * 0.05);
            soft.addColorStop(0, 'rgba(255, 230, 176, 0.22)');
            soft.addColorStop(1, 'rgba(255, 230, 176, 0)');
            context.save();
            context.globalAlpha = alpha;
            context.globalCompositeOperation = 'lighter';
            context.fillStyle = soft;
            context.fillRect(x - side * 0.05, y - side * 0.05, side * 0.1, side * 0.1);
            context.restore();
        }
    };

    /** The sigil of the psychic terrain at the middle of the stage, the short side of the table across: its part outside the
     * radius 330 of 1024 turns one way and the part inside the other, a turn in sixty seconds; each is clipped to its own, so
     * neither is drawn twice (the spec's 4.1). */
    FieldFx.prototype.sigil = function (context, time, alpha, still) {
        var at = this.middle(), size = Math.min(this.box.width, this.box.height), within = size * 330 / 1024;
        var turn = still ? 0 : time / 60000 * Math.PI * 2, image = this.pictures.psychic_sigil, entry = textureOf(this.kit, 'psychic_sigil');
        if (!image || !entry) return;
        stamp(context, image, entry, at.x, at.y, size, size, 0.5 * alpha, turn, function (context) {
            context.beginPath();
            context.arc(0, 0, size, 0, Math.PI * 2);
            context.arc(0, 0, within, 0, Math.PI * 2, true);
            context.clip();
        });
        stamp(context, image, entry, at.x, at.y, size, size, 0.5 * alpha, -turn, function (context) {
            context.beginPath();
            context.arc(0, 0, within, 0, Math.PI * 2);
            context.clip();
        });
    };

    /** What is going out towards the four edges of a sheet is taken off it: a layer drawn in a sheet ends softly at the table's
     * edges and never shows a cut. */
    FieldFx.prototype.edges = function (own) {
        var w = this.box.width, h = this.box.height, across = w * 0.12, down = h * 0.14;
        own.save();
        own.globalCompositeOperation = 'destination-out';
        [[0, 0, across, 0, 0, 0, across, h], [w, 0, w - across, 0, w - across, 0, across, h],
         [0, 0, 0, down, 0, 0, w, down], [0, h, 0, h - down, 0, h - down, w, down]].forEach(function (one) {
            var soft = own.createLinearGradient(one[0], one[1], one[2], one[3]);
            soft.addColorStop(0, 'rgba(0, 0, 0, 1)');
            soft.addColorStop(1, 'rgba(0, 0, 0, 0)');
            own.fillStyle = soft;
            own.fillRect(one[4], one[5], one[6], one[7]);
        });
        own.restore();
    };

    /** The banks of fog of the misty terrain: ``count`` soft drifts going across the table, a twelfth of their strength at the
     * middle, ending softly at the four edges (drawn in the sheet and copied: the edges take nothing off what is under them). */
    FieldFx.prototype.banks = function (context, time, alpha, still, count) {
        var w = this.box.width, h = this.box.height, q = still ? 0 : time / 1000, sheet = this.sheet(), own, index, x, y, soft;
        if (!count) return;
        own = blank(sheet, this);
        for (index = 0; index < count; index += 1) {
            x = frac(index * 0.37 + 0.024 * q) * (w + 200) - 100;
            y = (0.2 + 0.62 * frac(index * 0.81)) * h;
            own.save();
            own.translate(x, y);
            own.scale(1, 0.5);
            soft = own.createRadialGradient(0, 0, 0, 0, 0, h * 0.7);
            soft.addColorStop(0, 'rgba(241, 221, 255, 0.12)');
            soft.addColorStop(1, 'rgba(219, 172, 254, 0)');
            own.fillStyle = soft;
            mote(own, 0, 0, h * 0.7);
            own.restore();
        }
        this.edges(own);
        context.save();
        context.globalAlpha = alpha;
        context.drawImage(sheet, 0, 0, w, h);
        context.restore();
    };

    /** The life of the electric grid: ``count`` points of light going along its lines, and a short arc between two of its
     * corners every second. */
    FieldFx.prototype.gridLife = function (context, time, alpha, count) {
        var w = this.box.width, h = this.box.height, q = time, side = Math.min(w, h), size = clamp(side * 0.65, 240, 360);
        var index, along, moment, step, x, y, toX, toY;
        context.save();
        context.globalCompositeOperation = 'lighter';
        context.fillStyle = '#ffe68d';
        for (index = 0; index < count; index += 1) {
            along = frac(lot(index, 11) + (index % 2 ? q * 0.05 : -q * 0.04));
            if (index % 2) { y = Math.round(h * (0.1 + lot(index, 12) * 0.8) / size) * size; x = along * w; }
            else { x = Math.round(w * (0.1 + lot(index, 12) * 0.8) / size) * size; y = along * h; }
            context.globalAlpha = alpha * (0.45 + 0.3 * Math.sin(q * 3 + index));
            mote(context, x, y, 2.4);
        }
        moment = Math.floor(q);
        step = q - moment;
        if (step < 0.2) {
            x = Math.round((0.1 + lot(moment, 13) * 0.8) * w / size) * size;
            y = Math.round((0.1 + lot(moment, 14) * 0.8) * h / size) * size;
            toX = lot(moment, 15) < 0.5 ? x + size : x;
            toY = toX === x ? y + size : y;
            context.strokeStyle = '#f3d46e';
            context.lineWidth = 1.4;
            context.globalAlpha = alpha * (1 - step / 0.2) * 0.8;
            context.beginPath();
            context.moveTo(x, y);
            for (index = 1; index < 5; index += 1) context.lineTo(x + (toX - x) * index / 5 + (lot(moment + index, 16) - 0.5) * 24, y + (toY - y) * index / 5 + (lot(moment + index, 17) - 0.5) * 24);
            context.lineTo(toX, toY);
            context.stroke();
        }
        context.restore();
    };

    /** The far particles of a weather, behind the cards (the spec's 4.1): ``count`` of them, each its own by its index. */
    FieldFx.prototype.far = function (context, kind, count, time, alpha) {
        var w = this.box.width, h = this.box.height, q = time / 1000, index, out, x, y;
        if (!count) return;
        context.save();
        context.lineCap = 'round';
        for (index = 0; index < count; index += 1) {
            out = setOut(index);
            x = out[0] * w;
            y = out[1] * h;
            if (kind === 'sun') {
                context.fillStyle = '#fff3ba';
                context.globalAlpha = alpha * 0.55;
                mote(context, x, frac(out[1] - q * 0.059) * h, (1 + lot(index, 1)) * 1.35);
            } else if (kind === 'rain') {
                y = frac(out[1] + q * 520 / (h + 60)) * (h + 60) - 20;
                x = frac(out[0] - 0.14 * y / w) * w;
                context.strokeStyle = '#b3d6ff';
                context.lineWidth = 0.9;
                context.globalAlpha = alpha * 0.4;
                streak(context, x, y, x - 1.7, y + 12);
            } else if (kind === 'snow') {
                context.fillStyle = '#e1f5ff';
                context.globalAlpha = alpha * 0.67;
                mote(context, x + Math.sin(index + q * 0.85) * 12, frac(out[1] + q * (0.06 + lot(index, 2) * 0.06)) * (h + 40) - 20, 1.7);
            } else if (kind === 'sand') {
                x = frac(out[0] + q * (0.46 + lot(index, 3) * 0.8) * 0.45) * (w + 90) - 60;
                if (index % 2) {
                    context.strokeStyle = '#ffda90';
                    context.lineWidth = 1;
                    context.globalAlpha = alpha * 0.47;
                    streak(context, x, y, x + 14, y - 1);
                } else {
                    context.fillStyle = '#ffe6aa';
                    context.globalAlpha = alpha * 0.67;
                    mote(context, x, y, 1.5);
                }
            }
        }
        context.restore();
    };

    /** One kind of what moves in the air over the table (the spec's 4.1), ``one.count`` particles of it, each its own by its
     * index; ``part`` tells the weather's kinds apart.  Drawn into the sheet: the quiet places are taken out of that. */
    FieldFx.prototype.near = function (own, one, time) {
        var kind = one.name, part = one.part, count = one.count, w = this.box.width, h = this.box.height, q = time / 1000;
        var alpha = one.alpha, index, out, x, y, size, entry, image, age, soft;
        if (!count) return;
        own.save();
        own.lineCap = 'round';
        if (kind === 'sun') {
            own.globalCompositeOperation = 'lighter';
            own.fillStyle = '#fff7d0';
            own.globalAlpha = alpha * 0.75;
            for (index = 0; index < count; index += 1) {
                out = setOut(index);
                mote(own, out[0] * w, frac(out[1] - q * 0.059) * h, (1 + lot(index, 1)) * 1.9);
            }
        } else if (kind === 'rain' && part < 2) {
            own.strokeStyle = '#ceebff';
            own.lineWidth = part ? 2.2 : 1.55;
            own.globalAlpha = alpha * (part ? 0.7 : 0.53);
            for (index = 0; index < count; index += 1) {
                out = setOut(index + (part ? 200 : 0));
                size = part ? 40 + lot(index, 5) * 20 : 22 + lot(index, 4) * 12;
                y = frac(out[1] + q * 900 / (h + 60)) * (h + 60) - 20;
                x = frac(out[0] - 0.14 * y / w) * w;
                streak(own, x, y, x - size * 0.14, y + size);
            }
        } else if (kind === 'rain') {
            own.strokeStyle = '#ceebff';
            own.lineWidth = 1;
            for (index = 0; index < count; index += 1) {
                out = setOut(index + 400);
                age = frac(q / 0.9 + lot(index, 6));
                if (age >= 0.33) continue;
                own.globalAlpha = alpha * (1 - age / 0.33) * 0.5;
                own.beginPath();
                own.ellipse(out[0] * w, (0.25 + out[1] * 0.7) * h, 2 + age * 21, (2 + age * 21) * 0.45, 0, 0, Math.PI * 2);
                own.stroke();
            }
        } else if (kind === 'snow') {
            image = this.pictures.snowflakes;
            entry = atlasOf(this.kit, 'snowflakes');
            for (index = 0; index < count; index += 1) {
                out = setOut(index + (part ? 600 : 0));
                size = part ? 14 + lot(index, 8) * 10 : 5 + lot(index, 7) * 4;
                y = frac(out[1] + q * (0.1 + lot(index, 9) * 0.14) * (part ? 1 : 0.75)) * (h + 40) - 20;
                x = out[0] * w + Math.sin(index + q * 0.85) * 12;
                if (image && entry) leaf(own, image, entry, index % 12, x, y, size, alpha * (part ? 0.7 : 0.85), q * 0.4 + index);
                else {
                    own.globalCompositeOperation = 'lighter';
                    own.fillStyle = '#e1f5ff';
                    own.globalAlpha = alpha * 0.75;
                    mote(own, x, y, size * 0.2);
                }
            }
        } else if (kind === 'sand' && part === 2) {
            image = this.pictures.dust_cloud;
            entry = textureOf(this.kit, 'dust_cloud');
            if (image && entry) {
                size = clamp(w * 0.2, 110, 240);                 // 240 by 147 on a desk, as the pack's own scene draws them
                for (index = 0; index < count; index += 1) {
                    out = setOut(index + 800);
                    stamp(own, image, entry, frac(out[0] + q * (0.46 + lot(index, 3) * 0.8) + index / count) * (w + size) - size / 2, out[1] * h, size, size * 0.6125, alpha * 0.7, 0);
                }
            }
        } else if (kind === 'sand') {
            for (index = 0; index < count; index += 1) {
                out = setOut(index + (part ? 1000 : 0));
                x = frac(out[0] + q * (0.46 + lot(index, 3) * 0.8)) * (w + 90) - 60;
                y = out[1] * h;
                if (part) {
                    own.fillStyle = '#ffe6aa';
                    own.globalAlpha = alpha * 0.67;
                    mote(own, x, y, 1.8);
                } else {
                    own.strokeStyle = '#ffda90';
                    own.lineWidth = 1.5;
                    own.globalAlpha = alpha * 0.47;
                    streak(own, x, y, x + 30 + lot(index, 10) * 30, y - 2);
                }
            }
        } else if (kind === 'grass') {
            own.fillStyle = '#bfed82';
            for (index = 0; index < count; index += 1) {
                y = frac(index * 0.38 + q * 0.16) * h;
                own.globalAlpha = alpha * 0.8;
                own.save();
                own.translate(frac(index * 0.69) * w + Math.sin(y * 0.03) * 16, y);
                own.rotate(q * 2 + index);
                own.beginPath();
                own.ellipse(0, 0, 6, 2, 0, 0, Math.PI * 2);
                own.fill();
                own.restore();
            }
        } else if (kind === 'electric') {
            own.globalCompositeOperation = 'lighter';
            own.fillStyle = '#ffe68d';
            own.globalAlpha = alpha * 0.85;
            for (index = 0; index < count; index += 1) mote(own, frac(index * 0.723) * w, frac(index * 0.532 - q * 0.27) * h, 1.9);
        } else if (kind === 'psychic') {
            own.globalCompositeOperation = 'lighter';
            own.strokeStyle = '#ffcefd';
            own.lineWidth = 1.2;
            own.globalAlpha = alpha * 0.68;
            for (index = 0; index < count; index += 1) {
                x = frac(index * 0.763) * w;
                y = frac(index * 0.42 - q * 0.09) * h;
                own.beginPath();
                if (index % 3 === 0) own.arc(x, y, 4, 0, Math.PI * 2);
                else if (index % 3 === 1) { own.moveTo(x, y - 4.5); own.lineTo(x + 4, y + 3); own.lineTo(x - 4, y + 3); own.closePath(); }
                else { own.moveTo(x - 4, y); own.lineTo(x + 4, y); own.moveTo(x, y - 4); own.lineTo(x, y + 4); }
                own.stroke();
            }
        } else if (kind === 'mist') {
            for (index = 0; index < count; index += 1) {
                x = frac(index * 0.61 + q * 0.012) * (w + 300) - 150;
                y = (0.3 + index * 0.3) * h;
                own.save();
                own.translate(x, y);
                own.scale(1, 0.5);
                soft = own.createRadialGradient(0, 0, 0, 0, 0, Math.min(w, h) * 0.45);
                soft.addColorStop(0, 'rgba(241, 221, 255, 0.08)');
                soft.addColorStop(1, 'rgba(219, 172, 254, 0)');
                own.fillStyle = soft;
                own.globalAlpha = alpha;
                mote(own, 0, 0, Math.min(w, h) * 0.45);
                own.restore();
            }
        }
        own.restore();
    };

    /** What stands still is laid once into a canvas of its own and copied from there while nothing changes (as the first round
     * does): the tints, the clouds, the frost, the wall, the tiles and the glow -- and, where nothing may move, the rays, the
     * sigil and the banks as they stand. */
    FieldFx.prototype.laid = function (context, one, alpha, still) {
        var kind = one.texture, tint = one.slot === 'weather' ? FIELD_TINT[kind] : null;
        if (tint) this.wash(context, tint[0], tint[1] * alpha);
        if (kind === 'rain') {
            this.clouds(context, alpha);
            if (still) this.drift(context, alpha, true);
        }
        else if (kind === 'snow') this.frost(context, alpha);
        else if (kind === 'sand') this.wall(context, alpha);
        else if (kind === 'sun' && still) this.rays(context, 0, alpha, true);
        else if (kind === 'grass' || kind === 'electric') this.tiles(context, kind === 'grass' ? 'grass' : 'electric_grid', alpha);
        else if (kind === 'psychic') {
            this.halo(context, alpha);
            if (still) this.sigil(context, 0, alpha, true);
        } else if (kind === 'mist' && still) this.banks(context, 0, alpha, true, FIELD_LIFE.mist);
    };

    /** The air over the table (the second round's 4.1): what the plan gives the air, drawn into the sheet; the places that
     * carry words or a key -- ``holes``, rectangles of the window, grown by ``FX_QUIET_ROOM`` -- are taken out of THE SHEET,
     * softly at their edge, never out of the canvas itself; and the sheet is copied onto the canvas over the table -- this
     * canvas's box and nowhere beyond it.  It is drawn before what stands and what is played there, so no hit and no number
     * is taken out with it. */
    FieldFx.prototype.drawAir = function (front, context, time, holes) {
        var plan, sheet, own, page = this, quiet = holes || [];
        if (!this.alive()) return;                              // 极速, a page that asked that nothing move, the field off: no air
        plan = this.plan(time).air;
        if (!plan.some(function (one) { return one.count > 0; })) return;
        sheet = this.sheet();
        own = blank(sheet, this);
        plan.forEach(function (one) { page.near(own, one, time); });
        if (quiet.length) {
            own.save();
            own.globalCompositeOperation = 'destination-out';
            own.fillStyle = '#000';
            /* the grown rectangle half out, the rectangle itself quite: four pixels of feather at its edge */
            own.globalAlpha = 0.5;
            own.beginPath();
            quiet.forEach(function (one) { own.rect(one[0] - FX_QUIET_ROOM - page.box.left, one[1] - FX_QUIET_ROOM - page.box.top, one[2] + FX_QUIET_ROOM * 2, one[3] + FX_QUIET_ROOM * 2); });
            own.fill();
            own.globalAlpha = 1;
            own.beginPath();
            quiet.forEach(function (one) { own.rect(one[0] - page.box.left, one[1] - page.box.top, one[2], one[3]); });
            own.fill();
            own.restore();
        }
        /* copied onto the canvas over the table where this canvas stands: the air covers the table proper, and nothing else */
        context.drawImage(sheet, this.box.left - front.box.left, this.box.top - front.box.top, this.box.width, this.box.height);
    };

    /** A frame of the field the second round's way: what stands still (copied), then -- where the field lives -- what moves
     * slowly on the ground and the far particles under the budget.  Nothing where the dynamic field is off; the still part
     * alone in 极速 and where nothing is to move. */
    FieldFx.prototype.drawSecond = function (context, time) {
        var page = this, alive = this.alive(), plan;
        if (!this.state.ambient) return;
        this.underSecond(context, time, !alive);           // where nothing may move, what moves is laid as it stands
        if (!alive) return;
        plan = this.plan(time);
        this.layers.forEach(function (one) {
            var alpha = page.strength(one, time), kind = one.texture;
            if (alpha <= 0) return;
            if (kind === 'sun') page.rays(context, time, alpha, false);
            else if (kind === 'rain') page.drift(context, alpha, false);
            else if (kind === 'psychic') page.sigil(context, time, alpha, false);
            else if (kind === 'mist') page.banks(context, time, alpha, false, page.kept(plan, 'mist'));
            else if (kind === 'electric') page.gridLife(context, time / 1000, alpha, page.kept(plan, 'electric'));
        });
        plan.ground.forEach(function (one) {
            if (FIELD_FAR[one.name]) page.far(context, one.name, one.count, time, one.alpha);
        });
    };

    /** How many of what moves on the ground of the terrain ``kind`` the plan allows. */
    FieldFx.prototype.kept = function (plan, kind) {
        var found = plan.ground.filter(function (one) { return one.name === kind; })[0];
        return found ? found.count : 0;
    };

    /** The still part of the field, copied from the canvas it was laid into; laid again when the table's size, the layers,
     * a picture's coming or a step of a crossfade changes. */
    FieldFx.prototype.underSecond = function (context, time, still) {
        var page = this, w = this.box.width, h = this.box.height, layer;
        var key = JSON.stringify(['2', w, h, this.dpr, this.small(), this.state.low, still, this.layers.map(function (one) {
            return [one.slot, one.kind, !FIELD_PICTURE[one.texture] || !!page.pictures[FIELD_PICTURE[one.texture]], page.strength(one, time).toFixed(2)];
        })]);
        this.ask();
        if (key !== this.underKey) {
            this.underKey = key;
            if (!this.under) this.under = document.createElement('canvas');
            if (this.under.width !== this.canvas.width || this.under.height !== this.canvas.height) {
                this.under.width = this.canvas.width;
                this.under.height = this.canvas.height;
            }
            layer = blank(this.under, this);
            this.layers.forEach(function (one) { page.laid(layer, one, Math.min(1, page.strength(one, time)), still); });
        }
        context.drawImage(this.under, 0, 0, w, h);
    };

    // -- the second round's seat slots (the spec's 5): a seat's hazard and its aura -- what stands over the seat, and what is
    //    played when one of them takes its toll ------------------------------------------------------------------------------

    /* one loop of a slot's picture; how long one takes to come in or to go out; how long one shines again where the rules
     * say it acted; a picture smaller than this (a low phone's) has its slots at ``SLOT_SMALL_SEEN`` that its silhouette stays
     * to be read */
    var SLOT_MS = 1200, SLOT_FADE = 300, SLOT_LIT_MS = 150, SLOT_SMALL = 48, SLOT_SMALL_SEEN = 0.6;
    /* how long the sandstorm's cloud of dust takes to sweep up to the seat it hurt, and in what share of that time it
     * arrives there (it goes out over the rest) */
    var FX_SWEEP_MS = 480, FX_SWEEP_IN = 0.45;
    var SLOT_PLACE = {stealth_rock: [0.5, 0.207, 's', 0.99, 's', 0.93], spikes: [0.5, 0.84, 'w', 1.12, 's', 0.92],
                      toxic_spikes: [0.5, 0.84, 'w', 1.12, 's', 0.92], sticky_web: [0.31, 0.31, 's', 0.78, 's', 0.78],
                      haze: [0.5, 0.5, 'w', 1.08, 'h', 1.16], mist: [0.5, 0.5, 'w', 1.18, 'h', 1.18],
                      /* the four auras of 2027-01-03: laid as 白雾 is until the pack lays them (no picture of them yet) */
                      tailwind: [0.5, 0.5, 'w', 1.18, 'h', 1.18], aqua_ring: [0.5, 0.5, 'w', 1.18, 'h', 1.18],
                      light_screen: [0.5, 0.5, 'w', 1.18, 'h', 1.18], reflect: [0.5, 0.5, 'w', 1.18, 'h', 1.18]};
    /* where a slot's picture is laid over the seat's PICTURE (the spec's R): ``[across, down, of, width, of, height]`` -- the
     * point its pivot (0.5, 0.5) stands on and how large it is drawn, in shares of the picture's width and height ('w', 'h') or
     * of its short side ('s') --, as the pack's own ``attach`` lays them (the web's from the top left corner) */
    var SLOT_CARD = {safeguard: [0.5, 0.5, 'w', 1.32, 'h', 1.24]};
    /* the one slot laid over the seat's WHOLE CARD (the spec's C) */
    var SLOT_STRIKE = {spikes: 'spike_strike', stealth_rock: 'rock_strike', toxic_spikes: 'toxic_strike'};
    /* the one-shot picture played over a seat when a hazard took its toll, by the hazard */
    var SLOT_NAMED = {撒菱: 'spikes', 隐形岩: 'stealth_rock', 毒菱: 'toxic_spikes'};
    /* the rules name a hazard in their sentences as the cards do: here is each one's id */
    var SLOT_KINDS = {stealth_rock: 'hazard', spikes: 'hazard', toxic_spikes: 'hazard', sticky_web: 'hazard',
                      haze: 'aura', mist: 'aura', safeguard: 'aura', tailwind: 'aura', aqua_ring: 'aura',
                      light_screen: 'aura', reflect: 'aura'};
    /* the eleven environments of a seat and the slot each takes (治愈铃声 was the eighth until 2027-01-03, an aura: a trick
     * of the pack since, set over no seat) */
    /* the auras whose picture the second pack has not yet (the four of 2027-01-03) and the colour of the drifts that stand
     * for them (``slotShape``) */
    var SLOT_SHAPE = {tailwind: 'rgba(200, 236, 255, 0.2)', aqua_ring: 'rgba(130, 205, 240, 0.22)',
                      light_screen: 'rgba(255, 246, 196, 0.24)', reflect: 'rgba(226, 208, 255, 0.24)'};
    var SLOT_LINE = /^(撒菱|隐形岩|毒菱|沙暴)：(.+?)失去1点体力。$/;
    var SLOT_MIST_LINE = /^白雾：(.+?)取消此次移动。$/;
    var SLOT_SAFE_LINE = /^神秘守护：(.+?)弃置判定区的【.+?】。$/;
    var LOSS_LINE = /^(.+?)失去(\d+)点体力（当前\d+）。$/;
    /* the rules' own sentences: a hazard's or the sandstorm's toll (the environment, then the seat that lost), the mist's
     * calling off a move, 神秘守护's throwing a delayed trick out, and a loss of vigour that no blow dealt */

    /** Where the picture of the slot ``kind`` is laid over ``rect`` -- ``[x, y, width, height]``: the middle it stands on and
     * how large it is --, by ``over`` (``SLOT_PLACE``; ``SLOT_CARD`` for the whole card). */
    function slotPlace(rect, kind, over) {
        var place = (over || SLOT_PLACE)[kind] || [0.5, 0.5, 's', 1, 's', 1], side = Math.min(rect.width, rect.height);
        var across = place[2] === 'w' ? rect.width : side, down = place[4] === 'h' ? rect.height : side;
        return [rect.x + place[0] * across, rect.y + place[1] * down, across * place[3], down * place[5]];
    }

    /** The frame ``frame`` of an atlas of either pack laid over ``place`` (``slotPlace``): its pivot (0.5, 0.5) in the middle of
     * it, as large as the place is wide and high, in its own blend, clipped by ``clip`` where it is given. */
    function slotFrame(context, image, entry, frame, place, alpha, clip) {
        var columns = entry.columns || 1, width = entry.frameWidth, height = entry.frameHeight;
        context.save();
        if (clip) clip(context);
        context.globalAlpha = alpha;
        context.globalCompositeOperation = entry.blend === 'lighter' ? 'lighter' : 'source-over';
        context.drawImage(image, (frame % columns) * width, Math.floor(frame / columns) * height, width, height,
                          place[0] - place[2] / 2, place[1] - place[3] / 2, place[2], place[3]);
        context.restore();
    }

    /** What stands for the picture of the slot ``kind`` where the pack's cannot be had (a file that could not be read) or
     * where it has none yet: the hazards as what they are -- stones, spikes, a web --, the fogs as soft drifts (the four auras
     * of 2027-01-03 among them, in a colour of each: ``SLOT_SHAPE``), the shield as its ring.  Drawn where the pack's pictures
     * are, over ``place``, going by ``elapsed`` (ms). */
    function slotShape(context, kind, place, elapsed, alpha, clip) {
        var x = place[0], y = place[1], w = place[2], h = place[3], q = (elapsed % SLOT_MS) / SLOT_MS, index, at, rise;
        context.save();
        if (clip) clip(context);
        context.globalCompositeOperation = 'source-over';
        if (kind === 'stealth_rock') {
            context.fillStyle = '#b48ae0';
            context.globalAlpha = alpha;
            for (index = 0; index < 3; index += 1) stone(context, x + (index - 1) * w * 0.3, y, w * 0.13, h * 0.2);
        } else if (kind === 'spikes' || kind === 'toxic_spikes') {
            context.fillStyle = kind === 'spikes' ? '#f3cf6a' : '#cf9be8';
            context.globalAlpha = alpha;
            for (index = 0; index < 4; index += 1) {
                at = x + (index - 1.5) * w * 0.22;
                context.beginPath();
                context.moveTo(at - w * 0.07, y + h * 0.2);
                context.lineTo(at, y - h * 0.3);
                context.lineTo(at + w * 0.07, y + h * 0.2);
                context.closePath();
                context.fill();
            }
            if (kind === 'toxic_spikes') {
                context.fillStyle = '#8fe3a0';
                for (index = 0; index < 3; index += 1) {
                    rise = frac(index / 3 + q);
                    context.globalAlpha = alpha * (1 - rise);
                    context.beginPath();
                    context.arc(x + (index - 1) * w * 0.26, y - rise * h * 0.7, Math.max(1, w * 0.02), 0, Math.PI * 2);
                    context.fill();
                }
            }
        } else if (kind === 'sticky_web') {
            context.strokeStyle = '#cfe9f3';
            context.lineWidth = 1;
            context.globalAlpha = alpha;
            x -= w / 2;
            y -= h / 2;                                          /* the web's corner: the place's top left */
            for (index = 0; index <= 4; index += 1) {
                context.beginPath();
                context.moveTo(x, y);
                context.lineTo(x + Math.cos(index * Math.PI / 8) * w, y + Math.sin(index * Math.PI / 8) * w);
                context.stroke();
            }
            for (index = 1; index <= 3; index += 1) {
                context.beginPath();
                context.arc(x, y, w * index / 3.2, 0, Math.PI / 2);
                context.stroke();
            }
        } else if (kind === 'haze' || kind === 'mist') {
            for (index = 0; index < 3; index += 1) {
                rise = frac(index / 3 + q);
                context.fillStyle = kind === 'haze' ? 'rgba(40, 20, 60, 0.3)' : 'rgba(225, 240, 250, 0.16)';
                context.globalAlpha = alpha * (1 - rise) * (kind === 'haze' ? 1 : 0.8);
                context.beginPath();
                context.ellipse(x + Math.sin(index * 2.1) * w * 0.25, y + h * 0.4 - rise * h * 0.8, w * 0.2, h * 0.1, 0, 0, Math.PI * 2);
                context.fill();
            }
        } else if (kind === 'safeguard') {
            context.strokeStyle = '#9fd4ea';
            context.lineWidth = 1.6;
            context.globalAlpha = alpha;
            context.beginPath();                                 /* the pack's own: a point above and below, flat sides */
            context.moveTo(x, y - h / 2);
            context.lineTo(x + w / 2, y - h / 4);
            context.lineTo(x + w / 2, y + h / 4);
            context.lineTo(x, y + h / 2);
            context.lineTo(x - w / 2, y + h / 4);
            context.lineTo(x - w / 2, y - h / 4);
            context.closePath();
            context.stroke();
        } else if (SLOT_SHAPE[kind]) {
            /* the auras of 2027-01-03, whose picture the pack has not yet: the fogs' soft drifts, in a colour of each */
            for (index = 0; index < 3; index += 1) {
                rise = frac(index / 3 + q);
                context.fillStyle = SLOT_SHAPE[kind];
                context.globalAlpha = alpha * (1 - rise) * 0.8;
                context.beginPath();
                context.ellipse(x + Math.sin(index * 2.1) * w * 0.25, y + h * 0.4 - rise * h * 0.8, w * 0.2, h * 0.1, 0, 0, Math.PI * 2);
                context.fill();
            }
        }
        context.restore();
    }

    /** A pointed stone for the fallback of a hazard: a diamond ``rx`` by ``ry`` about (``cx``, ``cy``). */
    function stone(context, cx, cy, rx, ry) {
        context.beginPath();
        context.moveTo(cx, cy - ry);
        context.lineTo(cx + rx, cy);
        context.lineTo(cx, cy + ry);
        context.lineTo(cx - rx, cy);
        context.closePath();
        context.fill();
    }

    /** Whether a seat's hazard and aura are shown the second round's way: the theme has the second pack and the show was not
     * told to keep the first round's (``Show.seats2``, the way back: the first kit's burst when one comes, the golden glow the
     * style sheet lays round a card with an aura, no picture standing). */
    Show.prototype.secondSeats = function () {
        return this.state.seats2 !== false && this.seats2 !== false && !!(this.front.kit && this.front.kit.r2 && this.front.kit.r2.atlases);
    };

    /** The window of the seat ``id``'s picture (the spec's R) as the page has it: a function, read again at every frame -- a
     * plate is made again whenever its reading changes.  Null where the page has no place for it. */
    Show.prototype.portraitPart = function (id) {
        var plate = this.page.plateOf(id);
        return plate && plate.querySelector ? plate.querySelector('.sk-portrait') : null;
    };

    Show.prototype.portraitOf = function (id) {
        var part = this.portraitPart(id);
        return part ? function () { return part.getBoundingClientRect(); } : null;
    };

    /** The seat ``id``'s picture on the canvas over the table as ``slotPlace`` takes it; null where the page has no place. */
    Show.prototype.portraitBox = function (id) {
        var box = this.front.boxOf(this.portraitOf(id));
        return box && box.width ? {x: box.left, y: box.top, width: box.width, height: box.height} : null;
    };

    /** The seat ``id``'s card whole (the spec's C) on the canvas over the table; null where the page has no place. */
    Show.prototype.cardBox = function (id) {
        var box = this.front.boxOf(this.cardOf(id));
        return box && box.width ? {x: box.left, y: box.top, width: box.width, height: box.height} : null;
    };

    /** What stands over the seats now, instance by instance (the spec's 5): a seat's hazard and its aura, each known by its
     * name, its card and who set it -- the same name set again by another card or by another hand is ANOTHER instance, and the
     * one before goes out as the new one comes in (the rules never set one of the same name over one that stands: a name that
     * stands again with another card was taken away and set in between) --, on the clock that really passes.  What the model
     * no longer has goes out over ``SLOT_FADE`` and is let go then.  The first round's way kept (``seats2`` false): nothing is
     * tracked.  Read whenever the model is drawn. */
    Show.prototype.trackSeats = function (model) {
        var show = this, tracked = this.slots, out = this.slotsOut, seen = {}, now = this.real;
        if (!this.secondSeats()) return;
        model.seats.forEach(function (seat) {
            (seat.environment || []).forEach(function (one) {
                var key = seat.id + ':' + one.slot, was = tracked[key], card = (one.card && one.card.id) || null, setter = one.setter || null;
                if (!one.kind || SLOT_KINDS[one.kind] !== one.slot) return;        // no picture of the second pack for it
                seen[key] = true;
                if (was && was.kind === one.kind && was.card === card && was.setter === setter) return;
                if (was) out = out.filter(function (rest) { return rest.seat !== was.seat || rest.slot !== was.slot || rest.kind !== was.kind; }).concat([was]);
                tracked[key] = {seat: seat.id, slot: one.slot, kind: one.kind, card: card, setter: setter, since: now, going: undefined};
                /* the picture that will be wanted if this hazard takes its toll is asked for now, that it is there when it does */
                if (SLOT_STRIKE[one.kind]) show.front.need(SLOT_STRIKE[one.kind]);
            });
        });
        Object.keys(tracked).forEach(function (key) {
            if (seen[key]) return;
            out.push(tracked[key]);
            delete tracked[key];
        });
        out.forEach(function (one) { if (one.going === undefined) one.going = now; });
        /* one whose time is over is let go here too (between two models its entry lets itself go as it is drawn) */
        this.slotsOut = this.back.alive() ? out.filter(function (one) { return now - one.going < SLOT_FADE; }) : [];
    };

    /** The rectangles -- on the canvas over the table -- of the places of the seat ``id``'s card that carry words, a number
     * or a key (the classes of ``FX_QUIET`` among the card's own parts): what a picture laid over the WHOLE card is cut out
     * of (the spec's 5: 整卡边缘，裁掉内部文字区).  Read again whenever the standing list was made again -- the plates are made
     * again whenever their reading changes -- or the page was laid out anew. */
    Show.prototype.cardText = function (id) {
        var plate = this.page.plateOf(id), front = this.front, sized = front.box.width + 'x' + front.box.height, found = [], kept;
        if (!plate || !plate.querySelectorAll) return [];
        kept = this.cardWords;
        if (kept && kept.id === id && kept.sized === sized && kept.listed === this.seatListed) return kept.rects;
        plate.querySelectorAll(FX_QUIET.map(function (one) { return '.' + one; }).join(',')).forEach(function (node) {
            var box = node.getBoundingClientRect();
            if (box.width >= 1 && box.height >= 1) found.push([box.left - front.box.left, box.top - front.box.top, box.width, box.height]);
        });
        this.cardWords = {id: id, sized: sized, listed: this.seatListed, rects: found};
        return found;
    };

    /** Nothing stands over any seat (a new game, off the table). */
    Show.prototype.clearSeats = function () {
        this.slots = {};
        this.slotsOut = [];
        this.lit = {};
    };

    /** The standing entries of what is tracked over the seats, one an instance -- ``slot:<seat>:<slot>:<kind>``, and ``:out``
     * behind the key of one that is going --, each drawn by ``seatPicture``.  A slot's picture loops: where the table has its
     * quiet life an entry is never still; where nothing may move (极速, the page's reduced motion, the dynamic field off) the
     * instance stands whole at once and one that goes is let go at once.  How much of an instance is seen is read as its
     * frame is drawn (``seatPicture``), never here: the list is made when a model is drawn and drawn from for every frame
     * after it; ``seatListed`` counts the times it was made. */
    Show.prototype.seatEntries = function (list) {
        var show = this, still = !this.back.alive();
        this.seatListed = (this.seatListed || 0) + 1;           // the list is made again: what a whole card's words are is read again
        function entry(one) {
            var going = one.going !== undefined;
            list.push({key: 'slot:' + one.seat + ':' + one.slot + ':' + one.kind + (going ? ':out' : ''), still: still, seat: one.seat,
                       picture: one.kind,
                       /* the picture it draws, where it is one of the canvas': asked for as the list is made, never let go of while it stands */
                       slot: one.slot, kind: one.kind, going: one.going, since: one.since,
                       draw: function (context, fx, time) {
                           if (going && show.real - one.going >= SLOT_FADE) {
                               /* its time is over: the entry goes with it, that the canvas ask for no frame for nothing (the
                                  list is the show's to read where nothing is laid out) */
                               show.slotsOut = show.slotsOut.filter(function (rest) { return rest !== one; });
                               fx.standing = fx.standing.filter(function (rest) { return rest !== this; }, this);
                               return;
                           }
                           show.seatPicture(context, fx, this);
                       }});
        }
        Object.keys(this.slots).forEach(function (key) { entry(show.slots[key]); });
        if (still) this.slotsOut = [];
        else this.slotsOut.forEach(function (one) { entry(one); });
    };

    /** One frame of what stands over a seat (the spec's 5): its slot's picture of the second pack -- the frame by the instance's
     * own age, so that the same instance drawn again keeps its phase --, laid where the pack lays it: over the picture, or over
     * the whole card for 神秘守护 with the card's inside cut out of its ring.  黑雾 first lays a third of black on the picture
     * (0.70 of its brightness).  神秘守护 is laid over the whole card and cut out of the places of the card that carry its
     * words (``cardText``).  Where the rules said the slot acted it is drawn once more for ``SLOT_LIT_MS``: it shines.  A
     * picture under ``SLOT_SMALL`` has all of it at ``SLOT_SMALL_SEEN``, that its silhouette stays to be read.  Where the
     * picture cannot be had, ``slotShape`` stands for it. */
    Show.prototype.seatPicture = function (context, fx, entry) {
        var kind = entry.kind, id = entry.seat, now = this.real, rect, place, clip = null, atlas, lit, image, words;
        var alpha = entry.going !== undefined ? 1 - (now - entry.going) / SLOT_FADE : (now - entry.since) / SLOT_FADE;
        if (!this.back.alive()) alpha = 1;                    // where nothing may move: whole at once
        alpha = Math.max(0, Math.min(1, alpha));
        fx.need(kind);
        if (!alpha) return;
        rect = this.portraitBox(id);
        if (!rect) return;
        atlas = atlasOf(fx.kit, kind);
        if (kind === 'haze') this.dimPicture(context, id, rect, alpha);
        lit = this.lit[id + ':' + entry.slot];
        if (lit !== undefined && now - lit >= SLOT_LIT_MS) {
            delete this.lit[id + ':' + entry.slot];
            lit = undefined;
        }
        if (Math.min(rect.width, rect.height) < SLOT_SMALL) alpha *= SLOT_SMALL_SEEN;
        if (SLOT_CARD[kind]) {
            rect = this.cardBox(id);
            if (!rect) return;
            place = slotPlace(rect, kind, SLOT_CARD);
            words = this.cardText(id);                        /* the places of this card that carry its words: the ring is cut out of them */
            if (words.length) clip = function (context) {        /* the picture's box less every place that carries a word */
                context.beginPath();
                context.rect(place[0] - place[2] / 2, place[1] - place[3] / 2, place[2], place[3]);
                words.forEach(function (box) { context.rect(box[0], box[1], box[2], box[3]); });
                context.clip('evenodd');
            };
        } else place = slotPlace(rect, kind);
        image = fx.images[kind];
        if (atlas && image && !fx.failed[kind]) this.seatFrame(context, image, atlas, place, entry.since, alpha, clip);
        else if (!atlas || fx.failed[kind]) slotShape(context, kind, place, now - entry.since, alpha, clip);
        if (lit !== undefined && atlas && image) this.seatFrame(context, image, atlas, place, entry.since, alpha, clip);
    };

    /** One frame of a slot's picture that loops, laid over ``place``: the frame of the instance's own age (nothing moves: the
     * first). */
    Show.prototype.seatFrame = function (context, image, atlas, place, since, alpha, clip) {
        var frame = this.back.alive() ? frameOf(atlas, this.real - since, 0) : 0;
        slotFrame(context, image, atlas, frame < 0 ? 0 : frame, place, alpha, clip);
    };

    /** 黑雾 over a seat: its picture at about 0.70 of its brightness -- a third of black on the portrait's window, in its
     * rounded shape, on the canvas over the table.  ``dark``: how much of black is laid (a bystander of a duel has a fifth and
     * a little: the second round's 3.4). */
    Show.prototype.dimPicture = function (context, id, rect, alpha, dark) {
        var part = this.portraitPart(id);
        context.save();
        context.globalAlpha = (dark === undefined ? 0.3 : dark) * alpha;
        context.globalCompositeOperation = 'source-over';
        context.fillStyle = '#000';
        if (part) this.pathPicture(context, {part: part}, rect.x, rect.y);
        else context.rect(rect.x, rect.y, rect.width, rect.height);
        context.fill();
        context.restore();
    };

    /** Whether the lines that came with the model say in the rules' own words that the seat ``id`` lost vigour -- not a blow
     * dealt (失去体力): the cue of the stage is ``damage`` all the same, and only its sentence tells the two apart. */
    Show.prototype.lostByWords = function (id, now) {
        return ((this.client.model && this.client.model.log) || []).some(function (line) {
            var found = LOSS_LINE.exec(line.text || '');
            return found && this.speaker(found[1], now) === id;
        }, this);
    };

    /** What the sentence ``text`` of the rules tells of a seat's environment, or null where it is no such sentence:
     * ``['toll', the hazard, who]`` -- the sandstorm among the hazards, by its name -- for a toll, ``['lit', the aura, who]``
     * for 白雾's calling off a move and for 神秘守护's throwing a delayed trick out.  ``who`` is what the sentence says of the
     * seat after the environment's name (it opens with the seat's name: ``speaker`` finds the seat). */
    function slotSentence(text) {
        var found = SLOT_LINE.exec(text || '');
        if (found) return ['toll', SLOT_NAMED[found[1]] || found[1], found[2]];
        if ((found = SLOT_MIST_LINE.exec(text || ''))) return ['lit', 'mist', found[1]];
        if ((found = SLOT_SAFE_LINE.exec(text || ''))) return ['lit', 'safeguard', found[1]];
        return null;
    }

    /** The lines of the log that came with the model about a seat's hazard or its aura (the spec's 5).  A hazard's toll is
     * shown where the rules say so in as many words AND the loss is confirmed -- the cue of this model tells that seat's loss,
     * or its vigour is one lower than the model before had it --: the hazard's strike, and the sandstorm's cloud of dust.  A
     * loss with no such sentence (a skill's cost) is the number alone.  白雾 calling off a move and 神秘守护 throwing a
     * delayed trick out are told by their sentences: the aura shines for a moment -- over the instance that stood at the stop
     * before, where the rules took it with the same model. */
    Show.prototype.seatLines = function (log, now, model) {
        var show = this, stage = (model && model.stage) || {};
        if (!this.secondSeats()) return;
        (log || []).forEach(function (line) {
            var read = slotSentence(line.text), id, before;
            if (!read) return;
            id = show.speaker(read[2], now);
            if (!id) return;
            if (read[0] === 'lit') show.litSlot(id, read[1]);
            else {
                before = show.before && show.before[id];
                if ((stage.kind === 'damage' && inList(stage.targets || [], id)) || (before && before.hp === now[id].hp + 1)) show.toll(id, read[1]);
            }
        });
    };

    /** A hazard or the sandstorm took its toll off the seat ``id``: the hazard's own strike over the seat's picture, the
     * sandstorm's cloud of dust sweeping up to it; asked once a model; nothing where the pack has no such picture, where
     * nothing may move or in 极速 -- the number is shown as ever. */
    Show.prototype.toll = function (id, kind) {
        var asked = this.askedNow, effect = kind === '沙暴' ? 'sand_hit' : SLOT_STRIKE[kind], key = effect + '@' + id, job = null;
        if (!effect) return null;
        if (asked && key in asked) return asked[key];
        job = effect === 'sand_hit' ? this.sandHit(id) : this.front.play(effect, {rect: this.portraitOf(id), plate: this.cardOf(id)});
        if (asked) asked[key] = job;
        return this.seat(job, id);
    };

    /** ``sand_hit`` is the logical name of the sandstorm's toll: it has no atlas of its own -- the pack's ``dust_cloud`` (a
     * texture) sweeps, as a job of the canvas over the table that waits for that picture as an effect waits for its atlas. */
    Show.prototype.sandHit = function (id) {
        var front = this.front, job;
        if (this.state.reduced || this.state.mode === 'fast' || front.failed.dust_cloud || !textureOf(front.kit, 'dust_cloud')) return null;
        job = {effect: 'sand_hit', sweep: 'dust_cloud', at: null, from: null, to: null, plate: this.cardOf(id), rect: this.portraitOf(id),
               delay: 0, duration: FX_SWEEP_MS, scale: 1, rotation: null, alpha: 1, tag: null, start: null, asked: null, sound: null};
        front.jobs.push(job);
        while (front.jobs.length > FX_JOBS_MOST) {
            front.jobs.shift();
            front.lost += 1;
        }
        front.need('dust_cloud');
        return job;
    };

    /** One frame of the sandstorm's toll: the cloud of dust comes in from the wall of sand at the table's left edge -- a
     * picture and a half of the way back at most -- and breaks on the seat's picture, as large as that picture's long side, by
     * ``FX_SWEEP_IN`` of its time; there it goes out; ``age`` in ms since it began. */
    Show.prototype.sandSweep = function (context, job, age) {
        var box = this.front.boxOf(job.rect), image = this.front.images[job.sweep], entry = textureOf(this.front.kit, job.sweep), t = age / job.duration;
        var side, high, to, from, gone;
        if (!box || !image || !entry || t < 0 || t >= 1) return;
        side = Math.max(box.width, box.height) * 1.3;
        high = side * 0.6125;
        to = box.left + box.width * 0.2;
        from = Math.max(this.state.field.left - this.front.box.left, to - side * 1.6);
        gone = Math.max(0, (t - FX_SWEEP_IN) / (1 - FX_SWEEP_IN));
        context.save();
        context.globalAlpha = 0.7 * Math.min(1, t * 6) * (1 - gone);
        context.globalCompositeOperation = 'source-over';
        context.drawImage(image, from + (to - from) * Math.min(1, t / FX_SWEEP_IN) - entry.pivot[0] * side,
                          box.top + box.height / 2 - entry.pivot[1] * high, side, high);
        context.restore();
    };

    /** The rules said the aura ``kind`` over the seat ``id`` acted: it shines for ``SLOT_LIT_MS``. */
    Show.prototype.litSlot = function (id, kind) {
        if (this.secondSeats() && SLOT_KINDS[kind]) this.lit[id + ':' + SLOT_KINDS[kind]] = this.real;
    };

    // -- the second round's duel (the spec's 3.4): the hot-blood state -- while a 决斗 is being resolved, flames stand along the
    //    top edge of both cards, the frames breathe warm, a bystander's picture is dimmed and the table's edge warms ---------------

    var HOT_MS = 700, HOT_DIM = 0.22, HOT_EDGE = 0.08, HOT_WEAK = 0.5, HOT_BAND = 0.14;
    /* the period of the frames' breathing; how much of black is laid on a BYSTANDER's picture (0.78 of its brightness); the warm
     * vignette's alpha at the table's edge (0.06–0.10: 0.08) and what is left of it under 大晴天 or 雨天 (they tint the cloth
     * already: the vignette gives way first); how far in from the edge it reaches, of the table's short side */
    var HOT_SHARES = [0.18, 0.5, 0.82], HOT_WIDE = 0.25, HOT_HIGH = 0.3, HOT_STAGGER = 160, HOT_FLAME_MS = 600, HOT_INK_TOP = 0.706;
    var HOT_INK_BELOW = 0.047, HOT_INK_HALF = 0.285, HOT_GAP = 2, HOT_SMALL = 10;
    /* where along the card's top edge the flames stand (a phone keeps the two corners); a flame is as large as a quarter of the
     * card's width and at most 0.30 of its height; the flames' phases are this far apart (ms).  The pack's flame loops in 600 ms,
     * its pivot 0.82 down its frame, and its ink is 55 by 74 % of the frame: it ends 0.706 of the frame above its pivot, reaches
     * 0.047 of it below and 0.285 of it to either side of its middle; a flame that stands within a card keeps 2 px from the marks of
     * the card (``HOT_GAP``), and is at least 10 large (``HOT_SMALL``: where less would fit, it ends above the name instead) */
    var HOT_WARM = '#ff9a4a';
    /* the warm colour of the light on the duelists' pictures, of their frames and of the table's edge */

    /** Whether the duel that is being resolved is shown the second round's way: the theme has the second pack and the show was
     * not told to keep the first round's (``Show.duel2``, the way back: no flame, no warm light, nothing dimmed). */
    Show.prototype.secondDuel = function () {
        return this.state.duel2 !== false && this.duel2 !== false && !!(this.front.kit && this.front.kit.r2 && this.front.kit.r2.atlases);
    };

    /** The duel that is being resolved now: the innermost of those the show still holds -- a 决斗 from its cue ``play`` until
     * the cue ``result`` closes it (``closed``), until one of its seats is down (``fallen``) or until nothing is on the table --,
     * and only while a use is open at all: where a 决斗 was played within the settlement of another, the inner one is the duel
     * in focus, and when it is over the show holds no use open (the one before it is let go with the inner one's end: nothing
     * is in focus any more).  Null where none is.  The moment it caught fire is kept on it: the flames and the breathing run
     * from there, on the clock that really passes. */
    Show.prototype.hotDuel = function () {
        var open = this.duels && this.duels.length ? this.duels[this.duels.length - 1] : null;
        if (!open || !this.open || !this.secondDuel()) return null;
        if (open.hot === undefined) open.hot = this.real;
        return open;
    };

    /** The standing entries of the hot-blood state: both duelists' cards (``hot:<seat>``), the pictures of every other seat that
     * lives (``hot:dim:<seat>``) and the table's edge (``hot:edge``).  The flames loop and the frames breathe where the table has
     * its quiet life; where nothing may move (极速, the page's reduced motion, the dynamic field off) all stands still: the
     * first frame, the light half-way.  Read again whenever the model is drawn. */
    Show.prototype.hotEntries = function (list) {
        var show = this, open = this.hotDuel(), model = this.client.model, sides, still = !this.back.alive();
        if (!open || !model) return;
        sides = [open.source].concat(open.targets);
        model.seats.forEach(function (seat) {
            if (!seat.alive) return;
            list.push(inList(sides, seat.id)
                ? {key: 'hot:' + seat.id, still: still, seat: seat.id, picture: 'flame', draw: function (context, fx) { show.hotCard(context, fx, this); }}
                : {key: 'hot:dim:' + seat.id, still: true, seat: seat.id, draw: function (context, fx) { show.hotBystander(context, fx, this); }});
        });
        list.push({key: 'hot:edge', still: still, draw: function (context, fx) { show.hotEdge(context, fx); }});
    };

    /** Where the flames of a card that has no room above its top stand so that they cover no mark of the card: ``left`` and
     * ``right``, the widest stretch of its top that no mark of the card takes -- from the card's left in the canvas' points,
     * the marks keeping ``HOT_GAP`` at both their sides: the two badges of its picture (the camp's, the role's) so far as
     * they stand at the top of the card, and its name so far as that stands near the top --; and ``depth``, how far below
     * the card's top the flames may reach: a third of its height.  ``count``: how many flames are to stand there.  Where no
     * stretch holds them (a small card of a phone's row: its name lies under the whole of its top), they stand in the widest
     * stretch between the badges and end above the name instead.  Measured again when the card or its plate is laid out
     * anew, kept till then.  (2026-12-30: at the shares of the whole card, the flames stood over the badges of a small card
     * -- the top row of a phone's page in a game of five --, and a broad card's centre flame lay on its name.) */
    Show.prototype.hotFree = function (id, card, count) {
        var plate = this.page.plateOf(id), front = this.front, kept = this.hotKept, name, found, taken, wide;
        var box = function (part) { return part ? front.boxOf(function () { return part.getBoundingClientRect(); }) : null; };
        var free = function (marks) {                /* the widest stretch of the top that none of ``marks`` takes: [from its left, to its right] */
            var best = null, from = 0, to;
            marks.slice().sort(function (one, other) { return one[0] - other[0]; }).forEach(function (mark) {
                to = mark[0] - HOT_GAP;
                if (to >= from && (!best || to - from > best[1] - best[0])) best = [from, to];
                from = Math.max(from, mark[1] + HOT_GAP);
            });
            return !best || card.width - from > best[1] - best[0] ? [from, card.width] : best;
        };
        if (!plate || !plate.querySelector) return {left: 0, right: card.width, depth: card.height / 3};
        this.hotKept = kept = kept || {};
        if (kept[id] && kept[id].plate === plate && kept[id].x === card.x && kept[id].y === card.y && kept[id].width === card.width && kept[id].height === card.height) {
            return kept[id].value;
        }
        name = box(plate.querySelector('.sk-plate-name'));
        found = {left: 0, right: card.width, depth: card.height / 3};
        taken = [];
        [box(plate.querySelector('.sk-kingdom')), box(plate.querySelector('.sk-role'))].forEach(function (mark) {
            if (mark && mark.top - card.y < card.height / 2) taken.push([mark.left - card.x, mark.left + mark.width - card.x]);
        });
        wide = free(name && name.top - card.y < found.depth + HOT_GAP ? taken.concat([[name.left - card.x, name.left + name.width - card.x]]) : taken);
        if (wide[1] - wide[0] >= count * 2 * HOT_INK_HALF * HOT_SMALL) {
            found.left = wide[0];
            found.right = wide[1];
        } else {
            found.left = free(taken)[0];             /* between the badges, and -- the name lying under it all -- above it */
            found.right = free(taken)[1];
            if (name && name.top - card.y < found.depth + HOT_GAP) found.depth = Math.max(0, name.top - card.y - HOT_GAP);
        }
        kept[id] = {plate: plate, x: card.x, y: card.y, width: card.width, height: card.height, value: found};
        return found;
    };

    /** One frame of a duelist's card: its frame and its picture breathe warm (one breath in ``HOT_MS``) and the flames stand along
     * its top edge, at ``HOT_SHARES`` of its width -- a phone's card and a low page's keep the two corners --, each on its own
     * phase.  The pack lays a flame with its bottom centre ON the edge: so it stands where there is room above the card for it.
     * Where the card stands at the top of the table (the top row of every layout), too near the canvas' top for that, it stands
     * within the card's top instead, as far down as it takes to be seen whole -- in the widest stretch of the top that none
     * of the card's marks takes (``hotFree``), and no larger than that strip.  Where the pack's flame cannot be had, sparks
     * stand for it; where it is still coming, nothing yet. */
    Show.prototype.hotCard = function (context, fx, entry) {
        var id = entry.seat, card = this.cardBox(id), rect = this.portraitBox(id), alive = this.back.alive();
        var age = this.real - this.hotDuel().hot, breath = alive ? 0.5 - 0.5 * Math.cos(age * 2 * Math.PI / HOT_MS) : 0.5;
        var side, shares, atlas, image, room, free, from, wide;
        if (!card) return;
        this.hotFrame(context, id, card, breath);              /* the frame breathes warm */
        if (rect) {                                             /* and warm light lies on the picture */
            context.save();
            context.globalCompositeOperation = 'source-over';
            context.globalAlpha = 0.08 + 0.1 * breath;
            context.fillStyle = HOT_WARM;
            this.pathPicture(context, {part: this.portraitPart(id)}, rect.x, rect.y);
            context.fill();
            context.restore();
        }
        side = Math.min(HOT_WIDE * card.width, HOT_HIGH * card.height);
        shares = this.back.small() || this.state.low ? [HOT_SHARES[0], HOT_SHARES[2]] : HOT_SHARES;
        atlas = atlasOf(fx.kit, 'flame');
        image = fx.images.flame;
        fx.need('flame');
        room = Math.max(0, HOT_INK_TOP * side - Math.max(0, card.y));        /* how far in the flame stands for want of room above */
        from = card.x;
        wide = card.width;
        if (room > 0) {                                                     /* within the card: where its top is free of marks, no deeper than its name */
            free = this.hotFree(id, card, shares.length);
            side = Math.min(side, (Math.max(0, card.y) + free.depth) / (HOT_INK_TOP + HOT_INK_BELOW), (free.right - free.left) / (shares.length * 2 * HOT_INK_HALF));
            room = Math.max(0, HOT_INK_TOP * side - Math.max(0, card.y));
            from = card.x + free.left;
            wide = free.right - free.left;
        }
        if (side < 1) return;
        shares.forEach(function (share, at) {
            var ax = from + share * wide, ay = card.y + room, mine = age - at * HOT_STAGGER, frame;
            if (!atlas || fx.failed.flame) hotSparks(context, ax, ay, side, alive ? mine : 0, 0.9);
            else if (image) {
                frame = alive ? frameOf(atlas, ((mine % atlas.durationMs) + atlas.durationMs) % atlas.durationMs, 0) : 0;
                if (frame >= 0) hotFlame(context, image, atlas, ax, ay, side, frame, 0.9);
            }
        });
    };

    /** One frame of the pack's flame (``frame`` of its atlas) with its pivot on (``ax``, ``ay``), as large as ``side``: it rises
     * above that point and reaches a little below it. */
    function hotFlame(context, image, atlas, ax, ay, side, frame, alpha) {
        context.save();
        context.globalAlpha = alpha;
        context.globalCompositeOperation = 'lighter';
        context.drawImage(image, (frame % atlas.columns) * atlas.frameWidth, Math.floor(frame / atlas.columns) * atlas.frameHeight,
                          atlas.frameWidth, atlas.frameHeight, ax - (atlas.pivot ? atlas.pivot[0] : 0.5) * side,
                          ay - (atlas.pivot ? atlas.pivot[1] : 0.5) * side, side, side);
        context.restore();
    }

    /** What stands for the pack's flame where it cannot be had: five sparks rise from the anchor over the flame's own loop and
     * go out; still -- the first moment of it -- where nothing may move. */
    function hotSparks(context, ax, ay, side, age, alpha) {
        var at, q;
        context.save();
        context.globalCompositeOperation = 'lighter';
        context.fillStyle = HOT_WARM;
        for (at = 0; at < 5; at += 1) {
            q = frac(age / HOT_FLAME_MS + at / 5);
            context.globalAlpha = alpha * (1 - q) * 0.9;
            context.beginPath();
            context.arc(ax + Math.sin(at * 2.3 + q * 3) * side * 0.16, ay - q * side * 0.62, Math.max(0.6, side * 0.035 * (1 - q * 0.5)), 0, Math.PI * 2);
            context.fill();
        }
        context.restore();
    }

    /** The card of the seat ``id`` -- ``card`` on the canvas -- with a warm light round its frame at ``breath`` of its full strength
     * (0 to 1): a wide breath of it outside the line, and the line itself, in the colour of the flames. */
    Show.prototype.hotFrame = function (context, id, card, breath) {
        context.save();
        context.globalCompositeOperation = 'lighter';
        context.strokeStyle = HOT_WARM;
        context.lineJoin = 'round';
        context.lineWidth = 6;
        context.globalAlpha = 0.1 + 0.16 * breath;
        this.pathPicture(context, {part: this.page.plateOf(id)}, card.x, card.y);
        context.stroke();
        context.lineWidth = 1.5;
        context.globalAlpha = 0.35 + 0.4 * breath;
        context.stroke();
        context.restore();
    };

    /** One frame over the picture of a seat that is no duelist: it is dimmed to 0.78 of its brightness. */
    Show.prototype.hotBystander = function (context, fx, entry) {
        var rect = this.portraitBox(entry.seat);
        if (rect) this.dimPicture(context, entry.seat, rect, 1, HOT_DIM);
    };

    /** One frame of the table's edge while a duel is resolved: a warm vignette along its four sides -- ``HOT_EDGE`` at the very
     * edge, nothing ``HOT_BAND`` of the table's short side in --, and half of it under 大晴天 and 雨天. */
    Show.prototype.hotEdge = function (context, fx, entry) {
        var field = this.state.field, weather = this.field && WEATHER_FX[this.field.weather];
        var strength = weather === 'sun' || weather === 'rain' ? HOT_WEAK : 1, alpha = HOT_EDGE * strength, paint = 'rgba(255, 154, 74, ';
        var x = field.left - fx.box.left, y = field.top - fx.box.top, wide = field.width, high = field.height, band = Math.min(wide, high) * HOT_BAND;
        var fade;
        if (!context.createLinearGradient) return;
        fade = function (x0, y0, x1, y1) {                  /* from the edge in: the colour at ``alpha``, then nothing */
            var shade = context.createLinearGradient(x0, y0, x1, y1);
            shade.addColorStop(0, paint + alpha + ')');
            shade.addColorStop(1, paint + '0)');
            return shade;
        };
        context.save();
        context.globalCompositeOperation = 'source-over';
        context.globalAlpha = 1;
        context.fillStyle = fade(0, y, 0, y + band);
        context.fillRect(x, y, wide, band);
        context.fillStyle = fade(0, y + high, 0, y + high - band);
        context.fillRect(x, y + high - band, wide, band);
        context.fillStyle = fade(x, 0, x + band, 0);
        context.fillRect(x, y, band, high);
        context.fillStyle = fade(x + wide, 0, x + wide - band, 0);
        context.fillRect(x + wide - band, y, band, high);
        context.restore();
    };

    /** The kit's twelve sounds over WebAudio (the design's 9): let out by the first touch on the page, each read once;
     * two of a kind at least 70 ms apart, six voices at once at most (counted from the moment one is asked for), none
     * while the page is muted. */
    function FxSounds(base, kit) {
        this.base = base;
        this.kit = kit || null;
        this.state = {mute: false};
        this.context = null;
        this.buffers = {};
        this.last = {};
        this.voices = 0;
        this.failed = false;
        /* the second round's loops (the spec's 6.1): what is wanted under the table -- the weather's sound, the terrain's --, which
           voice sounds for a role and which is coming (its sound being read) */
        this.wanted = {weather: null, terrain: null};
        this.looped = {};
        this.coming = {};
        /* no sound can be had on this page (the browser gave no context) */
        this.played = [];
        /* the names played, in order: what a test reads */
    }

    FxSounds.prototype.set = function (kit, base) {
        this.kit = kit || null;
        this.base = base;
        this.buffers = {};
        this.again();                                         // the loops are read against the kit that is had now
    };

    /** The page was touched: the browser lets sound out from here on. */
    FxSounds.prototype.unlock = function () {
        var Audio = root.AudioContext || root.webkitAudioContext, sounds = this;
        if (!Audio || this.failed || this.state.mute) return;
        try {
            if (!this.context) this.context = new Audio();          // the first touch, before or after the kit is known
        } catch (error) {
            this.failed = true;
            return;
        }
        if (this.context.state === 'suspended' && this.context.resume) {
            this.context.resume().then(function () { sounds.again(); }).catch(function () { /* not let out: the next touch asks again */ });
        }
        this.again();                                         // a loop that waited for the page to be let out (the second round's 6.1)
    };

    /** The address of the sound ``name``: the first kit's, or the second pack's. */
    function soundOf(kit, name) {
        return (kit.sfx && kit.sfx[name]) || (kit.r2 && kit.r2.sfx && kit.r2.sfx[name] && kit.r2.sfx[name].file) || null;
    }

    FxSounds.prototype.buffer = function (name) {
        var context = this.context, sounds = this;
        if (!this.buffers[name] && root.fetch) {
            this.buffers[name] = root.fetch(artUrl(this.base, soundOf(this.kit, name))).then(function (answer) {
                return answer.arrayBuffer();
            }).then(function (data) {
                return new Promise(function (resolve) { context.decodeAudioData(data, resolve, function () { resolve(null); }); });
            }).catch(function () { return null; });            // a sound that cannot be read is not had: the rest are
        }
        return this.buffers[name] || Promise.resolve(null);
    };

    FxSounds.prototype.play = function (name) {
        var context = this.context, sounds = this, now, gain, source;
        if (!context || !this.kit || !soundOf(this.kit, name) || context.state !== 'running' || this.state.mute || this.state.simple) return false;
        now = Date.now();
        if (this.last[name] !== undefined && now - this.last[name] < FX_COOL) return false;
        if (this.voices >= FX_VOICES) return false;
        this.last[name] = now;
        this.played.push(name);
        this.voices += 1;                               // counted from here: sounds asked at once share the six
        this.buffer(name).then(function (buffer) {
            if (!buffer || sounds.state.mute) {
                sounds.voices -= 1;
                return;
            }
            source = context.createBufferSource();
            source.buffer = buffer;
            gain = context.createGain();
            gain.gain.value = FX_SOUNDS[name] || 0.3;
            source.connect(gain);
            gain.connect(context.destination);
            source.onended = function () { sounds.voices -= 1; };
            source.start();
        }, function () { sounds.voices -= 1; });
        return true;
    };

    FxSounds.prototype.close = function () {
        this.unloop('weather');                               // the second round's loops end with the context
        this.unloop('terrain');
        this.coming = {};
        this.wanted = {weather: null, terrain: null};
        if (this.context && this.context.close) this.context.close().catch(function () {});
        this.context = null;
        this.buffers = {};
        this.last = {};
        this.voices = 0;
    };

    // -- the second round's loops (the spec's 6.1): under the table the weather's own sound and the terrain's, one voice each at most ------

    var FX_LOOP_FADE = 400, FX_LOOP_GAIN = {weather: 0.08, terrain: 0.05};
    /* how long a loop takes to come in and to go out (ms; of the spec's 300–500); the volume each role's is laid at (the spec's 0.08 / 0.05) */
    var LOOP_OF = {rain: 'amb_rain', sand: 'amb_wind_sand', snow: 'amb_wind_snow', electric: 'amb_electric'};
    /* the second pack's four loops and the weather or the terrain that lays each: the rain (雨天, 乞雨), the sandstorm, the snow, the electric terrain */

    /** The loops under the table as ``field`` has it now ({weather, terrain}: the model's own ids; null: off the table): each of the
     * two voices -- the weather's, the terrain's -- is read again (``sounded``).  Said whenever the model is drawn, and whenever what
     * allows a sound changes (the kit, the page's mute, the dynamic environment, the page's first touch). */
    FxSounds.prototype.loops = function (field) {
        this.wanted = {weather: field ? LOOP_OF[WEATHER_FX[field.weather]] || null : null,
                       terrain: field ? LOOP_OF[TERRAIN_FX[field.terrain]] || null : null};
        this.sounded('weather');
        this.sounded('terrain');
    };

    /** Both voices read again (``sounded``): for what may have changed -- the page let out, the kit. */
    FxSounds.prototype.again = function () {
        this.sounded('weather');
        this.sounded('terrain');
    };

    /** The voice of the role ``role`` ('weather', 'terrain') as it is now.  The loop wanted there sounds where it may -- the context
     * runs, the page is not muted, the dynamic environment is on, the level is not 极速, the page moves (nothing where it asked that
     * nothing animate, PENDING 177), 简易版 is off --, and the pack has the sound --, and goes on while the same sound is
     * wanted: the same virtual weather does not begin again.  Where it may not, or another is wanted there, the voice ends
     * (``unloop``).  A voice comes in over ``FX_LOOP_FADE`` once its sound is read, and is asked for once while it is coming; where
     * by then another is wanted or it may not sound any more, it does not: nothing is held over from before. */
    FxSounds.prototype.sounded = function (role) {
        var context = this.context, name = this.wanted[role], voice = this.looped[role], sounds = this, now, gain, source;
        if (!name || !context || !this.kit || !soundOf(this.kit, name) || context.state !== 'running' || this.state.mute || this.state.ambient === false
            || this.state.mode === 'fast' || this.state.reduced || this.state.simple) return this.unloop(role);
        if (voice && voice.name === name) return voice;
        if (this.coming[role] === name) return null;
        this.unloop(role);
        this.coming[role] = name;
        return this.buffer(name).then(function (buffer) {
            if (sounds.coming[role] === name) delete sounds.coming[role];
            if (!buffer || sounds.wanted[role] !== name || sounds.context !== context || context.state !== 'running' || sounds.state.mute
                || sounds.state.ambient === false || sounds.state.mode === 'fast' || sounds.state.reduced || sounds.state.simple
                || (sounds.looped[role] || {}).name === name) return sounds.unloop(role);
            source = context.createBufferSource();
            source.buffer = buffer;
            source.loop = true;
            gain = context.createGain();
            now = context.currentTime;
            gain.gain.setValueAtTime(0, now);
            gain.gain.linearRampToValueAtTime(FX_LOOP_GAIN[role], now + FX_LOOP_FADE / 1000);
            source.connect(gain);
            gain.connect(context.destination);
            voice = {name: name, source: source, gain: gain};
            /* a voice the browser ends by itself (its context closed under it) is not held for a sounding one */
            source.onended = function () {
                if ((sounds.looped[role] || {}).source === source) delete sounds.looped[role];
                try { if (gain.disconnect) gain.disconnect(); } catch (error) { /* gone with the context */ }
            };
            source.start();
            sounds.looped[role] = voice;
            return voice;
        }, function () {
            if (sounds.coming[role] === name) delete sounds.coming[role];
            return sounds.unloop(role);
        });
    };

    /** The voice of the role ``role`` ends: it fades out from where it is over ``FX_LOOP_FADE`` and stops; where the context is gone
     *  it stops at once, and where there was no voice nothing is done.  Null, always: no voice is had after it. */
    FxSounds.prototype.unloop = function (role) {
        var context = this.context, voice = this.looped[role], now, end;
        if (!voice) return null;
        delete this.looped[role];
        try {
            if (!context) {
                voice.source.stop();
                return null;
            }
            now = context.currentTime;
            end = now + FX_LOOP_FADE / 1000;
            voice.gain.gain.cancelScheduledValues(now);
            voice.gain.gain.setValueAtTime(voice.gain.gain.value, now);
            voice.gain.gain.linearRampToValueAtTime(0, end);
            voice.source.stop(end + 0.02);
        } catch (error) {                                             /* the context was closed under it: nothing sounds */
            return null;
        }
        return null;
    };

    // -- what is shown for what: the show reads the model ----------------------------------------------------------------

    function seatNow(seat, cards) {
        /* what the show looks at in a seat from one model to the next: everything the rules confirmed */
        var local = seat.environment || [];
        return {
            hp: seat.hp, most: seat.max_hp, alive: seat.alive, armour: seat.armour || 0, turned: !!seat.turned,
            hero: seat.hero.id, hand: seat.hand, name: seat.hero.name, cards: cards || [],
            states: seat.states.map(function (one) { return one.id; }),
            piles: seat.piles.map(function (one) { return [one.id, one.cards.length + one.hidden]; }),
            equips: seat.equips.map(function (card) { return card.id; }),
            judge: seat.judge.map(function (card) { return [card.id, card.kind]; }),
            spent: seat.hero.skills.filter(function (skill) { return skill.spent; }).map(function (skill) { return skill.id; }),
            skills: seat.hero.skills.map(function (skill) { return [skill.id, skill.name, skill.kind]; }),
            hazards: local.filter(function (one) { return one.slot === 'hazard'; }).map(function (one) { return one.kind; }),
            auras: local.filter(function (one) { return one.slot === 'aura'; }).map(function (one) { return one.kind; })
        };
    }

    function seatsNow(model) {
        var now = {};
        model.seats.forEach(function (seat) {
            now[seat.id] = seatNow(seat, seat.me ? model.hand.map(function (card) { return card.id; }) : []);
        });
        return now;
    }

    function fieldNow(model) {
        var found = {weather: null, terrain: null};
        ((model.table && model.table.field) || []).forEach(function (tile) { found[tile.id] = tile.kind; });
        return found;
    }

    function pileNow(model) {
        /* the top of the discard pile, as the model has it */
        var table = (model && model.table) || {};
        return {id: table.discard_top ? table.discard_top.id : null};
    }

    function inList(list, item) {
        return !!list && list.indexOf(item) >= 0;
    }

    function easeOut(u) {
        return 1 - (1 - u) * (1 - u);
    }

    /** How much a blow took, from what its cue says of it (``−2``, and ``0`` where the rules say nothing was lost); null
     * where it says no number. */
    function amountOf(text) {
        var found = /[\u2212\-\u2013]\s*(\d+)/.exec(text || '');
        return found ? Number(found[1]) : null;
    }
    /** What a blow is besides ordinary, from the rules' own sentence of it (``火属性``, ``雷属性``: ``NATURE_WORDS``); null
     * where the sentence says nothing of the kind -- an ordinary blow. */
    function natureOf(text) {
        return Object.keys(NATURE_WORDS).find(function (nature) { return (text || '').indexOf(NATURE_WORDS[nature]) >= 0; }) || null;
    }

    /** What is played for a card by the id of its kind: its own, or the general sign of a trick. */
    function specOf(kind) {
        return CARD_FX[kind] || CARD_FX['*'];
    }

    /** The show of one page: what the kit plays for the game the page shows (the comment at the top of this part). */
    function Show(page) {
        var show = this;
        this.page = page;
        this.client = page.client;
        this.state = {
            mode: 'standard', reduced: false, low: false, quality: 1, ambient: true, mute: false, shake: true, slow: 1,
            seats2: true, duel2: true, chain2: true, simple: false, step: 0,
            /* how far the page has stepped the second round's field down (the spec's 4.2; ``FX_STEPS``) */
            /* the second round's hazards and auras, its hot-blood state, its iron chain: the page's switches (false: the first round's way) */
            /* whether the page draws every card as words (简易版): the show is off with it */
            font: FX_FONT, field: {left: 0, top: 0, width: 0, height: 0}, stage: null, mine: null
        };
        /* what the canvases and the sounds are told at every frame: the level of the show, what the page asked, where
         * the table stands */
        this.front = new BattleFx(page.nodes.fxFront, null, page.client.art, this.state);
        this.front.onSound = function (name) { show.sound(name); };     /* what a job carries (``sound``) is heard as its first frame is drawn */
        /* a picture that a canvas waited for has come, or is known not to come: the frame that draws it is asked for.  Where nothing else
           moves -- 极速, a page that asked that nothing move, the last step of the ladder -- no other frame came before the next model, and a
           hazard's picture put on a seat while the player thinks stood empty until then */
        this.front.onPicture = function () { show.wake(); };
        this.front.air = function (context, time) { show.breathe(context, time); };
        this.front.sweep = function (context, job, age) { show.sandSweep(context, job, age); };
        /* a job that is no atlas of its own (the sandstorm's toll) is drawn by the show's own way */
        this.back = new FieldFx(page.nodes.fxBack, null, page.client.art, this.state);
        this.back.onPicture = function () { show.wake(); };          /* the weather's pictures: the same */
        this.sounds = new FxSounds(page.client.art, null);
        this.sounds.state = this.state;
        /* the page's 「减少动态」 read again the moment the system says it, not at the next model (PENDING 178): the settings
         * read it at every draw, but a page that waits long for an answer drew none -- the change of the query says it at once */
        this.motionQuery = root.matchMedia ? root.matchMedia('(prefers-reduced-motion: reduce)') : null;
        this.motionHandler = this.motionQuery && this.motionQuery.addEventListener ? function () {
            if (!show.disposed) show.settings();
        } : null;
        if (this.motionHandler) this.motionQuery.addEventListener('change', this.motionHandler);
        this.kit = undefined;
        /* the kit the client was last given (``give``); undefined before the first look */
        this.disposed = false;
        this.faults = 0;                    /* frames given up because something the show draws threw (``paint``): a probe reads it */
        this.time = 0;
        this.real = 0;                    /* the time that really passed (``tick``): the field of the second round keeps time by it */
        this.raf = null;
        this.last = 0;
        this.frames = {count: 0, ms: 0, most: 0};
        /* how many frames were drawn, what they cost together and what the longest cost (ms): what a probe of the page reads */
        this.lens = [];
        this.own = [];
        /* what a frame of the show's own cost, window by window (``learn``): the ladder of the second round's field is judged by it too */
        this.watched = 0;
        /* how long the window's frames have taken (``learn``) */
        this.calm = 0;
        this.calmMost = FX_CALM;
        this.risen = null;
        /* the calm windows counted at the step the page is on, how many of them in a row a step up takes, and the step the page rose to
           (null: none that it can fall back from) */
        this.probing = null;
        /* the wait at the last step of the ladder (``rest``) */
        this.timer = null;
        this.slowness = null;
        this.game = -1;
        this.reset();
        this.ticking = function (now) { show.tick(now); };
        if (root.document) {
            this.hearing = function () { show.sounds.unlock(); };
            page.element.addEventListener('pointerdown', this.hearing, true);
            page.element.addEventListener('keydown', this.hearing, true);
            this.seen = function () { if (root.document.hidden) show.sleep(); else show.wake(); };
            root.document.addEventListener('visibilitychange', this.seen);
            if (root.ResizeObserver) {
                this.watching = new ResizeObserver(function () { show.wake(); });
                this.watching.observe(page.nodes.body);
            }
        }
    }

    /** Forget the game that was (one that ended, or one the player left): nothing of it is shown in the next. */
    Show.prototype.reset = function () {
        this.before = null;
        /* the seats as the model before had them */
        this.cueKey = null;
        this.equipping = null;
        /* the equipment card whose cue was shown: heard with it, and not again as the next model has it in its slot */
        this.open = null;
        /* the use being resolved: its kind, who used it, whom it is for, how each came out (``told``) and the tag its
         * show is played under */
        this.judging = null;
        this.field = null;
        this.dodges = {};
        this.combo = {source: null, turn: 0, count: 0, most: 0};
        this.saving = {};
        this.tipsy = {};
        this.actors = {};
        this.figures = {damage: {}, saves: {}, skills: {}};
        this.count = 0;
        this.told = null;
        this.held = 0;
        this.pile = null;
        /* the top of the discard pile as the model before had it: what says a card taken off a seat lies on the pile
         * now (``onPile``) */
        this.ghosts = {};
        /* the pictures the canvas draws in place of their own on the cards, by seat: ``{kind, at, ms, …}`` -- a dodge, the
         * shake of a 决斗's answer */
        this.duels = [];
        /* the 决斗 being resolved, the innermost last */
        this.unchain();
        /* nothing of the iron chain: no batch, no lock, no break */
        this.clearSeats();
        /* and nothing stands over any seat (the second round's 5) */
        this.front.clear();
        this.front.standing = [];
        this.back.set(null, null);
        this.state.slow = 1;
        this.rest();                    // a page at the last step of the ladder begins its wait for the step above as the game begins
    };

    Show.prototype.give = function (kit) {
        this.kit = kit;
        this.front.set(kit, this.client.art);
        this.back.kit = kit || null;
        this.back.underKey = '';
        this.sounds.set(kit, this.client.art);
        this.warmed = false;
        /* the kit's common atlases are asked for once the first model was read with it (``draw``): the weather and what stands on the
           table ask for their pictures first (the spec's 4.2: 初始解码优先当前天气和在场状态) */
    };

    Show.prototype.dispose = function () {
        this.disposed = true;                 // never a frame again, whatever asks for one after the page is gone
        if (this.motionHandler) this.motionQuery.removeEventListener('change', this.motionHandler);
        this.sleep();
        this.untimer();
        if (this.watching) this.watching.disconnect();
        if (this.hearing) {
            this.page.element.removeEventListener('pointerdown', this.hearing, true);
            this.page.element.removeEventListener('keydown', this.hearing, true);
            root.document.removeEventListener('visibilitychange', this.seen);
        }
        this.sounds.close();
    };

    Show.prototype.untimer = function () {
        if (this.timer) root.clearTimeout(this.timer);
        if (this.slowness) root.clearTimeout(this.slowness);
        (this.passed || []).forEach(function (id) { root.clearTimeout(id); });
        this.passed = [];
        if (this.probing) root.clearTimeout(this.probing);      // the wait at the last step of the ladder (``rest``)
        this.probing = null;
        this.timer = this.slowness = null;
    };

    /** Ask for ``what`` in ``ms`` (``Show.pose`` when a motion is over): kept with the show's timers, that leaving the table
     *  ends it with the rest. */
    Show.prototype.later = function (what, ms) {
        var show = this, id = root.setTimeout(function () {
            show.passed = (show.passed || []).filter(function (one) { return one !== id; });
            what();
        }, ms);
        (this.passed = this.passed || []).push(id);
    };

    /** What the canvases are told: the settings the player kept, whether anything is to move (the page asked that nothing
     * animate), and whether the page is short of power (a phone's layout, or a machine of few cores). */
    Show.prototype.settings = function () {
        var client = this.client, show = client.show || {}, state = this.state, page = this.page;
        var mode = inList(FX_MODES, show.mode) ? show.mode : 'standard';
        var was = {mode: state.mode, ambient: state.ambient, reduced: state.reduced, field2: state.field2, mute: state.mute,
                   seats2: state.seats2, duel2: state.duel2, chain2: state.chain2, simple: state.simple};
        var seats2 = show.seats2 !== false, duel2 = show.duel2 !== false, chain2 = show.chain2 !== false;     /* the second round's hazards and
            auras, its hot-blood state, its iron chain */
        var simple = !!client.simple;                          /* 简易版: the show is off with it (PENDING 170) */
        if (mode !== state.mode || seats2 !== state.seats2 || duel2 !== state.duel2 || chain2 !== state.chain2) this.front.standing = [];      // another level, another way: what stands is read again
        state.mode = mode;
        state.ambient = show.ambient !== false;
        state.mute = !!show.mute;
        state.shake = show.shake !== false;
        state.reduced = page.moves ? !page.moves() : false;
        state.field2 = show.field2 !== false;                   // the second round's field; false: the first round's (the way back)
        state.seats2 = seats2;                                 // the second round's hazards and auras; false: the first round's (the way back)
        state.duel2 = duel2;                                   // the second round's hot-blood state; false: the first round's (the way back)
        state.chain2 = chain2;                                 // the second round's iron chain; false: the first round's (the way back)
        state.simple = simple;
        if (was.mode !== state.mode || was.ambient !== state.ambient || was.reduced !== state.reduced || was.field2 !== state.field2) {
            /* another level, the dynamic field turned on or off, the page asked that nothing move (or move again): the field
             * behind the cards is drawn as it stands now, at once -- nothing of the level before stays on its canvas -- and
             * it goes on drawing while anything moves in it; an effect in flight is dropped in 极速 and where nothing is to
             * move, a number or a word never */
            if (state.mode === 'fast' || state.reduced) this.front.jobs = this.front.jobs.filter(function (job) { return !!job.text; });
            this.back.draw(this.time, this.real);
            if (this.back.busy() || this.front.busy()) this.wake();
        }
        if (seats2 !== was.seats2 || duel2 !== was.duel2 || chain2 !== was.chain2) this.wake();          /* one frame more: what stood a way that is no
            longer wanted is taken off the canvas */
        if (was.mute !== state.mute || was.ambient !== state.ambient || was.field2 !== state.field2 || was.mode !== state.mode
            || was.reduced !== state.reduced || was.simple !== state.simple)                   /* the second round's loops: muted, or the
            dynamic environment off, or the first round's field asked for, or 极速, or a page that asked that nothing move, or 简易版 on,
            they end; back, they begin again (the spec's 6.1; PENDING 177/170) */
            this.sounds.loops(state.field2 && state.mode !== 'fast' && !state.reduced && !state.simple ? this.field : null);
        state.low = state.low || !!(page.flows && page.flows()) || !!(root.navigator && root.navigator.hardwareConcurrency && root.navigator.hardwareConcurrency <= 4);
        if (state.low && !state.lowFrom) {                     /* a page short of power from the start begins one step down the ladder
            (no cloud of dust); what it measures from there decides the rest */
            state.lowFrom = true;
            if (!state.step) state.step = 1;
        }
        state.font = (page.element && page.element.classList && page.element.classList.contains('has-font') ? DISPLAY + ', ' : '') + FX_FONT;
        if (page.element && page.element.classList) {
            /* the style sheet moves a card only under has-fx: the level is not 极速, the page moves and 简易版 is off (the cards' own motion
             * is not the kit's: a theme without it shakes and steps as the page always did) */
            page.element.classList.toggle('has-fx', !state.reduced && mode !== 'fast' && !state.simple);
        }
    };

    Show.prototype.flew = function () {
        /* a card flew to the stage, to the pile or into a slot (``Page.flyCards``) */
        this.sound('card_move');
    };

    /** Where the table, the stage and my own card stand: the field anything is drawn in. */
    Show.prototype.measure = function () {
        var nodes = this.page.nodes, table = nodes.table && nodes.table.getBoundingClientRect(), mine, own, stage;
        if (!table || !table.width) return;
        mine = this.page.plateOf(this.client.model.me);
        own = mine && mine.getBoundingClientRect();
        stage = nodes.stage && nodes.stage.getBoundingClientRect();
        this.state.field = {left: table.left, top: table.top, width: table.width, height: table.height};
        this.state.stage = stage && stage.width ? {left: stage.left, top: stage.top, width: stage.width, height: stage.height} : null;
        this.state.mine = own && own.width ? {left: own.left, top: own.top, width: own.width, height: own.height} : null;
    };

    // the clock of the show

    /** How fast the show's clock runs against the page's: the speed chosen, and slower for a moment at a victory. */
    Show.prototype.pace = function () {
        return (this.client.speed || 1) * this.state.slow;
    };

    /** Whether a game is on the table: only then does the show run -- the set-up, the draft and the end put nothing on the
     * canvases and ask for no frame (the field is alive wherever the kit is: woken off the table, it would have gone
     * round drawing nothing). */
    Show.prototype.live = function () {
        var client = this.client;
        return client.screen === 'game' && !!client.model && !client.model.draft && !client.simple;        /* 简易版: the show is off with it (PENDING 170);
            a model drawn while it is on is quiet()ed -- the canvases emptied, the loops ended -- and nothing is read or drawn */
    };

    /** Both canvases for this frame.  Nothing the show draws may stop the page or the show itself: what throws is given
     * up -- the jobs and the standing lines of the canvas over the table are let go, the field draws nothing more until
     * its layers are set again --, said in the console (``FX_FAULTS_SAID`` times at most: not sixty times a second) and
     * counted in ``faults``, which the probes of the round read.  An exception let out of a frame stopped the loop with a
     * half-drawn effect standing on the canvas until the next model came (2026-12-29, the last chain of the round: an
     * atlas let go of while its effect played, on a page hurried to a window). */
    Show.prototype.paint = function () {
        var front = this.front, back = this.back;
        try {
            front.draw(this.time);
        } catch (error) {
            front.jobs = [];
            front.standing = [];
            this.dropGhosts();
            this.fault(error);
        }
        try {
            back.draw(this.time, this.real);
        } catch (error) {
            back.hushed = true;
            this.fault(error);
        }
    };

    Show.prototype.fault = function (error) {
        this.faults += 1;
        if (this.faults <= FX_FAULTS_SAID && root.console && root.console.error) {
            root.console.error('the battle\'s show gave up a frame: ' + (error && error.message ? error.message : error));
        }
    };

    /** Ask for a frame if none is asked for (none off the table, none once disposed, none while the page is hidden). */
    Show.prototype.wake = function () {
        if (this.disposed || !this.live() || this.raf !== null || !root.requestAnimationFrame || (root.document && root.document.hidden)) return;
        this.raf = root.requestAnimationFrame(this.ticking);
    };

    Show.prototype.sleep = function () {
        if (this.raf !== null && root.cancelAnimationFrame) root.cancelAnimationFrame(this.raf);
        this.raf = null;
        this.last = 0;
    };

    Show.prototype.tick = function (now) {
        var real, cost, from;
        this.raf = null;
        if (this.disposed || root.document && root.document.hidden || !this.live()) {      // off the table: nothing, and no more is asked for
            this.last = 0;
            return;
        }
        /* the show's clock is the page's own (a motion of the style sheet beside it runs on that): a long frame makes
         * nothing slower */
        real = this.last ? now - this.last : 16.7;
        this.last = now;
        this.frames.count += 1;
        from = root.performance ? root.performance.now() : now;
        this.time += real * this.pace();                          /* the show's clock: one-shot animations, as fast as the game is played */
        this.real += real;                                       /* and the time that really passed: the weather and the standing life */
        this.paint();
        cost = root.performance ? root.performance.now() - from : 0;
        this.frames.ms += cost;
        if (cost > this.frames.most) this.frames.most = cost;
        if (this.front.jobs.length || this.front.standing.length || this.back.layers.length) this.learn(cost, real);
        if (this.front.busy() || this.back.busy()) this.wake();          // which asks for none off the table
        else this.last = 0;
    };

    /** Watch the frames while anything is drawn (``FX_WATCH`` of them): where drawing a frame costs much, or the page's own
     * frames are long, the page draws less (fewer particles, the canvases at a pixel to a pixel) and where they are cheap
     * again it draws what it did -- never skipping what says how an action came out. */
    Show.prototype.learn = function (cost, real) {
        var mean, own, step, most;
        if (this.state.reduced) return;
        this.lens.push(Math.max(cost, real));
        this.own.push(cost);
        this.watched += real;
        if (this.lens.length < FX_WATCH && (!this.laddered() || this.lens.length < FX_WATCH_LEAST || this.watched < FX_WATCH_MS)) return;
        this.lens.sort(function (one, other) { return one - other; });
        this.own.sort(function (one, other) { return one - other; });
        mean = this.lens[Math.floor(this.lens.length / 2)];
        own = this.own[Math.floor(this.own.length / 2)];
        this.lens = [];
        this.own = [];
        this.watched = 0;
        step = this.state.step || 0;
        most = this.calmMost || FX_CALM;
        if (this.laddered()) {
            if (step < FX_STEPS && (mean > 30 || own > FX_FRAME_BUDGET)) {
                /* a window of frames that came late, or whose show cost more than the budget of a frame (the spec's 4.2): the second round's
                   field goes one step down its ladder before anything of the first round's own measure is given up.  A climb that fails -- the
                   page falls back within ``FX_CALM`` calm windows of the step it rose to -- doubles the calm the next climb needs
                   (``calmMost``): a page on the edge of its budget does not swing between two steps; a slide that goes on is not counted
                   step by step */
                if (this.risen === step && this.calm < FX_CALM) this.calmMost = Math.min(FX_CALM_MOST, most * 2);
                this.state.step = step + 1;
                this.calm = 0;
                this.risen = null;
                this.back.underKey = '';
                this.rest();                                    // at the last step nothing moves: the page waits, then tries again
                return;
            }
            /* on time, and the show's own share of the frame well within its budget: so many windows in a row take the page one step up
               (``FX_CALM`` after a quiet start); held twice as long at the step it rose to, the page is trusted a little more */
            this.calm = mean < 18.5 && own < FX_FRAME_BUDGET / 2 ? this.calm + 1 : 0;
            if (this.risen !== null && this.calm === 2 * most) {
                this.calmMost = Math.max(FX_CALM, Math.round(most / 2));
                this.calm = 0;
                this.risen = null;
            } else if (step > 0 && this.calm === most) this.rise(step - 1);
        }
        if (mean > 30 && this.state.quality > 0.5) this.state.quality = Math.max(0.5, this.state.quality - 0.25);
        else if (mean < 14 && this.state.quality < 1) this.state.quality = Math.min(1, this.state.quality + 0.25);
        else return;
        this.back.underKey = '';
    };

    /** Whether the second round's field is the one drawn on this page: then its ladder (``state.step``, ``FX_STEPS``) is what a slow page steps
     *  down, before the first round's own measure. */
    Show.prototype.laddered = function () {
        return this.back.second();
    };

    /** One step up the ladder, to ``to``: by calm windows (``learn``) or by the wait at the last step (``tryAgain``).  The page is at a step it
     *  rose to (``risen``) until it falls back or is trusted again. */
    Show.prototype.rise = function (to) {
        this.state.step = to;
        this.calm = 0;
        this.risen = to;
        this.back.underKey = '';
        this.rest();
    };

    /** The last step of the ladder: nothing moves, so no frame is drawn and nothing would be measured -- the page could never climb.  It waits
     *  as long as ``calmMost`` calm windows take at sixty frames a second, then tries the step above (``tryAgain``): the field lives again and
     *  is measured as any other; late again, it is back here -- a failed climb -- and waits twice as long.  At another step, or with nothing of
     *  it to wait for, the wait that was set is taken back.  It is one of the show's timers: leaving the table ends it, and the next model read at
     *  the table sets it again (``draw``).  Off the table or hidden, the step above is not tried: nothing would be measured there. */
    Show.prototype.rest = function () {
        var show = this;
        if (this.probing) root.clearTimeout(this.probing);
        this.probing = null;
        if ((this.state.step || 0) < FX_STEPS) return;
        this.probing = root.setTimeout(function () {
            show.probing = null;
            if (show.disposed) return;
            if (show.live() && !(root.document && root.document.hidden)) show.tryAgain();
            else show.rest();                                  // off the table or hidden: nothing would be measured; the wait begins again
        }, (this.calmMost || FX_CALM) * FX_WATCH * 1000 / 60);
    };

    /** The wait at the last step is over: one step up, and a frame. */
    Show.prototype.tryAgain = function () {
        if (this.disposed || (this.state.step || 0) < FX_STEPS) return;
        this.rise(FX_STEPS - 1);
        this.wake();
    };

    // what the page asks of the show

    /** Called at the end of ``drawGame``: the settings, the places, what the cards wear -- and, for a model that is new,
     * the show of what came with it.  A model drawn again (a click, a resize) shows nothing anew: nothing is told twice. */
    Show.prototype.draw = function () {
        var client = this.client, model = client.model, now;
        this.settings();
        if (client.fx !== this.kit) this.give(client.fx);
        if (!this.live()) {
            this.quiet();
            return;
        }
        if ((this.state.step || 0) >= FX_STEPS && !this.probing) this.rest();   /* back at a table the page left at the last step, or after a banner
            ended the wait: it begins again with the model read */
        this.measure();
        if (client.game !== this.game) {
            this.game = client.game;
            this.reset();
        }
        if (!this.warmed && this.state.field2) this.back.askAhead(fieldNow(model));   /* a page's first model: the pictures of the weather and the terrain it lays, before all else that is decoded for it (the spec's 4.2: 初始解码优先当前天气) */
        this.poseAll(model);
        this.standing(model);
        /* a model drawn again (a click, a resize) shows nothing anew: nothing is told twice -- save where the page left the table and came back
           to the same game and the same model: off the table the field was let go of (``quiet``), and the model lays it again as it stands */
        if (this.told === model.seq && this.before) return;
        this.told = model.seq;
        now = seatsNow(model);
        if (this.before) this.tell(model, now);
        else this.laid(model);                           /* the game's first model on this page: the weather and the terrain that stand are laid as they stand */
        this.before = now;
        /* what the model's news made (a 闪: the copy of a picture the canvas draws from now on) stands from this frame: the
         * list of what stands is made again after the news, not before it alone */
        this.standing(model);
        if (!this.warmed) {                                     /* the first model read since the kit was given: now the kit's common atlases, after the
            weather and what stands asked for their pictures (the spec's 4.2: 初始解码优先当前天气和在场状态) */
            this.warmed = true;
            if (this.kit) this.front.preload(FX_PRELOAD);
        }
        this.wake();
        if (root.document) {
            /* what a probe of the page reads off its element: the frames drawn, what was dropped for want of room; the page's step down the
               ladder (the spec's 4.2) and whether it waits there to try the step above; the pictures decoded on the canvas over the table,
               and how many of them what stands draws (the spec's 4.2: 单独记录常驻角色图集数量) */
            this.page.element.setAttribute('data-show', JSON.stringify({frames: this.frames.count, longest: Math.round(this.frames.most),
                lost: this.front.lost, playing: this.front.jobs.length, level: this.state.mode, quality: this.state.quality, step: this.state.step || 0,
                waiting: !!this.probing, atlases: this.front.order.length, resident: this.front.resident()}));
        }
    };

    /** Off the table: nothing is shown and nothing is kept (the design's 10: leaving the table ends every animation, timer
     * and sound, and the next game starts from its own first model). */
    Show.prototype.quiet = function () {
        this.unchain();
        this.front.clear();
        this.front.standing = [];
        this.back.set(null, null);
        this.unbanner();
        this.untimer();
        this.state.slow = 1;
        this.before = null;
        this.cueKey = null;
        this.open = null;
        this.judging = null;
        this.equipping = null;
        this.field = null;
        this.sounds.loops(null);                              // off the table: no loop sounds (the spec's 6.1)
        this.held = 0;
        this.pile = null;
        this.ghosts = {};
        this.duels = [];
        this.clearSeats();
    };

    Show.prototype.sound = function (name) {
        this.sounds.play(name);
    };

    Show.prototype.turn = function () {
        return (this.client.model && this.client.model.turn) || 0;
    };

    /** The id of the kind a card was used AS: its own, or -- where the cue names another card (国色's 乐不思蜀 out of a
     * 诸葛连弩, 武圣's 杀 out of a red card, 朱雀羽扇's 火杀 out of a 杀) -- that of the card of the name in the codex.
     * A plain 杀 is never a fire one nor a thunder one by accident: only the kind says what a blow is. */
    Show.prototype.kindOf = function (card, name) {
        var byName = this.byName;
        if (!byName) {
            byName = this.byName = {};
            ((this.client.codex && this.client.codex.tabs) || []).forEach(function (tab) {
                tab.groups.forEach(function (group) {
                    group.entries.forEach(function (entry) { if (entry.card && entry.name) byName[entry.name] = entry.id; });
                });
            });
        }
        return (name && byName[name]) || (card ? card.kind : null);
    };

    // the places things are played at: anchors, functions that follow the cards wherever the layout puts them

    Show.prototype.figure = function (id) {
        /* the middle of the portrait of the seat ``id`` -- of its sprite where it has one: where an effect lands */
        var plate = this.page.plateOf(id), part = plate && (plate.querySelector('.sk-sprite') || plate.querySelector('.sk-portrait'));
        var box = part && part.getBoundingClientRect();
        return box ? {x: box.left + box.width / 2, y: box.top + box.height / 2} : null;
    };

    Show.prototype.cardOf = function (id) {
        /* the card of the seat ``id``: an effect played on it is larger than it by ``FX_SIZE_PLATE`` at most */
        var plate = this.page.plateOf(id);
        return plate ? function () { return plate.getBoundingClientRect(); } : null;
    };

    Show.prototype.crest = function (id) {
        /* where a number rises from: the middle of the portrait, where the effect lands -- the kit's own reference draws
         * its numbers 12 px above that and rising (``BattleFx.write``).  Not the top of the card: a seat of the top row
         * stands at the table's edge, and a number above its card would be outside the field anything is drawn in. */
        return this.figure(id);
    };

    Show.prototype.corner = function (id) {
        /* inside the top right corner of the card of the seat ``id``, under its badge: where a small count stands */
        var plate = this.page.plateOf(id);
        return plate ? function () {
            var box = plate.getBoundingClientRect();
            return {x: box.left + box.width - 22, y: box.top + 44};
        } : null;
    };

    Show.prototype.middle = function () {
        /* the middle of the cards on the stage (of the stage itself where it shows none) */
        var nodes = this.page.nodes, shown = nodes.stageCards && nodes.stageCards.children, box;
        box = shown && shown.length ? shown[shown.length - 1].getBoundingClientRect() : nodes.stage && nodes.stage.getBoundingClientRect();
        return box && box.width ? {x: box.left + box.width / 2, y: box.top + box.height / 2} : null;
    };

    Show.prototype.anchor = function (name) {
        /* a method of the show (``middle``) as an anchor: it is called with its show, wherever it is asked from */
        var show = this;
        return function () { return show[name](); };
    };

    Show.prototype.stageCard = function () {
        /* the last card on the stage: its box */
        var nodes = this.page.nodes, shown = nodes.stageCards && nodes.stageCards.children, node = shown && shown.length ? shown[shown.length - 1] : null;
        return node ? function () { return node.getBoundingClientRect(); } : null;
    };

    Show.prototype.foot = function (id) {
        /* the judgement area of the seat ``id`` (the foot of its portrait): where a delayed trick lies */
        var plate = this.page.plateOf(id), part = plate && plate.querySelector('.sk-plate-foot'), box = part && part.getBoundingClientRect();
        return box && box.width ? {x: box.left + Math.min(box.width / 2, 22), y: box.top + box.height / 2} : null;
    };

    // the cards of the seats: what they do

    var MOTION_MS = {lunging: FX_LUNGE_MS, recoiling: FX_RECOIL_MS, stung: FX_RECOIL_MS, dodging: FX_DODGE_R2,
                     falling: FX_FAINT_MS, flipping: FX_FLIP_MS};
    /* how long each motion of a card takes at speed 1 */

    Show.prototype.ms = function (base) {
        return Math.max(40, Math.round(base / Math.max(1, this.client.speed || 1)));
    };

    /** The seat ``id``'s card does ``kind`` of motion: ``lunge`` towards its target (``x``, ``y``: how far), ``recoil``
     * back from a blow, ``stung`` a blow that lights it and moves it not (the page asked that nothing shake), ``dodge`` a
     * step aside, ``recover``, ``fall``, ``flip``.  Nothing where nothing is to move or in 极速. */
    Show.prototype.act = function (id, kind, options) {
        var show = this;
        options = options || {};
        if (!id || this.state.reduced || this.state.mode === 'fast') return;
        if (kind === 'recoiling' && !this.state.shake) kind = 'stung';
        var ms = this.ms(options.ms || MOTION_MS[kind]);
        this.actors[id] = this.actors[id] || {};
        this.actors[id].motion = {kind: kind, at: Date.now(), ms: ms, x: options.x || 0, y: options.y || 0};
        this.pose(id);
        this.later(function () { show.pose(id); }, ms + 40);      // the class goes when the motion is over
    };

    /** The way from the card of ``source`` to that of ``target``: how long and which way. */
    Show.prototype.way = function (source, target) {
        var from = source ? this.figure(source) : null, to = this.figure(target);
        if (!from || !to) return null;
        return {length: Math.hypot(to.x - from.x, to.y - from.y), x: to.x - from.x, y: to.y - from.y};
    };

    /** The card of ``source`` goes towards its target by 8 to 20 px and comes back (the design's 4: an attack). */
    Show.prototype.lunge = function (source, target) {
        var way = this.way(source, target), reach;
        if (!way || way.length < 1) return;
        reach = Math.min(20, Math.max(8, way.length * 0.06));
        this.act(source, 'lunging', {x: way.x / way.length * reach, y: way.y / way.length * reach});
    };

    /** The card of ``target`` gives back 4 to 9 px, away from ``source``, and its portrait lights up (受伤). */
    Show.prototype.recoil = function (target, source) {
        var way = this.way(source, target), reach;
        if (!way || way.length < 1) return this.act(target, 'stung');
        reach = Math.min(9, Math.max(4, way.length * 0.03));
        this.act(target, 'recoiling', {x: -way.x / way.length * reach, y: -way.y / way.length * reach});
    };

    /** The picture of the seat ``id`` as the canvas over the table can draw it: its sprite (the page's own image), or the
     * portrait its card shows as a background -- decoded once more for the canvas, asked for the first time it is wanted
     * (``pictures``; every seat is asked at every model, long before anything needs it).  Null where there is none, or where
     * it is not decoded yet. */
    Show.prototype.pictureOf = function (id) {
        var plate = this.page.plateOf(id), part = plate && (plate.querySelector('.sk-sprite') || plate.querySelector('.sk-portrait'));
        var found, url, image;
        if (!part || !root.Image) return null;
        if (part.classList.contains('sk-sprite')) {
            return part.complete && part.naturalWidth ? {image: part, part: part, sprite: true} : null;
        }
        found = /url\((['"]?)(.*?)\1\)/.exec((root.getComputedStyle ? root.getComputedStyle(part).backgroundImage : '') || '');
        /* the layers as the style sheet lists them: the veil, the portrait (the one address), the ground */
        if (!found) return null;
        url = found[2];
        this.pictures = this.pictures || {};
        image = this.pictures[url];
        if (!image) {
            image = new Image();
            image.src = url;
            this.pictures[url] = image;
            return null;
        }
        return image.complete && image.naturalWidth ? {image: image, part: part, sprite: false} : null;
    };

    /** The box of the picture of the seat ``id`` on the page: the sprite's, or the portrait's. */
    Show.prototype.pictureBox = function (id) {
        var plate = this.page.plateOf(id), part = plate && (plate.querySelector('.sk-sprite') || plate.querySelector('.sk-portrait'));
        var box = part && part.getBoundingClientRect();
        return box && box.width ? box : null;
    };

    /** The ghost of the seat ``id`` while it is on: one whose picture there is, and whose time is not over. */
    Show.prototype.livingGhost = function (id) {
        var ghost = this.ghosts[id];
        return !!(ghost && ghost.picture && this.time - ghost.at < ghost.ms);
    };

    Show.prototype.dropGhosts = function () {
        /* a frame of the canvas over the cards threw (``paint``): the pictures it draws in place of their own are given back */
        this.ghosts = {};
        if (root.document) Object.keys(this.actors).forEach(this.pose, this);
    };

    /** The picture drawn at (``x``, ``y``) -- the canvas's own coordinates -- as it stands on its card: the sprite whole, the
     * portrait covering its box, centred and from its top (as the style sheet lays it). */
    Show.prototype.paintPicture = function (context, picture, x, y) {
        var box = picture.part.getBoundingClientRect(), image = picture.image, side, sw, sh, fit, veil;
        if (picture.sprite) {
            /* as the style sheet fits it in the window: whole, centred, and smaller only where it does not fit */
            fit = Math.min(box.width / image.naturalWidth, box.height / image.naturalHeight);
            return context.drawImage(image, x + (box.width - image.naturalWidth * fit) / 2, y + (box.height - image.naturalHeight * fit) / 2,
                                     image.naturalWidth * fit, image.naturalHeight * fit);
        }
        side = Math.max(box.width / image.naturalWidth, box.height / image.naturalHeight);
        sw = box.width / side;
        sh = box.height / side;
        context.drawImage(image, (image.naturalWidth - sw) / 2, 0, sw, sh, x, y, box.width, box.height);
        /* the veil the style sheet lays over the portrait -- its foot kept readable --, for the copy stands over the card's */
        veil = context.createLinearGradient(0, y, 0, y + box.height);
        veil.addColorStop(0, 'rgba(17, 44, 38, 0)');
        veil.addColorStop(0.55, 'rgba(17, 44, 38, 0)');
        veil.addColorStop(0.75, 'rgba(17, 44, 38, 0.16)');
        veil.addColorStop(1, 'rgba(17, 44, 38, 0.92)');
        context.fillStyle = veil;
        context.fillRect(x, y, box.width, box.height);
    };

    /** The window of the picture ``picture`` at (``x``, ``y``) as a path -- rounded as the style sheet rounds it --: what
     * is drawn of the picture on the canvas is kept inside it. */
    Show.prototype.pathPicture = function (context, picture, x, y) {
        var box = picture.part.getBoundingClientRect(), radius = 0, found;
        if (!picture.sprite && root.getComputedStyle) {
            found = /^([\d.]+)px/.exec(root.getComputedStyle(picture.part).borderTopLeftRadius || '');
            radius = found ? Math.min(parseFloat(found[1]), box.width / 2, box.height / 2) : 0;
        }
        context.beginPath();
        if (!radius) return context.rect(x, y, box.width, box.height);
        context.moveTo(x + radius, y);
        context.arcTo(x + box.width, y, x + box.width, y + box.height, radius);
        context.arcTo(x + box.width, y + box.height, x, y + box.height, radius);
        context.arcTo(x, y + box.height, x, y, radius);
        context.arcTo(x, y, x + box.width, y, radius);
        context.closePath();
    };

    /** The picture of a ghost washed pale cyan, on a canvas of its own (made once a dodge): its afterimage. */
    Show.prototype.tinted = function (ghost) {
        var picture = ghost.picture, box = picture.part.getBoundingClientRect(), context;
        if (!ghost.sheet && root.document) {
            ghost.sheet = document.createElement('canvas');
            ghost.sheet.width = Math.max(1, Math.round(box.width));
            ghost.sheet.height = Math.max(1, Math.round(box.height));
            context = ghost.sheet.getContext('2d');
            this.paintPicture(context, picture, 0, 0);
            context.globalCompositeOperation = 'source-atop';
            context.fillStyle = 'rgba(150, 228, 240, 0.6)';
            context.fillRect(0, 0, ghost.sheet.width, ghost.sheet.height);
        }
        return ghost.sheet || null;
    };

    /** One frame of a picture the canvas draws in place of its own on the card (``ghosts``), ``time`` on the show's clock: the
     * dodge -- the picture aside and half-seen, its afterimage where it stood, two lines of speed --, or the shake of a
     * 决斗's answer. */
    Show.prototype.ghost = function (context, fx, ghost, time) {
        var age = time - ghost.at, box = ghost.picture.part.getBoundingClientRect(), sheet, u, back, k, alpha, cx, cy, length;
        if (age < 0 || age >= ghost.ms || !box.width) return;
        if (ghost.kind === 'quiver') {
            k = 1 - age / ghost.ms;
            context.save();
            context.globalCompositeOperation = 'source-over';
            this.pathPicture(context, ghost.picture, box.left - fx.box.left, box.top - fx.box.top);
            context.clip();
            this.paintPicture(context, ghost.picture, box.left - fx.box.left + FX_QUIVER_PX * k * Math.sin(age / 28),
                              box.top - fx.box.top + FX_QUIVER_PX * k * Math.cos(age / 23));
            context.restore();
            return;
        }
        u = age < FX_DODGE_TOP ? age / FX_DODGE_TOP : (age - FX_DODGE_TOP) / (FX_DODGE_BACK - FX_DODGE_TOP);
        sheet = age < FX_DODGE_BACK ? this.tinted(ghost) : null;
        context.save();
        context.globalCompositeOperation = 'source-over';
        if (sheet) {
            /* the afterimage: 0.34 and then 0.18, gone by 220 -- inside the window of the picture where it stood */
            context.globalAlpha = age < FX_DODGE_TOP ? FX_DODGE_GHOST + (FX_DODGE_FADED - FX_DODGE_GHOST) * u : FX_DODGE_FADED * (1 - u);
            this.pathPicture(context, ghost.picture, box.left - fx.box.left, box.top - fx.box.top);
            context.clip();
            context.drawImage(sheet, box.left - fx.box.left, box.top - fx.box.top, box.width, box.height);
            context.restore();
            context.save();
            context.globalCompositeOperation = 'source-over';
        }
        if (age >= FX_DODGE_TOP && age < FX_DODGE_BACK) {
            /* two lines of speed, behind the picture, going out with the afterimage (outside its window: not kept in it) */
            cx = box.left + box.width / 2 - fx.box.left;
            cy = box.top + box.height / 2 - fx.box.top;
            length = 14 + 8 * (1 - u);
            context.strokeStyle = 'rgba(160, 232, 244, ' + (0.6 * (1 - u)).toFixed(3) + ')';
            context.lineWidth = 1.5;
            context.lineCap = 'round';
            context.globalAlpha = 1;
            [-0.28, 0.2].forEach(function (share) {
                var ox = -ghost.y * box.height * share, oy = ghost.x * box.height * share;       // across the way
                context.beginPath();
                context.moveTo(cx + ox - ghost.x * box.width * 0.2, cy + oy - ghost.y * box.width * 0.2);
                context.lineTo(cx + ox - ghost.x * (box.width * 0.2 + length), cy + oy - ghost.y * (box.width * 0.2 + length));
                context.stroke();
            });
        }
        /* the picture itself: aside as far as it goes by 95, 40 % of the way back by 220, home by 360; half-seen at the extreme.
         * The way home is its own stretch, from 220 to 360 (``back``): measured from 95 like the way back, it stood at its end
         * the moment it began -- the picture snapped home at 220 and went on past it to the other side */
        back = age < FX_DODGE_BACK ? 0 : (age - FX_DODGE_BACK) / (FX_DODGE_R2 - FX_DODGE_BACK);
        k = age < FX_DODGE_TOP ? easeOut(u) : age < FX_DODGE_BACK ? 1 - 0.6 * u : 0.4 * (1 - back);
        alpha = age < FX_DODGE_TOP ? 1 + (FX_DODGE_SEEN - 1) * u : age < FX_DODGE_BACK ? FX_DODGE_SEEN + (0.8 - FX_DODGE_SEEN) * u : 0.8 + 0.2 * back;
        context.restore();
        context.save();
        context.globalCompositeOperation = 'source-over';
        context.globalAlpha = alpha;
        this.pathPicture(context, ghost.picture, box.left - fx.box.left + ghost.x * k, box.top - fx.box.top + ghost.y * k);
        context.clip();
        this.paintPicture(context, ghost.picture, box.left - fx.box.left + ghost.x * k, box.top - fx.box.top + ghost.y * k);
        context.restore();
    };

    /** The seat ``target`` gets out of the way of what ``source`` dealt (闪避; the spec's 3.3): only its PICTURE moves -- aside
     * of the way from ``source``, across it, towards the side where it keeps the most room inside the field, by 24 px at
     * most and a 24th of its width -- and comes back; half-seen at the extreme, with its afterimage where it stood for the
     * first 220 ms.  The canvas over the table draws both (``ghost``) and the picture's own on the card is hidden meanwhile
     * (``is-ghosting``); the frame, the name and the count of the hand stay where they are.  Where the picture is not decoded
     * yet only the card's own class says the dodge.  A second 闪 while one is on begins anew: the copy before is let go. */
    Show.prototype.afterimage = function (target, source) {
        var way = this.way(source, target), box = this.pictureBox(target), field = this.state.field, best = null, reach;
        if (!way || way.length < 1 || this.state.reduced || this.state.mode === 'fast') return this.act(target, 'dodging');
        [1, -1].forEach(function (sign) {
            var x = -way.y / way.length * sign, y = way.x / way.length * sign;
            var room = box && field.width ? Math.min(x > 0 ? (field.left + field.width - box.right) / x : x < 0 ? (box.left - field.left) / -x : Infinity,
                                                     y > 0 ? (field.top + field.height - box.bottom) / y : y < 0 ? (box.top - field.top) / -y : Infinity) : Infinity;
            if (!best || room > best.room) best = {x: x, y: y, room: room};
        });
        reach = Math.max(0, Math.min(FX_DODGE_REACH, box ? box.width * FX_DODGE_SHARE : FX_DODGE_REACH, best.room));
        this.act(target, 'dodging', {x: best.x * reach, y: best.y * reach});
        this.ghosts[target] = {kind: 'dodge', at: this.time, ms: FX_DODGE_R2, x: best.x * reach, y: best.y * reach, picture: this.pictureOf(target)};
        this.pose(target);
    };

    /** The picture of the seat ``id`` shakes by 3 px for a moment: a 杀 of a 决斗 answered, no blood drawn (the spec's 3.4). */
    Show.prototype.quiver = function (id) {
        var show = this;
        this.ghosts[id] = {kind: 'quiver', at: this.time, ms: FX_QUIVER_MS, picture: this.pictureOf(id)};
        this.pose(id);
        this.later(function () { show.pose(id); }, this.ms(FX_QUIVER_MS) + 40);
    };

    /** Just outside the top right corner of the picture of the seat ``id``: where the number of a recovery rises (the spec's
     * 3.5: apart from the crosses, over the picture's edge).  Where the table ends too near that corner -- a plate of a tall
     * phone's side column stands at the table's edge, and nothing is drawn outside the table --, the top left corner instead;
     * where neither side has the room, just inside the top right corner. */
    Show.prototype.edgeOf = function (id) {
        var box = this.pictureBox(id), field = this.state.field;
        if (!box) return this.figure(id);
        if (field.width && field.left + field.width - box.right < FX_WORD_ROOM) {
            if (box.left - field.left >= FX_WORD_ROOM) return {x: box.left - 2, y: box.top + 4};
            return {x: box.right - FX_WORD_ROOM, y: box.top + 4};
        }
        return {x: box.right + 2, y: box.top + 4};
    };

    /** Put the motion of the seat ``id`` on its card as the card stands now.  A card is made again whenever what it shows
     * changes, and a cue that follows close does that: the new card takes the motion up from where the old one stood (a
     * negative ``--sk-motion-from``, as the lighting of a way does: ``light``). */
    Show.prototype.pose = function (id) {
        var actor = this.actors[id], motion = actor && actor.motion, plate, left;
        if (!root.document) return;
        plate = this.page.plateOf(id);
        if (!plate) return;
        plate.classList.remove('is-lunging', 'is-recoiling', 'is-stung', 'is-dodging', 'is-recovering', 'is-falling', 'is-flipping', 'is-ghosting');
        /* while the canvas draws the picture of this seat in place of its own (``ghosts``), the one on the card is hidden */
        var ghost = !!this.livingGhost(id), picture = plate.querySelector('.sk-portrait');
        plate.classList.toggle('is-ghosting', ghost);
        /* the portrait's own word on itself (``--sk-portrait`` may be named on the card or on the element): the element's
           class is what turns it off */
        if (picture) picture.classList.toggle('is-ghosting', ghost);
        if (!motion) return;
        left = motion.at + motion.ms - Date.now();
        if (left <= 0) {
            actor.motion = null;
            return;
        }
        plate.style.setProperty('--sk-motion-ms', motion.ms + 'ms');
        plate.style.setProperty('--sk-motion-from', (motion.at - Date.now()) + 'ms');
        plate.style.setProperty('--sk-motion-x', motion.x.toFixed(1) + 'px');
        plate.style.setProperty('--sk-motion-y', motion.y.toFixed(1) + 'px');
        plate.classList.add('is-' + motion.kind);
    };

    var STANDING = ['is-dying', 'is-chained', 'has-armour', 'has-hazard', 'has-aura', 'has-storm', 'is-tipsy'];
    /* what a card wears while a state of its seat stands: near its end (濒死), chained (横置), in armour, under a hazard or
     * an aura, with a 闪电 over it, warm with a 酒 */

    /** Every card as it stands -- and the motion it is in -- asked whenever the cards were made again. */
    Show.prototype.poseAll = function (model) {
        if (!root.document) return;
        var show = this;
        model.seats.forEach(function (seat, index) {                // mine is among them (``me`` of the model is its id)
            var plate = show.page.plateOf(seat.id);
            if (!plate) return;
            var states = seat.states.map(function (one) { return one.id; });
            var local = seat.environment || [];
            var seats2 = show.secondSeats();
            show.actors[seat.id] = show.actors[seat.id] || {};
            show.pictureOf(seat.id);
            /* the picture asked for in good time (``pictureOf``): a dodge finds it decoded */
            STANDING.forEach(function (name) { plate.classList.remove(name); });
            if (seat.alive && seat.hp <= 0) plate.classList.add('is-dying');
            if (inList(states, 'chained')) plate.classList.add('is-chained');
            if (seat.armour > 0) plate.classList.add('has-armour');
            if (local.some(function (one) { return one.slot === 'hazard'; })) plate.classList.add('has-hazard');
            /* an aura's golden glow is the first round's: where the second pack's picture of it stands over the seat, it is not
               worn too (the corner ticks of a hazard stay: they are the card's own mark of it) */
            if (local.some(function (one) { return one.slot === 'aura' && !(seats2 && atlasOf(show.front.kit, one.kind)); })) plate.classList.add('has-aura');
            if (seat.judge.some(function (card) { return card.kind === 'lightning'; })) plate.classList.add('has-storm');
            if (show.tipsy[seat.id] !== undefined) plate.classList.add('is-tipsy');
            plate.style.setProperty('--sk-breathe-ms', (2400 + (index * 719) % 1200) + 'ms');
            plate.style.setProperty('--sk-breathe-from', (-(index * 1.37) % 3.2).toFixed(2) + 's');
            show.pose(seat.id);
        });
    };

    // the banner of a skill

    /** A skill's name on the table (the design's 5): ``local`` by the card of the seat ``at`` (a skill that is chosen);
     * ``centre`` over the middle of the table for one that happens once in a game; ``grand`` -- larger, with ``name``, the
     * hero's, under it -- for one that wakes, settles a mission or ends the game.  Gone at a touch; in 极速 none. */
    Show.prototype.banner = function (level, title, name, at, ms) {
        var node = this.page.nodes.banner, show = this;
        if (!node || !this.kit || this.state.mode === 'fast') return false;      // a theme without the kit shows the game as it always did
        node.replaceChildren();
        if (name) node.appendChild(el('span', 'sk-banner-name', name));
        node.appendChild(el('span', 'sk-banner-title', title));
        node.className = 'sk-banner is-on is-' + level;
        this.placeBanner(level, at);
        this.untimer();
        this.timer = root.setTimeout(function () { show.unbanner(); }, ms / Math.max(1, this.client.speed || 1));
        return true;
    };

    Show.prototype.placeBanner = function (level, at) {
        var node = this.page.nodes.banner, table = this.page.nodes.table.getBoundingClientRect(), box, left, top, low = 0, home;
        if (level === 'local') {
            box = this.page.plateOf(at);
            box = box && box.getBoundingClientRect();
            left = box ? box.left + box.width / 2 : table.left + table.width / 2;
            top = box ? box.top - 8 : table.top + 20;
        } else {
            /* over the middle of the table, a little above its middle -- and never over a card of the top row */
            left = table.left + table.width / 2;
            top = table.top + table.height * (level === 'grand' ? 0.3 : 0.2);
            Array.prototype.forEach.call(this.page.nodes.seats.children, function (plate) {
                var rect = plate.getBoundingClientRect();
                if (rect.top < table.top + table.height * 0.3) low = Math.max(low, rect.bottom + 4 - table.top);
            });
            top = Math.max(top, table.top + low);
        }
        home = node.offsetParent ? node.offsetParent.getBoundingClientRect() : {left: 0, top: 0};
        /* the places above are the window's; the banner is placed in its offsetParent's */
        node.style.left = Math.round(left - home.left) + 'px';
        node.style.top = Math.round(top - home.top) + 'px';
    };

    Show.prototype.unbanner = function () {
        var node = this.page.nodes.banner;
        if (this.timer) root.clearTimeout(this.timer);
        this.timer = null;
        this.state.slow = 1;
        if (node) {
            node.className = 'sk-banner';
            node.replaceChildren();
        }
        if (this.held) {
            this.held = 0;
            this.client.touch();
        }
    };

    // what is drawn every frame while it stands

    /** The chains over the pictures of the seats that are chained (the second round's 3.2: every chained seat its own two
     * strips, never a line from one seat to another), the copies of pictures that move, and the fine dashed way from my
     * card to a seat I chose for what is down
     * (the design's 7).  Read again whenever the model is drawn. */
    Show.prototype.standing = function (model) {
        var page = this.page, show = this, list = [], mine, time = this.time;
        if (root.document) this.holes = this.reserved();        // where no air may be drawn (the second round's 4.1)
        /* the chains of every seat the model has chained, and those of a seat whose release is told but whose break has not
         * begun yet (the list is the show's to read where nothing is laid out) -- where the theme has the second pack and the
         * chain was not told to keep the first round's way (``show_chain2``) */
        if (this.state.chain2 !== false && (textureOf(this.front.kit, 'chain_strip') || (this.front.kit && this.front.kit.r2))) {   /* the strip, or links where it cannot be had */
            model.seats.forEach(function (seat) {
                if (seat.states.some(function (one) { return one.id === 'chained'; })) list.push(show.bound(seat.id));
            });
            Object.keys(this.loose).forEach(function (id) {
                if (time < show.loose[id]) list.push(show.bound(id));
                else delete show.loose[id];
            });
        }
        /* what stands over the seats -- their hazards and their auras, tracked instance by instance (the second round's 5) */
        this.trackSeats(model);
        this.seatEntries(list);
        this.hotEntries(list);
        /* and the hot-blood state of the duel being resolved (the second round's 3.4) */
        this.askPictures(list);
        if (!root.document) {
            this.front.standing = list;
            return;
        }
        mine = this.state.mine;
        if (mine && !this.state.reduced && this.state.mode !== 'fast') {
            ((this.client.choice && this.client.choice.targets) || []).forEach(function (id) {
                list.push({key: 'way:' + id, still: false, to: id, draw: function (context, fx, time) {
                    var plate = page.plateOf(show.to), box = plate && plate.getBoundingClientRect();
                    if (!box) return;
                    context.save();
                    context.strokeStyle = FX_GOLD;
                    context.globalAlpha = 0.6;
                    context.lineWidth = 1.4;
                    context.setLineDash([7, 7]);
                    context.lineDashOffset = -(time / 22) % 14;
                    context.beginPath();
                    context.moveTo(mine.left + mine.width / 2 - fx.box.left, mine.top + 12 - fx.box.top);
                    context.quadraticCurveTo((mine.left + box.left) / 2 - fx.box.left, Math.min(mine.top, box.top) - 30 - fx.box.top,
                                             box.left + box.width / 2 - fx.box.left, box.top + box.height / 2 - fx.box.top);
                    context.stroke();
                    context.restore();
                }});
            });
        }
        Object.keys(this.ghosts).forEach(function (id) {
            var ghost = show.ghosts[id];
            if (time - ghost.at >= ghost.ms) delete show.ghosts[id];
            if (!ghost.picture || !show.livingGhost(id)) return;
            list.push({key: 'ghost:' + id, still: false, seat: id, draw: function (context, fx, time) {
                if (time - ghost.at >= ghost.ms) {
                    /* its time is over: the entry goes with it, that the canvas ask for no frame for nothing (the next model
                       makes the list anew) and the picture of the card is given back wherever the class stayed */
                    delete show.ghosts[id];
                    fx.standing = fx.standing.filter(function (one) { return one.key !== 'ghost:' + id; });
                    show.pose(id);
                    return;
                }
                show.ghost(context, fx, ghost, time);
            }});
        });
        this.askPictures(list);
        this.front.standing = list;
    };

    /** What stands asks for the pictures it draws, as its list is made (the spec's 4.2: 初始解码优先在场状态): a page's first model asks for
     *  them before the kit's common atlases do (``Show.draw``). */
    Show.prototype.askPictures = function (list) {
        var front = this.front;
        list.forEach(function (one) { if (one.picture) front.need(one.picture); });
    };

    /** Where no air may be drawn (the second round's 4.1): the rectangles -- in the window's own coordinates -- of the parts of
     * the page that carry words, a number or a key, and of every seat's card whole (the air passes the edge of a picture, it
     * never crosses one): the names, the vigour and the counts of the seats' hands, the keys, the stage with its cards, the
     * tiles of the field, the hint, the log.  Read again whenever the model is drawn: the plates are made again whenever
     * their reading changes, and the page may have been laid out anew. */
    Show.prototype.reserved = function () {
        var whole = this.page.element, found = [], box, round = function (value) { return Math.round(value * 2) / 2; };
        if (!whole || !whole.querySelectorAll || !root.document) return found;
        whole.querySelectorAll(FX_QUIET.map(function (one) { return '.' + one; }).join(',')).forEach(function (node) {
            box = node.getBoundingClientRect();
            if (box.width >= 1 && box.height >= 1) found.push([round(box.left), round(box.top), round(box.width), round(box.height)]);
        });
        return found;
    };

    /** A frame's air over the table (the second round's field): what the field plans for the air, kept clear of the quiet
     * places.  A frame of it that throws is given up -- counted, and no air is drawn again in this game -- and never let out:
     * a frame of the canvas over the table that is given up would take the hits and the numbers standing on it with it. */
    Show.prototype.breathe = function (context, time) {
        var front = this.front, sized = front.box.width + 'x' + front.box.height;
        if (this.back.airless) return;
        try {
            if (this.holed !== sized) {                        // the page was laid out anew since the places were read
                this.holed = sized;
                this.holes = this.reserved();
            }
            this.back.drawAir(front, context, this.real, this.holes || []);
        } catch (error) {
            this.back.airless = true;
            this.fault(error);
        }
    };

    // reading the model

    /** What came with a model that is new.  The lines of the log first (they were said before the cue of the stage was
     * shown, and say how the judgement before came out), then the cue if it is another, then what changed in every seat
     * (``struck``: the seats a blow is told of here, that their loss of vigour is not told twice), then the end if it came. */
    Show.prototype.tell = function (model, now) {
        var before = this.before, stage = model.stage, cards = stage.cards, struck = {}, open = this.open;
        /* the use that is open as this model comes: the cue ``result`` of it closes it here, and what the rules confirm
         * with the same model (the weather it set, the card it put on a seat) is still its own */
        var key = JSON.stringify([stage.kind, stage.actor, cards.map(function (card) { return card.id; }), stage.targets, stage.text]);
        var fresh = !!stage.kind && key !== this.cueKey;
        this.cueKey = key;
        this.askedNow = {};
        this.chainLines(model.log, now);
        this.lines(model.log, now);
        this.seatLines(model.log, now, model);
        /* the cue ``result`` closes the use AFTER what the rules confirm with the same model: the vigour that came back by
         * the 桃 just used is its own -- one ring, heard once --, not a second show of it */
        if (fresh && stage.kind !== 'result') this.cue(stage, now, before, struck);
        this.changed(stage, now, before, struck, open);
        if (fresh && stage.kind === 'result') this.closed();
        if (model.result) this.over(model);
        this.pile = pileNow(model);
    };

    /** One cue of the stage (``presenter.stage``): what was used, answered, put on, judged, lost. */
    Show.prototype.cue = function (stage, now, before, struck) {
        var cards = stage.cards, first = cards[0] || null, last = cards[cards.length - 1] || null, targets = stage.targets.slice();
        if (stage.kind !== 'judgement') this.judging = null;
        if (stage.kind === 'play') this.use(first, stage.name, stage.actor, targets);
        else if (stage.kind === 'equip') {
            this.equipping = {seat: stage.actor, card: first ? first.id : null};     // heard here, with the card's way to its slot
            this.sound('equip');
        }
        else if (stage.kind === 'judgement') this.judged(stage.actor, first);
        else if (stage.kind === 'response') this.answered(stage.actor, last, stage.name);
        else if (stage.kind === 'negate') this.nullified(stage);
        else if (stage.kind === 'rescue') this.saved(stage.actor, last, targets, now);
        else if (stage.kind === 'effect') this.acted(stage.actor, last, now, before);
        else if (stage.kind === 'damage') this.struck(stage, stage.actor, targets, now, before, struck);
        else if (stage.kind === 'retarget' && this.open) this.retarget(targets);
        else if (stage.kind === 'discard') this.sound('card_move');
        else if (stage.kind === 'result') this.closed();
    };

    /** A card was used (the cue ``play``): what its declaration shows.  The card is on its way to the stage already
     *  (``flyCards``, ``drawTrail``) with its way lit; here what is played over the seat that used it, the sign of a trick
     *  at the middle of the stage, a volley that flies from it to every seat the card is for, the wave that spreads from it
     *  to each of them, the link of the iron chain --
     *  all under the tag of this use, that a 无懈可击 takes back.  Nothing of a blow is shown, and nothing lands on a seat
     *  before the rules put it there (``landed``, ``changed``): the show waits for how it comes out. */
    Show.prototype.use = function (card, name, source, targets) {
        var kind = this.kindOf(card, name), spec = specOf(kind), show = this, big = this.state.mode === 'cinematic' ? 1.3 : 1;
        var open = this.open = {kind: kind, source: source, targets: targets.slice(), told: {}, id: 'u' + (++this.count)};
        if (spec.cut || spec.duel) open.strike = true;
        if (spec.duel) {
            this.duels.push(open);
            if (this.hotDuel()) this.sound('duel_ignite');       /* it catches fire (the second round's 3.4): heard once */
        }
        if (spec.self) {
            this.at(source, spec.self, {scale: big, tag: open.id});
            open.rung = true;
        }
        if (spec.centre) this.atMiddle(spec.centre, {scale: big, tag: open.id});
        if (spec.volley) targets.forEach(function (id, at) { show.travel(spec.volley, source, id, {delay: at * 65, tag: open.id}); });
        if (spec.wave) targets.forEach(function (id, at) { show.at(id, spec.wave, {delay: at * 65, scale: big, tag: open.id}); });
        if (spec.mark && targets.length) this.at(targets[0], spec.mark, {scale: 0.6, delay: 120, tag: open.id});
        if (spec.link && targets.length > 1) this.link(targets[0], targets[1], open.id);
        if (spec.aim) this.aimed(source, targets, open.id);
        if (spec.tipsy) this.tipsy[source] = this.turn();
        if (spec.sound && !spec.atEffect) this.sound(spec.sound);
        else if (card && card.category === 'trick') this.sound('card_move');     // a card that acts later is heard as it acts
        /* the card's own sound was heard here (a 桃): what it confirms with the next model is not heard a second time */
        open.rung = !!(spec.sound && !spec.atEffect);
    };

    Show.prototype.link = function (from, to, tag) {
        /* a chain run from one seat to another: the iron chain itself, or the dark one of a 兵粮寸断 */
        this.front.stroke('link', {from: this.figure(from), to: this.figure(to), duration: 700, tag: tag || null});
    };

    /** A delayed trick came to lie in the judgement area of the seat ``id`` -- the rules put it there (a 无懈可击 kept
     *  every other one from there): it is shown by what it is, round that area, and never before. */
    Show.prototype.landed = function (id, card) {
        var spec = specOf(card.kind);
        if (!spec.landed) return;
        this.at(id, spec.landed, {scale: this.state.mode === 'cinematic' ? 1.3 : 1});
        if (spec.mist) this.at(id, 'fog', {delay: 80, scale: 0.8, alpha: 0.6});
    };

    /** A judgement card is turned over on the stage (the cue ``judgement``): the card turns (``is-turned``) and a ring
     * goes out round it in the colour of what it came out -- red in warm gold, black in violet.  What it came to is said
     * by the rules with the next model (``lines``), not guessed. */
    Show.prototype.judged = function (actor, card) {
        if (!card) return;
        this.front.stroke('ring', {at: this.anchor('middle'), plate: this.stageCard(), duration: 650, colour: card.red ? FX_GOLD : '#8d9cff'});
        this.judging = {actor: actor, kind: card.kind};
    };

    /** A card was played in answer (the cue ``response``): a 闪 against what it was for is the dodge; a 杀 in a 决斗 is
     * the next cut of the two; a 杀 against a 南蛮入侵 is heard and nothing more. */
    Show.prototype.answered = function (actor, card, name) {
        var kind = this.kindOf(card, name), open = this.open;
        if (!open) return;
        if (inList(open.targets, actor) && !open.told[actor]) open.told[actor] = 'answered';
        if (inList(open.targets, actor) && kind === 'shan' && inList(DODGEABLE, open.kind)) {
            open.told[actor] = 'dodged';
            /* the dodges of a seat in one turn are counted: at the second the state is lit once (连续闪避, the design's 8) */
            this.dodges[actor] = {turn: this.turn(), count: this.dodges[actor] && this.dodges[actor].turn === this.turn() ? this.dodges[actor].count + 1 : 1};
            this.afterimage(actor, open.source);
            if (this.dodges[actor].count === 2) {
                this.word(actor, '连续闪避', {colour: FX_MISSED, size: 18, delay: 120});
            }
            this.sound('dodge');
            if (open.kind === 'sha_fire') {
                /* the fireball passes over the seat that got out of its way, and goes out */
                this.front.play('fire', {from: this.figure(open.source), to: this.beside(actor, open.source), duration: 420, alpha: 0.7});
            } else if (inList(KILLS, open.kind)) {
                /* the cut that was started at the blow -- not here: nothing of it was played.  (A 杀 answered is no cut.) */
            }
            return;
        }
        if (open.kind === 'duel' && inList(KILLS, kind)) {
            /* the next 杀 of the 决斗: nothing bursts while no blood is drawn -- the picture of the one that played it shakes
             * by 3 px (the spec's 3.4); the burst is the blow's own (``cut``) */
            this.quiver(actor);
            this.sound('slash');
            return;
        }
        if (inList(KILLS, kind)) this.sound('slash');
    };

    /** 无懈可击 (the cue ``negate``): a barrier stands before the seat the trick was for -- the one whose window it is,
     *  read as the first of its targets nothing was told of yet, where that can be read (``waiting`` below) -- and the word
     *  rises from its card; what was queued of the trick's declaration is taken back by its tag (nobody else's show is
     *  touched), and the effect it stopped is shown nowhere.  A 无懈可击 that answers a 无懈可击 puts the trick on again:
     *  its barrier stands over the stage alone. */
    Show.prototype.nullified = function (stage) {
        var open = this.open, target = null, waiting, restored = (stage.text || '').indexOf(RESTORED) >= 0;
        if (!open || restored) {
            if (open) {
                open.targets.forEach(function (id) { if (open.told[id] === 'nullified' && !target) { target = id; delete open.told[id]; } });
            }
            this.front.play('negate', {at: this.anchor('middle'), scale: 0.8});
            this.sound('shield');
            return;
        }
        this.front.cancel(open.id);
        /* the seat whose window is open is the model's to say since 2027-01-01 (``stage.about``, PENDING 159); where a
         * model of before says nothing, it is the first target nothing was told of where every target comes out of the
         * card hurt, dodging or kept from it (``GUARDED``) -- so each one before was told; for any other card it is that
         * one only where it is the one target left, or the use has one alone: else the barrier stands over the stage, and
         * no seat is guessed */
        target = (stage.about && stage.about[0]) || null;
        if (!target) {
            waiting = open.targets.filter(function (id) { return !open.told[id]; });
            if (inList(GUARDED, open.kind) || waiting.length === 1 || open.targets.length === 1) target = waiting[0] || open.targets[0] || null;
        }
        if (!target) {
            this.front.play('negate', {at: this.anchor('middle'), scale: 0.9});
            this.sound('shield');
            return;
        }
        open.told[target] = 'nullified';
        this.at(target, 'negate', {scale: 0.9});
        this.word(target, '无懈', {colour: FX_SHIELD, size: 24, delay: 100});
        this.sound('shield');
    };

    /** A 桃 while a seat is dying (the cue ``rescue``): it is heard; the crosses and the number come where its vigour
     * really does (``recovered``) -- no ring here since the second round. */
    Show.prototype.saved = function (actor, card, targets, now) {
        var show = this, dying = targets.length ? targets : Object.keys(now).filter(function (id) { return now[id].alive && now[id].hp <= 0; });
        dying.forEach(function (id) {
            show.saving[id] = actor;
            show.figures.saves[actor] = (show.figures.saves[actor] || 0) + 1;
            if (show.open && inList(show.open.targets, id) && !show.open.told[id]) show.open.told[id] = 'saved';
        });
        if (dying.length) this.sound('heal');
    };

    /** The card on the discard pile (the page's own node), or null where the page shows none. */
    Show.prototype.pileCard = function () {
        var piles = this.page.nodes && this.page.nodes.piles, pile = piles && piles.children && piles.children[1];
        return pile && pile.querySelector ? pile.querySelector('.sk-card') : null;
    };

    /** The middle of the card on the discard pile, wherever the page puts it. */
    Show.prototype.pilePoint = function () {
        var card = this.pileCard(), box = card && card.getBoundingClientRect();
        return box && box.width ? {x: box.left + box.width / 2, y: box.top + box.height / 2} : null;
    };

    /** Whether the pile says the card ``cardId`` lies on it NOW: its top is this card, and it was not the top before (the
     * spec's 3.1: the same settlement, the top changed, the same card).  Another card on top says nothing (a batch where it is
     * not the last, a card that went elsewhere), and so does a top that was already this card -- whatever the pile did. */
    Show.prototype.onPile = function (cardId) {
        var table = this.client.model && this.client.model.table, top = table ? table.discard_top : null;
        return !!(cardId && top && top.id === cardId && (!this.pile || this.pile.id !== cardId));
    };

    /** A card was taken off a seat by another's doing -- the card 过河拆桥 shows beside itself on the stage (``from`` null:
     * the copy leaves the stage), or an equipment a skill made go (``from``: the box its chip had) -- and the pile says it lies
     * on it now (``onPile``): a copy of it flies to the pile (``Page.flyToPile``) and breaks as it lands -- the first kit's
     * ``shatter``, showing 1.35 times the pile card's width (``FX_SCRAP_SPAN``), heard once with it.  Where the pile does not
     * say so nothing breaks, and
     * nothing is ever played on the seat it was taken from (the spec's 3.1; until this day the card broke on the seat). */
    Show.prototype.scrapped = function (card, seat, from) {
        /* ``card`` is the card as the stage shows it, or its id alone (``broken`` keeps the ids of a seat's equipment): of an
         * id the card is the pile's top -- the proof below says that it is */
        var id = typeof card === 'string' ? card : card && card.id, pile, box, base, size, show;
        var key = 'scrap:' + id;
        if (!id || !this.kit || !this.onPile(id)) return false;
        if (this.askedNow && key in this.askedNow) return false;           // told once with one model
        if (this.askedNow) this.askedNow[key] = true;
        if (typeof card !== 'object' || !card) card = this.client.model.table.discard_top;
        if (this.state.reduced || this.state.mode === 'fast') {
            this.sound('shatter');                     // nothing moves there: the card is heard as it lands, once
            return false;
        }
        if (this.page.flyToPile) this.page.flyToPile(card, seat, from || null, this.ms(FX_SCRAP_FLY), this.ms(FX_SCRAP_LEAD));
        pile = this.pileCard();
        box = pile && pile.offsetWidth ? function () { return pile.getBoundingClientRect(); } : null;
        base = this.front.sizeOf(1, box);
        size = Math.max(FX_SIZE_LEAST, FX_SCRAP_SIZE * (box ? box().width : FX_SIZE_LEAST) / FX_SCRAP_SPAN);
        show = this;
        this.front.play('shatter', {
            at: function () {
                var point = show.pilePoint();
                return point && {x: point.x - FX_SCRAP_OFF[0] * size, y: point.y - FX_SCRAP_OFF[1] * size};
            },
            plate: box, delay: this.ms(FX_SCRAP_LEAD + FX_SCRAP_FLY), scale: Math.max(FX_SIZE_LEAST / base, size / base), sound: 'shatter'});
        return true;
    };

    /** The card a trick acted on is shown beside it (the cue ``effect``): drawn from the one it was taken from to the one who
     * takes it (顺手牵羊); for 过河拆桥 nothing is played on the seat -- what becomes of the card is the pile's to say
     * (``scrapped``). */
    Show.prototype.acted = function (actor, card) {
        var open = this.open, holder, cards = (this.client.model.stage && this.client.model.stage.cards) || [];
        /* the cue is a 火攻's as well (it shows a card): there nothing is played -- only the two tricks that act on a
         * card of a seat have a show here */
        if (!open || !card || (open.kind !== 'steal' && open.kind !== 'dismantle')) return;
        if (open.kind === 'steal') {
            holder = this.holderOf(card.id) || open.targets[0] || actor;
            this.front.play('pull', {from: this.figure(holder), to: this.figure(actor), scale: 0.9});
            this.sound('card_move');
            this.gainedBy = {from: holder, to: actor, card: card.id};
            return;
        }
        if (cards.length < 2) return;                 // the trick alone is shown: no card of a seat is named
        this.scrapped(card, open.targets[0] || actor, null);
    };

    Show.prototype.holderOf = function (cardId) {
        /* the seat that holds the card ``cardId`` among its equipment or its judgement cards (what everybody may see) */
        var found = null, seats = this.before || {};
        Object.keys(seats).forEach(function (id) {
            if (inList(seats[id].equips, cardId) || seats[id].judge.some(function (one) { return one[0] === cardId; })) found = id;
        });
        return found;
    };

    /** 流离: the blow is turned on another seat. */
    Show.prototype.retarget = function (targets) {
        this.open.targets = targets.slice();
        this.open.told = {};
    };

    /** A blow lands (the cue ``damage``): how much was lost is what the cue says, never more -- and where it says nothing
     *  was (``−0``: kept off by armour or by a skill) no number and no wound stand.  Shown once for the seat that took it,
     *  whoever else is on the page. */
    Show.prototype.struck = function (stage, source, targets, now, before, struck) {
        var show = this, said = amountOf(stage.text), open = this.open, lines = stage.lines || {};
        targets.forEach(function (id, index) {
            if (!before[id] || !now[id]) return;
            struck[id] = true;
            var fell = before[id].hp - now[id].hp;
            /* what the cue says it took; where it says no number -- or none, and vigour went all the same -- what really went */
            var lost = said === null || (said === 0 && fell > 0) ? Math.max(1, fell) : said;
            if (show.lostByWords(id, now)) {
                /* not a blow but a loss of vigour (失去体力): the rules say so in as many words, and the cue of the stage is
                   ``damage`` all the same (``lose_hp`` raises it).  One number, exactly what went, and a light -- no burst,
                   nothing dealt, nobody counted as having dealt it, and no use is told of the seat by it; where a hazard or
                   the sandstorm took it, ``seatLines`` plays its own show beside the number (the second round's 5) */
                show.drained(id, lost);
                return;
            }
            var line = lines[id] || stage.line, nature = natureOf(line) || (open ? KILL_NATURE[open.kind] : null) || null;
            /* a blow the rules say the chain carried to this seat lands as a hop off the one before it (``hopped``); every
             * other blow is dealt by whoever dealt it (``cut``) */
            var batch = show.conduction(id, nature);
            if (batch) show.hopped(batch, id, lost, batch.nature, index * 70, source, line);
            else show.cut(source, id, lost, index * 70, line);
            if (open) open.told[id] = lost ? 'struck' : 'spared';
            show.stricken(id, nature, lost, before);
        });
    };

    /** The cut itself, by what dealt it.  A plain 杀 is three slashes turned along the blow with a burst where it lands (or,
     * for a hero of ``HERO_FX``, a leaf, a jet of water or a wave); a fire 杀 a fireball that bursts; a thunder 杀 a bolt
     * from above the seat -- never a flash over the field; a 决斗, a 南蛮入侵, a 万箭齐发 or a skill the burst alone.
     * A blow of two or more is a fifth larger and lasts a third longer: the number says what was really lost.  A blow of
     * none (``lost`` 0) comes as the others do and bursts on nothing: what kept it off is shown in its place
     * (``keptOff``).  ``line`` is the rules' sentence of this blow for the seat that took it: it says what the blow is
     * besides ordinary in as many words (火属性, 雷属性) -- and it decides: 闪电 striking at its judgement turns after it
     * was laid on the seat, where no use is open, is the bolt from above (the design's 3.2), and a 杀 a skill made fire
     * is the fireball; the card's kind says so only where the sentence is silent. */
    Show.prototype.cut = function (source, target, lost, delay, line) {
        var open = this.open, nature = natureOf(line) || (open ? KILL_NATURE[open.kind] : null) || null, kept = lost === 0,
            heavy = lost >= 2;
        var strong = heavy ? 1.2 : 1, long = heavy ? 1.3 : 1, at = this.figure(target), plate = this.cardOf(target);
        var tag = open ? open.id : null, plain = !!(open && inList(KILLS, open.kind));
        var style = source ? HERO_FX[this.heroOf(source)] || null : null, way = this.way(source, target), flight;
        if (source && source !== target) this.lunge(source, target);
        if (style && style.before) this.at(source, style.before, {alpha: 0.45, delay: delay, scale: 0.9});
        if (nature === 'fire') {
            this.seat(this.front.play('fire', {from: this.figure(source), to: at, plate: plate, delay: delay, scale: strong, duration: 420 * long, tag: tag}), target);
            if (!kept) this.seat(this.front.play('impact', {at: at, plate: plate, delay: delay + 300, scale: 0.75 * strong, duration: 300 * long}), target);
            this.sound('fire');
        } else if (nature === 'thunder') {
            this.seat(this.front.play('thunder', {at: this.above(target, 0.25), plate: plate, delay: delay, scale: strong, duration: 500 * long, tag: tag}), target);
            if (!kept) this.seat(this.front.play('impact', {at: at, plate: plate, delay: delay + 220, scale: 0.6 * strong, duration: 300 * long}), target);
            this.sound('thunder');
        } else if (plain) {
            flight = style && style.flight;
            if (flight) {
                this.seat(this.front.play(flight, {from: this.figure(source), to: at, plate: plate, delay: delay, scale: 0.9, alpha: style.alpha || 0.6,
                                                   duration: 420 * long, tag: tag}), target);
                if (!kept) this.seat(this.front.play('impact', {at: at, plate: plate, delay: delay + 300, scale: 0.75 * strong, duration: 300 * long}), target);
            } else {
                this.seat(this.front.play('slash', {at: at, plate: plate, delay: delay, rotation: way ? Math.atan2(way.y, way.x) - Math.PI / 4 : 0,
                                                    scale: strong, duration: 420 * long, tag: tag}), target);
                if (!kept) this.seat(this.front.play('impact', {at: at, plate: plate, delay: delay + 180, scale: 0.75 * strong, duration: 300 * long}), target);
            }
            this.sound('slash');
        } else if (!kept) {
            /* a blow of a 决斗 is ONE burst, the kit's golden star, where it lands -- on the card of the seat that took it
             * (the spec's 3.4): the general burst is not added, and nothing is played between the two seats */
            if (open && open.kind === 'duel') this.at(target, 'duel', {scale: 0.9 * strong});
            else this.seat(this.front.play('impact', {at: at, plate: plate, delay: delay, scale: 0.9 * strong}), target);
        }
        if (style && style.sparks && plain && !nature) {      // the hero's own way with a PLAIN 杀: a fire or a thunder one is fire, thunder
            this.seat(this.front.stroke('sparks', {at: at, delay: delay + 120, colour: style.sparks, count: 8, way: way ? Math.atan2(way.y, way.x) : 0}), target);
        }
        if (kept) this.keptOff(target, delay, line);
        else {
            this.word(target, '\u2212' + lost, {delay: delay + 60, size: heavy ? 34 : 30, scale: heavy ? 1.2 : 1});
            this.recoil(target, source);
            this.sound('impact');
            this.counted(source, target, delay);
        }
        if (source) this.figures.damage[source] = (this.figures.damage[source] || 0) + lost;
    };

    /** The blow was kept off the seat altogether (the cue says ``−0``: its armour took it, or a skill prevented it -- the
     * design's 8: no ``−0`` is written): the cut came and burst on nothing; what kept it off shines over the card and the
     * word says what did -- 护甲 where the rules' own sentence of this blow says its armour took it, 防止 elsewhere. */
    Show.prototype.keptOff = function (target, delay, line) {
        var armour = (line || '').indexOf('护甲') >= 0;
        this.at(target, armour ? 'armor' : 'negate', {scale: 0.9, delay: delay});
        this.word(target, armour ? '护甲' : '防止', {colour: FX_SHIELD, size: 24, delay: delay + 60});
        this.act(target, 'stung');                 // lit, and moved not: it took no wound
        this.sound('shield');
    };

    Show.prototype.heroOf = function (id) {
        return this.before && this.before[id] ? this.before[id].hero : null;
    };

    /** The point beside the card of ``id``, on past it from ``source``: where a fireball goes that was dodged. */
    Show.prototype.beside = function (id, source) {
        var show = this;
        return function () {
            var to = show.figure(id), from = show.figure(source), length;
            if (!to || !from) return to;
            length = Math.hypot(to.x - from.x, to.y - from.y) || 1;
            return {x: to.x + (to.x - from.x) / length * 90, y: to.y + (to.y - from.y) / length * 90 - 50};
        };
    };

    /** A point over the card of ``id``, ``share`` of an effect's size above its middle: where a bolt comes down.  Not from
     *  outside the field: a seat of the table's top row is struck from just inside the table's edge. */
    Show.prototype.above = function (id, share) {
        var show = this;
        return function () {
            var point = show.figure(id), size = show.front.sizeOf(1, show.cardOf(id));
            return point ? {x: point.x, y: Math.max(point.y - size * share, show.state.field.top + size * 0.3)} : null;
        };
    };

    /** 连击 (the design's 8): blows one after another by the same seat in one turn; from the second on a small xN stands
     * by its card.  Only blows that were dealt are counted. */
    Show.prototype.counted = function (source, target, delay) {
        var combo = this.combo, turn = this.turn();
        if (!source || source === target) return;
        if (combo.source !== source || combo.turn !== turn) {
            combo.source = source;
            combo.turn = turn;
            combo.count = 0;
        }
        combo.count += 1;
        combo.most = Math.max(combo.most, combo.count);
        if (combo.count > 1) this.seat(this.front.popup('x' + combo.count, this.corner(source), {plate: this.cardOf(source), delay: delay + 240, size: 18, colour: FX_GOLD}), source);
    };


    // the iron chain (the spec's 3.2): the lock, the chains that stand, the conduction, the break

    Show.prototype.unchain = function () {
        this.batches = [];
        /* the blows the chain is carrying, the innermost last: ``{nature, names, told, first, origin}`` */
        this.lastBlow = null;
        /* the last blow of fire or of thunder that a seat which was chained lost by: where a carried blow starts */
        this.bounds = {};
        /* by seat, the moment of the show's clock its lock began (its standing chains come in from 350 ms after it) */
        this.loose = {};
        /* by seat, the moment its break begins: its standing chains stand till then */
        this.chainOrder = [];
        /* the seats the rules named in the lines of the chain that came with this model, in their order */
    };

    /** The lines of the chain among those that came with the model (read before anything else reads them): who is meant is
     * read off the names by the seats of the model; whether a seat is chained is its states' to say (``changed``).  A line
     * that says a blow is carried opens a batch; one that says seats are unchained closes the batches carried to them; the
     * lines of a seat chained, let go by the card or unchained give the order of this model's locks and breaks (the rules
     * write the others first and the one struck first last: so the breaks go). */
    Show.prototype.chainLines = function (log, now) {
        var show = this, order = [], named;
        this.chainOrder = order;
        (log || []).forEach(function (line) {
            var text = line.text || '', found = CARRIED_LINE.exec(text);
            if (found) return show.conducted(CARRIED_AS[found[1]] || 'fire', show.seatsNamed(found[2], now));
            found = RELEASE_LINE.exec(text);
            if (found) { named = show.seatsNamed(found[1], now); order.push.apply(order, named); return show.released(named); }
            found = CHAIN_LINE.exec(text);
            if (found) order.push.apply(order, show.seatsNamed(found[1], now));
        });
    };

    Show.prototype.seatsNamed = function (names, now) {
        /* the seats whose heroes' names stand in ``names`` (the rules separate them by 、, and by 与 before the one struck
         * first), in the order they are written; a name no seat has is nobody's */
        var seats = now || {};
        return names.split(/[、与]/).map(function (name) {
            var found = null;
            Object.keys(seats).forEach(function (id) { if (seats[id].name === name) found = id; });
            return found;
        }).filter(function (id) { return id !== null; });
    };

    Show.prototype.conducted = function (nature, names) {
        /* the rules say a blow of ``nature`` is carried to ``names``, in their order: a batch.  It starts where the last blow
         * of that nature was dealt to a seat that was chained (``lastBlow``: the one struck first -- its picture's middle as
         * it stood then, kept for when it is down by now --); where the show never saw that blow, nowhere: the hits are drawn
         * and nothing flies */
        var last = this.lastBlow, first = last && last.nature === nature ? last : null;
        this.batches.push({nature: nature, names: names, told: {}, first: first, origin: first, at: this.time});
        this.lastBlow = null;
    };

    Show.prototype.released = function (names) {
        /* the rules say ``names`` are unchained: the batches carried to them are over */
        this.batches = this.batches.filter(function (batch) {
            return !batch.names.length || !batch.names.every(function (id) { return names.indexOf(id) >= 0; });
        });
    };

    Show.prototype.conduction = function (id, nature) {
        /* the batch by which the blow that lands on the seat ``id`` now was carried, if any: the innermost that still waits
         * for it and is of the blow's own kind (a blow of another kind that lands on a seat a batch waits for is nobody's
         * hop: it is dealt as it was dealt).  The fourth way back (``show_chain2``): no hop at all -- the blow is dealt as
         * it was dealt (``cut``), the first round's way */
        if (this.state.chain2 === false) return null;
        var found = null;
        this.batches.forEach(function (batch) {
            if (!batch.told[id] && inList(batch.names, id) && (!nature || nature === batch.nature)) found = batch;
        });
        return found;
    };

    Show.prototype.stricken = function (id, nature, lost, before) {
        /* the seat ``id`` lost by a blow of fire or of thunder while it was chained: a blow the chain carries on starts here
         * (``conducted``).  Nothing where the blow was kept off -- a seat that took nothing is not where the next one starts --
         * nor where the blow was of neither kind */
        this.lastBlow = nature && lost > 0 && before[id] && inList(before[id].states, 'chained') ? {seat: id, nature: nature, centre: this.figure(id)} : null;
    };

    /** A blow the chain carried lands on the seat ``id`` (the spec's 3.2): the one before is lit, and the blow comes off the
     * middle of ITS picture -- a fireball, or a flash of lightning from one picture to the other -- in ``FX_HOP_MS``; exactly
     * one elemental hit where it lands and the number once.  Never the card of the one who dealt the first blow again (the
     * rules name the same source for a carried blow: ``cut`` would send a second fireball from there), never the general
     * burst twice.  Where no blow before it is known, nothing flies: the hit alone. */
    Show.prototype.hopped = function (batch, id, lost, nature, delay, source, line) {
        var plate = this.cardOf(id), at = this.figure(id), from = batch.origin || batch.first, start = from && from.centre;
        var heavy = lost >= 2, strong = heavy ? 1.2 : 1, long = heavy ? 1.3 : 1, warm = nature === 'fire';
        batch.told[id] = lost;
        if (lost > 0) batch.origin = {seat: id, nature: nature, centre: at};
        if (start) {
            start = (function (point) { return function () { return point; }; }(start));
            this.front.stroke('ring', {at: start, plate: from.seat ? this.cardOf(from.seat) : null, duration: FX_HOP_MS, colour: FX_KIND[nature]});
            if (warm) this.seat(this.front.play('fire', {from: start, to: at, plate: plate, delay: delay, duration: FX_HOP_MS, scale: 0.8}), id);
            else this.front.stroke('arc', {from: start, to: at, delay: delay, duration: FX_HOP_MS});
            delay += FX_HOP_MS;
        }
        if (!lost) return this.keptOff(id, delay, line);
        if (warm) this.seat(this.front.play('impact', {at: at, plate: plate, delay: delay, scale: 0.75 * strong, duration: 300 * long}), id);
        else this.seat(this.front.play('thunder', {at: this.above(id, 0.25), plate: plate, delay: delay, scale: strong, duration: 500 * long}), id);
        this.word(id, '\u2212' + lost, {delay: delay + 60, size: heavy ? 34 : 30, scale: heavy ? 1.2 : 1});
        this.recoil(id, from && from.seat);
        this.sound(warm ? 'fire' : 'thunder');
        this.sound('impact');
        this.counted(source, id, delay);
        if (source) this.figures.damage[source] = (this.figures.damage[source] || 0) + lost;
    };

    /** 铁索连环 was used (the cue ``play``): the first round's short chain runs from the one who used it to every seat it is
     * for, 120 ms apart -- to none that is chained already (the card is about to let that one go) and none that is its own
     * target.  No line between the targets stands: the chains stand on each picture (``bound``). */
    Show.prototype.aimed = function (source, targets, tag) {
        var show = this, at = 0;
        targets.forEach(function (id) {
            if (id === source || (show.before && show.before[id] && inList(show.before[id].states, 'chained'))) return;
            show.travel('chain', source, id, {delay: at * FX_AIM_STEP, tag: tag});
            at += 1;
        });
    };

    Show.prototype.chains = function (chained, unchained) {
        /* what the states of the seats say of the chain (``changed``): the seats chained now are locked and the seats let go
         * now are broken -- each group in the order the rules named them (``chainOrder``), 90 ms apart.  A seat that is down
         * is cleared by its fall, and nothing is played for it.  The fourth way back (``show_chain2``, PENDING 179): the lock,
         * the standing strips, the conduction and the break are the second round's -- without them nothing plays here and a
         * carried blow is the plain number of the first round */
        if (this.state.chain2 === false) return;
        var show = this, order = this.chainOrder;
        var rank = function (id) { var at = order.indexOf(id); return at < 0 ? order.length : at; };
        var byOrder = function (one, other) { return rank(one) - rank(other); };
        chained.sort(byOrder).forEach(function (id, at) { show.chainLock(id, at * FX_CHAIN_STEP); });
        unchained.sort(byOrder).forEach(function (id, at) { show.chainBreak(id, at * FX_CHAIN_STEP); });
    };

    Show.prototype.chainScale = function (id) {
        /* the lock and the break of the seat ``id``: drawn 1.8 times the short side of its picture */
        var rect = this.pictureRect(id), base = this.front.sizeOf(1, this.cardOf(id));
        return Math.max(FX_SIZE_LEAST / base, Math.min(FX_SIZE_MOST, FX_CHAIN_SHARE * (rect ? Math.min(rect.width, rect.height) : FX_SIZE_LEAST)) / base);
    };

    Show.prototype.chainLock = function (id, delay) {
        /* the seat ``id`` was chained: the lock plays over its picture and is heard once; its standing chains come in as the
         * lock is nearly over */
        this.at(id, 'chain_lock', {scale: this.chainScale(id), delay: delay || 0});
        this.sound('chain_lock');
        this.bounds[id] = this.time + (delay || 0);
    };

    Show.prototype.chainBreak = function (id, delay) {
        /* the seat ``id`` was let go: the break plays over its picture and is heard once; its standing chains stand till the
         * break begins */
        this.at(id, 'chain_break', {scale: this.chainScale(id), delay: delay || 0});
        this.sound('chain_break');
        delete this.bounds[id];
        this.loose[id] = this.time + (delay || 0);
    };

    /** What stands over the picture of the seat ``id`` while it is chained: two chains across it.  Whole from the first
     * model that has it chained (a page that comes to a table where it is so); where the lock was seen, nothing for 350 ms
     * and whole by 500 (the lock hands over to them).  The entry says it is still once they are whole, that the canvas ask
     * for no frame for nothing. */
    Show.prototype.bound = function (id) {
        var show = this;
        return {key: 'bound:' + id, seat: id, picture: 'chain_strip', still: this.chainsWhole(id), draw: function (context, fx, time) {
            var since = show.bounds[id], age = since === undefined ? Infinity : time - since, whole = show.chainsWhole(id, time);
            show.strips(context, fx, id, whole ? 1 : age < FX_CHAIN_IN ? 0 : (age - FX_CHAIN_IN) / (FX_CHAIN_LOCK - FX_CHAIN_IN));
            this.still = whole;                 // said again at every frame: the lock was seen after the entry was made
        }};
    };

    Show.prototype.chainsWhole = function (id, time) {
        var since = this.bounds[id];
        return since === undefined || this.state.reduced || this.state.mode === 'fast' || (time === undefined ? this.time : time) - since >= FX_CHAIN_LOCK;
    };

    Show.prototype.pictureRect = function (id) {
        /* the picture of the seat ``id`` as it is drawn, in the canvas's coordinates: the sprite whole as it stands fitted in
         * its window, or the portrait's window */
        var plate = this.page.plateOf(id), part = plate && (plate.querySelector('.sk-sprite') || plate.querySelector('.sk-portrait'));
        var box = part && part.getBoundingClientRect(), fit, width, height;
        if (!box || !box.width) return null;
        if (part.classList.contains('sk-sprite') && part.naturalWidth) {
            fit = Math.min(box.width / part.naturalWidth, box.height / part.naturalHeight);
            width = part.naturalWidth * fit;
            height = part.naturalHeight * fit;
            return {x: box.left + (box.width - width) / 2 - this.front.box.left, y: box.top + (box.height - height) / 2 - this.front.box.top, width: width, height: height};
        }
        return {x: box.left - this.front.box.left, y: box.top - this.front.box.top, width: box.width, height: box.height};
    };

    Show.prototype.strips = function (context, fx, id, seen) {
        /* two ``chain_strip`` of the second pack across the picture of the seat ``id``, clipped inside it, at ± the angle of
         * its diagonal, a 128th of its height thick (5 px at least, 19 at most), tiled along the way (the pack's own ``chain``) */
        var rect = this.pictureRect(id), image, th, length, diagonal, index, strip = textureOf(fx.kit, 'chain_strip');
        fx.need('chain_strip');
        image = fx.images.chain_strip;
        /* the pack's strip is in the catalog and its picture is neither here nor known as unreadable: it is on its way -- nothing yet */
        if (!rect || seen <= 0 || (!image && strip && !fx.failed.chain_strip)) return;
        th = Math.max(5, Math.min(19, rect.height * 0.128));
        length = th * 512 / 96;
        diagonal = Math.hypot(rect.width, rect.height);
        context.save();
        context.globalCompositeOperation = 'source-over';
        context.beginPath();
        context.rect(rect.x, rect.y, rect.width, rect.height);
        context.clip();
        context.translate(rect.x + rect.width / 2, rect.y + rect.height / 2);
        context.globalAlpha = 0.94 * seen;
        if (image) [-1, 1].forEach(function (side) {
            context.save();
            context.rotate(side * Math.atan2(rect.height, rect.width));
            for (index = -diagonal / 2; index < diagonal / 2; index += length) context.drawImage(image, index, -th / 2, length, th);
            context.restore();
        });
        else this.links(context, rect, th, diagonal);         /* the pack's strip cannot be had: oval links of the page's own (the spec's 6.1) */
        context.restore();
    };

    /** The chains of a seat where the pack's ``chain_strip`` cannot be had (the catalog has none, or its picture cannot be read): the same
     *  two strips across the picture, made of oval links of the page's own (the spec's 6.1: 锁链回退椭圆链节) -- steel ovals with a dark
     *  edge, each through the one before it: over it above the strip and under it below, the next the other way round.  Drawn where
     *  ``strips`` is: clipped inside the picture, about its middle, turned along one of its diagonals.  ``th`` the strip's thickness
     *  (the pack's is as thick), ``diagonal`` its length. */
    function link(context, x, along, across) {
        context.beginPath();
        context.ellipse(x, 0, along, across, 0, 0, Math.PI * 2);
        context.strokeStyle = '#14161c';
        context.lineWidth = Math.max(2, across * 0.4);
        context.stroke();
        context.strokeStyle = '#b4bfce';
        context.lineWidth = Math.max(1, across * 0.18);
        context.stroke();
    }

    Show.prototype.links = function (context, rect, th, diagonal) {
        var along = th * 0.84, across = th * 0.4, pitch = along * 0.78, count = Math.ceil(diagonal / pitch) + 1, index, x;
        [-1, 1].forEach(function (turn) {
            context.save();
            context.rotate(turn * Math.atan2(rect.height, rect.width));
            context.lineJoin = 'round';
            for (index = 0; index < count; index += 1) link(context, -diagonal / 2 + (index - 0.5) * pitch, along, across);
            /* the weave: the link before is drawn again where it passes over this one, the lower half of their meeting for one link,
               the upper half for the next */
            for (index = 1; index < count; index += 1) {
                x = -diagonal / 2 + (index - 0.5) * pitch;
                context.save();
                context.beginPath();
                context.rect(x - pitch - along * 0.2, index % 2 ? 0 : -across - th * 0.2, pitch + along * 0.4, across + th * 0.2);
                context.clip();
                link(context, x - pitch, along, across);
                context.restore();
            }
            context.restore();
        });
    };

    /** The use is over (the cue ``result``): a target of a blow that neither took it nor got out of its way was kept from
     * it -- a shield and the word, never a wound (仁王盾, 藤甲, 寒冰剑, 无懈可击). */
    Show.prototype.closed = function () {
        var open = this.open, show = this;
        if (open) {
            if (inList(GUARDED, open.kind)) {
                /* the lines of the log said it where they named the seat (仁王盾, 藤甲); one that was kept from the card
                 * without a word -- 寒冰剑, a skill -- was neither struck nor did it get out of the way: said so here */
                open.targets.forEach(function (id, index) {
                    if (!open.told[id]) show.spared(id, index * 65);
                });
            }
            delete show.tipsy[open.source];
        }
        this.duels = this.duels.filter(function (one) { return one !== open; });
        this.batches = [];                         // the settlement is over: no batch of the chain outlives it
        this.open = null;
        this.gainedBy = null;
    };

    /** What changed in every seat since the model before, and over the table: told by the rules, shown as it is. */
    Show.prototype.changed = function (stage, now, before, struck, open) {
        var show = this, model = this.client.model, drawing = stage.kind === 'draw', field, chained = [], unchained = [];
        var seats2 = this.secondSeats();          // the hazards and the auras of a seat are shown the second round's way
        Object.keys(now).forEach(function (id) {
            var was = before[id], is = now[id], down = false;
            var replaced = is.equips.some(function (card) { return !inList(was.equips, card); });
            /* a card came into its equipment with this model */
            if (!was) return;
            if (is.hp > was.hp) {
                /* vigour came back: for a seat that lives on as the same character it is a recovery, whatever its most did
                 * (a most that moved can only have taken from what the seat had, never given: a difference upwards is real);
                 * one that was down and stands again is another matter (``revived``), and so is one whose hero is another */
                if (was.alive && is.alive && is.hero === was.hero) show.recovered(id, is.hp - was.hp, was);
                else if (!was.alive && is.alive) show.revived(id);
            } else if (is.hp < was.hp && !struck[id]) show.drained(id, was.hp - is.hp);
            if (was.alive && !is.alive) {
                show.fallen(id);
                down = true;                 // its cards go with it: the fall says so, and nothing breaks over it
            }
            /* the iron chain (the spec's 3.2): a seat the model has chained now is locked after this round, in the order the
             * rules named such seats; one it has let go is broken there -- not one that is down: its fall clears it */
            if (!inList(was.states, 'chained') && inList(is.states, 'chained')) chained.push(id);
            else if (inList(was.states, 'chained') && !inList(is.states, 'chained') && is.alive) unchained.push(id);
            if (is.armour > was.armour) show.armoured(id);
            if (is.turned !== was.turned) show.act(id, 'flipping');
            if (is.hero !== was.hero) show.transformed(id);
            is.spent.forEach(function (skill) { if (!inList(was.spent, skill)) show.settled(id, skill, is); });
            /* a mission left its owner (理想 lost at the end of a turn with a mark still on): it was not achieved -- not
             * where the seat's hero itself is another now (its skills went with the old hero) nor where the seat is down */
            if (is.hero === was.hero && !down) was.skills.forEach(function (skill) {
                if (skill[2] === 'mission' && !is.skills.some(function (other) { return other[0] === skill[0]; })) show.missionFailed(id, skill[0], skill[1]);
            });
            is.equips.forEach(function (card) { if (!inList(was.equips, card)) show.fresh(id, card); });
            is.judge.forEach(function (one) { if (!was.judge.some(function (had) { return had[0] === one[0]; })) show.landed(id, {kind: one[1]}); });
            /* what leaves a seat's equipment comes apart only by another's doing: not while it discards (the cue
             * ``discard``), not when another card took its place -- in this model, or as the cue ``equip`` of the seat
             * shows the new one on its way --, not by a skill of its own */
            var equipping = show.equipping && show.equipping.seat === id;
            was.equips.forEach(function (card) {
                if (!inList(is.equips, card) && !down && !replaced && !equipping && stage.kind !== 'discard' && !show.byItsOwnHand(id, model)
                    && !show.wentToAnArea(card, now)) show.broken(id, card);
            });
            is.piles.forEach(function (pile) {
                var had = was.piles.find(function (one) { return one[0] === pile[0]; });
                if (had && pile[1] > had[1]) show.charged(id);
            });
            if (is.hand > was.hand && !drawing) show.gained(id, is.hand - was.hand, is, was);
            was.hazards.forEach(function (kind) { if (!inList(is.hazards, kind)) show.cleared(id); });
            was.auras.forEach(function (kind) { if (!inList(is.auras, kind)) show.cleared(id); });
            /* a hazard or an aura that came to stand over the seat: the first kit's burst -- not where the second pack's own
               picture of it stands over the seat from this model on (the second round's 5: it comes in in its place) */
            is.hazards.concat(is.auras).forEach(function (kind) {
                if (!inList(was.hazards, kind) && !inList(was.auras, kind) && OVER_FX[kind] && !(seats2 && atlasOf(show.front.kit, kind)))
                    show.at(id, OVER_FX[kind], {scale: 0.8, delay: 140});
            });
        });
        this.chains(chained, unchained);
        field = fieldNow(model);
        if (this.field && (field.weather !== this.field.weather || field.terrain !== this.field.terrain)) this.came(field, this.field, open);
        this.field = field;
        this.sounds.loops(this.state.field2 && this.state.mode !== 'fast' && !this.state.reduced && !this.state.simple ? field : null);  // the second round's loops under the table (the spec's 6.1; PENDING 177/170); the first round's field has none, and 极速, a page that asked that nothing move and 简易版 keep none of them
        this.back.set(field.weather, field.terrain);
    };

    Show.prototype.wentToAnArea = function (card, now) {
        /* the card stands in the equipment or the judgement area of a seat now: it was moved, not broken */
        var found = false;
        Object.keys(now).forEach(function (id) {
            if (inList(now[id].equips, card) || now[id].judge.some(function (one) { return one[0] === card; })) found = true;
        });
        return found;
    };

    Show.prototype.byItsOwnHand = function (id, model) {
        /* a skill the seat itself set off is among the lines that came with this model: what left its equipment went by
         * its own doing */
        var seats = this.before || {};
        return (model.log || []).some(function (line) { return line.kind === 'skill' && this.speaker(line.text, seats) === id; }, this);
    };

    Show.prototype.crosses = function (id, amount) {
        /* the green crosses of a recovery over the picture of the seat ``id``: three and as many as came back; where each
         * stands comes of the seat's place and the model's own number, that a model drawn again twinkles at the same places */
        var show = this, model = this.client.model, index = -1;
        (model.seats || []).forEach(function (seat, at) { if (seat.id === id) index = at; });
        return this.seat(this.front.twinkle(function () { return show.pictureBox(id); }, {amount: amount, plate: this.cardOf(id),
            seed: ((index + 1) * 31 + (Number(model.seq) || 0) % 89) % 97}), id);
    };

    Show.prototype.recovered = function (id, amount, was) {
        /* vigour came back (the spec's 3.5), whatever brought it back -- a 桃, a skill, the grassy terrain, 治愈铃声 --: green
         * crosses twinkle over the picture and the exact number rises at its edge; no ring, and the picture does not grow.
         * Heard once: here, or with the 桃's own cue (the cue ``play`` of a 桃 used on oneself, the ``rescue`` of one played
         * for a dying seat).  A seat saved from its end is said so (绝处逢生). */
        var saver = this.saving[id], own = this.open && this.open.rung && this.open.kind === 'tao';
        if (this.open && inList(this.open.targets, id) && !this.open.told[id]) this.open.told[id] = 'healed';
        if (!saver && !own) this.sound('heal');
        this.crosses(id, amount);
        this.word(id, '+' + amount, {colour: FX_RECOVERED, size: 18, at: this.edgeOf(id)});
        if (was.hp <= 0) {
            delete this.saving[id];
            this.banner('local', '绝处逢生', '', id, 900);
        }
    };

    Show.prototype.revived = function (id) {
        /* a seat that was down stands again (a skill of its hero's): said so, and no more -- no crosses and no number, for
         * what came back is no recovery of vigour by a card or a skill of the kind the crosses are for (the spec's 2.2) */
        this.banner('local', '绝处逢生', '', id, 900);
    };

    Show.prototype.drained = function (id, lost) {
        /* vigour went without a blow being dealt (失去体力): the number and a light, no burst */
        this.word(id, '\u2212' + lost, {size: 26});
        this.act(id, 'stung');
    };

    Show.prototype.fallen = function (id) {
        /* a seat is down: it comes apart and its card goes dark (its name and its role stay) */
        this.at(id, 'faint');
        this.act(id, 'falling');
        delete this.tipsy[id];
        delete this.bounds[id];                     // a seat that is down is of no chain any more: nothing is broken for it
        delete this.loose[id];
        /* a seat that is down is of no 决斗 any more: what the duel's state is to hold is let go with it */
        this.duels = this.duels.filter(function (one) { return one.source !== id && !inList(one.targets, id); });
    };

    Show.prototype.armoured = function (id) {
        this.at(id, 'armor', {scale: 0.8});
        this.sound('shield');
    };

    /** The hero of a seat is another (进化, 变身): the old one goes out in light and the new card is what the model says. */
    Show.prototype.transformed = function (id) {
        this.at(id, 'awaken', {scale: 1.2});
        this.sound('awaken');
    };

    Show.prototype.settled = function (id, skill, is) {
        /* a skill that happens once in a game happened (限定技, 觉醒技, 使命技): its show, by its kind.  A mission that
         * settled says so (the design's 5: 使命达成, and for a failure its real result): the whole of it where the rules'
         * own line of it in this model says it succeeded, a quiet word (``missionFailed``) elsewhere.  (The lines a mission
         * writes while it goes on are its bookkeeping and have no show: ``lines``.) */
        var one = is.skills.find(function (other) { return other[0] === skill; }), kind = one ? one[2] : 'limited', show = this;
        if (kind !== 'mission') return this.skill(id, skill, one ? one[1] : skill, kind);
        if (!((this.client.model && this.client.model.log) || []).some(function (line) {
            return line.kind === 'skill' && (line.text || '').indexOf(MISSION_DONE) >= 0 && show.speaker(line.text, show.before) === id;
        })) return this.missionFailed(id, skill, one ? one[1] : skill);
        return this.skill(id, skill, '使命达成', kind);
    };

    Show.prototype.missionFailed = function (id, skill, name) {
        /* a mission came to its end and was not achieved -- it settled in failure, or its owner lost it for failing
         * (``changed``): the skill's name over the middle of the table with 未成 under it, no light and no sound (its real
         * result is the line of the log, which the page shows) */
        if (this.state.mode === 'fast') return;
        this.banner('centre', name, '使命未成', id, 1100);
        this.flashSkill(id, skill);
    };

    Show.prototype.fresh = function (id, card) {
        /* a card came into the equipment of a seat: its chip shines for a moment (the design's 3.3) */
        var plate = this.page.plateOf(id), shown;
        if (root.document && plate) {
            shown = Array.prototype.find.call(plate.querySelectorAll('.sk-equip.is-filled'), function (node) { return node.skCard === card; });
            if (!shown) shown = plate.querySelector('.sk-equip.is-filled');
            if (shown) this.shine(shown);
        }
        if (this.equipping && this.equipping.seat === id && this.equipping.card === card) this.equipping = null;   // heard with the cue of it
        else this.sound('equip');
    };

    Show.prototype.broken = function (id, card) {
        /* a card left a seat's equipment for nowhere on the table by another's doing -- a card or a skill of another seat
         * that makes it go (真实拆除) --: it comes apart there */
        var open = this.open;
        if (open && open.kind === 'dismantle') return;           // a 过河拆桥's own: told with its cue ``effect``
        /* where the pile says it lies on it now, its copy flies from the slot it had to the pile and breaks as it lands (the
         * page keeps the box of the chip: ``slotOf``); a card that went elsewhere breaks nowhere */
        this.scrapped(card, id, this.page.slotOf ? this.page.slotOf(card) : null);
    };

    Show.prototype.charged = function (id) {
        /* a pile over a card grew (蓄力): a mote by the card */
        if (this.state.mode === 'cinematic') this.at(id, 'card_summon', {scale: 0.35, alpha: 0.8});
    };

    Show.prototype.cleared = function (id) {
        /* what stood over a seat -- its hazard, its aura -- is gone (除雾, 高速旋转, and 治愈铃声 since it is a trick,
         * 2027-01-03): a breath of wind */
        if (this.open && (this.open.kind === 'defog' || this.open.kind === 'rapid_spin' || this.open.kind === 'heal_bell')) {
            this.at(id, 'wind', {scale: 0.8});
        }
    };

    /** The weather or the terrain over the table changed: the layers behind the cards crossfade, and a terrain comes
     * with the pattern of the kit at the middle of the stage. */
    Show.prototype.came = function (field, was, open) {
        var spec = open && specOf(open.kind);
        if (spec && (spec.terrain || (spec.weather && !was.weather)) && this.state.mode !== 'fast') this.atMiddle('terrain', {scale: 1.2});
    };

    /** A game's first model on this page -- a page that joins a game in progress, comes back to one (a reload, a connection come
     *  back) or looks on --: the weather and the terrain that stand already are laid as they stand, fading in as what comes
     *  does; nothing is played for them (no burst at the middle of the stage).  The first model stays the baseline everything
     *  after is read against: nothing that happened before the page came is shown; but what STANDS is the page's to show from
     *  its first moment.  (2026-12-30: until now the first model told the canvases nothing of the field, so on a page that came
     *  to a table where a weather stood the weather was not shown until it changed; the chains of the seats and what stands
     *  over them were read off the model at every frame, the field was not.)  A 决斗 that is being resolved at the page's
     *  coming is not laid: one model says that there is one and who answered last, not who is duelling whom. */
    Show.prototype.laid = function (model) {
        this.field = fieldNow(model);
        this.sounds.loops(this.state.field2 && this.state.mode !== 'fast' && !this.state.reduced && !this.state.simple ? this.field : null);   /* the loops of what stands, as the field is laid as it stands (the spec's 6.1; PENDING 177/170) */
        this.back.set(this.field.weather, this.field.terrain);
        if (this.state.field2) this.back.ask();                /* their pictures asked for now, before the kit's common atlases (the spec's 4.2: 初始解码优先当前天气) */
        /* a 决斗 that is being resolved at the page's coming (PENDING 176): the model says the two seats of it
           (``stage.about``) and keeps the 决斗 itself on the stage's left -- the use is opened the way its play cue
           would have opened it, so the hot-blood state stands here to the end of the resolution.  Until 2027-01-01
           the model said neither, and a page that came in the middle showed no flames. */
        var stage = model.stage, first = stage && stage.cards && stage.cards[0];
        if (stage && stage.kind === 'response' && stage.about && stage.about.length === 2 && first && !this.open
            && (first.kind === 'duel' || this.kindOf(first, null) === 'duel')) {
            this.open = this.duels[this.duels.length] = {kind: 'duel', source: stage.about[0], targets: [stage.about[1]],
                                                         told: {}, id: 'u' + (++this.count), strike: true};
        }
    };

    Show.prototype.gained = function (id, count, is, was) {
        /* a seat's hand grew outside its draw phase (无中生有, a card taken or given): the backs of the cards fly from the
         * deck to its card -- mine by their faces into my hand */
        if (this.state.reduced || this.state.mode === 'fast' || !root.document) return;
        if (this.page.flyGains) this.page.flyGains(id, count, is.cards.filter(function (card) { return !inList(was.cards, card); }),
                                           this.gainedBy && this.gainedBy.to === id ? this.gainedBy.from : null);
        this.sound('card_move');
    };

    /** The lines of the log that came with the model: a skill set off, how the judgement before came out, a card that did
     *  nothing to the seat it was for (the rules say so in as many words, naming the seat: 仁王盾, 藤甲). */
    Show.prototype.lines = function (log, now) {
        var show = this, turn = this.turn(), judged = false, said = false;
        (log || []).forEach(function (line) {
            var text = line.text || '', owner = show.speaker(text, now), skill, open = show.open, kept = [];
            if (line.kind === 'skill' && owner) {
                skill = show.skillOf(text, now[owner]);
                /* a mission's line is its bookkeeping (a mark laid, a mark spent: at about every card its owner uses): it has
                 * no show of its own and is not counted among the skills set off -- its show is the one it has when it
                 * settles (``settled``) */
                if (skill && skill[2] !== 'mission') {
                    show.skill(owner, skill[0], skill[1], skill[2]);
                    show.figures.skills[owner] = (show.figures.skills[owner] || 0) + 1;
                }
            } else if (line.kind === 'judgement' && show.judging) {
                /* what the card turned over came to is said in two lines at times (the card, then what it means for the
                 * seat): the word stands when one of them says a phase is skipped -- never guessed from the card */
                judged = true;
                if (!said && text.indexOf('跳过') >= 0) {
                    said = true;
                    show.word(show.judging.actor, '跳过阶段', {colour: FX_MISSED, size: 20, delay: 60});
                }
            } else if (open && PREVENT_WORDS.some(function (word) { return text.indexOf(word) >= 0; })) {
                open.targets.forEach(function (id) {
                    if (!open.told[id] && now[id] && text.indexOf(now[id].name) >= 0) kept.push(id);
                });
                kept.forEach(function (id, at) {
                    open.told[id] = 'spared';
                    show.spared(id, at * 65);
                });
            }
        });
        Object.keys(this.tipsy).forEach(function (id) { if (show.tipsy[id] !== turn) delete show.tipsy[id]; });
        if (judged) this.judging = null;
    };

    Show.prototype.speaker = function (text, now) {
        /* the seat whose name opens a line of the log */
        var found = null;
        Object.keys(now || {}).forEach(function (id) {
            if (now[id].name && text.indexOf(now[id].name) === 0) found = id;
        });
        return found;
    };

    Show.prototype.skillOf = function (text, seat) {
        /* ``[id, name, kind]`` of the skill a line says its owner set off (``X发动Y``), by the name the theme gives it */
        var found = null, rest = text.slice(text.indexOf('发动') + 2);
        if (text.indexOf('发动') < 0) return null;
        seat.skills.forEach(function (one) {
            if (rest.indexOf(one[1]) === 0 && (!found || one[1].length > found[1].length)) found = one;
        });
        return found;
    };

    /** What is shown for a skill (the design's 5).  A locked one only has its sign flash where it stands; one that is
     * chosen has its name by its owner's card; one that happens once in a game, or a legendary one, its name over the
     * middle of the table; one that wakes or settles a mission has the whole of it -- the light, the banner with the
     * hero's name -- gone at a touch.  ``SKILL_FX`` says what is played where it is set off. */
    Show.prototype.skill = function (owner, id, name, kind) {
        var spec = SKILL_FX[id] || null, level = kind === 'awaken' || kind === 'mission' ? 'grand' : inList(['limited', 'legendary'], kind) ? 'centre' : 'local';
        if (this.state.mode === 'fast') return;
        if (kind === 'locked') level = null;
        if (spec && spec.self) this.at(owner, spec.self, {scale: level === 'grand' ? 1.5 : 1});
        else if (level === 'grand') this.at(owner, 'awaken', {scale: 1.5});
        if (level === 'grand') this.sound('awaken');
        if (level) this.banner(level, name, level === 'grand' ? this.seatName(owner) : '', owner, level === 'grand' ? 1500 : 1100);

        this.flashSkill(owner, id);
    };

    Show.prototype.seatName = function (id) {
        return this.before && this.before[id] ? this.before[id].name : '';
    };

    Show.prototype.spared = function (id, delay) {
        /* a card did nothing to the seat it was for: a shield and the word, no wound (防止) */
        this.at(id, 'negate', {scale: 0.7, delay: delay || 0});
        this.word(id, '无效', {colour: FX_SHIELD, size: 24, delay: (delay || 0) + 60});
        this.sound('shield');
    };

    /** The game is over (the design's 8).  Won: the fall of the last foe is seen a little slower for a moment, then the
     * victory plays over the middle of the table and the end stands on the page when it is over -- or at a touch.  Lost:
     * the table stays quiet, no flash for a loss; the end stands at once.  Nothing is held where nothing is shown. */
    Show.prototype.over = function (model) {
        var won = !!(model.result && model.result.outcome === 'win'), show = this, speed = Math.max(1, this.client.speed || 1);
        this.duels = [];                        // the game is over: no 决斗 goes on (one that was open when the last seat fell)
        this.batches = [];
        if (!this.kit || this.state.reduced || this.state.mode === 'fast' || !won) return;
        this.held = 1;
        this.state.slow = 0.6;
        this.front.play('victory', {at: this.anchor('middle'), scale: 1.6, delay: 650});
        this.untimer();
        /* the end stands on the page when the victory has been seen whole (``FX_VICTORY``: its delay and its length on the
         * show's clock, which runs the slower for a moment), or sooner at a touch on the banner (``Show.skip``) */
        this.banner('grand', model.result.title, '', null, FX_VICTORY);
        this.slowness = root.setTimeout(function () { show.state.slow = 1; }, 250 / speed);
        this.sound('awaken');
    };

    // the small parts everything above is made of

    /** A number or a word over the card of the seat ``id`` (``Show.crest``: the middle of its portrait): written in the
     *  size the design gives for a desk's field, smaller where the field or that card is smaller (as an effect is: the
     *  same measure), never under ``FX_TEXT_LEAST``. */
    Show.prototype.word = function (id, text, options) {
        /* ``options.at``: where it stands, where that is not over the middle of the picture (a recovery's number rises from the
         * picture's edge) */
        return this.seat(this.front.popup(text, options && options.at ? options.at : this.crest(id), Object.assign({plate: this.cardOf(id)}, options || {})), id);
    };

    /** The job is played on the card of the seat ``id``: what a test reads of the show. */
    Show.prototype.seat = function (job, id) {
        if (job) job.seat = id;
        return job;
    };

    /** An effect of the kit over the card of the seat ``id``.  Asked twice with one model -- two skills set off at once
     * that share an effect --, it is played once: the second would only draw the same flash over the first. */
    Show.prototype.at = function (id, effect, options) {
        var key = effect + '@' + id, asked = this.askedNow;
        if (asked && key in asked) return asked[key];
        var job = this.front.play(effect, Object.assign({at: this.figure(id), plate: this.cardOf(id)}, options || {}));
        if (asked) asked[key] = job;
        return this.seat(job, id);
    };

    Show.prototype.atMiddle = function (effect, options) {
        return this.front.play(effect, Object.assign({at: this.anchor('middle')}, options || {}));
    };

    /** An effect flies from the card of ``source`` to the edge of the card of ``target``: a volley of arrows. */
    Show.prototype.travel = function (effect, source, target, options) {
        var show = this;
        return this.front.play(effect, Object.assign({
            from: this.figure(source),
            to: function () {
                var to = show.figure(target), from = show.figure(source), box = show.cardOf(target) && show.cardOf(target)();
                var edge = to && from && box ? edgeOf(box, from.x, from.y) : null;
                return edge ? {x: edge[0], y: edge[1]} : to;
            },
            plate: this.cardOf(target)
        }, options || {}));
    };

    /** At the middle of the way between two seats: where a 决斗 is struck. */
    Show.prototype.between = function (one, other, effect) {
        var show = this;
        this.front.play(effect, {at: function () {
            var a = show.figure(one), b = show.figure(other);
            return a && b ? {x: (a.x + b.x) / 2, y: (a.y + b.y) / 2} : null;
        }, scale: 1.1});
    };

    /** The node shines for a moment: the chip of an equipment card as it comes, the key of a skill as it is set off. */
    Show.prototype.shine = function (node) {
        node.classList.remove('is-fresh');
        void node.offsetWidth;
        node.classList.add('is-fresh');
    };

    Show.prototype.flashSkill = function (owner, id) {
        /* the sign of a skill flashes where it stands: its key in my region of skills while it is mine */
        var found = null;
        if (!root.document || !this.page.nodes.skills || this.client.model.me !== owner) return;
        Array.prototype.forEach.call(this.page.nodes.skills.children, function (node) {
            if (node.dataset.id === id) found = node;
        });
        if (found) this.shine(found);
    };

    /** Whether the end of the game is held back for its show (``Page.drawGame`` keeps the end off the page meanwhile). */
    Show.prototype.holding = function () {
        return !!this.held;
    };

    /** The end of the show before its time (a touch on its banner). */
    Show.prototype.skip = function () {
        this.state.slow = 1;
        this.unbanner();
    };

    /** What the page says of the game at its end, from what it saw itself (the design's 8: no figure is made up): who
     * dealt most, who saved most, who set most skills off, and the longest run of blows.  Null where the page did not see
     * the game from its start. */
    Show.prototype.figuresOf = function () {
        var figures = this.figures;
        var most = function (table) {
            var best = null;
            Object.keys(table).forEach(function (id) { if (!best || table[id] > table[best]) best = id; });
            return best && table[best] > 0 ? [this.seatName(best), table[best]] : null;
        };
        return {damage: most.call(this, figures.damage), saves: most.call(this, figures.saves), skills: most.call(this, figures.skills),
                combo: this.combo.most};
    };

    /** What a test reads of the show's settings (``Client.show``): its level and word, the speed, the three switches. */
    function readShow(client) {
        var show = client.show || {}, mode = inList(FX_MODES, show.mode) ? show.mode : 'standard';
        var reading = {mode: mode, word: FX_MODE_WORDS[mode], speed: client.speed, ambient: show.ambient !== false, shake: show.shake !== false,
                       mute: !!show.mute, modes: FX_MODES.map(function (one) { return [one, FX_MODE_WORDS[one]]; }), speeds: SPEEDS.slice()};
        if (client.fx && client.fx.r2) {                        // the second round's four ways back, where the theme has its pack
            reading.second = true;
            ['field2', 'seats2', 'duel2', 'chain2'].forEach(function (key) { reading[key] = show[key] !== false; });
        }
        return reading;
    }

    // -- the page's part: the canvases, the banner, the settings of the show, and the flights of cards gained ----------------------

    /** The canvases of the show, its banner, the panel of its settings and the first game's word of it: made once with the
     *  page.  The canvas behind the seats' cards is the first child of the table (under every card); the one over the table
     *  and my own card stands in the body, under the box of a seat's skills and the tray; the banner between them.  The key
     *  of the speed says the level of the show beside the speed, and held down (or asked with the right button) opens the
     *  settings: the design's 10 has them behind the one key there was. */
    Page.prototype.buildShow = function () {
        var nodes = this.nodes, element = this.element, page = this;
        nodes.fxBack = document.createElement('canvas');
        nodes.fxBack.className = 'sk-fx sk-fx-back';
        nodes.fxBack.setAttribute('aria-hidden', 'true');
        nodes.table.insertBefore(nodes.fxBack, nodes.table.firstChild);
        nodes.fxFront = document.createElement('canvas');
        nodes.fxFront.className = 'sk-fx sk-fx-front';
        nodes.fxFront.setAttribute('aria-hidden', 'true');
        nodes.body.insertBefore(nodes.fxFront, nodes.peek);
        nodes.banner = el('div', 'sk-banner');
        nodes.banner.setAttribute('aria-live', 'polite');
        nodes.body.insertBefore(nodes.banner, nodes.peek);
        nodes.show = el('div', 'sk-show');
        nodes.show.hidden = true;
        element.appendChild(nodes.show);
        nodes.showTip = el('div', 'sk-show-first', FX_FIRST);
        nodes.showTip.hidden = true;
        element.appendChild(nodes.showTip);
        nodes.speed.replaceChildren(el('span', 'sk-speed-times', nodes.speed.textContent), el('span', 'sk-speed-mode', ''));
        nodes.speed.title = speedTip(1) + '；长按或右键：演出的设置';
        nodes.banner.addEventListener('click', function () { page.show.skip(); });
        nodes.speed.addEventListener('contextmenu', function (event) {
            event.preventDefault();
            page.showFxSettings(true);
        });
        nodes.speed.addEventListener('pointerdown', function () {
            page.pressSpeed = root.setTimeout(function () { page.pressSpeed = null; page.swallowShow = true; page.showFxSettings(true); }, FX_HOLD);
        });
        ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (name) {
            nodes.speed.addEventListener(name, function () {
                if (page.pressSpeed) root.clearTimeout(page.pressSpeed);
                page.pressSpeed = null;
            });
        });
        this.showHearing = function (event) { page.showAway(event); };
        document.addEventListener('pointerdown', this.showHearing, true);
        document.addEventListener('keydown', this.showHearing, true);
        this.tipHearing = function (event) { page.tipAway(event); };
        document.addEventListener('pointerdown', this.tipHearing, true);
        document.addEventListener('keydown', this.tipHearing, true);
        element.addEventListener('click', function (event) {
            // the click a finger or a mouse sends after the key was held down is no click of the key
            if (page.swallowShow) {
                page.swallowShow = false;
                event.stopPropagation();
                event.preventDefault();
            }
        }, true);
    };

    /** The key of the speed was held down or asked with the right button: the settings of the show stand under the line
     *  above the table, or go. */
    Page.prototype.showFxSettings = function (on) {
        var nodes = this.nodes;
        on = on === undefined ? nodes.show.hidden : !!on;
        if (on === !nodes.show.hidden) return;
        nodes.show.hidden = !on;
        if (on) {
            this.drawShow();
            this.tipGone();
            nodes.speed.setAttribute('aria-expanded', 'true');
        } else nodes.speed.removeAttribute('aria-expanded');
    };

    /** A press anywhere else while the settings stand: they go before it does what it was for. */
    Page.prototype.showAway = function (event) {
        var nodes = this.nodes;
        if (event.type === 'keydown' ? event.key !== 'Escape' : nodes.show.hidden || nodes.show.contains(event.target) || event.target === nodes.speed) return;
        this.showFxSettings(false);
    };

    Page.prototype.tipAway = function (event) {
        /* the first press anywhere (but on the key of the speed, which is told of in the word) ends the first game's word */
        if (event.type === 'keydown' || event.target !== this.nodes.speed) this.tipGone();
    };

    /** A key of the settings was pressed: said true; anything else is another key's. */
    Page.prototype.showClicked = function (act, target) {
        var client = this.client, key = target.dataset.id;
        if (act === 'show-mode') client.setShow('mode', key);
        else if (act === 'show-speed') client.setSpeed(Number(key));
        else if (act === 'show-switch') {
            client.setShow(key, !client.show[key]);
            if (!client.show.mute) this.show.sounds.unlock();       // still the touch that pressed the key
        } else return false;
        return true;
    };

    /** What the line above the table says of the show -- the speed and, on a desk, its level -- and the settings while they
     *  stand; and the word of where they are, once, on the first game a page shows. */
    Page.prototype.drawShow = function () {
        var client = this.client, nodes = this.nodes, reading = readShow(client), panel = nodes.show;
        nodes.speed.querySelector('.sk-speed-times').textContent = reading.speed + '×';
        nodes.speed.querySelector('.sk-speed-mode').textContent = reading.word;
        if (!panel.hidden) {
            var choices = function (holder, act, items, current) {
                items.forEach(function (item) {
                    var node = button('sk-choice sk-show-key', act, item[1]);
                    node.dataset.id = String(item[0]);
                    this.setOn(node, String(item[0]) === String(current));
                    holder.appendChild(node);
                }, this);
            };
            panel.replaceChildren(el('div', 'sk-show-title', '演出'));
            var row = function (word, act) {
                var line = el('div', 'sk-show-row');
                line.appendChild(el('span', 'sk-show-label', word));
                panel.appendChild(line);
                choices.call(this, line, act, act === 'show-mode' ? reading.modes : reading.speeds.map(function (speed) { return [speed, speed + '×']; }),
                              act === 'show-mode' ? reading.mode : reading.speed);
            };
            row.call(this, '档次', 'show-mode');
            row.call(this, '速度', 'show-speed');
            var switches = el('div', 'sk-show-row');
            switches.appendChild(el('span', 'sk-show-label', '开关'));
            [['ambient', '动态环境'], ['shake', '受击震动'], ['mute', '静音']].forEach(function (one) {
                var node = button('sk-choice sk-show-key', 'show-switch', one[1]);
                node.dataset.id = one[0];
                node.setAttribute('aria-pressed', reading[one[0]] ? 'true' : 'false');
                node.classList.toggle('is-on', !!reading[one[0]]);
                switches.appendChild(node);
            });
            panel.appendChild(switches);
            if (reading.second) {                               // the second round's four modules, where the theme has its pack (the spec's 1)
                var ways = el('div', 'sk-show-row');
                ways.appendChild(el('span', 'sk-show-label', '新版'));
                [['field2', '场地'], ['seats2', '角色环境'], ['duel2', '热血态'], ['chain2', '铁索']].forEach(function (one) {
                    var way = button('sk-choice sk-show-key', 'show-switch', one[1]);
                    way.dataset.id = one[0];
                    way.setAttribute('aria-pressed', reading[one[0]] ? 'true' : 'false');
                    way.classList.toggle('is-on', !!reading[one[0]]);
                    ways.appendChild(way);
                });
                panel.appendChild(ways);
                panel.appendChild(el('p', 'sk-show-note', '新版的场地、角色环境、热血态和铁索：关掉哪一项，哪一项就回到原来的做法。'));
            }
            panel.appendChild(el('p', 'sk-show-note', '标准：保留主体；沉浸：完整演出；极速：只留关键反馈。页面设置了「减少动态」时不播放动画。'));
        }
        if (!this.tipAsked && client.screen === 'game' && client.model && !client.model.draft) {
            this.tipAsked = true;
            if (!client.read('show_tip', '') && client.fx) {
                nodes.showTip.textContent = this.phoneMode() ? FX_FIRST_PHONE : FX_FIRST;
                nodes.showTip.hidden = false;
                client.keep('show_tip', '1');                    // said once in a page's life, however it ends
                root.setTimeout(function () { nodes.showTip.hidden = true; }, 9000);
            }
        }
    };

    /** Where the first game's word of the settings stands: of seven places inside the table -- its four corners, the
     *  middle of its foot and the middle of each side -- the one that covers least of what the table shows (a card of
     *  a seat, the piles, the sentence, the cards and the targets of the stage, the field's tiles, the tray, the line
     *  of the hint; the stage's own and a seat's card count triple: on a crowded table of five the better place is
     *  the one over what is of the field only).  It goes at the first press anywhere. */
    Page.prototype.placeShowTip = function () {
        var nodes = this.nodes, tip = nodes.showTip, page = this, home = this.element.getBoundingClientRect();
        var table = nodes.table.getBoundingClientRect(), width = tip.offsetWidth, height = tip.offsetHeight, gap = 8, least = null;
        var covers = function (left, top) {
            var over = 0;
            Array.prototype.forEach.call(nodes.table.querySelectorAll(
                '.sk-plate, .sk-piles, .sk-stage > *, .sk-field, .sk-tray, .sk-hint-line'), function (node) {
                var box = node.getBoundingClientRect();
                if (!box.width || !box.height) return;
                var hit = Math.max(0, Math.min(left + width, box.right) - Math.max(left, box.left)) *
                          Math.max(0, Math.min(top + height, box.bottom) - Math.max(top, box.top));
                if (!hit) return;
                /* the stage's own cards and lines, and a seat's card, are worth more than the field's tiles and the piles:
                   on a crowded table of five every place covers something, and the better one covers only what is of the
                   field (PENDING 169) */
                over += hit * (node.matches('.sk-stage-text, .sk-stage-targets, .sk-stage-cards, .sk-plate') ? 3 : 1);
            });
            return over;
        };
        [{left: table.right - width - gap, top: table.top + gap}, {left: table.left + gap, top: table.top + gap},
         {left: table.left + gap, top: table.bottom - height - gap}, {left: table.right - width - gap, top: table.bottom - height - gap},
         {left: table.left + (table.width - width) / 2, top: table.bottom - height - gap},
         {left: table.left + gap, top: table.top + (table.height - height) / 2},
         {left: table.right - width - gap, top: table.top + (table.height - height) / 2}].forEach(function (one) {
            var over = covers(one.left, one.top);
            if (!least || over < least.over) least = {left: one.left, top: one.top, over: over};
        });
        if (!least) return;
        tip.style.left = Math.round(least.left - home.left) + 'px';
        tip.style.top = Math.round(least.top - home.top) + 'px';
    };

    /** The first game's word of the settings is over: before a press anywhere does what it was for, when the settings
     *  stand, and when the table goes. */
    Page.prototype.tipGone = function () {
        if (!this.nodes.showTip.hidden) this.nodes.showTip.hidden = true;
    };

    /** Cards came into the hand of the seat ``id`` outside its draw phase (``Show.gained``): ``count`` backs from the deck
     *  -- or from the card of the seat ``from``, where they were taken from it -- to the card of the seat; mine by their
     *  faces (``fresh``: their ids) into my hand. */
    Page.prototype.flyGains = function (id, count, fresh, from) {
        if (!this.moves() || !root.Element || !Element.prototype.animate) return;
        var page = this, model = this.client.model, deck = this.nodes.piles.querySelector('.sk-pile .sk-deck');
        var mine = id === model.me, source = from ? this.plateOf(from) : deck;
        var from_ = source && source.getBoundingClientRect(), ms = this.ms(300), gap = this.ms(70);
        var hand = mine && fresh.length && this.nodes.hand.offsetWidth ? this.nodes.hand.getBoundingClientRect() : null;
        var plate = !hand && this.plateOf(id), to = plate && plate.getBoundingClientRect(), card;
        if (!from_ || !from_.width) return;
        if (hand) {
            fresh.slice(0, 3).forEach(function (cardId, index) {
                card = model.hand.find(function (one) { return one.id === cardId; });
                if (card) page.flyGhost(from_, hand, ms, index * gap, cardNode(card, 'mini', null, page.client.art));
            });
            return;
        }
        if (!to || !to.width) return;
        for (var index = 0; index < Math.min(count, 3); index += 1) page.flyGhost(from_, to, ms, index * gap, null);
    };

    /** What the page says of the game at its end, from what it saw (``Show.figuresOf``): a line under the facts of the end.
     *  Nothing where the page asked that nothing be shown of the sort or nothing was counted. */
    Page.prototype.drawFigures = function (overlay) {
        var node = this.nodes.overlayFigures, text = '', figures;
        if (!node) {
            node = this.nodes.overlayFigures = el('p', 'sk-overlay-facts sk-overlay-figures');
            this.nodes.overlayFacts.after(node);
        }
        if (overlay && this.client.show && this.client.show.mode !== 'fast') {
            figures = this.show.figuresOf();
            [['伤害最高', figures.damage], ['救援最多', figures.saves], ['技能最多', figures.skills]].forEach(function (one) {
                if (one[1]) text += (text ? '\u3000·\u3000' : '') + one[0] + '\u3000' + one[1][0] + '（' + one[1][1] + (one[0] === '伤害最高' ? ' 点' : ' 次') + '）';
            });
            if (figures.combo > 1) text += (text ? '\u3000·\u3000' : '') + '连击 x' + figures.combo;
        }
        node.textContent = text;
        node.hidden = !text;
    };

    root.PokeShark = {
        version: VERSION, read: read, readForm: readForm, readCodex: readCodex, Client: Client,
        plan: plan, Choice: Choice, cardsDown: cardsDown,          // the page's copy of the presenter's rules
        dragOf: dragOf, dropCard: dropCard, TABLE: TABLE,          // ... of a card dragged to where it is used
        trayOf: trayOf, clickTray: clickTray, clickTrayRow: clickTrayRow, followed: followed,
        waitsForPerson: waitsForPerson, tooltipOfCard: tooltipOfCard, tooltipOfSeat: tooltipOfSeat, cardWords: cardWords,
        markWords: markWords, beliefsWords: beliefsWords, AUTO: AUTO, MANUAL: MANUAL,
        waitsForPerson: waitsForPerson, tooltipOfCard: tooltipOfCard, cardWords: cardWords,
        readShow: readShow,                                                  // the show's settings as the page reads them
        // the battle's show: its engine, what it reads off the game, and its tables -- what a test holds to the data and to the kit
        show: {BattleFx: BattleFx, FieldFx: FieldFx, FxSounds: FxSounds, Show: Show, readShowSettings: readShowSettings,
               CARD_FX: CARD_FX, SKILL_FX: SKILL_FX, HERO_FX: HERO_FX, WEATHER_FX: WEATHER_FX, TERRAIN_FX: TERRAIN_FX,
               GUARDED: GUARDED, KILLS: KILLS, DODGEABLE: DODGEABLE, PREVENT_WORDS: PREVENT_WORDS, FX_SOUNDS: FX_SOUNDS,
               LOOP_OF: LOOP_OF, FX_LOOP_GAIN: FX_LOOP_GAIN, FX_LOOP_FADE: FX_LOOP_FADE,
               FX_STEPS: FX_STEPS, FX_FRAME_BUDGET: FX_FRAME_BUDGET, FX_CALM: FX_CALM, FX_CALM_MOST: FX_CALM_MOST, FX_CANVAS_MOST: FX_CANVAS_MOST,
               FX_FIELD_PICTURES_LOW: FX_FIELD_PICTURES_LOW,
               FX_WATCH_LEAST: FX_WATCH_LEAST, FX_WATCH_MS: FX_WATCH_MS,
               FX_MODES: FX_MODES, KILL_NATURE: KILL_NATURE, NATURE_WORDS: NATURE_WORDS, natureOf: natureOf, FX_WAIT: FX_WAIT,
               budget: budget, FX_QUIET: FX_QUIET, FX_QUIET_ROOM: FX_QUIET_ROOM, FIELD_TINT: FIELD_TINT, FIELD_FAR: FIELD_FAR,
               FIELD_AIR: FIELD_AIR, TERRAIN_AIR: TERRAIN_AIR, FX_FIELD_MOST: FX_FIELD_MOST,
               SLOT_KINDS: SLOT_KINDS, SLOT_STRIKE: SLOT_STRIKE, SLOT_PLACE: SLOT_PLACE, SLOT_CARD: SLOT_CARD, SLOT_FADE: SLOT_FADE,
               SLOT_SMALL: SLOT_SMALL, slotPlace: slotPlace, slotSentence: slotSentence,
               HOT_SHARES: HOT_SHARES, HOT_MS: HOT_MS, HOT_STAGGER: HOT_STAGGER, HOT_FLAME_MS: HOT_FLAME_MS, HOT_DIM: HOT_DIM, HOT_EDGE: HOT_EDGE}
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
    /** The bench of the arena (擂台): the word 替补 and the heroes that wait to mount my seat, each a chip in
       its kingdom's colour; the tool tip says the vigour.  The model of my seat alone carries them. */
    function benchNode(bench, client) {
        var base = client.art;
        var node = el('div', 'sk-bench');
        node.appendChild(el('span', 'sk-bench-word', '替补'));
        bench.forEach(function (hero) {
            var chip = el('span', 'sk-bench-chip');
            chip.style.setProperty('--kingdom', hero.colour);
            if (hero.art) {
                chip.classList.add('has-art');
                chip.style.setProperty('--sk-portrait', cssUrl(base, hero.art));
            } else {
                // the theme has no portrait of the hero: the host's sprite of it, as the plates draw
                var sprite = spriteOf(hero, client);
                if (sprite) {
                    chip.classList.add('has-sprite');
                    var img = document.createElement('img');
                    img.className = 'sk-bench-sprite';
                    img.alt = '';
                    img.draggable = false;
                    img.src = sprite;
                    img.addEventListener('error', function () { img.remove(); });
                    chip.insertBefore(img, chip.firstChild);
                }
            }
            chip.appendChild(el('span', 'sk-bench-name', hero.name));
            chip.title = hero.kingdom + '\u3000' + hero.name + '\u3000' + hero.hp + ' 点体力'
                + (hero.half_heart ? '+½' : '');
            node.appendChild(chip);
        });
        return node;
    }

    function plateNode(plate, base) {
        var node = document.createElement(plate.targetable ? 'button' : 'div');
        node.className = 'sk-plate' + (plate.dead ? ' is-dead' : '') + (plate.current ? ' is-current' : '')
            + (plate.targetable ? ' is-targetable' : '') + (plate.targeted ? ' is-targeted' : '')
            + (plate.turned ? ' is-turned' : '') + (plate.bubble ? ' has-bubble' : '')
            // its label of role is wider than a role's name (the marks of identity): one that opens the picker, or a guess with its sign
            + (plate.markable && plate.marks === MANUAL || plate.mark && plate.mark.how === AUTO ? ' has-mark' : '');
        // every plate says which seat it is: the number that rises from it when it loses (the battle's show, ``Show.cut``),
        // the way shown to it from a card on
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
        this.buildShow();                     // the canvases, the banner and the settings of the battle's show
        this.show = new Show(this);           // what the kit plays for the game the page shows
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
        if (this.show && this.showClicked(act, target)) return;      // the keys of the show's settings
        if (this.show && (act === 'card' || act === 'skill')) this.show.sound('card_select');     // a card or a skill chosen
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
        var head = el('div', 'sk-peek-head');       // (no key of its own since 2026-12-31, the user's word -- the box
        if (target.field) {                         // shuts by a tap anywhere outside it, as the card's words do)
            var item = target.field;
            head.appendChild(el('span', 'sk-peek-name is-environment', item.name));
            head.appendChild(el('span', 'sk-peek-kingdom', item.slot));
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
        if (client.screen !== 'game' && this.show) this.show.quiet();       // off the table the show is over
        if (client.screen !== 'game' && this.nodes.showTip) this.nodes.showTip.hidden = true;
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
        // the arena (擂台): no hero is named -- the list leaves the page, the pools and the packs stay on it
        nodes.setupHeroes.hidden = !!reading.pickForced;
        nodes.setupHeroes.disabled = !!reading.pickForced;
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
        nodes.setupHeroesRow = heroes.parentElement;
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
                holder.appendChild(cardNode(value[6], 'hand', {}, {art: client.art}));      // the codex says what a card looks like: its picture stands while the page draws 简易 (PENDING 149)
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
        if (draft.kind === 'arena') return this.drawArenaDraft(draft);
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

    /** The arena's draft screen (擂台，2026-12-30): the ten cards -- a dark one by its back and the word 暗牌,
       the hero it is where the player holds it --, the chips of what has been taken, the player's own cards,
       and, once the cards have run out, the order the heroes mount in.  What answering with takes each card is
       the model's `pick_id` (a hero id, or the place hidden:N of a dark one); the click way is the old draft's. */
    Page.prototype.drawArenaDraft = function (draft) {
        var client = this.client, model = client.model, page = this;
        this.drawArt(model.art);
        var key = JSON.stringify(['arena', draft.phase, draft.message, draft.role_word, draft.turn_word,
                                  draft.taken_chips,
                                  draft.cards.map(function (card) {
                                      return [card.faceup, card.hero ? card.hero.id : null,
                                              card.mine, card.taken_word, card.pick_id];
                                  }),
                                  draft.my_cards.map(function (hero) { return hero.id; }),
                                  draft.order ? {
                                      mine: draft.order.mine.map(function (hero) { return hero.id; }),
                                      left: draft.order.left.map(function (hero) { return hero.id; })
                                  } : null,
                                  client.pickedHero, client.pendingOrder.slice(),
                                  model.request ? model.request.id : null]);
        if (this.drawn.draft === key) return;
        this.drawn.draft = key;
        var root = this.nodes.draft;
        root.replaceChildren();
        var panel = el('div', 'sk-draft-panel');
        root.appendChild(panel);
        var head = el('header', 'sk-draft-head');
        head.appendChild(el('h2', 'sk-draft-title', draft.title));
        if (draft.message) head.appendChild(el('p', 'sk-draft-message', draft.message));
        panel.appendChild(head);
        var note = el('div', 'sk-draft-note');
        note.appendChild(el('span', 'sk-draft-role', '你是' + draft.role_word));
        if (draft.turn_word) note.appendChild(el('span', 'sk-draft-turn', '轮到' + draft.turn_word + '选牌'));
        panel.appendChild(note);
        var chips = el('div', 'sk-draft-taken');
        draft.taken_chips.forEach(function (chip) {
            var word = chip.dark ? chip.word + '\u3000暗牌' : chip.word + '\u3000【' + chip.hero.name + '】';
            chips.appendChild(el('span', 'sk-draft-chip', word));
        });
        panel.appendChild(chips);
        if (draft.phase === 'order') {
            // the three slots of the mounting order -- the ones the server placed and, beside them, the ones the
            // player has staged but not confirmed yet (``clickCandidate``) -- then the cards left to place under them
            var leftOf = {};
            draft.order.left.forEach(function (hero) { leftOf[hero.id] = hero; });
            // ``pendingOrder`` is indexed by ABSOLUTE place (a hole stands where a staged one was taken out; none
            // of the later heroes steps forward, the user's word of 2026-12-31)
            var slots = draft.order.mine.concat(client.pendingOrder.map(function (id) { return leftOf[id]; }));
            var strip = el('div', 'sk-arena-order');
            for (var at = 0; at < 3; at++) {
                var hero = slots[at] || null;
                var slot = el('span', 'sk-arena-slot' + (hero ? ' is-filled' : ''));
                slot.appendChild(el('span', 'sk-arena-slot-no', String(at + 1)));
                if (hero) {
                    // the hero's picture as a candidate's card draws it: the theme's portrait, else the host's sprite
                    // (the box stood empty for a hero of the wild kingdom until 2026-12-31)
                    var portrait = el('span', 'sk-arena-slot-portrait');
                    if (hero.art) {
                        portrait.classList.add('has-art');
                        portrait.style.setProperty('--sk-portrait', cssUrl(client.art, hero.art));
                    } else {
                        var sprite = spriteOf(hero, client);
                        if (sprite) {
                            var img = document.createElement('img');
                            img.className = 'sk-arena-slot-sprite';
                            img.alt = '';
                            img.draggable = false;
                            img.src = sprite;
                            img.addEventListener('error', function () { img.remove(); });
                            portrait.appendChild(img);
                        }
                    }
                    slot.appendChild(portrait);
                    slot.appendChild(el('span', 'sk-arena-slot-name', hero.name));
                }
                strip.appendChild(slot);
            }
            panel.appendChild(strip);
        }
        var mine = el('div', 'sk-arena-mine');
        mine.appendChild(el('span', 'sk-arena-mine-word', '你的角色'));
        draft.my_cards.forEach(function (hero) {
            var chip = el('span', 'sk-arena-mine-chip', hero.name);
            chip.style.setProperty('--kingdom', hero.colour);
            chip.title = hero.kingdom_name + '\u3000' + hero.name + '\u3000' + hero.hp + ' 点体力';
            if (draft.phase === 'order' && draft.order.mine.some(function (placed) { return placed.id === hero.id; })) {
                chip.classList.add('is-placed');
            }
            mine.appendChild(chip);
        });
        panel.appendChild(mine);
        var grid = el('div', 'sk-draft-cards');
        if (draft.phase === 'order') {
            draft.order.left.forEach(function (hero) {
                var node = page.candidateNode(hero, false, false);
                var staged = client.pendingOrder.indexOf(hero.id);
                if (staged >= 0) {
                    node.appendChild(el('span', 'sk-candidate-orderno', String(staged + 1)));
                }
                grid.appendChild(node);
            });
        } else {
            draft.cards.forEach(function (card) {
                if (card.pick_id && card.pick_id.indexOf('hidden:') !== 0) {
                    grid.appendChild(page.candidateNode(card.hero, !!card.taken_word,
                                                        card.hero.id === client.pickedHero));
                } else {
                    grid.appendChild(page.darkCandidateNode(card));
                }
            });
        }
        panel.appendChild(grid);
        var foot = el('div', 'sk-draft-foot');
        foot.appendChild(button('', 'back', '离开'));
        foot.appendChild(el('span', 'sk-draft-room', ''));
        var confirm = button('sk-primary', 'confirm-pick', '确定');
        confirm.disabled = draft.phase === 'order'
            ? draft.order.mine.length + client.pendingOrder.filter(function (id) { return id; }).length < 3
            : !client.pickedHero;
        foot.appendChild(confirm);
        panel.appendChild(foot);
    };

    /** A dark card of the arena's draft: a card the size of any candidate whose whole face is the back of a card
       (2026-12-30, the user's word: it says no word), dimmed and marked × with who took it once it is gone; a dark
       card the player holds is drawn as the hero it is (the model says it to them alone), marked 暗.  What the click
       answers is the card's `pick_id` (hidden:N), the same id the request offers. */
    Page.prototype.darkCandidateNode = function (card) {
        var client = this.client;
        if (card.hero) {
            var held = this.candidateNode(card.hero, !!card.taken_word, card.hero.id === client.pickedHero);
            held.appendChild(el('span', 'sk-candidate-darkmark', '暗'));
            return held;
        }
        var node = el('button', 'sk-candidate sk-candidate-dark' + (card.taken_word ? ' is-dim' : ''));
        node.type = 'button';
        if (card.pick_id) {
            node.dataset.act = 'candidate';
            node.dataset.id = card.pick_id;
        } else {
            node.disabled = true;
            node.title = (card.taken_word || '') + '已取';
        }
        node.appendChild(el('span', 'sk-candidate-darkface'));
        if (card.taken_word) node.appendChild(el('span', 'sk-candidate-taken', '\u00d7'));
        return node;
    };

    /** One candidate of the draft, drawn as a seat's card is drawn: the portrait of its hero, its kingdom as a
     * badge over the portrait, its name, its vigour, and the names of its skills (what each does is the tool tip).
     * A candidate another seat's pick has taken is dim and marked ×; it is not clickable. */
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
        if (dim) node.appendChild(el('span', 'sk-candidate-taken', '\u00d7'));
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
        this.drawShow();                      // the key of the speed: the speed, and on a desk the level of the show
        nodes.speed.title = reading.top.tips.speed + (client.fx ? SHOW_HINT : '');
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
        drawn = this.region('mine', reading.me, nodes.mine, function (holder, me) {
            holder.appendChild(plateNode(me, client.art));
            if (me.bench && me.bench.length) holder.appendChild(benchNode(me.bench, client));
        }) || drawn;
        this.layoutTable();
        if (drawn && this.lit.length) relight(this);     // what a way has lit goes on lit on the plates built anew (``strike``)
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
        if (flights.length) this.show.flew();            // a card on its way to the stage, the pile or a slot is heard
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
        // the battle's show: what came with this model (a model drawn again shows nothing anew)
        this.show.draw();
        // the end of the game -- held back while the show of a victory plays (``Show.holding``), at once where none does
        var overlay = reading.overlay, wasHidden = nodes.overlay.hidden;
        nodes.overlay.hidden = !overlay || this.show.holding();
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
        this.drawFigures(overlay);                       // who dealt, saved and set off most: what the page saw of the game
        if (overlay) this.tipGone();                      // the game is over: its first game's word is not wanted any more
        // last: the line of the hint and the box of a seat's skills, where everything stands now that it has its size
        this.placeHint();
        this.showPeek();
        this.placeInfo();          // the box of a card stands by the card as it stands NOW (the hand and the plates were built again)
        this.showRoleMenu();
        this.showSettings();
        if (!nodes.showTip.hidden) this.placeShowTip();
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
        // where the chips of equipment stand before the cards are drawn again, by the id of the card each shows: the show
        // looks the box of one up that left a seat by another's doing, for its copy to fly from (``slotOf``; the chips are
        // built in the order of the slots, and ``slotIds`` says which card each was built from)
        var was = this.slotIds || {};
        this.leftSlots = {};
        Array.prototype.forEach.call(this.element.querySelectorAll('.sk-plate'), function (plate) {
            var at = 0;
            Array.prototype.forEach.call(plate.querySelectorAll('.sk-equip.is-filled'), function (chip) {
                var card = (was[plate.dataset.id] || [])[at];
                at += 1;
                if (card) page.leftSlots[card] = chip.getBoundingClientRect();
            });
        });
        this.slotIds = {};
        ((model.seats) || []).forEach(function (seat) {
            page.slotIds[seat.id] = (seat.slots || []).map(function (slot) { return slot.card ? slot.card.id : null; }).filter(Boolean);
        });
        return found;
    };

    /** The box the chip of the equipment card ``cardId`` had before the cards were drawn again with the model now (null
     * where it stood nowhere: it was not on the page, or it is still there). */
    Page.prototype.slotOf = function (cardId) {
        var box = this.leftSlots && this.leftSlots[cardId];
        return box && box.width ? box : null;
    };

    /** The card on the discard pile (the pile's own node), or null where the page shows none. */
    Page.prototype.pileCard = function () {
        var pile = this.nodes.piles && this.nodes.piles.children ? this.nodes.piles.children[1] : null;
        return pile && pile.querySelector ? pile.querySelector('.sk-card') : null;
    };

    /** A copy of the card ``card`` flies to the card on the discard pile and is let go as it lands (the battle's show,
     * the spec's 3.1): it leaves where the chip of its equipment stood (``from``), else where the stage shows it, else --
     * a card back -- from the card of the seat ``seat``; ``ms`` the flight, after ``delay``, easing out; it lands whole on
     * the pile's card.  Where that card stands is read again at every frame (the page may be made another size on the
     * way).  Nothing where the page asked that nothing animate. */
    Page.prototype.flyToPile = function (card, seat, from, ms, delay) {
        var page = this, shown = null, box, copy, own, start;
        if (!card || !this.moves() || !root.requestAnimationFrame) return false;
        // where the copy leaves
        if (!from) {
            Array.prototype.forEach.call(this.nodes.stageCards.children, function (node) {
                if (node.skCard && node.skCard.id === card.id && node.offsetWidth) shown = node;
            });
            from = shown ? shown.getBoundingClientRect() : null;
        }
        box = !from ? this.plateOf(seat) : null;
        box = box && box.offsetWidth ? box.getBoundingClientRect() : null;
        if (!from && !box) return false;
        copy = document.createElement('div');
        copy.className = 'sk-flight';
        page.element.appendChild(copy);
        copy.appendChild(cardNode(card, shown ? shown.skSize : 'mini', null, page.client.art));
        own = copy.firstChild.getBoundingClientRect();
        if (!own.width) return copy.remove();
        copy.style.width = own.width.toFixed(1) + 'px';
        copy.style.height = own.height.toFixed(1) + 'px';
        start = {x: (from || box).left + (from || box).width / 2, y: (from || box).top + (from || box).height / 2};
        copy.style.transform = 'translate(' + (start.x - own.width / 2).toFixed(1) + 'px, ' + (start.y - own.height / 2).toFixed(1) + 'px)';
        var begun = null;
        var frame = function (time) {
            var pile = page.pileCard(), to, u, k, x, y, grow;
            if (begun === null) begun = time + delay;
            to = pile && pile.offsetWidth ? pile.getBoundingClientRect() : null;
            if (!to || !to.width) return copy.remove();         // no card on the pile now (the table is gone): it goes quietly
            u = (time - begun) / ms;
            if (u >= 1) return copy.remove();                   // landed: the show breaks it where it lies
            k = u > 0 ? 1 - (1 - u) * (1 - u) : 0;
            grow = 1 + (to.width / own.width - 1) * k;
            x = start.x + (to.left + to.width / 2 - start.x) * k - own.width * grow / 2;
            y = start.y + (to.top + to.height / 2 - start.y) * k - own.height * grow / 2;
            copy.style.transform = 'translate(' + x.toFixed(1) + 'px, ' + y.toFixed(1) + 'px) scale(' + grow.toFixed(3) + ')';
            root.requestAnimationFrame(frame);
        };
        root.requestAnimationFrame(frame);
        return true;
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
        if (this.show) this.show.dispose();
        if (this.showHearing) document.removeEventListener('pointerdown', this.showHearing, true);
        if (this.showHearing) document.removeEventListener('keydown', this.showHearing, true);
        if (this.tipHearing) document.removeEventListener('pointerdown', this.tipHearing, true);
        if (this.tipHearing) document.removeEventListener('keydown', this.tipHearing, true);
        if (this.watching) this.watching.disconnect();
        fullscreen.forget(this.element);
        if (this.listening) document.removeEventListener('click', this.listening, true);
        this.pressEnd();
        this.infoCancelPress();
        this.infoShut();
        if (this.drag) this.dragEnd(true);
        if (this.swallow) document.removeEventListener('click', this.swallow, true);
        this.element.replaceChildren();
        this.element.classList.remove('sk', 'is-playing', 'has-table', 'has-frames', 'has-font', 'has-fx');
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
