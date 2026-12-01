"""club_transfer.py - a club as a single zip file, to hand it over to another race manager.

    path = export_club(club, "CwMBC_club_2026-11-04.zip")
    path = export_club(club, "CwMBC_club_2026-11-04_for_1.x.zip", older=True)
    club = import_club(data_dir, path)          # from either kind of zip

The zip holds the club's folder as it is (model/club.py), but for its output folder (web pages,
PDFs and CSV files, which can be made again): its details, sailors, classes, logo and report
definitions, and its competitions, with their backups and deleted ones:

    CwMBC/
        club/
            CwMBCClub.xml
            CwMBCSail.xml
            ...
            backups/
            reports/
                Weekly_notice.xml
                backups/
        competitions/
            DF65_2026.cxml
            ...
            backups/

Before version 2.0 a club's files were all in one folder, so a zip made by 1.x (or by export_club
with older=True, for someone still using 1.x) holds them so:

    CwMBC/
        CwMBCClub.xml
        CwMBCSail.xml
        ...
        DF65_2026.cxml
        DF65_2026.cxml.bak
        reports/                (from 1.18: its report definitions)

Importing tells the two apart by where the club's details are (CwMBC/club/CwMBCClub.xml, or
CwMBC/CwMBCClub.xml), and puts each file of an old zip where 2.0 keeps it: the competitions in
competitions/, their backups and deleted ones in competitions/backups/, the club's other files
in club/ (backups in club/backups/), and the reports in club/reports/. The older zip leaves the
reports out, as 1.17 and earlier refuse a zip with a folder in the club's.

Importing puts the folder into the data folder, where the program finds it like any other club.
A zip is only imported if it is one club's folder (with its Club.xml) and nothing else: only the
club's own folders, no names that lead outside it, and not too big. A club that is already there
(the same abbreviation, ignoring case) is never overwritten.
"""

from __future__ import annotations

import datetime
import os
import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from ..model.club import (CLUB_FOLDER, COMPETITIONS_FOLDER, OUTPUT_FOLDER, REPORTS_FOLDER, Club,
                          abbreviation_problem)
from .club_store import find_club, load_club
from .errors import StorageError
from .xml_file import BACKUPS_FOLDER

MAX_FILES = 2_000                   # a club has a few dozen files
MAX_BYTES = 200_000_000             # in all, unpacked; a club is well under 1 MB plus its logo
_SKIPPED = (".tmp",)                # half-written files, never part of a club
# The folders a zip may hold, inside the club's folder; each holds only files.
FOLDERS = ((CLUB_FOLDER,), (CLUB_FOLDER, BACKUPS_FOLDER),
           (CLUB_FOLDER, REPORTS_FOLDER), (CLUB_FOLDER, REPORTS_FOLDER, BACKUPS_FOLDER),
           (COMPETITIONS_FOLDER,), (COMPETITIONS_FOLDER, BACKUPS_FOLDER))


def export_filename(club: Club, today: datetime.date | None = None, older: bool = False) -> str:
    """'CwMBC_club_2026-11-04.zip' ('CwMBC_club_2026-11-04_for_1.x.zip' for older versions)."""
    date = (today or datetime.date.today()).isoformat()
    return f"{club.abbreviation}_club_{date}{'_for_1.x' if older else ''}.zip"


