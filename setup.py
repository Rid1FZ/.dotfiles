#!/usr/bin/env python3
"""
Dotfiles bootstrapper — deploys a dotfiles repository to the specified directory according
to the SPECS configuration dict. Supports copy, symlink, and command steps, with dry-run,
verbose output, resume-on-failure, and a runtime dotfiles directory override.

Step types:
  CMD             run a shell command
  COPY / LINK     glob sources, mirrored under TARGET_DIR
  COPY_EXPLICIT   list of entries, each with its own destination
  LINK_EXPLICIT   the same, but symlinked

Example `SPECS`:
```python
SPECS: Spec = {
    "DOTFILES_DIR": "$HOME/Projects/dotfiles",
    "DOTFILES_REMOTE": "https://github.com/user/dotfiles.git",
    "TARGET_DIR": "$HOME",
    "SETUP": [
        {"CMD": "mkdir -p $HOME/.local/bin"},
        {
            "COPY": {
                "SRC_GLOBS": [".local/share/applications/*"],
                "SRC_ROOT": "home",  # relative to DOTFILES_DIR
                "IGNORE_GLOBS": ["*.md"],
                "IF_EXISTS": "backup",  # "backup", "remove" or "ignore" (default)
            }
        },
        {
            "LINK": {
                "SRC_GLOBS": [".zshrc", ".config/*"],
                "SRC_ROOT": "home",
                "IGNORE_GLOBS": [".config/mimeapps.list"],
                "IF_EXISTS": "backup",
                "RECURSIVE": False,  # True links files one by one
            }
        },
        {
            "COPY_EXPLICIT": {
                "ENTRIES": [
                    # A relative DEST is placed under TARGET_DIR
                    {"SRC": ".zshrc", "DEST": "backup/zshrc"},
                    {
                        "SRC": "wallpapers",
                        "DEST": "$HOME/Pictures/wallpapers",
                        "IF_EXISTS": "ignore",  # overrides the step
                    },
                ],
                "SRC_ROOT": "home",
                "IGNORE_GLOBS": ["*.tmp"],
                "IF_EXISTS": "backup",
            }
        },
        {
            "LINK_EXPLICIT": {
                "ENTRIES": [
                    {"SRC": ".config/nvim", "DEST": "~/.config/nvim-test"},
                    {
                        "SRC": ".local/bin",
                        "DEST": "~/bin",
                        "IF_EXISTS": "remove",  # deletes what is there
                        "RECURSIVE": True,  # overrides the step
                    },
                ],
                "SRC_ROOT": "home",
                "IGNORE_GLOBS": ["*.bak"],
                "IF_EXISTS": "backup",
                "RECURSIVE": False,
            }
        },
    ],
}
```

:license: WTFPL – Do What the Fuck You Want to Public License
"""

from __future__ import annotations

__author__ = "Ridwan Faiz"
__license__ = "WTFPL"


import argparse
import filecmp
import json
import os
import shutil
import subprocess
import sys
import types
import typing
from collections.abc import Iterator
from enum import Enum
from pathlib import Path
from typing import Any, Final, Literal, NamedTuple, NotRequired, TypedDict, Union

# ── SPECS ─────────────────────────────────────────────────────────────────────

SPECS: Spec = {
    "DOTFILES_DIR": "$HOME/Projects/dotfiles",
    "DOTFILES_REMOTE": "https://github.com/Rid1FZ/.dotfiles.git",
    "TARGET_DIR": "$HOME",
    "SETUP": [
        {
            "COPY": {
                "SRC_GLOBS": [
                    ".config/mimeapps.list",
                    ".local/share/applications/*",
                    ".local/share/backgrounds/*",
                ],
                "IGNORE_GLOBS": [],
                "SRC_ROOT": "home",
                "IF_EXISTS": "backup",
            }
        },
        {
            "LINK": {
                "SRC_GLOBS": [
                    ".bash_profile",
                    ".bashrc",
                    ".zprofile",
                    ".zshrc",
                    ".ipython",
                    ".config/*",
                    ".local/bin/*",
                ],
                "IGNORE_GLOBS": [".config/mimeapps.list"],
                "SRC_ROOT": "home",
                "RECURSIVE": False,
                "IF_EXISTS": "backup",
            }
        },
    ],
}


