"""The look of the page: its colours, its font and its stylesheet.

The colours are those of the UI kit 翡翠秘境 (2026-12-20, the user's kit: an emerald table, panels of a deeper green,
a sand-coloured ink and gold for what acts), on a page that sits beside the lobby of Pokemon Battle Env as before.
The script of the web page carries the same colours as its own tokens (``--sk-*`` of ``shark.css``): a colour changed
here is changed there.  The stylesheet is set on the page control itself and never on the application, so that the
look of whatever hosts the page does not change.

The art of the theme (``ui/art.py``) changes two things in it: the keys are drawn with the frames of the theme and
take no background of its own (a theme that has them: this one has none since 2026-12-20, its keys are drawn by the
stylesheet), and the names the page writes large go in the font of the theme.
"""

from __future__ import annotations

import re

TOKENS = {
    # the colours of the kit: 背景 #164238, 面板 #112C26, 抬升面板 #1B3930, 主文字 #F0DBAF, 弱文字 #AAAB8D, 边框 #806B42,
    # 主强调 #BE9951, 高亮 #EDC16B, 友方/可用 #8AB784, 伤害/敌方 #CF7665, 卡牌提示 #C2A1CE, 蓝 #94B4CB
    "background": "#164238",      # the page: the colour of the table's picture
    "table": "#164238",          # the felt of the table
    "surface": "#112c26",         # panels
    "card": "#1b3930",            # buttons, chips (the kit's raised panel)
    "border": "#806b42",
    "edge_dim": "#55482e",        # an edge that is to be seen less: a key that cannot be pressed
    "deep": "#0d251f",            # what is laid over the table: the tray, a band over a portrait
    "accent": "#be9951",          # action: the chosen card, the seat whose turn it is
    "accent_dim": "#55482e",
    "highlight": "#edc16b",       # the kit's bright gold: the edge of the key that confirms and of the seat whose turn it is
    "target": "#94b4cb",          # a seat that what is chosen can be for
    "text": "#f0dbaf",
    "muted": "#aaab8d",
    "disabled": "#6f7a68",
    "danger": "#cf7665",
    "success": "#8ab784",          # vigour
    "hover": "#24463c",
    "pressed": "#0d251f",
    "selected": "#be9951",         # a key that is on, gold as the key that confirms (the kit: ``button[aria-pressed=true]``)
    "primary": "#be9951",
    "primary_hover": "#d5ac61",
    "primary_pressed": "#a67f3a",
    "on_primary": "#2c2115",       # what is written on the key that confirms
    "paper": "#f5eedc",           # a card's face
    "ink": "#22262e",             # what is printed on it
    "red_suit": "#c0392b",
    "black_suit": "#23272e",
    "face_ink": "#241812",       # what the page writes over the picture that is the whole front of a card (ui.card)
    "face_red": "#d81e2c",       # the sign of a red suit there
    "face_rim": "#f7ecd2",       # a rim under every letter and sign written over such a picture
    "red_suit_lit": "#ff9a92",   # the same on a dark panel (a seat's card, the log): black would not show
    "private": "#8ab784",         # a line of the log only I was told
    "turn": "#aaab8d",            # the number of a turn in the log
    "skill": "#c2a1ce",           # a line of the log that tells of a skill
    "judgement": "#b9a0dc",      # one that tells of a judgement
    "tooltip": "#0e2823",
    "environment": "#b8862b",    # an environment set over a seat or the table (the pack 万象天境, 2026-12-23)
}
PICTURE = {
    "primary": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #e3bb69, stop:1 #b6873d)",
    "primary_hover": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #ecc478, stop:1 #c2934a)",
    "primary_pressed": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #d0a95c, stop:1 #a67a35)",
    "panel": "qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1c3931, stop:1 #0d251f)",
}
"""What the stylesheet paints where the kit paints a gradient it draws translucent (the primary button, the panels): the
colours of it, the same as ``--sk-primary-picture`` and ``--sk-panel-picture`` of ``shark.css``."""

FONT = ('"Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "Noto Sans SC", '
        '"Source Han Sans SC", "WenQuanYi Micro Hei", sans-serif')
NAMES = ('__DISPLAY__, "Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "Noto Sans SC", '
         '"Source Han Sans SC", "WenQuanYi Micro Hei", sans-serif')
"""The family of the theme's font first, then the page's own: a letter the theme's font has not is drawn in the
page's own (the words of the keys are written in it)."""

