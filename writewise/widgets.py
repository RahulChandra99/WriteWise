"""WriteWise user interface (Qt): floating pill toolbar, result / practice / explain cards,
dashboard, settings, lessons, toasts and the selection bubble."""
import difflib
import html
import re
import sys

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import (QColor, QCursor, QGuiApplication, QKeySequence, QPainter, QPainterPath, QPen,
                           QShortcut, QTextCharFormat, QTextCursor)
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFrame, QGraphicsDropShadowEffect, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea, QSizePolicy,
                               QTextEdit, QVBoxLayout, QWidget)

from . import platform_io as pio
from .theme import THEME_ORDER, THEMES, TYPE_COLORS, resolve

MOD = "⌘" if pio.IS_MAC else "Ctrl+"


# ====================================================================== helpers
def label(text="", role=None, wrap=True, selectable=False):
    l = QLabel(text)
    l.setWordWrap(wrap)
    if role:
        l.setProperty("role", role)
    if selectable:
        l.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return l


def button(text, slot, kind=None, tip=None):
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    if kind:
        b.setProperty("kind", kind)
    if tip:
        b.setToolTip(tip)
    b.clicked.connect(slot)
    return b


def hline():
    f = QFrame()
    f.setProperty("role", "line")
    return f


def clear_layout(layout):
    while layout.count():
        it = layout.takeAt(0)
        if it.widget():
            it.widget().deleteLater()
        elif it.layout():
            clear_layout(it.layout())


def screen_rect_at(pt):
    s = QGuiApplication.screenAt(pt) or QGuiApplication.primaryScreen()
    return s.availableGeometry()


def bring_to_front(w):
    w.show()
    w.raise_()
    w.activateWindow()
    if pio.IS_WIN:
        pio.focus(int(w.winId()))
    elif pio.IS_MAC:
        try:
            from AppKit import NSApp
            NSApp.activateIgnoringOtherApps_(True)
        except Exception:
            pass


# ====================================================================== floating base
class Floating(QWidget):
    """Frameless rounded card that floats above other apps. Drag it from any empty area."""
    MARGIN = 14

    def __init__(self, app, obj="Card", focusable=True, width=None):
        flags = Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        if not focusable:
            flags |= Qt.WindowDoesNotAcceptFocus
        super().__init__(None, flags)
        self.app = app
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        if not focusable:
            self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("WriteWise")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(self.MARGIN, self.MARGIN, self.MARGIN, self.MARGIN + 4)
        self.card = QWidget()
        self.card.setObjectName(obj)
        self.card.setAttribute(Qt.WA_StyledBackground)
        sh = QGraphicsDropShadowEffect(self.card)
        sh.setBlurRadius(28)
        sh.setOffset(0, 6)
        sh.setColor(QColor(0, 0, 0, 110 if app.theme["dark"] else 45))
        self.card.setGraphicsEffect(sh)
        outer.addWidget(self.card)
        self.body = QVBoxLayout(self.card)
        self.body.setContentsMargins(16, 14, 16, 14)
        self.body.setSpacing(10)
        if width:
            self.card.setFixedWidth(width)
        self._drag = None
        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self.close)

    def place(self, pt, below=True):
        self.adjustSize()
        r = screen_rect_at(pt)
        w, h = self.width(), self.height()
        x = pt.x() - w // 2
        y = pt.y() + 8 if below else pt.y() - h - 8
        if y + h > r.bottom():
            y = pt.y() - h - 8
        x = max(r.left() + 4, min(x, r.right() - w - 4))
        y = max(r.top() + 4, min(y, r.bottom() - h - 4))
        self.move(x, y)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        self._drag = None

    def header(self, title, right=None):
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(label(title, "h2", wrap=False))
        row.addStretch(1)
        if right is not None:
            row.addWidget(right)
        row.addWidget(button("✕", self.close, "link", "Close (Esc)"))
        self.body.addLayout(row)


# ====================================================================== pill toolbar
PILL_ACTIONS = [("fix", "Fix"), ("improve", "Improve"), ("polite", "Polite"), ("reply", "Reply")]
MORE_ACTIONS = [("casual", "Friendly tone"), ("shorten", "Shorter"), ("practice", "Fix it myself"),
                ("explain", "Explain this")]


