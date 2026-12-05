"""Subprocess helpers. Commands are argument lists and never a shell string."""

from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

from converters.base import CancelledError, ConverterError


def kill_process_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            shell=False,
            timeout=15,
            check=False,
        )
    else:
        proc.kill()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


class ProcessRegistry:
    def __init__(self) -> None:
        self._procs: dict[str, list[subprocess.Popen]] = {}
        self._lock = __import__("threading").Lock()

    def register(self, item_id: str, proc: subprocess.Popen) -> None:
        with self._lock:
            self._procs.setdefault(item_id, []).append(proc)

    def kill(self, item_id: str) -> None:
        with self._lock:
            procs = self._procs.pop(item_id, [])
        for proc in procs:
            try:
                kill_process_tree(proc)
            except Exception:
                pass

    def discard(self, item_id: str, proc: subprocess.Popen) -> None:
        with self._lock:
            current = self._procs.get(item_id, [])
            self._procs[item_id] = [item for item in current if item is not proc]


def public_tool_error(text: str) -> str:
    cleaned = text.replace("\x00", " ")
    cleaned = re.sub(r"(?i)(password|passwd)\s*[:=]\s*\S+", "password=[redacted]", cleaned)
    cleaned = re.sub(r"[A-Za-z]:\\[^\s\"']+", "[path]", cleaned)
    cleaned = re.sub(r"(?:^|(?<=\s))/[^\s\"']+", "[path]", cleaned)
    cleaned = " ".join(cleaned.split())
    if not cleaned:
        return "The converter reported a failure."
    return cleaned[-240:]


def run_command(
    args: list[str],
    *,
    timeout: float,
    cwd: Path,
    cancel_event,
    item_id: str,
    processes: ProcessRegistry | None,
    on_tick=None,
) -> None:
    if not isinstance(args, list) or not args or not all(isinstance(part, str) for part in args):
        raise ConverterError("CONVERTER_FAILED", "The converter command was rejected.")
    err_path = cwd / "tool-stderr.txt"
    err_handle = err_path.open("wb")
    proc: subprocess.Popen | None = None
    try:
        proc = subprocess.Popen(
            args,
            cwd=str(cwd),
            shell=False,
            stdout=subprocess.DEVNULL,
            stderr=err_handle,
            stdin=subprocess.DEVNULL,
        )
        if processes is not None:
            processes.register(item_id, proc)
        started = time.monotonic()
        while proc.poll() is None:
            if cancel_event is not None and cancel_event.is_set():
                if processes is not None:
                    processes.kill(item_id)
                else:
                    kill_process_tree(proc)
                raise CancelledError()
            if time.monotonic() - started > timeout:
                if processes is not None:
                    processes.kill(item_id)
                else:
                    kill_process_tree(proc)
                raise ConverterError("TIMEOUT", "Conversion timed out.", retryable=True)
            if on_tick is not None:
                on_tick()
            time.sleep(0.25)
        if proc.returncode != 0:
            err_handle.flush()
            raw = err_path.read_bytes()[-4000:] if err_path.exists() else b""
            raise ConverterError("CONVERTER_FAILED", public_tool_error(raw.decode("utf-8", "replace")))
    finally:
        err_handle.close()
        if proc is not None and processes is not None:
            processes.discard(item_id, proc)
