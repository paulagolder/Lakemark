"""report_designer.py - make, change and delete the club's report definitions (Report > Report
designer... in a competition's window).

    ReportDesigner(parent, club.reports_folder, on_make=make_report, race_days=...)

The club's reports are listed on the left; the one picked is shown on the right: its name, the
title printed on the page, its date, portrait or landscape, and its sections (tables) in order,
each with its options below the list. Save writes it to its file in the reports folder
(storage/report_store.py): under a new name, as a new report, leaving the one it came from as
it was. Make PDF calls on_make with the report as it is shown, saved or not.
"""

from __future__ import annotations

import dataclasses
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Callable

from ..model.report_definition import (BY_RANK, CURRENT, DATE_LATEST_RACE_DAY, DATE_TODAY, DAYS,
                                       FINAL, FIXED, KIND_TITLES, KINDS, LEADERS, ORDER_TITLES,
                                       ORDERS, RANKING, RANKING_ORDERS, RACE_DAY, SUMMARY,
                                       ReportDefinition, Section)
from ..model.race_day import format_date
from ..storage.errors import StorageError
from ..storage.report_store import delete_report, list_reports, report_path, save_report

NEW_NAME = "New report"
FIXED_DESCRIPTIONS = {
    SUMMARY: "Race days, races sailed, finishes, competitors (in each class) and how many qualify.",
    DAYS: "A row for each race day: its races, sailors and finishes.",
}


