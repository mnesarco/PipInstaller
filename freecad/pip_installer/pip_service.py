# SPDX-License-Identifier: LGPL-2.1-or-later

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlparse

import FreeCAD as App  # type: ignore

if TYPE_CHECKING:
    from PySide6 import QtNetwork
    from PySide6.QtCore import QObject, QThread, QUrl, Signal
else:
    from PySide import QtNetwork
    from PySide.QtCore import QObject, QThread, QUrl, Signal

preferences = App.ParamGet("User parameter:BaseApp/Preferences/Addons")


class PipWorker(QThread):
    log_line = Signal(str)
    finished_with_code = Signal(int)

    def __init__(
        self,
        packages: list[str],
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._packages = packages

    def run(self) -> None:
        self.log_line.emit(f"Installing: {' '.join(self._packages)}\n")
        try:
            vendor_path = _get_pip_target_directory()
            args = [
                "install",
                "--upgrade",
                "--target",
                str(vendor_path),
                *self._packages,
            ]
            proc = subprocess.Popen(
                _create_pip_call(args),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            for line in proc.stdout or []:
                self.log_line.emit(line)
            proc.wait()
            self.finished_with_code.emit(proc.returncode)
        except Exception as e:
            self.log_line.emit(f"Error: {e}\n")
            self.finished_with_code.emit(-1)
            raise


# +-----------------------------------------------------+
# | Code borrowed from AddonManager with minor changes. |
# +-----------------------------------------------------+


def _get_pip_target_directory() -> Path:
    """Get the default location to install new pip packages"""
    major, minor, _ = platform.python_version_tuple()
    snap_package = os.getenv("SNAP_REVISION")

    if snap_package:
        import site

        vendor_path = Path(site.getusersitepackages())
    else:
        vendor_path = (
            Path(App.getUserAppDataDir())
            / "AdditionalPythonPackages"
            / f"py{major}{minor}"
        )

    if not vendor_path.exists():
        vendor_path.mkdir(parents=True)

    return vendor_path.absolute()


def _remove_options_and_arg(
    call_args: list[str],
    deny_args: list[str],
) -> list[str]:
    """Removes a set of options and their only argument from a pip call.
    This is necessary as the pip binary in the snap package is called with
    the --user option, which is not compatible with some other options such
    as --target and --path. We then have to remove e.g. target --path and
    its argument, if present."""
    index = 0
    n = len(call_args)
    out = []
    while index < n:
        if call_args[index] in deny_args:
            index += 2
            continue
        out.append(call_args[index])
        index += 1
    return out


def _in_venv() -> bool:
    return hasattr(sys, "real_prefix") or (
        hasattr(sys, "base_prefix") and sys.base_prefix != sys.prefix
    )


def _using_system_pip_installation_location() -> bool:
    """If we are in a virtual environment, or other sort of container, there's no need to use a
    custom pip installation location."""
    snap_package = os.getenv("SNAP_REVISION")
    appimage = os.getenv("APPIMAGE")
    if snap_package or appimage or _in_venv():
        return True
    return False


def _create_pip_call(args: list[str]) -> list[str]:
    """Choose the correct mechanism for calling pip on each platform. It currently supports
    either `python -m pip` (most environments) or `pip` (Snap packages). Returns a list
    of arguments suitable for passing directly to subprocess.Popen and related functions."""
    snap_package = os.getenv("SNAP_REVISION")
    appimage = os.getenv("APPIMAGE")

    if _using_system_pip_installation_location():
        args = _remove_options_and_arg(args, ["--target", "--path"])
    elif "--target" in args or "--path" in args:
        # If we are not running in some sort of container and are instead trying to install to a
        # specific directory, pip will complain because it doesn't know that we're effectively
        # using this as a virtual env: it's not accessible to non-FreeCAD installations (at least,
        # not without some extra work on the user's part). So add the --break-system-packages flag
        # so pip will allow us to write to the --target directory
        if "install" in args:
            args.append("--break-system-packages")

    if snap_package:
        call_args = ["pip", "--disable-pip-version-check"]
    elif appimage:
        python_exe = Path(App.getHomePath()) / "bin" / "python"
        call_args = [
            str(python_exe),
            "-m",
            "pip",
            "--disable-pip-version-check",
        ]
    else:
        python_exe = _get_python_exe()
        if not python_exe:
            raise RuntimeError(
                "Could not locate Python executable on this system"
            )
        call_args = [
            str(python_exe),
            "-m",
            "pip",
            "--disable-pip-version-check",
        ]

    use_proxy, host, port = _get_proxy()
    if use_proxy:
        # noinspection HttpUrlsUsage
        call_args.extend(["--proxy", f"http://{host}:{port}"])

    if "install" in args:
        constraints = preferences.GetString("pip_constraints_path", "")
        if not constraints:
            App.Console.PrintWarning(
                "pip constraints explicitly disabled by unsetting 'pip_constraints_path'\n"
            )
        else:
            parsed_url = urlparse(constraints)
            major = sys.version_info.major
            minor = sys.version_info.minor
            expected_rel_path = f"{major}.{minor}/constraints.txt"
            if parsed_url.scheme == "https":
                # The only supported remote scheme is https, and this is the default setup
                if not constraints.endswith("/"):
                    constraints += "/"
                constraints += expected_rel_path
            else:
                # If it wasn't https, treat it like it's a local path
                constraints = os.path.join(
                    constraints, expected_rel_path.replace("/", os.path.sep)
                )
            args.extend(["--constraint", constraints])

    call_args.extend(args)
    return call_args


def _get_python_exe() -> Path | None:
    prefs = App.ParamGet("User parameter:BaseApp/Preferences/PythonConsole")
    python_exe = prefs.GetString("ExternalPythonExecutable", "Not set")

    fc_dir = Path(App.getHomePath())
    candidates = ("python3", "python", "python3.exe", "python.exe")

    if (
        not python_exe
        or python_exe == "Not set"
        or not Path(python_exe).exists()
    ):
        for candidate in candidates:
            if (p := fc_dir / "bin" / candidate).exists():
                return p

    if candidate := shutil.which("python3"):
        return Path(candidate)

    if candidate := shutil.which("python"):
        return Path(candidate)

    return None


def _get_proxy() -> tuple[bool, str, int]:
    proxy_type = preferences.GetString("proxy_type", "")
    use_proxy = False
    host = ""
    port = 8080

    if proxy_type == "system":
        url = preferences.GetString("status_test_url", "")
        query = QtNetwork.QNetworkProxyQuery(QUrl(url))
        proxies = QtNetwork.QNetworkProxyFactory.systemProxyForQuery(query)
        if (
            proxies
            and proxies[0]
            and proxies[0].hostName()
            and proxies[0].port() > 0
        ):
            use_proxy = True
            host = proxies[0].hostName()
            port = proxies[0].port()
    elif proxy_type == "custom":
        use_proxy = True
        host = preferences.GetString("proxy_host", "")
        port = preferences.GetString("proxy_port", 8080)

    return use_proxy, host, port
