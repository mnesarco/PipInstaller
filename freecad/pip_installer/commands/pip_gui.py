# SPDX-License-Identifier: LGPL-2.1-or-later

from typing import ClassVar

import FreeCAD as App  # type: ignore
from PySide.QtCore import QT_TRANSLATE_NOOP  # type: ignore

from ..resources import Resources


class PipOpenGuiCommand:
    Name: ClassVar[str] = "PipInstallerOpen"

    def GetResources(self) -> dict[str, str]:
        return {
            "Pixmap": Resources.icon("PipInstaller.svg"),
            "MenuText": QT_TRANSLATE_NOOP(
                "PipInstaller",
                "Python package installer",
            ),
            "ToolTip": QT_TRANSLATE_NOOP(
                "PipInstaller",
                "Open pip installer window",
            ),
        }

    def Activated(self) -> None:
        from ..pip_window import PipInstallerWindow

        PipInstallerWindow.show_window()

    def IsActive(self) -> bool:
        return True

    @classmethod
    def Install(cls) -> None:
        if App.GuiUp:
            App.Gui.addCommand(cls.Name, cls())
