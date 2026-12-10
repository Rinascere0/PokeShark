"""The desktop page, drawn offscreen: what it shows, what a click does, and that a game plays out to its end and is
kept.  Every game comes from a fixed seed, so that every stop is the same each time.  Skipped without PyQt5.

The page is given a dictionary for its settings and a pace without pauses, so that a whole game takes seconds;
what the computer does for the player under 托管 is made just as quick for the test.  One test gives the page
the ``QSettings`` it makes for itself, in a file of the test.
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt5.QtCore import QEvent, QObject, QPoint, QRect, QSettings, QSize
    from PyQt5.QtGui import QPainter, QPixmap
    from PyQt5.QtWidgets import QApplication, QLabel, QPushButton, QScrollArea, QWidget
except ImportError:                                       # pragma: no cover
    raise unittest.SkipTest("PyQt5 is not installed")

from pokeshark import pacing, presenter, records
from pokeshark.table import PLAY, PROMPT, PRESENT, SPECTATE, Table, TableSetup, fingerprint
from pokeshark.ui import action_bar as bar_ui
from pokeshark.ui import card as card_ui
from pokeshark.ui import hand as hand_ui
from pokeshark.ui import page as page_module
from pokeshark.ui import seat as seat_ui
from pokeshark.ui import skills as skills_ui
from pokeshark.ui import table_view as view_ui
from pokeshark.ui.page import MARGIN, MINIMUM_SIZE, SharkPage

from tests import sample_views

ROOT = Path(__file__).resolve().parent.parent
BASE_SEED = 20261207
FIVE = dict(mode="five_player_identity", difficulty="medium", hero="ganning", identity="rebel", seed=BASE_SEED)
DUEL = dict(mode="duel", difficulty="medium", hero="sunquan", identity="", seed=BASE_SEED + 3)
WATCHED = dict(mode="five_player_identity", difficulty="medium", hero="", identity="", seed=BASE_SEED + 2)
PLAYING = "出牌阶段：点一张手牌或一个技能；要指定角色的话再点那个角色；最后点「使用」。"
ZHENG = "skill:zhiheng:choose"
"""The action 制衡 is: the button of the skill is clicked, and this is played at once."""
FLASH = "flash:card:diamonds_2_standard_2"
APP = None


def setUpModule():
    global APP
    APP = QApplication.instance() or QApplication([])


def turn(until, limit: float = 60.0) -> None:
    """Turn the event loop until ``until()`` holds (the page's timer answers by itself); fail after ``limit`` seconds."""
    start = time.monotonic()
    while not until():
        APP.processEvents()
        if time.monotonic() - start > limit:
            raise AssertionError(f"the page did not get there in {limit} seconds")
    APP.processEvents()


def settle() -> None:
    """Turn the event loop until the page has laid out what was just drawn (a wrapped label and the line under the
    hand take a few turns)."""
    for _ in range(12):
        APP.processEvents()


def words(page: SharkPage) -> list[str]:
    return [label.text() for label in (page.top_bar.lbl_mode, page.top_bar.lbl_turn, page.top_bar.lbl_me)]


def buttons(page: SharkPage) -> list[QPushButton]:
    """The buttons shown on the action bar."""
    return [button for button in page.action_bar.findChildren(QPushButton) if button.isVisible()]


def plates(page: SharkPage) -> list[tuple]:
    return [(plate.seat()["id"], plate.seat()["order"], plate.seat()["hero"]["name"], plate.x(), plate.y())
            for plate in page.table_view.plates()]


def last_step(page: SharkPage) -> dict:
    return page.table().record["steps"][-1]


def keys(page: SharkPage) -> list[tuple[str, bool]]:
    """The keys at the right of the action bar (结束回合, 取消 and the key that confirms), with whether each does
    anything now."""
    bar = page.action_bar
    return [(button.text(), button.isEnabled()) for button in (bar.btn_end, bar.btn_cancel, bar.btn_use, bar.btn_skip)
            if button.isVisible()]


def painted(widget, module) -> list[str]:
    """The words the painter of ``widget`` writes, in their order.  A seat, the stage and the piles paint their words
    (there is no label there to read), so the painter is asked: its ``drawText`` is replaced, for one painting, by one
    that writes them down first."""
    said = []

    class Recorder(QPainter):
        def drawText(self, *args):
            if isinstance(args[-1], str):
                said.append(args[-1])
            return super().drawText(*args)

    picture = QPixmap(widget.size())
    picture.fill()
    with mock.patch.object(module, "QPainter", Recorder):
        widget.render(picture)
    return said


def inside(bar, button) -> bool:
    """Whether ``button`` (on the action bar, or in the box of buttons on it) lies whole within the bar."""
    return bar.rect().contains(QRect(button.mapTo(bar, QPoint(0, 0)), button.size()))


def nothing_chosen(number) -> dict:
    """``page.choice`` as it is with nothing chosen, for the request ``number`` (None when none is waited with)."""
    return dict(asked=number, cards=[], skill=None, by_skill=False, targets=[], chosen=[], default=None)


def needed(label) -> int:
    """What Qt says the words of ``label`` take at the width it has, asked of a label that was never painted: Qt's
    measure of a wrapped label goes short only of a label that was painted, inside a panel that a layout centres."""
    measure = QLabel(label.text())
    measure.setWordWrap(True)
    measure.setFont(label.font())
    height = measure.heightForWidth(label.width())
    measure.deleteLater()
    return height


def room(page: SharkPage) -> QRect:
    """The part of the page inside its margin."""
    return page.rect().adjusted(MARGIN, MARGIN, -MARGIN, -MARGIN)


_ORDER: list[dict] = []


def order_model() -> dict:
    """观星排序 in a duel -- answers with pictures, one of them with words beside it -- from a game of a fixed seed:
    with the font of the tests its picture buttons take two rows of the line under the hand at the least size of the
    page.  Made once for a process; the model is given out as it is."""
    if not _ORDER:
        table = Table(TableSetup(mode="duel", difficulty="medium", hero="zhugeliang", seed=BASE_SEED + 3), presentation=True,
                      pace=lambda kind: 1)
        theme, transition, after, found = presenter.Theme.load(), table.start(), 0, None
        while found is None:
            model = presenter.game_view(table, theme, after=after)
            after = model["seq"]
            if transition.request.prompt == "guanxing_order":
                found = model
            else:
                transition = table.step(transition.request.id, {"type": "choice", "ids": ["yes"]} if transition.request.prompt == "guanxing"
                                        else table.computer_answer(transition.request))
        _ORDER.append(found)
    return _ORDER[0]


class PageCase(unittest.TestCase):
    """A page on a temporary data directory, with a dictionary for its settings and no pauses."""

    embedded = False

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="shark_ui_")
        self.data = Path(self.tmp) / "data"
        self.settings = {}
        self.page = self.new_page()
        self.show(self.page)
        self.ended = []
        self.page.game_ended.connect(self.ended.append)

    def new_page(self, settings=None, **kwargs) -> SharkPage:
        return SharkPage(settings=self.settings if settings is None else settings, data_dir=self.data,
                         embedded=self.embedded, pace=lambda kind: 1, **kwargs)

    @staticmethod
    def show(page: SharkPage, size=(1240, 820)) -> None:
        page.resize(*size)
        page.show()
        APP.processEvents()

    def tearDown(self):
        for page in self.pages():
            page.shutdown()
            page.close()
            page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def pages(self) -> list[SharkPage]:
        return [self.page]

    def start(self, **chosen) -> None:
        """Choose in the widgets of the set-up panel and click 开始对局."""
        setup = dict(FIVE, **chosen)
        panel = self.page.setup_panel
        panel.select({key: setup[key] for key in ("mode", "difficulty", "hero", "identity")})
        panel.seed.setText(str(setup["seed"]) if setup["seed"] is not None else "")
        panel.btn_start.click()

    def request(self) -> dict | None:
        model = self.page.model()
        return model["request"] if model else None

    def kind(self) -> str | None:
        asked = self.request()
        return asked["kind"] if asked else None


# ---- the set-up -----------------------------------------------------------------------------------------------