# ── Type definitions ──────────────────────────────────────────────────────────

IfExists = Literal["backup", "remove", "ignore"]
"""Valid values for the IF_EXISTS field."""


class Options(TypedDict):
    """Keys shared by every COPY and LINK variant."""

    SRC_ROOT: NotRequired[str]
    IGNORE_GLOBS: NotRequired[list[str]]
    IF_EXISTS: NotRequired[IfExists]


class CopySpec(Options):
    SRC_GLOBS: list[str]


class LinkSpec(CopySpec):
    RECURSIVE: NotRequired[bool]


class Entry(TypedDict):
    """One explicit source and destination."""

    SRC: str
    DEST: str
    IF_EXISTS: NotRequired[IfExists]


class LinkEntry(Entry):
    RECURSIVE: NotRequired[bool]


class CopyExplicitSpec(Options):
    ENTRIES: list[Entry]


class LinkExplicitSpec(Options):
    ENTRIES: list[LinkEntry]
    RECURSIVE: NotRequired[bool]


class CmdStep(TypedDict):
    CMD: str


class CopyStep(TypedDict):
    COPY: CopySpec


class LinkStep(TypedDict):
    LINK: LinkSpec


class CopyExplicitStep(TypedDict):
    COPY_EXPLICIT: CopyExplicitSpec


class LinkExplicitStep(TypedDict):
    LINK_EXPLICIT: LinkExplicitSpec


SetupStep = CmdStep | CopyStep | LinkStep | CopyExplicitStep | LinkExplicitStep
"""A single setup step; exactly one action key per dict."""


class Spec(TypedDict):
    """Top-level SPECS configuration."""

    DOTFILES_DIR: str
    DOTFILES_REMOTE: str
    TARGET_DIR: str
    SETUP: list[SetupStep]


class Job(NamedTuple):
    """One source to be placed at one destination."""

    src: Path
    dst: Path
    if_exists: IfExists
    recursive: bool


# ── Exceptions ────────────────────────────────────────────────────────────────


class DotfilesError(Exception):
    """Base exception for all bootstrapper errors."""


class ConfigError(DotfilesError):
    """Raised for malformed or invalid SPECS configuration."""


class FileOperationError(DotfilesError):
    """Raised when a file system operation fails."""


class CommandError(DotfilesError):
    """Raised when a shell command exits non-zero or cannot be launched."""


# ── Logging ───────────────────────────────────────────────────────────────────


class Level(Enum):
    """Log level: ANSI colour code and whether it goes to stderr."""

    INFO = (94, False)
    SUCCESS = (92, False)
    WARNING = (93, True)
    ERROR = (91, True)
    DEBUG = (95, True)


def log(message: str, level: Level = Level.INFO) -> None:
    color, to_stderr = level.value
    stream = sys.stderr if to_stderr else sys.stdout
    print(f"\033[1m\033[{color}m[{level.name}]\033[0m {message}", file=stream)


# ── Paths ─────────────────────────────────────────────────────────────────────


def expand(raw: str) -> Path:
    """Expand environment variables and ~ in raw."""
    return Path(os.path.expandvars(raw)).expanduser()


def exists(path: Path) -> bool:
    """Return True if path exists, including broken symlinks."""
    return path.exists() or path.is_symlink()


def isdir(path: Path) -> bool:
    """Return True if path is a directory (not a symlink)."""
    return path.is_dir() and not path.is_symlink()


def get_hinder(path: Path) -> Path | None:
    """
    Return the nearest path component that would block file or directory creation,
    or None if the path is unobstructed.
    """
    for part in (path, *path.parents):
        if part.is_dir():
            return None
        if exists(part):
            return part
    return None


