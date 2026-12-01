"""report_store.py - read and write the club's report definitions, one file each in its reports
folder (Club.reports_folder: RMBC/reports/Weekly_notice.xml, say):

    <report name="Weekly notice" title="Results" date="today" page="portrait">
      <raceday which="latest" names="yes" />
      <current order="rank" totalsonly="yes" />
      <final order="name" totalsonly="no" races="20" />
      <summary />
      <racedays />
      <leaders top="3" />
    </report>

page is portrait or landscape (left out: portrait). The sections are the elements in order; races on <final> is left out to count the
competition's races counted. The file is named after the report (safe_file_name), but its name
is the one inside it. Deleting a report renames its file to '<name>.deleted', so nothing is lost.
"""

from __future__ import annotations

import os
# Files are only read through xml_file.parse_xml, which refuses XML bombs.
import xml.etree.ElementTree as ET  # nosec B405
from pathlib import Path

from ..model.competition import safe_file_name
from ..model.report_definition import (FINAL, FIXED, KINDS, LEADERS, RACE_DAY, TOP,
                                       ReportDefinition, Section)
from .errors import StorageError
from .xml_file import parse_xml, write_xml

SUFFIX = ".xml"
PORTRAIT, LANDSCAPE = "portrait", "landscape"


def report_to_xml(definition: ReportDefinition) -> ET.Element:
    root = ET.Element("report", {"name": definition.name, "title": definition.title,
                                 "date": definition.date,
                                 "page": LANDSCAPE if definition.landscape else PORTRAIT})
    for section in definition.sections:
        if section.kind == RACE_DAY:
            attrs = {"which": section.day, "names": _yes(section.names)}
        elif section.kind in FIXED:
            attrs = {}
        elif section.kind == LEADERS:
            attrs = {"top": str(section.top)}
        else:
            attrs = {"order": section.order, "totalsonly": _yes(section.totals_only)}
            if section.kind == FINAL and section.races:
                attrs["races"] = str(section.races)
        ET.SubElement(root, section.kind, attrs)
    return root


def report_from_xml(root: ET.Element, name: str = "The report file") -> ReportDefinition:
    if root.tag != "report":
        raise StorageError(f"{name} should contain a <report> element.")
    sections = []
    for number, el in enumerate(root, start=1):
        if el.tag not in KINDS:
            raise StorageError(f"{name}, table {number}: unknown kind of table <{el.tag}>.")
        try:
            races = el.get("races", "").strip()
            top = el.get("top", "").strip()
            sections.append(Section(el.tag, names=_bool(el.get("names"), True),
                                    order=el.get("order", "rank").strip(),
                                    totals_only=_bool(el.get("totalsonly"), True),
                                    races=int(races) if races else None,
                                    day=el.get("which", "latest").strip(),
                                    top=int(top) if top else TOP))
        except ValueError as exc:
            raise StorageError(f"{name}, table {number}: {exc}") from exc
    page = root.get("page", PORTRAIT).strip().lower() or PORTRAIT
    if page not in (PORTRAIT, LANDSCAPE):
        raise StorageError(f"{name}: page should be portrait or landscape, not '{page}'.")
    try:
        return ReportDefinition(root.get("name", ""), root.get("title", ""),
                                root.get("date", "today").strip(), sections,
                                landscape=page == LANDSCAPE)
    except ValueError as exc:
        raise StorageError(f"{name}: {exc}") from exc


def report_path(folder, name: str) -> Path:
    """Where the report called name is kept in folder."""
    return Path(folder) / (safe_file_name(name, "report") + SUFFIX)


def save_report(definition: ReportDefinition, folder, old_path=None) -> Path:
    """Write the report to its file in folder (making the folder if need be), keeping the
    previous version as <name>.bak. old_path: the report's file before it was renamed, moved
    to the new name first. Returns the file. Raises StorageError."""
    path = report_path(folder, definition.name)
    if old_path is not None and Path(old_path) != path and Path(old_path).exists():
        try:
            os.replace(old_path, path)
        except OSError as exc:
            raise StorageError(f"Could not rename {Path(old_path).name}: "
                               f"{exc.strerror or exc}") from exc
    write_xml(report_to_xml(definition), path, make_folder=True)
    return path


def load_report(path) -> ReportDefinition:
    """Raises StorageError."""
    path = Path(path)
    try:
        root = parse_xml(path)
    except ET.ParseError as exc:
        raise StorageError(f"{path.name} is not valid XML: {exc}") from exc
    except OSError as exc:
        raise StorageError(f"Could not read {path.name}: {exc.strerror or exc}") from exc
    return report_from_xml(root, path.name)


def list_reports(folder) -> tuple[list[tuple[Path, ReportDefinition]], list[str]]:
    """Every report in folder, by name, and what was wrong with any file that could not be read.
    No folder: no reports."""
    folder = Path(folder)
    reports, problems = [], []
    if not folder.is_dir():
        return reports, problems
    for path in sorted(folder.glob("*" + SUFFIX)):
        try:
            reports.append((path, load_report(path)))
        except StorageError as exc:
            problems.append(str(exc))
    reports.sort(key=lambda item: item[1].name.casefold())
    return reports, problems


def delete_report(path) -> Path:
    """Take a report out of the list by renaming its file to '<name>.deleted' (replacing an
    earlier one). Rename it back to bring it back. Returns the new path."""
    path = Path(path)
    deleted = path.with_name(path.name + ".deleted")
    try:
        os.replace(path, deleted)
    except OSError as exc:
        raise StorageError(f"Could not delete {path.name}: {exc.strerror or exc}") from exc
    return deleted


def _yes(value: bool) -> str:
    return "yes" if value else "no"


def _bool(text: str | None, default: bool) -> bool:
    if text is None or not text.strip():
        return default
    value = text.strip().lower()
    if value in ("yes", "true", "1"):
        return True
    if value in ("no", "false", "0"):
        return False
    raise ValueError(f"'{text}' should be yes or no.")