class SetUpTests(PageCase):

    def test_the_page_opens_on_the_set_up_and_is_never_smaller_than_its_least_size(self):
        page = self.page
        self.assertTrue(page.showing_setup())
        self.assertFalse(page.in_game())
        self.assertIsNone(page.model())
        self.assertIsNone(page.table())
        self.assertEqual((MINIMUM_SIZE, page.minimumSize()), ((900, 560), QSize(900, 560)))
        page.resize(900, 560)
        APP.processEvents()
        self.assertEqual(page.size(), QSize(900, 560))
        page.resize(700, 500)                           # under its least size the host scrolls
        APP.processEvents()
        self.assertEqual(page.size(), QSize(900, 560))
        need = page.minimumSizeHint()                   # the set-up fits in the least size
        self.assertLessEqual(need.width(), page.width())
        self.assertLessEqual(need.height(), page.height())

    def test_the_set_up_offers_the_modes_the_difficulties_the_heroes_and_the_roles(self):
        panel = self.page.setup_panel
        toggles = [(button.text(), button.property("id"), button.isChecked())
                   for button in panel.findChildren(QPushButton) if button.isCheckable()]
        self.assertEqual(toggles, [("斗将：1v1", "duel", True), ("力敌双雄：1v2", "two_heroes", False),
                                   ("尔虞我诈：五人身份局", "five_player_identity", False), ("简单", "simple", True),
                                   ("中等", "medium", False), ("困难", "hard", False)])
        self.assertEqual(panel.chosen(), {"mode": "duel", "difficulty": "simple", "hero": "", "identity": ""})
        self.assertEqual(panel.setup(), {"mode": "duel", "difficulty": "simple", "hero": "", "identity": "", "seed": None})
        self.assertEqual([(panel.roles.itemText(index), panel.roles.itemData(index)) for index in range(panel.roles.count())],
                         [("随机身份", ""), ("主公", "lord"), ("忠臣", "loyalist"), ("反贼", "rebel"), ("内奸", "turncoat")])
        self.assertEqual(panel.heroes.count(), 26)
        self.assertEqual((panel.heroes.itemText(0), panel.heroes.itemData(0)), ("随机武将", ""))
        self.assertEqual((panel.heroes.itemText(1), panel.heroes.itemData(1)), ("魏\u3000曹操（4）", "caocao"))
        self.assertEqual(panel.lbl_hero.text(), "每局从 25 个武将里抽一个。")
        for mode, note, roles in (("斗将：1v1", "和一位电脑武将单挑，先打死对方的一方获胜。", False),
                                  ("力敌双雄：1v2", "你一个人对两位电脑武将，体力多一点；先打死两位获胜。", False),
                                  ("尔虞我诈：五人身份局", "五个人，身份只有主公是明的：主公和忠臣要杀光反贼和内奸，反贼要杀主公，内奸要留到最后。", True)):
            [button for button in panel.findChildren(QPushButton) if button.text() == mode][0].setChecked(True)
            self.assertEqual((panel.lbl_note.text(), panel.roles.isEnabled()), (note, roles))
        panel.heroes.setCurrentIndex(1)
        self.assertTrue(panel.lbl_hero.text().startswith("<div>魏\u3000曹操\u30004 点体力<br/><b>【奸雄】</b>每次受到由牌造成的伤害"))
        self.assertIn("<b>【护驾】</b>主公技，", panel.lbl_hero.text())
        self.assertEqual((panel.btn_start.text(), panel.btn_start.isVisible(), panel.btn_leave.isVisible()),
                         ("开始对局", True, False))

    def test_what_was_chosen_before_is_chosen_again_and_the_seed_is_a_number_or_nothing(self):
        page = self.new_page(settings={"mode": "five_player_identity", "difficulty": "hard", "hero": "guanyu",
                                       "identity": "lord"})
        self.show(page)
        self.assertEqual(page.setup_panel.chosen(), {"mode": "five_player_identity", "difficulty": "hard",
                                                     "hero": "guanyu", "identity": "lord"})
        panel = self.page.setup_panel
        panel.select(DUEL)
        self.assertEqual(panel.chosen(), {"mode": "duel", "difficulty": "medium", "hero": "sunquan", "identity": ""})
        panel.seed.setText("20261210")
        self.assertEqual(panel.setup()["seed"], 20261210)
        panel.seed.setText("12x")
        self.assertIsNone(panel.setup()["seed"])
        panel.seed.setText("")
        self.assertIsNone(panel.setup()["seed"])

    def test_what_the_page_shows_keeps_the_margin_from_the_edge_of_the_page(self):
        page = self.page
        for size in ((1136, 716), (1062, 584), (900, 560)):      # the main area of the lobby at 1440 × 900 and at
            page.resize(*size)
            APP.processEvents()
            self.assertEqual(page.setup_panel.geometry(), room(page), size)     # a stack gives a page its whole
            page.present(dict(sample_views.stored()["opening"]))                # rectangle: the margin is not its own
            APP.processEvents()
            self.assertEqual(page.game.geometry(), room(page), size)
            page._show_setup()
            APP.processEvents()

    def test_words_that_wrap_get_the_height_they_need(self):
        """A label whose words wrap is given the height the words take at the width it has, so that nothing runs
        over what stands under it.  Qt's own way with such a label comes out short here (``ui/label.py``)."""
        page, panel = self.page, self.page.setup_panel

        def under(label):
            """Where what the panel's layout puts under ``label`` begins (the same coordinates as the label);
            None when the label is not laid out by the layout of its parent."""
            layout = label.parentWidget().layout()
            index = layout.indexOf(label)
            return layout.itemAt(index + 1).geometry().top() if 0 <= index < layout.count() - 1 else None

        def settle() -> None:
            """Let Qt lay the page out: it takes a few turns of the loop to share a panel's new height out."""
            for _ in range(12):
                APP.processEvents()

        def fits(label, what) -> None:
            settle()
            self.assertGreaterEqual(label.height(), needed(label), what)
            if under(label) is not None:
                self.assertGreaterEqual(under(label), label.y() + label.height(), what)

        panel.heroes.setCurrentIndex(1)                       # 曹操: two skills, one of them long
        fits(panel.lbl_hero, "the words of a hero")
        for index in range(panel.heroes.count()):             # every hero the set-up offers
            panel.heroes.setCurrentIndex(index)
            fits(panel.lbl_hero, panel.heroes.itemText(index))
        for mode in ("duel", "two_heroes", "five_player_identity"):
            [button for button in panel.findChildren(QPushButton) if button.property("id") == mode][0].setChecked(True)
            fits(panel.lbl_note, f"the note of {mode}")
        page._start(dict(mode="nowhere", difficulty="medium", hero="", identity="", seed=None))
        fits(panel.lbl_warn, "the warning")
        bar = page.action_bar
        for name in ("prompt", "discard", "spectate", "result"):   # the line under the hand
            page.present(dict(sample_views.stored()[name]))
            APP.processEvents()
            fits(bar.lbl_context, f"the context of {name}")
        bar.note("这一步不行：" + "这一步为什么不行要说得很长很长，" * 4)
        settle()
        self.assertGreaterEqual(bar.lbl_note.height(), needed(bar.lbl_note), "a long note under the buttons")
        for widget in (bar.lbl_context, bar.lbl_note, bar.flow_box):  # inside the line, one under the other
            self.assertTrue(bar.rect().contains(widget.geometry()), widget.objectName())
        self.assertGreaterEqual(bar.lbl_note.y(), max(bar.lbl_context.geometry().bottom(), bar.flow_box.geometry().bottom()))
        self.assertFalse(bar.flow_box.isVisible())                  # nothing to choose with besides the keys
        hand_bottom = page.hand.mapTo(page, page.hand.rect().bottomLeft()).y()
        bar_top = bar.mapTo(page, bar.rect().topLeft()).y()
        self.assertLess(hand_bottom, bar_top)                    # the line grew upward: the hand is still above it
        self.assertLess(page.hand.mapTo(page, page.hand.rect().bottomLeft()).y(),
                        page.action_bar.mapTo(page, page.action_bar.rect().topLeft()).y())

    def pages(self) -> list[SharkPage]:
        pages = [self.page] + [page for page in APP.topLevelWidgets() if isinstance(page, SharkPage) and page is not self.page]
        return pages


class InTheLobbyTests(PageCase):

    embedded = True

    def test_the_page_leaves_its_title_to_the_host_and_offers_the_way_back(self):
        page, panel = self.page, self.page.setup_panel
        self.assertFalse(page.top_bar.lbl_title.isVisible())
        self.assertTrue(panel.btn_leave.isVisible())
        self.assertEqual(panel.btn_leave.text(), "返回大厅")
        self.assertTrue(panel.isVisible())
        self.assertFalse(page.game.isVisible())
        left = []
        page.leave.connect(lambda: left.append(1))
        panel.btn_leave.click()
        self.assertEqual(left, [1])
        self.assertTrue(page.showing_setup())

    def test_a_game_that_ends_in_the_lobby_is_kept_as_one_played_there(self):
        with mock.patch.object(pacing, "AUTO_MS", 1), mock.patch.object(pacing, "SPECTATE_MS", 1):
            self.start(**DUEL)
            self.page.top_bar.btn_auto.click()
            turn(lambda: self.page.model()["result"] is not None, limit=120)
        line = json.loads(records.record_file(self.data).read_text(encoding="utf-8"))
        self.assertEqual((line["where"], line["setup"]["mode"]), ("lobby", "duel"))


# ---- a game on the page ----------------------------------------------------------------------------------------


class GameTests(PageCase):

    def start_five(self) -> None:
        self.start()

    def test_a_game_is_started_with_what_was_chosen_and_stops_at_its_first_pause(self):
        page = self.page
        self.start_five()
        self.assertTrue(page.in_game())
        self.assertFalse(page.showing_setup())
        self.assertEqual(page.table().setup, TableSetup(mode="five_player_identity", difficulty="medium", hero="ganning",
                                                        identity="rebel", seed=BASE_SEED))
        self.assertEqual(self.settings, {"mode": "five_player_identity", "difficulty": "medium", "hero": "ganning",
                                         "identity": "rebel"})
        self.assertEqual((self.kind(), self.request()["id"]), (PRESENT, 1))
        self.assertEqual((page.model()["stage"]["kind"], page.model()["stage"]["text"]), ("play", "孙权使用【杀】"))
        self.assertEqual(words(page), ["尔虞我诈：五人身份局　中等", "第 1 回合　出牌阶段　·　孙权", "你：甘宁（吴）　反贼"])
        view = page.table_view
        packed = (view.height() - 2 * seat_ui.HEIGHT - 8) // 2    # two seats over each other, in the middle of the table's height
        self.assertEqual((view.geometry(), packed), (QRect(0, 50, 984, 554), 149))
        self.assertEqual(plates(page), [("AI4", 1, "张飞", 0, packed + seat_ui.HEIGHT + 8), ("AI3", 2, "大乔", 0, packed),
                                         ("AI1", 3, "孙权", view.width() - seat_ui.WIDTH, packed),
                                         ("AI2", 4, "周瑜", view.width() - seat_ui.WIDTH, packed + seat_ui.HEIGHT + 8)])
        mine = page.my_plate
        self.assertEqual((mine.seat()["id"], mine.seat()["hero"]["name"], (mine.width(), mine.height())),
                         ("P1", "甘宁", (seat_ui.WIDTH, seat_ui.HEIGHT)))
        self.assertEqual(page.log.text().splitlines(), ["[0] 正式对局已建立，使用108张标准牌组。", "[1] 孙权的回合开始。",
                                                        "[1] 孙权使用【杀】。"])
        bar = page.action_bar
        self.assertEqual((bar.context(), bar.options()), ("孙权　出牌阶段：孙权使用【杀】", []))
        self.assertEqual([button.isVisible() for button in (bar.btn_end, bar.btn_use, bar.btn_cancel)], [False] * 3)
        self.assertEqual((page.top_bar.btn_resign.isEnabled(), page.top_bar.btn_auto.isEnabled()), (True, True))
        self.assertEqual([card["name"] for card in page.model()["hand"]], ["乐不思蜀", "杀", "闪", "杀"])
        self.assertFalse(any(page.hand.face(card["id"]).clickable() for card in page.model()["hand"]))
        self.assertGreater(page.waiting(), 0)             # the pause is being held
        self.assertEqual(painted(mine, seat_ui), ["吴", "反贼", "甘宁", "武器", "防具", "+1 马", "-1 马", "4"])
        self.assertEqual(painted(view.plate("AI1"), seat_ui),
                         ["吴", "主公", "孙权", "5", "/5", "武器", "防具", "+1 马", "-1 马", "5", "距离 2"])   # the lord is known; five points: x/y

    def test_the_pauses_pass_by_themselves_up_to_the_first_prompt(self):
        page = self.page
        bar = page.action_bar
        self.start_five()
        turn(lambda: presenter.waits_for_person(page.model()))
        asked = self.request()
        self.assertEqual((asked["kind"], asked["prompt"], asked["id"]), (PROMPT, "flash", 14))
        self.assertEqual(bar.context(), "闪响应　甘宁需要为【杀】打出第1张【闪】。")
        self.assertEqual((bar.options(), keys(page), bar.btn_cancel.toolTip(), bar.btn_use.toolTip()),
                         ([], [("取消", True), ("使用", False)], "放弃响应", ""))   # 取消 is the way to decline, 使用 waits
        self.assertEqual([button.isVisible() for button in (bar.btn_end, bar.btn_skip)], [False, False])
        self.assertEqual([(card["name"], card["option"], page.hand.face(card["id"]).clickable(), page.hand.face(card["id"])._offered)
                          for card in page.model()["hand"]],
                         [("乐不思蜀", None, False, False), ("杀", None, False, False), ("闪", FLASH, True, True), ("杀", None, False, False)])
        self.assertEqual(page.log.count(), 14)
        self.assertEqual(page.top_bar.lbl_turn.text(), "第 1 回合　出牌阶段　·　孙权")

    def test_a_prompt_of_one_answer_waits_for_使用_once_the_card_is_clicked(self):
        page = self.page
        bar = page.action_bar
        self.start_five()
        turn(lambda: presenter.waits_for_person(page.model()))
        APP.processEvents()
        label = next(option["label"] for option in self.request()["options"] if option["id"] == FLASH)
        face = page.hand.face("card:diamonds_2_standard_2")
        other = page.hand.face(next(card["id"] for card in page.model()["hand"] if card["id"] != "card:diamonds_2_standard_2"))
        face.clicked.emit("card:diamonds_2_standard_2")
        self.assertEqual(self.request()["id"], 14)           # clicked is not answered: 使用 answers
        self.assertEqual((face.y(), face._chosen, other.y(), other._chosen, page.choice.data()),
                         (0, True, 12, False, dict(nothing_chosen(14), chosen=[FLASH])))
        self.assertEqual((keys(page), bar.btn_use.toolTip()), ([("取消", True), ("使用", True)], label))
        bar.btn_use.click()
        self.assertEqual((self.request()["id"], last_step(page), page.log.count()),
                         (15, {"kind": "prompt", "answer": {"type": "choice", "ids": [FLASH]}}, 15))
        self.assertEqual((page.choice.cards, page.choice.chosen, page.hand.chosen()), ([], [], []))

    def test_取消_puts_the_choice_back_first_and_then_declines_a_prompt(self):
        page = self.page
        bar = page.action_bar
        self.start_five()
        turn(lambda: presenter.waits_for_person(page.model()))
        APP.processEvents()
        page.hand.face("card:diamonds_2_standard_2").clicked.emit("card:diamonds_2_standard_2")
        bar.btn_cancel.click()
        self.assertEqual((self.request()["id"], page.choice.chosen, bar.btn_use.isEnabled()), (14, [], False))
        bar.btn_cancel.click()
        self.assertEqual((self.request()["id"], last_step(page)), (15, {"kind": "prompt", "answer": {"type": "choice", "ids": ["pass"]}}))

    def test_shutting_the_page_down_stops_what_answered_by_itself(self):
        page = self.page
        self.start_five()
        self.assertEqual(self.request()["id"], 1)
        page.shutdown()
        for _ in range(300):
            APP.processEvents()
        self.assertEqual((self.request()["id"], page.waiting()), (1, 0))

    def test_a_start_that_cannot_be_is_said_and_a_slot_that_raises_does_not_take_the_process_down(self):
        page, panel = self.page, self.page.setup_panel
        page._start(dict(mode="nowhere", difficulty="medium", hero="", identity="", seed=None))
        self.assertEqual((panel.lbl_warn.text(), panel.lbl_warn.isVisible(), page.showing_setup()),
                         ("这样开不了一局：unknown mode: nowhere", True, True))
        self.start(**DUEL)
        theme, page._theme = page._theme, None             # what is drawn from is gone: the slot raises
        with self.assertLogs("pokeshark.ui", level="ERROR"):
            page._take(None)
        page._theme = theme
        self.assertEqual((page.action_bar.lbl_note.text(), page.action_bar.lbl_note.isVisible(), self.request()["id"]),
                         ("这一步没有走通；详情在日志里。", True, 1))


