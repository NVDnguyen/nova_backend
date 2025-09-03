from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QVBoxLayout, QPushButton
)
from PyQt5.QtCore import QPropertyAnimation, QPoint, QEasingCurve
from PyQt5.QtCore import Qt, QEvent

class AutoClosePopup(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        # Make it a top-level popup (auto-closes on many platforms)
        self.setWindowFlags(self.windowFlags() | Qt.Popup | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        # Optional: prettier rounded look handled elsewhere
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        # Install a global filter so we can catch clicks anywhere
        app = QApplication.instance()
        if app:
            app.installEventFilter(self)
        self._app = app

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        # Close when we lose keyboard focus
        self.close()

    def event(self, ev):
        # Some platforms send WindowDeactivate rather than focusOut — handle that too
        if ev.type() == QEvent.WindowDeactivate:
            self.close()
            return True
        return super().event(ev)

    def keyPressEvent(self, ev):
        # Esc closes
        if ev.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(ev)

    def eventFilter(self, obj, ev):
        # Global mouse press: if click is outside this popup, close it
        if ev.type() == QEvent.MouseButtonPress:
            # Only act if the popup is visible
            if self.isVisible():
                # Use globalPos for correctness across screens
                gp = ev.globalPos()
                # If the click is not inside our widget (or any of its children), close
                if not self.geometry().contains(gp):
                    # But ensure the click wasn't on a child widget that uses a different parent
                    # The safest check: find widget at global pos and see if it's our widget or child
                    w = QApplication.widgetAt(gp)
                    if w is None or not (w is self or self.isAncestorOf(w)):
                        # Close and eat event so other handlers don't act on it (optional)
                        self.close()
                        # Do NOT return True here; let the event propagate if needed
        return super().eventFilter(obj, ev)

    def closeEvent(self, ev):
        # Clean up installed filter
        if self._app:
            try:
                self._app.removeEventFilter(self)
            except Exception:
                pass
        super().closeEvent(ev)

from PyQt5 import QtWidgets, QtGui, QtCore
import threading
import time


class KeyButton(QtWidgets.QPushButton):
    """ KeyButton class to be used by AlphaNeumericVirtualKeyboard class """
    key_button_clicked_signal = QtCore.pyqtSignal(str)

    def __init__(self, key, parent=None):
        super(KeyButton, self).__init__(parent)
        self._key = key
        self.set_key(key)
        self.clicked.connect(self.emit_key)
        if key == '⌫':
            self.setStyleSheet(f"QPushButton {{min-width: 100px;font-size: 20px; font-family: Noto Sans CJK JP;max-width: 200px; min-height:40px; max-height: 40px; border: 3px solid #8f8f91;border-radius: 8px;background-color: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,stop: 0 #f6f7fa, stop: 1 #dadbde);}}\nQPushButton:pressed {{background-color: rgb(29, 150, 255);}}")
        elif key == "  ":  # Enter
            self.setStyleSheet(f"QPushButton {{min-width: 100px;font-size: 20px;font-family: Noto Sans CJK JP; max-width: 200px; min-height:40px; max-height: 40px; border: 3px solid #8f8f91;border-radius: 8px;background-color: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,stop: 0 #f6f7fa, stop: 1 #dadbde);}}\nQPushButton:pressed {{background-color: rgb(29, 150, 255);}}")
        elif key == " ":  # Space
            self.setStyleSheet(f"QPushButton {{min-width: 450px;font-size: 20px;font-family: Noto Sans CJK JP; max-width: 550px; min-height:40px; max-height: 40px; border: 3px solid #8f8f91;border-radius: 8px;background-color: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,stop: 0 #f6f7fa, stop: 1 #dadbde);}}\nQPushButton:pressed {{background-color: rgb(29, 150, 255);}}")
        else:
            self.setStyleSheet(f"QPushButton {{min-width: 80px;font-size: 20px;font-family: Noto Sans CJK JP; max-width: 80px; min-height:40px; max-height: 40px; border: 3px solid #8f8f91;border-radius: 8px;background-color: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,stop: 0 #f6f7fa, stop: 1 #dadbde);}}\nQPushButton:pressed {{background-color: rgb(29, 150, 255);}}")
        self.setFocusPolicy(QtCore.Qt.NoFocus)

    def set_key(self, key):
        self._key = key
        if key == ' ':
            self.setText('Space')
        elif key == '  ':
            self.setText('Enter')
        else:
            self.setText(key)

    def emit_key(self):
        self.key_button_clicked_signal.emit(str(self._key))

    def sizeHint(self):
        return QtCore.QSize(80, 80)

    def keyDisabled(self, flag):
        self.setDisabled(flag)
from PyQt5.QtCore import pyqtSignal
from PyQt5.QtCore import Qt

class _AlphaNeumericVirtualKeyboard(QWidget):
    focusChanged = pyqtSignal(bool) 
    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.focusChanged.emit(True)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.focusChanged.emit(False)
    def __init__(self, source, x_pos=0, y_pos=0, parent=None):
        super(_AlphaNeumericVirtualKeyboard, self).__init__(parent)
        self.setSizePolicy(QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Fixed, QtWidgets.QSizePolicy.Fixed))
        self._press_pos = None
        self._drag_pos = None
        self._outside_pos=None
        self.setAttribute(QtCore.Qt.WA_AcceptTouchEvents, True)
        self.capsLock = 1
        self.numberOnly = 2
        self.fractionNumber = 3
        self.constraint = 0
        self._x_pos = x_pos
        self._y_pos = y_pos
        self.source = source
        self.parent = parent
        self.moveUp = False
        self.keys_layout = QtWidgets.QGridLayout(self)
        self.isBackKeyPressed = False
        self.threadPool = QtCore.QThreadPool()
        self.keyPressHandler = None
        self.backSpaceSignal = BackSpaceSignal()
        self.animationSignal = SignalAnimation()
        self.animationSignalForClose = SignalAnimation()
        self.callback_method = None
        
        # Initialize sizing attributes
        self.btn_height = 40
        self.btn_width = 80
        self.space_width = 450
        self.enter_width = 100
        self.sym_width = 120
        self.border_width = 3
        self.font_size = 20
        
        self.back_button = KeyButton('⌫', self)
        self.caps_button = KeyButton('⇪', self)
        self.sym_button = KeyButton("@", self)
        self.close_button = KeyButton('✖', self)
        self.sym_state = False
        self.caps_state = False
        self.close_ui_scroll = None
        self.key_list_by_lines_lower = [
            ['1', '2', '3', '4', '5', '6', '7', '8', '9', '0'],
            ['q', 'w', 'e', 'r', 't', 'y', 'u', 'i', 'o', 'p'],
            ['a', 's', 'd', 'f', 'g', 'h', 'j', 'k', 'l', '.'],
            ['z', 'x', 'c', 'v', 'b', 'n', 'm', ',', '⌫'],
            ['⇪', ' ', 'Sym', '✖', '  ']
        ]

        self.key_list_by_lines_caps = [
            ['1', '2', '3', '4', '5', '6', '7', '8', '9', '0'],
            ['Q', 'W', 'E', 'R', 'T', 'Y', 'U', 'I', 'O', 'P'],
            ['A', 'S', 'D', 'F', 'G', 'H', 'J', 'K', 'L', '.'],
            ['Z', 'X', 'C', 'V', 'B', 'N', 'M', ',', '⌫'],
            ['⇪', ' ', 'Sym', '✖', '  ']
        ]

        self.key_list_by_lines_sym = [
            ['1', '2', '3', '4', '5', '6', '7', '8', '9', '0'],
            ['~', '`', '@', '#', '$', '%', '^', '&&', '*', '('],
            [')', '_', '-', '+', '=', '|', '[', ']', '{', "'"],
            ['}', '"', '<', '>', '?', '/', '\\', '!', '⌫'],
            ['⇪', ' ', 'Sym', '✖', '  ']
        ]

        self.array_buttons = [[0 for _ in range(10)] for _ in range(5)]

    def convert_to_caps(self):
        keys = None
        if not self.caps_state:
            self.caps_state = 1
            self.sym_state = 0
            keys = self.key_list_by_lines_caps
            self.caps_button.setStyleSheet(f"background-color:rgb(29, 150, 255);font-size: {self.font_size}px;font-family: Noto Sans CJK JP;border: {self.border_width}px solid #8f8f91;border-radius: 8px; min-height:{self.btn_height+2}px; max-height: {self.btn_height+2}px; width: {self.sym_width}px;")
        else:
            self.caps_state = 0
            keys = self.key_list_by_lines_lower
            self.caps_button.setStyleSheet(f"QPushButton {{padding:0 !important; font-size: {self.font_size}px;font-family: Noto Sans CJK JP;border: {self.border_width}px solid #8f8f91;border-radius: 8px;background-color: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,stop: 0 #f6f7fa, stop: 1 #dadbde);min-height:{self.btn_height+2}px; max-height: {self.btn_height+2}px; width: {self.sym_width}px;}}\nQPushButton:pressed {{background-color: rgb(29, 150, 255);}}")
        for lineIndex, line in enumerate(keys):
            for keyIndex, key in enumerate(line):
                if key not in (' ', '  ', '⌫', '⇪', '✖', 'Sym'):
                    button = self.array_buttons[lineIndex][keyIndex]
                    button.setText(key)
        self.sym_button.setStyleSheet(f"QPushButton {{padding:0 !important; font-size: {self.font_size}px;font-family: Noto Sans CJK JP;border: {self.border_width}px solid #8f8f91;border-radius: 8px;background-color: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,stop: 0 #f6f7fa, stop: 1 #dadbde);min-height:{self.btn_height+2}px; max-height: {self.btn_height+2}px; width: {self.sym_width}px;}}\nQPushButton:pressed {{background-color: rgb(29, 150, 255);}}")
        self.sym_state = 0

    def hide(self, animation=False):
        # stop any repeating backspace thread on hide
        if self.keyPressHandler is not None:
            self.keyPressHandler.setisKeyRelease(True)
        QtWidgets.QWidget.hide(self)

    def open_symbol(self):
        if not self.sym_state:
            self.sym_state = 1
            keys = self.key_list_by_lines_sym
            self.sym_button.setStyleSheet(f"background-color:rgb(29, 150, 255);font-size: {self.font_size}px;font-family: Noto Sans CJK JP;border: {self.border_width}px solid #8f8f91;border-radius: 8px; min-height:{self.btn_height+2}px; max-height: {self.btn_height+2}px; width: {self.sym_width}px;")
        elif self.caps_state:
            self.sym_state = 0
            keys = self.key_list_by_lines_caps
            self.sym_button.setStyleSheet(f"QPushButton {{padding:0 !important; font-size: {self.font_size}px;font-family: Noto Sans CJK JP;border: {self.border_width}px solid #8f8f91;border-radius: 8px;background-color: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,stop: 0 #f6f7fa, stop: 1 #dadbde);min-height:{self.btn_height+2}px; max-height: {self.btn_height+2}px; width: {self.sym_width}px;}}\nQPushButton:pressed {{background-color: rgb(29, 150, 255);}}")
        else:
            self.sym_state = 0
            keys = self.key_list_by_lines_lower
            self.sym_button.setStyleSheet(f"QPushButton {{padding:0 !important; font-size: {self.font_size}px;font-family: Noto Sans CJK JP;border: {self.border_width}px solid #8f8f91;border-radius: 8px;background-color: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,stop: 0 #f6f7fa, stop: 1 #dadbde);min-height:{self.btn_height+2}px; max-height: {self.btn_height+2}px; width: {self.sym_width}px;}}\nQPushButton:pressed {{background-color: rgb(29, 150, 255);}}")
        for lineIndex, line in enumerate(keys):
            for keyIndex, key in enumerate(line):
                if key not in (' ', '  ', '⌫', '⇪', '✖', 'Sym'):
                    button = self.array_buttons[lineIndex][keyIndex]
                    button.setText(key)

    def display(self, source=None, event=None, ui_Scroll=None, closeButtonEnable=False, call_back=None, constraint=0, moveUp=False):
        # Center bottom by default
        screen = QtWidgets.QApplication.primaryScreen()
        screen_geom = screen.availableGeometry()
        keyboard_width = int(screen_geom.width()/1.2)
        keyboard_height = screen_geom.height()//2
        self.setFixedWidth(keyboard_width)
        self.setFixedHeight(keyboard_height)
        print(keyboard_width,keyboard_height)
        print(screen_geom.width(),screen_geom.height())
        x_pos = max((screen_geom.width() - keyboard_width) // 2,0)
        y_pos = max(screen_geom.height() - keyboard_height,0)
        self._x_pos = x_pos
        self._y_pos = y_pos
        # Position popup just below the line edit
        self.moveUp = moveUp
        if ui_Scroll:
            self.close_ui_scroll = ui_Scroll
            ui_Scroll.show()
        if self.isHidden():
            for lineIndex, line in enumerate(self.key_list_by_lines_lower):
                for keyIndex, key in enumerate(line):
                    if isinstance(self.array_buttons[lineIndex][keyIndex], KeyButton):
                        continue
                    if key == ' ':
                        button = KeyButton(key, self.parent)
                        self.array_buttons[lineIndex][keyIndex] = button
                        self.keys_layout.addWidget(button, lineIndex, 1, 1, 4)
                        button.key_button_clicked_signal.connect(self.add_input_by_key)
                    elif key == '  ':
                        button = KeyButton(key, self.parent)
                        self.array_buttons[lineIndex][keyIndex] = button
                        self.keys_layout.addWidget(button, lineIndex, 8, 1, 2)
                        button.key_button_clicked_signal.connect(self.add_input_by_key)
                    elif key == '⌫':
                        self.array_buttons[lineIndex][keyIndex] = self.back_button
                        self.keys_layout.addWidget(self.back_button, lineIndex, keyIndex, 1, 2)
                        self.backSpaceSignal.signal.connect(self.backspace)
                        self.back_button.mousePressEvent = self.backspacePressEvent
                        self.back_button.mouseReleaseEvent = self.backspaceReleaseEvent
                        self.back_button.mouseDoubleClickEvent = self.backsapceDoubleClick
                    elif key == '⇪':
                        self.array_buttons[lineIndex][keyIndex] = self.caps_button
                        self.keys_layout.addWidget(self.caps_button, lineIndex, keyIndex)
                        self.caps_button.key_button_clicked_signal.connect(self.convert_to_caps)
                        if self.caps_state == 1:
                            self.caps_button.setStyleSheet(f"background-color:rgb(29, 150, 255);border: {self.border_width}px solid #8f8f91;border-radius: 8px; min-height:{self.btn_height+2}px; max-height: {self.btn_height+2}px; width: {self.sym_width}px;")
                    elif key == '✖':
                        self.array_buttons[lineIndex][keyIndex] = self.close_button
                        self.keys_layout.addWidget(self.close_button, lineIndex, 7)
                        self.close_button.key_button_clicked_signal.connect(self.close_handler)
                    elif key == 'Sym':
                        self.array_buttons[lineIndex][keyIndex] = self.sym_button
                        self.keys_layout.addWidget(self.sym_button, lineIndex, 5,1,2)
                        self.sym_button.key_button_clicked_signal.connect(self.open_symbol)
                        if self.sym_state == 1:
                            self.sym_button.setStyleSheet(f"background-color:rgb(29, 150, 255);border: {self.border_width}px solid #8f8f91;border-radius: 8px;min-height:{self.btn_height+2}px; max-height: {self.btn_height+2}px; width: {self.sym_width}px;")
                    else:
                        button = KeyButton(key, self.parent)
                        self.array_buttons[lineIndex][keyIndex] = button
                        self.keys_layout.addWidget(button, lineIndex, keyIndex)
                        button.key_button_clicked_signal.connect(self.add_input_by_key)

            self.raise_()
            self.activateWindow()
            self.setFocus(QtCore.Qt.PopupFocusReason)
            self.animate_show()
        self.set_source(event, source, call_back)
        self.constraint = constraint

        # enable keys (except first row check retained from original)
        for lineIndex, line in enumerate(self.key_list_by_lines_lower):
            for keyIndex, key in enumerate(line):
                if lineIndex:
                    button = self.array_buttons[lineIndex][keyIndex]
                    button.setDisabled(False)

        if constraint == self.capsLock:
            self.caps_button.setDisabled(True)
            self.caps_state = 0
            self.convert_to_caps()
        elif constraint in (self.numberOnly, self.fractionNumber):
            for lineIndex, line in enumerate(self.key_list_by_lines_lower):
                for keyIndex, key in enumerate(line):
                    if lineIndex:
                        button = self.array_buttons[lineIndex][keyIndex]
                        if not (button.text() == '⌫' or button.text() == "Enter") and ((constraint == self.fractionNumber and not button.text() == ".") or constraint == self.numberOnly):
                            button.setDisabled(True)
        else:
            self.caps_state = 1
            self.caps_button.setDisabled(False)
            self.convert_to_caps()

        self.close_button.keyDisabled(closeButtonEnable)
    def animate_show(self):
        anim = QPropertyAnimation(self, b"pos", self)
        anim.setDuration(250)
        anim.setStartValue(QPoint(self.x_pos, 2*self.y_pos))
        anim.setEndValue(QPoint(self.x_pos, self.y_pos))
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.start(QPropertyAnimation.DeleteWhenStopped)
    def animate_close(self):
        anim = QPropertyAnimation(self, b"pos", self)
        anim.setDuration(250)
        anim.setStartValue(QPoint(self.x_pos, self.y_pos))
        anim.setEndValue(QPoint(self.x_pos, 2 * self.y_pos))
        anim.setEasingCurve(QEasingCurve.InCubic)
        anim.start(QPropertyAnimation.DeleteWhenStopped)
        # Optionally close the widget once the animation finishes
        anim.finished.connect(self.close)

    def backspacePressEvent(self, event):
        QtWidgets.QPushButton.mousePressEvent(self.back_button, event)
        self.keyPressHandler = KeyPressHandlerThread(self.backSpaceSignal.signal, '⌫', self)
        self.keyPressHandler.start()

    def backspaceReleaseEvent(self, event):
        QtWidgets.QPushButton.mouseReleaseEvent(self.back_button, event)
        if self.keyPressHandler is not None:
            self.keyPressHandler.setisKeyRelease(True)

    def backsapceDoubleClick(self, event):
        pass

    def set_source(self, event, source, call_back=None):
        self.callback_method = call_back
        self.source = source
        # Avoid synthetic mousePressEvent with QFocusEvent (was causing TypeError on macOS)
        if source and event:
            if isinstance(self.source, QtWidgets.QLineEdit):
                try:
                    QtWidgets.QLineEdit.mousePressEvent(source, event)
                except Exception:
                    pass
            elif isinstance(self.source, QtWidgets.QTextEdit):
                try:
                    QtWidgets.QTextEdit.mousePressEvent(source, event)
                except Exception:
                    pass

    def get_key(self, val):
        if not self.sym_state:
            return (val.lower(), val.capitalize())[self.caps_state]
        else:
            for i, e in enumerate(self.key_list_by_lines_lower):
                try:
                    pos = i, e.index(val)
                    retval = self.key_list_by_lines_sym[pos[0]][pos[1]]
                    if retval == "&&":
                        retval = "&"
                    return retval
                except ValueError:
                    pass
        return val

    def _insert_text(self, text):
        """Insert text into supported widgets without relying on low-level keycodes."""
        if isinstance(self.source, QtWidgets.QLineEdit):
            self.source.insert(text)
        elif isinstance(self.source, QtWidgets.QTextEdit):
            cursor = self.source.textCursor()
            cursor.insertText(text)
            self.source.setTextCursor(cursor)
        elif isinstance(self.source, QtWidgets.QPlainTextEdit):
            cursor = self.source.textCursor()
            cursor.insertText(text)
            self.source.setTextCursor(cursor)
        else:
            # Fallback: synthesize a key event with text
            eventPress = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, 0, QtCore.Qt.NoModifier, text)
            QtCore.QCoreApplication.postEvent(self.source, eventPress)
            eventRelease = QtGui.QKeyEvent(QtCore.QEvent.KeyRelease, 0, QtCore.Qt.NoModifier, text)
            QtCore.QCoreApplication.postEvent(self.source, eventRelease)

    def add_input_by_key(self, key):
        if not self.source:
            return
        key_to_add = self.get_key(key)
        if isinstance(self.source, QtWidgets.QGraphicsTextItem):
            cursor = self.source.textCursor()
            start = cursor.selectionStart()
            end = cursor.selectionEnd()
            if not start == end and start > end:
                start, end = end, start
            input_text = self.source.toPlainText()
            if key_to_add == '  ':
                key_to_add = "\n"
            output_string = input_text[:start] + key_to_add + input_text[end:]
            self.source.setPlainText(output_string)
            new_cursor = QtGui.QTextCursor(cursor)
            new_cursor.setPosition(start + len(key_to_add), 0)
            self.source.setTextCursor(new_cursor)
            if self.callback_method:
                self.callback_method("textChange")
        else:
            if key_to_add == '  ':  # Enter
                for k in (QtCore.Qt.Key_Return,):  # Return is what most editors handle
                    eventPress = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, k, QtCore.Qt.NoModifier)
                    QtCore.QCoreApplication.postEvent(self.source, eventPress)
                    eventRelease = QtGui.QKeyEvent(QtCore.QEvent.KeyRelease, k, QtCore.Qt.NoModifier)
                    QtCore.QCoreApplication.postEvent(self.source, eventRelease)
                return
            elif key_to_add == ' ':
                eventPress = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Space, QtCore.Qt.NoModifier, ' ')
                QtCore.QCoreApplication.postEvent(self.source, eventPress)
                eventRelease = QtGui.QKeyEvent(QtCore.QEvent.KeyRelease, QtCore.Qt.Key_Space, QtCore.Qt.NoModifier, ' ')
                QtCore.QCoreApplication.postEvent(self.source, eventRelease)
                return
            else:
                # Safer: directly insert for standard widgets
                self._insert_text(key_to_add)
                return

    def backspace(self):
        if isinstance(self.source, QtWidgets.QGraphicsTextItem):
            cursor = self.source.textCursor()
            start = cursor.selectionStart()
            end = cursor.selectionEnd()
            if not start == end and start > end:
                start, end = end, start
            elif start == end:
                start = start - 1
            if start > -1:
                input_text = self.source.toPlainText()
                output_string = input_text[:start] + input_text[end:]
                self.source.setPlainText(output_string)
                new_cursor = QtGui.QTextCursor(cursor)
                new_cursor.setPosition(start, 0)
                self.source.setTextCursor(new_cursor)
                if self.callback_method:
                    self.callback_method("textChange")
        else:
            # Send both press and release for consistency
            press = QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Backspace, QtCore.Qt.NoModifier)
            release = QtGui.QKeyEvent(QtCore.QEvent.KeyRelease, QtCore.Qt.Key_Backspace, QtCore.Qt.NoModifier)
            QtCore.QCoreApplication.postEvent(self.source, press)
            QtCore.QCoreApplication.postEvent(self.source, release)

    def close_handler(self):
        if self.callback_method:
            self.callback_method("keyboard hidden")
        # stop repeat thread if any
        if self.keyPressHandler is not None:
            self.keyPressHandler.setisKeyRelease(True)
        self.animate_close()
    @property
    def x_pos(self):

        return self._x_pos
    @property
    def y_pos(self):
        return self._y_pos
    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        path = QtGui.QPainterPath()
        path.addRoundedRect(QtCore.QRectF(self.rect()), 10, 10)
        pen = QtGui.QPen(QtCore.Qt.gray, 1)
        painter.setPen(pen)
        painter.fillPath(path, QtCore.Qt.gray)
        painter.drawPath(path)

    def resizeEvent(self, event):
        # Make everything relative to keyboard size
        screen = QtWidgets.QApplication.primaryScreen()
        screen_geom = screen.availableGeometry()
        self.keyboard_width = int(screen_geom.width()/1.2)
        self.keyboard_height = screen_geom.height()//2
        x_pos = max((screen_geom.width() - self.keyboard_width) // 2,0)
        y_pos = max(screen_geom.height() - self.keyboard_height,0)
        self._x_pos = x_pos
        self._y_pos = y_pos
        self.setFixedWidth(self.keyboard_width)
        self.setFixedHeight(self.keyboard_height)
        # Calculate button sizes
        self.btn_height = int(self.keyboard_height // 6)
        self.btn_width = int(self.keyboard_width // 12)
        self.space_width = int(self.btn_width * 4.5)
        self.enter_width = int(int(self.btn_width *1.5))
        self.sym_width=int(self.keyboard_width /25*2)
        self.border_width = min(int(self.btn_width*0.05),1)
        self.font_size = max(2, min(int(self.btn_height * 0.6),int(self.btn_width * 0.5)))
        for lineIndex, line in enumerate(self.key_list_by_lines_lower):
            for keyIndex, key in enumerate(line):
                button = self.array_buttons[lineIndex][keyIndex]
                if isinstance(button, KeyButton):
                    if key in (' '):
                        # button.setMinimumWidth(self.space_width)
                        # button.setMaximumWidth(self.space_width)
                        # button.setMinimumHeight(self.btn_height)
                        # button.setMaximumHeight(self.btn_height)
                        button.setStyleSheet(f"QPushButton {{padding:0 !important; font-size: {self.font_size}px; font-family: Noto Sans CJK JP; min-width: {self.space_width}px; max-width: {self.space_width}px; min-height: {self.btn_height}px; max-height: {self.btn_height}px; border: {self.border_width}px solid #8f8f91; border-radius: 8px; background-color: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #f6f7fa, stop: 1 #dadbde);}}\nQPushButton:pressed {{background-color: rgb(29, 150, 255);}}")
                    elif key in ('  '):
                        # button.setMinimumWidth(self.enter_width)
                        # button.setMaximumWidth(self.enter_width)
                        # button.setMinimumHeight(self.btn_height)
                        # button.setMaximumHeight(self.btn_height)
                        button.setStyleSheet(f"QPushButton {{padding:0 !important; font-size: {self.font_size}px; font-family: Noto Sans CJK JP; min-width: {self.enter_width}px; max-width: {self.enter_width}px; min-height: {self.btn_height}px; max-height: {self.btn_height}px; border: {self.border_width}px solid #8f8f91; border-radius: 8px; background-color: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #f6f7fa, stop: 1 #dadbde);}}\nQPushButton:pressed {{background-color: rgb(29, 150, 255);}}")
                    elif key in ('Sym',):
                        # button.setMinimumWidth(self.sym_width)
                        # button.setMaximumWidth(self.sym_width)
                        # button.setMinimumHeight(self.btn_height)
                        # button.setMaximumHeight(self.btn_height)
                        button.setStyleSheet(f"QPushButton {{padding:0 !important; font-size: {self.font_size}px; font-family: Noto Sans CJK JP; min-width: {self.sym_width}px; max-width: {self.sym_width}px; min-height: {self.btn_height}px; max-height: {self.btn_height}px; border: {self.border_width}px solid #8f8f91; border-radius: 8px; background-color: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #f6f7fa, stop: 1 #dadbde);}}\nQPushButton:pressed {{background-color: rgb(29, 150, 255);}}")
                    else:
                        # button.setMinimumWidth(self.btn_width)
                        # button.setMaximumWidth(self.btn_width)
                        # button.setMinimumHeight(self.btn_height)
                        # button.setMaximumHeight(self.btn_height)
                        button.setStyleSheet(f"QPushButton {{padding:0 !important; font-size: {self.font_size}px; font-family: Noto Sans CJK JP; min-width: {self.btn_width}px; max-width: {self.btn_width}px; min-height: {self.btn_height}px; max-height: {self.btn_height}px; border: {self.border_width}px solid #8f8f91; border-radius: 8px; background-color: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 #f6f7fa, stop: 1 #dadbde);}}\nQPushButton:pressed {{background-color: rgb(29, 150, 255);}}")
        event.accept()

    def mousePressEvent(self, event):
        is_inside=self.rect().contains(event.pos())
        if not is_inside and not self.childAt(event.pos()):
            self._outside_pos=True
        if event.button() & QtCore.Qt.LeftButton:
            # record the press position but don't immediately start dragging
            self._press_pos = event.globalPos()
            self._drag_pos = None
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        print("mouseMoveEvent",event.buttons())
        # Only consider moves when left button is down and we had a press
        if event.buttons() == QtCore.Qt.LeftButton and self._press_pos is not None:
            gp = event.globalPos()
            # If drag hasn't started yet, check threshold
            if self._drag_pos is None:
                # Manhattan length is cheap; you can use euclidean if you prefer
                if (gp - self._press_pos).manhattanLength() >= 10:
                    # start actual dragging — compute offset from top-left
                    self._drag_pos = self._press_pos - self.frameGeometry().topLeft()
            # If dragging is active, move the widget
            if self._drag_pos is not None:
                self.move(gp - self._drag_pos)
                event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        print("mouseReleaseEvent",event.button())
        is_inside=self.rect().contains(event.pos())
        super().mouseReleaseEvent(event)
        
        if event.button() in (QtCore.Qt.LeftButton,1):
            if not is_inside and self._outside_pos and not self._drag_pos:
                self._outside_pos=True
                self.close()
        self._outside_pos=False
        self._press_pos = None
        self._drag_pos = None
keyboard:"_AlphaNeumericVirtualKeyboard"=None
def get_keyboard(source, parent=None):
    global keyboard

    if keyboard:
        w = keyboard
        if parent is not None and w.parent() != parent:
            keyboard.setParent(parent)
        if source is not None and w.source!=source:
            w.source=source
            pos = w.mapToGlobal(w.source.rect().bottomLeft())
            w._x_pos=pos.x()
            w._y_pos=pos.y()
        return w
    # create new
    w = _AlphaNeumericVirtualKeyboard(source, parent)
    keyboard = w
    return w
class BackSpaceSignal(QtCore.QObject):
    signal = QtCore.pyqtSignal()


class SignalAnimation(QtCore.QObject):
    signal = QtCore.pyqtSignal(int)


class AnimationThread(QtCore.QThread):
    def __init__(self, signal, parent):
        super(AnimationThread, self).__init__(parent)
        self.signal = signal

    def run(self):
        for i in range(25):
            self.signal.emit(i + 1)
            time.sleep(0.01)



class KeyPressHandlerThread(QtCore.QThread):
    def __init__(self, signal, key, parent):
        super(KeyPressHandlerThread, self).__init__(parent)
        self.signal = signal
        self.key = key
        self.isKeyRelease = False
        self.threadIsStarted = False
        self.lock = threading.Lock()

    def setisKeyRelease(self, flag):
        with self.lock:
            self.isKeyRelease = flag

    def checkKeyRelease(self):
        with self.lock:
            return self.isKeyRelease

    def run(self):
        if self.key == '⌫':
            self.setisKeyRelease(False)
            self.signal.emit()
            time.sleep(1)
            while True:
                if not self.checkKeyRelease():
                    self.signal.emit()
                    time.sleep(0.05)
                else:
                    break
