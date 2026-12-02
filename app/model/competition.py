"""competition.py - a competition: its details, and its race days (as many as it has).

    name        gives the file name ("DF65 2026" -> DF65_2026.cxml), and is the title unless
                there is a full name
    full_name   free text, the title shown in windows, reports and web pages ("DF65 Summer
                Series 2026 - Chasewater"); blank: the name
    year
    classes     the ids (keys in the club's classes file) of the boat classes that race,
                such as ["df65", "victoria"]; every race day is open to all of them
    race_count  each boat's best race_count races count towards its points (None: all of them)
    directory   the sub folder of the output folder that Export HTML writes into
    races, rows the size a new race day starts with (None: the club's)
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field

from .boat_class import class_key
from .limits import MAX_YEAR, MIN_YEAR, size_problem
from .race_day import RaceDay, dated_name


def safe_file_name(text: str, fallback: str) -> str:
    """Text made safe for a file or folder name: 'DF65 / IOM' -> 'DF65_IOM'."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("_.") or fallback


def split_list(text: str) -> list[str]:
    """'df65, victoria' -> ['df65', 'victoria']."""
    return [part.strip() for part in text.split(",") if part.strip()]


@dataclass
class Competition:
    name: str
    year: int
    classes: list[str]
    race_count: int | None = None
    directory: str = ""
    race_days: list[RaceDay] = field(default_factory=list)
    full_name: str = ""
    races: int | None = None
    rows: int | None = None

    def __post_init__(self):
        self.name = (self.name or "").strip()
        self.full_name = " ".join((self.full_name or "").split())   # one line
        if not self.name:
            raise ValueError("A competition needs a name.")
        if (isinstance(self.year, bool) or not isinstance(self.year, int)
                or not MIN_YEAR <= self.year <= MAX_YEAR):
            raise ValueError(f"The year must be a whole number between {MIN_YEAR} and {MAX_YEAR}.")
        self.classes = _unique([str(c).strip() for c in self.classes])
        if not self.classes:
            raise ValueError("A competition needs at least one boat class, for example DF95.")
        if self.race_count is not None and (isinstance(self.race_count, bool)
                                            or not isinstance(self.race_count, int)
                                            or self.race_count < 1):
            raise ValueError("The number of races counted must be a whole number of at least 1.")
        self.directory = safe_file_name((self.directory or "").strip() or self.name, "competition")
        problem = size_problem(self.races, self.rows)
        if problem:
            raise ValueError(problem)

    @property
    def size(self) -> tuple[int | None, int | None]:
        return self.races, self.rows

    @property
    def title(self) -> str:
        """What the competition is called on screen and in reports: its full name, if it has
        one, or else its name."""
        return self.full_name or self.name

    def has_class(self, boat_class: str) -> bool:
        return class_key(boat_class) in {class_key(c) for c in self.classes}

    def next_race_day_name(self, date: datetime.date | None = None) -> str:
        """A default name that no existing race day is using: 'Race Day 30-12-1978' for a date
        ('Race Day 30-12-1978 session 2' if that is taken: a second session that day), or else
        'Race day 3'."""
        taken = {d.name for d in self.race_days}
        if date is not None:
            name, n = dated_name(date), 2
            candidate = name
            while candidate in taken:
                candidate, n = f"{name} session {n}", n + 1
            return candidate
        n = len(self.race_days) + 1
        while f"Race day {n}" in taken:
            n += 1
        return f"Race day {n}"

    def up_to(self, date: datetime.date) -> Competition:
        """A copy with only the race days up to and including this date (undated ones too,
        as their date is not known), for results as they stood then."""
        copy = self.with_details(self)
        copy.race_days = [d for d in self.race_days if d.date is None or d.date <= date]
        return copy

    def add_race_day(self, day: RaceDay) -> int:
        """Add a race day in date order and return its index: before the first race day dated
        after it, so a later session of a day goes after that day's others. An undated race
        day, or one dated after all the others, goes at the end."""
        index = next((i for i, other in enumerate(self.race_days)
                      if day.date and other.date and other.date > day.date), len(self.race_days))
        self.race_days.insert(index, day)
        return index

    def replace_race_day(self, index: int, day: RaceDay) -> None:
        self.race_days[index] = day

    def remove_race_day(self, index: int) -> RaceDay:
        return self.race_days.pop(index)

    def with_details(self, details: Competition) -> Competition:
        """A copy with the name, full name, year, classes, race count, directory and new race
        days' size of details, and this competition's race days."""
        return Competition(details.name, details.year, details.classes, details.race_count,
                           details.directory, self.race_days, details.full_name,
                           details.races, details.rows)

    def same_details(self, other: Competition) -> bool:
        return ((self.name, self.full_name, self.year, self.classes, self.race_count,
                 self.directory, self.races, self.rows)
                == (other.name, other.full_name, other.year, other.classes, other.race_count,
                    other.directory, other.races, other.rows))


def _unique(names: list[str]) -> list[str]:
    """Without blanks, and without repeats (ignoring case and spaces), in the order given."""
    seen, result = set(), []
    for name in names:
        if name and class_key(name) not in seen:
            seen.add(class_key(name))
            result.append(name)
    return result