class Pill(Floating):
    def __init__(self, app, text, handle, pt):
        super().__init__(app, "Pill")
        self.text, self.handle, self.pt = text, handle, pt
        self.body.setContentsMargins(5, 5, 5, 5)
        self.row = QHBoxLayout()
        self.row.setSpacing(2)
        self.body.addLayout(self.row)
        self._menu_open = False
        self._busy = False
        self._build_buttons()
        for i, (key, _) in enumerate(PILL_ACTIONS, 1):
            QShortcut(QKeySequence(str(i)), self, activated=lambda k=key: self.pick(k))
        self.place(pt)
        bring_to_front(self)

    def _build_buttons(self):
        clear_layout(self.row)
        for i, (key, name) in enumerate(PILL_ACTIONS, 1):
            b = button(name, lambda _=False, k=key: self.pick(k), "pill-active" if i == 1 else None, f"Press {i}")
            self.row.addWidget(b)
        more = button("•••", self.more, None, "More")
        self.row.addWidget(more)
        self.more_btn = more

    def more(self):
        m = QMenu(self)
        for key, name in MORE_ACTIONS:
            m.addAction(name, lambda k=key: self.pick(k))
        m.addSeparator()
        m.addAction("Custom instruction…", self.custom)
        self._menu_open = True
        m.exec(self.more_btn.mapToGlobal(QPoint(0, self.more_btn.height() + 4)))
        self._menu_open = False

    def custom(self):
        clear_layout(self.row)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("Translate to Hindi, sound more confident…")
        self.edit.setMinimumWidth(300)
        self.edit.setStyleSheet("border-radius: 16px; padding: 6px 12px;")
        self.edit.returnPressed.connect(lambda: self.edit.text().strip() and self.pick("custom", self.edit.text().strip()))
        self.row.addWidget(self.edit)
        self.adjustSize()
        self.edit.setFocus()

    def pick(self, key, extra=""):
        if self._busy:
            return
        self._busy = True
        self.app.run_action(key, self.text, self.handle, extra, pt=self.pt, pill=self)

    def loading(self, msg="Thinking"):
        if getattr(self, "timer", None):
            self.timer.stop()
        clear_layout(self.row)
        self._dots = 0
        self._msg = msg
        self.lbl = label(msg, "muted", wrap=False)
        self.lbl.setContentsMargins(14, 6, 14, 6)
        self.row.addWidget(self.lbl)
        self.adjustSize()
        self.timer = QTimer(self, interval=350, timeout=self._tick)
        self.timer.start()

    def _tick(self):
        self._dots = (self._dots + 1) % 4
        self.lbl.setText(self._msg + "." * self._dots)

    def event(self, e):
        if e.type() == QEvent.WindowDeactivate and not self._busy:
            QTimer.singleShot(250, self._close_if_inactive)
        return super().event(e)

    def _close_if_inactive(self):
        try:
            if not self.isActiveWindow() and not self._menu_open and not self._busy:
                self.close()
        except RuntimeError:
            pass


class Loading(Pill):
    """A pill that only shows progress (used by the instant-fix hotkey)."""

    def __init__(self, app, pt, msg="Thinking"):
        Floating.__init__(self, app, "Pill", focusable=False)
        self.pt = pt
        self.body.setContentsMargins(5, 5, 5, 5)
        self.row = QHBoxLayout()
        self.body.addLayout(self.row)
        self._busy = True
        self._menu_open = False
        self.loading(msg)
        self.place(pt)
        self.show()


# ====================================================================== diff helpers
TOKEN = re.compile(r"\s+|\w+|[^\w\s]")


def diff_html(a, b, t):
    ta, tb = TOKEN.findall(a), TOKEN.findall(b)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, ta, tb, autojunk=False).get_opcodes():
        seg = html.escape("".join(tb[j1:j2]))
        if op == "equal" or not seg:
            out.append(seg)
        else:
            out.append(f'<span style="background:{t["add"]}; color:{t["add_text"]};">{seg}</span>')
    return f'<div style="white-space: pre-wrap;">{"".join(out)}</div>'


