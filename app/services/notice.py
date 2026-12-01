"""notice.py - a report for the club's notice board, made from a report definition.

    notice = build_notice(definition, competition, results_for, club_title=..., resolver=...)
    text = notice_text(notice)          # laid out as text, as the page will be

results_for(race_count) gives every boat's results with that many races counted (None: the
competition's own; CompetitionWindow._results). A notice has the club's title (and logo), the
competition's title and year, the report's title and date, then a section for each of the
definition's (model/report_definition.py): a title, a note and a table of text cells, ready to
lay out on a page (notice_pdf.py) or as text.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from ..model.competition import Competition
from ..model.race_day import RaceDay
from ..model.report_definition import (BY_NAME, BY_RANK, BY_SAIL, CURRENT, DATE_LATEST_RACE_DAY,
                                       FINAL, ORDER_TITLES, RACE_DAY, ReportDefinition, Section)
from ..model.results import FINAL as FINAL_TABLE, Results
from ..model.sail_entry import SailResolver
from ..model.sail_number import sort_key
from .results_table import day_dates, results_note, total_columns, total_values
from .scoring import current_results, final_results

LOGO_PLACE = "[logo]"           # where the logo goes, in the text layout


@dataclass
class TableCells:
    groups: list[str]           # a heading over each column ("" for none), like "Best 4"
    headings: list[str]
    numeric: list[bool]         # each column right-aligned
    rows: list[list[str]]


@dataclass
class NoticeSection:
    title: str
    note: str = ""
    cells: TableCells | None = None
    empty: str = "No one in this table yet."    # said in place of a table with no rows


@dataclass
class Notice:
    club_title: str
    competition_title: str
    year: int
    report_title: str
    date: str                                   # as it is to be shown: '1 December 2026'
    sections: list[NoticeSection] = field(default_factory=list)
    logo: Path | None = None                    # the club's logo file (None: no logo)


def build_notice(definition: ReportDefinition, competition: Competition,
                 results_for: Callable[[int | None], Results], *, club_title: str,
                 resolver: SailResolver | None = None, logo: Path | None = None,
                 today: datetime.date | None = None) -> Notice:
    today = today or datetime.date.today()
    latest = latest_race_day(competition)
    date = latest.date if definition.date == DATE_LATEST_RACE_DAY and latest and latest.date \
        else today
    computed: dict[int | None, Results] = {}

    def results(race_count: int | None) -> Results:     # each race count worked out once
        if race_count not in computed:
            computed[race_count] = results_for(race_count)
        return computed[race_count]

    sections = []
    for section in definition.sections:
        if section.kind == RACE_DAY:
            sections.append(race_day_section(latest, section, resolver))
        else:
            races = section.races if section.kind == FINAL else None
            sections.append(results_section(results(races), section))
    return Notice(club_title, competition.title, competition.year, definition.page_title,
                  f"{date.day} {date:%B %Y}", sections, logo)


def latest_race_day(competition: Competition) -> RaceDay | None:
    """The race day with the latest date (of those with one), or else the last in the list."""
    days = competition.race_days
    dated = [day for day in days if day.date]
    if dated:
        return max(dated, key=lambda day: day.date)
    return days[-1] if days else None


def race_day_section(day: RaceDay | None, section: Section,
                     resolver: SailResolver | None) -> NoticeSection:
    """The race day's table: a column per race sailed (races with no finishers are left out),
    each place's sail number (and sailor)."""
    if day is None:
        return NoticeSection("Race day results", empty="No race days yet.")

    def cell(value: str) -> str:
        value = value.strip()
        sailor = resolver.sailor(value) if value and section.names and resolver else None
        return f"{value} {sailor.name}" if sailor and sailor.name else value

    sailed = [i for i, race in enumerate(day.races) if any(v.strip() for v in race.finishers)]
    rows = [[str(place)] + [cell(row[i]) for i in sailed]
            for place, row in enumerate(day.rows, start=1) if any(row[i].strip() for i in sailed)]
    cells = TableCells([""] * (1 + len(sailed)), ["Place"] + [day.columns[i] for i in sailed],
                       [True] + [False] * len(sailed), rows)
    return NoticeSection(day.label, cells=cells, empty="No results entered for this race day.")


def results_section(all_results: Results, section: Section) -> NoticeSection:
    results = current_results(all_results) if section.kind == CURRENT \
        else final_results(all_results)
    note = results_note(results)
    if section.order != BY_RANK:
        note = f"{note} In {ORDER_TITLES[section.order]} order.".strip()
    return NoticeSection(table_title(results), note,
                         table_cells(results, section.totals_only, section.order))


def table_cells(results: Results, totals_only: bool = True, order: str = BY_RANK) -> TableCells:
    """The table's columns: Place, Sail numbers, Name, the points each race day (unless
    totals_only), then the totals for its kind (results_table.total_columns). The rows are in
    place order, or by sail number or name; each keeps its place."""
    totals = total_columns(results)
    dates = [] if totals_only else day_dates(results)
    groups = ["", "", ""] + ["Race"] * len(dates) + [group for _, _, group in totals]
    headings = ["Place", "Sail numbers", "Name"] + dates + [heading for _, heading, _ in totals]
    numeric = [True, False, False] + [True] * (len(dates) + len(totals))
    ranked = list(zip(results.places(), results.competitors))
    if order == BY_SAIL:
        ranked.sort(key=lambda pr: sort_key(pr[1].sail_number))
    elif order == BY_NAME:      # sailors without a name (unknown sail numbers) last
        ranked.sort(key=lambda pr: (not pr[1].name, pr[1].name.casefold(),
                                    sort_key(pr[1].sail_number)))
    rows = []
    for place, r in ranked:
        days = [] if totals_only else ["" if p is None else str(p) for p in r.day_points]
        values = total_values(r, results.race_count)
        rows.append([str(place), r.sail_numbers, r.name] + days
                    + [values[column_id] for column_id, _, _ in totals])
    return TableCells(groups, headings, numeric, rows)


def table_title(results: Results) -> str:
    """'Current results', or 'Final results (best 4 races)'."""
    if results.table == FINAL_TABLE and results.race_count:
        return f"{results.title} (best {results.race_count} races)"
    return results.title


def competition_heading(notice: Notice) -> str:
    """The competition's title and year: 'DF65 2026', not 'DF65 2026 2026' when the title has it."""
    year = str(notice.year)
    return notice.competition_title if year in notice.competition_title else \
        f"{notice.competition_title} {year}"


def notice_text(notice: Notice) -> str:
    lines = [f"{LOGO_PLACE + '  ' if notice.logo else ''}{notice.club_title}",
             competition_heading(notice),
             " - ".join(t for t in (notice.report_title, notice.date) if t)]
    for section in notice.sections:
        lines += ["", section.title]
        if section.note:
            lines.append(section.note)
        if section.cells is None or not section.cells.rows:
            lines.append(section.empty)
            continue
        lines.append("")
        lines += _text_table(section.cells)
    if not notice.sections:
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