def export_club(club: Club, path, older: bool = False) -> Path:
    """Write the club's folder to a zip file at path; older: laid out for LakeMark 1.x, all in
    one folder and without the reports. Raises StorageError."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    entries = _older_entries(club) if older else [
        (file, "/".join((club.abbreviation, *folder, file.name)))
        for folder in FOLDERS for file in _files(club.folder.joinpath(*folder))]
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as archive:
            for file, name in entries:
                archive.write(file, name)
        os.replace(tmp, path)
    except OSError as exc:
        raise StorageError(f"Could not write {path.name}: {exc.strerror or exc}") from exc
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
    return path


def _files(folder: Path) -> list[Path]:
    """The files in folder (none if there is no folder), leaving out half-written ones."""
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.is_file() and not p.name.endswith(_SKIPPED))


def _older_entries(club: Club) -> list[tuple[Path, str]]:
    """(file, name in the zip) for LakeMark 1.x: every file but the reports, in one folder."""
    entries, names = [], set()
    for folder in ((CLUB_FOLDER,), (CLUB_FOLDER, BACKUPS_FOLDER), (COMPETITIONS_FOLDER,),
                   (COMPETITIONS_FOLDER, BACKUPS_FOLDER)):
        for file in _files(club.folder.joinpath(*folder)):
            if file.name.casefold() in names:           # cannot happen: their names differ
                raise StorageError(f"Two files are called {file.name}: cannot put them in one "
                                   "folder for LakeMark 1.x.")
            names.add(file.name.casefold())
            entries.append((file, f"{club.abbreviation}/{file.name}"))
    return entries


def _club_files(archive: zipfile.ZipFile) -> tuple[str, list[tuple[zipfile.ZipInfo, tuple]]]:
    """The club's abbreviation, and each file to unpack with where it goes in the club's folder
    (('competitions', 'DF95_2026.cxml')). Raises StorageError if the zip is not one club's
    folder, laid out by 2.0 or by 1.x."""
    members = [m for m in archive.infolist() if not m.is_dir()]
    if not members:
        raise StorageError("The zip file is empty.")
    if len(members) > MAX_FILES or sum(m.file_size for m in members) > MAX_BYTES:
        raise StorageError("The zip file is too big to be a club.")
    folders = set()
    for member in members:
        parts = PurePosixPath(member.filename).parts
        if (len(parts) < 2 or "\\" in member.filename or ":" in member.filename
                or any(part in (".", "..") for part in parts)):
            raise StorageError(f"The zip file should hold one club folder; it has "
                               f"{member.filename}.")
        folders.add(parts[0])
    if len(folders) != 1:
        raise StorageError(f"The zip file holds more than one folder: {', '.join(sorted(folders))}.")
    abbreviation = folders.pop()
    names = {m.filename for m in members}
    new = f"{abbreviation}/{CLUB_FOLDER}/{abbreviation}Club.xml"
    old = f"{abbreviation}/{abbreviation}Club.xml"
    if abbreviation_problem(abbreviation) or not (new in names or old in names):
        raise StorageError(f"The zip file is not a club exported from LakeMark (no {new} "
                           "in it).")
    place = _new_place if new in names else _old_place
    files = []
    for member in members:
        inside = tuple(PurePosixPath(member.filename).parts[1:])
        target = place(inside)
        if target is None:
            raise StorageError("The zip file should hold one club folder with its club and "
                               f"competitions folders; it has {member.filename}.")
        files.append((member, target))
    return abbreviation, files


def _new_place(inside: tuple) -> tuple | None:
    """Where a file of a 2.0 zip goes: where it is, if that is one of the club's folders."""
    return inside if inside[:-1] in FOLDERS else None


def _old_place(inside: tuple) -> tuple | None:
    """Where a file of a 1.x zip goes in 2.0's layout (None: nowhere, so it is refused)."""
    name = inside[-1]
    set_aside = name.endswith((".bak", ".deleted"))
    if len(inside) == 2 and inside[0] == REPORTS_FOLDER:            # 1.18's reports
        return ((CLUB_FOLDER, REPORTS_FOLDER, BACKUPS_FOLDER, name) if set_aside
                else (CLUB_FOLDER, REPORTS_FOLDER, name))
    if len(inside) != 1:
        return None
    competition = name.endswith((".cxml", ".cxml.bak", ".cxml.deleted"))
    folder = COMPETITIONS_FOLDER if competition else CLUB_FOLDER
    return (folder, BACKUPS_FOLDER, name) if set_aside else (folder, name)


def import_club(data_dir, path) -> Club:
    """Unpack a club's zip file into the data folder and return the club.

    Raises StorageError if it is not a club's zip file, or the club is already there.
    """
    data_dir, path = Path(data_dir), Path(path)
    try:
        with zipfile.ZipFile(path) as archive:
            abbreviation, files = _club_files(archive)
            existing = find_club(data_dir, abbreviation)
            if existing is not None:
                raise StorageError(f"There is already a club {existing.abbreviation} in "
                                   f"{data_dir}. Its folder is never overwritten: move or rename "
                                   f"{existing.folder} first if this one should replace it.")
            target = data_dir / abbreviation
            if target.exists():
                raise StorageError(f"There is already a folder {target}.")
            data_dir.mkdir(parents=True, exist_ok=True)
            # Unpacked beside the data's clubs first, then moved into place, so a failure
            # part-way through never leaves half a club.
            with tempfile.TemporaryDirectory(dir=data_dir, prefix=".import-") as tmp:
                folder = Path(tmp) / abbreviation
                folder.mkdir()
                for member, inside in files:
                    place = folder.joinpath(*inside)        # in club/, competitions/ ...
                    place.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(member) as source, open(place, "wb") as copy:
                        shutil.copyfileobj(source, copy)
                for inside in (COMPETITIONS_FOLDER, OUTPUT_FOLDER):  # every club has them
                    (folder / inside).mkdir(exist_ok=True)
                os.replace(folder, target)
    except zipfile.BadZipFile:
        raise StorageError(f"{path.name} is not a zip file.") from None
    except OSError as exc:
        raise StorageError(f"Could not import {path.name}: {exc.strerror or exc}") from exc
    club = load_club(target)
    if club is None:                     # cannot happen: its Club.xml was checked above
        raise StorageError(f"{target} is not a club folder.")
    return club