def editor(text_or_html, t, rich=False, min_h=70, max_h=220):
    e = QTextEdit()
    e.setAcceptRichText(False)
    if rich:
        e.setHtml(text_or_html)
    else:
        e.setPlainText(text_or_html)
    doc_h = int(e.document().size().height()) + 24
    e.setFixedHeight(max(min_h, min(max_h, doc_h)))
    return e


def change_row(c, show_answer=True, muted="#888"):
    f = QFrame()
    f.setProperty("role", "row")
    v = QVBoxLayout(f)
    v.setContentsMargins(12, 9, 12, 9)
    v.setSpacing(3)
    dot = TYPE_COLORS.get(c.get("type"), "#888")
    top = QLabel(f'<span style="color:{dot}">●</span>&nbsp; <b>{html.escape(c.get("rule", ""))}</b>'
                 f'&nbsp;&nbsp;<span style="color:{muted}">{html.escape(c.get("type", ""))}</span>')
    top.setTextFormat(Qt.RichText)
    v.addWidget(top)
    if show_answer:
        pair = QLabel(f'<s>{html.escape(c.get("original", ""))}</s>&nbsp; → &nbsp;<b>{html.escape(c.get("suggestion", ""))}</b>')
        pair.setTextFormat(Qt.RichText)
        pair.setWordWrap(True)
        v.addWidget(pair)
        v.addWidget(label(c.get("explanation", ""), "muted"))
    else:
        v.addWidget(label(f'“{c.get("original", "")}”', "warn"))
        v.addWidget(label("Hint: " + c.get("hint", ""), "muted"))
    return f


def scroll_of(widget, max_h=260):
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sa.setWidget(widget)
    widget.adjustSize()
    sa.setFixedHeight(min(max_h, widget.sizeHint().height() + 4))
    return sa


