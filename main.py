#!/usr/bin/env python3
"""Start the program:

    python main.py                   (opens the default club, in Documents/LakeMark)
    python main.py --club CwMBC      (opens that club instead: one launcher for each club)
    python main.py --version         (prints the version and its date)
    python main.py --data FOLDER     (uses FOLDER as the data folder instead)
    python main.py --upgrade         (moves a data folder from 1.x to 2.0's layout, and says
                                      what was done, without opening a window)

A portable or installed copy has its README.txt (or properties.xml) beside the program file,
and uses that folder as its data folder (see storage/settings_store.py). The program moves data
from before 2.0 to the new layout when it starts; --upgrade does just that, for make_stick.sh.

The Windows program file has no console (it is built --windowed), so there --version and --help
show their text in a message box instead of printing it.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from app.services.about import NAME, version_text

PROGRAM = "lakemark"                     # the program file's name


def _show(text: str) -> None:
    """Print text, or show it in a message box when there is no console to print to."""
    if sys.stdout is not None:
        print(text)
        return
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    messagebox.showinfo(NAME, text, parent=root)
    root.destroy()


class _Parser(argparse.ArgumentParser):
    def _print_message(self, message: str, file=None) -> None:
        if message:
            _show(message.rstrip("\n"))


class _VersionAction(argparse.Action):
    def __init__(self, option_strings, dest, **kwargs):
        super().__init__(option_strings, dest, nargs=0, help="show the version and its date, and exit")

    def __call__(self, parser, namespace, values, option_string=None):
        _show(version_text())
        parser.exit()


def main(argv: list[str] | None = None) -> None:
    parser = _Parser(prog=PROGRAM, description="LakeMark: race results for RC yachts.")
    parser.add_argument("-V", "--version", action=_VersionAction)
    parser.add_argument("--data", metavar="FOLDER", type=Path,
                        help="the data folder (default: the program's own folder if its "
                             "README.txt is beside it, otherwise Documents/LakeMark)")
    parser.add_argument("--club", metavar="ABBREVIATION",
                        help="the club to open, such as RMBC or CwMBC (default: the club "
                             "chosen with Club > Open with ... when the program starts)")
    parser.add_argument("--upgrade", action="store_true",
                        help="move the data folder from LakeMark 1.x to 2.0's layout, say what "
                             "was done, and exit (without opening a window)")
    args = parser.parse_args(argv)

    from app.storage.settings_store import DATA_DIR, find_data_dir, move_old_data_dir
    from app.ui.start import run                    # only once a window is wanted
    data_dir = args.data or find_data_dir(program_dir())
    if data_dir == DATA_DIR:
        move_old_data_dir()
    if args.upgrade:
        sys.exit(upgrade_only(data_dir))
    run(data_dir, args.club)


def upgrade_only(data_dir: Path) -> int:
    """Move the data folder to 2.0's layout and print what was done: 0 if all went well."""
    from app.storage.upgrade import upgrade
    result = upgrade(data_dir)
    if result is None:
        _show(f"{data_dir} has no data from before LakeMark 2.0: nothing to move.")
        return 0
    lines = [f"Moved to LakeMark 2.0's layout in {data_dir}: "
             f"{', '.join(result.clubs) or 'no clubs'}."]
    lines += [f"Not done: {p}" for p in result.problems] + result.notes
    if result.old_folder is not None and not result.problems:
        lines.append(f"The old data is kept as it was in {result.old_folder}.")
    _show("\n".join(lines))
    return 1 if result.problems else 0


def program_dir() -> Path:
    """The folder the program file is in (the built file's, or this script's)."""
    return Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent


if __name__ == "__main__":
    main()
