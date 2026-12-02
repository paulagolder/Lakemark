"""start.py - starting the program: which club to open, then its window.

    run(data_dir, club="CwMBC")         # club: from --club; None: the club chosen last time

The club opened is the one asked for with --club, otherwise the club chosen last time
(default_club in properties.xml). When that club is not in the data folder any more, or none
has been chosen yet, the window opens with no club, headed LakeMark, to choose or make one.
When --club names a club that is not there yet, the program offers to make it, so a new club's
launcher sets the club up the first time it is used.

A data folder from before version 2.0 (a system folder) is first moved to 2.0's layout, and
what was done is shown (storage/upgrade.py). A new installation starts with the sample club,
LMBC, as its default club.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from ..model.club import Club
from ..storage.club_store import add_sample_club, find_club, is_new_data_dir, list_clubs
from ..storage.settings_store import DEFAULT_TITLE, Settings, load_settings, save_settings
from ..storage.upgrade import UpgradeResult, needs_upgrade, upgrade
from .app_icon import APP_CLASS, set_app_icon
from .club_dialog import NewClubDialog
from .front_window import FrontWindow


def run(data_dir, club: str | None = None) -> None:
    data_dir = Path(data_dir)
    root = tk.Tk(className=APP_CLASS)    # for the questions asked before a club's window opens
    root.withdraw()
    set_app_icon(root)
    root.title(DEFAULT_TITLE)
    try:
        if needs_upgrade(data_dir):
            show_upgrade(root, upgrade(data_dir))
        new = is_new_data_dir(data_dir)
        settings = load_settings(data_dir)
        if new:
            add_sample(settings)
        chosen = choose_club(root, settings, club)
    finally:
        root.destroy()
    FrontWindow(settings, chosen).mainloop()


def add_sample(settings: Settings) -> None:
    """Start a new installation with the sample club, and make it the default club."""
    club = add_sample_club(settings.data_dir)
    if club is not None:
        settings.default_club = club.abbreviation
        save_settings(settings)


def show_upgrade(root: tk.Misc, result: UpgradeResult | None) -> None:
    """Say what the move to 2.0's layout did (storage/upgrade.py)."""
    if result is None or not (result.clubs or result.problems or result.notes):
        return
    lines = ["LakeMark 2.0 keeps each club in its own folder, with club, competitions and "
             "output folders inside it, and has moved your data."]
    if result.clubs:
        lines.append(f"Moved: {', '.join(result.clubs)}.")
        kept = result.old_folder.name if result.old_folder is not None else ""
        lines.append("A copy of each club as it was is in the backups folder, and the old "
                     f"folder is kept as it was ({kept}).")
    if result.problems:
        lines.append("Not done:\n" + "\n".join(f"  {p}" for p in result.problems))
        lines.append("Put that right (move or rename the folder named), then start LakeMark "
                     "again: it finishes the move.")
    lines += result.notes
    show = messagebox.showwarning if result.problems else messagebox.showinfo
    show(DEFAULT_TITLE, "\n\n".join(lines), parent=root)


def choose_club(root: tk.Misc, settings: Settings, wanted: str | None) -> Club | None:
    """The club to open, or None to open with no club chosen. The window remembers the club
    (FrontWindow.set_club)."""
    data_dir = settings.data_dir
    if wanted:
        club = find_club(data_dir, wanted)
        if club is not None:
            return club
        names = ", ".join(c.abbreviation for c in list_clubs(data_dir)) or "none yet"
        if not messagebox.askyesno(
                DEFAULT_TITLE, f"There is no club {wanted} in {data_dir} (clubs: {names}).\n\n"
                f"Set up {wanted} now?", parent=root):
            return None
        return NewClubDialog(root, data_dir, wanted.strip(), size=settings.size).show()
    return find_club(data_dir, settings.default_club) if settings.default_club else None