def walk_files(src: Path, ignore: set[Path], *, verbose: bool) -> Iterator[Path]:
    """Yield all files under src, skipping paths in ignore."""

    def fail(error: OSError) -> None:
        # walk() silently skips unreadable directories unless told otherwise
        raise FileOperationError(f"Cannot read directory: {error}") from error

    for root, dirs, files in src.walk(on_error=fail):
        dirs[:] = [d for d in dirs if root / d not in ignore]
        for file in (root / name for name in files):
            if file not in ignore:
                yield file
            elif verbose:
                log(f"Skipping (ignored): {file}", Level.DEBUG)


# ── Conflict resolution ───────────────────────────────────────────────────────


# A dry run moves nothing, so the same blocker is found again and again
_reported: set[Path] = set()


def displace(path: Path, if_exists: IfExists, *, verbose: bool, dry_run: bool) -> None:
    """Remove path, or rename it to the next free <name>_N.bak."""
    backup = None
    if if_exists == "backup":
        n = 1
        while exists(backup := path.with_name(f"{path.name}_{n}.bak")):
            n += 1

    action = f"backup: {path} -> {backup}" if backup else f"remove: {path}"
    if dry_run:
        if path not in _reported:
            _reported.add(path)
            log(f"[dry-run] Would {action}")
        return

    try:
        if backup:
            path.rename(backup)
        elif isdir(path):
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)
    except OSError as e:
        raise FileOperationError(f"Failed to {action}: {e}") from e

    if verbose:
        log(f"Done: {action}", Level.SUCCESS)


def clear_hinder(dst: Path, if_exists: IfExists, **flags: bool) -> bool:
    """Clear whatever blocks dst. Return False if dst should be skipped."""
    hinder = get_hinder(dst)
    if hinder is None:
        return True
    if if_exists == "ignore":
        log(f"Skipping {dst}: blocked by {hinder}", Level.ERROR)
        return False
    displace(hinder, if_exists, **flags)
    return True


def clear_destination(dst: Path, if_exists: IfExists, *, verbose: bool, dry_run: bool) -> bool:
    """Clear the way to dst and dst itself. Return False if dst should be skipped."""
    hinder = get_hinder(dst)
    if not clear_hinder(dst, if_exists, verbose=verbose, dry_run=dry_run):
        return False
    # If dst was the hinder, it has been dealt with already
    if hinder == dst or not exists(dst):
        return True
    if if_exists == "ignore":
        if verbose:
            log(f"Skipping (already exists): {dst}", Level.DEBUG)
        return False
    displace(dst, if_exists, verbose=verbose, dry_run=dry_run)
    return True


# ── Copy and link ─────────────────────────────────────────────────────────────


def in_place(src: Path, dst: Path, *, linking: bool) -> bool:
    """Return True if dst is already what placing src there would produce."""
    if linking or src.is_symlink():
        wanted = src if linking else src.readlink()
        return dst.is_symlink() and dst.readlink() == wanted
    return (
        not dst.is_symlink()
        and dst.is_file()
        and src.stat().st_mode == dst.stat().st_mode
        and filecmp.cmp(src, dst, shallow=False)
    )


def place_file(
    src: Path,
    dst: Path,
    if_exists: IfExists,
    *,
    linking: bool,
    verbose: bool,
    dry_run: bool,
) -> None:
    """Copy src to dst, or make dst a symlink to src."""
    if in_place(src, dst, linking=linking):
        if verbose:
            log(f"Already up to date: {dst}", Level.DEBUG)
        return
    if not clear_destination(dst, if_exists, verbose=verbose, dry_run=dry_run):
        return

    verb, past = ("link", "Linked") if linking else ("copy", "Copied")
    pair = f"{dst} -> {src}" if linking else f"{src} -> {dst}"
    if dry_run:
        log(f"[dry-run] Would {verb}: {pair}")
        return

    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if linking:
            dst.symlink_to(src)
        else:
            shutil.copy(src, dst, follow_symlinks=False)
    except OSError as e:
        raise FileOperationError(f"Failed to {verb} {pair}: {e}") from e

    if verbose:
        log(f"{past}: {pair}", Level.SUCCESS)


