"""Prism AI: a floating panel beside your work that can see your screen when you allow it."""
import sys
import threading
import time
import traceback
from pathlib import Path

ERROR_LOG = Path(__file__).with_name("error.log")

try:
    from PySide6.QtCore import QEvent, QObject, QPropertyAnimation, Qt, QTimer, Signal
    from PySide6.QtGui import QColor, QFont
    from PySide6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QFrame,
                                   QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QLineEdit,
                                   QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget)

    import ask
    import gemini
    import capture
    import notes
    import privacy
    import settings
    import voice
    import winutil
    from widgets import Bubble, FlowLayout, Orb, PulseDot, TypingDots, icon
except Exception:  # the window cannot show this, so write it down for later
    ERROR_LOG.write_text(traceback.format_exc(), encoding="utf-8")
    raise

FOLLOW_MOUSE = 0              # first entry in the screen list


# "Start Prism AI (screenshot mode).bat" passes --screenshot-mode: the panel stays visible to
# screenshots, so you can take pictures of it for the README. Normal mode hides it from capture.
SCREENSHOT_MODE = "--screenshot-mode" in sys.argv
CLOUD = "Cloud"               # Google Gemini, needs a free API key in .env


def key_name(hotkey):
    """ctrl+space -> Ctrl+Space"""
    return "+".join(part.strip().capitalize() for part in hotkey.split("+"))

QUICK = [
    ("Explain this page", "Explain what this page is about in simple terms."),
    ("Summarise", "Summarise what is on my screen in 3 to 5 short bullet points."),
    ("Define a term", None),
    ("What am I looking at?", "What am I looking at? Describe it briefly."),
]

STYLE = """
* { font-family: 'Segoe UI', 'Inter', sans-serif; }
QFrame#panel { background: #12161b; border: 1px solid #262c33; border-radius: 20px; }
QWidget#header { border-bottom: 1px solid #20262c; }
QLabel { color: #e6e9ec; background: transparent; }
QLabel#title { font-size: 11pt; font-weight: 600; }
QLabel#subtitle { color: #9aa4ad; font-size: 8.5pt; }
QLabel#hint { color: #8b949d; font-size: 8pt; }
QFrame#logo { background: #0f766e; border-radius: 9px; }
QPushButton#iconButton { background: #1c2228; border: none; border-radius: 8px; }
QPushButton#iconButton:hover { background: #262e36; }
QPushButton#seg { background: transparent; color: #9aa4ad; border: none; border-radius: 7px;
  padding: 4px 9px; font-size: 8.5pt; font-weight: 600; }
QPushButton#seg:checked { background: #1f3b38; color: #ccfbf1; }
QFrame#segBox { background: #171c21; border: 1px solid #262c33; border-radius: 9px; }
QPushButton#share { background: transparent; color: #c5ccd3; border: 1px solid #2b323a; border-radius: 16px;
  padding: 6px 14px 6px 12px; font-weight: 600; font-size: 9.5pt; }
QPushButton#share:hover { border-color: #3a434c; }
QPushButton#share[on="true"] { background: #7f1d1d; color: #ffffff; border: none; padding-left: 30px; }
QComboBox { background: transparent; color: #c5ccd3; border: 1px solid #2b323a; border-radius: 16px;
  padding: 6px 12px; font-size: 9pt; }
QComboBox::drop-down { border: none; width: 18px; }
QComboBox QAbstractItemView { background: #1b2127; color: #e6e9ec; border: 1px solid #2b323a;
  selection-background-color: #0f766e; }
QScrollArea, QWidget#chatInner { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 6px; margin: 2px; }
QScrollBar::handle:vertical { background: #2b323a; border-radius: 3px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QFrame#mine { background: #0f766e; border-radius: 16px; border-bottom-right-radius: 4px; }
QFrame#theirs { background: #1b2127; border: 1px solid #252c33; border-radius: 16px;
  border-bottom-left-radius: 4px; }
QLabel#bubbleText { color: #eef1f3; font-size: 10pt; }
QLabel#bubbleNote { color: #9aa4ad; font-size: 8pt; }
QPushButton#mini { background: transparent; color: #9aa4ad; border: 1px solid #2b323a; border-radius: 7px;
  padding: 4px 9px; font-size: 8.5pt; }
QPushButton#mini:hover { color: #e6e9ec; border-color: #3a434c; }
QPushButton#chip { background: #161b20; color: #d3d9df; border: 1px solid #2b323a; border-radius: 14px;
  padding: 6px 11px; font-size: 8.5pt; }
QPushButton#chip:hover { border-color: #14b8a6; color: #ffffff; }
QFrame#inputBox { background: #1b2127; border: 1px solid #2b323a; border-radius: 14px; }
QLineEdit { background: transparent; border: none; color: #e6e9ec; font-size: 10pt; padding: 4px; }
QPushButton#send { background: #14b8a6; border: none; border-radius: 11px; }
QPushButton#send:hover { background: #2dd4bf; }
QPushButton#send[busy="true"] { background: #3a434c; }
QPushButton#mic { background: transparent; border: 1px solid #2b323a; border-radius: 11px; }
QPushButton#mic:hover { border-color: #14b8a6; }
QPushButton#mic[recording="true"] { background: #7f1d1d; border: none; }
"""


