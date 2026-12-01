"""notice_dialog.py - asks what goes on a results notice (Report (PDF) in a competition's window).

    choice = NoticeDialog(parent, race_count=4, most_races=26).show()

race_count is the competition's races counted (None: not set, so no final results of its own);
most_races the most races any sailor has sailed (the largest number worth asking for). Returns
a NoticeChoice, or None if cancelled.
"""

from __future__ import annotations

import datetime
import tkinter as tk
from dataclasses import dataclass
from tkinter import messagebox, ttk


@dataclass
class NoticeChoice:
    report_title: str
    date: str
    current: bool                   # the current results
    final: bool                     # the final results, on the competition's races counted
    other_count: int | None         # the final results on this number of races as well
    totals_only: bool


class NoticeDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, race_count: int | None, most_races: int):
        super().__init__(parent)
        self._parent = parent
        self.result: NoticeChoice | None = None
        self.title("Report (PDF)")
        self.resizable(False, False)
        self.transient(parent)

        frame = ttk.Frame(self, padding=12)
        frame.pack(fill="both", expand=True)
        today = datetime.date.today()
        self.title_var = tk.StringVar(value="Results")
        self.date_var = tk.StringVar(value=f"{today.day} {today:%B %Y}")
        ttk.Label(frame, text="Report title:").grid(row=0, column=0, sticky="w", pady=2)
        self.title_entry = ttk.Entry(frame, textvariable=self.title_var, width=36)
        self.title_entry.grid(row=0, column=1, columnspan=2, sticky="we", pady=2)
        ttk.Label(frame, text="Date:").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(frame, textvariable=self.date_var, width=36).grid(
            row=1, column=1, columnspan=2, sticky="we", pady=2)

        tables = ttk.LabelFrame(frame, text="Tables", padding=8)
        tables.grid(row=2, column=0, columnspan=3, sticky="we", pady=(10, 4))
        self.current_var = tk.BooleanVar(value=race_count is None)
        self.final_var = tk.BooleanVar(value=race_count is not None)
        self.other_var = tk.BooleanVar(value=False)
        self.count_var = tk.IntVar(value=race_count or 1)
        ttk.Checkbutton(tables, text="Current results (average points per race)",
                        variable=self.current_var).grid(row=0, column=0, columnspan=3, sticky="w")
        final = ttk.Checkbutton(tables, variable=self.final_var, text=(
            f"Final results (sailors with {race_count} races or more)" if race_count
            else "Final results (set Races counted with Edit first)"))
        final.grid(row=1, column=0, columnspan=3, sticky="w")
        if not race_count:
            final.state(["disabled"])
        other = ttk.Frame(tables)
        other.grid(row=2, column=0, columnspan=3, sticky="w")
        ttk.Checkbutton(other, text="Final results for", variable=self.other_var).pack(side="left")
        ttk.Spinbox(other, from_=1, to=max(most_races, 1), width=4,
                    textvariable=self.count_var).pack(side="left", padx=4)
        ttk.Label(other, text="races").pack(side="left")

        self.totals_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(frame, text="Totals only (leave out the race days)",
                        variable=self.totals_var).grid(row=3, column=0, columnspan=3, sticky="w")

        buttons = ttk.Frame(frame)
        buttons.grid(row=4, column=0, columnspan=3, pady=(12, 0))
        ttk.Button(buttons, text="Make", command=self._ok).pack(side="left", padx=4)
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="left", padx=4)
        self.bind("<Return>", lambda e: self._ok())
        self.bind("<KP_Enter>", lambda e: self._ok())
        self.bind("<Escape>", lambda e: self.destroy())

    def _ok(self) -> None:
        other = None
        if self.other_var.get():
            try:
                other = int(self.count_var.get())
            except (tk.TclError, ValueError):
                other = 0
            if other < 1:
                messagebox.showerror("Report (PDF)", "The number of races must be 1 or more.",
                                     parent=self)
                return
        if not (self.current_var.get() or self.final_var.get() or other):
            messagebox.showerror("Report (PDF)", "Choose at least one table.", parent=self)
            return
        self.result = NoticeChoice(self.title_var.get().strip(), self.date_var.get().strip(),
                                   self.current_var.get(), self.final_var.get(), other,
                                   self.totals_var.get())
        self.destroy()

    def show(self) -> NoticeChoice | None:
        self.geometry(f"+{self._parent.winfo_rootx() + 60}+{self._parent.winfo_rooty() + 60}")
        self.wait_visibility()
        self.grab_set()
        self.title_entry.focus_set()
        self.wait_window(self)
        return self.result