def make_dir(dst: Path, *, verbose: bool, dry_run: bool) -> None:
    if dry_run:
        log(f"[dry-run] Would create: {dst}")
        return
    try:
        dst.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise FileOperationError(f"Failed to create directory {dst}: {e}") from e
    if verbose:
        log(f"Created: {dst}", Level.SUCCESS)


def run_job(
    job: Job,
    ignore: set[Path],
    *,
    linking: bool,
    verbose: bool,
    dry_run: bool,
) -> None:
    """
    Place one source. Directories are copied file by file, and linked as a whole
    unless the job is recursive.
    """
    src, dst, if_exists, recursive = job
    walk = isdir(src) and (recursive or not linking)

    # Follow symlinks, so that dst can never point back into src
    real_src = src.parent.resolve() / src.name
    real_dst = dst.resolve() if walk else dst.parent.resolve() / dst.name
    if real_dst.is_relative_to(real_src) or real_src.is_relative_to(real_dst):
        raise ConfigError(f"Source and destination overlap: {src} and {dst}")

    flags = {"linking": linking, "verbose": verbose, "dry_run": dry_run}
    if not walk:
        place_file(src, dst, if_exists, **flags)
        return

    if not linking:
        if not clear_hinder(dst, if_exists, verbose=verbose, dry_run=dry_run):
            return
        make_dir(dst, verbose=verbose, dry_run=dry_run)

    for file in walk_files(src, ignore, verbose=verbose):
        place_file(file, dst / file.relative_to(src), if_exists, **flags)


# ── Planning ──────────────────────────────────────────────────────────────────


def plan_step(
    spec: dict[str, Any],
    root: Path,
    target_dir: Path,
    ignore: set[Path],
    *,
    override: IfExists | None,
    verbose: bool,
) -> list[Job]:
    """Turn a glob or explicit step into a list of jobs."""
    default_policy: IfExists = spec.get("IF_EXISTS", "ignore")
    default_recursive: bool = spec.get("RECURSIVE", False)
    jobs: list[Job] = []

    if "ENTRIES" not in spec:
        # dict.fromkeys drops paths matched by more than one glob, keeping order
        matches = dict.fromkeys(m for glob in spec["SRC_GLOBS"] for m in root.glob(glob))
        for src in matches:
            if src in ignore:
                if verbose:
                    log(f"Skipping (ignored): {src}", Level.DEBUG)
                continue
            dst = target_dir / src.relative_to(root)
            jobs.append(Job(src, dst, override or default_policy, default_recursive))
        return jobs

    # Every entry is checked before anything is touched
    for entry in spec["ENTRIES"]:
        src = root / entry["SRC"]
        dst = Path(os.path.normpath(target_dir / expand(entry["DEST"])))
        if not exists(src):
            raise ConfigError(f"SRC does not exist: {src}")
        if dst == target_dir or dst in target_dir.parents:
            raise ConfigError(f"DEST must not be {dst}")
        policy = override or entry.get("IF_EXISTS", default_policy)
        jobs.append(Job(src, dst, policy, entry.get("RECURSIVE", default_recursive)))

    return jobs


# ── Command execution ─────────────────────────────────────────────────────────


def run_command(cmd: str, *, verbose: bool, dry_run: bool) -> None:
    """Run a shell command. Raises CommandError if it fails."""
    if dry_run:
        log(f"[dry-run] Would run cmd: {cmd}")
        return

    if verbose:
        log(f"Running cmd: {cmd}")

    try:
        subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            check=True,
            text=True,
            errors="replace",
        )
    except subprocess.CalledProcessError as e:
        raise CommandError(f"Command failed: {cmd}\n{e.stderr.strip()}") from e
    except OSError as e:
        raise CommandError(f"Could not run: {cmd}\n{e}") from e

    if verbose:
        log(f"Command succeeded: {cmd}", Level.SUCCESS)


# ── Clone ─────────────────────────────────────────────────────────────────────


