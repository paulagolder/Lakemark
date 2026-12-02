"""competition_dialog.py - asks for a competition's details.

    details = CompetitionDialog(parent).show()      # a Competition with no race days, or None

Also used to change a competition's details: pass the competition and a window title, and
the path of its file to show it under the name. size is the club's size for new race days, which
a new competition starts with, and one from before competitions had their own goes by. Its Save edits button is only available once
something on the form has changed, and Close asks before leaving edits unsaved. A new
competition has Create instead.
Classes are typed as a list separated by commas. Each class may be typed by its key or full
name in any case ("df65", "DF 65"); they must all be in the club's classes file, and are
stored as class ids, without repeats, in that file's order. The name gives the file name; the
full name is free text, shown in its place in windows and reports. Left blank, the name is made
from the classes and year, the full name is the name, Races counted means every race counts,
and the HTML folder is made from the name.
"""

from __future__ import annotations

import datetime
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from ..model.boat_class import DEFAULT_BOAT_CLASSES, BoatClassList
from ..model.competition import Competition, split_list
from ..model.limits import MAX_YEAR, MIN_YEAR, new_race_day_size
from .race_day_size import HINT_TEXT, RaceDaySizeFields

HINT = {"foreground": "gray40"}


class CompetitionDialog(tk.Toplevel):
    def __init__(self, parent: tk.Tk | tk.Toplevel, title: str = "New competition",
                 competition: Competition | None = None, boat_classes: BoatClassList | None = None,
                 path: Path | None = None, size: tuple[int, int] | None = None):
        super().__init__(parent)
        self.boat_classes = boat_classes or BoatClassList(DEFAULT_BOAT_CLASSES)
        names = self.boat_classes.names()
        self._title = title
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.result: Competition | None = None
        comp = competition

        frame = ttk.Frame(self, padding=16)
        frame.grid()
        self.name_var = tk.StringVar(value=comp.name if comp else "")
        self.full_name_var = tk.StringVar(value=comp.full_name if comp else "")
        self.year_var = tk.StringVar(value=str(comp.year if comp else datetime.date.today().year))
        self.classes_var = tk.StringVar(value=", ".join(self.boat_classes.display_names(comp.classes))
                                        if comp else names[0])
        self.count_var = tk.StringVar(value=str(comp.race_count or "") if comp else "")
        self.directory_var = tk.StringVar(value=comp.directory if comp else "")
        # what a new race day starts with: the competition's, or else the club's (size)
        self.size_fields = RaceDaySizeFields(frame, new_race_day_size(
            comp.size if comp else (None, None), size or (None, None)))

        self.name_entry = self._row(frame, 0, "Name:", ttk.Entry(frame, textvariable=self.name_var,
                                                                 width=34),
                                    "gives the file name; blank: classes and year"
                                    + (f"\nFile: {path}" if path is not None else ""))
        self._row(frame, 1, "Full name:", ttk.Entry(frame, textvariable=self.full_name_var,
                                                    width=34),
                  "free text, shown in windows and reports; blank: the name")
        self._row(frame, 2, "Year:", ttk.Spinbox(frame, from_=MIN_YEAR, to=MAX_YEAR,
                                                 textvariable=self.year_var, width=8))
        self._row(frame, 3, "Boat classes:", ttk.Entry(frame, textvariable=self.classes_var,
                                                       width=34),
                  f"separated by commas, from: {', '.join(names)}")
        self._row(frame, 4, "Races counted:", ttk.Entry(frame, textvariable=self.count_var, width=8),
                  "each boat's best this many races; blank: all")
        self._row(frame, 5, "HTML folder:", ttk.Entry(frame, textvariable=self.directory_var,
                                                      width=34), "for Export HTML; blank: from the name")
        self._row(frame, 6, "New race days:", self.size_fields, HINT_TEXT)

        buttons = ttk.Frame(frame)
        buttons.grid(row=20, column=0, columnspan=2, pady=(14, 0))
        self.save_button = ttk.Button(buttons, text="Save edits" if comp else "Create",
                                      command=self._ok)
        self.save_button.pack(side="left", padx=4)
        ttk.Button(buttons, text="Close", command=self._close).pack(side="left", padx=4)

        # Changing a competition: Save edits only once something on the form has changed.
        self._vars = (self.name_var, self.full_name_var, self.year_var, self.classes_var,
                      self.count_var, self.directory_var, *self.size_fields.variables)
        self._start = [var.get() for var in self._vars] if comp else None
        for var in self._vars:
            var.trace_add("write", lambda *_: self._show_changed())
        self._show_changed()

        self.bind("<Return>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _changed(self) -> bool:
        return self._start is None or [var.get() for var in self._vars] != self._start

    def _show_changed(self) -> None:
        self.save_button.state(["!disabled" if self._changed() else "disabled"])

    def _close(self) -> None:
        """Close without saving, asking first if there are edits."""
        if (self._start is not None and self._changed()
                and not messagebox.askyesno(self._title, "Close without saving your edits?",
                                            parent=self)):
            return
        self.destroy()

    def _row(self, frame: ttk.Frame, n: int, label: str, widget: tk.Widget, hint: str = "") -> tk.Widget:
        ttk.Label(frame, text=label).grid(row=2 * n, column=0, sticky="w", pady=(4, 0))
        widget.grid(row=2 * n, column=1, sticky="w", padx=(8, 0), pady=(4, 0))
        if hint:
            ttk.Label(frame, text=hint, **HINT).grid(row=2 * n + 1, column=1, sticky="w", padx=(8, 0))
        return widget

    def _ok(self) -> None:
        if not self._changed():
            return
        try:
            year = int(self.year_var.get().strip())
        except ValueError:
            messagebox.showwarning(self._title, "The year must be a whole number.", parent=self)
            return
        count_text = self.count_var.get().strip()
        try:
            race_count = int(count_text) if count_text else None
        except ValueError:
            messagebox.showwarning(self._title, "Races counted must be a whole number, or blank "
                                   "to count every race.", parent=self)
            return
        try:
            classes = self.boat_classes.normalise(split_list(self.classes_var.get()))
        except ValueError as exc:
            messagebox.showwarning(self._title, str(exc), parent=self)
            return
        self.classes_var.set(", ".join(self.boat_classes.display_names(classes)))
        name = (self.name_var.get().strip()
                or f"{' '.join(self.boat_classes.display_names(classes))} {year}")
        try:
            races, rows = self.size_fields.get()
            self.result = Competition(name, year, classes, race_count,
                                      self.directory_var.get(),
                                      full_name=self.full_name_var.get(), races=races, rows=rows)
        except ValueError as exc:
            messagebox.showwarning(self._title, str(exc), parent=self)
            return
        self.destroy()

    def show(self) -> Competition | None:
        self.wait_visibility()
        self.grab_set()
        self.name_entry.focus_set()
        self.wait_window(self)
        return self.result
