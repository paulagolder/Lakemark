"""upgrade.py - moving a data folder from LakeMark 1.x to 2.0's layout, the first time 2.0 runs.

    result = upgrade(data_dir)          # None if there is nothing to move
    result.clubs, result.problems, result.notes, result.old_folder

Before 2.0 the data was in a system folder inside the data folder (Documents/LakeMark/system,
or beside the program on a stick): properties.xml, and a folder for each club holding all its
files, with the exports in an output folder beside it (output/RMBC/DF95_2026/ ...). 2.0 keeps
each club in its own folder at the top, with club/, competitions/ and output/ (model/club.py).

Each old club is first saved as a zip file, as LakeMark 1.x would export it, in the data
folder's backups folder (backups/RMBC_before_2.0.zip), then imported from that zip like any
club zip (club_transfer.import_club), which puts every file in its new place. So the old club
files are never changed or deleted: they are copied. Then:

    the club's exports move from output/RMBC/ into RMBC/output/ (only from the usual output
    folder, beside the system folder: an output folder set somewhere else is left as it is);
    what is then left in that output folder (belonging to no club) moves into the backups folder
    as 'output (before 2.0)';
    properties.xml is copied up into the data folder;
    files from before 1.05 left in the system folder become an RMBC club (convert_old_folder);
    the system folder is renamed 'system (before 2.0)', with anything else in it (notes, say).

A club that cannot be moved (a folder of its name is already there) is left in the system
folder, which then keeps its name, and the problem is reported; the next start tries again,
skipping the clubs already moved. What was done is written to backups/upgrade to 2.0.txt.
"""

from __future__ import annotations

import datetime
import os
# Files are only read through xml_file.parse_xml, which refuses XML bombs.
import xml.etree.ElementTree as ET  # nosec B405
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from ..model.club import REPORTS_FOLDER, abbreviation_problem
from .club_store import convert_old_folder, find_club, has_old_files
from .club_transfer import import_club
from .errors import StorageError
from .settings_store import (OLD_SYSTEM_FOLDER, PROPERTIES_FILE, RMBC_LOGO_FILE, load_settings,
                             old_output_dir, old_title, save_settings, settings_from_xml)
from .xml_file import BACKUPS_FOLDER, parse_xml

KEPT_AS = f"{OLD_SYSTEM_FOLDER} (before 2.0)"   # the old system folder, once everything is moved
OLD_OUTPUT_KEPT_AS = "output (before 2.0)"      # in backups: what is left of the old output folder
LOG_FILE = "upgrade to 2.0.txt"


@dataclass
class UpgradeResult:
    clubs: list[str] = field(default_factory=list)      # the clubs moved (this time)
    problems: list[str] = field(default_factory=list)   # what could not be done
    notes: list[str] = field(default_factory=list)      # what else the user should know
    old_folder: Path | None = None                      # where the system folder is now


def needs_upgrade(data_dir) -> bool:
    return (Path(data_dir) / OLD_SYSTEM_FOLDER).is_dir()


def old_clubs(system: Path) -> list[Path]:
    """The club folders of a 1.x data folder: each holds <abbreviation>Club.xml."""
    try:
        folders = sorted(p for p in system.iterdir() if p.is_dir())
    except OSError:
        return []
    return [p for p in folders
            if not abbreviation_problem(p.name) and (p / f"{p.name}Club.xml").is_file()]


def upgrade(data_dir, today: datetime.date | None = None) -> UpgradeResult | None:
    """Move a 1.x data folder's clubs into 2.0's layout (see above). None if there is no
    system folder. Never raises: what fails is in the result's problems."""
    data_dir = Path(data_dir)
    system = data_dir / OLD_SYSTEM_FOLDER
    if not system.is_dir():
        return None
    result = UpgradeResult()
    backups = data_dir / BACKUPS_FOLDER
    output = old_output_dir(system)
    moving_output = output == data_dir / "output"       # the usual place, not one set elsewhere
    for folder in old_clubs(system):
        abbreviation = folder.name
        zip_path = backups / f"{abbreviation}_before_2.0.zip"
        try:
            if zip_path.exists() and find_club(data_dir, abbreviation) is not None:
                continue                                 # moved on an earlier try
            backups.mkdir(parents=True, exist_ok=True)
            _zip_old_club(folder, zip_path)
            club = import_club(data_dir, zip_path)
        except StorageError as exc:
            result.problems.append(f"{abbreviation} was not moved: {exc}")
            continue
        result.clubs.append(club.abbreviation)
        if moving_output:
            _move_output(output / abbreviation, club.output_folder, result)
        else:
            club.output_folder.mkdir(exist_ok=True)
    if not moving_output and result.clubs:
        result.notes.append(f"The exports made before 2.0 are still in {output}, where they "
                            "were. From now on each club's go in its own output folder.")
    _copy_settings(system, data_dir, result)
    _convert_oldest(system, data_dir, result)
    if not result.problems:
        result.old_folder = _keep_old_folder(system, result)
        if moving_output:
            _put_away_old_output(output, backups, result)
    else:
        result.old_folder = system
    _write_log(backups, result, today or datetime.date.today())
    return result