class Bridge(QObject):
    """Carries messages from background threads and hotkeys to the window safely."""
    piece = Signal(str)
    finished = Signal(float, float, bool)
    failed = Signal(str)
    status = Signal(str)
    toggle_window = Signal()
    toggle_share = Signal()
    explain_selection = Signal()
    toggle_voice = Signal()
    voice_text = Signal(str)
    voice_failed = Signal(str)


class Panel(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet(STYLE)
        self.setWindowTitle("Prism AI")
        self.resize(430, 700)

        self.bridge = Bridge()
        self.history = []          # (question, answer) pairs for follow-ups
        self.busy = False
        self.stop_requested = False
        self.sharing = False
        self.hidden_from_capture = False
        self.mode = "Fast"
        self.model = ask.MODELS[self.mode]
        self.current = None        # the answer bubble being written
        self.typing = None
        self.drag_from = None
        self.fade = None
        self.config = settings.load()
        self.last_other_window = 0   # the window you were using before this panel (for the privacy guard)
        self.saved_clipboard = ""
        self.release_wait = 0
        self.copy_tries = 0
        self.recording = False
        self.current_question = ""
        self.voice = voice.Voice(self.config["voice_model"]) if voice.AVAILABLE else None

        self.orb = Orb()
        self.orb.clicked.connect(self.expand)

        self.build()
        self.connect_bridge()
        self.update_share()
        self.add_bubble("Hi! Turn on **Share screen**, then ask me anything about what's on it. "
                        "I only look at your screen at the moment you ask.", mine=False)
        self.place()
        self.load_model(self.model)
        self.register_hotkeys()
        self.watch = QTimer(self, interval=400, timeout=self.track_foreground)
        self.watch.start()
        if self.voice:
            threading.Thread(target=self.preload_voice, daemon=True).start()

    # ---------- layout ----------
    def build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        panel = QFrame(objectName="panel")
        shadow = QGraphicsDropShadowEffect(blurRadius=28, xOffset=0, yOffset=8)
        shadow.setColor(QColor(0, 0, 0, 150))
        panel.setGraphicsEffect(shadow)
        outer.addWidget(panel)
        body = QVBoxLayout(panel)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        # Header: logo, title, Fast/Accurate, shrink, close. Drag the window from here.
        self.header = QWidget(objectName="header")
        self.header.setAttribute(Qt.WA_StyledBackground)
        self.header.installEventFilter(self)
        head = QHBoxLayout(self.header)
        head.setContentsMargins(14, 12, 12, 12)
        head.setSpacing(9)
        logo = QFrame(objectName="logo")
        logo.setFixedSize(30, 30)
        logo_layout = QHBoxLayout(logo)
        logo_layout.setContentsMargins(7, 7, 7, 7)
        logo_icon = QLabel()
        logo_icon.setPixmap(icon("prism", "#ffffff", 16).pixmap(16, 16))
        logo_layout.addWidget(logo_icon)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(QLabel("Prism AI", objectName="title"))
        self.subtitle = QLabel("Loading...", objectName="subtitle")
        names.addWidget(self.subtitle)
        seg_box = QFrame(objectName="segBox")
        seg = QHBoxLayout(seg_box)
        seg.setContentsMargins(3, 3, 3, 3)
        seg.setSpacing(2)
        self.mode_group = QButtonGroup(self)
        for name in list(ask.MODELS) + [CLOUD]:
            button = QPushButton(name, objectName="seg", checkable=True)
            button.setChecked(name == self.mode)
            button.setCursor(Qt.PointingHandCursor)
            button.setToolTip({"Fast": "Fast: quicker answers (local 3B model)",
                               "Accurate": "Accurate: better with small text and detail (local 7B model)",
                               CLOUD: "Cloud: Google Gemini, best for code and hard questions. "
                                      "Needs a free API key; your question and screen picture go to Google."
                               }[name])
            self.mode_group.addButton(button)
            seg.addWidget(button)
        self.mode_group.buttonClicked.connect(lambda b: self.switch_mode(b.text()))
        collapse = self.icon_button("minus", "Shrink to bubble", self.collapse)
        close = self.icon_button("close", "Close Prism AI", self.quit)
        head.addWidget(logo)
        head.addLayout(names, 1)
        head.addWidget(seg_box)
        head.addWidget(collapse)
        head.addWidget(close)
        body.addWidget(self.header)

        # Sharing row
        share_row = QHBoxLayout()
        share_row.setContentsMargins(14, 12, 14, 6)
        share_row.setSpacing(8)
        self.share_button = QPushButton(objectName="share")
        self.share_button.setCursor(Qt.PointingHandCursor)
        self.share_button.clicked.connect(self.toggle_share)
        self.pulse = PulseDot(16)
        self.pulse.setParent(self.share_button)
        self.pulse.move(10, 8)
        self.screen_box = QComboBox()
        self.screen_box.setCursor(Qt.PointingHandCursor)
        self.screen_box.addItem("Follow my mouse")
        for number, width, height in capture.list_monitors():
            self.screen_box.addItem(f"Screen {number}  ·  {width}×{height}", number)
        share_row.addWidget(self.share_button)
        share_row.addWidget(self.screen_box)
        share_row.addStretch()
        body.addLayout(share_row)

        # Chat
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget(objectName="chatInner")
        self.chat = QVBoxLayout(inner)
        self.chat.setContentsMargins(14, 8, 10, 8)
        self.chat.setSpacing(12)
        self.chat.addStretch()
        self.scroll.setWidget(inner)
        self.scroll.verticalScrollBar().rangeChanged.connect(
            lambda _min, maximum: self.scroll.verticalScrollBar().setValue(maximum))
        body.addWidget(self.scroll, 1)

        # Quick questions
        chips = QWidget()
        flow = FlowLayout(chips, spacing=6)
        flow.setContentsMargins(14, 6, 14, 8)
        for label, prompt in QUICK:
            chip = QPushButton(label, objectName="chip")
            chip.setCursor(Qt.PointingHandCursor)
            chip.clicked.connect(lambda _=False, p=prompt: self.quick(p))
            flow.addWidget(chip)
        body.addWidget(chips)

        # Input
        box = QFrame(objectName="inputBox")
        row = QHBoxLayout(box)
        row.setContentsMargins(12, 5, 5, 5)
        row.setSpacing(6)
        self.input = QLineEdit(placeholderText="Ask about your screen...")
        self.input.returnPressed.connect(self.send_typed)
        self.send_button = QPushButton(objectName="send")
        self.send_button.setFixedSize(40, 40)
        self.send_button.setCursor(Qt.PointingHandCursor)
        self.send_button.clicked.connect(self.send_or_stop)
        row.addWidget(self.input, 1)
        self.mic_button = QPushButton(objectName="mic")
        self.mic_button.setFixedSize(40, 40)
        self.mic_button.setCursor(Qt.PointingHandCursor)
        self.mic_button.setIcon(icon("mic", "#c5ccd3", 18))
        self.mic_button.setToolTip(f"Ask by voice ({key_name(self.config['hotkeys']['voice'])})")
        self.mic_button.setAccessibleName("Ask by voice")
        self.mic_button.clicked.connect(self.toggle_voice)
        self.mic_button.setVisible(voice.AVAILABLE)
        row.addWidget(self.mic_button)
        row.addWidget(self.send_button)
        holder = QVBoxLayout()
        holder.setContentsMargins(14, 0, 14, 6)
        holder.addWidget(box)
        body.addLayout(holder)
        keys = self.config["hotkeys"]
        parts = [f"{key_name(keys['panel'])} panel", f"{key_name(keys['explain'])} explain selection"]
        if keys.get("share"):
            parts.append(f"{key_name(keys['share'])} share")
        if voice.AVAILABLE:
            parts.append(f"{key_name(keys['voice'])} voice")
        hint = QLabel("   ·   ".join(parts), objectName="hint")
        hint.setWordWrap(True)
        hint.setContentsMargins(16, 0, 16, 12)
        body.addWidget(hint)
        self.set_busy(False)

    def icon_button(self, name, tip, action):
        button = QPushButton(objectName="iconButton")
        button.setIcon(icon(name, "#c5ccd3", 16))
        button.setFixedSize(30, 30)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(action)
        return button

    def connect_bridge(self):
        self.bridge.piece.connect(self.add_piece)
        self.bridge.finished.connect(self.answer_done)
        self.bridge.failed.connect(self.answer_failed)
        self.bridge.status.connect(self.subtitle.setText)
        self.bridge.toggle_window.connect(self.toggle_window)
        self.bridge.toggle_share.connect(self.toggle_share)
        self.bridge.explain_selection.connect(self.start_explain)
        self.bridge.toggle_voice.connect(self.toggle_voice)
        self.bridge.voice_text.connect(self.voice_done)
        self.bridge.voice_failed.connect(self.voice_problem)

    def place(self):
        area = QApplication.primaryScreen().availableGeometry()
        self.move(area.right() - self.width() - 8, area.top() + 40)
        self.orb.move(area.right() - self.orb.width() - 8, area.center().y() - self.orb.height() // 2)

    def showEvent(self, event):
        super().showEvent(event)
        if SCREENSHOT_MODE:  # stay visible so README screenshots can show the panel
            return
        if not self.hidden_from_capture:
            self.hidden_from_capture = winutil.hide_from_capture(self.winId())
            winutil.hide_from_capture(self.orb.winId())

    # Drag the window by its header
    def eventFilter(self, watched, event):
        if watched is self.header:
            if event.type() == QEvent.MouseButtonPress and event.button() == Qt.LeftButton:
                self.drag_from = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                return True
            if event.type() == QEvent.MouseMove and self.drag_from is not None:
                self.move(event.globalPosition().toPoint() - self.drag_from)
                return True
            if event.type() == QEvent.MouseButtonRelease:
                self.drag_from = None
        return super().eventFilter(watched, event)

    # ---------- model ----------
    def load_model(self, model, unload=None):
        mode = self.mode
        self.subtitle.setText(f"{mode} · loading the model...")

        def work():
            started = time.perf_counter()
            try:
                if unload:
                    ask.unload(unload)
                ask.warm_up(model)
                self.bridge.status.emit(f"{mode} · ready (loaded in {time.perf_counter() - started:.0f} s)")
            except ask.AskError as problem:
                self.bridge.status.emit(str(problem))
        threading.Thread(target=work, daemon=True).start()

    def switch_mode(self, mode):
        if mode == self.mode:
            return
        self.mode = mode
        if mode == CLOUD:
            if gemini.api_key():
                self.subtitle.setText("Cloud · Gemini · questions and pictures go to Google")
            else:
                self.subtitle.setText("Cloud · needs a Gemini API key")
                self.add_bubble("**Cloud mode needs a free Gemini API key.**\n\n"
                                "1. Go to aistudio.google.com and sign in with Google.\n"
                                "2. Click *Get API key*, then *Create API key*, and copy it.\n"
                                "3. In the Prism AI folder, open `config.json` in Notepad and paste the key "
                                "between the quotes after `\"gemini_api_key\":`, then save.\n"
                                "4. Restart Prism AI.", mine=False)
            return
        old = self.model
        self.model = ask.MODELS[mode]
        if self.model == old:
            self.subtitle.setText(f"{mode} · ready")
        else:
            self.load_model(self.model, unload=old)  # only one local model in the graphics card at a time

    def register_hotkeys(self):
        try:
            import keyboard
            keys = self.config["hotkeys"]
            # suppress=True: while Prism AI runs, the other app does not also react to these keys
            keyboard.add_hotkey(keys["panel"], self.bridge.toggle_window.emit, suppress=True)
            if keys.get("share"):  # off by default: use the Share screen button
                keyboard.add_hotkey(keys["share"], self.bridge.toggle_share.emit, suppress=True)
            keyboard.add_hotkey(keys["explain"], self.bridge.explain_selection.emit, suppress=True)
            if voice.AVAILABLE:
                keyboard.add_hotkey(keys["voice"], self.bridge.toggle_voice.emit, suppress=True)
        except Exception as problem:  # the buttons still work without hotkeys
            self.subtitle.setText(f"Hotkeys unavailable: {problem}")

    # ---------- sharing and window ----------
    def toggle_share(self):
        self.sharing = not self.sharing
        self.update_share()

    def update_share(self):
        self.share_button.setText("Sharing screen" if self.sharing else "Share screen")
        self.share_button.setProperty("on", "true" if self.sharing else "false")
        self.share_button.style().unpolish(self.share_button)
        self.share_button.style().polish(self.share_button)
        self.pulse.setVisible(self.sharing)
        self.orb.set_sharing(self.sharing)

    def chosen_screen(self):
        if self.screen_box.currentIndex() == FOLLOW_MOUSE:
            return capture.monitor_at(*winutil.mouse_position())
        return self.screen_box.currentData()

    def collapse(self):
        self.hide()
        self.orb.show()

    def expand(self):
        self.orb.hide()
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()
        self.fade = QPropertyAnimation(self, b"windowOpacity")
        self.fade.setDuration(180)
        self.fade.setStartValue(0.0)
        self.fade.setEndValue(1.0)
        self.fade.start()

    def toggle_window(self):
        if self.isVisible():
            self.collapse()
        else:
            self.expand()

    def quit(self):
        ask.unload(self.model)
        QApplication.quit()

    # ---------- chat ----------
    def add_bubble(self, text, mine, note=""):
        bubble = Bubble(text, mine, note)
        bubble.copy_clicked.connect(lambda t: QApplication.clipboard().setText(t))
        bubble.simpler_clicked.connect(
            lambda: self.ask_model("Explain your last answer more simply, in two or three sentences.",
                                   use_screen=False))
        bubble.save_clicked.connect(self.save_note)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        if mine:
            row.addStretch()
        row.addWidget(bubble)
        if not mine:
            row.addStretch()
        self.chat.addLayout(row)
        return bubble

    def show_typing(self, on):
        if on and self.typing is None:
            self.typing = TypingDots()
            row = QHBoxLayout()
            row.addWidget(self.typing)
            row.addStretch()
            self.chat.addLayout(row)
        elif not on and self.typing is not None:
            self.typing.timer.stop()
            self.typing.deleteLater()
            self.typing = None

    def set_busy(self, busy):
        self.busy = busy
        self.send_button.setIcon(icon("stop" if busy else "send", "#e6e9ec" if busy else "#04201d", 18))
        self.send_button.setToolTip("Stop" if busy else "Send")
        self.send_button.setAccessibleName("Stop" if busy else "Send")
        self.send_button.setProperty("busy", "true" if busy else "false")
        self.send_button.style().unpolish(self.send_button)
        self.send_button.style().polish(self.send_button)

    def quick(self, prompt):
        if prompt is None:  # "Define a term": let the user type the term
            self.input.setText("What does '' mean here?")
            self.input.setFocus()
            self.input.setCursorPosition(11)
            return
        self.ask_model(prompt, use_screen=True)

    def send_typed(self):
        question = self.input.text().strip()
        if question and not self.busy:
            self.input.clear()
            self.ask_model(question, use_screen=True)

    def send_or_stop(self):
        if self.busy:
            self.stop_requested = True
        else:
            self.send_typed()

    def ask_model(self, question, use_screen, shown=None):
        if self.busy:
            return
        shared = use_screen and self.sharing
        self.add_bubble(shown or question, mine=True,
                        note="screen not shared" if use_screen and not shared else "")
        self.current_question = shown or question
        if shared:
            reason = self.privacy_block()
            if reason:
                self.add_bubble(f"**Privacy guard:** I did not look at your screen because {reason} is in "
                                "front. Switch to another window and ask again. You can change the "
                                "blocked list in `config.json`.", mine=False)
                return
        self.stop_requested = False
        self.set_busy(True)
        self.show_typing(True)
        self.current = None
        screen = self.chosen_screen() if shared else None
        model = CLOUD if self.mode == CLOUD else self.model
        threading.Thread(target=self.work, args=(question, screen, list(self.history), model),
                         daemon=True).start()

    def work(self, question, screen, history, model):
        started = time.perf_counter()
        first = None
        answer = ""
        try:
            image = None
            if screen is not None:
                picture = capture.grab_screen(screen, capture.PICTURE_WIDTH, capture.PICTURE_PIXELS)
                image = capture.to_base64_jpeg(picture)
            if model == CLOUD:
                pieces = gemini.ask(image, question, history)
            else:
                pieces = ask.ask(image, question, model, history, check=False)
            for piece in pieces:
                if self.stop_requested:
                    break
                if first is None:
                    first = time.perf_counter() - started
                answer += piece
                self.bridge.piece.emit(piece)
            if answer:
                self.history.append((question, answer))
            self.bridge.finished.emit(first or 0.0, time.perf_counter() - started, self.stop_requested)
        except ask.AskError as problem:
            self.bridge.failed.emit(str(problem))
        except Exception as problem:  # show any other problem instead of freezing
            self.bridge.failed.emit(f"Something went wrong: {problem}")

    def add_piece(self, piece):
        if self.current is None:
            self.show_typing(False)
            self.current = self.add_bubble("", mine=False)
            self.current.question = self.current_question
        self.current.set_text(self.current.raw + piece)

    def answer_done(self, first, total, stopped):
        self.show_typing(False)
        if self.current is None:
            self.add_bubble("*Stopped before it answered.*" if stopped else "*No answer.*", mine=False)
        else:
            source = f"Cloud ({gemini.model_name()})" if self.mode == CLOUD else self.mode
            self.current.set_note(f"{source} · first words {first:.1f} s · {total:.1f} s"
                                  f"{'  ·  stopped' if stopped else ''}")
            self.current.finish()
        self.set_busy(False)
        self.subtitle.setText(f"{self.mode} · first words {first:.1f} s · done {total:.1f} s")

    def answer_failed(self, message):
        self.show_typing(False)
        self.add_bubble(f"*{message}*", mine=False)
        self.set_busy(False)
        self.subtitle.setText(f"{self.mode} · problem, see the chat")

    # ---------- privacy guard ----------
    def track_foreground(self):
        """Remembers the last window you used that is not this app."""
        hwnd = privacy.foreground_window()
        if hwnd and hwnd not in (int(self.winId()), int(self.orb.winId())):
            self.last_other_window = hwnd

    def privacy_block(self):
        hwnd = self.last_other_window
        return privacy.blocked_reason(privacy.process_name(hwnd), privacy.window_title(hwnd),
                                      self.config["blocked_apps"], self.config["blocked_titles"])

    # ---------- save to notes ----------
    def save_note(self, bubble):
        try:
            path = notes.save(self.config["notes_file"], bubble.question or "Saved answer", bubble.raw)
            bubble.mark_saved()
            self.subtitle.setText(f"Saved to {path.name}")
        except OSError as problem:
            self.subtitle.setText(f"Could not save: {problem}")

    # ---------- explain the selected text ----------
    def start_explain(self):
        """The hotkey fired. Wait until you let go of Ctrl, Shift and E, then copy the selection."""
        self.subtitle.setText("Reading your selection...")
        self.release_wait = 0
        self.wait_for_release()

    def wait_for_release(self):
        import keyboard
        held = any(keyboard.is_pressed(key) for key in ("ctrl", "shift", "alt"))
        held = held or keyboard.is_pressed(self.config["hotkeys"]["explain"].split("+")[-1])
        if held and self.release_wait < 40:  # give up waiting after about 2 seconds
            self.release_wait += 1
            QTimer.singleShot(50, self.wait_for_release)
        else:
            self.copy_selection()

    def copy_selection(self):
        import keyboard
        clipboard = QApplication.clipboard()
        self.saved_clipboard = clipboard.text()
        clipboard.clear()
        keyboard.send("ctrl+c")
        self.copy_tries = 0
        QTimer.singleShot(200, self.read_selection)

    def read_selection(self):
        clipboard = QApplication.clipboard()
        selected = clipboard.text().strip()
        if not selected and self.copy_tries < 3:  # some apps take a moment to copy
            self.copy_tries += 1
            QTimer.singleShot(200, self.read_selection)
            return
        if self.saved_clipboard:
            clipboard.setText(self.saved_clipboard)  # put back what you had copied before
        if not self.isVisible():
            self.expand()
        if not selected:
            self.add_bubble("Select some text first (highlight it with the mouse), then press "
                            f"**{key_name(self.config['hotkeys']['explain'])}**.", mine=False)
            return
        selected = selected[:1500]
        short = selected if len(selected) <= 120 else selected[:117] + "..."
        prompt = (f'Explain this text I selected, in simple terms: "{selected}". '
                  "If it is a single word or term, define it and give a short example.")
        if self.sharing:
            prompt += " The picture shows where it appears on my screen; use it for context."
        self.ask_model(prompt, use_screen=True, shown=f"Explain: “{short}”")

    # ---------- voice questions ----------
    def preload_voice(self):
        try:
            self.voice.load()
        except Exception as problem:
            self.bridge.voice_failed.emit(f"Voice could not start: {problem}")

    def set_recording(self, on):
        self.recording = on
        self.mic_button.setProperty("recording", "true" if on else "false")
        self.mic_button.setIcon(icon("stop" if on else "mic", "#ffffff" if on else "#c5ccd3", 18))
        self.mic_button.style().unpolish(self.mic_button)
        self.mic_button.style().polish(self.mic_button)
        self.input.setPlaceholderText("Listening... press the mic again to stop" if on
                                      else "Ask about your screen...")

    def toggle_voice(self):
        if not self.voice:
            return
        if not self.isVisible():
            self.expand()
        if not self.recording:
            if self.busy:
                return
            try:
                self.voice.start()
            except Exception as problem:
                self.voice_problem(f"Could not use the microphone: {problem}")
                return
            self.set_recording(True)
        else:
            audio = self.voice.stop()
            self.set_recording(False)
            self.input.setPlaceholderText("Turning your speech into text...")

            def work():
                try:
                    self.bridge.voice_text.emit(self.voice.transcribe(audio))
                except Exception as problem:
                    self.bridge.voice_failed.emit(f"Could not understand the recording: {problem}")
            threading.Thread(target=work, daemon=True).start()

    def voice_done(self, text):
        self.input.setPlaceholderText("Ask about your screen...")
        if text:
            self.ask_model(text, use_screen=True)
        else:
            self.subtitle.setText("Didn't catch that. Try speaking a bit longer.")

    def voice_problem(self, message):
        self.input.setPlaceholderText("Ask about your screen...")
        if self.recording:
            self.set_recording(False)
        self.add_bubble(f"*{message}*", mine=False)



def report_crash(kind, value, tb):
    ERROR_LOG.write_text("".join(traceback.format_exception(kind, value, tb)), encoding="utf-8")
    QMessageBox.critical(None, "Prism AI",
                         f"Something went wrong:\n{value}\n\nDetails are in {ERROR_LOG.name}")


def main():
    sys.excepthook = report_crash
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setFont(QFont("Segoe UI", 10))
    panel = Panel()
    panel.expand()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
