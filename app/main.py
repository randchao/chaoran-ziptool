from __future__ import annotations

import os
import sys
import ctypes
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _venv_python() -> Path:
    return PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"


def _restart_with_project_venv() -> bool:
    python_path = _venv_python()
    if not python_path.exists():
        return False

    current = Path(sys.executable).resolve()
    target = python_path.resolve()
    if current == target:
        return False

    os.execv(str(target), [str(target), "-m", "app.main", *sys.argv[1:]])
    return True


try:
    from PySide6.QtCore import QEvent, QPoint, Qt, QUrl
    from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent, QGuiApplication
    from PySide6.QtWidgets import (
        QApplication,
        QFileDialog,
        QFrame,
        QHBoxLayout,
        QLabel,
        QMainWindow,
        QMessageBox,
        QPushButton,
        QProgressBar,
        QSizePolicy,
        QVBoxLayout,
        QWidget,
    )
except ModuleNotFoundError as exc:
    if exc.name != "PySide6":
        raise
    if _restart_with_project_venv():
        raise SystemExit(0) from exc
    print("缺少 PySide6。请双击项目里的 install.bat 安装环境，然后再双击 run.bat 启动。")
    raise SystemExit(1)

from app.zip_worker import ZipTaskWorker


APP_NAME = "超然求索解压缩工具"
APP_VERSION = "v1.0.5"
APP_SITE = "www.xuzhichao.com"


