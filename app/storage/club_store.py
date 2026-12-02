"""club_store.py - the clubs in the data folder: finding, creating and changing them.

Each club is a folder in the data folder, holding club/<abbreviation>Club.xml (see
model/club.py):

    <club>
      <title>Rugeley Model Boat Club</title>
      <races>4</races>          the size of a new competition's race days
      <rows>5</rows>
    </club>

races and rows are left out by clubs from before version 2.1: they go by the settings'.

A folder without it is not a club, and is left alone: the data folder may hold other things
too (a portable copy's program, the settings, the data from before 2.0).

Before version 1.05 the data folder held one club's files (RMBC's) directly:
RMBCSail.xml, yachtclasses.xml and the competitions. convert_old_folder moves them into an
RMBC club (since 2.0, straight into its club and competitions folders).

A new installation, a data folder with no settings and no clubs yet, starts with a sample club
(add_sample_club): LMBC, the LakeMark Model Boat Club, with six DF95 sailors (pirates and
navigators from history), a DF95 competition of two race days, and LakeMark's icon as its logo.
It lets someone try the program without entering anything, and holds no real sailors' names.
An existing data folder never gets it.
"""

from __future__ import annotations

import os
import shutil
# Files are only read through xml_file.parse_xml, which refuses XML bombs.
import xml.etree.ElementTree as ET  # nosec B405
from pathlib import Path

from ..model.boat_class import DEFAULT_BOAT_CLASSES, BoatClassList
from ..model.club import LOGO_TYPES, Club, abbreviation_problem
from ..model.limits import MAX_PLACES, MAX_RACES
from ..model.member_list import MemberList
from .boat_class_store import save_boat_classes
from .errors import StorageError
from .member_store import save_members
from .xml_file import BACKUPS_FOLDER, backup_path, parse_xml, write_xml

OLD_CLUB = "RMBC"                        # whose files were in the data folder before 1.05
OLD_SAILORS_FILE = "RMBCSail.xml"
OLD_CLASSES_FILE = "yachtclasses.xml"
OLD_COMPETITIONS = "*.cxml*"             # competitions, with their .bak and .deleted copies
SAMPLE_CLUB_FOLDER = Path(__file__).parent.parent / "resources" / "sample" / "LMBC"


def load_club(folder) -> Club | None:
    """The club in this folder, or None if it is not a club's folder."""
    folder = Path(folder)
    club = Club(folder.name, folder)
    if abbreviation_problem(folder.name) or not club.details_file.is_file():
        return None
    try:
        root = parse_xml(club.details_file)
    except (OSError, ET.ParseError):
        return club                      # unreadable: the abbreviation will do as its title
    club.title = (root.findtext("title") or "").strip() or club.abbreviation
    club.races = _size(root.findtext("races"), MAX_RACES)
    club.rows = _size(root.findtext("rows"), MAX_PLACES)
    return club


def _size(text: str | None, maximum: int) -> int | None:
    """A number from 1 to maximum; missing or anything else: None (the settings')."""
    text = (text or "").strip()
    return int(text) if text.isdigit() and 1 <= int(text) <= maximum else None


def list_clubs(data_dir) -> list[Club]:
    """Every club in the data folder, in alphabetical order."""
    try:
        folders = [p for p in Path(data_dir).iterdir() if p.is_dir()]
    except OSError:
        return []
    clubs = [club for club in map(load_club, folders) if club is not None]
    return sorted(clubs, key=lambda c: c.abbreviation.casefold())


def find_club(data_dir, abbreviation: str) -> Club | None:
    """The club with this abbreviation (ignoring case), or None."""
    return next((c for c in list_clubs(data_dir) if c.is_called(abbreviation)), None)


def save_club(club: Club) -> None:
    """Write the club's details (its title, and its new race days' size). Raises StorageError."""
    root = ET.Element("club")
    ET.SubElement(root, "title").text = club.title
    for tag, value in (("races", club.races), ("rows", club.rows)):
        if value is not None:
            ET.SubElement(root, tag).text = str(value)
    write_xml(root, club.details_file, make_folder=True)


def create_club(data_dir, abbreviation: str, title: str = "",
                size: tuple[int | None, int | None] = (None, None)) -> Club:
    """Make a new club's folder, with its details, no sailors yet and the default boat classes.
    size is the (races, rows) its competitions' new race days start with (the settings').

    Raises StorageError if the abbreviation is not allowed or the club is already there.
    """
    abbreviation = abbreviation.strip()
    problem = abbreviation_problem(abbreviation)
    if problem:
        raise StorageError(problem)
    existing = find_club(data_dir, abbreviation)
    if existing is not None:
        raise StorageError(f"There is already a club {existing.abbreviation}.")
    club = Club(abbreviation, Path(data_dir) / abbreviation, title, *size)
    if club.folder.exists() and any(club.folder.iterdir()):
        raise StorageError(f"There is already a folder {club.folder} with other files in it.")
    save_club(club)
    save_members(MemberList(), club.sailors_file)
    save_boat_classes(BoatClassList(DEFAULT_BOAT_CLASSES), club.classes_file)
    try:
        club.competitions_folder.mkdir(exist_ok=True)
        club.output_folder.mkdir(exist_ok=True)
    except OSError as exc:
        raise StorageError(f"Could not make the club's folders: {exc.strerror or exc}") from exc
    return club


