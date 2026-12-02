import datetime
import tempfile
import unittest
from pathlib import Path

from app.model.report_definition import (BY_NAME, CURRENT, DATE_LATEST_RACE_DAY, DAYS, FINAL,
                                         LEADERS, RANKING, RACE_DAY, SUMMARY, ReportDefinition,
                                         Section)
from app.storage.errors import StorageError
from app.storage.report_store import (delete_report, list_reports, load_report, report_path,
                                      save_report)

WEEKLY = ReportDefinition("Weekly notice", "Results", sections=[
    Section(RACE_DAY, names=False), Section(CURRENT, order=BY_NAME, totals_only=False),
    Section(FINAL, races=20)])


class ReportStoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folder = Path(self._tmp.name) / "RMBC" / "reports"

    def write(self, name: str, text: str) -> Path:
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_round_trip(self):
        path = save_report(WEEKLY, self.folder)                  # makes the folder
        self.assertEqual(path, self.folder / "Weekly_notice.xml")
        self.assertEqual(load_report(path), WEEKLY)
        text = path.read_text(encoding="utf-8")
        self.assertIn('<raceday which="latest" names="no" />', text)
        self.assertIn('<current order="name" totalsonly="no" />', text)
        self.assertIn('<final order="rank" totalsonly="yes" races="20" />', text)

    def test_the_summary_tables(self):
        summaries = ReportDefinition("Figures", sections=[Section(SUMMARY), Section(DAYS),
                                                          Section(LEADERS, top=5)])
        path = save_report(summaries, self.folder)
        text = path.read_text(encoding="utf-8")
        self.assertIn("<summary />", text)
        self.assertIn('<leaders top="5" />', text)
        self.assertEqual(load_report(path), summaries)
        self.assertEqual([s.label for s in summaries.sections],
                         ["Competition Summary", "Race Day Summary", "Leading Sailors (top 5)"])
        plain = self.write("p.xml", '<report name="P"><leaders/></report>')
        self.assertEqual(load_report(plain).sections[0].top, 3)              # to begin with

    def test_ranking(self):
        places = ReportDefinition("Places", sections=[
            Section(RANKING), Section(RANKING, order=BY_NAME, until=datetime.date(2026, 6, 30))])
        path = save_report(places, self.folder)
        text = path.read_text(encoding="utf-8")
        self.assertIn('<ranking order="rank" />', text)
        self.assertIn('<ranking order="name" until="2026-06-30" />', text)
        self.assertEqual(load_report(path), places)
        self.assertEqual([s.label for s in places.sections],
                         ["Ranking", "Ranking (to 30/06/2026), by name"])

    def test_landscape(self):
        wide = ReportDefinition("Full season", sections=[Section(CURRENT)], landscape=True)
        path = save_report(wide, self.folder)
        self.assertIn('page="landscape"', path.read_text(encoding="utf-8"))
        self.assertTrue(load_report(path).landscape)

    def test_defaults_when_left_out(self):
        path = self.write("a.xml", '<report name="Plain"><raceday/><final/></report>')
        definition = load_report(path)
        self.assertEqual((definition.page_title, definition.date, definition.landscape),
                         ("Plain", "today", False))
        self.assertEqual(definition.sections, [Section(RACE_DAY), Section(FINAL)])

    def test_list_by_name_with_problems(self):
        save_report(WEEKLY, self.folder)
        save_report(ReportDefinition("end of season", date=DATE_LATEST_RACE_DAY), self.folder)
        save_report(WEEKLY, self.folder)                         # a .bak is not a report
        self.write("broken.xml", "<report")
        self.write("unnamed.xml", "<report/>")
        self.write("odd.xml", '<report name="Odd"><chart/></report>')
        self.write("notes.txt", "not a report")
        reports, problems = list_reports(self.folder)
        self.assertEqual([d.name for _, d in reports], ["end of season", "Weekly notice"])
        self.assertEqual(len(problems), 3)
        self.assertTrue(any("unknown kind of table <chart>" in p for p in problems))

    def test_no_folder_no_reports(self):
        self.assertEqual(list_reports(self.folder), ([], []))

    def test_bad_values(self):
        for xml in ('<report name="X"><current order="size"/></report>',
                    '<report name="X"><current totalsonly="maybe"/></report>',
                    '<report name="X"><final races="0"/></report>',
                    '<report name="X"><final races="many"/></report>',
                    '<report name="X"><raceday which="first"/></report>',
                    '<report name="X" date="tomorrow"/>',
                    '<report name="X" page="sideways"/>',
                    '<report name="X"><leaders top="0"/></report>',
                    '<report name="X"><leaders top="all"/></report>',
                    '<reports/>'):
            with self.subTest(xml):
                with self.assertRaises(StorageError):
                    load_report(self.write("x.xml", xml))

    def test_delete_keeps_the_file(self):
        path = save_report(WEEKLY, self.folder)
        deleted = delete_report(path)
        self.assertEqual(deleted, self.folder / "backups" / "Weekly_notice.xml.deleted")
        self.assertEqual(list_reports(self.folder), ([], []))

    def test_rename_moves_the_file(self):
        old = save_report(WEEKLY, self.folder)
        renamed = ReportDefinition("Saturday notice", sections=WEEKLY.sections)
        path = save_report(renamed, self.folder, old_path=old)
        self.assertEqual(path.name, "Saturday_notice.xml")
        self.assertFalse(old.exists())
        self.assertEqual([d.name for _, d in list_reports(self.folder)[0]], ["Saturday notice"])

    def test_file_name_from_the_report_name(self):
        self.assertEqual(report_path(self.folder, "End / of season!").name, "End_of_season.xml")


class SectionTests(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(Section(RACE_DAY).label, "Race day results (latest, with tags)")
        self.assertEqual(Section(RACE_DAY, names=False).label, "Race day results (latest)")
        self.assertEqual(Section(CURRENT, totals_only=False).label, "Average Points")
        self.assertEqual(Section(CURRENT).label, "Average Points (Summary)")
        self.assertEqual(Section(FINAL, totals_only=False).label, "Best of N Races")
        self.assertEqual(Section(FINAL, order=BY_NAME, races=20).label,
                         "Best of 20 Races (Summary), by name")

    def test_a_report_needs_a_name(self):
        with self.assertRaises(ValueError):
            ReportDefinition("  ")
