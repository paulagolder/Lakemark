import datetime
import tempfile
import unittest
import zipfile
from pathlib import Path

from app.model.competition import Competition
from app.model.member_list import MemberList
from app.model.report_definition import CURRENT, ReportDefinition, Section
from app.model.sailor import Sailor
from app.storage.club_store import create_club, find_club, list_clubs, set_logo
from app.storage.club_transfer import export_club, export_filename, import_club
from app.storage.competition_store import (delete_competition, list_competitions,
                                           load_competition, save_competition)
from app.storage.errors import StorageError
from app.storage.member_store import load_members, save_members
from app.storage.report_store import list_reports, save_report

ANN = Sailor("   12", "DF95", "Ann", "Smith")


class ClubTransferTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = Path(self._tmp.name)
        self.mine, self.theirs = tmp / "mine", tmp / "theirs"
        self.zip = tmp / "CwMBC.zip"
        self.club = create_club(self.mine, "CwMBC", "Chasewater Model Boat Club")
        save_members(MemberList([ANN]), self.club.sailors_file)
        save_competition(Competition("DF95 2026", 2026, ["df95"]),
                         self.club.competitions_folder / "DF95_2026.cxml")
        logo = tmp / "logo.png"
        logo.write_bytes(b"png")
        set_logo(self.club, logo)

    def make_zip(self, files: dict[str, bytes]) -> Path:
        with zipfile.ZipFile(self.zip, "w") as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        return self.zip

    def test_export_filename(self):
        self.assertEqual(export_filename(self.club, datetime.date(2026, 11, 4)),
                         "CwMBC_club_2026-11-04.zip")

    def test_round_trip(self):
        (self.club.club_folder / "half.xml.tmp").write_text("x", encoding="utf-8")   # left out
        (self.club.output_folder / "page.html").write_text("x", encoding="utf-8")    # left out
        export_club(self.club, self.zip)
        with zipfile.ZipFile(self.zip) as archive:
            self.assertEqual(sorted(archive.namelist()),
                             ["CwMBC/club/CwMBCClasses.xml", "CwMBC/club/CwMBCClub.xml",
                              "CwMBC/club/CwMBCLogo.png", "CwMBC/club/CwMBCSail.xml",
                              "CwMBC/club/backups/CwMBCSail.xml.bak",             # backups too
                              "CwMBC/competitions/DF95_2026.cxml"])

        club = import_club(self.theirs, self.zip)
        self.assertEqual((club.abbreviation, club.title), ("CwMBC", "Chasewater Model Boat Club"))
        self.assertEqual(club.folder, self.theirs / "CwMBC")
        self.assertEqual(load_members(club.sailors_file).sailors, [ANN])
        self.assertEqual(club.logo.read_bytes(), b"png")
        self.assertEqual([c.name for _, c, _ in list_competitions(club.competitions_folder)],
                         ["DF95 2026"])
        self.assertEqual([p.name for p in self.theirs.iterdir()], ["CwMBC"])   # nothing left over

    def test_reports_go_with_the_club(self):
        save_report(ReportDefinition("Weekly notice", sections=[Section(CURRENT)]),
                    self.club.reports_folder)
        export_club(self.club, self.zip)
        with zipfile.ZipFile(self.zip) as archive:
            self.assertIn("CwMBC/club/reports/Weekly_notice.xml", archive.namelist())
        club = import_club(self.theirs, self.zip)
        reports, problems = list_reports(club.reports_folder)
        self.assertEqual(([d.name for _, d in reports], problems), (["Weekly notice"], []))

    def test_backups_and_deleted_go_with_the_club(self):
        competition = self.club.competitions_folder / "Old_2025.cxml"
        save_competition(Competition("Old 2025", 2025, ["df95"]), competition)
        save_competition(Competition("Old 2025", 2025, ["df95"], race_count=3), competition)
        delete_competition(competition)
        report = ReportDefinition("Weekly notice", sections=[Section(CURRENT)])
        save_report(report, self.club.reports_folder)
        save_report(report, self.club.reports_folder)                     # a backup
        export_club(self.club, self.zip)
        with zipfile.ZipFile(self.zip) as archive:
            names = set(archive.namelist())
        for name in ("CwMBC/competitions/backups/Old_2025.cxml.bak",
                     "CwMBC/competitions/backups/Old_2025.cxml.deleted",
                     "CwMBC/club/reports/backups/Weekly_notice.xml.bak"):
            self.assertIn(name, names)
        club = import_club(self.theirs, self.zip)
        self.assertTrue((club.competitions_folder / "backups" / "Old_2025.cxml.deleted").is_file())
        self.assertEqual([c.name for _, c, _ in list_competitions(club.competitions_folder)],
                         ["DF95 2026"])                                   # not the deleted one

    def test_beside_other_clubs(self):
        create_club(self.theirs, "RMBC")
        export_club(self.club, self.zip)
        import_club(self.theirs, self.zip)
        self.assertEqual([c.abbreviation for c in list_clubs(self.theirs)], ["CwMBC", "RMBC"])

    def test_never_overwrites_a_club(self):
        export_club(self.club, self.zip)
        theirs = create_club(self.theirs, "cwmbc", "Their own")
        with self.assertRaises(StorageError):
            import_club(self.theirs, self.zip)
        self.assertEqual(find_club(self.theirs, "CwMBC").title, "Their own")
        self.assertEqual(load_members(theirs.sailors_file).sailors, [])

    def test_refuses_what_is_not_one_club(self):
        club_xml = b"<club><title>X</title></club>"
        details = "CwMBC/club/CwMBCClub.xml"
        bad = {
            "empty": {},
            "no Club.xml": {"CwMBC/club/CwMBCSail.xml": b"<sails/>"},
            "two folders": {details: club_xml, "RMBC/club/RMBCClub.xml": club_xml},
            "leads outside": {details: club_xml, "CwMBC/club/../../evil.txt": b"x"},
            "absolute": {"/CwMBC/club/CwMBCClub.xml": club_xml},
            "sub folder": {details: club_xml, "CwMBC/club/sub/x.txt": b"x"},
            "deeper in reports": {details: club_xml, "CwMBC/club/reports/a/x.xml": b"x"},
            "out of reports": {details: club_xml, "CwMBC/club/reports/../../x": b"x"},
            "output folder": {details: club_xml, "CwMBC/output/page.html": b"x"},
            "loose file": {"CwMBCClub.xml": club_xml},
            "bad abbreviation": {"Chase water/club/Chase waterClub.xml": club_xml},
            "a LakeMark folder's name": {"system/club/systemClub.xml": club_xml},
        }
        for reason, files in bad.items():
            with self.subTest(reason):
                with self.assertRaises(StorageError):
                    import_club(self.theirs, self.make_zip(files))
                self.assertEqual(list_clubs(self.theirs), [])
        self.assertFalse((Path(self._tmp.name) / "evil.txt").exists())

    def test_imports_a_zip_from_1_x(self):
        club_xml = b"<club><title>Chasewater Model Boat Club</title></club>"
        competition = b'<competition year="2026" name="DF65 2026" classes="df65" />'
        report = b'<report name="Weekly notice"><current /></report>'
        self.make_zip({                          # as 1.17 made it, with 1.18's reports
            "CwMBC/CwMBCClub.xml": club_xml, "CwMBC/CwMBCSail.xml": b"<sails />",
            "CwMBC/CwMBCSail.xml.bak": b"<sails />", "CwMBC/CwMBCLogo.png": b"png",
            "CwMBC/DF65_2026.cxml": competition, "CwMBC/DF65_2026.cxml.bak": competition,
            "CwMBC/Old.cxml.deleted": competition,
            "CwMBC/reports/Weekly_notice.xml": report,
            "CwMBC/reports/Weekly_notice.xml.bak": report})
        club = import_club(self.theirs, self.zip)
        self.assertEqual(club.title, "Chasewater Model Boat Club")
        found = sorted(str(p.relative_to(club.folder)).replace("\\", "/")
                       for p in club.folder.rglob("*") if p.is_file())
        self.assertEqual(found, [
            "club/CwMBCClub.xml", "club/CwMBCLogo.png", "club/CwMBCSail.xml",
            "club/backups/CwMBCSail.xml.bak",
            "club/reports/Weekly_notice.xml", "club/reports/backups/Weekly_notice.xml.bak",
            "competitions/DF65_2026.cxml", "competitions/backups/DF65_2026.cxml.bak",
            "competitions/backups/Old.cxml.deleted"])
        self.assertEqual([c.name for _, c, _ in list_competitions(club.competitions_folder)],
                         ["DF65 2026"])
        self.assertEqual([d.name for _, d in list_reports(club.reports_folder)[0]],
                         ["Weekly notice"])

    def test_refuses_what_is_not_a_1_x_club(self):
        club_xml = b"<club><title>X</title></club>"
        details = "CwMBC/CwMBCClub.xml"
        bad = {
            "sub folder": {details: club_xml, "CwMBC/sub/x.txt": b"x"},
            "deeper in reports": {details: club_xml, "CwMBC/reports/a/x.xml": b"x"},
            "leads outside": {details: club_xml, "CwMBC/../evil.txt": b"x"},
            "both layouts": {details: club_xml, "CwMBC/club/CwMBCSail.xml": b"x"},
        }
        for reason, files in bad.items():
            with self.subTest(reason):
                with self.assertRaises(StorageError):
                    import_club(self.theirs, self.make_zip(files))
                self.assertEqual(list_clubs(self.theirs), [])

    def test_export_for_1_x(self):
        save_report(ReportDefinition("Weekly notice", sections=[Section(CURRENT)]),
                    self.club.reports_folder)
        competition = self.club.competitions_folder / "DF95_2026.cxml"
        save_competition(Competition("DF95 2026", 2026, ["df95"], race_count=2), competition)
        self.assertEqual(export_filename(self.club, datetime.date(2026, 12, 1), older=True),
                         "CwMBC_club_2026-12-01_for_1.x.zip")
        export_club(self.club, self.zip, older=True)
        with zipfile.ZipFile(self.zip) as archive:
            self.assertEqual(sorted(archive.namelist()),       # all in one folder, no reports
                             ["CwMBC/CwMBCClasses.xml", "CwMBC/CwMBCClub.xml",
                              "CwMBC/CwMBCLogo.png", "CwMBC/CwMBCSail.xml",
                              "CwMBC/CwMBCSail.xml.bak", "CwMBC/DF95_2026.cxml",
                              "CwMBC/DF95_2026.cxml.bak"])
        club = import_club(self.theirs, self.zip)             # and back into 2.0's layout
        self.assertEqual(load_competition(club.competitions_folder / "DF95_2026.cxml").race_count,
                         2)
        self.assertTrue((club.competitions_folder / "backups" / "DF95_2026.cxml.bak").is_file())

    def test_not_a_zip(self):
        self.zip.write_text("not a zip", encoding="utf-8")
        with self.assertRaises(StorageError):
            import_club(self.theirs, self.zip)


if __name__ == "__main__":
    unittest.main()
