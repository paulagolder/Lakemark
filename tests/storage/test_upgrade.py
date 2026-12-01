import tempfile
import unittest
import zipfile
from pathlib import Path

from app.storage.club_store import find_club, is_new_data_dir, list_clubs
from app.storage.competition_store import list_competitions
from app.storage.member_store import load_members
from app.storage.report_store import list_reports
from app.storage.settings_store import load_settings
from app.storage.upgrade import KEPT_AS, LOG_FILE, needs_upgrade, upgrade

SAILORS = ('<sails><sail sailnumber="   12" boatclass="DF95" forename="Ann" surname="Smith" />'
           '</sails>')
COMPETITION = '<competition year="2026" name="DF95 2026" classes="df95" />'


class UpgradeTests(unittest.TestCase):
    """A data folder from 1.x: Documents/LakeMark/system and output beside it."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.data = Path(self._tmp.name) / "LakeMark"
        self.system = self.data / "system"
        self.write("system/properties.xml",
                   "<properties><default_club>RMBC</default_club><default_rows>6</default_rows>"
                   "<output_folder>output</output_folder></properties>")
        self.old_club("RMBC", "Rugeley Model Boat Club")
        self.write("system/RMBC/RMBCSail.xml.bak", SAILORS)
        self.write("system/RMBC/RMBCLogo.png", "png")
        self.write("system/RMBC/DF95_2026.cxml", COMPETITION)
        self.write("system/RMBC/DF95_2026.cxml.bak", COMPETITION)
        self.write("system/RMBC/Old.cxml.deleted", COMPETITION)
        self.write("system/RMBC/reports/Weekly_notice.xml",
                   '<report name="Weekly notice"><current /></report>')
        self.write("system/RMBC/reports/Weekly_notice.xml.bak",
                   '<report name="Weekly notice"><current /></report>')
        self.old_club("CwMBC", "Chasewater Model Boat Club")
        self.write("system/notes.txt", "my notes")                     # the user's own
        self.write("output/RMBC/DF95_2026/Day_1.html", "<html/>")
        self.write("output/Race Day 21-09-2026.csv", "12")              # no club's: left

    def write(self, name: str, text: str) -> Path:
        path = self.data / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def old_club(self, abbreviation: str, title: str) -> None:
        self.write(f"system/{abbreviation}/{abbreviation}Club.xml",
                   f"<club><title>{title}</title></club>")
        self.write(f"system/{abbreviation}/{abbreviation}Sail.xml", SAILORS)
        self.write(f"system/{abbreviation}/{abbreviation}Classes.xml",
                   '<classes><boatclass key="df95" fullname="DF95" /></classes>')

    def files(self, folder: Path) -> list[str]:
        return sorted(str(p.relative_to(folder)).replace("\\", "/")
                      for p in folder.rglob("*") if p.is_file())

    def test_moves_every_club_into_the_new_layout(self):
        self.assertTrue(needs_upgrade(self.data))
        result = upgrade(self.data)
        self.assertEqual((result.clubs, result.problems), (["CwMBC", "RMBC"], []))
        self.assertEqual([c.abbreviation for c in list_clubs(self.data)], ["CwMBC", "RMBC"])
        rmbc = find_club(self.data, "RMBC")
        self.assertEqual(rmbc.title, "Rugeley Model Boat Club")
        self.assertEqual(self.files(rmbc.folder), [
            "club/RMBCClasses.xml", "club/RMBCClub.xml", "club/RMBCLogo.png", "club/RMBCSail.xml",
            "club/backups/RMBCSail.xml.bak",
            "club/reports/Weekly_notice.xml", "club/reports/backups/Weekly_notice.xml.bak",
            "competitions/DF95_2026.cxml", "competitions/backups/DF95_2026.cxml.bak",
            "competitions/backups/Old.cxml.deleted",
            "output/DF95_2026/Day_1.html"])                            # its exports moved too
        self.assertEqual(load_members(rmbc.sailors_file).sailors[0].name, "Ann Smith")
        self.assertEqual([c.name for _, c, _ in list_competitions(rmbc.competitions_folder)],
                         ["DF95 2026"])
        self.assertEqual([d.name for _, d in list_reports(rmbc.reports_folder)[0]],
                         ["Weekly notice"])
        cwmbc = find_club(self.data, "CwMBC")                       # no competitions yet,
        self.assertTrue(cwmbc.competitions_folder.is_dir())         # but its folders all the same
        self.assertTrue(cwmbc.output_folder.is_dir())

    def test_keeps_the_old_data(self):
        before = {name: (self.system / name).read_bytes() for name in self.files(self.system)}
        result = upgrade(self.data)
        kept = self.data / KEPT_AS
        self.assertEqual(result.old_folder, kept)
        self.assertFalse(self.system.exists())
        self.assertEqual({name: (kept / name).read_bytes() for name in self.files(kept)}, before)
        for abbreviation in ("RMBC", "CwMBC"):                      # and a zip of each club
            with zipfile.ZipFile(self.data / "backups" / f"{abbreviation}_before_2.0.zip") as z:
                self.assertIn(f"{abbreviation}/{abbreviation}Club.xml", z.namelist())
        self.assertIn("Moved: CwMBC, RMBC", (self.data / "backups" / LOG_FILE).read_text())
        self.assertFalse((self.data / "output").exists())          # what no club had: put away
        self.assertTrue((self.data / "backups" / "output (before 2.0)" /
                         "Race Day 21-09-2026.csv").is_file())
        self.assertTrue(any("output (before 2.0)" in note for note in result.notes))

    def test_copies_the_settings(self):
        upgrade(self.data)
        settings = load_settings(self.data)
        self.assertEqual((settings.default_club, settings.default_rows), ("RMBC", 6))

    def test_a_clash_leaves_that_club_and_the_next_start_finishes(self):
        self.old_club("CMBC", "Chasewater")
        self.write("CMBC/CMBCClub.xml", "<club/>")                 # a stray unzipped copy
        result = upgrade(self.data)
        self.assertEqual(result.clubs, ["CwMBC", "RMBC"])
        self.assertEqual(len(result.problems), 1)
        self.assertIn("CMBC was not moved", result.problems[0])
        self.assertEqual(result.old_folder, self.system)            # kept, to try again
        self.assertTrue(needs_upgrade(self.data))
        self.assertTrue((self.data / "output" / "Race Day 21-09-2026.csv").is_file())  # not yet

        (self.data / "CMBC").rename(self.data / "CMBC (old copy)")  # the user moves it
        again = upgrade(self.data)
        self.assertEqual((again.clubs, again.problems), (["CMBC"], []))   # the rest were done
        self.assertEqual([c.abbreviation for c in list_clubs(self.data)], ["CMBC", "CwMBC", "RMBC"])
        self.assertEqual(again.old_folder, self.data / KEPT_AS)
        self.assertFalse(needs_upgrade(self.data))
        self.assertFalse((self.data / "output").exists())          # now, with all clubs moved
        self.assertIsNone(upgrade(self.data))                       # nothing more to do

    def test_an_empty_old_output_folder_just_goes(self):
        (self.data / "output" / "Race Day 21-09-2026.csv").unlink()
        result = upgrade(self.data)
        self.assertFalse((self.data / "output").exists())
        self.assertFalse((self.data / "backups" / "output (before 2.0)").exists())
        self.assertEqual(result.notes, [])

    def test_an_output_folder_set_elsewhere_is_left(self):
        web = Path(self._tmp.name) / "web"
        self.write("system/properties.xml", f"<properties><output_folder>{web}</output_folder>"
                                            "</properties>")
        (web / "RMBC" / "DF95_2026").mkdir(parents=True)
        result = upgrade(self.data)
        self.assertTrue((web / "RMBC" / "DF95_2026").is_dir())      # where the user put it
        self.assertTrue(any(str(web) in note for note in result.notes))

    def test_a_portable_copy_never_started(self):
        for path in sorted(self.data.rglob("*"), reverse=True):
            path.unlink() if path.is_file() else path.rmdir()
        self.write("system/README.txt", "a portable copy's")        # as an old stick came
        result = upgrade(self.data)
        self.assertEqual((result.clubs, result.problems), ([], []))
        self.assertTrue((self.data / KEPT_AS / "README.txt").is_file())
        self.assertTrue(is_new_data_dir(self.data))                 # so it gets the sample club

    def test_files_from_before_1_05(self):
        for path in sorted((self.system / "RMBC").rglob("*"), reverse=True):
            path.unlink() if path.is_file() else path.rmdir()
        (self.system / "RMBC").rmdir()                       # no RMBC club folder yet
        self.write("system/RMBCSail.xml", SAILORS)
        self.write("system/yachtclasses.xml",
                   '<classes><boatclass key="iom" fullname="IOM" /></classes>')
        self.write("system/Spring.cxml", COMPETITION)
        result = upgrade(self.data)
        self.assertEqual((result.clubs, result.problems), (["CwMBC", "RMBC"], []))
        rmbc = find_club(self.data, "RMBC")
        self.assertTrue((rmbc.competitions_folder / "Spring.cxml").is_file())
        self.assertEqual(load_members(rmbc.sailors_file).sailors[0].name, "Ann Smith")

    def test_files_from_before_1_05_beside_an_rmbc_club(self):
        self.write("system/yachtclasses.xml", "<classes />")     # RMBC has its own classes
        result = upgrade(self.data)
        self.assertEqual(len(result.problems), 1)                 # said, not overwritten
        self.assertIn("yachtclasses.xml", result.problems[0])
        self.assertTrue((self.system / "yachtclasses.xml").is_file())

    def test_nothing_to_move(self):
        empty = Path(self._tmp.name) / "new"
        self.assertFalse(needs_upgrade(empty))
        self.assertIsNone(upgrade(empty))


if __name__ == "__main__":
    unittest.main()