class PlayTests(PageCase):

    def setUp(self):
        super().setUp()
        self.start(**DUEL)

    def test_the_play_phase_offers_the_hand_and_what_the_hero_can_do_and_ends_the_turn(self):
        page, bar = self.page, self.page.action_bar
        self.assertEqual((self.kind(), self.request()["id"], page.model()["turn"]), (PLAY, 1, 1))
        self.assertEqual((bar.context(), bar.options()), (PLAYING, []))
        self.assertEqual(page.skills.entries(), [("zhiheng", "button", True, False), ("jiuyuan", "tag", False, False)])
        skill = page.skills.button("zhiheng")
        self.assertEqual((skill.text(), skill.objectName(), skill.isChecked(), skill.isEnabled()), ("制衡", "Skill", False, True))
        self.assertEqual(skill.toolTip(), "【制衡】每个出牌阶段限一次，可弃任意张手牌和／或装备，再摸等量牌；至少须弃一张。\n制衡：选择要弃置的牌")
        self.assertIsNone(page.skills.button("jiuyuan"))                  # 救援 is locked: a tag, there is no button
        self.assertEqual([(card["name"], card["suit"], card["rank"], card["usable"], card["n_actions"], card["option"])
                          for card in page.model()["hand"]],
                         [("决斗", "spades", "A", True, 1, None), ("雌雄双股剑", "spades", "2", True, 1, None),
                          ("爪黄飞电", "hearts", "K", True, 1, None), ("决斗", "clubs", "A", True, 1, None),
                          ("杀", "diamonds", "6", True, 1, None)])
        self.assertTrue(all((page.hand.face(card["id"]).clickable(), not page.hand.face(card["id"])._dim) for card in page.model()["hand"]))
        settle()
        self.assertEqual(keys(page), [("结束回合", True), ("取消", False), ("使用", False)])   # the two keys are always there
        self.assertTrue(bar.flow_box.isHidden())                            # nothing to choose beside the sentence
        self.assertEqual((page.skills.geometry(), page.my_plate.geometry(), page.hand.geometry()),
                         (QRect(126, 609, 104, 124), QRect(0, 609, 116, 124), QRect(240, 609, 744, 128)))   # the region between my plate and the hand
        self.assertEqual(bar.height(), 51)
        self.assertEqual((bar.btn_use.toolTip(), bar.btn_cancel.toolTip(), bar.btn_skip.isVisible()), ("", "", False))
        self.assertEqual(page.top_bar.lbl_me.text(), "你：孙权（吴）")     # a mode without roles: no word for my side
        self.assertIsNone(page.my_plate.seat()["role_name"])
        self.assertEqual([(plate.seat()["id"], plate.seat()["hero"]["name"], plate.seat()["role_name"], plate.targetable())
                          for plate in page.table_view.plates()], [("AI1", "黄盖", None, False)])
        old = self.request()["id"]
        bar.btn_end.click()
        asked = self.request()                         # five cards in hand and a limit of four: one is to be discarded
        self.assertEqual((asked["kind"], asked["id"], asked["prompt"], asked["min"], asked["max"]), (PROMPT, old + 1, "discard", 1, 1))
        self.assertEqual(last_step(page), {"kind": "play", "answer": {"type": "end"}})
        self.assertEqual((bar.context(), bar.options(), bar.btn_use.text(), keys(page)),
                         ("弃牌阶段　手牌上限4张；当前5张，还需弃置1张。", [], "弃置", [("取消", False), ("弃置", False)]))
        self.assertTrue(all(page.hand.face(card["id"]).clickable() and page.hand.face(card["id"])._offered
                            for card in page.model()["hand"]))

    def test_a_card_is_clicked_then_its_seat_then_使用_plays_it(self):
        page, bar = self.page, self.page.action_bar
        card = page.model()["hand"][0]                 # 决斗: it is for the other seat
        face, other = page.hand.face(card["id"]), page.table_view.plate("AI1")
        rest = page.model()["hand"][1:]
        self.assertEqual((face.y(), face._chosen, face.clickable(), other.targetable()), (12, False, True, False))
        face.clicked.emit(card["id"])
        self.assertEqual((face.y(), face._chosen, sorted({page.hand.face(item["id"]).y() for item in rest}),
                          [page.hand.face(item["id"])._chosen for item in rest]), (0, True, [12], [False] * 4))
        self.assertEqual((page.choice.data(), bar.context(), bar.options(), keys(page)),
                         (dict(nothing_chosen(1), cards=[card["id"]]), "已选【决斗】：点要指定的角色", [],
                          [("结束回合", True), ("取消", True), ("使用", False)]))
        self.assertEqual((other.targetable(), other.targeted(), page.my_plate.targetable()), (True, False, False))
        other.clicked.emit("AI1")
        self.assertEqual((page.choice.targets, other.targetable(), other.targeted()), (["AI1"], True, True))
        self.assertEqual((bar.context(), bar.btn_use.isEnabled(), bar.btn_use.toolTip()), ("已选【决斗】→ 黄盖", True, "使用【决斗】　→ 黄盖"))
        other.clicked.emit("AI1")                      # clicked again: it is let go, and 使用 waits again
        self.assertEqual((page.choice.targets, other.targeted(), bar.btn_use.isEnabled()), ([], False, False))
        other.clicked.emit("AI1")
        bar.btn_use.click()
        self.assertEqual((self.kind(), self.request()["id"]), (PRESENT, 2))
        self.assertEqual(page.table().record["steps"], [{"kind": "play", "answer": {"type": "action", "id": "play:duel:card:spades_A_standard_2:AI1"}}])
        self.assertEqual((page.choice.data(), other.targetable(), page.hand.face(page.model()["hand"][0]["id"]).y() if page.model()["hand"] else None),
                         (nothing_chosen(None), False, 12 if page.model()["hand"] else None))

    def test_choosing_the_card_again_or_取消_takes_the_choice_back(self):
        page, bar = self.page, self.page.action_bar
        card = page.model()["hand"][1]                 # 雌雄双股剑: it needs no seat
        page.hand.face(card["id"]).clicked.emit(card["id"])
        self.assertEqual((bar.options(), bar.btn_cancel.isEnabled(), bar.context(), bar.btn_use.isEnabled(), bar.btn_use.toolTip()),
                         ([], True, "已选【雌雄双股剑】：点「使用」", True, "装备【雌雄双股剑】"))
        self.assertEqual([plate.targetable() for plate in page.table_view.plates()], [False])
        lines = page.log.count()                       # the model is drawn again; its lines are in the log already
        self.assertGreater(lines, 0)
        bar.btn_cancel.click()
        self.assertEqual((bar.options(), keys(page), bar.context(), page.choice.data(), page.log.count()),
                         ([], [("结束回合", True), ("取消", False), ("使用", False)], PLAYING, nothing_chosen(1), lines))
        page.hand.face(card["id"]).clicked.emit(card["id"])
        page.hand.face(card["id"]).clicked.emit(card["id"])
        self.assertEqual((page.choice.cards, page.hand.face(card["id"]).y(), bar.btn_use.isEnabled()), ([], 12, False))

    def test_制衡_is_played_at_once_and_its_prompt_keeps_the_cards_down_until_弃置(self):
        page, bar = self.page, self.page.action_bar
        page.skills.button("zhiheng").click()
        APP.processEvents()
        asked = self.request()
        self.assertEqual((asked["kind"], asked["prompt"], asked["min"], asked["max"], asked["id"]), (PROMPT, "zhiheng_cards", 1, 5, 2))
        self.assertEqual(page.skills.entries(), [("zhiheng", "button", False, True), ("jiuyuan", "tag", False, False)])   # its own prompt: lit, nothing to click
        self.assertEqual(last_step(page), {"kind": "play", "answer": {"type": "action", "id": ZHENG}})
        self.assertEqual((bar.context(), bar.options(), bar.btn_use.text(), keys(page)),
                         ("制衡　选择一张或多张手牌与／或装备弃置。（可以多选：选好以后点「弃置」）", [], "弃置",
                          [("取消", False), ("弃置", False)]))
        hearts_k, spades_a, spades_2 = "card:hearts_K_standard_1", "card:spades_A_standard_2", "card:spades_2_standard_2"
        labels = {option["card"]["id"]: option["id"] for option in asked["options"]}
        page.hand.face(hearts_k).clicked.emit(hearts_k)
        self.assertEqual((page.choice.chosen, page.hand.chosen(), keys(page)), ([labels[hearts_k]], [hearts_k], [("取消", True), ("弃置", True)]))
        page.hand.face(spades_a).clicked.emit(spades_a)
        self.assertEqual(page.choice.chosen, [labels[hearts_k], labels[spades_a]])
        page.hand.face(hearts_k).clicked.emit(hearts_k)
        self.assertEqual(page.choice.chosen, [labels[spades_a]])
        page.hand.face(spades_2).clicked.emit(spades_2)
        self.assertEqual((page.choice.chosen, page.hand.chosen()), ([labels[spades_a], labels[spades_2]], [spades_a, spades_2]))
        bar.btn_cancel.click()
        self.assertEqual((page.choice.chosen, page.hand.chosen(), bar.btn_use.isEnabled(), self.request()["id"]), ([], [], False, 2))
        bar.btn_use.click()
        self.assertEqual(self.request()["id"], 2)           # nothing down: nothing is answered
        page.hand.face(hearts_k).clicked.emit(hearts_k)
        page.hand.face(spades_2).clicked.emit(spades_2)
        self.assertEqual((sorted(page.hand.chosen()), bar.btn_use.toolTip()), ([hearts_k, spades_2],
                         "；".join(option["label"] for option in asked["options"] if option["id"] in (labels[hearts_k], labels[spades_2]))))
        bar.btn_use.click()
        self.assertEqual((self.kind(), self.request()["id"]), (PLAY, 3))
        self.assertEqual(last_step(page), {"kind": "prompt", "answer": {"type": "choice", "ids": [labels[hearts_k], labels[spades_2]]}})
        self.assertEqual([(card["name"], card["usable"]) for card in page.model()["hand"]],
                         [("决斗", True), ("闪", False), ("决斗", True), ("仁王盾", True), ("杀", True)])
        self.assertEqual(page.hand.chosen(), [])


