"""settings_store.py - the settings: the data folder and its properties.xml.

The data folder is Documents/LakeMark (the same layout as a portable copy, below). It holds a
folder for each club (see model/club.py) and properties.xml, the program's settings:

    <properties>
      <default_club>RMBC</default_club>
      <default_rows>5</default_rows>
      <default_columns>4</default_columns>
      <session_races>8</session_races>
    </properties>

default_club is the club chosen last time, which the program opens with (unless it is started
with --club); blank, or a club no longer in the data folder: it opens with no club chosen.
default_rows and default_columns are the size a new club's race days start with (races are
columns); the club can change it, and each competition in turn (see model/limits.py).
session_races is how many races a session usually holds: adding more to a race day, the race day
window suggests continuing in a new session (another race day on the same date).
Each club's exports go in its own output folder (Club.output_folder).

A portable copy (on a USB stick, say) keeps everything together, the program beside its data:

    LakeMark/
        lakemark             the program
        README.txt           how the copy works (portable/README.txt)
        properties.xml       the settings
        RMBC/                a folder for each club
        ...

The program uses its own folder as the data folder when its README.txt (or properties.xml) is
beside it (find_data_dir): a new stick has no settings yet, and gets the sample club. A copy installed from a stick (install-windows.bat) is the same folder in
Documents, so it finds its data the same way; a program file anywhere else uses
Documents/LakeMark, the same data.

Before version 2.0 the data folder was a system folder inside that one (Documents/LakeMark/system,
or beside the program), and properties.xml also had <output_folder>, where Export HTML wrote:
old_output_dir reads it, for moving the old files (storage/upgrade.py). Before 1.05 it also had
the club's <title> (old_title). Before version 1.11 the data folder was ~/.lakemark, and before
1.04 ~/.pyraceresults: move_old_data_dir moves the old one to where 1.11 to 1.18 kept it, and
the move to 2.0's layout follows.

The folder and file are created with these defaults the first time the program runs. A missing
or unreadable value falls back to its default, and numbers are kept within the limits in
model/limits.py.
"""

from __future__ import annotations

import os
import shutil
import sys
# Files are only read through xml_file.parse_xml, which refuses XML bombs.
import xml.etree.ElementTree as ET  # nosec B405
from dataclasses import dataclass
from pathlib import Path

from ..model.limits import DEFAULT_RACES, DEFAULT_ROWS, MAX_PLACES, MAX_RACES, SESSION_RACES
from .xml_file import parse_xml



def documents_dir() -> Path:
    """The user's Documents folder (see _user_folder)."""
    return _user_folder("FDD39AD0-238F-46AF-ADB4-6C85480369C7", "DOCUMENTS", "Documents")


def downloads_dir() -> Path:
    """The user's Downloads folder (see _user_folder), or the home folder if there is none."""
    folder = _user_folder("374DE290-123F-4565-9164-39C4925E467B", "DOWNLOAD", "Downloads")
    return folder if folder.is_dir() else Path.home()


def _user_folder(windows_id: str, xdg_name: str, default: str) -> Path:
    """One of the user's own folders. Windows lets it be moved (to OneDrive, say), so ask Windows
    where it is (windows_id: its FOLDERID). A Linux desktop may give it a name in the user's
    language (~/Téléchargements), kept in ~/.config/user-dirs.dirs as XDG_<xdg_name>_DIR. Otherwise,
    and on macOS, it is ~/<default>."""
    if sys.platform == "win32":
        try:
            import ctypes
            import uuid
            folder_id = ctypes.create_string_buffer(uuid.UUID(windows_id).bytes_le, 16)
            path = ctypes.c_wchar_p()
            if ctypes.windll.shell32.SHGetKnownFolderPath(folder_id, 0, None,
                                                         ctypes.byref(path)) == 0:
                try:
                    return Path(path.value)
                finally:
                    ctypes.windll.ole32.CoTaskMemFree(path)
        except (OSError, AttributeError, ValueError):
            pass
    elif sys.platform != "darwin":
        folder = _xdg_user_dir(xdg_name)
        if folder is not None:
            return folder
    return Path.home() / default


def _xdg_user_dir(name: str) -> Path | None:
    """XDG_<name>_DIR="$HOME/Downloads" from ~/.config/user-dirs.dirs, or None."""
    config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    try:
        lines = (config / "user-dirs.dirs").read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    for line in lines:
        key, _, value = line.partition("=")
        if key.strip() == f"XDG_{name}_DIR":
            value = value.strip().strip('"').replace("$HOME", str(Path.home()))
            folder = Path(value)
            # "$HOME/" means the setting is off: the home folder itself is not the folder
            return folder if folder.is_absolute() and folder != Path.home() else None
    return None


DATA_DIR = documents_dir() / "LakeMark"         # laid out like a portable copy
OLD_SYSTEM_FOLDER = "system"             # the data folder before 2.0, in the folder above
OLD_DATA_DIRS = (Path.home() / ".lakemark",      # the data folder before version 1.11
                 Path.home() / ".pyraceresults")  # before version 1.04
PROPERTIES_FILE = "properties.xml"
PORTABLE_README = "README.txt"           # beside the program: a portable or installed copy
DEFAULT_TITLE = "LakeMark"               # the program's windows, before a club is chosen
# Before 2.0, the output folder (for exports) when properties.xml did not say: beside a system
# folder, or for a data folder named with --data; and earlier defaults, which nothing in the
# program set, so a file holding one of them meant the default.
OLD_PORTABLE_OUTPUT_FOLDER = "output"
OLD_DEFAULT_OUTPUT_FOLDER = "~/Documents/LakeMark_output"
OLD_OUTPUT_FOLDERS = ("~/Documents/raceresult_output", "~/Documents/lakemark_output",
                      "~/Documents/Lakemark_output", "~/Documents/LakeMark_output")
