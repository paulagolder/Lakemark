"""competition_window.py - the window for one open competition.

    CompetitionWindow(parent, session, settings, club, on_close=..., on_moved=...)

Pick a race day from the list, and enter or edit its results; clicking the selected race day
again unselects it, leaving none selected. Under the selected race day's table, Export CSV and
Export HTML export it. Every change is saved to the competition file as
soon as the race day window is saved. The Results button offers Average Points (every boat, by
average points per race), Best of N Races (only boats that have sailed the competition's races
counted, N, by their best N; needs races counted to be set), Best of N Races for another N
(asked for; to see how it would look), and exports either's Summary as a web page: the totals
only, without the race days.
Report gives a short text summary of the competition (simple text), or makes one of the club's
saved reports for the notice board as an A4 PDF; Report designer... makes and changes them.
Details... changes the competition's name, classes and so on, as Edit... does in the club's list,
and comes back here; a new name renames the file, and on_moved(old path, new path) is called.
"""

from __future__ import annotations

import datetime
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Callable

from ..model.club import Club
from ..model.competition import safe_file_name
from ..model.limits import new_race_day_size
from ..model.member_list import MemberList
from ..model.race_day import RaceDay, default_races
from ..model.report_definition import ReportDefinition
from ..model.results import AVERAGE_POINTS, best_of, summary
from ..services.html_export import export_race_day_html, export_results_html
from ..services.notice import build_notice
from ..services.notice_pdf import notice_pdf, write_pdf
from ..services.race_day_import import ImportRefused, plan_import, source_text
from ..services.report import competition_summary, summary_text
from ..services.scoring import competition_results, current_results, final_results
from ..services.session import CompetitionSession
from ..storage.competition_store import update_competition_details
from ..storage.errors import StorageError
from ..storage.member_store import load_members
from ..storage.race_day_csv import RaceDayFile, read_race_day_csv, write_race_day_csv
from ..storage.report_store import list_reports
from ..storage.settings_store import Settings, downloads_dir
from .browser import open_in_browser
from .competition_dialog import CompetitionDialog
from .race_day_window import RaceDayWindow
from .report_designer import ReportDesigner
from .report_window import ReportWindow
from .results_window import ResultsWindow
from .tooltip import Tooltip


LIST_HEIGHT = 15                # race days the list shows; more scroll
SHADED = "#dce4ee"              # the preview's every other row: pale, to read across a line
COLUMN_WIDTH = 70               # the preview's race columns: room for a tagged sail number

# The folder Import CSV last picked a file from, for every competition window until the program
# closes; None: none yet, so it starts in Downloads.
_import_folder: Path | None = None
# The folder Export CSV last saved a file in, likewise; None: none yet, so it starts in the
# club's output folder.
_export_folder: Path | None = None


