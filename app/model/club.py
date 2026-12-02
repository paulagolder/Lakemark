"""club.py - a club that the program keeps results for, and the names of its files.

Each club has its own folder in the data folder (Documents/LakeMark), named by its
abbreviation, and its files are named by the abbreviation too:

    RMBC/
        club/                   the club itself:
            RMBCClub.xml        its title (shown at the top of windows and web pages), and the
                                size of a new competition's race days
            RMBCSail.xml        its sailors
            RMBCClasses.xml     its boat classes
            RMBCLogo.png        its logo (or .gif), if it has one
            reports/            its report definitions (Weekly_notice.xml ...)
        competitions/           its competitions (DF95_2026.cxml ...)
        output/                 what is exported: web pages, PDFs and CSV files

A folder is a club's if it has club/<abbreviation>Club.xml (storage/club_store.py). Before
version 2.0 a club's files were all in one folder, in the data folder's system folder; the
first start of 2.0 moves them.

An abbreviation is 1 to MAX_ABBREVIATION letters or digits, such as RMBC or CwMBC, but not one
of the data folder's own folders (system, output, backups). Clubs are told apart ignoring case,
so a launcher started with --club cwmbc finds CwMBC.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

MAX_ABBREVIATION = 10
LOGO_TYPES = (".png", ".gif")            # what Tk 8.6 can show
CLUB_FOLDER = "club"                     # in a club's folder: the club's own files
COMPETITIONS_FOLDER = "competitions"
OUTPUT_FOLDER = "output"
REPORTS_FOLDER = "reports"               # in the club folder
RESERVED = ("system", "output", "backups")   # the data folder's own folders, not clubs

_ABBREVIATION = re.compile(rf"[A-Za-z0-9]{{1,{MAX_ABBREVIATION}}}")


def abbreviation_problem(abbreviation: str) -> str | None:
    """Why this cannot be a club's abbreviation, or None if it can."""
    if not _ABBREVIATION.fullmatch(abbreviation):
        return (f"A club's abbreviation must be 1 to {MAX_ABBREVIATION} letters or digits, "
                "such as RMBC or CwMBC.")
    if abbreviation.casefold() in RESERVED:
        return f"A club cannot be called {abbreviation}: LakeMark uses that name for a folder."
    return None


@dataclass
class Club:
    abbreviation: str
    folder: Path                # the club's folder: Documents/LakeMark/RMBC
    title: str = ""             # blank: the abbreviation
    races: int | None = None    # a new competition's race days: races (None: the settings')
    rows: int | None = None     # and rows

    @property
    def size(self) -> tuple[int | None, int | None]:
        return self.races, self.rows

    def __post_init__(self):
        self.folder = Path(self.folder)
        self.title = (self.title or "").strip() or self.abbreviation

    @property
    def club_folder(self) -> Path:
        """The club's own files: details, sailors, classes, logo and reports."""
        return self.folder / CLUB_FOLDER

    @property
    def competitions_folder(self) -> Path:
        return self.folder / COMPETITIONS_FOLDER

    @property
    def output_folder(self) -> Path:
        """Where the club's web pages, PDFs and CSV files go (a folder per competition)."""
        return self.folder / OUTPUT_FOLDER

    @property
    def details_file(self) -> Path:
        return self.club_folder / f"{self.abbreviation}Club.xml"

    @property
    def sailors_file(self) -> Path:
        return self.club_folder / f"{self.abbreviation}Sail.xml"

    @property
    def classes_file(self) -> Path:
        return self.club_folder / f"{self.abbreviation}Classes.xml"

    @property
    def reports_folder(self) -> Path:
        """The club's report definitions, one file each (storage/report_store.py)."""
        return self.club_folder / REPORTS_FOLDER

    def logo_file(self, suffix: str) -> Path:
        return self.club_folder / f"{self.abbreviation}Logo{suffix}"

    @property
    def logo(self) -> Path | None:
        """The club's logo file, or None if it has none."""
        return next((path for path in map(self.logo_file, LOGO_TYPES) if path.is_file()), None)

    def is_called(self, abbreviation: str) -> bool:
        return self.abbreviation.casefold() == abbreviation.strip().casefold()