# ---- the region of skills ------------------------------------------------------------------------------------------


GANNING = dict(mode="duel", difficulty="medium", hero="ganning", identity="", seed=BASE_SEED + 3)


class SkillsTests(PageCase):
    """The region of my skills on the page: a tag for a locked skill, a button for any other; what a click on the
    button comes to."""

    def test_a_skill_that_takes_a_card_is_chosen_by_its_button_then_a_card_then_a_seat(self):
        page, bar = self.page, self.page.action_bar
        self.start(**GANNING)
        self.assertEqual((page.skills.entries(), page.skills.button("qixi").text(), page.skills.button("qixi").toolTip()[:4]),
                         ([("qixi", "button", True, False)], "奇袭", "【奇袭】"))
        self.assertTrue(page.skills.button("qixi").toolTip().endswith("\n点一张手牌，再点要指定的角色"))
        self.assertTrue(all((page.hand.face(card["id"]).clickable(), not page.hand.face(card["id"])._dim) for card in page.model()["hand"]))
        page.skills.button("qixi").click()
        settle()
        self.assertEqual((bar.context(), keys(page), page.skills.entries(), page.choice.data()),
                         ("【奇袭】点一张手牌，再点要指定的角色", [("结束回合", True), ("取消", True), ("使用", False)],
                          [("qixi", "button", True, True)], dict(nothing_chosen(1), skill="qixi", by_skill=True)))
        self.assertEqual([(card["name"], page.hand.face(card["id"]).clickable(), page.hand.face(card["id"])._dim) for card in page.model()["hand"]],
                         [("决斗", True, False), ("雌雄双股剑", True, False), ("爪黄飞电", False, True), ("决斗", True, False), ("杀", False, True)])
        horse = next(card["id"] for card in page.model()["hand"] if card["name"] == "爪黄飞电")
        page.hand.face(horse).clicked.emit(horse)                       # dim: 奇袭 takes a black card only
        self.assertEqual(page.choice.data(), dict(nothing_chosen(1), skill="qixi", by_skill=True))
        club = next(card["id"] for card in page.model()["hand"] if card["name"] == "决斗" and card["suit"] == "clubs")
        page.hand.face(club).clicked.emit(club)
        other = page.table_view.plate("AI1")
        self.assertEqual((bar.context(), other.targetable(), page.choice.data(), page.hand.chosen()),
                         ("【奇袭】已选【决斗】：点要指定的角色", True, dict(nothing_chosen(1), cards=[club], skill="qixi", by_skill=True), [club]))
        other.clicked.emit("AI1")
        self.assertEqual((bar.context(), keys(page), bar.btn_use.toolTip()),
                         ("【奇袭】已选【决斗】→ 黄盖", [("结束回合", True), ("取消", True), ("使用", True)], "奇袭：当过河拆桥使用　→ 黄盖"))
        bar.btn_use.click()
        settle()
        self.assertEqual((self.kind(), self.request()["prompt"], self.request()["id"], last_step(page)),
                         (PROMPT, "dismantle_area", 3, {"kind": "play", "answer": {"type": "action", "id": "skill:qixi:card:clubs_A_standard_2:AI1"}}))
        self.assertEqual((page.skills.entries(), page.choice.data(), page.hand.chosen()), ([("qixi", "button", False, False)], nothing_chosen(3), []))

    def test_the_button_of_a_skill_is_pressed_down_while_the_skill_stands_and_comes_up_when_clicked_again(self):
        page, bar = self.page, self.page.action_bar
        self.start(**GANNING)
        button = page.skills.button("qixi")
        button.click()
        settle()
        self.assertEqual((button.isChecked(), button.isEnabled(), bar.btn_cancel.isEnabled()), (True, True, True))
        button.click()                                                   # clicked again: it comes up
        settle()
        self.assertEqual((button.isChecked(), bar.context(), page.choice.data(), keys(page)), (False, PLAYING, nothing_chosen(1), [("结束回合", True), ("取消", False), ("使用", False)]))
        button.click()
        settle()
        bar.btn_cancel.click()                                           # 取消 puts the skill back too
        settle()
        self.assertEqual((button.isChecked(), page.choice.data(), bar.context()), (False, nothing_chosen(1), PLAYING))

    def test_a_locked_skill_is_a_tag(self):
        page = self.page
        self.start(mode="five_player_identity", difficulty="medium", hero="zhangfei", identity="lord", seed=BASE_SEED + 3)
        self.assertEqual(page.skills.entries(), [("paoxiao", "tag", False, False)])
        tag, = [widget for widget, _, _ in page.skills._shown]
        self.assertEqual((type(tag).__name__, tag.text(), tag.objectName(), tag.toolTip()[:4]), ("QLabel", "咆哮", "SkillTag", "【咆哮】"))
        self.assertIsNone(page.skills.button("paoxiao"))
        self.assertEqual([(card["name"], page.hand.face(card["id"]).clickable(), page.hand.face(card["id"])._dim) for card in page.model()["hand"]],
                         [("无懈可击", False, True), ("顺手牵羊", True, False), ("南蛮入侵", True, False), ("过河拆桥", True, False),
                          ("顺手牵羊", True, False), ("闪", False, True)])

    def test_a_prompt_of_a_skill_is_answered_by_the_skill_button(self):
        page, bar = self.page, self.page.action_bar
        self.start(mode="duel", difficulty="medium", hero="zhugeliang", identity="", seed=BASE_SEED + 3)
        turn(lambda: presenter.waits_for_person(page.model()))
        settle()
        self.assertEqual((self.request()["prompt"], bar.options(), keys(page), bar.btn_use.text()),
                         ("guanxing", [], [("取消", True), ("确定", True)], "确定"))   # the yes is down; no button stands on the line
        self.assertEqual(page.skills.entries(), [("guanxing", "button", True, True), ("kongcheng", "tag", False, False)])
        page.skills.button("guanxing").click()                           # the yes comes up
        settle()
        self.assertEqual((page.choice.chosen, page.choice.default, keys(page)), ([], None, [("取消", True), ("确定", False)]))
        self.assertEqual(page.skills.entries(), [("guanxing", "button", True, True), ("kongcheng", "tag", False, False)])
        page.skills.button("guanxing").click()                           # down again, now the player's own choice
        settle()
        self.assertEqual((page.choice.chosen, page.choice.default, keys(page)), (["yes"], None, [("取消", True), ("确定", True)]))
        bar.btn_use.click()
        settle()
        self.assertEqual((self.kind(), self.request()["prompt"], self.request()["id"], last_step(page)),
                         (PROMPT, "guanxing_order", 2, {"kind": "prompt", "answer": {"type": "choice", "ids": ["yes"]}}))
        self.assertEqual(page.skills.entries(), [("guanxing", "button", False, True), ("kongcheng", "tag", False, False)])   # what 观星 goes on to ask

    def test_the_region_is_shown_on_the_set_up_page_nowhere_and_keeps_no_window_of_its_own(self):
        page = self.page
        self.assertEqual(page.skills.entries(), [])                     # no game yet
        self.start(**GANNING)
        settle()
        self.assertEqual((page.skills.parentWidget() is page.game, page.skills.isHidden()), (True, False))
        self.assertTrue(all(widget.parent() is page.skills for widget, _, _ in page.skills._shown))