class CompetitionWindow(tk.Toplevel):
    def __init__(self, parent: tk.Tk, session: CompetitionSession, settings: Settings, club: Club,
                 on_close: Callable[[], None] | None = None,
                 on_moved: Callable[[Path, Path], None] | None = None):
        super().__init__(parent)
        self.session = session
        self.settings = settings
        self.club = club
        self._on_close = on_close
        self._on_moved = on_moved
        self._designer: ReportDesigner | None = None
        self.title(f"{club.title} - {session.competition.title}")
        self.geometry("980x560")
        self.minsize(720, 440)

        self._build_widgets()
        self._refresh()               # none selected: Import CSV shows, and the preview says how
        self.listbox.focus_set()

        self.bind("<Control-w>", lambda e: self.close())
        self.protocol("WM_DELETE_WINDOW", self.close)

    def close(self) -> None:
        self.destroy()
        if self._on_close is not None:
            self._on_close()

    # -- building the window ----------------------------------------------------------------

    def _build_widgets(self) -> None:
        header = ttk.Frame(self, padding=(12, 10, 12, 4))
        header.pack(fill="x")
        ttk.Button(header, text="Close", command=self.close).pack(side="right", padx=(4, 0))
        self.results_button = ttk.Menubutton(header, text="Results")
        self.results_menu = tk.Menu(self.results_button, tearoff=False)
        self.results_menu.add_command(label=f"{AVERAGE_POINTS} (every sailor, by points per race)",
                                      command=lambda: self.show_results(final=False))
        self.results_menu.add_command(label="Best of N Races", command=lambda: self.show_results(final=True))
        self.results_menu.add_command(label="Best of N Races (choose N)...",
                                      command=self.show_results_for)
        self.results_menu.add_separator()
        self.results_menu.add_command(label=f"Export {summary(AVERAGE_POINTS)} as a web page",
                                      command=lambda: self.export_abridged(final=False))
        self.results_menu.add_command(label="Export Best of N Races (Summary) as a web page",
                                      command=lambda: self.export_abridged(final=True))
        self.results_button["menu"] = self.results_menu
        self.results_button.pack(side="right", padx=(4, 0))
        report_button = ttk.Menubutton(header, text="Report")
        self.report_menu = tk.Menu(report_button, tearoff=False,
                                   postcommand=self._fill_report_menu)
        report_button["menu"] = self.report_menu
        report_button.pack(side="right", padx=(4, 0))
        ttk.Button(header, text="Details...", command=self.edit_details).pack(side="right",
                                                                                padx=(4, 0))
        self.title_var = tk.StringVar()
        self.info_var = tk.StringVar()
        ttk.Label(header, textvariable=self.title_var, font=("TkDefaultFont", 16, "bold")).pack(anchor="w")
        ttk.Label(header, textvariable=self.info_var, foreground="gray40").pack(anchor="w")

        self.status_var = tk.StringVar()
        ttk.Label(self, textvariable=self.status_var, relief="sunken", anchor="w",
                  padding=(8, 2)).pack(side="bottom", fill="x")

        # A pale line under the competition's own line, then the race days' heading
        tk.Frame(self, height=1, background="gray80").pack(fill="x", padx=12, pady=(6, 0))
        ttk.Label(self, text="Race days", font=("TkDefaultFont", 13, "bold"),
                  padding=(12, 8, 12, 0)).pack(anchor="w")

        body = ttk.Frame(self, padding=(12, 4, 12, 8))
        body.pack(fill="both", expand=True)

        # Left: the list of race days
        self.days_frame = ttk.LabelFrame(body, text="List", padding=8)
        self.days_frame.pack(side="left", fill="y")
        list_frame = ttk.Frame(self.days_frame)
        list_frame.pack(fill="y", expand=True)
        self.listbox = tk.Listbox(list_frame, height=LIST_HEIGHT, width=32,
                                  exportselection=False, activestyle="none")
        list_scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=list_scrollbar.set)
        list_scrollbar.pack(side="right", fill="y")
        self.listbox.pack(side="left", fill="y", expand=True)
        self.listbox.bind("<<ListboxSelect>>", lambda e: self._selection_changed())
        self.listbox.bind("<Button-1>", self._click)
        self.listbox.bind("<Double-Button-1>", self._double_click)
        self.listbox.bind("<Return>", self.edit_race_day)

        buttons = ttk.Frame(self.days_frame)
        buttons.pack(pady=(8, 0))
        self.new_button = ttk.Button(buttons, text="New", width=8, command=self.new_race_day)
        self.edit_button = ttk.Button(buttons, text="Edit", width=8, command=self.edit_race_day)
        self.delete_button = ttk.Button(buttons, text="Delete", width=8, command=self.delete_race_day)
        # in place of Edit and Delete while no race day is selected
        self.import_button = ttk.Button(buttons, text="Import CSV", command=self.import_race_day)
        for button in (self.new_button, self.edit_button, self.delete_button):
            button.pack(side="left", padx=2)
        # under them, for a selected race day with a full session's races (session_races)
        self.session_button = ttk.Button(self.days_frame, text="New session",
                                         command=self.new_session)
        Tooltip(self.session_button,
                "This race day has as many races as a session usually holds. New session "
                "starts another race day on the same date, named \"... session 2\", to carry "
                "on the racing there: it keeps each race day small enough to print, and the "
                "scoring is the same, as every race counts alike whichever race day it is in.")

        # Right: a preview of the selected race day's table
        self.preview_frame = ttk.LabelFrame(body, text="Selected race day", padding=8)
        self.preview_frame.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.preview = ttk.Treeview(self.preview_frame, show="headings", selectmode="none")
        self.preview.tag_configure("shaded", background=SHADED)   # every other row, to read across
        self.preview_scrollbar = ttk.Scrollbar(self.preview_frame, orient="vertical",
                                               command=self.preview.yview)
        self.preview.configure(yscrollcommand=self.preview_scrollbar.set)
        # in place of the table while no race day is selected
        self.preview_hint = ttk.Label(self.preview_frame, anchor="center", justify="center",
                                      foreground="gray40", font=("TkDefaultFont", 11))
        # under the table: the selected race day's exports, as in the race day window
        self.export_bar = ttk.Frame(self.preview_frame)
        ttk.Button(self.export_bar, text="Export CSV",
                   command=self.export_race_day_csv).pack(side="left", padx=2)
        ttk.Button(self.export_bar, text="Export HTML",
                   command=self.export_race_day_html).pack(side="left", padx=2)

    # -- refreshing what is on screen -------------------------------------------------------

    def _day_at(self, y: int) -> int | None:
        """The race day under the pointer (y from the top of the list), or None below the last."""
        index = self.listbox.nearest(y)
        box = self.listbox.bbox(index) if index >= 0 else None
        return index if box and box[1] <= y < box[1] + box[3] else None

    def _click(self, event: tk.Event) -> str | None:
        """A click on the selected race day unselects it, leaving none selected; a click on
        another selects it, as usual."""
        index = self._day_at(event.y)
        if index is None or not self.listbox.selection_includes(index):
            return None                                  # the listbox selects it
        self.listbox.selection_clear(0, tk.END)
        self.listbox.focus_set()
        self._selection_changed()
        return "break"

    def _double_click(self, event: tk.Event) -> str | None:
        """Open the race day double-clicked (its first click may have unselected it)."""
        index = self._day_at(event.y)
        if index is None:
            return None
        self.listbox.selection_clear(0, tk.END)
        self.listbox.selection_set(index)
        self.listbox.activate(index)
        self._selection_changed()
        return self.edit_race_day()

    def _selected_index(self) -> int | None:
        selection = self.listbox.curselection()
        return int(selection[0]) if selection else None

    def _refresh(self, select: int | None = None) -> None:
        """Redraw the list, select a race day, and update the preview and buttons."""
        self.listbox.delete(0, tk.END)
        session = self.session
        days = session.competition.race_days
        competition = session.competition
        self.title_var.set(competition.title)
        counted = (f"best {competition.race_count} races count" if competition.race_count
                   else "every race counts")
        self.info_var.set(f"{', '.join(session.class_names)} · {counted}")
        self.days_frame.configure(text=f"{len(days)} race day{'' if len(days) == 1 else 's'}")
        for day in days:
            self.listbox.insert(tk.END, day.label)
        if days and select is not None:
            index = min(max(select, 0), len(days) - 1)
            self.listbox.selection_set(index)
            self.listbox.activate(index)
            self.listbox.see(index)
        self._selection_changed()

    def _selection_changed(self) -> None:
        self._show_preview()
        session = self.session
        index = self._selected_index()
        self.results_button.state(["!disabled" if session.competition.race_days else "disabled"])
        count = session.competition.race_count
        self.results_menu.entryconfigure(
            1, label=(f"{best_of(count)} (sailors with {count} races or more)" if count
                      else "Best of N Races (set Races counted with Edit first)"),
            state="normal" if count else "disabled")
        self.results_menu.entryconfigure(
            5, label=f"Export {summary(best_of(count) if count else 'Best of N Races')} as a web page",
            state="normal" if count else "disabled")
        self._show_day_buttons(selected=index is not None)
        if not session.competition.race_days:
            self.status_var.set("No race days yet. Click New to add one, or Import CSV to add one "
                                "exported from a race day window.")
        elif index is None:
            self.status_var.set("Select a race day to edit it, click New to create one, or click "
                                "Import CSV to add one exported from a race day window.")
        else:
            self.status_var.set("Click Edit (or double-click) to enter or change the results.")

    def _show_day_buttons(self, selected: bool) -> None:
        """Edit and Delete for the selected race day; Import CSV, in their place, with none.
        New session too, for a selected race day with a full session's races."""
        shown, hidden = (([self.edit_button, self.delete_button], [self.import_button]) if selected
                         else ([self.import_button], [self.edit_button, self.delete_button]))
        for button in hidden:
            button.pack_forget()
        for button in shown:
            if not button.winfo_manager():
                button.pack(side="left", padx=2)
        index = self._selected_index()
        full = (index is not None and len(self.session.competition.race_days[index].races)
                >= self.settings.session_races)
        if full and not self.session_button.winfo_manager():
            self.session_button.pack(pady=(6, 0))
        elif not full:
            self.session_button.pack_forget()

    def _show_preview(self) -> None:
        tree = self.preview
        tree.delete(*tree.get_children())
        index = self._selected_index()
        if index is None:
            tree.configure(columns=())
            self.preview_frame.configure(text="Selected race day")
            self.preview_hint.configure(text=(
                "Click a race day to view it,\nclick New to create a new race day,\n"
                "or Import CSV to add one."
                if self.session.competition.race_days else
                "No race days yet.\nClick New to create a new race day,\nor Import CSV to add one."))
            self.preview_scrollbar.pack_forget()
            tree.pack_forget()
            self.export_bar.pack_forget()
            self.preview_hint.pack(fill="both", expand=True)
            return
        if not tree.winfo_manager():
            self.preview_hint.pack_forget()
            self.export_bar.pack(side="bottom", pady=(8, 0))
            self.preview_scrollbar.pack(side="right", fill="y")
            tree.pack(side="left", fill="both", expand=True)
        day = self.session.competition.race_days[index]
        ids = ["row"] + [f"c{i}" for i in range(len(day.columns))]   # ids, because names can repeat
        tree.configure(columns=ids)
        tree.heading("row", text="Row")
        tree.column("row", width=50, anchor="center", stretch=False)
        for column_id, name in zip(ids[1:], day.columns):
            tree.heading(column_id, text=name)
            tree.column(column_id, width=COLUMN_WIDTH, anchor="w", stretch=False)
        for number, row in enumerate(day.rows, start=1):
            tree.insert("", "end", values=[number, *row],
                        tags=("shaded",) if number % 2 == 0 else ())
        self.preview_frame.configure(text=f"{day.label} · {', '.join(self.session.class_names)}")

    # -- race days --------------------------------------------------------------------------

    def new_race_day(self) -> None:
        """With a race day selected, New unselects it, showing the hint in its place; with none
        selected, it opens a new race day."""
        if self._selected_index() is not None:
            self.listbox.selection_clear(0, tk.END)
            self._selection_changed()
            return
        session = self.session
        competition = session.competition
        members = self._load_members()
        if members is None:
            return
        today = datetime.date.today()
        races, rows = self._race_day_size()
        draft = RaceDay(competition.next_race_day_name(today), default_races(races), today)
        day = RaceDayWindow(self, draft, title=f"{competition.title} - new race day",
                            default_rows=rows, session_races=self.settings.session_races,
                            resolver=self.session.resolver(members)).show(check_date=True)
        if day is None:
            return
        try:
            index = session.add_race_day(day)
        except (ValueError, StorageError) as exc:
            messagebox.showerror("Cannot save", str(exc), parent=self)
            return
        self._refresh(select=index)

    def new_session(self) -> None:
        """Another race day on the same date as the selected one, to carry on its racing: a new
        session ("Race Day 01-06-2026 session 2")."""
        index = self._selected_index()
        members = self._load_members() if index is not None else None
        if members is None:
            return
        session = self.session
        competition = session.competition
        date = competition.race_days[index].date
        races, rows = self._race_day_size()
        draft = RaceDay(competition.next_race_day_name(date), default_races(races), date)
        day = RaceDayWindow(self, draft, title=f"{competition.title} - new session",
                            default_rows=rows, session_races=self.settings.session_races,
                            resolver=session.resolver(members)).show()
        if day is None:
            return
        try:
            new_index = session.add_race_day(day)
        except (ValueError, StorageError) as exc:
            messagebox.showerror("Cannot save", str(exc), parent=self)
            return
        self._refresh(select=new_index)

    def import_race_day(self) -> None:
        """Add a race day from a CSV file made by a race day window's Export CSV, or replace one
        with a later version of it (see services/race_day_import.py). It opens in the race day
        window first, to check before saving."""
        global _import_folder
        session = self.session
        start = _import_folder if _import_folder is not None and _import_folder.is_dir() else None
        path = filedialog.askopenfilename(parent=self, title="Import a race day",
                                          initialdir=str(start or downloads_dir()),  # from email
                                          filetypes=[("CSV files", "*.csv"), ("All files", "*")])
        if not path:
            return
        _import_folder = Path(path).parent          # next time, even if this file is refused
        try:
            file = read_race_day_csv(path)
            plan = plan_import(file, self.club.abbreviation, session.class_names,
                               session.competition)
        except (StorageError, ImportRefused) as exc:
            messagebox.showwarning("Import CSV", str(exc), parent=self)
            return
        if plan.question and not messagebox.askyesno("Import CSV", plan.question, icon="warning",
                                                     default="no", parent=self):
            return
        members = self._load_members()
        if members is None:
            return
        action = "replacing" if plan.replace is not None else "new"
        day = RaceDayWindow(self, plan.race_day,
                            title=f"{session.competition.title} - imported race day, {action} "
                                  f"(from {source_text(file)})",
                            default_rows=self._race_day_size()[1],
                            session_races=self.settings.session_races,
                            resolver=self.session.resolver(members)).show()
        if day is None:
            return
        try:
            if plan.replace is None:
                index = session.add_race_day(day, based_on=plan.race_day)
            else:
                index = plan.replace
                session.update_race_day(index, day, based_on=plan.race_day)
        except (ValueError, StorageError) as exc:
            messagebox.showerror("Cannot save", str(exc), parent=self)
            return
        self._refresh(select=index)

    def edit_race_day(self, _event: object = None) -> str:
        session, index = self.session, self._selected_index()
        if index is not None:
            members = self._load_members()
            if members is None:
                return "break"
            day = session.competition.race_days[index]
            edited = RaceDayWindow(self, day, title=f"{session.competition.title} - {day.name}",
                                   default_rows=self._race_day_size()[1],
                                   session_races=self.settings.session_races,
                                   resolver=self.session.resolver(members)).show()
            if edited is not None:
                try:
                    session.update_race_day(index, edited)
                except (ValueError, StorageError) as exc:
                    messagebox.showerror("Cannot save", str(exc), parent=self)
                self._refresh(select=index)
        return "break"

    def export_race_day_csv(self) -> None:
        """Save the selected race day as a CSV file, headed with the club, competition, classes,
        race day, date and version, for Import CSV in another copy of the competition (or a
        spreadsheet). The dialog starts where the last one saved, or in the output folder."""
        index = self._selected_index()
        if index is None:
            return
        global _export_folder
        day = self.session.competition.race_days[index]
        folder = _export_folder if _export_folder is not None and _export_folder.is_dir() else None
        if folder is None:
            try:
                self.club.output_folder.mkdir(parents=True, exist_ok=True)
                folder = self.club.output_folder
            except OSError:
                pass                                     # the dialog starts where it likes
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".csv", filetypes=[("CSV files", "*.csv")],
            initialdir=str(folder) if folder is not None else None,
            initialfile=f"{day.name}.csv")
        if not path:
            return
        _export_folder = Path(path).parent
        try:
            write_race_day_csv(path, RaceDayFile(
                day, club=self.club.abbreviation, club_title=self.club.title,
                competition=self.session.competition.title, classes=self.session.class_names))
        except StorageError as exc:
            messagebox.showerror("Export CSV", str(exc), parent=self)
            return
        messagebox.showinfo("Export CSV", f"Saved to {path}", parent=self)

    def export_race_day_html(self) -> None:
        """Write the selected race day as a web page in the competition's output folder, and
        offer to open it."""
        index = self._selected_index()
        members = self._load_members() if index is not None else None
        if members is None:
            return
        day = self.session.competition.race_days[index]
        resolver = self.session.resolver(members)
        if resolver.check_races(day.races) and not messagebox.askyesno(
                "Export HTML", "Some sail numbers are wrong. Export anyway?", parent=self):
            return
        try:
            path = export_race_day_html(
                self._html_folder(), day, club_title=self.club.title,
                competition_title=self.session.competition.title, resolver=resolver,
                logo=self.club.logo)
        except StorageError as exc:
            messagebox.showerror("Export HTML", str(exc), parent=self)
            return
        if messagebox.askyesno("Export HTML", f"Saved to\n{path}\n\nOpen it in your web browser?",
                               parent=self):
            open_in_browser(path)

    def edit_details(self) -> None:
        """Change the competition's details, as Edit... does in the club's list."""
        title = "Competition details"
        session = self.session
        details = CompetitionDialog(self, title=title, competition=session.competition,
                                    boat_classes=session.boat_classes, path=session.path,
                                    size=new_race_day_size(self.club.size,
                                                           self.settings.size)).show()
        if details is None or details.same_details(session.competition):
            return
        old_path = session.path
        try:
            new_path = update_competition_details(old_path, details)
            self.session = CompetitionSession.open(new_path, session.boat_classes)
        except StorageError as exc:
            messagebox.showerror(title, str(exc), parent=self)
            return
        self.title(f"{self.club.title} - {self.session.competition.title}")
        self._refresh(select=self._selected_index())
        self.status_var.set(f"Saved {details.title} ({new_path.name}).")
        if self._on_moved is not None:
            self._on_moved(old_path, new_path)

    def show_results(self, final: bool) -> None:
        """Open a window with the current or the final results over all race days so far."""
        competition = self.session.competition
        results = final_results(self._results()) if final else current_results(self._results())
        ResultsWindow(self, results, competition.title, html_folder=self._html_folder(),
                      club_title=self.club.title, logo=self.club.logo)

    def show_results_for(self) -> None:
        """Ask how many races to count, N, and open Best of N Races worked out with that number in
        place of the competition's: only sailors with N races or more, by their best N."""
        competition = self.session.competition
        races = simpledialog.askinteger(
            "Best of N Races", "How many races should count (and qualify)?",
            initialvalue=competition.race_count or 1, minvalue=1, parent=self)
        if not races:
            return
        results = final_results(self._results(races))
        ResultsWindow(self, results, competition.title, html_folder=self._html_folder(),
                      club_title=self.club.title, logo=self.club.logo)

    def export_abridged(self, final: bool) -> None:
        """Write the current or final results as a web page with only the totals (no race days),
        and offer to open it."""
        competition = self.session.competition
        results = final_results(self._results()) if final else current_results(self._results())
        try:
            path = export_results_html(self._html_folder(), results, abridged=True,
                                       club_title=self.club.title, logo=self.club.logo,
                                       competition_title=competition.title)
        except StorageError as exc:
            messagebox.showerror("Export HTML", str(exc), parent=self)
            return
        if messagebox.askyesno("Export HTML", f"Saved to\n{path}\n\nOpen it in your web browser?",
                               parent=self):
            open_in_browser(path)

    def show_report(self) -> None:
        """Open a window with a text summary: race days, races, competitors and the leaders."""
        competition = self.session.competition
        summary = competition_summary(competition, self._results(), self.session.class_names)
        cyphers = {c.fullname: c.cypher for c in self.session.boat_classes.classes if c.cypher}
        ReportWindow(self, summary_text(summary, cyphers=cyphers), competition.title,
                     folder=self._html_folder())

    def _fill_report_menu(self) -> None:
        """The Report menu, made afresh each time it opens: the text summary, the club's saved
        reports (each makes its PDF) and the designer."""
        menu = self.report_menu
        menu.delete(0, tk.END)
        menu.add_command(label="Report (simple text)", command=self.show_report)
        menu.add_separator()
        reports, _ = list_reports(self.club.reports_folder)
        for _, definition in reports:
            menu.add_command(label=definition.name,
                             command=lambda d=definition: self.make_report(d))
        if not reports:
            menu.add_command(label="(no saved reports yet)", state="disabled")
        menu.add_separator()
        menu.add_command(label="Report designer...", command=self.open_designer)

    def open_designer(self) -> None:
        if self._designer is not None and self._designer.winfo_exists():
            self._designer.lift()
            self._designer.focus_set()
            return
        self._designer = ReportDesigner(self, self.club.reports_folder, on_make=self.make_report,
                                        race_days=self.session.competition.race_days)

    def make_report(self, definition: ReportDefinition) -> None:
        """Make the report for this competition as an A4 PDF, ask where to save it and offer
        to open it. A report too long for one page is said so first, with the tables that were
        moved to a new page (so as not to be split)."""
        competition = self.session.competition
        notice = build_notice(definition, competition, self._results, club_title=self.club.title,
                              resolver=self.session.resolver(self._members()),
                              logo=self.club.logo, class_names=self.session.class_names)
        parent = self._designer if self._designer is not None and self._designer.winfo_exists() \
            else self
        try:
            pdf = notice_pdf(notice)
        except StorageError as exc:
            messagebox.showerror(definition.name, str(exc), parent=parent)
            return
        if pdf.pages > 1:
            moved = "\n".join(f"    {title}" for title in pdf.moved)
            if not messagebox.askokcancel(
                    definition.name,
                    f"This report needs {pdf.pages} pages: it is too long for one.\n\n"
                    + (f"These tables start on a new page, so they are not split:\n{moved}\n\n"
                       if moved else "")
                    + "Save it anyway? (Cancel, to change the report first: fewer tables, or "
                      "totals only.)", icon="warning", parent=parent):
                return
        folder = self._html_folder()
        try:
            folder.mkdir(parents=True, exist_ok=True)       # the reports' folder, to begin in
        except OSError:
            pass
        name = f"{safe_file_name(competition.title, 'competition')}_" \
               f"{safe_file_name(definition.name, 'report')}.pdf"
        path = filedialog.asksaveasfilename(
            parent=parent, title="Save the report", defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")], initialdir=folder if folder.is_dir() else None,
            initialfile=name)
        if not path:
            return
        try:
            write_pdf(pdf, path)
        except StorageError as exc:
            messagebox.showerror(definition.name, str(exc), parent=parent)
            return
        if messagebox.askyesno(definition.name, f"Saved to\n{path}\n\nOpen it?", parent=parent):
            open_in_browser(Path(path))

    def _results(self, race_count: int | None = None):
        return competition_results(self.session.competition,
                                   self.session.resolver(self._members()), race_count)

    def _members(self) -> MemberList | None:
        try:
            return load_members(self.club.sailors_file)
        except StorageError:
            return None                    # still work out the results, just without names

    def _html_folder(self):
        """Where this competition's web pages and report go: in the club's output folder."""
        return self.club.output_folder / self.session.competition.directory

    def _race_day_size(self) -> tuple[int, int]:
        """The races and rows a new race day starts with: the competition's, or else its club's,
        or else the settings'."""
        return new_race_day_size(self.session.competition.size, self.club.size, self.settings.size)

    def _load_members(self) -> MemberList | None:
        """Read the club's sail numbers afresh, so changes to the file are picked up."""
        try:
            members = load_members(self.club.sailors_file)
        except StorageError as exc:
            messagebox.showerror("Club sailors", str(exc), parent=self)
            return None
        if not members.sailors:
            messagebox.showwarning(
                "Club sailors", "No club sailors are listed yet. Add them with Club > Club sailors "
                "in the competitions window before entering sail numbers.", parent=self)
        return members

    def delete_race_day(self) -> None:
        session, index = self.session, self._selected_index()
        if index is None:
            return
        day = session.competition.race_days[index]
        if not messagebox.askyesno("Delete race day",
                                   f"Delete '{day.name}' and all its results?\n\nThis cannot be undone.",
                                   icon="warning", parent=self):
            return
        try:
            session.delete_race_day(index)
        except StorageError as exc:
            messagebox.showerror("Cannot save", str(exc), parent=self)
        self._refresh(select=index)
