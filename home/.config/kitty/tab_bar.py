from __future__ import annotations

import os
import shlex
from typing import TYPE_CHECKING, Final

from kitty.fast_data_types import get_boss, wcswidth
from kitty.tab_bar import as_rgb, draw_title
from kitty.utils import color_as_int

if TYPE_CHECKING:
    from collections.abc import Sequence

    from kitty.boss import Boss
    from kitty.fast_data_types import Screen
    from kitty.tab_bar import DrawData, ExtraData, TabBarData
    from kitty.tabs import Tab
    from kitty.window import Window

BLUE: Final[int] = as_rgb(0x89B4FA)
LAVENDER: Final[int] = as_rgb(0xB4BEFE)
PINK: Final[int] = as_rgb(0xF5C2E7)

LEFT_CAP: Final[str] = "█ "
LEFT_CAP_WIDTH: Final[int] = wcswidth(LEFT_CAP)

MODE_INDICATORS: Final[dict[str, tuple[int, str]]] = {
    "": (LAVENDER, ""),
    "prefix": (PINK, ""),
    "tab_nav": (PINK, ""),
}

CONTAINER_WRAPPERS: Final[frozenset[str]] = frozenset(
    {"podman", "toolbox", "distrobox"}
)
_SHELL_OPS: Final[frozenset[str]] = frozenset(
    {"|", "||", "&&", ";", "&", "(", ")", "{", "}", "!"}
)
_PRECOMMANDS: Final[frozenset[str]] = frozenset(
    {"command", "builtin", "nocorrect", "noglob", "exec", "time", "env"}
)


def _cmd_from_cmdline(cmdline: str) -> str:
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
        if not tok or tok in _SHELL_OPS or tok in _PRECOMMANDS or tok.startswith("-"):
            continue
        if "=" in tok and not tok.startswith(("=", "/", ".")):
            if tok.split("=", 1)[0].isidentifier():
                continue
        return os.path.basename(tok).lstrip("-")
    return ""


def _container_fallback_exe(argv: Sequence[str] | None) -> str:
    if not argv:
        return "zsh"
    for arg in argv:
        if arg.startswith("--shell="):
            shell_val: str = arg.split("=", 1)[1].strip()
            if shell_val:
                return os.path.basename(shell_val.split()[0]).lstrip("-")
    if "--" in argv:
        idx: int = list(argv).index("--")
        tail: list[str] = list(argv)[idx + 1 :]
        if tail and os.path.basename(tail[0]) != "kitten":
            return os.path.basename(tail[0]).lstrip("-")
    return "zsh"


def _container_exe_for_tab(tab: TabBarData) -> str | None:
    if tab.tab_id < 0:
        return None
    boss: Boss | None = get_boss()
    if boss is None:
        return None
    real_tab: Tab | None = boss.tab_for_id(tab.tab_id)
    if real_tab is None:
        return None
    active_win: Window | None = real_tab.active_window
    if active_win is None:
        return None

    child: object | None = getattr(active_win, "child", None)
    argv: Sequence[str] | None = getattr(child, "argv", None)
    root_exe: str = os.path.basename(argv[0]).lstrip("-") if argv and argv[0] else ""
    if root_exe not in CONTAINER_WRAPPERS:
        return None

    fallback: str = _container_fallback_exe(argv)
    if getattr(active_win, "at_prompt", False):
        return fallback

    last_cmd: str = getattr(active_win, "last_cmd_cmdline", "") or ""
    parsed: str = _cmd_from_cmdline(last_cmd)
    return parsed or fallback


def _draw_left_cap(screen: Screen, bg: int) -> bool:
    if screen.columns < LEFT_CAP_WIDTH:
        return False

    orig_fg: int = screen.cursor.fg
    orig_bg: int = screen.cursor.bg
    orig_bold: bool = screen.cursor.bold
    orig_italic: bool = screen.cursor.italic

    screen.cursor.bold = False
    screen.cursor.italic = False
    screen.cursor.bg = bg
    screen.cursor.fg = BLUE
    screen.draw(LEFT_CAP)

    screen.cursor.fg = orig_fg
    screen.cursor.bg = orig_bg
    screen.cursor.bold = orig_bold
    screen.cursor.italic = orig_italic
    return True


def _draw_right_status(screen: Screen, bg: int) -> int | None:
    boss: Boss | None = get_boss()
    mode: str = boss.mappings.current_keyboard_mode_name if boss is not None else ""
    color, icon = MODE_INDICATORS.get(mode, (LAVENDER, ""))

    icon_segment: str = f" {icon}  "
    cap_segment: str = "█"
    right_width: int = wcswidth(icon_segment) + wcswidth(cap_segment)
    if screen.columns < right_width:
        return None

    target_x: int = screen.columns - right_width
    screen.cursor.bold = False
    screen.cursor.italic = False
    screen.cursor.bg = bg

    if screen.cursor.x < target_x:
        screen.cursor.fg = bg
        screen.draw(" " * (target_x - screen.cursor.x))
    else:
        # Pin indicator to the right edge even when tabs overflow
        screen.cursor.x = target_x

    screen.cursor.fg = color
    screen.draw(icon_segment)
    screen.cursor.fg = BLUE
    screen.draw(cap_segment)
    return target_x


def draw_tab(
    draw_data: DrawData,
    screen: Screen,
    tab: TabBarData,
    before: int,
    max_title_length: int,
    index: int,
    is_last: bool,
    extra_data: ExtraData,
) -> int:
    bg: int = as_rgb(color_as_int(draw_data.default_bg))
    effective_max: int = max_title_length

    if index == 1 and _draw_left_cap(screen, bg):
        before = screen.cursor.x
        effective_max = max(1, max_title_length - LEFT_CAP_WIDTH)

    container_exe: str | None = _container_exe_for_tab(tab)
    if container_exe is not None:
        active_template: str | None = (
            draw_data.active_title_template.replace("{tab.active_exe}", "{title}")
            if draw_data.active_title_template is not None
            else None
        )
        draw_data = draw_data._replace(
            title_template=draw_data.title_template.replace(
                "{tab.active_exe}", "{title}"
            ),
            active_title_template=active_template,
        )
        tab = tab._replace(title=container_exe)

    # Reserve 1 cell for the trailing separator space between tabs
    title_max: int = max(1, effective_max - 1)

    if before < screen.columns:
        draw_title(draw_data, screen, tab, index, title_max)

        prev_x: int = screen.cursor.x
        if prev_x - before > title_max:
            trunc_x: int = max(before, min(before + title_max - 1, screen.columns - 1))
            screen.cursor.x = trunc_x
            screen.draw("…")
            trailing: int = min(prev_x, screen.columns) - screen.cursor.x
            if trailing > 0:
                screen.cursor.bg = bg
                screen.draw(" " * trailing)
                screen.cursor.x = trunc_x + 1

        if screen.cursor.x < screen.columns:
            screen.cursor.bg = bg
            screen.draw(" ")

    end: int = screen.cursor.x

    if is_last and not extra_data.for_layout:
        right_start: int | None = _draw_right_status(screen, bg)
        if right_start is not None:
            end = min(end, right_start)

    return end
