from __future__ import annotations

import os
import stat
import zipfile
from pathlib import Path

from PySide6.QtCore import QThread, Signal


class TaskCanceled(Exception):
    pass


class ZipTaskWorker(QThread):
    progress_changed = Signal(int)
    finished_ok = Signal(str)
    failed = Signal(str)

    def __init__(self, mode: str, source: Path, destination: Path, parent=None) -> None:
        super().__init__(parent)
        self.mode = mode
        self.source = Path(source)
        self.destination = Path(destination)

    def run(self) -> None:
        try:
            if self.mode == "extract":
                self._extract_zip()
            elif self.mode == "compress":
                self._compress_folder()
            else:
                raise ValueError("unknown mode")
        except TaskCanceled:
            if self.mode == "compress" and self.destination.exists():
                try:
                    self.destination.unlink()
                except OSError:
                    pass
            self.failed.emit("已取消")
        except zipfile.BadZipFile:
            self.failed.emit("文件损坏或不是 ZIP 文件")
        except PermissionError:
            self.failed.emit("没有权限写入文件夹")
        except FileNotFoundError:
            self.failed.emit("文件或文件夹不存在")
        except OSError as exc:
            self.failed.emit(self._friendly_os_error(exc))
        except Exception:
            self.failed.emit("操作失败，请换个文件夹再试")

    def _extract_zip(self) -> None:
        if not self.source.is_file():
            raise FileNotFoundError
        if self.source.suffix.lower() != ".zip" or not zipfile.is_zipfile(self.source):
            raise zipfile.BadZipFile

        self.destination.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(self.source, "r") as archive:
            members = archive.infolist()
            total = len(members)
            if total == 0:
                self.progress_changed.emit(100)
                self.finished_ok.emit(str(self.destination))
                return

            for index, member in enumerate(members, start=1):
                self._raise_if_canceled()
                self._ensure_safe_member(member)
                archive.extract(member, self.destination)
                self.progress_changed.emit(round(index / total * 100))

        self.finished_ok.emit(str(self.destination))

    def _compress_folder(self) -> None:
        if not self.source.is_dir():
            raise FileNotFoundError

        self.destination.parent.mkdir(parents=True, exist_ok=True)
        files = [path for path in self.source.rglob("*") if path.is_file()]
        total = len(files)

        with zipfile.ZipFile(self.destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            if total == 0:
                marker_name = f"{self.source.name}/"
                info = zipfile.ZipInfo(marker_name)
                archive.writestr(info, "")
                self.progress_changed.emit(100)
            else:
                for index, file_path in enumerate(files, start=1):
                    self._raise_if_canceled()
                    arcname = file_path.relative_to(self.source.parent)
                    archive.write(file_path, arcname)
                    self.progress_changed.emit(round(index / total * 100))

        self.finished_ok.emit(str(self.destination.parent))

    def _ensure_safe_member(self, member: zipfile.ZipInfo) -> None:
        normalized = Path(member.filename)
        if normalized.is_absolute() or ".." in normalized.parts:
            raise OSError("unsafe zip path")

        mode = member.external_attr >> 16
        if stat.S_ISLNK(mode):
            raise OSError("unsafe zip link")

    def _raise_if_canceled(self) -> None:
        if self.isInterruptionRequested():
            raise TaskCanceled

    def _friendly_os_error(self, exc: OSError) -> str:
        message = str(exc).lower()
        if "unsafe zip" in message:
            return "压缩包里有不安全的路径"
        if "permission" in message or "access is denied" in message:
            return "没有权限写入文件夹"
        if "no space" in message or "disk full" in message:
            return "磁盘空间不足"
        if "filename" in message or "path" in message:
            return "文件名或路径太长"
        return "操作失败，请换个文件夹再试"
