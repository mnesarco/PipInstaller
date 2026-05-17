# SPDX-License-Identifier: LGPL-2.1-or-later

from __future__ import annotations

from contextlib import suppress
from typing import ClassVar

import FreeCAD as App  # type: ignore

from .pip_gui import PipOpenGuiCommand


class PipCommandManager:
    _instance: ClassVar[PipCommandManager | None] = None

    def modifyMenuBar(self) -> list[dict[str, str]]:
        return [{"insert": PipOpenGuiCommand.Name, "menuItem": "Std_DlgParameter"}]

    @classmethod
    def install(cls) -> None:
        if App.GuiUp and cls._instance is None:
            PipOpenGuiCommand.Install()
            cls._instance = PipCommandManager()
            App.Gui.addWorkbenchManipulator(cls._instance)
            with suppress(Exception):
                App.Gui.activeWorkbench().reloadActive()
