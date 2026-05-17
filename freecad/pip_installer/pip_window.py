# SPDX-License-Identifier: LGPL-2.1-or-later

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

import FreeCADGui as Gui  # type: ignore
from PySide.QtCore import QT_TRANSLATE_NOOP  # type: ignore

from .pip_service import PipWorker

if TYPE_CHECKING:
    from PySide6.QtWidgets import (
        QDialog,
        QHBoxLayout,
        QLineEdit,
        QPlainTextEdit,
        QPushButton,
        QVBoxLayout,
    )
else:
    from PySide.QtWidgets import (
        QDialog,
        QHBoxLayout,
        QLineEdit,
        QPlainTextEdit,
        QPushButton,
        QVBoxLayout,
    )


class PipInstallerWindow(QDialog):
    _instance: ClassVar[PipInstallerWindow | None] = None

    @classmethod
    def show_window(cls) -> None:
        if cls._instance is None:
            cls._instance = cls()
        cls._instance.show()
        cls._instance.raise_()

    def __init__(self) -> None:
        super().__init__(Gui.getMainWindow())
        self.setWindowTitle(QT_TRANSLATE_NOOP("PipInstaller", "Pip Installer"))
        self.setMinimumSize(600, 400)

        layout = QVBoxLayout(self)

        top = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText(
            QT_TRANSLATE_NOOP(
                "PipInstaller", "Package names separated by space"
            )
        )
        self.install_btn = QPushButton(
            QT_TRANSLATE_NOOP("PipInstaller", "Install")
        )
        self.install_btn.clicked.connect(self._start_install)
        top.addWidget(self.input)
        top.addWidget(self.install_btn)
        layout.addLayout(top)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)

    def _start_install(self) -> None:
        text = self.input.text().strip()
        if not text:
            return
        packages = text.split()
        self.input.setEnabled(False)
        self.install_btn.setEnabled(False)
        self.log.clear()

        self._worker = PipWorker(packages)
        self._worker.log_line.connect(self._append_log)
        self._worker.finished_with_code.connect(self._on_finished)
        self._worker.start()

    def _append_log(self, text: str) -> None:
        self.log.appendPlainText(text.rstrip())

    def _on_finished(self, code: int) -> None:
        self.input.setEnabled(True)
        self.install_btn.setEnabled(True)
        self.log.appendPlainText(f"\nProcess finished with exit code {code}")
