"""notice.py - a report for the club's notice board, made from a report definition.

    notice = build_notice(definition, competition, results_for, club_title=..., resolver=...)
    text = notice_text(notice)          # laid out as text, as the page will be

results_for(race_count) gives every boat's results with that many races counted (None: the
competition's own; CompetitionWindow._results). A notice has the club's title (and logo), the
competition's title and year, the report's title and date, then a section for each of the
definition's (model/report_definition.py): a title, a note and a table of text cells (a table
with blank headings has no heading row), ready to lay out on a page (notice_pdf.py) or as text.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from ..model.competition import Competition
from ..model.race_day import RaceDay
from ..model.report_definition import (BY_NAME, BY_PLACES, BY_RANK, BY_SAIL, CURRENT, DATE_LATEST_RACE_DAY,
                                       DAYS, FINAL, KIND_TITLES, LEADERS, ORDER_TITLES, RANKING,
                                       RACE_DAY, SUMMARY, ReportDefinition, Section)
from ..model.results import AVERAGE_POINTS, Results, best_of, summary
from ..model.summary import CompetitionSummary
from ..model.sail_entry import SailResolver
from ..model.sail_number import sort_key
from .report import NOT_A_CLUB_SAILOR, competition_summary
from .results_table import day_dates, results_note, total_columns, total_values
from .scoring import competition_results, current_results, final_results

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
    landscape: bool = False                     # the page turned sideways


def build_notice(definition: ReportDefinition, competition: Competition,
                 results_for: Callable[[int | None], Results], *, club_title: str,
                 resolver: SailResolver | None = None, logo: Path | None = None,
                 class_names: list[str] | None = None,
                 today: datetime.date | None = None) -> Notice:
    """class_names: the competition's classes by their full names, for the Competition Summary
    (default: as stored)."""
    today = today or datetime.date.today()
    latest = latest_race_day(competition)
    date = latest.date if definition.date == DATE_LATEST_RACE_DAY and latest and latest.date \
        else today
    computed: dict[int | None, Results] = {}

    def results(race_count: int | None) -> Results:     # each race count worked out once
        if race_count not in computed:
            computed[race_count] = results_for(race_count)
        return computed[race_count]

    summaries: list[CompetitionSummary] = []

    def summary_of() -> CompetitionSummary:             # worked out once, if wanted
        if not summaries:
            summaries.append(competition_summary(competition, results(None), class_names))
        return summaries[0]

    sections = []
    for section in definition.sections:
        if section.kind == RACE_DAY:
            sections.append(race_day_section(latest, section, resolver))
        elif section.kind == SUMMARY:
            sections.append(competition_summary_section(summary_of()))
        elif section.kind == DAYS:
            sections.append(race_day_summary_section(summary_of()))
        elif section.kind == LEADERS:
            sections.append(leaders_section(current_results(results(None)), section.top))
        elif section.kind == RANKING:
            ranked = results(None) if section.until is None else competition_results(
                competition.up_to(section.until), resolver)
            sections.append(ranking_section(current_results(ranked), section.order,
                                            section.until))
        else:
            races = section.races if section.kind == FINAL else None
            sections.append(results_section(results(races), section))
    return Notice(club_title, competition.title, competition.year, definition.page_title,
                  f"{date.day} {date:%B %Y}", sections, logo, definition.landscape)


def latest_race_day(competition: Competition) -> RaceDay | None:
    """The race day with the latest date (of those with one; of several sessions that day, the
    last in the list), or else the last in the list."""
    days = competition.race_days
    dated = [(day.date, i) for i, day in enumerate(days) if day.date]
    if dated:
        return days[max(dated)[1]]
    return days[-1] if days else None


def race_day_section(day: RaceDay | None, section: Section,
                     resolver: SailResolver | None) -> NoticeSection:
    """The race day's table: a column per race sailed (races with no finishers are left out),
    each place's sail number, with the sailor's tag (their initials: "12 AS") if wanted, as full
    names make the columns too wide for more than a few races."""
    if day is None:
        return NoticeSection("Race day results", empty="No race days yet.")

    def cell(value: str) -> str:
        value = value.strip()
        sailor = resolver.sailor(value) if value and section.names and resolver else None
        return f"{sailor.number.strip()} {sailor.tag}" if sailor else value

    sailed = [i for i, race in enumerate(day.races) if any(v.strip() for v in race.finishers)]
    rows = [[str(place)] + [cell(row[i]) for i in sailed]
            for place, row in enumerate(day.rows, start=1) if any(row[i].strip() for i in sailed)]
    cells = TableCells([""] * (1 + len(sailed)), ["Place"] + [day.columns[i] for i in sailed],
                       [True] + [False] * len(sailed), rows)
    return NoticeSection(day.label, cells=cells, empty="No results entered for this race day.")


def competition_summary_section(s: CompetitionSummary) -> NoticeSection:
    """The figures of the text report's top part, as a table without headings."""
    rows = [["Race days", str(len(s.days))],
            ["Races sailed", f"{s.races_sailed} (of {s.races} in the tables)"],
            ["Finishes", str(s.finishes)],
            ["Competitors", f"{s.competitors} different sailors"]]
    for boat_class in sorted(s.by_class, key=lambda c: (c == "", c.upper())):
        rows.append([f"    {boat_class or NOT_A_CLUB_SAILOR}", str(s.by_class[boat_class])])
    if s.qualified is not None:
        rows.append(["Qualified", f"{s.qualified} with {s.race_count} races or more "
                                  f"(in {best_of(s.race_count)})"])
    return NoticeSection(KIND_TITLES[SUMMARY], cells=TableCells(["", ""], ["", ""],
                                                                [False, False], rows))