class MainWindow(QMainWindow):
    BASE_WIDTH = 1260
    BASE_HEIGHT = 500
    MIN_SCALE = 0.15
    MAX_SCALE = 1.65
    RESIZE_MARGIN = 4

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setMinimumSize(80, 60)
        self.setAcceptDrops(True)
        self._drag_position: QPoint | None = None
        self._resize_edges: set[str] = set()
        self._resize_start_position: QPoint | None = None
        self._resize_start_geometry = None
        self._ui_scale = 1.0

        self.zip_path: Path | None = None
        self.extract_dir: Path | None = None
        self.compress_dir: Path | None = None
        self.worker: ZipTaskWorker | None = None
        self.last_output_dir: Path | None = None
        self.last_extract_output_dir: Path | None = None
        self.last_compress_output_dir: Path | None = None
        self.current_task_mode: str | None = None

        self._build_ui()
        self._install_resize_event_filter()
        self._apply_style()

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        root_layout = QVBoxLayout(root)
        self.root_layout = root_layout
        root_layout.setContentsMargins(
            self.RESIZE_MARGIN,
            self.RESIZE_MARGIN,
            self.RESIZE_MARGIN,
            self.RESIZE_MARGIN,
        )
        root_layout.setSpacing(0)

        shell = QFrame()
        shell.setObjectName("Shell")
        shell_layout = QVBoxLayout(shell)
        self.shell_layout = shell_layout
        shell_layout.setContentsMargins(22, 22, 22, 14)
        shell_layout.setSpacing(18)

        header = QFrame()
        header.setObjectName("Header")
        header_layout = QHBoxLayout(header)
        self.header_layout = header_layout
        header_layout.setContentsMargins(24, 12, 10, 12)
        header_layout.setSpacing(16)

        self.title_label = QLabel(f"{APP_NAME} {APP_VERSION}")
        self.title_label.setObjectName("Title")
        self.title_label.setMaximumWidth(460)
        self.title_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.site_label = QLabel(APP_SITE)
        self.site_label.setObjectName("Site")
        self.site_label.setMaximumWidth(320)
        self.site_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Preferred)
        header_layout.addWidget(self.title_label)
        header_layout.addWidget(self.site_label)
        header_layout.addStretch(1)

        self.minimize_button = QPushButton("—")
        self.minimize_button.setObjectName("MinimizeButton")
        self.minimize_button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.minimize_button.clicked.connect(self.showMinimized)
        self.maximize_button = QPushButton("□")
        self.maximize_button.setObjectName("MaximizeButton")
        self.maximize_button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.maximize_button.clicked.connect(self.toggle_maximize)
        self.close_button = QPushButton("×")
        self.close_button.setObjectName("CloseButton")
        self.close_button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.close_button.clicked.connect(self.close)
        header_layout.addWidget(self.minimize_button)
        header_layout.addWidget(self.maximize_button)
        header_layout.addWidget(self.close_button)

        self.drop_panel = QFrame()
        self.drop_panel.setObjectName("DropPanel")
        self.drop_panel.setFixedHeight(144)
        drop_layout = QVBoxLayout(self.drop_panel)
        self.drop_layout = drop_layout
        drop_layout.setContentsMargins(20, 18, 20, 18)
        drop_layout.setSpacing(8)

        self.zip_label = QLabel("打开 ZIP 文件后在这里准备解压")
        self.zip_label.setObjectName("DropText")
        self.zip_label.setAlignment(Qt.AlignCenter)
        self.zip_label.setWordWrap(True)

        self.path_label = QLabel("可拖入 ZIP 文件，也可以点击右侧按钮选择")
        self.path_label.setObjectName("HintText")
        self.path_label.setAlignment(Qt.AlignCenter)
        self.path_label.setWordWrap(True)

        self.status_label = QLabel("准备就绪")
        self.status_label.setObjectName("StatusText")
        self.status_label.setAlignment(Qt.AlignCenter)

        drop_layout.addWidget(self.zip_label)
        drop_layout.addWidget(self.path_label)
        drop_layout.addWidget(self.status_label)

        extract_row = QHBoxLayout()
        self.extract_row = extract_row
        extract_row.setSpacing(10)

        compress_row = QHBoxLayout()
        self.compress_row = compress_row
        compress_row.setSpacing(10)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)

        self.choose_zip_button = QPushButton("选择解压文件")
        self.choose_zip_button.setObjectName("ChooseButton")
        self.choose_zip_button.clicked.connect(self.choose_zip)

        self.extract_here_button = QPushButton("解压到当前目录")
        self.extract_here_button.setObjectName("CurrentFolderButton")
        self.extract_here_button.clicked.connect(self.extract_to_current_location)

        self.choose_extract_dir_button = QPushButton("选择解压目录")
        self.choose_extract_dir_button.setObjectName("ChooseButton")
        self.choose_extract_dir_button.clicked.connect(self.choose_extract_dir)

        self.extract_button = QPushButton("开始解压")
        self.extract_button.setObjectName("PrimaryButton")
        self.extract_button.clicked.connect(self.extract_zip)

        self.extract_open_folder_button = QPushButton("打开文件夹")
        self.extract_open_folder_button.setObjectName("OpenButton")
        self.extract_open_folder_button.setEnabled(False)
        self.extract_open_folder_button.clicked.connect(self.open_extract_output_folder)

        extract_row.addWidget(self.choose_zip_button, 1)
        extract_row.addWidget(self.extract_here_button, 1)
        extract_row.addWidget(self.choose_extract_dir_button, 1)
        extract_row.addWidget(self.extract_button, 1)
        extract_row.addWidget(self.extract_open_folder_button, 1)

        self.choose_compress_dir_button = QPushButton("选择压缩文件夹")
        self.choose_compress_dir_button.setObjectName("ChooseButton")
        self.choose_compress_dir_button.clicked.connect(self.choose_compress_folder)

        self.compress_button = QPushButton("压缩到指定位置")
        self.compress_button.setObjectName("PrimaryButton")
        self.compress_button.clicked.connect(self.compress_folder)

        self.compress_here_button = QPushButton("压缩到当前目录")
        self.compress_here_button.setObjectName("CurrentFolderButton")
        self.compress_here_button.clicked.connect(self.compress_to_current_location)

        self.cancel_button = QPushButton("取消压缩")
        self.cancel_button.setObjectName("CancelButton")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_task)

        self.compress_open_folder_button = QPushButton("打开文件夹")
        self.compress_open_folder_button.setObjectName("OpenButton")
        self.compress_open_folder_button.setEnabled(False)
        self.compress_open_folder_button.clicked.connect(self.open_compress_output_folder)

        compress_row.addWidget(self.choose_compress_dir_button, 1)
        compress_row.addWidget(self.compress_here_button, 1)
        compress_row.addWidget(self.compress_button, 1)
        compress_row.addWidget(self.cancel_button, 1)
        compress_row.addWidget(self.compress_open_folder_button, 1)

        shell_layout.addWidget(header)
        shell_layout.addWidget(self.drop_panel)
        shell_layout.addLayout(extract_row)
        shell_layout.addLayout(compress_row)
        shell_layout.addWidget(self.progress)
        root_layout.addWidget(shell, 1)
        self.setCentralWidget(root)
        self._allow_deep_shrink()

    def _allow_deep_shrink(self) -> None:
        widgets = [self.centralWidget(), *self.findChildren(QWidget)]
        for widget in widgets:
            if widget is None:
                continue
            widget.setMinimumSize(1, 1)

    def _install_resize_event_filter(self) -> None:
        self.setMouseTracking(True)
        self.installEventFilter(self)
        central = self.centralWidget()
        if central is None:
            return
        central.setMouseTracking(True)
        central.installEventFilter(self)
        for widget in central.findChildren(QWidget):
            widget.setMouseTracking(True)
            widget.installEventFilter(self)

    def _scaled(self, value: int | float) -> int:
        return max(1, round(value * self._ui_scale))

    def _resize_margin(self) -> int:
        return max(self.RESIZE_MARGIN, self._scaled(self.RESIZE_MARGIN))

    def _update_scale_from_size(self) -> None:
        width_scale = self.width() / self.BASE_WIDTH
        height_scale = self.height() / self.BASE_HEIGHT
        new_scale = max(self.MIN_SCALE, min(self.MAX_SCALE, min(width_scale, height_scale)))
        if abs(new_scale - self._ui_scale) < 0.02:
            return
        self._ui_scale = new_scale
        self._apply_scaled_metrics()
        self._apply_style()

    def _apply_scaled_metrics(self) -> None:
        resize_margin = self._resize_margin()
        self.root_layout.setContentsMargins(resize_margin, resize_margin, resize_margin, resize_margin)
        self.shell_layout.setContentsMargins(
            self._scaled(22), self._scaled(22), self._scaled(22), self._scaled(14)
        )
        self.shell_layout.setSpacing(self._scaled(18))
        self.header_layout.setContentsMargins(
            self._scaled(24), self._scaled(12), self._scaled(10), self._scaled(12)
        )
        self.header_layout.setSpacing(self._scaled(16))
        self.drop_layout.setContentsMargins(
            self._scaled(20), self._scaled(18), self._scaled(20), self._scaled(18)
        )
        self.drop_layout.setSpacing(self._scaled(8))
        self.extract_row.setSpacing(self._scaled(10))
        self.compress_row.setSpacing(self._scaled(10))
        self.drop_panel.setFixedHeight(self._scaled(144))

        for label, width in ((self.findChild(QLabel, "Title"), 460), (self.findChild(QLabel, "Site"), 320)):
            if label is not None:
                label.setMaximumWidth(self._scaled(width))

    def _apply_style(self) -> None:
        root_font = self._scaled(15)
        panel_radius = self._scaled(7)
        title_font = max(10, self._scaled(27))
        site_font = max(10, self._scaled(26))
        drop_font = self._scaled(30)
        hint_font = self._scaled(22)
        status_font = self._scaled(20)
        button_height = self._scaled(64)
        button_radius = self._scaled(6)
        button_padding = self._scaled(12)
        button_font = self._scaled(22)
        window_button_width = max(20, self._scaled(34))
        window_button_height = max(18, self._scaled(30))
        window_button_radius = self._scaled(4)
        window_button_font = max(12, self._scaled(18))
        progress_height = self._scaled(20)
        progress_font = self._scaled(14)

        self.setStyleSheet(
            """
            QWidget#Root {
                background: #2f80ed;
                color: #0f172a;
                font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
                font-size: %(root_font)dpx;
            }
            QFrame#Shell {
                background: #ffffff;
                border: none;
                border-radius: 0px;
            }
            QFrame#Header {
                background: #f3f5f8;
                border: 1px solid #d6dce5;
                border-radius: %(panel_radius)dpx;
            }
            QLabel#Title {
                color: #0b1f39;
                font-size: %(title_font)dpx;
                font-weight: 800;
            }
            QLabel#Site {
                color: #004d86;
                font-size: %(site_font)dpx;
                font-weight: 800;
                text-decoration: underline;
            }
            QFrame#DropPanel {
                background: #f3f5f8;
                border: 1px solid #d6dce5;
                border-radius: %(button_radius)dpx;
            }
            QLabel#DropText {
                color: #0b1f39;
                font-size: %(drop_font)dpx;
                font-weight: 800;
            }
            QLabel#HintText {
                color: #41546d;
                font-size: %(hint_font)dpx;
            }
            QLabel#StatusText {
                color: #41546d;
                font-size: %(status_font)dpx;
            }
            QPushButton {
                min-height: %(button_height)dpx;
                border: 1px solid #b7c4d6;
                border-radius: %(button_radius)dpx;
                background: #ffffff;
                color: #102033;
                padding: 0 %(button_padding)dpx;
                font-size: %(button_font)dpx;
                font-weight: 700;
            }
            QPushButton#ChooseButton:hover {
                background: #eef5ff;
                border-color: #2f80ed;
                color: #004d86;
            }
            QPushButton:pressed {
                background: #dcecff;
            }
            QPushButton:disabled {
                color: #98a2b3;
                background: #edf1f6;
                border-color: #d5dbe5;
            }
            QPushButton#PrimaryButton {
                background: #2f80ed;
                border-color: #2f80ed;
                color: #ffffff;
            }
            QPushButton#PrimaryButton:hover {
                background: #1f6fd6;
                border-color: #1f6fd6;
                color: #ffffff;
            }
            QPushButton#CurrentFolderButton {
                background: #16a34a;
                border-color: #16a34a;
                color: #ffffff;
            }
            QPushButton#CurrentFolderButton:hover {
                background: #15803d;
                border-color: #15803d;
                color: #ffffff;
            }
            QPushButton#CancelButton {
                background: #ef4444;
                border-color: #ef4444;
                color: #ffffff;
            }
            QPushButton#CancelButton:hover {
                background: #dc2626;
                border-color: #dc2626;
                color: #ffffff;
            }
            QPushButton#CancelButton:disabled {
                color: #98a2b3;
                background: #edf1f6;
                border-color: #d5dbe5;
            }
            QPushButton#OpenButton {
                background: #16a34a;
                border-color: #16a34a;
                color: #ffffff;
            }
            QPushButton#OpenButton:hover {
                background: #15803d;
                border-color: #15803d;
                color: #ffffff;
            }
            QPushButton#OpenButton:disabled {
                color: #98a2b3;
                background: #edf1f6;
                border-color: #d5dbe5;
            }
            QPushButton#MinimizeButton, QPushButton#MaximizeButton, QPushButton#CloseButton {
                min-width: %(window_button_width)dpx;
                max-width: %(window_button_width)dpx;
                min-height: %(window_button_height)dpx;
                max-height: %(window_button_height)dpx;
                border: none;
                border-radius: %(window_button_radius)dpx;
                color: #ffffff;
                font-size: %(window_button_font)dpx;
                font-weight: 800;
                padding: 0;
            }
            QPushButton#MinimizeButton {
                background: #f59e0b;
            }
            QPushButton#MinimizeButton:hover {
                background: #d97706;
            }
            QPushButton#MaximizeButton {
                background: #22c55e;
            }
            QPushButton#MaximizeButton:hover {
                background: #16a34a;
            }
            QPushButton#CloseButton {
                background: #ef4444;
            }
            QPushButton#CloseButton:hover {
                background: #dc2626;
            }
            QProgressBar {
                min-height: %(progress_height)dpx;
                max-height: %(progress_height)dpx;
                border: 1px solid #2b3648;
                border-radius: 3px;
                background: #ffffff;
                text-align: center;
                color: #0b1f39;
                font-size: %(progress_font)dpx;
                font-weight: 700;
            }
            QProgressBar::chunk {
                border-radius: 2px;
                background: #2f80ed;
            }
            """
            % {
                "root_font": root_font,
                "panel_radius": panel_radius,
                "title_font": title_font,
                "site_font": site_font,
                "drop_font": drop_font,
                "hint_font": hint_font,
                "status_font": status_font,
                "button_height": button_height,
                "button_radius": button_radius,
                "button_padding": button_padding,
                "button_font": button_font,
                "window_button_width": window_button_width,
                "window_button_height": window_button_height,
                "window_button_radius": window_button_radius,
                "window_button_font": window_button_font,
                "progress_height": progress_height,
                "progress_font": progress_font,
            }
        )

    def toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
            self.maximize_button.setText("□")
        else:
            self.showMaximized()
            self.maximize_button.setText("❐")

    def nativeEvent(self, event_type, message):
        if sys.platform == "win32" and not self.isMaximized():
            result = self._handle_windows_hit_test(message)
            if result is not None:
                return True, result
        return super().nativeEvent(event_type, message)

    def _handle_windows_hit_test(self, message) -> int | None:
        WM_NCHITTEST = 0x0084
        HTLEFT = 10
        HTRIGHT = 11
        HTTOP = 12
        HTTOPLEFT = 13
        HTTOPRIGHT = 14
        HTBOTTOM = 15
        HTBOTTOMLEFT = 16
        HTBOTTOMRIGHT = 17

        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        class MSG(ctypes.Structure):
            _fields_ = [
                ("hwnd", ctypes.c_void_p),
                ("message", ctypes.c_uint),
                ("wParam", ctypes.c_void_p),
                ("lParam", ctypes.c_longlong),
                ("time", ctypes.c_uint),
                ("pt", POINT),
            ]

        msg = MSG.from_address(int(message))
        if msg.message != WM_NCHITTEST:
            return None

        x = ctypes.c_short(msg.lParam & 0xFFFF).value
        y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
        frame = self.frameGeometry()
        border = self._resize_margin()

        on_left = frame.left() <= x < frame.left() + border
        on_right = frame.right() - border < x <= frame.right()
        on_top = frame.top() <= y < frame.top() + border
        on_bottom = frame.bottom() - border < y <= frame.bottom()

        if on_top and on_left:
            return HTTOPLEFT
        if on_top and on_right:
            return HTTOPRIGHT
        if on_bottom and on_left:
            return HTBOTTOMLEFT
        if on_bottom and on_right:
            return HTBOTTOMRIGHT
        if on_left:
            return HTLEFT
        if on_right:
            return HTRIGHT
        if on_top:
            return HTTOP
        if on_bottom:
            return HTBOTTOM
        return None

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._update_scale_from_size()

    def eventFilter(self, watched, event) -> bool:
        event_type = event.type()
        if event_type == QEvent.Type.MouseButtonPress:
            return self._handle_resize_press(watched, event)
        if event_type == QEvent.Type.MouseMove:
            return self._handle_resize_move(watched, event)
        if event_type == QEvent.Type.MouseButtonRelease:
            if self._resize_edges:
                self._clear_resize_state(watched)
                event.accept()
                return True
            self._clear_resize_state(watched)
        if event_type == QEvent.Type.Leave and not self._resize_edges:
            self._clear_resize_cursor(watched)
        return super().eventFilter(watched, event)

    def _handle_resize_press(self, watched, event) -> bool:
        if event.button() != Qt.LeftButton or self.isMaximized():
            return False
        edges = self._resize_edges_at(event.globalPosition().toPoint())
        if not edges:
            return False

        self._resize_edges = edges
        self._resize_start_position = event.globalPosition().toPoint()
        self._resize_start_geometry = self.geometry()
        self._set_resize_cursor(watched, edges)
        event.accept()
        return True

    def _handle_resize_move(self, watched, event) -> bool:
        if self._resize_edges and self._resize_start_position is not None and self._resize_start_geometry is not None:
            if event.buttons() & Qt.LeftButton:
                self._resize_to(event.globalPosition().toPoint())
                event.accept()
                return True
            self._clear_resize_state(watched)
            return False

        edges = self._resize_edges_at(event.globalPosition().toPoint())
        if edges:
            self._set_resize_cursor(watched, edges)
        else:
            self._clear_resize_cursor(watched)
        return False

    def _resize_edges_at(self, global_position: QPoint) -> set[str]:
        if self.isMaximized():
            return set()

        local_position = self.mapFromGlobal(global_position)
        margin = self._resize_margin()
        x = local_position.x()
        y = local_position.y()
        width = self.width()
        height = self.height()

        if x < 0 or y < 0 or x > width or y > height:
            return set()

        edges: set[str] = set()
        if x <= margin:
            edges.add("left")
        elif x >= width - margin:
            edges.add("right")
        if y <= margin:
            edges.add("top")
        elif y >= height - margin:
            edges.add("bottom")
        return edges

    def _set_resize_cursor(self, watched, edges: set[str]) -> None:
        if ("left" in edges and "top" in edges) or ("right" in edges and "bottom" in edges):
            cursor = Qt.SizeFDiagCursor
        elif ("right" in edges and "top" in edges) or ("left" in edges and "bottom" in edges):
            cursor = Qt.SizeBDiagCursor
        elif "left" in edges or "right" in edges:
            cursor = Qt.SizeHorCursor
        else:
            cursor = Qt.SizeVerCursor

        self.setCursor(cursor)
        if isinstance(watched, QWidget):
            watched.setCursor(cursor)

    def _clear_resize_cursor(self, watched) -> None:
        self.unsetCursor()
        if isinstance(watched, QWidget):
            watched.unsetCursor()

    def _clear_resize_state(self, watched) -> None:
        self._resize_edges = set()
        self._resize_start_position = None
        self._resize_start_geometry = None
        self._clear_resize_cursor(watched)

    def _resize_to(self, global_position: QPoint) -> None:
        if self._resize_start_position is None or self._resize_start_geometry is None:
            return

        delta = global_position - self._resize_start_position
        geometry = self._resize_start_geometry
        new_left = geometry.left()
        new_top = geometry.top()
        new_width = geometry.width()
        new_height = geometry.height()
        minimum_width = self.minimumWidth()
        minimum_height = self.minimumHeight()

        if "left" in self._resize_edges:
            new_left = geometry.left() + delta.x()
            new_width = geometry.width() - delta.x()
            if new_width < minimum_width:
                new_left -= minimum_width - new_width
                new_width = minimum_width
        elif "right" in self._resize_edges:
            new_width = max(minimum_width, geometry.width() + delta.x())

        if "top" in self._resize_edges:
            new_top = geometry.top() + delta.y()
            new_height = geometry.height() - delta.y()
            if new_height < minimum_height:
                new_top -= minimum_height - new_height
                new_height = minimum_height
        elif "bottom" in self._resize_edges:
            new_height = max(minimum_height, geometry.height() + delta.y())

        self.setGeometry(new_left, new_top, new_width, new_height)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and event.position().y() <= self._scaled(120):
            self._drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_position is not None and event.buttons() & Qt.LeftButton and not self.isMaximized():
            self.move(event.globalPosition().toPoint() - self._drag_position)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_position = None
        super().mouseReleaseEvent(event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self._first_zip_from_event(event) is not None:
            event.acceptProposedAction()
            self.drop_panel.setProperty("dragging", True)
            self.drop_panel.setStyleSheet("border: 2px solid #2f80ed; background: #eef5ff;")
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self.drop_panel.setStyleSheet("")
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self.drop_panel.setStyleSheet("")
        zip_path = self._first_zip_from_event(event)
        if zip_path is None:
            self.show_error("请拖入 ZIP 文件")
            return
        self.set_zip_path(zip_path)
        event.acceptProposedAction()

    def _first_zip_from_event(self, event) -> Path | None:
        if not event.mimeData().hasUrls():
            return None
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile())
            if path.is_file() and path.suffix.lower() == ".zip":
                return path
        return None

    def choose_zip(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(self, "选择 ZIP 文件", "", "ZIP 文件 (*.zip)")
        if file_name:
            self.set_zip_path(Path(file_name))

    def set_zip_path(self, zip_path: Path) -> None:
        self.zip_path = zip_path
        self.extract_dir = zip_path.with_suffix("")
        self.zip_label.setText(zip_path.name)
        self.path_label.setText(f"解压到：{self.extract_dir}")
        self.status_label.setText("已选择 ZIP 文件")
        self.last_extract_output_dir = None
        self.extract_open_folder_button.setEnabled(False)
        self.progress.setValue(0)

    def choose_extract_dir(self) -> None:
        start_dir = str(self.extract_dir or Path.home())
        folder = QFileDialog.getExistingDirectory(self, "选择解压目录", start_dir)
        if folder:
            self.extract_dir = Path(folder)
            self.path_label.setText(f"解压到：{self.extract_dir}")

    def extract_zip(self) -> None:
        if self.zip_path is None:
            self.show_error("请先选择 ZIP 文件")
            return
        destination = self.extract_dir or self.zip_path.with_suffix("")
        self.start_task("extract", self.zip_path, destination, "正在解压...")

    def extract_to_current_location(self) -> None:
        if self.zip_path is None:
            self.show_error("请先选择 ZIP 文件")
            return
        destination = self.zip_path.with_suffix("")
        self.extract_dir = destination
        self.path_label.setText(f"解压到：{self.extract_dir}")
        self.start_task("extract", self.zip_path, destination, "正在解压到当前位置...")

    def choose_compress_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择要压缩的文件夹", str(Path.home()))
        if not folder:
            return
        self.compress_dir = Path(folder)
        self.zip_label.setText(self.compress_dir.name)
        self.path_label.setText(f"准备压缩：{self.compress_dir}")
        self.status_label.setText("已选择压缩文件夹")
        self.last_compress_output_dir = None
        self.compress_open_folder_button.setEnabled(False)
        self.progress.setValue(0)

    def compress_folder(self) -> None:
        if self.compress_dir is None:
            self.show_error("请先选择压缩文件夹")
            return
        source = self.compress_dir
        default_zip = source.with_suffix(".zip")
        zip_name, _ = QFileDialog.getSaveFileName(self, "保存 ZIP 文件", str(default_zip), "ZIP 文件 (*.zip)")
        if not zip_name:
            return
        destination = Path(zip_name)
        if destination.suffix.lower() != ".zip":
            destination = destination.with_suffix(".zip")
        self.start_task("compress", source, destination, "正在压缩...")

    def compress_to_current_location(self) -> None:
        if self.compress_dir is None:
            self.show_error("请先选择压缩文件夹")
            return
        source = self.compress_dir
        destination = source.with_suffix(".zip")
        self.start_task("compress", source, destination, "正在压缩到当前目录...")

    def cancel_task(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.worker.requestInterruption()
            self.status_label.setText("正在取消...")
            self.cancel_button.setEnabled(False)

    def start_task(self, mode: str, source: Path, destination: Path, status: str) -> None:
        self.current_task_mode = mode
        self.set_controls_enabled(False)
        self.cancel_button.setText("取消解压" if mode == "extract" else "取消压缩")
        self.progress.setValue(0)
        self.status_label.setText(status)
        if mode == "extract":
            self.extract_open_folder_button.setEnabled(False)
        else:
            self.compress_open_folder_button.setEnabled(False)
        self.worker = ZipTaskWorker(mode, source, destination, self)
        self.worker.progress_changed.connect(self.progress.setValue)
        self.worker.finished_ok.connect(self.on_task_finished)
        self.worker.failed.connect(self.on_task_failed)
        self.worker.finished.connect(lambda: self.set_controls_enabled(True))
        self.worker.start()

    def on_task_finished(self, folder: str) -> None:
        self.last_output_dir = Path(folder)
        if self.current_task_mode == "extract":
            self.last_extract_output_dir = self.last_output_dir
            self.extract_open_folder_button.setEnabled(True)
        elif self.current_task_mode == "compress":
            self.last_compress_output_dir = self.last_output_dir
            self.compress_open_folder_button.setEnabled(True)
        self.progress.setValue(100)
        self.status_label.setText("完成")

        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Information)
        box.setText("操作成功")
        open_button = box.addButton("打开文件夹", QMessageBox.AcceptRole)
        box.addButton("知道了", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() == open_button:
            self.open_output_folder()

    def on_task_failed(self, message: str) -> None:
        self.status_label.setText(message)
        self.show_error(message)

    def set_controls_enabled(self, enabled: bool) -> None:
        self.choose_zip_button.setEnabled(enabled)
        self.choose_extract_dir_button.setEnabled(enabled)
        self.extract_button.setEnabled(enabled)
        self.extract_here_button.setEnabled(enabled)
        self.choose_compress_dir_button.setEnabled(enabled)
        self.compress_button.setEnabled(enabled)
        self.compress_here_button.setEnabled(enabled)
        self.cancel_button.setEnabled(not enabled)
        self.extract_open_folder_button.setEnabled(enabled and self.last_extract_output_dir is not None)
        self.compress_open_folder_button.setEnabled(enabled and self.last_compress_output_dir is not None)

    def open_output_folder(self) -> None:
        if self.last_output_dir is None:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_output_dir)))

    def open_extract_output_folder(self) -> None:
        if self.last_extract_output_dir is None:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_extract_output_dir)))

    def open_compress_output_folder(self) -> None:
        if self.last_compress_output_dir is None:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_compress_output_dir)))

    def show_error(self, message: str) -> None:
        QMessageBox.warning(self, APP_NAME, message)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    window = MainWindow()
    available = QGuiApplication.primaryScreen().availableGeometry()
    width = min(923, available.width() - 40)
    height = min(338, available.height() - 80)
    window.resize(width, height)
    window.move(
        available.x() + (available.width() - width) // 2,
        available.y() + (available.height() - height) // 2,
    )
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