def clone_repo(remote: str, dest: Path, *, verbose: bool, dry_run: bool) -> None:
    """Clone remote into dest. Git's output is shown, so it can ask for credentials."""
    if dry_run:
        log(f"[dry-run] Would clone: {remote} -> {dest}")
        return

    if verbose:
        log(f"Cloning: {remote} -> {dest}")

    try:
        subprocess.run(["git", "clone", "--", remote, str(dest)], check=True)
    except FileNotFoundError:
        raise CommandError("Cannot clone: git is not installed") from None
    except (OSError, subprocess.CalledProcessError) as e:
        raise CommandError(f"Failed to clone {remote} -> {dest}: {e}") from e

    if verbose:
        log(f"Cloned: {remote} -> {dest}", Level.SUCCESS)


# ── Validation ────────────────────────────────────────────────────────────────


def check_type(value: Any, hint: Any, path: str) -> list[str]:
    """
    Recursively validate value against a type annotation.

    Handles NotRequired, Literal, list[T], unions of TypedDicts, TypedDict and
    plain types. Returns a list of error messages; empty means valid.
    """
    origin = typing.get_origin(hint)
    args = typing.get_args(hint)

    if origin is NotRequired:
        return check_type(value, args[0], path)

    if origin is Literal:
        return [] if value in args else [f"{path}: expected one of {list(args)!r}, got {value!r}"]

    if origin is list:
        if not isinstance(value, list):
            return [f"{path}: expected list, got {type(value).__name__!r}"]
        return [error for i, item in enumerate(value) for error in check_type(item, args[0], f"{path}[{i}]")]

    if origin is Union or isinstance(hint, types.UnionType):
        # Only used for SetupStep: pick the TypedDict by its action key
        if not isinstance(value, dict):
            return [f"{path}: expected dict, got {type(value).__name__!r}"]
        key_map = {key: td for td in args for key in typing.get_type_hints(td)}
        matching = value.keys() & key_map.keys()
        if len(matching) != 1:
            return [f"{path}: expected exactly one of {sorted(key_map)!r}, got {sorted(value)!r}"]
        return check_type(value, key_map[matching.pop()], path)

    if typing.is_typeddict(hint):
        if not isinstance(value, dict):
            return [f"{path}: expected dict, got {type(value).__name__!r}"]
        hints = typing.get_type_hints(hint, include_extras=True)
        errors = [
            f"{path}: missing required key {key!r}"
            for key, key_hint in hints.items()
            if key not in value and typing.get_origin(key_hint) is not NotRequired
        ]
        for key, item in value.items():
            if key in hints:
                errors += check_type(item, hints[key], f"{path}.{key}")
            else:
                errors.append(f"{path}: unexpected key {key!r}")
        return errors

    if not isinstance(value, hint):
        return [f"{path}: expected {hint.__name__}, got {type(value).__name__!r}"]
    return []


# ── Resume state ──────────────────────────────────────────────────────────────