def _zip_old_club(folder: Path, zip_path: Path) -> None:
    """The club as LakeMark 1.x exported it: its files, and its reports folder (1.18)."""
    tmp = zip_path.with_name(zip_path.name + ".tmp")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as archive:
            for file in sorted(p for p in folder.iterdir() if p.is_file()):
                if not file.name.endswith(".tmp"):
                    archive.write(file, f"{folder.name}/{file.name}")
            reports = folder / REPORTS_FOLDER
            if reports.is_dir():
                for file in sorted(p for p in reports.iterdir() if p.is_file()):
                    archive.write(file, f"{folder.name}/{REPORTS_FOLDER}/{file.name}")
        os.replace(tmp, zip_path)
    except OSError as exc:
        raise StorageError(f"Could not save the backup {zip_path.name}: "
                           f"{exc.strerror or exc}") from exc
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def _move_output(old: Path, new: Path, result: UpgradeResult) -> None:
    """Move the club's old exports (a folder per competition, and files) into its output folder;
    anything already there under the same name is left where it was."""
    try:
        new.mkdir(parents=True, exist_ok=True)
        if not old.is_dir():
            return
        for item in sorted(old.iterdir()):
            target = new / item.name
            if target.exists():
                result.notes.append(f"{item} was left where it was: {target} is already there.")
                continue
            os.replace(item, target)
        if not any(old.iterdir()):
            old.rmdir()
    except OSError as exc:
        result.problems.append(f"Could not move all of {old} into {new}: {exc.strerror or exc}")


def _copy_settings(system: Path, data_dir: Path, result: UpgradeResult) -> None:
    """The old properties.xml (the club to open, rows and columns) as the data folder's."""
    new = data_dir / PROPERTIES_FILE
    if new.exists() or not (system / PROPERTIES_FILE).is_file():
        return
    try:
        settings = settings_from_xml(parse_xml(system / PROPERTIES_FILE), data_dir)
    except (OSError, ET.ParseError):                     # unreadable: the defaults will do
        settings = load_settings(data_dir)
    if not save_settings(settings):
        result.problems.append(f"Could not write {new}.")


def _convert_oldest(system: Path, data_dir: Path, result: UpgradeResult) -> None:
    """Files from before 1.05 still directly in the system folder become an RMBC club."""
    if not has_old_files(system):
        return
    try:
        club = convert_old_folder(data_dir, old_title(system), RMBC_LOGO_FILE, source=system)
    except StorageError as exc:
        result.problems.append(f"Files from before LakeMark 1.05 were not moved: {exc}")
        return
    if club is not None and club.abbreviation not in result.clubs:
        result.clubs.append(club.abbreviation)
        settings = load_settings(data_dir)
        if not settings.default_club:
            settings.default_club = club.abbreviation
            save_settings(settings)


def _keep_old_folder(system: Path, result: UpgradeResult) -> Path:
    """Rename the system folder, so it is out of the way but nothing in it is lost."""
    kept, n = system.with_name(KEPT_AS), 2
    while kept.exists():
        kept, n = system.with_name(f"{KEPT_AS} {n}"), n + 1
    try:
        os.replace(system, kept)
    except OSError as exc:
        result.problems.append(f"Could not rename {system} to {kept.name}: {exc.strerror or exc}")
        return system
    return kept


def _put_away_old_output(output: Path, backups: Path, result: UpgradeResult) -> None:
    """What is left in the old output folder, once each club's exports are out of it, belongs to
    no club (exports from before the clubs had a folder each, say): move it into the backups
    folder, out of the way but not lost. An empty one just goes."""
    try:
        if not output.is_dir():
            return
        if not any(output.iterdir()):
            output.rmdir()
            return
        kept, n = backups / OLD_OUTPUT_KEPT_AS, 2
        while kept.exists():
            kept, n = backups / f"{OLD_OUTPUT_KEPT_AS} {n}", n + 1
        backups.mkdir(parents=True, exist_ok=True)
        os.replace(output, kept)
    except OSError as exc:
        result.notes.append(f"{output} was left where it was: {exc.strerror or exc}")
        return
    result.notes.append(f"The exports in {output.name} that belonged to no club were moved to "
                        f"{kept}.")


def _write_log(backups: Path, result: UpgradeResult, today: datetime.date) -> None:
    lines = [f"LakeMark 2.0: the data moved to the new layout on {today.isoformat()}", ""]
    lines += [f"Moved: {', '.join(result.clubs) or 'no clubs'}",
              f"Backups of the clubs as they were: {backups}"]
    if result.old_folder is not None:
        lines.append(f"The old data folder: {result.old_folder}")
    lines += [""] + [f"Problem: {p}" for p in result.problems]
    lines += [f"Note: {n}" for n in result.notes]
    try:
        backups.mkdir(parents=True, exist_ok=True)
        with open(backups / LOG_FILE, "a", encoding="utf-8") as log:
            log.write("\n".join(lines).rstrip() + "\n\n")
    except OSError:
        pass                                             # the summary is still shown