class EndTests(PageCase):

    def test_a_whole_game_plays_out_under_托管_and_is_kept_as_one_record(self):
        page = self.page
        self.start()
        with mock.patch.object(pacing, "AUTO_MS", 1), mock.patch.object(pacing, "SPECTATE_MS", 1):
            page.top_bar.btn_auto.click()
            self.assertEqual((page.top_bar.btn_auto.isChecked(), page.waiting() > 0), (True, True))
            turn(lambda: page.model()["result"] is not None, limit=120)
        self.assertEqual(page.model()["result"], {"outcome": "loss", "result": "turncoat_side_win", "end_reason": "normal",
                                                  "turns": 65, "outcome_name": "负", "title": "你输了", "text": "内奸赢了"})
        self.assertEqual((page.overlay.isVisible(), page.overlay.lbl_title.text(), page.overlay.lbl_text.text(),
                          page.overlay.lbl_facts.text()), (True, "你输了", "内奸赢了", "打了 65 回合\u3000·\u3000种子 20261207"))
        self.assertEqual(words(page), ["尔虞我诈：五人身份局\u3000中等", "对局结束", "你：甘宁（吴）\u3000反贼"])
        self.assertEqual((page.top_bar.btn_resign.isEnabled(), page.top_bar.btn_auto.isEnabled()), (False, False))
        self.assertEqual(page.action_bar.context(), "对局结束。")
        path = records.record_file(self.data)
        self.assertEqual(path.relative_to(self.tmp).as_posix(), "data/records.jsonl")
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        line = json.loads(lines[0])
        self.assertEqual(sorted(line), ["data", "engine", "outcome", "rules", "seed", "setup", "steps", "version", "where", "written"])
        self.assertEqual((line["where"], line["seed"], line["setup"]), ("standalone", BASE_SEED, {"mode": "five_player_identity",
                         "difficulty": "medium", "hero": "ganning", "identity": "rebel"}))
        self.assertEqual(line["outcome"], {"outcome": "loss", "result": "turncoat_side_win", "end_reason": "normal", "turns": 65})
        self.assertEqual(len(line["steps"]), 65)
        again = Table.replay(line)
        self.assertEqual((again.result.data(), fingerprint(again) == fingerprint(page.table())),
                         (line["outcome"], True))
        self.assertEqual(self.ended, [line])
        self.assertEqual(records.summary(self.data), {"games": 1, "win": 0, "loss": 1, "draw": 0, "unfinished": 0})
        page.overlay.btn_back.click()
        self.assertEqual((page.showing_setup(), page.in_game(), page.overlay.isVisible()), (True, False, False))
        self.assertEqual(page.setup_panel.lbl_stats.text(), "已记录 1 局：胜 0\u3000负 1\u3000平 0\u3000未打完 0")
        self.assertEqual(page.setup_panel.chosen(), {"mode": "five_player_identity", "difficulty": "medium", "hero": "ganning",
                                                     "identity": "rebel"})

    def test_resigning_is_asked_for_twice_and_ends_the_game_as_a_loss_that_is_kept(self):
        page = self.page
        self.start(**DUEL)
        page.top_bar.btn_resign.click()
        self.assertEqual((page.top_bar.btn_resign.text(), page.top_bar.armed(), page.model()["result"], self.request()["id"]),
                         ("确认认输", "确认认输", None, 1))
        page.top_bar.btn_resign.click()
        self.assertEqual((page.top_bar.btn_resign.text(), page.top_bar.armed()), ("认输", ""))
        self.assertEqual(page.model()["result"], {"outcome": "loss", "result": "player_side_loss", "end_reason": "resigned",
                                                  "turns": 1, "outcome_name": "负", "title": "你输了", "text": "你认输了。"})
        self.assertEqual((page.overlay.isVisible(), page.overlay.lbl_title.text(), page.overlay.lbl_text.text(),
                          page.overlay.lbl_facts.text()), (True, "你输了", "你认输了。", "打了 1 回合\u3000·\u3000种子 20261210"))
        self.assertEqual(last_step(page), {"kind": "play", "answer": {"type": "resign"}})
        self.assertEqual(records.summary(self.data), {"games": 1, "win": 0, "loss": 1, "draw": 0, "unfinished": 0})
        self.assertFalse(page.top_bar.btn_resign.isEnabled())

    def test_再来一局_is_the_same_game_with_another_seed(self):
        page = self.page
        self.start(**DUEL)
        page.top_bar.btn_resign.click()
        page.top_bar.btn_resign.click()
        APP.processEvents()
        page.overlay.btn_again.click()
        self.assertTrue(page.in_game())
        setup = page.table().setup
        self.assertNotEqual(setup.seed, DUEL["seed"])
        self.assertEqual((setup.mode, setup.difficulty, setup.hero, setup.identity), ("duel", "medium", "sunquan", None))
        self.assertEqual((page.overlay.isVisible(), page.model()["result"], page.log.count() > 0), (False, None, True))
        self.assertEqual(self.settings, {"mode": "duel", "difficulty": "medium", "hero": "sunquan"})   # an empty role is not kept

    def test_leaving_is_asked_for_twice_and_drops_the_game_without_a_record(self):
        page = self.page
        self.start(**DUEL)
        page.top_bar.btn_leave.click()
        self.assertEqual((page.top_bar.btn_leave.text(), page.showing_setup(), page.in_game()), ("确认离开", False, True))
        page.top_bar.btn_leave.click()
        self.assertEqual((page.showing_setup(), page.in_game(), page.table(), page.waiting()), (True, False, None, 0))
        self.assertFalse(records.record_file(self.data).exists())

    def test_after_falling_the_page_watches_and_can_skip_to_the_end(self):
        page = self.page
        self.start(**WATCHED)
        self.assertEqual((page.table().setup.seed, page.table().setup.identity), (WATCHED["seed"], None))
        with mock.patch.object(pacing, "AUTO_MS", 1):   # the computer plays for me at once; a spectator's stop is held
            page.top_bar.btn_auto.click()
            turn(lambda: presenter.spectating(page.model()), limit=120)
            self.assertEqual((self.kind(), page.model()["turn"]), (SPECTATE, 31))
            self.assertEqual(page.action_bar.context(), "你已经阵亡，正在观战。")
            self.assertEqual([button.text() for button in buttons(page)], ["直接看结局"])   # the only button on the bar
            self.assertEqual((page.top_bar.btn_resign.isEnabled(), page.top_bar.btn_auto.isEnabled()), (False, False))
            me = next(seat for seat in page.model()["seats"] if seat["me"])
            self.assertEqual((me["alive"], me["hp"], page.model()["hand"]), (False, 0, []))
            self.assertEqual(words(page), ["尔虞我诈：五人身份局\u3000中等", "第 31 回合\u3000准备阶段\u3000·\u3000张辽", "你：甘宁（吴）\u3000反贼"])
            page.action_bar.btn_skip.click()
            turn(lambda: page.model()["result"] is not None, limit=60)
        self.assertEqual(page.model()["result"], {"outcome": "loss", "result": "lord_side_win", "end_reason": "normal", "turns": 51,
                                                  "outcome_name": "负", "title": "你输了", "text": "主公和忠臣赢了"})
        self.assertEqual((page.overlay.isVisible(), page.overlay.lbl_title.text(), page.overlay.lbl_facts.text()),
                         (True, "你输了", "打了 51 回合\u3000·\u3000种子 20261209"))
        self.assertEqual(last_step(page), {"kind": "spectate", "answer": {"type": "skip"}})
        self.assertEqual((records.summary(self.data), [record["outcome"] for record in self.ended]),
                         ({"games": 1, "win": 0, "loss": 1, "draw": 0, "unfinished": 0},
                          [{"outcome": "loss", "result": "lord_side_win", "end_reason": "normal", "turns": 51}]))


# ---- the speed ---------------------------------------------------------------------------------------------------


# ---- the speed ---------------------------------------------------------------------------------------------------


class SpeedTests(PageCase):

    def new_page(self, settings=None, **kwargs):
        return SharkPage(settings=self.settings if settings is None else settings, data_dir=self.data, pace=pacing.Pacer(), **kwargs)

    def pages(self) -> list[SharkPage]:
        return [widget for widget in APP.topLevelWidgets() if isinstance(widget, SharkPage)]

    def test_the_speed_is_chosen_kept_and_read_again(self):
        page = self.page
        self.assertEqual((page.speed(), self.settings), (1, {}))
        toggles = [button for button in page.top_bar.findChildren(QPushButton) if button.objectName() == "Speed"]
        self.assertEqual([(button.text(), button.isChecked()) for button in toggles], [("1×", True), ("2×", False), ("4×", False)])
        toggles[2].click()
        self.assertEqual((page.speed(), page.top_bar.speed(), page._pace("play"), page._pace.speed),
                         (4, 4, pacing.hold_ms("play", 4), 4))
        self.assertEqual(([button.text() for button in toggles if button.isChecked()], self.settings), (["4×"], {"speed": 4}))
        toggles[2].click()
        self.assertEqual(self.settings, {"speed": 4})
        read = []
        for settings in (self.settings, {"speed": "2"}, {"speed": "quick"}, {"speed": None}):
            other = self.new_page(settings=settings)
            self.show(other)
            read.append((other.speed(), other.top_bar.speed(), [button.text() for button in other.top_bar.findChildren(QPushButton)
                                                                if button.objectName() == "Speed" and button.isChecked()]))
        self.assertEqual(read, [(4, 4, ["4×"]), (2, 2, ["2×"]), (1, 1, ["1×"]), (1, 1, ["1×"])])


# ---- what is kept in QSettings ----------------------------------------------------------------------------------