# RMBC's logo, made from club_logo.svg. Before 1.05 every copy showed it; now each club has
# its own, and this one is only given to the RMBC folder made from an old data folder.
RMBC_LOGO_FILE = Path(__file__).parent.parent / "resources" / "club_logo.png"


@dataclass
class Settings:
    data_dir: Path
    default_club: str = ""                           # the club chosen last; blank: none yet
    default_rows: int = DEFAULT_ROWS
    default_columns: int = DEFAULT_RACES             # races in a new race day
    session_races: int = SESSION_RACES               # more: suggest a new session

    @property
    def size(self) -> tuple[int, int]:
        """The races and rows a new club's race days start with."""
        return self.default_columns, self.default_rows


def find_data_dir(program_dir) -> Path:
    """The program's own folder if it is a portable or installed copy's (its README.txt beside
    it, as on a stick, or properties.xml, or a system folder from before 2.0), otherwise
    Documents/LakeMark."""
    program_dir = Path(program_dir)
    if ((program_dir / PORTABLE_README).is_file() or (program_dir / PROPERTIES_FILE).is_file()
            or (program_dir / OLD_SYSTEM_FOLDER).is_dir()):
        return program_dir
    return DATA_DIR


def move_old_data_dir(data_dir: Path = DATA_DIR, olds: tuple[Path, ...] = OLD_DATA_DIRS) -> None:
    """Before version 1.11 the data folder was ~/.lakemark (and before 1.04, when the program
    was called pyraceresults, ~/.pyraceresults). Move the first one found to where 1.11 to 1.18
    kept the data, data_dir/system, so the move to 2.0's layout picks it up. Only for a data
    folder that has neither: one from 2.0 (properties.xml) nor one from before (system). If it
    cannot be moved it is left alone."""
    if (data_dir / PROPERTIES_FILE).exists() or (data_dir / OLD_SYSTEM_FOLDER).exists():
        return
    for old in olds:
        if old.is_dir():
            try:
                data_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(str(old), str(data_dir / OLD_SYSTEM_FOLDER))
            except OSError:
                pass
            return


def old_output_dir(system_dir) -> Path:
    """The output folder of a data folder from before 2.0 (a system folder): <output_folder> in
    its properties.xml, the default if it has none. A relative folder is beside the system
    folder."""
    system_dir = Path(system_dir)
    default = (OLD_PORTABLE_OUTPUT_FOLDER if system_dir.name == OLD_SYSTEM_FOLDER
               else OLD_DEFAULT_OUTPUT_FOLDER)
    try:
        folder = (parse_xml(system_dir / PROPERTIES_FILE).findtext("output_folder") or "").strip()
    except (OSError, ET.ParseError):
        folder = ""
    if not folder or folder in OLD_OUTPUT_FOLDERS:
        folder = default
    return system_dir.parent / os.path.expandvars(os.path.expanduser(folder))


def _number(root: ET.Element, tag: str, default: int, maximum: int) -> int:
    try:
        return min(max(int((root.findtext(tag) or "").strip()), 1), maximum)
    except ValueError:
        return default


def settings_from_xml(root: ET.Element, data_dir: Path) -> Settings:
    return Settings(
        data_dir=data_dir,
        default_club=(root.findtext("default_club") or "").strip(),
        default_rows=_number(root, "default_rows", DEFAULT_ROWS, MAX_PLACES),
        default_columns=_number(root, "default_columns", DEFAULT_RACES, MAX_RACES),
        session_races=_number(root, "session_races", SESSION_RACES, MAX_RACES),
    )


def settings_to_xml(settings: Settings) -> ET.Element:
    root = ET.Element("properties")
    ET.SubElement(root, "default_club").text = settings.default_club
    ET.SubElement(root, "default_rows").text = str(settings.default_rows)
    ET.SubElement(root, "default_columns").text = str(settings.default_columns)
    ET.SubElement(root, "session_races").text = str(settings.session_races)
    return root


def save_settings(settings: Settings) -> bool:
    """Write data_dir/properties.xml. False if it cannot be written (the settings still hold
    for this run)."""
    root = settings_to_xml(settings)
    ET.indent(root)
    try:
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        ET.ElementTree(root).write(settings.data_dir / PROPERTIES_FILE, encoding="utf-8",
                                   xml_declaration=True)
    except OSError:
        return False
    return True


def old_title(data_dir) -> str:
    """The <title> in a properties.xml from before 1.05 (blank if none, or the default)."""
    try:
        title = (parse_xml(Path(data_dir) / PROPERTIES_FILE).findtext("title") or "").strip()
    except (OSError, ET.ParseError):
        return ""
    return "" if title in (DEFAULT_TITLE, "Lakemark", "RC Yacht Race Tables") else title


def load_settings(data_dir=DATA_DIR) -> Settings:
    """Read data_dir/properties.xml, creating the folder and a default file if they are missing.

    Never raises: if the file cannot be read or written, the defaults are used.
    """
    data_dir = Path(data_dir)
    path = data_dir / PROPERTIES_FILE
    defaults = Settings(data_dir)
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        if not path.exists() and not save_settings(defaults):
            return defaults
        return settings_from_xml(parse_xml(path), data_dir)
    except (OSError, ET.ParseError):
        return defaults
