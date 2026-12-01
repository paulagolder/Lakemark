import datetime
import unittest
from pathlib import Path

from app.model.boat_class import BoatClass
from app.model.competition import Competition
from app.model.member_list import MemberList
from app.model.race import Race
from app.model.race_day import RaceDay
from app.model.report_definition import (BY_NAME, BY_SAIL, CURRENT, DATE_LATEST_RACE_DAY, FINAL,
                                         RACE_DAY, ReportDefinition, Section)
from app.model.sail_entry import SailResolver
from app.model.sailor import Sailor
from app.services.notice import (Notice, build_notice, competition_heading, latest_race_day,
                                 notice_text, table_cells)
from app.services.scoring import competition_results, current_results

ANN = Sailor("   12", "DF65", "Ann", "Smith")
BOB = Sailor("   07", "DF65", "Bob", "Jones")
RESOLVER = SailResolver(MemberList([ANN, BOB]), [BoatClass("df65", "DF65")])
TODAY = datetime.date(2026, 12, 1)


def competition(race_count=None) -> Competition:
    day1 = RaceDay("Day 1", [Race("A", ["12", "7"]), Race("B", ["7", "12"])],
                   date=datetime.date(2026, 11, 7))
    day2 = RaceDay("Day 2", [Race("A", ["12", "99"]), Race("B")], date=datetime.date(2026, 11, 21))
    return Competition("DF65 2026", 2026, ["df65"], race_count, "", [day1, day2])


def results(race_count=None):
    return competition_results(competition(race_count), RESOLVER)


def notice(*sections: Section, comp: Competition | None = None, **details) -> Notice:
    comp = comp or competition()
    definition = ReportDefinition("Weekly notice", "Results", sections=list(sections), **details)
    return build_notice(definition, comp,
                        lambda count: competition_results(comp, RESOLVER, count),
                        club_title="Chasewater Model Boat Club", resolver=RESOLVER, today=TODAY)


class BuildNoticeTests(unittest.TestCase):
    def test_heading(self):
        n = notice(Section(CURRENT))
        self.assertEqual((n.club_title, competition_heading(n), n.report_title, n.date),
                         ("Chasewater Model Boat Club", "DF65 2026", "Results", "1 December 2026"))

    def test_dated_by_the_latest_race_day(self):
        self.assertEqual(notice(Section(CURRENT), date=DATE_LATEST_RACE_DAY).date,
                         "21 November 2026")

    def test_race_day_with_names(self):
        section = notice(Section(RACE_DAY)).sections[0]
        self.assertEqual(section.title, "Day 2 (21/11/2026)")              # the latest
        self.assertEqual(section.cells.headings, ["Place", "A"])           # B: not sailed
        self.assertEqual(section.cells.rows, [["1", "12 Ann Smith"],
                                              ["2", "99"]])              # 99: no such sailor

    def test_race_day_without_names(self):
        section = notice(Section(RACE_DAY, names=False)).sections[0]
        self.assertEqual(section.cells.rows, [["1", "12"], ["2", "99"]])

    def test_no_race_days(self):
        comp = Competition("DF65 2026", 2026, ["df65"])
        section = notice(Section(RACE_DAY), comp=comp).sections[0]
        self.assertIsNone(section.cells)
        self.assertEqual(section.empty, "No race days yet.")

    def test_latest_is_the_last_when_none_is_dated(self):
        comp = Competition("X", 2026, ["df65"], race_days=[RaceDay("First"), RaceDay("Second")])
        self.assertEqual(latest_race_day(comp).name, "Second")

    def test_results_in_name_order_keep_their_places(self):
        abe = Sailor("   07", "DF65", "Abe", "Jones")
        resolver = SailResolver(MemberList([ANN, abe]), [BoatClass("df65", "DF65")])
        comp = competition()
        definition = ReportDefinition("R", sections=[Section(CURRENT, order=BY_NAME)])
        section = build_notice(definition, comp,
                               lambda count: competition_results(comp, resolver, count),
                               club_title="C").sections[0]
        self.assertEqual([row[:3] for row in section.cells.rows],
                         [["2", "07", "Abe Jones"], ["1", "12", "Ann Smith"],
                          ["3", "99", ""]])                           # no name: last
        self.assertTrue(section.note.endswith("In name order."))

    def test_results_in_sail_order(self):
        section = notice(Section(CURRENT, order=BY_SAIL)).sections[0]
        self.assertEqual([row[1] for row in section.cells.rows], ["07", "12", "99"])

    def test_final_on_another_race_count(self):
        section = notice(Section(FINAL, races=3)).sections[0]
        self.assertEqual(section.title, "Final results (best 3 races)")
        self.assertEqual([row[1] for row in section.cells.rows], ["12"])  # only 12 sailed 3

    def test_sections_in_order(self):
        n = notice(Section(RACE_DAY), Section(CURRENT), Section(FINAL, races=2))
        self.assertEqual([s.title for s in n.sections],
                         ["Day 2 (21/11/2026)", "Current results", "Final results (best 2 races)"])


class TableCellsTests(unittest.TestCase):
    def test_totals_only(self):
        cells = table_cells(current_results(results()))
        self.assertEqual(cells.headings, ["Place", "Sail numbers", "Name", "Races", "Points", "Average"])
        self.assertEqual(cells.rows[0], ["1", "12", "Ann Smith", "3", "4", "1.33"])

    def test_race_days_have_a_column_each(self):
        cells = table_cells(current_results(results()), totals_only=False)
        self.assertEqual(cells.headings[3:5], ["07-11", "21-11"])
        self.assertEqual(cells.groups[3:5], ["Race", "Race"])


class NoticeTextTests(unittest.TestCase):
    def test_text(self):
        n = notice(Section(RACE_DAY), Section(FINAL, races=3))
        n.logo = Path("logo.png")
        lines = notice_text(n).splitlines()
        self.assertEqual(lines[:3], ["[logo]  Chasewater Model Boat Club", "DF65 2026",
                                     "Results - 1 December 2026"])
        self.assertIn("Place  A", lines)
        self.assertIn("    1  12 Ann Smith", lines)
        self.assertIn("Final results (best 3 races)", lines)

    def test_no_tables(self):
        self.assertIn("No tables chosen.", notice_text(notice()))