class QSettingsTests(unittest.TestCase):
    """The page keeps what was played in the ``QSettings`` it makes for itself when none is given.  The other
    tests give it a dictionary; ``QSettings`` is asked in its own way (``contains``, ``value``, ``setValue``), and
    until this test was written nothing had shown that the page could use one.  Here they are a file in the
    temporary directory, never the user's own.

    Where the system does not let ``QSettings`` write in that directory (a status other than ``NoError``: a temporary
    directory on a network file system, say) what is on disk is not looked at -- ``QSettings`` then keeps the values
    for the life of the process only, which is its doing and not the page's."""

    CHOSEN = {"mode": "five_player_identity", "difficulty": "hard", "hero": "guanyu", "identity": "lord"}

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="shark_ui_")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.file = os.path.join(self.tmp, "settings.ini")
        self.writes = []
        file, writes = self.file, self.writes

        class Kept(QSettings):
            """The page's own settings -- it asks for ``QSettings("PokeShark", "settings")`` -- in the file of this test."""

            def __init__(self, *_args, **_kwargs):
                super().__init__(file, QSettings.IniFormat)

            def setValue(self, key, value):
                writes.append(key)
                super().setValue(key, value)

        patcher = mock.patch.object(page_module, "QSettings", Kept)
        patcher.start()
        self.addCleanup(patcher.stop)

    def new_page(self) -> SharkPage:
        page = SharkPage(data_dir=Path(self.tmp) / "data", pace=pacing.Pacer())
        page.resize(1240, 820)
        page.show()
        APP.processEvents()
        return page

    @staticmethod
    def close(page: SharkPage) -> None:
        page.shutdown()
        page.close()
        page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def test_the_speed_and_what_was_chosen_are_kept_and_read_again(self):
        page = self.new_page()
        self.assertIsInstance(page._settings, QSettings)
        self.assertEqual((page.speed(), page.setup_panel.chosen(), page._settings.allKeys()),
                         (1, {"mode": "duel", "difficulty": "simple", "hero": "", "identity": ""}, []))
        toggles = [button for button in page.top_bar.findChildren(QPushButton) if button.objectName() == "Speed"]
        toggles[1].click()
        self.assertEqual((page.speed(), page.top_bar.speed()), (2, 2))
        panel = page.setup_panel
        panel.select(self.CHOSEN)
        panel.seed.setText("20261209")
        panel.btn_start.click()
        APP.processEvents()
        self.assertTrue(page.in_game())
        self.assertEqual(self.writes, ["speed", "mode", "difficulty", "hero", "identity"])   # a setting is written when it changes
        kept = QSettings(self.file, QSettings.IniFormat)             # another reader of the same settings
        self.assertEqual([str(kept.value(key)) for key in kept.allKeys()],
                         ["hard", "guanyu", "lord", "five_player_identity", "2"])
        self.close(page)
        again = self.new_page()
        self.addCleanup(self.close, again)
        self.assertEqual((again.speed(), again.top_bar.speed(), again.setup_panel.chosen(), again.setup_panel.seed.text()),
                         (2, 2, self.CHOSEN, ""))                     # the seed is not kept
        again.setup_panel.btn_start.click()                           # the same choices once more: nothing is written again
        APP.processEvents()
        self.assertTrue(again.in_game())
        self.assertEqual(self.writes, ["speed", "mode", "difficulty", "hero", "identity"])
        control = QSettings(os.path.join(self.tmp, "control.ini"), QSettings.IniFormat)
        control.setValue("probe", 1)
        control.sync()
        if control.status() == QSettings.NoError:                     # this machine lets QSettings write here
            self.assertEqual(Path(self.file).read_text(),
                             "[General]\ndifficulty=hard\nhero=guanyu\nidentity=lord\nmode=five_player_identity\nspeed=2\n")




# ---- no window but the page's own --------------------------------------------------------------------------------


