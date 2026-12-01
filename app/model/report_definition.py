"""report_definition.py - a report the user has designed, to make again whenever it is wanted.

    definition = ReportDefinition("Weekly notice", "Results", DATE_TODAY,
                                  [Section(RACE_DAY), Section(CURRENT, order=BY_RANK)])

A report has a name (what it is chosen by), a title (printed on the page; blank: the name), a
date (the day it is made, or the latest race day's) and its sections, printed in order. Each
section is one table, with its own options:

    RACE_DAY    the latest race day's results: show the sailors' names or not
    CURRENT     the current results: in place, sail number or name order; totals only or not
    FINAL       the final results: the same options, and races counted (None: the competition's)

A definition is not tied to one competition: the same one makes a report for any of the club's
competitions. The club keeps them in its reports folder (storage/report_store.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field

RACE_DAY, CURRENT, FINAL = "raceday", "current", "final"
KINDS = (RACE_DAY, CURRENT, FINAL)
KIND_TITLES = {RACE_DAY: "Race day results", CURRENT: "Current results", FINAL: "Final results"}

BY_RANK, BY_SAIL, BY_NAME = "rank", "sail", "name"
ORDERS = (BY_RANK, BY_SAIL, BY_NAME)
ORDER_TITLES = {BY_RANK: "place", BY_SAIL: "sail number", BY_NAME: "name"}

DATE_TODAY, DATE_LATEST_RACE_DAY = "today", "latestraceday"
DATES = (DATE_TODAY, DATE_LATEST_RACE_DAY)

LATEST = "latest"               # the race day a RACE_DAY section shows (the only choice, so far)


@dataclass
class Section:
    kind: str
    names: bool = True          # RACE_DAY: show each sail number's sailor
    order: str = BY_RANK        # CURRENT, FINAL: the order of the rows
    totals_only: bool = True    # CURRENT, FINAL: leave out the race days
    races: int | None = None    # FINAL: races counted, in place of the competition's
    day: str = LATEST           # RACE_DAY: which race day

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind of table '{self.kind}'.")
        if self.order not in ORDERS:
            raise ValueError(f"Unknown order '{self.order}': it should be rank, sail or name.")
        if self.races is not None and (isinstance(self.races, bool)
                                       or not isinstance(self.races, int) or self.races < 1):
            raise ValueError("The races counted must be a whole number, 1 or more.")
        if self.day != LATEST:
            raise ValueError(f"Unknown race day '{self.day}': it should be latest.")

    @property
    def label(self) -> str:
        """What the section is, in a list: 'Current results (by name, totals only)'."""
        if self.kind == RACE_DAY:
            return f"{KIND_TITLES[RACE_DAY]} (latest{', with names' if self.names else ''})"
        details = [] if self.order == BY_RANK else [f"by {ORDER_TITLES[self.order]}"]
        if self.kind == FINAL and self.races:
            details.insert(0, f"best {self.races} races")
        if self.totals_only:
            details.append("totals only")
        return KIND_TITLES[self.kind] + (f" ({', '.join(details)})" if details else "")


@dataclass
class ReportDefinition:
    name: str
    title: str = ""
    date: str = DATE_TODAY
    sections: list[Section] = field(default_factory=list)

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