# ====================================================================== result card
class ResultCard(Floating):
    TITLES = {"fix": "Fixed", "improve": "Improved", "polite": "Polite", "casual": "Friendly",
              "shorten": "Shorter", "reply": "Suggested reply", "custom": "Result"}

    def __init__(self, app, action, original, res, handle, pt):
        super().__init__(app, width=480)
        self.action, self.original, self.res, self.handle = action, original, res, handle
        t = app.theme
        changes = res.get("changes", [])
        n = len(changes)
        title = self.TITLES.get(action, "Result")
        if action != "reply":
            title += f"  ·  {n} change{'s' if n != 1 else ''}" if n else "  ·  looks good"
        score = None
        if action != "reply" and res.get("score"):
            sc = res["score"]
            score = label(f"{sc}/100", "good" if sc >= 85 else "warn" if sc >= 60 else "bad", wrap=False)
            score.setToolTip("Score of your original text")
        self.header(title, score)

        if action == "reply":
            self.out = editor(res["result"], t, min_h=90)
        else:
            self.out = editor(diff_html(original, res["result"], t), t, rich=True)
        self.out.setToolTip("You can edit this before using it")
        self.body.addWidget(self.out)

        if changes:
            self.why_btn = button(f"Why? ({n})", self.toggle_why, "link")
            self.why_btn.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
            self.body.addWidget(self.why_btn, alignment=Qt.AlignLeft)
            inner = QWidget()
            lv = QVBoxLayout(inner)
            lv.setContentsMargins(0, 0, 6, 0)
            lv.setSpacing(6)
            for c in changes:
                lv.addWidget(change_row(c, muted=t['muted']))
            self.why = scroll_of(inner)
            self.why.hide()
            self.body.addWidget(self.why)
        if res.get("tip"):
            self.body.addWidget(label("💡 " + res["tip"], "muted"))

        bar = QHBoxLayout()
        bar.setSpacing(6)
        if action == "reply":
            bar.addStretch(1)
            bar.addWidget(button("Copy reply", self.copy_close, "primary", "Enter"))
            QShortcut(QKeySequence(Qt.Key_Return), self, activated=self.copy_close)
        else:
            if changes:
                bar.addWidget(button("Try it myself", self.practice, "secondary"))
            bar.addStretch(1)
            bar.addWidget(button("Copy", self.copy, "link"))
            bar.addWidget(button("Replace", self.replace, "primary", f"{MOD}Enter"))
            QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.replace)
        self.body.addLayout(bar)
        self.place(pt)
        bring_to_front(self)
        if app.cfg["show_why"] and changes:
            self.toggle_why()

    def toggle_why(self):
        vis = not self.why.isVisible()
        self.why.setVisible(vis)
        self.why_btn.setText(("Hide why" if vis else f"Why? ({len(self.res['changes'])})"))
        self.adjustSize()

    def text(self):
        return self.out.toPlainText()

    def replace(self):
        t = self.text()
        self.close()
        self.app.paste(self.handle, t)

    def copy(self):
        QApplication.clipboard().setText(self.text())
        self.app.toast("Copied")

    def copy_close(self):
        self.copy()
        self.close()

    def practice(self):
        pt = self.pos() + QPoint(self.width() // 2, 0)
        self.close()
        PracticeCard(self.app, self.original, self.res, self.handle, pt, below=True)


# ====================================================================== practice card
class PracticeCard(Floating):
    """Shows where the problems are, with hints. You write the fix yourself."""

    def __init__(self, app, original, res, handle, pt, below=True):
        super().__init__(app, width=500)
        self.original, self.res, self.handle = original, res, handle
        self.issues = list(res.get("changes", []))
        self.title = label("", "h2", wrap=False)
        row = QHBoxLayout()
        row.addWidget(self.title)
        row.addStretch(1)
        row.addWidget(button("✕", self.close, "link", "Close (Esc)"))
        self.body.addLayout(row)
        if not self.issues:
            self.title.setText("Nothing to fix")
            self.body.addWidget(label("No mistakes found in this text. Nice writing.", "good"))
            self.place(pt)
            bring_to_front(self)
            return
        self.body.addWidget(label("Problems are underlined. Edit the text, then check.", "muted"))
        self.edit = QTextEdit()
        self.edit.setAcceptRichText(False)
        self.edit.setPlainText(original)
        self.edit.setFixedHeight(max(80, min(200, int(self.edit.document().size().height()) + 30)))
        self.body.addWidget(self.edit)
        self.feedback = label("", None)
        self.feedback.hide()
        self.body.addWidget(self.feedback)
        self.hints_w = QWidget()
        self.hints = QVBoxLayout(self.hints_w)
        self.hints.setContentsMargins(0, 0, 6, 0)
        self.hints.setSpacing(6)
        self.hint_scroll = QScrollArea()
        self.hint_scroll.setWidgetResizable(True)
        self.hint_scroll.setFrameShape(QFrame.NoFrame)
        self.hint_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.hint_scroll.setWidget(self.hints_w)
        self.body.addWidget(self.hint_scroll)
        bar = QHBoxLayout()
        bar.addWidget(button("Show answers", lambda: self.render(True), "link"))
        bar.addStretch(1)
        bar.addWidget(button("Use mine", self.use, "secondary"))
        self.check_btn = button("Check", self.check, "primary", f"{MOD}Enter")
        bar.addWidget(self.check_btn)
        self.body.addLayout(bar)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.check)
        self.render()
        self.place(pt, below)
        bring_to_front(self)
        self.edit.setFocus()

    def render(self, answers=False):
        t = self.app.theme
        n = len(self.issues)
        self.title.setText(f"Fix it yourself  ·  {n} to go" if n else "All fixed")
        clear_layout(self.hints)
        for c in self.issues:
            self.hints.addWidget(change_row(c, show_answer=answers, muted=t['muted']))
        self.hints_w.adjustSize()
        self.hint_scroll.setFixedHeight(min(240, self.hints_w.sizeHint().height() + 4) if n else 0)
        # underline the problem spans
        cur = QTextCursor(self.edit.document())
        cur.select(QTextCursor.Document)
        cur.setCharFormat(QTextCharFormat())
        fmt = QTextCharFormat()
        fmt.setUnderlineStyle(QTextCharFormat.WaveUnderline)
        fmt.setUnderlineColor(QColor(t["warn"]))
        fmt.setBackground(QColor(t["warn_bg"]))
        for c in self.issues:
            o = c.get("original", "")
            if o:
                found = self.edit.document().find(o)
                if not found.isNull():
                    found.mergeCharFormat(fmt)
        self.adjustSize()

    def check(self):
        attempt = self.edit.toPlainText()
        self.check_btn.setText("Checking…")
        self.check_btn.setEnabled(False)

        def done(r):
            try:
                self.check_btn.setText("Check")
                self.check_btn.setEnabled(True)
            except RuntimeError:
                return
            head = {"perfect": "Perfect.", "almost": "Almost there.", "keep_trying": "Keep going."}[r["verdict"]]
            role = {"perfect": "good", "almost": "warn"}.get(r["verdict"], "bad")
            fixed = (" You fixed: " + ", ".join(r["fixed"]) + ".") if r["fixed"] else ""
            self.feedback.setText(f"<b>{head}</b> {r['score']}/100.{html.escape(fixed)}<br>{html.escape(r['feedback'])}")
            self.feedback.setTextFormat(Qt.RichText)
            self.feedback.setProperty("role", role)
            self.feedback.style().unpolish(self.feedback)
            self.feedback.style().polish(self.feedback)
            self.feedback.show()
            self.issues = r["remaining"]
            self.render()
            self.app.progress.record_practice(r["score"], r["verdict"])

        def err(e):
            try:
                self.check_btn.setText("Check")
                self.check_btn.setEnabled(True)
            except RuntimeError:
                pass
            self.app.error(str(e))

        self.app.run_async(lambda: self.app.coach.check_attempt(self.original, attempt, self.issues), done, err)

    def use(self):
        t = self.edit.toPlainText()
        self.close()
        self.app.paste(self.handle, t)