class NoWindowOfItsOwnTests(unittest.TestCase):
    """Nothing of the page is ever a window of its own.  A widget shown before it has its parent is one for a
    moment: a button outside the window that takes the focus from the window the page is on, so that in the lobby
    the row that is on draws without its focus ring afterwards.  No picture of the page shows it; the events do."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="shark_ui_")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.shown = []
        self.pages = []
        shown, pages = self.shown, self.pages

        class Spy(QObject):
            """Every widget shown as a window, the pages of this test excepted: a ``Show`` event to a top-level widget."""

            def eventFilter(self, watched, event):
                if isinstance(watched, QWidget) and event.type() == QEvent.Show and watched.isWindow() and watched not in pages:
                    shown.append(f"{type(watched).__name__}:{watched.objectName() or ''}")
                return False
        self.spy = Spy()
        APP.installEventFilter(self.spy)
        self.addCleanup(APP.removeEventFilter, self.spy)

    def close(self, page: SharkPage) -> None:
        page.shutdown()
        page.close()
        page.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        APP.processEvents()

    def test_nothing_is_shown_as_a_window_while_a_page_is_built_and_played_on(self):
        for embedded in (True, False):
            self.shown.clear()
            page = SharkPage(settings={}, data_dir=Path(self.tmp) / "data", embedded=embedded, pace=lambda kind: 1)
            self.pages.append(page)
            try:
                page.resize(1240, 820)
                page.show()
                page.present(dict(sample_views.stored()["discard"]))
                APP.processEvents()
                panel = page.setup_panel
                panel.select(DUEL)
                panel.seed.setText("20261210")
                panel.btn_start.click()
                turn(lambda: presenter.waits_for_person(page.model()))
                self.assertEqual((page.in_game(), self.shown), (True, []), embedded)     # built, shown, drawn from a
                others = [widget for widget in APP.topLevelWidgets() if widget not in self.pages and widget.isVisible()]   # sample, a game begun
                self.assertEqual(others, [], embedded)                                     # and no window of the page's is left either
            finally:
                self.close(page)
                self.pages.remove(page)


# ---- the samples on the page ------------------------------------------------------------------------------------


class SampleTests(PageCase):

    @classmethod
    def setUpClass(cls):
        cls.made = sample_views.build()
        theme = presenter.Theme.load()

        def first_play(mode):
            table = Table(TableSetup(mode=mode, difficulty="medium", hero="sunquan", seed=BASE_SEED + 3), presentation=True)
            transition = table.start()
            after = 0
            while transition.request.kind != PLAY:
                model = presenter.game_view(table, theme, after=after)
                after = model["seq"]
                transition = table.step(transition.request.id, table.computer_answer(transition.request))
            return presenter.game_view(table, theme, after=after)

        cls.duel, cls.two = first_play("duel"), first_play("two_heroes")
        # a five-player prompt whose answer is a card that is not in my hand (五谷丰登): its button carries a picture,
        # which makes the line under the hand taller
        table = Table(TableSetup(mode="five_player_identity", difficulty="medium", seed=BASE_SEED), presentation=True,
                      pace=lambda kind: 500)
        transition, after, cls.icons = table.start(), 0, None
        while cls.icons is None and transition.request is not None:
            model = presenter.game_view(table, theme, after=after)
            after = model["seq"]
            mine = {card["id"] for card in model["hand"]}
            if transition.request.kind == PROMPT and any(option["card"] and option["card"] not in mine
                                                         for option in transition.request.options):
                cls.icons = model
            else:
                transition = table.step(transition.request.id, table.computer_answer(transition.request))
        assert cls.icons is not None, "the game of the samples has no prompt answered with a card outside the hand"
        cls.order = order_model()

    def shown(self, model, size) -> list[QPushButton]:
        self.page.resize(*size)
        APP.processEvents()
        self.page.present(dict(model))
        APP.processEvents()
        return buttons(self.page)

    def table_room(self) -> QRect:
        """Where the table is on the page: under the line above it, beside the log, over the hand and the line under it."""
        page = self.page
        return QRect(0, 42 + 8, page.game.width() - 224 - 8,
                     page.game.height() - 42 - 8 - page.action_bar.height() - 8 - page.hand.height() - 8)

    def test_every_sample_fits_the_page_at_the_sizes_the_lobby_gives(self):
        page = self.page
        for name in ("opening", "play", "prompt", "discard", "spectate", "result", "icons"):
            model = self.made[name] if name != "icons" else self.icons
            for size in ((1136, 716), (1062, 584), (900, 560)):  # the main area of the lobby under the head of its
                shown = self.shown(model, size)                   # page at 1440 × 900, at 1366 × 768, and the least size
                view, bar = page.table_view, page.action_bar
                stage, piles = view._stage.geometry(), view._piles.geometry()
                need = page.minimumSizeHint()
                self.assertEqual(page.size(), QSize(*size), (name, size))
                self.assertLessEqual(need.width(), size[0], (name, size))
                self.assertLessEqual(need.height(), size[1], (name, size))
                self.assertEqual(view.geometry(), self.table_room(), (name, size))
                plates = view.plates()
                self.assertEqual([(plate.width(), plate.height()) for plate in plates], [(seat_ui.WIDTH, seat_ui.HEIGHT)] * len(plates))
                self.assertTrue(all(view.rect().contains(plate.geometry()) for plate in plates), (name, size))
                self.assertTrue(all(not plate.geometry().intersects(stage) for plate in plates), (name, size, stage))
                self.assertTrue(stage.width() > 0 and stage.height() > 0, (name, size, stage))
                self.assertTrue(stage.contains(piles), (name, size))
                self.assertEqual((page.my_plate.width(), page.my_plate.height(), page.hand.height()),
                                 (seat_ui.WIDTH, seat_ui.HEIGHT, hand_ui.HEIGHT), (name, size))
                self.assertLess(page.hand.geometry().bottom(), page.action_bar.y())      # the plate stands beside the hand
                self.assertEqual((page.my_plate.geometry().bottom(), page.action_bar.y()),
                                 (page.hand.geometry().bottom() - (hand_ui.HEIGHT - seat_ui.HEIGHT),
                                  page.hand.geometry().bottom() + 9), (name, size))
                self.assertEqual((page.skills.geometry(), page.skills.size(), page.hand.x()),   # the region between my plate and the hand
                                 (QRect(page.my_plate.geometry().right() + 11, page.hand.y(), skills_ui.WIDTH, seat_ui.HEIGHT),
                                  QSize(skills_ui.WIDTH, seat_ui.HEIGHT), page.skills.geometry().right() + 11), (name, size))
                mine = next(seat for seat in model["seats"] if seat["me"])
                self.assertEqual([entry[0] for entry in page.skills.entries()], [skill["id"] for skill in mine["hero"]["skills"]], (name, size))
                faces = [face for face in page.hand._faces.values() if not face.isHidden()]
                self.assertTrue(all(page.hand.rect().contains(face.geometry()) for face in faces), (name, size))
                self.assertTrue(all(inside(bar, button) for button in shown), (name, size))
                self.assertTrue(bar.flow_box.isHidden() or bar.flow_box.geometry().left() > bar.lbl_context.geometry().right(),
                                (name, size))                            # the buttons stand beside the sentence, not over it
                self.assertLessEqual(page.hand.step(), 36, (name, size))
        page.resize(720, 456)                               # the least main area of the lobby (1024 × 640): the page
        APP.processEvents()
        self.assertEqual(page.size(), QSize(900, 560))    # stays at its least size and the host scrolls

    def stacked_right(self, where: str) -> None:
        """The page is as tall as its least height, and at it the table, the row of the hand and the line under the
        hand stand one under the other, the line as tall as it says it has to be."""
        page, game = self.page, self.page.game
        table, hand, bar = page.table_view, page.hand, page.action_bar
        if page.parentWidget() is None:                # a page shown on its own is never made shorter by itself
            page.resize(page.width(), page.minimumHeight())
        settle()
        self.assertEqual(page.height(), page.minimumHeight(), where)
        self.assertEqual((hand.y(), bar.y(), bar.geometry().bottom()),
                         (table.geometry().bottom() + 9, hand.geometry().bottom() + 9, game.height() - 1), where)
        self.assertEqual(bar.height(), bar.minimumHeight(), where)

    def test_with_the_buttons_in_two_rows_the_page_is_taller_and_nothing_stands_on_anything(self):
        """The least size of the page is what it holds, under no less than ``MINIMUM_SIZE``.  With 观星排序 on the
        line under the hand at 900 × 560 the picture buttons take two rows with the font of the tests and the line
        is 158 tall: the page says it needs 596, the row of the hand stands under the table and the line under the
        hand.  The page said 560 -- a least size set by hand stands in Qt's eyes in place of the height the layout
        asks for -- and the hand stood 28 px over the bottom of the table (PENDING_ISSUES 41).  How many rows the
        buttons take is the font's to say, so what is asserted is how things stand to each other."""
        page = self.page
        self.shown(order_model(), MINIMUM_SIZE)
        self.stacked_right("观星排序 at the least size")

    def test_however_many_rows_the_buttons_take_the_page_is_taller_then_short_again(self):
        """Every button on a row of its own, whatever the font: five rows of picture buttons, the line 197 tall, and
        the page 635 at its least width; the red line of a refused step makes both taller while it is shown (the
        line 226, the page 664).  A short line afterwards leaves the least size at 900 × 560 again, the set-up after
        that too, and on the short line the red line needs nothing more of the page: the table gives way."""
        page, bar = self.page, self.page.action_bar
        with mock.patch.object(bar_ui, "SHARE", 0.0):          # the buttons get none of the line they may take
            self.shown(order_model(), MINIMUM_SIZE)
            self.stacked_right("every button on a row of its own")
            tall = page.minimumHeight()
            self.assertGreater(tall, MINIMUM_SIZE[1])
            self.assertEqual(bar.height(), bar.flow_box.height() + 16)      # the box of buttons is the tallest thing on the line
            bar.note("这一步不行：请选择一张手牌。")
            settle()
            self.stacked_right("every button on a row of its own, with the red line")
            self.assertGreater(page.minimumHeight(), tall)
            self.assertLess(bar.lbl_note.geometry().bottom(), bar.height())   # the red line is on the page
            bar.note("")
            settle()
            self.stacked_right("every button on a row of its own, once it is gone")
            self.assertEqual(page.minimumHeight(), tall)
        self.shown(self.made["play"], MINIMUM_SIZE)
        self.stacked_right("the play sample after it")
        self.assertEqual(page.minimumSize(), QSize(*MINIMUM_SIZE))
        bar.note("这一步不行：请选择一张手牌。")
        settle()
        self.stacked_right("the play sample with the red line")
        self.assertEqual(page.minimumSize(), QSize(*MINIMUM_SIZE))        # the table gives way
        self.assertLess(bar.lbl_note.geometry().bottom(), bar.height())
        bar.note("")
        with mock.patch.object(bar_ui, "SHARE", 0.0):          # the buttons get none of the line they may take
            self.shown(order_model(), MINIMUM_SIZE)
        self.assertGreater(page.minimumHeight(), MINIMUM_SIZE[1])
        page.top_bar.btn_leave.click()                           # 离开 is asked for twice
        page.top_bar.btn_leave.click()
        settle()
        self.assertEqual((page.showing_setup(), page.minimumSize()), (True, QSize(*MINIMUM_SIZE)))

    def test_in_a_scrolling_area_the_page_is_taller_while_the_line_is_and_short_again_after(self):
        """As the lobby of Pokemon Battle Env holds the page: in a scroll area that gives it at least its own least
        size, in a room 500 tall.  With the buttons of the line in five rows the page is 635 and the area scrolls
        under it; with a short line the page is 560 again and the area scrolls under 560 as before.  No layout places
        the page there, so without the page making itself short the area would have kept 635."""
        page = self.page
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(page)
        try:
            area.resize(900, 500)
            area.show()
            settle()
            self.assertEqual((page.size(), page.minimumSize()), (QSize(*MINIMUM_SIZE), QSize(*MINIMUM_SIZE)))
            under = area.verticalScrollBar().maximum()
            self.assertGreater(under, 0)
            with mock.patch.object(bar_ui, "SHARE", 0.0):      # the buttons get none of the line they may take
                page.present(dict(order_model()))
            settle()
            self.stacked_right("every button on a row of its own, in the scroll area")
            tall = page.minimumHeight()
            self.assertGreater(tall, MINIMUM_SIZE[1])
            self.assertEqual(area.verticalScrollBar().maximum(), tall - area.viewport().height())
            area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
            settle()
            corner = page.action_bar.mapTo(area.viewport(), QPoint(0, page.action_bar.height() - 1))
            self.assertLess(corner.y(), area.viewport().height())       # the line under the hand, scrolled to
            page.present(dict(self.made["play"]))
            settle()
            self.stacked_right("the play sample, in the scroll area")
            self.assertEqual((page.height(), page.minimumHeight()), (MINIMUM_SIZE[1], MINIMUM_SIZE[1]))
            self.assertEqual(area.verticalScrollBar().maximum(), under)
        finally:
            area.takeWidget()
            area.close()
            area.deleteLater()
            QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            APP.processEvents()

    def test_what_each_sample_shows(self):
        page, bar, view = self.page, self.page.action_bar, self.page.table_view
        made = self.made
        self.shown(made["opening"], (1136, 772))
        self.assertEqual((bar.context(), bar.options()), ("周瑜　出牌阶段：周瑜使用【杀】", []))
        self.assertEqual([button.isVisible() for button in (bar.btn_use, bar.btn_cancel, bar.btn_end, bar.btn_skip)], [False] * 4)
        self.assertEqual(words(page), ["尔虞我诈：五人身份局　中等", "第 1 回合　出牌阶段　·　周瑜", "你：甘宁（吴）　反贼"])
        stage = view._stage
        self.assertEqual((stage._text, stage._targets, [face.card()["name"] for face in stage._faces if face.isVisible()]),
                         ("周瑜使用【杀】", "→ 孙权", ["杀"]))
        packed = (view.height() - 2 * seat_ui.HEIGHT - 8) // 2
        self.assertEqual((view.geometry(), packed, stage.geometry()), (QRect(0, 50, 880, 506), 125, QRect(124, 0, 632, 506)))
        self.assertEqual([(plate.seat()["id"], plate.x(), plate.y(), (plate.width(), plate.height())) for plate in view.plates()],
                         [("AI4", 0, packed + 132, (116, 124)), ("AI3", 0, packed, (116, 124)),
                          ("AI1", 764, packed, (116, 124)), ("AI2", 764, packed + 132, (116, 124))])
        self.shown(made["play"], (1136, 772))
        self.assertEqual((bar.context(), bar.options(), keys(page)), (PLAYING, [], [("结束回合", True), ("取消", False), ("使用", False)]))
        self.assertEqual([button.isVisible() for button in (bar.btn_use, bar.btn_cancel, bar.btn_end, bar.btn_skip)],
                         [True, True, True, False])
        self.assertEqual([(card["name"], page.hand.face(card["id"]).clickable(), card["usable"], card["option"] is not None)
                          for card in made["play"]["hand"]],
                         [("闪电", True, True, False), ("乐不思蜀", True, True, False), ("桃园结义", True, True, False),
                          ("闪电", True, True, False), ("杀", True, True, False)])
        self.assertEqual(words(page), ["尔虞我诈：五人身份局　中等", "第 37 回合　出牌阶段　·　张飞", "你：张飞（蜀）　主公"])
        mine = page.my_plate
        self.assertEqual((mine.seat()["hero"]["name"], [(slot["card"]["name"] if slot["card"] else slot["name"]) for slot in mine.seat()["slots"]],
                          painted(mine, seat_ui)),
                         ("张飞", ["寒冰剑", "八卦阵", "+1 马", "赤兔"],
                          ["蜀", "主公", "张飞", "5", "/5", "寒冰剑", "八卦阵", "+1 马", "赤兔", "5"]))
        self.shown(made["prompt"], (1136, 772))
        self.assertEqual((bar.context(), bar.options(), keys(page)), ("闪响应　甘宁需要为【杀】打出第1张【闪】。", [], [("取消", True), ("使用", False)]))
        self.assertEqual([(card["name"], page.hand.face(card["id"]).clickable(), card["usable"], card["option"] is not None)
                          for card in made["prompt"]["hand"]], [("闪", True, False, True)] * 2)
        self.shown(made["discard"], (1136, 772))
        self.assertEqual((bar.context(), bar.options(), bar.btn_use.text(), keys(page)),
                         ("弃牌阶段　手牌上限5张；当前6张，还需弃置1张。", [], "弃置", [("取消", False), ("弃置", False)]))
        self.shown(made["spectate"], (1136, 772))
        self.assertEqual((bar.context(), bar.options()), ("你已经阵亡，正在观战。", []))
        self.assertEqual([button.isVisible() for button in (bar.btn_use, bar.btn_cancel, bar.btn_end, bar.btn_skip)], [False, False, False, True])
        self.assertEqual((page.top_bar.btn_auto.isEnabled(), page.top_bar.btn_resign.isEnabled(), page.model()["hand"]), (False, False, []))
        self.shown(made["result"], (1136, 772))
        self.assertEqual((bar.context(), bar.options()), ("对局结束。", []))
        self.assertEqual(words(page)[1:], ["对局结束", "你：甘宁（吴）　反贼"])
        self.assertEqual([button.isVisible() for button in (bar.btn_use, bar.btn_cancel, bar.btn_end, bar.btn_skip)], [False] * 4)

    def test_the_duel_and_the_one_against_two_put_their_seats_where_they_are(self):
        page, view = self.page, self.page.table_view
        self.shown(self.duel, (1136, 772))
        self.assertEqual([(plate.seat()["id"], plate.x(), plate.y(), (plate.width(), plate.height())) for plate in view.plates()],
                         [("AI1", (view.width() - seat_ui.WIDTH) // 2, 0, (seat_ui.WIDTH, seat_ui.HEIGHT))])   # the only other
        self.assertEqual(view._stage.geometry(), QRect(0, seat_ui.HEIGHT + 8, view.width(), view.height() - seat_ui.HEIGHT - 8))   # seat: over the middle
        self.assertEqual((page.action_bar.context(), page.action_bar.options()), (PLAYING, []))
        self.assertEqual(page.skills.entries(), [("zhiheng", "button", True, False), ("jiuyuan", "tag", False, False)])
        self.assertEqual([card["name"] for card in page.model()["hand"]], ["决斗", "雌雄双股剑", "爪黄飞电", "决斗", "杀"])
        self.assertEqual([page.hand.face(card["id"])._last for card in page.model()["hand"]], [False, False, False, False, True])   # the last card lies under none
        self.shown(self.two, (1136, 772))
        middle = (view.height() - seat_ui.HEIGHT) // 2    # two: one on each side, in the middle of the table's height
        self.assertEqual([(plate.seat()["id"], plate.seat()["order"], plate.x(), plate.y()) for plate in view.plates()],
                         [("AI1", 1, 0, middle), ("AI2", 2, view.width() - seat_ui.WIDTH, middle)])
        self.assertEqual((view._stage.geometry().x(), view._stage.geometry().width()), (seat_ui.WIDTH + 8, view.width() - 2 * (seat_ui.WIDTH + 8)))
        self.assertEqual(len(page.model()["hand"]), 7)
        self.assertEqual([card["name"] for card in page.model()["hand"]],
                         ["决斗", "雌雄双股剑", "闪", "无中生有", "爪黄飞电", "决斗", "闪"])

    def test_a_table_too_short_for_two_seats_over_each_other_has_them_in_a_row_along_the_top(self):
        page = self.page
        view, bar = page.table_view, page.action_bar
        shown = self.shown(self.icons, (900, 560))
        self.assertEqual([(button.text(), not button.icon().isNull()) for button in shown], [("", True), ("取消", False), ("确定", False)])
        self.assertEqual((self.icons["request"]["prompt"], view.two_rows()), ("harvest_pick", True))
        self.assertLessEqual(bar.height(), 83)              # the picture's button beside the sentence: the line stays low
        bar.note("这一步不行：" + "原因说得很长，" * 14)       # a line in red under the buttons makes the line taller
        APP.processEvents()
        self.assertFalse(view.two_rows())
        self.assertEqual([(plate.seat()["order"], plate.x(), plate.y()) for plate in view.plates()],
                         [(order, (order - 1) * (seat_ui.WIDTH + 8), 0) for order in (1, 2, 3, 4)])
        stage, piles, faces = view._stage, view._piles, view._stage._faces
        self.assertEqual(stage.geometry(), QRect(0, seat_ui.HEIGHT + 8, view.width(), view.height() - seat_ui.HEIGHT - 8))
        self.assertEqual((piles.geometry(), piles.parentWidget() is view), (QRect(view.width() - 118 - 8, 15, 118, 94), True))
        self.assertTrue(view.rect().contains(piles.geometry()) and not piles.geometry().intersects(stage.geometry()))
        self.assertTrue(stage.short())
        self.assertEqual([face.size() for face in faces if face.isVisible()], [QSize(52, 74)])
        self.assertTrue(all(stage.rect().contains(face.geometry()) for face in faces if face.isVisible()))
        self.assertIn("五谷丰登", painted(stage, view_ui)[0])
        bar.note("")
        for _ in range(12):                               # the line takes a few turns of the loop to be low again
            APP.processEvents()
        self.assertTrue(view.two_rows())
        self.assertEqual(sorted({plate.x() for plate in view.plates()}), [0, view.width() - seat_ui.WIDTH])
        self.assertEqual(piles.geometry(), QRect(stage.geometry().right() - 118 - 8, stage.geometry().bottom() - 94 - 8, 118, 94))   # the stage's corner

    def test_the_buttons_with_pictures_stay_whole_after_a_click_and_on_the_next_such_prompt(self):
        """The box of buttons on the line is measured from the buttons themselves.  One that was just added under a
        box already on the page said it was empty until the event loop came, and the box came out with no height: the
        button was clipped after its click drew the line again, and on a second prompt with pictures in a row."""
        page, bar = self.page, self.page.action_bar
        page.resize(900, 560)
        settle()
        page.present(dict(self.icons))
        settle()
        first = [button for button, _ in bar._buttons]
        self.assertEqual([(button.geometry(), inside(bar, button), button.icon().isNull()) for button in first], [(QRect(0, 0, 73, 67), True, False)])
        self.assertEqual(bar.flow_box.size(), QSize(73, 67))
        first[0].click()                                      # the answer goes down: the line is drawn again
        settle()
        self.assertEqual([(button.geometry(), inside(bar, button)) for button, _ in bar._buttons], [(QRect(0, 0, 73, 67), True)])
        self.assertEqual((page.choice.chosen, bar.btn_use.isEnabled()), (["take:card:clubs_8_standard_2"], True))
        page.present(dict(self.order))                        # another prompt with pictures, in a row
        settle()
        buttons = [button for button, _ in bar._buttons]
        self.assertEqual([button.text() for button in buttons], ["将剩余牌按原顺序置于牌堆底", "下一张牌堆顶", "下一张牌堆顶"])
        self.assertEqual((buttons[0].height() < buttons[1].height(), all(button.height() == buttons[1].height() for button in buttons[1:])),
                         (True, True))                          # words alone are lower than a picture
        self.assertTrue(all(inside(bar, button) for button in buttons))   # whole within the line, in as many rows as they take
        placed = [button.geometry() for button in buttons]
        bar._buttons[1][0].click()                              # the answer goes down: the line is drawn again
        settle()
        self.assertEqual(page.choice.chosen, ["top:card:diamonds_6_standard_2"])
        self.assertEqual([button.geometry() for button, _ in bar._buttons], placed)   # each where it was, and whole
        self.assertTrue(all(inside(bar, button) for button, _ in bar._buttons))


# ---- a card as a picture ----------------------------------------------------------------------------------------


class CardTests(unittest.TestCase):

    def test_a_card_is_drawn_at_every_size_and_as_a_picture_for_a_button(self):
        theme = presenter.Theme.load()
        card = presenter.card_view("card:hearts_Q_standard_1", theme)
        self.assertEqual(card_ui.SIZES, {"hand": (78, 110), "mini": (52, 74), "mid": (84, 118), "stage": (104, 146), "wide": (128, 180)})
        for name, (width, height) in card_ui.SIZES.items():
            face = card_ui.CardFace(name)
            self.assertEqual((face.width(), face.height(), face.sizeHint()), (width, height, QSize(width, height)))
            face.set_card(dict(card, name="青龙偃月刀", tag="武器"))
            face.show()
            APP.processEvents()
            image = face.grab().toImage()
            self.assertEqual((image.width(), image.height()), (width, height), name)
            face.close()
        pixmap = card_ui.card_pixmap(card)
        self.assertEqual((pixmap.width(), pixmap.height(), pixmap.devicePixelRatio()), (78, 110, 2.0))
        self.assertEqual(card_ui.tooltip_of(card), "桃\u3000红桃 Q\n受伤时可对自己使用并回复1点体力；有人濒死时也可用来救援。")
        self.assertEqual(card_ui.tooltip_of(None), "")
        self.assertEqual(card_ui.STRIP, 36)
        for suit in ("spades", "hearts", "clubs", "diamonds"):
            box = card_ui.suit_path(suit).boundingRect()
            self.assertGreaterEqual((box.left(), box.top()), (0.0, 0.0), suit)
            self.assertLessEqual((box.right(), box.bottom()), (12.1, 12.1), suit)
            self.assertGreater(box.width(), 9.0, suit)

    def test_a_card_of_the_hand_is_drawn_as_the_strip_that_shows_of_it_and_the_last_one_whole(self):
        theme = presenter.Theme.load()
        for card_id, strip, whole in (("card:hearts_Q_standard_1", ["Q", "桃"], ["Q", "桃"]),                         # 桃: no tag
                                      ("card:hearts_K_standard_1", ["K", "爪黄", "飞电"], ["K", "爪黄飞电", "+1 马"])):  # 爪黄飞电, a +1 horse
            face = card_ui.CardFace("hand", strip=True)
            self.assertEqual((face.width(), face.height()), (78, 110))
            face.set_card(presenter.card_view(card_id, theme))
            face.show()
            APP.processEvents()
            self.assertEqual(painted(face, card_ui), strip)                # what shows once the next card lies over it
            face.set_last(True)                                           # the last card of the hand lies under none
            APP.processEvents()
            self.assertEqual(painted(face, card_ui), whole)
            face.set_last(False)
            APP.processEvents()
            self.assertEqual(painted(face, card_ui), strip)
            face.close()


# ---- the window --------------------------------------------------------------------------------------------------


class WindowTests(unittest.TestCase):

    def test_run_py_puts_the_same_control_in_a_window_of_its_own(self):
        spec = importlib.util.spec_from_file_location("shark_run", ROOT / "run.py")
        run = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(run)
        tmp = tempfile.mkdtemp(prefix="shark_ui_")
        try:
            window = run.build_window(data_dir=Path(tmp) / "data", settings={})
            page = window.centralWidget()
            self.assertIsInstance(page, SharkPage)
            self.assertEqual((window.minimumSizeHint(), window.windowTitle(), run.DEFAULT_SIZE),
                             (QSize(900, 560), "PokeShark 0.1.0", (1240, 820)))
            window.show()
            settle()
            self.assertEqual((page.showing_setup(), page.top_bar.lbl_title.isVisible(), (window.width(), window.height()),
                              window.minimumSize()),
                             (True, False, (1240, 820), QSize(900, 560)))      # the title stands on the page of the game
            page.setup_panel.btn_start.click()
            APP.processEvents()
            self.assertEqual((page.in_game(), page.top_bar.lbl_title.isVisible()), (True, True))
            window.close()
            page.shutdown()
            window.deleteLater()
            QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_window_s_least_size_is_the_page_s_to_say(self):
        """Nothing sets a least size on the window: it takes the page's, and the page says more while the line under
        the hand needs it.  From 900 × 560, with every button of 观星排序 on a row of its own, the window grows to
        the 635 the page needs and the line under the hand is whole on it; with a short line the least size is
        900 × 560 again, and the window can be made that small again.  With 900 × 560 set on the window itself the
        line would have been cut off at the bottom of the window (PENDING_ISSUES 41)."""
        spec = importlib.util.spec_from_file_location("shark_run", ROOT / "run.py")
        run = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(run)
        tmp = tempfile.mkdtemp(prefix="shark_ui_")
        try:
            window = run.build_window(data_dir=Path(tmp) / "data", settings={})
            page = window.centralWidget()
            window.resize(*MINIMUM_SIZE)
            window.show()
            settle()
            self.assertEqual((window.size(), window.minimumSize()), (QSize(*MINIMUM_SIZE), QSize(*MINIMUM_SIZE)))
            with mock.patch.object(bar_ui, "SHARE", 0.0):      # the buttons get none of the line they may take
                page.present(dict(order_model()))
            settle()
            need = page.minimumHeight()
            self.assertGreater(need, MINIMUM_SIZE[1])
            self.assertEqual((window.size(), window.minimumSize()), (QSize(MINIMUM_SIZE[0], need), QSize(MINIMUM_SIZE[0], need)))
            bar = page.action_bar
            self.assertLess(bar.mapTo(window, QPoint(0, bar.height() - 1)).y(), window.height())     # whole on the window
            page.present(dict(sample_views.stored()["play"]))
            settle()
            self.assertEqual(window.minimumSize(), QSize(*MINIMUM_SIZE))
            window.resize(700, 400)
            settle()
            self.assertEqual(window.size(), QSize(*MINIMUM_SIZE))
        finally:
            page.shutdown()
            window.close()
            window.deleteLater()
            QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            APP.processEvents()
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
