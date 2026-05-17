# SPDX-License-Identifier: LGPL-2.1-or-later

from .resources import Resources
from .commands import PipCommandManager

Resources.gui_register_icons()
Resources.gui_register_translations()
PipCommandManager.install()