# ====================================================================== explain card
class ExplainCard(Floating):
    def __init__(self, app, r, pt):
        super().__init__(app, width=480)
        self.header("Explained")
        inner = QWidget()
        v = QVBoxLayout(inner)
        v.setContentsMargins(0, 0, 6, 0)
        v.setSpacing(8)
        v.addWidget(label(r["meaning"], selectable=True))
        v.addWidget(label("Tone · " + r["tone"], "muted"))
        if r["vocabulary"]:
            v.addWidget(hline())
            for w in r["vocabulary"]:
                l = QLabel(f'<b>{html.escape(w["word"])}</b> — {html.escape(w["meaning"])}'
                           f'<br><span style="color:{app.theme['muted']}"><i>{html.escape(w["example"])}</i></span>')
                l.setWordWrap(True)
                l.setTextFormat(Qt.RichText)
                v.addWidget(l)
        if r["grammar_notes"]:
            v.addWidget(hline())
            for g in r["grammar_notes"]:
                v.addWidget(label("· " + g, "muted"))
        v.addWidget(label("💡 " + r["tip"], "muted"))
        self.body.addWidget(scroll_of(inner, 380))
        self.place(pt)
        bring_to_front(self)


# ====================================================================== regular windows
class Window(QWidget):
    def __init__(self, app, title, w, h):
        super().__init__(None, Qt.Window)
        self.app = app
        self.setObjectName("Window")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle(f"WriteWise · {title}")
        self.setWindowIcon(app.icon)
        self.resize(w, h)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(28, 24, 28, 20)
        self.body.setSpacing(12)
        self.scroll.setWidget(inner)
        outer.addWidget(self.scroll)
        self.footer = QHBoxLayout()
        self.footer.setContentsMargins(28, 8, 28, 18)
        outer.addLayout(self.footer)
        QShortcut(QKeySequence(Qt.Key_Escape), self, activated=self.close)

    def open(self):
        r = screen_rect_at(QCursor.pos())
        self.move(r.center() - self.rect().center())
        bring_to_front(self)
        return self


class Sparkline(QWidget):
    def __init__(self, values, color, parent=None):
        super().__init__(parent)
        self.values, self.color = values, color
        self.setFixedHeight(56)

    def paintEvent(self, e):
        if len(self.values) < 2:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        step = w / (len(self.values) - 1)
        path = QPainterPath()
        for i, v in enumerate(self.values):
            pt = (i * step, h - 6 - (h - 12) * v / 100)
            path.moveTo(*pt) if i == 0 else path.lineTo(*pt)
        p.setPen(QPen(QColor(self.color), 2))
        p.drawPath(path)