STYLE = """
QWidget { color: @text@; font-family: __FONT__; font-size: 13px; }
QLabel { background: transparent; }
QLabel#Title { font-family: Georgia, "Times New Roman", __FONT__; font-size: 20px; font-weight: 700; color: #e5c27c; }
QLabel#Subtitle { color: @muted@; font-size: 13px; }
QLabel#Headline { font-size: 34px; font-weight: 700; }
QLabel#Verdict { font-size: 16px; color: @muted@; }
QLabel#Context { color: @text@; font-size: 13px; }
QLabel#Turn { color: @highlight@; font-size: 14px; font-weight: 700; }
QLabel#HintLine { color: @text@; font-size: 14px; font-weight: 600; }
QLabel#Detail { color: @muted@; font-size: 12px; }
/* the six phases of a turn on the line above the table, in a pill of their own (the kit: ``.phases``): the one the
   game is in is gold with dark words, those before it dim.  The box of a chip is what it was -- a transparent border
   where none is seen -- so that nothing on the line moves */
QWidget#Phases { border: 1px solid #436e6843; border-radius: 15px; padding: 0 2px; }
QLabel#Phase { color: @muted@; background: transparent; border: 1px solid transparent; border-radius: 9px;
              padding: 0 7px; font-size: 11px; }
QLabel#PhaseOn { color: @on_primary@; background: #d5ac61; border: 1px solid #d5ac61; border-radius: 9px;
                padding: 0 7px; font-size: 11px; font-weight: 700; }
QLabel#PhaseDone { color: @disabled@; background: transparent; border: 1px solid transparent; border-radius: 9px;
                  padding: 0 7px; font-size: 11px; }
/* the zone over the whole table while the environment pack is on (万象天境; ``Field`` of ui/panels.py, ``.sk-field`` of
   shark.css): a tile for the weather and one for the terrain, as a chip of a seat is -- the colour of the environment
   cards and white words --; a slot where nothing stands is a dashed outline with its word dim */
QLabel#FieldTile { color: #ffffff; background: @environment@; border: 1px solid @environment@; border-radius: 11px;
                   padding: 0 8px; font-size: 11px; font-weight: 700; }
QLabel#FieldEmpty { color: @disabled@; background: transparent; border: 1px dashed @accent_dim@; border-radius: 11px;
                    padding: 0 8px; font-size: 11px; }
QPushButton#Level { padding: 2px 8px; min-height: 14px; font-size: 11px; }
QPushButton#Shut { padding: 2px 0; min-width: 20px; }
QLabel#Hint { color: @muted@; font-size: 12px; }
QLabel#LogTitle { color: @text@; font-size: 16px; font-weight: 700; }
QLabel#Note { color: @danger@; font-size: 13px; }
/* the panels (the kit: ``.panel``): a green that darkens from the top left to the bottom right, the kit's edge, corners
   of 8 */
QFrame#Panel, QFrame#LogPanel { background: __PANEL_PICTURE__; border: 1px solid @border@; border-radius: 8px; }
QFrame#Console { background: __PANEL_PICTURE__; border: 1px solid @border@; border-radius: 10px; }
QFrame#TopBar { background: #0e2823; border: 1px solid @border@; border-radius: 8px; }
QFrame#Overlay { background-color: #e60e2823; }
/* the keys (the kit: ``button``): the raised panel, corners of 6; the one that is on is gold as the key that confirms
   (``button[aria-pressed=true]``), and one that cannot be pressed is the same key seen at 55 % (its words and its edge
   are that share of theirs over the panel: the kit's ink and its dim edge so mixed) */
QPushButton { background: @card@; color: @text@; border: 1px solid @border@; border-radius: 6px;
              padding: 5px 14px; min-height: 19px; }
QPushButton:hover { background: @hover@; border-color: @highlight@; }
QPushButton:pressed { background: @pressed@; }
QPushButton:disabled { color: #909276; border-color: #3b412f; background: @card@; }
QPushButton:checked { background: __PRIMARY_PICTURE__; border-color: @highlight@; color: @on_primary@; font-weight: 700; }
QPushButton:focus { border-color: @highlight@; }
QPushButton#Primary { background: __PRIMARY_PICTURE__; border-color: @highlight@; color: @on_primary@; font-weight: 700;
                      padding: 7px 26px; }
QPushButton#Primary:hover { background: __PRIMARY_HOVER_PICTURE__; border-color: @highlight@; }
QPushButton#Primary:pressed { background: __PRIMARY_PRESSED_PICTURE__; border-color: @highlight@; }
QPushButton#Primary:disabled { color: #909276; border-color: #3b412f; background: @card@; }
QPushButton#Danger { color: #e2a18e; border-color: #855b4d; }
QPushButton#Danger:hover { background: #3a2a26; border-color: @danger@; }
QPushButton#Danger:checked, QPushButton#Danger[arming="true"] { background: @danger@; color: #ffffff;
                                                                border-color: @danger@; }
QPushButton#Speed, QPushButton#Log { padding: 4px 9px; min-width: 30px; }
QPushButton#Pass { color: @muted@; }
QPushButton#Skill { color: @highlight@; border-color: @accent_dim@; padding: 4px 6px; }
QFrame#AnswerKeys QPushButton { padding: 7px 6px; }
/* the keys that answer are one under the other (ui/action_bar.py, AnswerKeys): each as tall as the key that confirms,
   and its words in the middle of the key's width (直接看结局, five, fit in the 96 of the box) */
QPushButton#Skill:hover { background: @hover@; border-color: @highlight@; }
QPushButton#Skill:disabled { color: @disabled@; border-color: @border@; background: transparent; }
QPushButton#Skill:checked { background: __PRIMARY_PICTURE__; border-color: @highlight@; color: @on_primary@; }
QLabel#SkillTag { color: @muted@; background: @card@; border: 1px solid @border@; border-radius: 6px; font-size: 12px; }
QPushButton#Option { padding: 4px 10px; text-align: left; }
QPushButton#Pack { padding: 5px 8px; font-size: 12px; }     /* the keys of the packs: six in one line of the set-up */
/* the screen of the pick of heroes (ui/draft.py): the row of the candidates scrolls where a lord's eight do not fit */
QScrollArea#DraftScroll { background: transparent; border: none; }
QWidget#DraftHolder { background: transparent; }
/* the codex (ui/codex.py): the lines of the entry shown; the keys of the groups of a tab are the keys of the packs, and an
   entry is a small key -- the colour of a hero's kingdom along the left of it is the page's to set */
QPushButton#CodexEntry { padding: 5px 9px; font-size: 12px; }
QTextBrowser#Codex { background: transparent; border: none; padding: 2px 6px 2px 0; font-size: 13px; }
QComboBox { background: @card@; color: @text@; border: 1px solid @border@; border-radius: 6px; padding: 4px 10px;
            min-height: 22px; }
QComboBox:hover { border-color: @highlight@; }
QComboBox:disabled { color: @disabled@; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView { background: @surface@; color: @text@; border: 1px solid @border@;
                              selection-background-color: @selected@; selection-color: @on_primary@; outline: 0; }
QLineEdit { background: @card@; color: @text@; border: 1px solid @border@; border-radius: 6px; padding: 4px 10px;
            min-height: 20px; }
QLineEdit:disabled { color: @disabled@; }
/* the log (ui/panels.py writes its lines as rich text): 13 px, as the kit's */
QTextBrowser#Log { background: transparent; border: none; padding: 2px 4px 4px 6px; font-size: 13px; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: @edge_dim@; border-radius: 4px; min-height: 24px; }
QScrollBar::handle:vertical:hover { background: @border@; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 8px; margin: 2px; }
QScrollBar::handle:horizontal { background: @edge_dim@; border-radius: 4px; min-width: 24px; }
QScrollBar::handle:horizontal:hover { background: @border@; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }
QToolTip { background: @tooltip@; color: @text@; border: 1px solid @border@; padding: 5px 7px; font-size: 12px; }
"""