class ReportDesigner(tk.Toplevel):
    def __init__(self, parent: tk.Misc, folder: Path,
                 on_make: Callable[[ReportDefinition], None], race_days: list | None = None):
        super().__init__(parent)
        self.folder = folder
        self.race_days = race_days or []            # the competition's, for the Ranking's choice
        self.on_make = on_make
        self.reports: list[tuple[Path | None, ReportDefinition]] = []   # None: not saved yet
        self.index: int | None = None               # the report shown
        self.sections: list[Section] = []           # its sections, as changed so far
        self.title("Report designer")
        self.geometry("780x500")
        self.minsize(680, 440)
        self._build()
        self._load(select_name=None)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())

    # -- building the window -----------------------------------------------------------------

    def _build(self) -> None:
        bar = ttk.Frame(self, padding=(12, 0, 12, 12))
        bar.pack(side="bottom", fill="x")
        ttk.Button(bar, text="Close", command=self.close).pack(side="right", padx=2)
        ttk.Button(bar, text="Make PDF", command=self.make).pack(side="right", padx=2)
        self.save_button = ttk.Button(bar, text="Save", command=self.save)
        self.save_button.pack(side="right", padx=2)
        self.status_var = tk.StringVar()
        ttk.Label(bar, textvariable=self.status_var, foreground="gray40").pack(side="left")

        left = ttk.Frame(self, padding=(12, 12, 6, 6))
        left.pack(side="left", fill="y")
        ttk.Label(left, text="Reports").pack(anchor="w")
        self.report_list = tk.Listbox(left, width=26, exportselection=False, activestyle="none")
        self.report_list.pack(fill="y", expand=True, pady=(2, 6))
        self.report_list.bind("<<ListboxSelect>>", lambda e: self._report_picked())
        buttons = ttk.Frame(left)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="New", width=7, command=self.new).pack(side="left", padx=(0, 2))
        ttk.Button(buttons, text="Copy", width=7, command=self.copy).pack(side="left", padx=2)
        ttk.Button(buttons, text="Delete", width=7, command=self.delete).pack(side="left", padx=2)

        self.nothing = ttk.Label(self, text="No reports yet: click New to make one.",
                                 foreground="gray40", anchor="center")
        self.right = right = ttk.Frame(self, padding=(6, 12, 12, 6))
        right.pack(side="left", fill="both", expand=True)
        right.columnconfigure(1, weight=1)
        self.name_var, self.title_var = tk.StringVar(), tk.StringVar()
        self.date_var = tk.StringVar(value=DATE_TODAY)
        ttk.Label(right, text="Name:").grid(row=0, column=0, sticky="w", pady=2)
        self.name_entry = ttk.Entry(right, textvariable=self.name_var)
        self.name_entry.grid(row=0, column=1, sticky="we", pady=2)
        ttk.Label(right, text="Title:").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(right, textvariable=self.title_var).grid(row=1, column=1, sticky="we", pady=2)
        ttk.Label(right, text="(printed on the page; blank: the name)", foreground="gray40").grid(
            row=2, column=1, sticky="w")
        ttk.Label(right, text="Date:").grid(row=3, column=0, sticky="w", pady=(6, 2))
        dates = ttk.Frame(right)
        dates.grid(row=3, column=1, sticky="w", pady=(6, 2))
        ttk.Radiobutton(dates, text="the day it is made", value=DATE_TODAY,
                        variable=self.date_var).pack(side="left")
        ttk.Radiobutton(dates, text="the latest race day's", value=DATE_LATEST_RACE_DAY,
                        variable=self.date_var).pack(side="left", padx=(12, 0))
        self.landscape_var = tk.BooleanVar(value=False)
        ttk.Label(right, text="Page:").grid(row=4, column=0, sticky="w", pady=2)
        pages = ttk.Frame(right)
        pages.grid(row=4, column=1, sticky="w", pady=2)
        ttk.Radiobutton(pages, text="portrait", value=False,
                        variable=self.landscape_var).pack(side="left")
        ttk.Radiobutton(pages, text="landscape (for wide tables)", value=True,
                        variable=self.landscape_var).pack(side="left", padx=(12, 0))

        heading = ttk.Frame(right)
        heading.grid(row=5, column=0, columnspan=2, sticky="we", pady=(12, 2))
        ttk.Label(heading, text="Tables, in the order printed").pack(side="left")
        for text, command in (("Down", lambda: self._move(1)), ("Up", lambda: self._move(-1)),
                              ("Remove", self._remove_section)):
            ttk.Button(heading, text=text, width=7, command=command).pack(side="right", padx=2)
        add = ttk.Menubutton(heading, text="Add", width=6)
        add_menu = tk.Menu(add, tearoff=False)
        for kind in KINDS:
            add_menu.add_command(label=KIND_TITLES[kind], command=lambda k=kind: self._add(k))
        add["menu"] = add_menu
        add.pack(side="right", padx=2)
        self.section_list = tk.Listbox(right, height=6, exportselection=False, activestyle="none")
        self.section_list.grid(row=6, column=0, columnspan=2, sticky="nsew")
        self.section_list.bind("<<ListboxSelect>>", lambda e: self._show_options())
        right.rowconfigure(6, weight=1)
        self.options = ttk.LabelFrame(right, text="Options", padding=8)
        self.options.grid(row=7, column=0, columnspan=2, sticky="we", pady=(8, 0))

    # -- the list of reports -----------------------------------------------------------------

    def _load(self, select_name: str | None) -> None:
        """Read the reports folder afresh and show the report called select_name (or the first)."""
        self.reports, problems = list_reports(self.folder)
        if problems:
            messagebox.showwarning("Report designer", "Some report files could not be read:\n\n"
                                   + "\n".join(problems), parent=self)
        names = [d.name for _, d in self.reports]
        index = names.index(select_name) if select_name in names else (0 if names else None)
        self._refresh_list()
        self._show(index)

    def _refresh_list(self) -> None:
        self.report_list.delete(0, tk.END)
        for path, definition in self.reports:
            self.report_list.insert(tk.END, definition.name + ("  (not saved)" if path is None else ""))

    def _report_picked(self) -> None:
        selection = self.report_list.curselection()
        if not selection or selection[0] == self.index:
            return
        if not self._may_leave():
            self._select_in_list(self.index)
            return
        self._show(selection[0])

    def _select_in_list(self, index: int | None) -> None:
        self.report_list.selection_clear(0, tk.END)
        if index is not None:
            self.report_list.selection_set(index)
            self.report_list.see(index)

    def _show(self, index: int | None) -> None:
        """Show report index (None: none, when there are no reports) for changing."""
        self.index = index
        self._select_in_list(index)
        self.save_button.state(["!disabled" if index is not None else "disabled"])
        if index is None:                   # nothing to show: the message in place of the form
            self.right.pack_forget()
            self.nothing.pack(side="left", fill="both", expand=True)
        else:
            self.nothing.pack_forget()
            self.right.pack(side="left", fill="both", expand=True)
        if index is None:
            self.name_var.set("")
            self.title_var.set("")
            self.sections = []
            self.status_var.set("")
        else:
            definition = self.reports[index][1]
            self.name_var.set(definition.name)
            self.title_var.set(definition.title)
            self.date_var.set(definition.date)
            self.landscape_var.set(definition.landscape)
            self.sections = list(definition.sections)
            self.status_var.set("")
        self._refresh_sections(select=0 if self.sections else None)

    def new(self) -> None:
        if not self._may_leave():
            return
        self._add_report(ReportDefinition(self._unused_name(NEW_NAME),
                                          sections=[Section(RACE_DAY), Section(CURRENT)]))

    def copy(self) -> None:
        if self.index is None or not self._may_leave():
            return
        try:
            definition = self._draft()
        except ValueError:
            definition = self.reports[self.index][1]
        self._add_report(dataclasses.replace(definition,
                                             name=self._unused_name(f"{definition.name} (copy)"),
                                             sections=list(definition.sections)))

    def _add_report(self, definition: ReportDefinition) -> None:
        self.reports.append((None, definition))
        self._refresh_list()
        self._show(len(self.reports) - 1)
        self.name_entry.focus_set()
        self.name_entry.select_range(0, tk.END)

    def _unused_name(self, name: str) -> str:
        taken = {d.name.casefold() for _, d in self.reports}
        candidate, n = name, 2
        while candidate.casefold() in taken or report_path(self.folder, candidate).exists():
            candidate, n = f"{name} {n}", n + 1
        return candidate

    def delete(self) -> None:
        if self.index is None:
            return
        path, definition = self.reports[self.index]
        if path is not None:
            if not messagebox.askyesno("Delete report", f"Delete the report '{definition.name}'?",
                                       parent=self):
                return
            try:
                delete_report(path)
            except StorageError as exc:
                messagebox.showerror("Delete report", str(exc), parent=self)
                return
        del self.reports[self.index]
        self._refresh_list()
        self._show(min(self.index, len(self.reports) - 1) if self.reports else None)

    # -- the report shown ----------------------------------------------------------------

    def _draft(self) -> ReportDefinition:
        """The report as shown. Raises ValueError (no name)."""
        return ReportDefinition(self.name_var.get(), self.title_var.get(), self.date_var.get(),
                                list(self.sections), self.landscape_var.get())

    def _changed(self) -> bool:
        if self.index is None:
            return False
        path, saved = self.reports[self.index]
        try:
            return path is None or self._draft() != saved
        except ValueError:
            return True

    def _may_leave(self) -> bool:
        """True if the report shown can be left: unchanged, saved now, or its changes dropped."""
        if not self._changed():
            return True
        name = self.name_var.get().strip() or "this report"
        answer = messagebox.askyesnocancel("Report designer", f"Save the changes to '{name}'?",
                                           parent=self)
        if answer is None:
            return False
        if answer:
            return self.save()
        if self.reports[self.index][0] is None:        # a new report never saved: gone
            del self.reports[self.index]
            self.index = None
            self._refresh_list()
        return True

    def save(self) -> bool:
        """Save the report shown. Under a new name it is a new report, and the one it was made
        from stays as it was saved; only a change of capitals keeps the same report (file)."""
        if self.index is None:
            return False
        try:
            definition = self._draft()
        except ValueError as exc:
            messagebox.showerror("Save report", str(exc), parent=self)
            return False
        old_path = self.reports[self.index][0]
        path = report_path(self.folder, definition.name)
        same_file = old_path is not None and old_path.name.casefold() == path.name.casefold()
        if path.exists() and not same_file:
            messagebox.showerror("Save report", f"There is already a report with that name "
                                 f"({path.name}). Choose another name.", parent=self)
            return False
        original = self.reports[self.index][1].name if old_path is not None else None
        try:
            save_report(definition, self.folder, old_path=old_path if same_file else None)
        except StorageError as exc:
            messagebox.showerror("Save report", str(exc), parent=self)
            return False
        self._load(select_name=definition.name)
        if old_path is not None and not same_file:
            self.status_var.set(f"Saved as a new report, {path.name}; '{original}' is unchanged.")
        else:
            self.status_var.set(f"Saved as {path.name}.")
        return True

    def make(self) -> None:
        if self.index is None:
            return
        try:
            definition = self._draft()
        except ValueError as exc:
            messagebox.showerror("Make PDF", str(exc), parent=self)
            return
        if not definition.sections:
            messagebox.showerror("Make PDF", "Add at least one table first.", parent=self)
            return
        self.on_make(definition)

    def close(self) -> None:
        if self._may_leave():
            self.destroy()

    # -- the sections ----------------------------------------------------------------------

    def _selected_section(self) -> int | None:
        selection = self.section_list.curselection()
        return selection[0] if selection else None

    def _refresh_sections(self, select: int | None) -> None:
        self.section_list.delete(0, tk.END)
        for number, section in enumerate(self.sections, start=1):
            self.section_list.insert(tk.END, f"{number}. {section.label}")
        if select is not None:
            self.section_list.selection_set(select)
            self.section_list.see(select)
        self._show_options()

    def _add(self, kind: str) -> None:
        if self.index is None:
            return
        at = self._selected_section()
        at = len(self.sections) if at is None else at + 1      # after the one picked
        self.sections.insert(at, Section(kind))
        self._refresh_sections(select=at)

    def _remove_section(self) -> None:
        at = self._selected_section()
        if at is None:
            return
        del self.sections[at]
        self._refresh_sections(select=min(at, len(self.sections) - 1) if self.sections else None)

    def _move(self, step: int) -> None:
        at = self._selected_section()
        if at is None or not 0 <= at + step < len(self.sections):
            return
        self.sections[at], self.sections[at + step] = self.sections[at + step], self.sections[at]
        self._refresh_sections(select=at + step)

    def _set(self, at: int, **changes) -> None:
        """Change section at's options, keeping it picked."""
        self.sections[at] = dataclasses.replace(self.sections[at], **changes)
        self.section_list.delete(at)
        self.section_list.insert(at, f"{at + 1}. {self.sections[at].label}")
        self.section_list.selection_set(at)

    def _ranking_until(self, at: int, section: Section) -> None:
        """The last race day the ranking includes, picked from this competition's (the most
        recent first, and to begin with): the most recent means every race day, so the report
        keeps up as race days are added; an earlier one, those up to its date."""
        choices = self._until_choices(section.until)
        labels = [label for label, _ in choices]
        current = next((label for label, until in choices if until == section.until), labels[0])
        picked = tk.StringVar(value=current)

        def changed(*_):
            self._set(at, until=dict(choices)[picked.get()])

        row = ttk.Frame(self.options)
        row.pack(anchor="w", pady=(4, 0))
        ttk.Label(row, text="Up to race day:").pack(side="left")
        box = ttk.Combobox(row, textvariable=picked, values=labels, state="readonly",
                           width=max(24, *(len(label) for label in labels)))
        box.pack(side="left", padx=4)
        box.bind("<<ComboboxSelected>>", changed)
        self._keep(picked)

    def _until_choices(self, until) -> list[tuple[str, object]]:
        """(label, until) for the dropdown: the most recent race day (until None: every race
        day), then each earlier date with race days, latest first (a date with more than one
        session by its last). A date the report was saved with that this competition has no
        race day on is offered too."""
        days = [d for d in self.race_days if d.date]
        dates = sorted({d.date for d in days}, reverse=True)
        last_on = {d.date: d for d in days}                     # the last session of each date
        choices: list[tuple[str, object]] = [
            (f"{last_on[dates[0]].label} (the latest)" if dates else "Every race day", None)]
        choices += [(last_on[date].label, date) for date in dates[1:]]
        if until is not None and until not in dates[1:]:
            choices.append((f"Race days up to {format_date(until)}", until))
        return choices

    def _show_options(self) -> None:
        for child in self.options.winfo_children():
            child.destroy()
        self._option_vars: list[tk.Variable] = []
        at = self._selected_section()
        if at is None:
            self.options.configure(text="Options")
            ttk.Label(self.options, text="Pick a table to see its options, or Add one.",
                      foreground="gray40").pack(anchor="w")
            return
        section = self.sections[at]
        self.options.configure(text=f"Options: {KIND_TITLES[section.kind]}")
        if section.kind == RACE_DAY:
            ttk.Label(self.options, text="The latest race day's results, a column for each race."
                      ).pack(anchor="w")
            names = tk.BooleanVar(value=section.names)
            ttk.Checkbutton(self.options, text="Show the sailors' tags (12 AS)", variable=names,
                            command=lambda: self._set(at, names=names.get())).pack(anchor="w")
            self._keep(names)
            return
        if section.kind in FIXED:
            ttk.Label(self.options, text=FIXED_DESCRIPTIONS[section.kind]).pack(anchor="w")
            ttk.Label(self.options, text="(no options)", foreground="gray40").pack(anchor="w")
            return
        if section.kind == LEADERS:
            ttk.Label(self.options, text="The top sailors on Average Points (more if they tie "
                      "for the last place).").pack(anchor="w")
            top = tk.StringVar(value=str(section.top))

            def top_changed(*_):
                try:
                    count = int(top.get())
                except ValueError:
                    return                          # not a number (yet): leave it as it was
                if count >= 1:
                    self._set(at, top=count)

            row = ttk.Frame(self.options)
            row.pack(anchor="w", pady=(4, 0))
            ttk.Label(row, text="Top:").pack(side="left")
            ttk.Spinbox(row, from_=1, to=99, width=4, textvariable=top,
                        command=top_changed).pack(side="left", padx=4)
            ttk.Label(row, text="sailors").pack(side="left")
            top.trace_add("write", top_changed)
            self._keep(top)
            return

        if section.kind == RANKING:
            ttk.Label(self.options, text="How many times each sailor finished 1st, 2nd, 3rd ...: "
                      "a column for each place, without totals.", wraplength=500,
                      justify="left").pack(anchor="w")
        order = tk.StringVar(value=section.order)
        row = ttk.Frame(self.options)
        row.pack(anchor="w")
        ttk.Label(row, text="Order:").pack(side="left")
        for value in (RANKING_ORDERS if section.kind == RANKING else ORDERS):
            ttk.Radiobutton(row, text=ORDER_TITLES[value] if value != BY_RANK else "place",
                            value=value, variable=order,
                            command=lambda: self._set(at, order=order.get())).pack(
                side="left", padx=(8, 0))
        if section.kind == RANKING:
            self._ranking_until(at, section)
            self._keep(order)
            return
        totals = tk.BooleanVar(value=section.totals_only)
        ttk.Checkbutton(self.options, text="Summary (the totals only, without the race days)",
                        variable=totals,
                        command=lambda: self._set(at, totals_only=totals.get())).pack(anchor="w")
        self._keep(order, totals)
        if section.kind == FINAL:
            own = tk.BooleanVar(value=section.races is None)
            count = tk.StringVar(value=str(section.races or ""))

            def races_changed(*_):
                if own.get():
                    self._set(at, races=None)
                    return
                try:
                    races = int(count.get())
                except ValueError:
                    return                          # not a number (yet): leave it as it was
                if races >= 1:
                    self._set(at, races=races)

            row = ttk.Frame(self.options)
            row.pack(anchor="w", pady=(4, 0))
            ttk.Label(row, text="Races counted:").pack(side="left")
            ttk.Radiobutton(row, text="the competition's", value=True, variable=own,
                            command=races_changed).pack(side="left", padx=(8, 0))
            ttk.Radiobutton(row, text="this many:", value=False, variable=own,
                            command=races_changed).pack(side="left", padx=(8, 0))
            ttk.Spinbox(row, from_=1, to=999, width=5, textvariable=count,
                        command=races_changed).pack(side="left", padx=4)
            count.trace_add("write", races_changed)
            self._keep(own, count)

    def _keep(self, *variables: tk.Variable) -> None:
        """Hold on to the options' variables while they are shown (Tk forgets them otherwise)."""
        self._option_vars += variables