class Dashboard(Window):
    def __init__(self, app):
        super().__init__(app, "Progress", 620, 680)
        p, cfg, t = app.progress, app.cfg, app.theme
        b = self.body
        b.addWidget(label("Your writing", "title"))
        b.addWidget(label(f"Select text anywhere · {cfg['hotkey_menu']} or "
                          f"{'Option' if pio.IS_MAC else 'Ctrl'} + right-click", "muted"))
        tot = p.totals()
        stats = QHBoxLayout()
        stats.setSpacing(24)
        for val, lab in ((p.streak(), "day streak"), (tot["texts"], "texts"), (tot["mistakes"], "lessons"),
                         (tot["self_fixed"], "fixed yourself"), (tot["autocorrects"], "typos caught")):
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(label(str(val), "stat", wrap=False))
            col.addWidget(label(lab, "muted", wrap=False))
            stats.addLayout(col)
        stats.addStretch(1)
        b.addLayout(stats)
        b.addWidget(hline())
        b.addWidget(label("Tip of the day", "h2"))
        b.addWidget(label(p.tip_of_day(), "muted"))

        types = p.by_type()
        if types:
            b.addWidget(hline())
            b.addWidget(label("Mistakes by type", "h2"))
            top = max(types.values())
            grid = QGridLayout()
            grid.setHorizontalSpacing(12)
            grid.setVerticalSpacing(6)
            for i, (typ, n) in enumerate(types.most_common()):
                grid.addWidget(label(typ, "muted", wrap=False), i, 0)
                bar = QFrame()
                bar.setFixedHeight(8)
                bar.setFixedWidth(max(6, int(360 * n / top)))
                bar.setStyleSheet(f"background:{TYPE_COLORS.get(typ, t['accent'])}; border-radius:4px;")
                grid.addWidget(bar, i, 1, alignment=Qt.AlignLeft | Qt.AlignVCenter)
                grid.addWidget(label(str(n), "muted", wrap=False), i, 2)
            grid.setColumnStretch(1, 1)
            b.addLayout(grid)
        rules = p.top_rules()
        if rules:
            b.addWidget(label("Focus on", "h2"))
            for r, n in rules:
                b.addWidget(label(f"{r}  ·  {n}×", "muted"))
        trend = p.score_trend()
        if len(trend) >= 2:
            b.addWidget(label(f"Recent scores  ·  latest {trend[-1]}", "h2"))
            b.addWidget(Sparkline(trend, t["accent"]))
        typos = p.top_typos()
        if typos:
            b.addWidget(label("Words you often mistype", "h2"))
            b.addWidget(label("   ".join(f"{w} ({n}×)" for w, n in typos), "muted"))
        if not types:
            b.addWidget(hline())
            b.addWidget(label("No data yet. Select some text in any app and pick Fix to start learning.", "muted"))
        b.addStretch(1)
        self.footer.addWidget(button("Settings", lambda: (self.close(), app.open_settings()), "link"))
        self.footer.addStretch(1)
        self.footer.addWidget(button("Teach me my weakest area", self.lesson, "primary"))
        self.open()

    def lesson(self):
        weak = self.app.progress.weak_areas() or [{"type": "general", "rule": "Common English mistakes",
                                                    "count": 0, "example": ""}]
        self.app.toast("Preparing your lesson…")
        self.app.run_async(lambda: self.app.coach.lesson(weak), lambda r: LessonWindow(self.app, r),
                           lambda e: self.app.error(str(e)))