STATE_PATH: Final[Path] = (
    Path(os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local" / "state")) / "dotfiles-bootstrap" / "state.json"
)


def load_state() -> int:
    """Return the saved resume step index, or 0 if there is none or it is unreadable."""
    try:
        return int(json.loads(STATE_PATH.read_text())["next_step"])
    except (OSError, KeyError, TypeError, ValueError):
        return 0


def save_state(next_step: int | None) -> None:
    """Persist the next step index, or delete the state file if next_step is None."""
    try:
        if next_step is None:
            STATE_PATH.unlink(missing_ok=True)
        else:
            STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
            STATE_PATH.write_text(json.dumps({"next_step": next_step}))
    except OSError as e:
        log(f"Could not update resume state: {e}", Level.WARNING)


# ── Dispatch ──────────────────────────────────────────────────────────────────


def dispatch(
    specs: Spec,
    *,
    verbose: bool = False,
    dry_run: bool = False,
    from_start: bool = False,
    if_exists: IfExists | None = None,
    dotfiles_dir: str | None = None,
    no_clone: bool = False,
) -> None:
    """
    Validate and execute all setup steps defined in specs.

    Resumes from the last failed step unless from_start is True. A dry run never
    changes the saved resume state.
    """
    if errors := check_type(specs, Spec, "SPECS"):
        raise ConfigError("Invalid SPECS:\n" + "\n".join(f"  - {e}" for e in errors))

    source_dir = expand(specs["DOTFILES_DIR"] if dotfiles_dir is None else dotfiles_dir).absolute()
    target_dir = expand(specs["TARGET_DIR"])

    missing = not exists(source_dir)
    if missing and not no_clone:
        clone_repo(specs["DOTFILES_REMOTE"], source_dir, verbose=verbose, dry_run=dry_run)

    # A dry run does not clone, so there may be no files to plan from
    unplannable = missing and not no_clone and dry_run

    _reported.clear()
    start_from = 0 if from_start else load_state()
    if not 0 <= start_from < len(specs["SETUP"]):
        start_from = 0  # stale state, e.g. SPECS now has fewer steps
    if start_from > 0:
        label = f"steps 1-{start_from}" if start_from > 1 else "step 1"
        log(f"Resuming from step {start_from + 1}, skipping {label}.")

    for i, step in enumerate(specs["SETUP"][start_from:], start=start_from):
        action, value = next(iter(step.items()))
        try:
            if action == "CMD":
                run_command(typing.cast(str, value), verbose=verbose, dry_run=dry_run)
                continue

            if unplannable:
                log(f"[dry-run] Step {i + 1} ({action}): cannot list files before cloning")
                continue

            spec = typing.cast(dict[str, Any], value)
            root = source_dir / spec.get("SRC_ROOT", "")
            if not root.is_dir():
                raise ConfigError(f"Source directory does not exist: {root}")

            ignore = {m for glob in spec.get("IGNORE_GLOBS", []) for m in root.rglob(glob)}
            for job in plan_step(spec, root, target_dir, ignore, override=if_exists, verbose=verbose):
                run_job(
                    job,
                    ignore,
                    linking=action.startswith("LINK"),
                    verbose=verbose,
                    dry_run=dry_run,
                )
        except (DotfilesError, KeyboardInterrupt):
            if not dry_run:
                save_state(i)
            raise
        except (OSError, RuntimeError, ValueError) as e:
            # Permission errors, symlink loops and invalid globs
            if not dry_run:
                save_state(i)
            raise DotfilesError(f"Step {i + 1} failed: {e}") from e

    if not dry_run:
        save_state(None)


# ── CLI ───────────────────────────────────────────────────────────────────────


def main() -> int:
    """Parse CLI arguments and run the bootstrapper."""
    parser = argparse.ArgumentParser(description="Bootstrap a dotfiles repository.")
    parser.add_argument(
        "-1",
        "--from1",
        action="store_true",
        dest="from_start",
        help="Start from step 1, ignoring any saved resume state.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        dest="verbose",
        help="Explain what is being done",
    )
    parser.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        dest="dry_run",
        help="Print what would be done without making any changes.",
    )
    parser.add_argument(
        "-e",
        "--if-exists",
        choices=typing.get_args(IfExists),
        dest="if_exists",
        help="Override IF_EXISTS for every COPY/LINK step when the target already exists.",
    )
    parser.add_argument(
        "-d",
        "--dotfiles-dir",
        metavar="DIR",
        dest="dotfiles_dir",
        help="Override the DOTFILES_DIR from SPECS.",
    )
    parser.add_argument(
        "-C",
        "--no-clone",
        action="store_true",
        dest="no_clone",
        help="Do not clone DOTFILES_REMOTE if the dotfiles directory is missing.",
    )
    args = parser.parse_args()

    try:
        dispatch(SPECS, **vars(args))
    except DotfilesError as e:
        log(str(e), Level.ERROR)
        return 1
    except KeyboardInterrupt:
        log("Interrupted by user", Level.ERROR)
        return 130

    return 0


if __name__ == "__main__":
    sys.exit(main())


# pyright: basic
