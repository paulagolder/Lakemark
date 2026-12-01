"""start.py - starting the program: which club to open, then its window.

    run(data_dir, club="CwMBC")         # club: from --club; None: the club chosen last time

The club opened is the one asked for with --club, otherwise the club chosen last time
(default_club in properties.xml). When that club is not in the data folder any more, or none
has been chosen yet, the window opens with no club, headed LakeMark, to choose or make one.
When --club names a club that is not there yet, the program offers to make it, so a new club's
launcher sets the club up the first time it is used.

A data folder from before version 1.05 is first turned into an RMBC club folder (see
storage/club_store.py), which becomes the default club. A new installation starts with the
sample club, LMBC, as its default club.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import messagebox

from ..model.club import Club
from ..storage.club_store import (add_sample_club, convert_old_folder, find_club,
                                  has_old_files, is_new_data_dir, list_clubs)
from ..storage.errors import StorageError
from ..storage.settings_store import (DEFAULT_TITLE, OLD_SYSTEM_FOLDER, RMBC_LOGO_FILE, Settings,
                                      load_settings, old_title, save_settings)
from .app_icon import APP_CLASS, set_app_icon
from .club_dialog import NewClubDialog
from .front_window import FrontWindow


def run(data_dir, club: str | None = None) -> None:
    data_dir = Path(data_dir)
    root = tk.Tk(className=APP_CLASS)    # for the questions asked before a club's window opens
    root.withdraw()
    set_app_icon(root)
    root.title(DEFAULT_TITLE)
    if (data_dir / OLD_SYSTEM_FOLDER).is_dir():
        # Data from before 2.0, which this version cannot move yet (its upgrade is still to
        # come): leave it untouched rather than start beside it.
        messagebox.showerror(DEFAULT_TITLE, f"{data_dir} holds data from before LakeMark 2.0 "
                             f"(its {OLD_SYSTEM_FOLDER} folder), which this test version cannot "
                             "move yet. Nothing has been changed.", parent=root)
        root.destroy()
        return
    try:
        new = is_new_data_dir(data_dir)
        settings = load_settings(data_dir)
        if new:
            add_sample(settings)
        convert(root, settings)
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


def convert(root: tk.Misc, settings: Settings) -> None:
    """Move a data folder from before 1.05 into an RMBC club folder, and make RMBC the
    default club."""
    if not has_old_files(settings.data_dir):
        return
    title = old_title(settings.data_dir)
    try:
        club = convert_old_folder(settings.data_dir, title, RMBC_LOGO_FILE)
    except StorageError as exc:
        messagebox.showerror(DEFAULT_TITLE, f"Could not move the club's files into its own "
                             f"folder:\n\n{exc}", parent=root)
        return
    if club is not None and not settings.default_club:
        settings.default_club = club.abbreviation
        save_settings(settings)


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
        return NewClubDialog(root, data_dir, wanted.strip()).show()
    return find_club(data_dir, settings.default_club) if settings.default_club else None