class LessonWindow(Window):
    def __init__(self, app, r):
        super().__init__(app, "Lesson", 600, 660)
        b = self.body
        b.addWidget(label(r["title"], "title"))
        b.addWidget(label(r["explanation"], selectable=True))
        b.addWidget(hline())
        for ex in r["examples"]:
            l = QLabel(f'<span style="color:{app.theme["bad"]}">✗</span> {html.escape(ex["wrong"])}<br>'
                       f'<span style="color:{app.theme["good"]}">✓</span> {html.escape(ex["right"])}')
            l.setTextFormat(Qt.RichText)
            l.setWordWrap(True)
            b.addWidget(l)
        b.addWidget(hline())
        b.addWidget(label("Your turn", "h2"))
        for i, ex in enumerate(r["exercises"], 1):
            b.addWidget(label(f"{i}. {ex['prompt']}"))
            e = QLineEdit(ex["prompt"])
            res = label("", "muted")
            row = QHBoxLayout()
            row.addWidget(e, 1)
            row.addWidget(button("Check", lambda _=False, e=e, ex=ex, res=res: self.check(e, ex, res), "secondary"))
            row.addWidget(button("Answer", lambda _=False, ex=ex, res=res: res.setText("Answer: " + ex["answer"]), "link"))
            b.addLayout(row)
            b.addWidget(res)
        b.addStretch(1)
        self.open()

    @staticmethod
    def _norm(s):
        return re.sub(r"\s+", " ", s.strip().lower().rstrip(".!?"))

    def check(self, e, ex, res):
        ok = self._norm(e.text()) == self._norm(ex["answer"])
        res.setText("Correct." if ok else "Not quite. Look again, or reveal the answer.")
        res.setProperty("role", "good" if ok else "warn")
        res.style().unpolish(res)
        res.style().polish(res)
        if ok:
            self.app.progress.record_practice(100, "perfect")


class ThemeSwatch(QPushButton):
    def __init__(self, key):
        name = "System" if key == "system" else THEMES[key]["name"]
        super().__init__(name)
        self.key = key
        self.setCheckable(True)
        self.setProperty("kind", "swatch")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(QSize(120, 64))

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        keys = ["midnight", "snow"] if self.key == "system" else [self.key]
        x = self.width() - 14 - 18 * len(keys)
        for k in keys:
            th = THEMES[k]
            p.setPen(QPen(QColor(th["border"]), 1))
            p.setBrush(QColor(th["bg"]))
            p.drawEllipse(QRect(x, 12, 16, 16))
            p.setBrush(QColor(th["accent"]))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QRect(x + 4, 16, 8, 8))
            x += 18


