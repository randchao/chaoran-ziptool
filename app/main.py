from __future__ import annotations

import os
import sys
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
    from PySide6.QtCore import QPoint, Qt, QUrl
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
APP_VERSION = "v1.0.0"
APP_SITE = "www.xuzhichao.com"


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setMinimumSize(980, 500)
        self.setAcceptDrops(True)
        self._drag_position: QPoint | None = None

        self.zip_path: Path | None = None
        self.extract_dir: Path | None = None
        self.compress_dir: Path | None = None
        self.worker: ZipTaskWorker | None = None
        self.last_output_dir: Path | None = None

        self._build_ui()
        self._apply_style()

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("Root")
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        shell = QFrame()
        shell.setObjectName("Shell")
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(22, 22, 22, 14)
        shell_layout.setSpacing(18)

        header = QFrame()
        header.setObjectName("Header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(24, 12, 10, 12)
        header_layout.setSpacing(16)

        title = QLabel(f"{APP_NAME} {APP_VERSION}")
        title.setObjectName("Title")
        title.setMaximumWidth(460)
        site = QLabel(APP_SITE)
        site.setObjectName("Site")
        site.setMaximumWidth(320)
        header_layout.addWidget(title)
        header_layout.addWidget(site)
        header_layout.addStretch(1)

        self.minimize_button = QPushButton("—")
        self.minimize_button.setObjectName("WindowButton")
        self.minimize_button.clicked.connect(self.showMinimized)
        self.maximize_button = QPushButton("□")
        self.maximize_button.setObjectName("WindowButton")
        self.maximize_button.clicked.connect(self.toggle_maximize)
        self.close_button = QPushButton("×")
        self.close_button.setObjectName("CloseButton")
        self.close_button.clicked.connect(self.close)
        header_layout.addWidget(self.minimize_button)
        header_layout.addWidget(self.maximize_button)
        header_layout.addWidget(self.close_button)

        self.drop_panel = QFrame()
        self.drop_panel.setObjectName("DropPanel")
        self.drop_panel.setFixedHeight(144)
        drop_layout = QVBoxLayout(self.drop_panel)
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
        extract_row.setSpacing(10)

        compress_row = QHBoxLayout()
        compress_row.setSpacing(10)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)

        self.choose_zip_button = QPushButton("选择解压文件")
        self.choose_zip_button.setObjectName("ChooseButton")
        self.choose_zip_button.clicked.connect(self.choose_zip)

        self.extract_here_button = QPushButton("解压到当前目录")
        self.extract_here_button.setObjectName("ChooseButton")
        self.extract_here_button.clicked.connect(self.extract_to_current_location)

        self.choose_extract_dir_button = QPushButton("选择解压目录")
        self.choose_extract_dir_button.setObjectName("ChooseButton")
        self.choose_extract_dir_button.clicked.connect(self.choose_extract_dir)

        self.extract_button = QPushButton("开始解压")
        self.extract_button.setObjectName("PrimaryButton")
        self.extract_button.clicked.connect(self.extract_zip)

        extract_row.addWidget(self.choose_zip_button, 1)
        extract_row.addWidget(self.extract_here_button, 1)
        extract_row.addWidget(self.choose_extract_dir_button, 1)
        extract_row.addWidget(self.extract_button, 1)

        self.choose_compress_dir_button = QPushButton("选择压缩文件夹")
        self.choose_compress_dir_button.setObjectName("ChooseButton")
        self.choose_compress_dir_button.clicked.connect(self.choose_compress_folder)

        self.compress_button = QPushButton("开始压缩")
        self.compress_button.setObjectName("PrimaryButton")
        self.compress_button.clicked.connect(self.compress_folder)

        self.cancel_button = QPushButton("取消压缩")
        self.cancel_button.setObjectName("CancelButton")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_task)

        self.open_folder_button = QPushButton("打开文件夹")
        self.open_folder_button.setObjectName("OpenButton")
        self.open_folder_button.setEnabled(False)
        self.open_folder_button.clicked.connect(self.open_output_folder)

        compress_row.addWidget(self.choose_compress_dir_button, 1)
        compress_row.addWidget(self.compress_button, 1)
        compress_row.addWidget(self.cancel_button, 1)
        compress_row.addWidget(self.open_folder_button, 1)

        shell_layout.addWidget(header)
        shell_layout.addWidget(self.drop_panel)
        shell_layout.addLayout(extract_row)
        shell_layout.addLayout(compress_row)
        shell_layout.addWidget(self.progress)
        root_layout.addWidget(shell, 1)
        self.setCentralWidget(root)

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            QWidget#Root {
                background: #ffffff;
                color: #0f172a;
                font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
                font-size: 15px;
            }
            QFrame#Shell {
                background: #ffffff;
                border-left: 5px solid #2f80ed;
                border-top: 5px solid #2f80ed;
                border-radius: 0px;
            }
            QFrame#Header {
                background: #f3f5f8;
                border: 1px solid #d6dce5;
                border-radius: 7px;
            }
            QLabel#Title {
                color: #0b1f39;
                font-size: 27px;
                font-weight: 800;
            }
            QLabel#Site {
                color: #004d86;
                font-size: 26px;
                font-weight: 800;
                text-decoration: underline;
            }
            QFrame#DropPanel {
                background: #f3f5f8;
                border: 1px solid #d6dce5;
                border-radius: 6px;
            }
            QLabel#DropText {
                color: #0b1f39;
                font-size: 30px;
                font-weight: 800;
            }
            QLabel#HintText {
                color: #41546d;
                font-size: 22px;
            }
            QLabel#StatusText {
                color: #41546d;
                font-size: 20px;
            }
            QPushButton {
                min-height: 64px;
                border: 1px solid #b7c4d6;
                border-radius: 6px;
                background: #ffffff;
                color: #102033;
                padding: 0 12px;
                font-size: 22px;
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
            QPushButton#WindowButton, QPushButton#CloseButton {
                min-width: 34px;
                max-width: 34px;
                min-height: 30px;
                max-height: 30px;
                border: none;
                border-radius: 4px;
                background: transparent;
                color: #0b1f39;
                font-size: 18px;
                font-weight: 800;
                padding: 0;
            }
            QPushButton#WindowButton:hover {
                background: #dbeafe;
                color: #004d86;
            }
            QPushButton#CloseButton:hover {
                background: #ef4444;
                color: #ffffff;
            }
            QProgressBar {
                min-height: 20px;
                max-height: 20px;
                border: 1px solid #2b3648;
                border-radius: 3px;
                background: #ffffff;
                text-align: center;
                color: #0b1f39;
                font-size: 14px;
                font-weight: 700;
            }
            QProgressBar::chunk {
                border-radius: 2px;
                background: #2f80ed;
            }
            """
        )

    def toggle_maximize(self) -> None:
        if self.isMaximized():
            self.showNormal()
            self.maximize_button.setText("□")
        else:
            self.showMaximized()
            self.maximize_button.setText("❐")

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and event.position().y() <= 120:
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
        self.open_folder_button.setEnabled(False)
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

    def cancel_task(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.worker.requestInterruption()
            self.status_label.setText("正在取消...")
            self.cancel_button.setEnabled(False)

    def start_task(self, mode: str, source: Path, destination: Path, status: str) -> None:
        self.set_controls_enabled(False)
        self.cancel_button.setText("取消解压" if mode == "extract" else "取消压缩")
        self.progress.setValue(0)
        self.status_label.setText(status)
        self.open_folder_button.setEnabled(False)
        self.worker = ZipTaskWorker(mode, source, destination, self)
        self.worker.progress_changed.connect(self.progress.setValue)
        self.worker.finished_ok.connect(self.on_task_finished)
        self.worker.failed.connect(self.on_task_failed)
        self.worker.finished.connect(lambda: self.set_controls_enabled(True))
        self.worker.start()

    def on_task_finished(self, folder: str) -> None:
        self.last_output_dir = Path(folder)
        self.progress.setValue(100)
        self.status_label.setText("完成")
        self.open_folder_button.setEnabled(True)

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
        self.cancel_button.setEnabled(not enabled)

    def open_output_folder(self) -> None:
        if self.last_output_dir is None:
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.last_output_dir)))

    def show_error(self, message: str) -> None:
        QMessageBox.warning(self, APP_NAME, message)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    window = MainWindow()
    available = QGuiApplication.primaryScreen().availableGeometry()
    width = min(1260, max(980, available.width() - 40))
    height = min(500, max(500, available.height() - 80))
    window.resize(width, height)
    window.move(
        available.x() + (available.width() - width) // 2,
        available.y() + (available.height() - height) // 2,
    )
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
