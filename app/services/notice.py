"""notice.py - a one-page results notice for the club's notice board (an A4 page).

    notice = Notice(club_title, competition_title, year, report_title, date, tables, logo=...)
    text = notice_text(notice)          # laid out as text, as the page will be

A notice has the club's title (and logo), the competition's title and year, the report's title
and date, then one or more results tables (scoring.current_results or final_results), each
with its heading and note. Totals only leaves out the race days, so a long season still fits
across the page. table_cells gives a table's headings and rows, for any layout of the page.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..model.results import FINAL, Results
from .results_table import day_dates, results_note, total_columns, total_values

LOGO_PLACE = "[logo]"           # where the logo goes, in the text layout


@dataclass
class Notice:
    club_title: str
    competition_title: str
    year: int
    report_title: str
    date: str                                   # as it is to be shown: '1 December 2026'
    tables: list[Results] = field(default_factory=list)
    totals_only: bool = True                    # leave out the race days
    logo: Path | None = None                    # the club's logo file (None: no logo)


@dataclass
class TableCells:
    groups: list[str]           # a heading over each column ("" for none), like "Best 4"
    headings: list[str]
    numeric: list[bool]         # each column right-aligned
    rows: list[list[str]]


def table_cells(results: Results, totals_only: bool = True) -> TableCells:
    """The table's columns: Place, Sail numbers, Name, the points each race day (unless
    totals_only), then the totals for its kind (results_table.total_columns)."""
    totals = total_columns(results)
    dates = [] if totals_only else day_dates(results)
    groups = ["", "", ""] + ["Race"] * len(dates) + [group for _, _, group in totals]
    headings = ["Place", "Sail numbers", "Name"] + dates + [heading for _, heading, _ in totals]
    numeric = [True, False, False] + [True] * (len(dates) + len(totals))
    rows = []
    for place, r in zip(results.places(), results.competitors):
        days = [] if totals_only else ["" if p is None else str(p) for p in r.day_points]
        values = total_values(r, results.race_count)
        rows.append([str(place), r.sail_numbers, r.name] + days
                    + [values[column_id] for column_id, _, _ in totals])
    return TableCells(groups, headings, numeric, rows)


def table_title(results: Results) -> str:
    """'Current results', or 'Final results (best 4 races)'."""
    if results.table == FINAL and results.race_count:
        return f"{results.title} (best {results.race_count} races)"
    return results.title


def competition_heading(notice: Notice) -> str:
    """The competition's title and year: 'DF65 2026', not 'DF65 2026 2026' when the title has it."""
    year = str(notice.year)
    return notice.competition_title if year in notice.competition_title.split() else \
        f"{notice.competition_title} {year}"


def notice_text(notice: Notice) -> str:
    lines = [f"{LOGO_PLACE + '  ' if notice.logo else ''}{notice.club_title}",
             competition_heading(notice),
             f"{notice.report_title} - {notice.date}"]
    for results in notice.tables:
        lines += ["", table_title(results)]
        note = results_note(results)
        if note:
            lines.append(note)
        cells = table_cells(results, notice.totals_only)
        if not cells.rows:
            lines.append("No one in this table yet.")
            continue
        lines.append("")
        lines += _text_table(cells)
    if not notice.tables:
        lines += ["", "No tables chosen."]
    return "\n".join(lines) + "\n"


def _text_table(cells: TableCells) -> list[str]:
    """The table in columns, with the group headings (if any) on a line above the headings."""
    widths = [max(len(group) if group and group != _previous(cells.groups, i) else 0,
                  len(heading), *(len(row[i]) for row in cells.rows))
              for i, (group, heading) in enumerate(zip(cells.groups, cells.headings))]

    def line(values: list[str], left: bool = False) -> str:
        return "  ".join(v.rjust(w) if numeric and not left else v.ljust(w)
                         for v, w, numeric in zip(values, widths, cells.numeric)).rstrip()

    lines = []
    if any(cells.groups):
        lines.append(line([group if group != _previous(cells.groups, i) else ""
                           for i, group in enumerate(cells.groups)], left=True))
    lines.append(line(cells.headings))
    lines += [line(row) for row in cells.rows]
    return lines


def _previous(values: list[str], i: int) -> str | None:
    return values[i - 1] if i else None