def set_logo(club: Club, image) -> Path:
    """Copy an image (PNG or GIF) into the club's folder as its logo, replacing any logo it
    had. Returns the logo's path. Raises StorageError."""
    image = Path(image)
    suffix = image.suffix.lower()
    if suffix not in LOGO_TYPES:
        raise StorageError("The logo must be a PNG or GIF picture. Save it as PNG first "
                           "(most picture programs can).")
    target = club.logo_file(suffix)
    try:
        shutil.copyfile(image, target)
    except shutil.SameFileError:
        pass
    except OSError as exc:
        raise StorageError(f"Could not copy {image.name}: {exc.strerror or exc}") from exc
    for other in LOGO_TYPES:
        if other != suffix:
            _remove(club.logo_file(other))
    return target


def remove_logo(club: Club) -> None:
    """Raises StorageError."""
    for suffix in LOGO_TYPES:
        _remove(club.logo_file(suffix))


def _remove(path: Path) -> None:
    try:
        path.unlink(missing_ok=True)
    except OSError as exc:
        raise StorageError(f"Could not remove {path.name}: {exc.strerror or exc}") from exc


def has_old_files(data_dir) -> bool:
    """Whether the data folder still has a club's files directly in it (before 1.05)."""
    data_dir = Path(data_dir)
    return ((data_dir / OLD_SAILORS_FILE).exists() or (data_dir / OLD_CLASSES_FILE).exists()
            or any(data_dir.glob(OLD_COMPETITIONS)))


def is_new_data_dir(data_dir) -> bool:
    """Whether the data folder is a new installation's: no settings, no clubs, no data from
    before 2.0 (a system folder) and no files from before 1.05 (it may not exist yet, or hold
    only a portable copy's program and README)."""
    data_dir = Path(data_dir)
    return (not (data_dir / "properties.xml").exists() and not list_clubs(data_dir)
            and not (data_dir / "system").exists() and not has_old_files(data_dir))


def add_sample_club(data_dir, sample: Path = SAMPLE_CLUB_FOLDER) -> Club | None:
    """Copy the sample club into the data folder. Returns it, or None if it could not be copied
    (the program then starts with no club, as before)."""
    target = Path(data_dir) / sample.name
    try:
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        shutil.copytree(sample, target)
    except OSError:
        return None
    return load_club(target)


def convert_old_folder(data_dir, title: str = "", logo: Path | None = None,
                       source=None) -> Club | None:
    """Move a data folder from before 1.05 (source, by default data_dir itself) into an RMBC
    club in data_dir: RMBCSail.xml and yachtclasses.xml (as RMBCClasses.xml) into its club
    folder, and the competitions into its competitions folder, their backups and deleted
    competitions into the backups folders. The club
    gets title, and a copy of logo.

    Returns the RMBC club, or None if there was nothing to move. Raises StorageError; whatever
    was moved before the error stays moved, and the rest is moved the next time.
    """
    data_dir = Path(data_dir)
    source = data_dir if source is None else Path(source)
    if not has_old_files(source):
        return None
    club = find_club(data_dir, OLD_CLUB)
    if club is None:
        club = Club(OLD_CLUB, data_dir / OLD_CLUB, title)
        save_club(club)
    moves = []
    for old, new in ((source / OLD_SAILORS_FILE, club.sailors_file),
                     (source / OLD_CLASSES_FILE, club.classes_file)):
        moves += [(old, new), (old.with_name(old.name + ".bak"), backup_path(new))]
    for path in sorted(source.glob(OLD_COMPETITIONS)):     # backups and deleted ones aside
        folder = club.competitions_folder
        moves.append((path, folder / BACKUPS_FOLDER / path.name
                      if path.suffix in (".bak", ".deleted") else folder / path.name))
    for old, new in moves:
        if not old.is_file():
            continue
        if new.exists():
            raise StorageError(f"Cannot move {old.name} into {new.parent}: it already has one.")
        try:
            new.parent.mkdir(parents=True, exist_ok=True)
            os.replace(old, new)
        except OSError as exc:
            raise StorageError(f"Could not move {old.name}: {exc.strerror or exc}") from exc
    if logo is not None and club.logo is None and Path(logo).is_file():
        set_logo(club, logo)
    return club