FRAMED = """
QPushButton[key] { background: transparent; border-color: transparent; }
QPushButton[key]:hover { background: transparent; border-color: transparent; }
QPushButton[key]:pressed { background: transparent; border-color: transparent; }
QPushButton[key]:focus { border-color: transparent; }
QPushButton[key]:disabled { background: transparent; border-color: transparent; color: @disabled@; }
QPushButton#Primary[key], QPushButton#Primary[key]:hover, QPushButton#Primary[key]:pressed { background: transparent;
                      border-color: transparent; color: #ffffff; }
QPushButton#Primary[key]:disabled { background: transparent; border-color: transparent; color: @disabled@; }
"""
"""The keys when the theme has frames for them: the frame is painted by the key (``ui/action_bar.Key``), and the
stylesheet leaves the background to it.  Everything else about the keys -- their padding, their sizes, the colours of
their words -- is as without a frame."""

NAMED = """
QPushButton[key] { font-family: __NAMES__; }
"""
"""The words of the keys in the font of the theme, when it has one."""


def paint(text: str) -> str:
    """``@name@`` in ``text`` becomes the colour ``name`` of the tokens, and ``__NAME_PICTURE__`` the gradient ``name``
    of ``PICTURE``."""
    text = re.sub(r"@([a-z_]+)@", lambda found: TOKENS[found.group(1)], text)
    return re.sub(r"__([A-Z_]+)_PICTURE__", lambda found: PICTURE[found.group(1).lower()], text)


def stylesheet(family: str | None = None, framed: bool = False) -> str:
    """The stylesheet of the page control.  ``framed``: the theme has frames for its keys (``FRAMED``).  ``family``:
    the family Qt gives the font of the theme, when it has one: the keys are written in it (``NAMED``)."""
    style = STYLE + (FRAMED if framed else "")
    if family is not None:
        style += NAMED.replace("__NAMES__", NAMES.replace("__DISPLAY__", '"' + family.replace('"', "") + '"'))
    return paint(style).replace("__FONT__", FONT)
