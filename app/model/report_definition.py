"""report_definition.py - a report the user has designed, to make again whenever it is wanted.

    definition = ReportDefinition("Weekly notice", "Results", DATE_TODAY,
                                  [Section(RACE_DAY), Section(CURRENT, order=BY_RANK)])

A report has a name (what it is chosen by), a title (printed on the page; blank: the name), a
date (the day it is made, or the latest race day's), its pages (portrait, or landscape for wide
tables) and its sections, printed in order. Each section is one table, with its own options:

    RACE_DAY    the latest race day's results: show the sailors' tags (initials) or not
    CURRENT     Average Points: in place, sail number or name order; the Summary (totals only)
                or not
    FINAL       Best of N Races: the same options, and N, the races counted (None: the
                competition's)
    SUMMARY     the Competition Summary: race days, races, finishes, competitors, qualified
    DAYS        the Race Day Summary: each race day's races, sailors and finishes
    LEADERS     the Leading Sailors: the top few on Average Points (3, or as many as wanted)
    RANKING     Ranking: for each sailor, how many times they finished 1st, 2nd, 3rd ... (a
                column per place, up to the last place anyone finished in); in place, sail
                number or name order, or by finishing places (the most 1sts first, then of
                those the most 2nds, and so on); every race day, or those up to a date (until)

The last three are the parts of the text report (Report (simple text)); only the Leading
Sailors has an option, how many.

A definition is not tied to one competition: the same one makes a report for any of the club's
competitions. The club keeps them in its reports folder (storage/report_store.py).
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass, field

from .results import AVERAGE_POINTS, best_of, summary

RACE_DAY, CURRENT, FINAL = "raceday", "current", "final"
SUMMARY, DAYS, LEADERS, RANKING = "summary", "racedays", "leaders", "ranking"
KINDS = (RACE_DAY, CURRENT, FINAL, SUMMARY, DAYS, LEADERS, RANKING)
KIND_TITLES = {RACE_DAY: "Race day results", CURRENT: AVERAGE_POINTS, FINAL: "Best of N Races",
               SUMMARY: "Competition Summary", DAYS: "Race Day Summary",
               LEADERS: "Leading Sailors", RANKING: "Ranking"}
FIXED = (SUMMARY, DAYS)                     # the kinds with no options
TOP = 3                                     # LEADERS: how many, to begin with

BY_RANK, BY_SAIL, BY_NAME, BY_PLACES = "rank", "sail", "name", "places"
ORDERS = (BY_RANK, BY_SAIL, BY_NAME)
RANKING_ORDERS = (BY_PLACES, *ORDERS)       # the Ranking can also be in finishing places order
ORDER_TITLES = {BY_RANK: "place", BY_SAIL: "sail number", BY_NAME: "name",
                BY_PLACES: "most 1sts, then 2nds ..."}

DATE_TODAY, DATE_LATEST_RACE_DAY = "today", "latestraceday"
DATES = (DATE_TODAY, DATE_LATEST_RACE_DAY)

LATEST = "latest"               # the race day a RACE_DAY section shows (the only choice, so far)


@dataclass
class Section:
    kind: str
    names: bool = True          # RACE_DAY: show each sail number's sailor's tag
    order: str = BY_RANK        # CURRENT, FINAL, RANKING: the order of the rows
    totals_only: bool = True    # CURRENT, FINAL: leave out the race days
    races: int | None = None    # FINAL: races counted, in place of the competition's
    day: str = LATEST           # RACE_DAY: which race day
    top: int = TOP              # LEADERS: the top this many places
    until: datetime.date | None = None  # RANKING: the race days up to this date (None: all)

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind of table '{self.kind}'.")
        if self.order not in (RANKING_ORDERS if self.kind == RANKING else ORDERS):
            raise ValueError(f"Unknown order '{self.order}': it should be rank, sail or name"
                             + (", or places." if self.kind == RANKING else "."))
        if self.races is not None and (isinstance(self.races, bool)
                                       or not isinstance(self.races, int) or self.races < 1):
            raise ValueError("The races counted must be a whole number, 1 or more.")
        if isinstance(self.top, bool) or not isinstance(self.top, int) or self.top < 1:
            raise ValueError("The number of leading sailors must be a whole number, 1 or more.")
        if self.day != LATEST:
            raise ValueError(f"Unknown race day '{self.day}': it should be latest.")

    @property
    def label(self) -> str:
        """What the section is, in a list: 'Average Points (Summary), by name'."""
        if self.kind == RACE_DAY:
            return f"{KIND_TITLES[RACE_DAY]} (latest{', with tags' if self.names else ''})"
        if self.kind in FIXED:
            return KIND_TITLES[self.kind]
        if self.kind == LEADERS:
            return f"{KIND_TITLES[LEADERS]} (top {self.top})"
        if self.kind == RANKING:
            return (KIND_TITLES[RANKING]
                    + (f" (to {self.until:%d/%m/%Y})" if self.until else "")
                    + ("" if self.order == BY_RANK else f", by {ORDER_TITLES[self.order]}"))
        title = best_of(self.races) if self.kind == FINAL and self.races else KIND_TITLES[self.kind]
        if self.totals_only:
            title = summary(title)
        return title if self.order == BY_RANK else f"{title}, by {ORDER_TITLES[self.order]}"


@dataclass
class ReportDefinition:
    name: str
    title: str = ""
    date: str = DATE_TODAY
    sections: list[Section] = field(default_factory=list)
    landscape: bool = False     # the pages turned sideways, for wide tables

    def __post_init__(self):
        self.name = (self.name or "").strip()
        self.title = (self.title or "").strip()
        if not self.name:
            raise ValueError("A report needs a name.")
        if self.date not in DATES:
            raise ValueError(f"Unknown date '{self.date}': it should be today or latestraceday.")

    @property
    def page_title(self) -> str:
        return self.title or self.name
