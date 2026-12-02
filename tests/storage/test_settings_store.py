import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.model.limits import DEFAULT_RACES, DEFAULT_ROWS, MAX_RACES, SESSION_RACES
from app.storage.settings_store import (
    DATA_DIR,
    OLD_SYSTEM_FOLDER,
    PROPERTIES_FILE,
    downloads_dir,
    find_data_dir,
    load_settings,
    move_old_data_dir,
    old_output_dir,
    old_title,
    save_settings,
)


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name) / "data"         # a data folder named with --data

    def write(self, text: str) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / PROPERTIES_FILE).write_text(text, encoding="utf-8")

    def test_creates_folder_and_default_file(self):
        settings = load_settings(self.dir)
        self.assertTrue((self.dir / PROPERTIES_FILE).exists())
        self.assertEqual((settings.default_club, settings.default_rows, settings.default_columns),
                         ("", DEFAULT_ROWS, DEFAULT_RACES))
        self.assertEqual(settings.data_dir, self.dir)

    def test_reads_values(self):
        self.write("<properties><default_club> CwMBC </default_club><default_rows>8</default_rows>"
                   "<default_columns>3</default_columns></properties>")
        settings = load_settings(self.dir)
        self.assertEqual((settings.default_club, settings.default_rows, settings.default_columns),
                         ("CwMBC", 8, 3))

    def test_saves_the_default_club(self):
        settings = load_settings(self.dir)
        settings.default_club = "RMBC"
        self.assertTrue(save_settings(settings))
        self.assertEqual(load_settings(self.dir).default_club, "RMBC")

    def test_old_title(self):
        self.write("<properties><title> Rugeley Model Boat Club </title></properties>")
        self.assertEqual(old_title(self.dir), "Rugeley Model Boat Club")
        for default in ("LakeMark", "Lakemark", "RC Yacht Race Tables", ""):  # never set: no title
            self.write(f"<properties><title>{default}</title></properties>")
            self.assertEqual(old_title(self.dir), "")
        self.assertEqual(old_title(Path(self._tmp.name) / "missing"), "")

    def test_bad_values_fall_back_or_are_limited(self):
        self.write("<properties><default_club> </default_club><default_rows>lots</default_rows>"
                   "<default_columns>99</default_columns></properties>")
        settings = load_settings(self.dir)
        self.assertEqual((settings.default_club, settings.default_rows, settings.default_columns),
                         ("", DEFAULT_ROWS, MAX_RACES))

    def test_session_races(self):
        self.assertEqual(load_settings(self.dir).session_races, SESSION_RACES)   # made: 8
        self.assertIn("<session_races>8</session_races>",
                      (self.dir / "properties.xml").read_text(encoding="utf-8"))
        self.write("<properties><session_races>6</session_races></properties>")
        self.assertEqual(load_settings(self.dir).session_races, 6)

    def test_no_output_folder_any_more(self):
        self.write("<properties><output_folder>results</output_folder></properties>")
        settings = load_settings(self.dir)
        self.assertFalse(hasattr(settings, "output_folder"))     # each club has its own
        save_settings(settings)
        self.assertNotIn("output_folder", (self.dir / PROPERTIES_FILE).read_text(encoding="utf-8"))

    def test_old_output_folder(self):
        system = Path(self._tmp.name) / "LakeMark" / OLD_SYSTEM_FOLDER
        self.assertEqual(old_output_dir(system), system.parent / "output")    # the default
        system.mkdir(parents=True)
        for text, expected in (
                ("<output_folder>results</output_folder>", system.parent / "results"),
                ("<output_folder>~/Documents/LakeMark_output</output_folder>",  # an old default
                 system.parent / "output"),
                (f"<output_folder>{Path(self._tmp.name) / 'web'}</output_folder>",
                 Path(self._tmp.name) / "web")):
            (system / PROPERTIES_FILE).write_text(f"<properties>{text}</properties>",
                                                  encoding="utf-8")
            self.assertEqual(old_output_dir(system), expected)
        other = Path(self._tmp.name) / "data"                  # named with --data, not system
        self.assertEqual(old_output_dir(other), Path.home() / "Documents" / "LakeMark_output")

    def old_dirs(self) -> tuple[Path, Path, Path]:
        home = Path(self._tmp.name)
        return home / ".lakemark", home / ".pyraceresults", home / "Documents/LakeMark"

    def test_default_data_folder_is_in_documents(self):
        self.assertEqual(DATA_DIR.name, "LakeMark")
        self.assertEqual(DATA_DIR.parent.name, "Documents")

    def test_moves_the_old_data_folder_to_where_1_18_kept_it(self):
        lakemark, pyraceresults, data = self.old_dirs()
        (lakemark / "RMBC").mkdir(parents=True)
        (lakemark / "RMBC" / "RMBCClub.xml").write_text("<club/>", encoding="utf-8")
        move_old_data_dir(data, (lakemark, pyraceresults))
        self.assertFalse(lakemark.exists())
        self.assertTrue((data / OLD_SYSTEM_FOLDER / "RMBC" / "RMBCClub.xml").exists())

    def test_moves_the_oldest_data_folder_if_it_is_the_only_one(self):
        lakemark, pyraceresults, data = self.old_dirs()
        pyraceresults.mkdir()
        (pyraceresults / "DF95_2026.cxml").write_text("<competition/>", encoding="utf-8")
        move_old_data_dir(data, (lakemark, pyraceresults))
        self.assertFalse(pyraceresults.exists())
        self.assertTrue((data / OLD_SYSTEM_FOLDER / "DF95_2026.cxml").exists())

    def test_leaves_the_old_data_folder_once_there_is_data(self):
        lakemark, pyraceresults, data = self.old_dirs()
        lakemark.mkdir()
        for there in (data / OLD_SYSTEM_FOLDER, data / PROPERTIES_FILE):   # 1.11 to 1.18, 2.0
            with self.subTest(there.name):
                data.mkdir(parents=True, exist_ok=True)
                there.mkdir() if there.suffix == "" else there.write_text("<properties/>")
                move_old_data_dir(data, (lakemark, pyraceresults))
                self.assertTrue(lakemark.exists())                  # left for the user to sort out
                there.rmdir() if there.is_dir() else there.unlink()

    def test_no_old_data_folder(self):
        lakemark, pyraceresults, data = self.old_dirs()
        move_old_data_dir(data, (lakemark, pyraceresults))
        self.assertFalse(data.exists())                             # load_settings makes it

    def test_portable_copy_uses_its_own_folder(self):
        program = Path(self._tmp.name) / "LakeMark"
        program.mkdir()
        self.assertEqual(find_data_dir(program), DATA_DIR)          # just a program file
        (program / PROPERTIES_FILE).write_text("<properties/>", encoding="utf-8")
        self.assertEqual(find_data_dir(program), program)

    def test_a_new_stick_is_known_by_its_readme(self):
        program = Path(self._tmp.name) / "LakeMark"
        program.mkdir()
        (program / "README.txt").write_text("LakeMark - portable copy", encoding="utf-8")
        self.assertEqual(find_data_dir(program), program)          # no settings yet

    def test_portable_copy_from_before_2_0(self):
        program = Path(self._tmp.name) / "LakeMark"
        (program / OLD_SYSTEM_FOLDER).mkdir(parents=True)          # to be moved to 2.0's layout
        self.assertEqual(find_data_dir(program), program)

    @unittest.skipIf(sys.platform in ("win32", "darwin"), "Linux desktops name the folders")
    def test_downloads_folder_named_by_the_desktop(self):
        config, home = Path(self._tmp.name) / "config", Path(self._tmp.name) / "home"
        (home / "Téléchargements").mkdir(parents=True)
        config.mkdir()
        (config / "user-dirs.dirs").write_text(
            '# written by xdg-user-dirs-update\nXDG_DOWNLOAD_DIR="$HOME/Téléchargements"\n',
            encoding="utf-8")
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(config)}), \
                mock.patch.object(Path, "home", return_value=home):
            self.assertEqual(downloads_dir(), home / "Téléchargements")
            (config / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/"\n', encoding="utf-8")
            self.assertEqual(downloads_dir(), home)          # turned off, and no ~/Downloads
            (home / "Downloads").mkdir()
            self.assertEqual(downloads_dir(), home / "Downloads")
            (config / "user-dirs.dirs").unlink()
            self.assertEqual(downloads_dir(), home / "Downloads")

    def test_broken_file_uses_defaults(self):
        self.write("<properties><default_rows>")
        self.assertEqual(load_settings(self.dir).default_rows, DEFAULT_ROWS)


if __name__ == "__main__":
    unittest.main()