class Settings(Window):
    def __init__(self, app, message=None):
        super().__init__(app, "Settings", 560, 720)
        cfg = app.cfg
        b = self.body
        b.addWidget(label("Settings", "title"))
        if message:
            b.addWidget(label(message, "warn"))
        self.fields = {}

        b.addWidget(label("Theme", "h2"))
        grid = QGridLayout()
        grid.setSpacing(8)
        self.swatches = []
        for i, key in enumerate(THEME_ORDER):
            s = ThemeSwatch(key)
            s.setChecked(cfg["theme"] == key)
            s.clicked.connect(lambda _=False, k=key: self.pick_theme(k))
            grid.addWidget(s, i // 3, i % 3)
            self.swatches.append(s)
        b.addLayout(grid)

        self.section("AI")
        self.text_field("api_key", "Anthropic API key", secret=True,
                        hint="From console.anthropic.com. Stored only on this computer.")
        self.combo("model", "Model", ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"], editable=True)
        self.combo("effort", "Speed vs. depth", ["low", "medium", "high"], hint="Low is fastest.")
        self.text_field("explain_language", "Explain things in")
        self.combo("level", "Your level", ["beginner", "intermediate", "advanced"])

        self.section("Learning")
        self.combo("autocorrect_mode", "Autocorrect while typing", ["off", "fix", "fix_notify", "coach"],
                   hint="fix: silent · fix_notify: fix and show me · coach: only hint, I fix it myself")
        self.check("learn_personal_typos", "Learn my personal typos")
        self.check("practice_first", "Instant fix starts in practice mode (hints before answers)")
        self.check("show_why", "Always show why things changed")

        self.section("Shortcuts")
        self.text_field("hotkey_menu", "Quick menu")
        self.text_field("hotkey_fix", "Instant fix")
        self.text_field("hotkey_dashboard", "Progress")
        self.text_field("hotkey_toggle_autocorrect", "Pause autocorrect")
        self.check("modifier_right_click", f"{'Option' if pio.IS_MAC else 'Ctrl'} + right-click opens the quick menu")
        self.check("selection_bubble", "Show a small button after selecting text with the mouse")

        self.section("System")
        self.check("start_with_windows", "Start at login")
        b.addStretch(1)
        self.footer.addStretch(1)
        self.footer.addWidget(button("Cancel", self.close, "link"))
        self.footer.addWidget(button("Save", self.save, "primary"))
        self.open()

    def section(self, name):
        self.body.addSpacing(6)
        self.body.addWidget(hline())
        self.body.addWidget(label(name, "h2"))

    def _row(self, text, widget, hint=None):
        row = QHBoxLayout()
        l = label(text, wrap=False)
        l.setFixedWidth(190)
        row.addWidget(l)
        row.addWidget(widget, 1)
        self.body.addLayout(row)
        if hint:
            h = label(hint, "muted")
            h.setContentsMargins(194, 0, 0, 0)
            self.body.addWidget(h)

    def text_field(self, key, text, secret=False, hint=None):
        e = QLineEdit(str(self.app.cfg[key] or ""))
        if secret:
            e.setEchoMode(QLineEdit.Password)
        self.fields[key] = e
        self._row(text, e, hint)

    def combo(self, key, text, values, editable=False, hint=None):
        c = QComboBox()
        c.setEditable(editable)
        c.addItems(values)
        c.setCurrentText(str(self.app.cfg[key]))
        self.fields[key] = c
        self._row(text, c, hint)

    def check(self, key, text):
        c = QCheckBox(text)
        c.setChecked(bool(self.app.cfg[key]))
        self.fields[key] = c
        self.body.addWidget(c)

    def pick_theme(self, key):
        for s in self.swatches:
            s.setChecked(s.key == key)
        self.app.cfg["theme"] = key
        self.app.apply_theme()  # live preview

    def save(self):
        cfg = self.app.cfg
        for k, w in self.fields.items():
            if isinstance(w, QCheckBox):
                cfg[k] = w.isChecked()
            elif isinstance(w, QComboBox):
                cfg[k] = w.currentText().strip()
            else:
                cfg[k] = w.text().strip()
        cfg.save()
        self.close()
        self.app.apply_settings()
        self.app.toast("Settings saved")


# ====================================================================== toast + bubble
class Toast(Floating):
    def __init__(self, app, text, role=None, ms=3000):
        super().__init__(app, "Toast", focusable=False)
        self.body.setContentsMargins(14, 10, 14, 10)
        l = label(text, role)
        l.setMaximumWidth(340)
        self.body.addWidget(l)
        self.adjustSize()
        r = QGuiApplication.primaryScreen().availableGeometry()
        stack = sum(t.height() for t in app.toasts)
        y = r.top() + 8 + stack if pio.IS_MAC else r.bottom() - self.height() - 8 - stack
        self.move(r.right() - self.width() - 8, y)
        app.toasts.append(self)
        self.destroyed.connect(lambda *_: app.toasts.remove(self) if self in app.toasts else None)
        self.show()
        QTimer.singleShot(ms, self.close)

    def mousePressEvent(self, e):
        self.close()


class Bubble(Floating):
    """A tiny button next to freshly selected text. Clicking it doesn't steal focus or the selection."""

    def __init__(self, app, pt):
        super().__init__(app, "Bubble", focusable=False)
        self.MARGIN = 6
        self.layout().setContentsMargins(6, 6, 6, 8)
        self.body.setContentsMargins(0, 0, 0, 0)
        b = QPushButton("✎")
        b.setCursor(Qt.PointingHandCursor)
        b.setFixedSize(28, 28)
        b.setStyleSheet(f"color:{app.theme['on_accent']}; font-size: 13pt; border-radius: 14px;")
        b.setToolTip("WriteWise")
        b.clicked.connect(self.go)
        self.body.addWidget(b)
        self.adjustSize()
        self.move(pt + QPoint(10, 12))
        self.show()
        QTimer.singleShot(2600, self.close)

    def go(self):
        self.close()
        self.app.trigger_menu_threaded()
