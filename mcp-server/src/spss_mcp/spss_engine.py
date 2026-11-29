"""Persistent local SPSS worker, isolated from MCP's stdout and Python ABI."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import queue
import subprocess
import threading


class SPSSError(Exception):
    """Actionable local SPSS failure."""


class SPSSCommandError(SPSSError):
    """SPSS rejected a command; the worker and active dataset remain usable."""


_PYTHON_NAMES = ("python.exe", "python3", "python")
_HOME_FOLDERS = ("Python3", "Python3/bin", "Python", "Python/bin", "bin", "")
# Standard install roots (globs); searched only when nothing is configured.
_INSTALL_GLOBS = {
    "nt": [r"C:/Program Files/IBM/SPSS Statistics/*", r"C:/Program Files/IBM/SPSS/Statistics/*",
           r"C:/Program Files/IBM/SPSS Statistics*", r"D:/Program Files/IBM/SPSS Statistics/*",
           r"D:/Program Files/IBM/SPSS/Statistics/*"],
    "darwin": ["/Applications/IBM SPSS Statistics*", "/Applications/IBM/SPSS Statistics*",
               "/Applications/IBM SPSS Statistics*/SPSS Statistics.app/Contents",
               "/Applications/IBM SPSS Statistics*/*.app/Contents"],
    "linux": ["/opt/IBM/SPSS/Statistics/*", "/opt/IBM/SPSS Statistics/*", "/opt/IBM/SPSS*"],
}


def _home_candidates(base):
    return [base / folder / name for folder in _HOME_FOLDERS for name in _PYTHON_NAMES]


def _version_key(path):
    import re
    return [int(n) for n in re.findall(r"\d+", str(path))]


def find_spss_python(spss_home=None):
    """Return (interpreter or None, searched descriptions).

    Precedence: SPSS_PYTHON, then spss_home/SPSS_HOME, then (unless
    SPSS_AUTODETECT=0) standard install locations, newest version first.
    Explicit configuration never falls back to auto-detection.
    """
    import glob
    import sys
    configured = os.environ.get("SPSS_PYTHON")
    home = spss_home or os.environ.get("SPSS_HOME")
    if configured:
        path = Path(configured).expanduser()
        ok = path.is_absolute() and path.is_file()
        return (path.resolve() if ok else None), [f"SPSS_PYTHON={configured}"]
    if home:
        base = Path(home).expanduser()
        found = next((c.resolve() for c in _home_candidates(base) if c.is_absolute() and c.is_file()), None)
        return found, [f"SPSS_HOME={home}"]
    if os.environ.get("SPSS_AUTODETECT", "1") == "0":
        return None, ["auto-detection disabled (SPSS_AUTODETECT=0)"]
    key = "nt" if os.name == "nt" else ("darwin" if sys.platform == "darwin" else "linux")
    roots = sorted({r for pattern in _INSTALL_GLOBS[key] for r in glob.glob(pattern)},
                   key=_version_key, reverse=True)
    for root in roots:
        found = next((c.resolve() for c in _home_candidates(Path(root)) if c.is_file()), None)
        if found:
            return found, [f"auto-detected under {root}"]
    return None, ["standard locations: " + ", ".join(_INSTALL_GLOBS[key])]


class SPSSEngine:
    def __init__(self):
        self._proc = None
        self._responses = queue.Queue()
        self._lock = threading.RLock()
        self._reader = None

    def connect(self, spss_home=None):
        with self._lock:
            if self.is_connected():
                return self.status()
            self.disconnect()
            interpreter, searched = find_spss_python(spss_home)
            if interpreter is None:
                raise SPSSError(
                    "IBM SPSS runtime not found. Install licensed IBM SPSS Statistics with Python "
                    "Integration and set SPSS_PYTHON to its absolute Python executable path (or set "
                    "SPSS_HOME). Run `spss-mcp --doctor` to diagnose. Searched: " + "; ".join(searched))
            self._interpreter = str(interpreter)
            try:
                self._timeout = float(os.environ.get("SPSS_TIMEOUT", "120"))
                if not math.isfinite(self._timeout) or not 0 < self._timeout <= 3600:
                    raise ValueError()
            except ValueError as exc:
                raise SPSSError("SPSS_TIMEOUT must be a number greater than 0 and at most 3600 seconds.") from exc
            try:
                self._proc = subprocess.Popen(
                    [str(interpreter), "-u", str(Path(__file__).with_name("spss_worker.py"))],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=None,
                    text=True, encoding="utf-8", errors="strict", bufsize=1,
                    env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                )
                self._responses = queue.Queue()
                self._reader = threading.Thread(target=self._read, args=(self._proc, self._responses), daemon=True)
                self._reader.start()
                reply = self._receive()
                if reply.get("status") != "ready":
                    raise SPSSError("SPSS worker did not become ready.")
            except (OSError, SPSSError) as exc:
                self.disconnect()
                raise SPSSError(f"Could not start SPSS Python Integration: {exc}") from exc
            return self.status()

    @staticmethod
    def _read(proc, responses):
        try:
            for line in proc.stdout:
                responses.put(line)
        except (OSError, UnicodeError):
            pass
        finally:
            responses.put(None)

    def _receive(self):
        try:
            line = self._responses.get(timeout=self._timeout)
            if line is None:
                raise SPSSError("SPSS worker exited; check the runtime and license. Reconnect before retrying.")
            reply = json.loads(line)
            if not isinstance(reply, dict) or not isinstance(reply.get("ok"), bool):
                raise ValueError("invalid response envelope")
            if not reply["ok"]:
                raise SPSSCommandError(str(reply.get("error", "SPSS execution failed")))
            return reply
        except queue.Empty as exc:
            raise SPSSError("SPSS worker timed out. Command outcome is unknown; inspect saved data before retrying.") from exc
        except (ValueError, TypeError) as exc:
            raise SPSSError("Invalid SPSS worker response; reconnect before retrying.") from exc

    def _command(self, request):
        with self._lock:
            if not self.is_connected():
                raise SPSSError("Not connected to IBM SPSS. Call spss_connect; install SPSS and configure SPSS_PYTHON if necessary.")
            try:
                self._proc.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
                self._proc.stdin.flush()
                reply = self._receive()
                key, expected = {
                    "execute": ("output", str),
                    "get_variables": ("variables", list),
                    "get_case_count": ("count", int),
                    "export_log": ("path", str),
                    "clear_log": ("cleared", int),
                }[request["cmd"]]
                if key not in reply or type(reply[key]) is not expected:
                    raise SPSSError("Invalid SPSS worker response payload; reconnect before retrying.")
                return reply
            except SPSSCommandError:
                # The worker answered normally: keep it (and the loaded data) alive.
                raise
            except (OSError, SPSSError) as exc:
                self.disconnect()
                raise SPSSError(str(exc)) from exc

    def execute(self, syntax, *, capture=True):
        if not isinstance(syntax, str) or not syntax.strip() or len(syntax) > 1_000_000 or "\x00" in syntax:
            raise SPSSError("Syntax must contain 1–1,000,000 characters without NUL bytes.")
        return self._command({"cmd": "execute", "syntax": syntax, "capture": capture})["output"]

    def get_variable_info(self):
        return self._command({"cmd": "get_variables"})["variables"]

    def get_case_count(self):
        return self._command({"cmd": "get_case_count"})["count"]

    def export_log(self, path, fmt):
        """Write the output captured in this session to a new html or txt file."""
        return self._command({"cmd": "export_log", "path": path, "format": fmt})["path"]

    def clear_log(self):
        return self._command({"cmd": "clear_log"})["cleared"]

    def is_connected(self):
        return self._proc is not None and self._proc.poll() is None

    def status(self):
        result = {"status": "connected" if self.is_connected() else "disconnected", "backend": "local_worker"}
        if self.is_connected() and getattr(self, "_interpreter", None):
            result["spss_python"] = self._interpreter
        return result

    def disconnect(self):
        with self._lock:
            proc, self._proc = self._proc, None
            if proc:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
                for stream in (proc.stdin, proc.stdout):
                    if stream:
                        stream.close()
                if self._reader:
                    self._reader.join(timeout=2)
            return {"status": "disconnected"}
