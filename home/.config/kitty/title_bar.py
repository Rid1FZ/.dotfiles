from __future__ import annotations

import getpass
import os
import shlex
import socket
from typing import TYPE_CHECKING, Any, Final

from kitty.fast_data_types import add_timer, set_os_window_title

if TYPE_CHECKING:
    from collections.abc import Sequence

    from kitty.boss import Boss
    from kitty.child import Child, ProcessDesc
    from kitty.tabs import TabManager
    from kitty.window import Window

USER: Final[str] = getpass.getuser()
HOST: Final[str] = socket.gethostname().split(".", 1)[0]

SHELL_NAMES: Final[frozenset[str]] = frozenset(
    {"zsh", "bash", "sh", "dash", "fish", "ksh"}
)
CONTAINER_WRAPPERS: Final[frozenset[str]] = frozenset(
    {"podman", "toolbox", "distrobox"}
)
SHELL_OPS: Final[frozenset[str]] = frozenset(
    {"|", "||", "&&", ";", "&", "(", ")", "{", "}", "!"}
)
PRECOMMANDS: Final[frozenset[str]] = frozenset(
    {"command", "builtin", "nocorrect", "noglob", "exec", "time", "env"}
)

PENDING_OS_WINDOWS: set[int] = set()
STARTED_CMD: dict[int, str] = {}


def _sanitize_title(text: str) -> str:
    # Collapse control characters/newlines and replace invalid UTF-8 surrogates
    cleaned: str = "".join(" " if ord(ch) < 32 or ord(ch) == 127 else ch for ch in text)
    return cleaned.encode("utf-8", errors="replace").decode("utf-8")


def _cmd_from_shell_cmdline(cmdline: str) -> str:
    try:
        lexer = shlex.shlex(cmdline, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        lexer.commenters = ""
        tokens: list[str] = list(lexer)
    except ValueError:
        tokens = cmdline.split()

    skip_next: bool = False
    for tok in tokens:
        if skip_next:
            skip_next = False
            continue
        if tok in ("-u", "--unset"):
            skip_next = True
            continue
        if not tok or tok in SHELL_OPS or tok in PRECOMMANDS or tok.startswith("-"):
            continue
        # Skip leading environment assignments like FOO=bar
        if "=" in tok and not tok.startswith(("=", "/", ".")):
            if tok.split("=", 1)[0].isidentifier():
                continue
        return os.path.basename(tok).lstrip("-")
    return ""


def _active_cmd_and_cwd(window: Window) -> tuple[str, str]:
    cmd: str = ""
    cwd: str = ""
    child: Child | None = getattr(window, "child", None)

    if child is not None:
        fg: list[ProcessDesc]
        try:
            fg = child.foreground_processes
        except OSError:
            fg = []

        for proc in fg:
            cmdline: Sequence[str] | None = proc.get("cmdline")
            if not cmd and cmdline and cmdline[0]:
                cmd = os.path.basename(cmdline[0]).lstrip("-")
            proc_cwd: str | None = proc.get("cwd")
            if not cwd and proc_cwd:
                cwd = proc_cwd
            if cmd and cwd:
                break

    if not cwd:
        try:
            cwd = window.cwd_of_child or ""
        except OSError:
            cwd = ""

    if not cmd and child is not None:
        argv: Sequence[str] | None = getattr(child, "argv", None)
        if argv and argv[0]:
            cmd = os.path.basename(argv[0]).lstrip("-")

    if not cmd:
        cmd = "kitty"

    # Prefer OSC 133;C / kitten run-shell state for containers or when /proc lags
    started: str | None = STARTED_CMD.get(window.id)
    if cmd in CONTAINER_WRAPPERS:
        if getattr(window, "at_prompt", False):
            cmd = "zsh"
        else:
            cmd = (
                started
                or _cmd_from_shell_cmdline(
                    getattr(window, "last_cmd_cmdline", "") or ""
                )
                or "zsh"
            )
    elif started and cmd in SHELL_NAMES:
        cmd = started

    return cmd, cwd


def _is_active_in_os_window(boss: Boss, window: Window) -> bool:
    tm: TabManager | None = boss.os_window_map.get(window.os_window_id)
    return tm is not None and tm.active_window is window


def _schedule_os_window_update(boss: Boss, os_window_id: int) -> None:
    if os_window_id in PENDING_OS_WINDOWS:
        return
    PENDING_OS_WINDOWS.add(os_window_id)

    def _apply(_timer_id: int | None) -> None:
        PENDING_OS_WINDOWS.discard(os_window_id)
        tm: TabManager | None = boss.os_window_map.get(os_window_id)
        if tm is None:
            return
        w: Window | None = tm.active_window
        if w is None:
            return

        # Respect explicit --title overrides (e.g., htop-launcher, nvim-launcher)
        override: str | None = getattr(w, "override_title", None)
        if override:
            set_os_window_title(os_window_id, _sanitize_title(override))
            return

        cmd, cwd = _active_cmd_and_cwd(w)
        title: str = (
            f"{USER}@{HOST}: {cwd} ({cmd})" if cwd else f"{USER}@{HOST} ({cmd})"
        )
        set_os_window_title(os_window_id, _sanitize_title(title))

    # 50ms delay ensures this runs after Kitty's own titlebar updates complete
    if not add_timer(_apply, 0.05, False):
        PENDING_OS_WINDOWS.discard(os_window_id)


def on_load(boss: Boss, data: dict[str, Any]) -> None:
    for os_window_id in list(boss.os_window_map):
        _schedule_os_window_update(boss, os_window_id)


def on_focus_change(boss: Boss, window: Window, data: dict[str, Any]) -> None:
    if data.get("focused") and _is_active_in_os_window(boss, window):
        _schedule_os_window_update(boss, window.os_window_id)


def on_title_change(boss: Boss, window: Window, data: dict[str, Any]) -> None:
    if _is_active_in_os_window(boss, window):
        _schedule_os_window_update(boss, window.os_window_id)


def on_tab_bar_dirty(boss: Boss, window: Window | None, data: dict[str, Any]) -> None:
    tm: TabManager | None = data.get("tab_manager")
    if tm is not None:
        _schedule_os_window_update(boss, tm.os_window_id)
    elif window is not None:
        _schedule_os_window_update(boss, window.os_window_id)


def on_cmd_startstop(boss: Boss, window: Window, data: dict[str, Any]) -> None:
    is_start: bool = bool(data.get("is_start"))
    if is_start:
        raw_cmdline: object = data.get("cmdline")
        if isinstance(raw_cmdline, str):
            parsed: str = _cmd_from_shell_cmdline(raw_cmdline)
            if parsed:
                STARTED_CMD[window.id] = parsed
    else:
        STARTED_CMD.pop(window.id, None)

    os_window_id: int = window.os_window_id
    if is_start:
        tm: TabManager | None = boss.os_window_map.get(os_window_id)
        if tm is not None:
            tm.mark_tab_bar_dirty()
    else:

        def _redraw_tab_bar(_timer_id: int | None) -> None:
            tm_inner: TabManager | None = boss.os_window_map.get(os_window_id)
            if tm_inner is not None:
                tm_inner.mark_tab_bar_dirty()

        add_timer(_redraw_tab_bar, 0.02, False)

    if _is_active_in_os_window(boss, window):
        _schedule_os_window_update(boss, os_window_id)


def on_close(boss: Boss, window: Window, data: dict[str, Any]) -> None:
    STARTED_CMD.pop(window.id, None)
    _schedule_os_window_update(boss, window.os_window_id)