def race_day_summary_section(s: CompetitionSummary) -> NoticeSection:
    rows = [[d.name, str(d.races_sailed), str(d.boats), str(d.finishes)] for d in s.days]
    return NoticeSection(KIND_TITLES[DAYS], empty="No race days yet.", cells=TableCells(
        [""] * 4, ["Race day", "Races", "Sailors", "Finishes"], [False, True, True, True], rows))


def leaders_section(current: Results, top: int) -> NoticeSection:
    """The top places on Average Points (more sailors than top if they tie for the last)."""
    rows = [[str(place), r.sail_numbers, r.boat_class, r.name, f"{float(r.average):.2f}",
             str(r.races)]
            for place, r in zip(current.places(), current.competitors) if place <= top]
    return NoticeSection(KIND_TITLES[LEADERS], f"The top {top} on {AVERAGE_POINTS} "
                         "(average points per race).", empty="No results yet.",
                         cells=TableCells([""] * 6, ["Place", "Sail numbers", "Class", "Name",
                                                     "Average", "Races"],
                                          [True, False, False, False, True, True], rows))


def ranking_section(current: Results, order: str = BY_RANK,
                    until: datetime.date | None = None) -> NoticeSection:
    """How many times each sailor finished in each place: a narrow column per place, 1 to the
    last place anyone finished in (a blank for none), with no totals. The rows are in place
    order on Average Points, or by sail number or name, or by the places themselves (BY_PLACES:
    the most 1sts first, then of those the most 2nds, and so on; then by sail number). until:
    the race days were those up to this date (said in the note)."""
    last = max((p for r in current.competitors for p in r.race_points), default=0)

    def counts(r) -> list[int]:
        found = [0] * last
        for points in r.race_points:          # a finish's points are its place
            found[points - 1] += 1
        return found

    ranked = list(zip(current.places(), current.competitors))
    if order == BY_PLACES:
        ranked.sort(key=lambda pr: ([-n for n in counts(pr[1])], sort_key(pr[1].sail_number)))
    else:
        ranked = _ordered(ranked, order)
    rows = [[r.sail_numbers, r.name] + [str(n) if n else "" for n in counts(r)]
            for _, r in ranked]
    note = "How many times each sailor finished in each place."
    if until is not None:
        note += f" Race days up to {until.day} {until:%B %Y}."
    note += {BY_RANK: f" In {AVERAGE_POINTS} order.",
             BY_PLACES: " The most 1sts first, then of those the most 2nds, and so on."}.get(
        order, f" In {ORDER_TITLES[order]} order.")
    return NoticeSection(KIND_TITLES[RANKING], note, empty="No results yet.", cells=TableCells(
        ["", ""] + ["Finishing place"] * last,
        ["Sail numbers", "Name"] + [str(place) for place in range(1, last + 1)],
        [False, False] + [True] * last, rows))


def _ordered(ranked: list, order: str) -> list:
    """(place, CompetitorResult) pairs in place order, or by sail number or name (sailors
    without a name, unknown sail numbers, last)."""
    if order == BY_SAIL:
        return sorted(ranked, key=lambda pr: sort_key(pr[1].sail_number))
    if order == BY_NAME:
        return sorted(ranked, key=lambda pr: (not pr[1].name, pr[1].name.casefold(),
                                              sort_key(pr[1].sail_number)))
    return ranked


def results_section(all_results: Results, section: Section) -> NoticeSection:
    results = current_results(all_results) if section.kind == CURRENT \
        else final_results(all_results)
    note = results_note(results)
    if section.order != BY_RANK:
        note = f"{note} In {ORDER_TITLES[section.order]} order.".strip()
    title = summary(results.title) if section.totals_only else results.title
    return NoticeSection(title, note, table_cells(results, section.totals_only, section.order))


def table_cells(results: Results, totals_only: bool = True, order: str = BY_RANK) -> TableCells:
    """The table's columns: Place, Sail numbers, Name, the points each race day (unless
    totals_only), then the totals for its kind (results_table.total_columns). The rows are in
    place order, or by sail number or name; each keeps its place."""
    totals = total_columns(results)
    dates = [] if totals_only else day_dates(results)
    groups = ["", "", ""] + ["Race"] * len(dates) + [group for _, _, group in totals]
    headings = ["Place", "Sail numbers", "Name"] + dates + [heading for _, heading, _ in totals]
    numeric = [True, False, False] + [True] * (len(dates) + len(totals))
    rows = []
    for place, r in _ordered(list(zip(results.places(), results.competitors)), order):
        days = [] if totals_only else ["" if p is None else str(p) for p in r.day_points]
        values = total_values(r, results.race_count)
        rows.append([str(place), r.sail_numbers, r.name] + days
                    + [values[column_id] for column_id, _, _ in totals])
    return TableCells(groups, headings, numeric, rows)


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
    if any(cells.headings):                 # a table of figures has none
        lines.append(line(cells.headings))
    lines += [line(row) for row in cells.rows]
    return lines


def _previous(values: list[str], i: int) -> str | None:
    return values[i - 1] if i else None
