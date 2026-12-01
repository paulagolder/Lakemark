import unittest
from pathlib import Path

from app.model.boat_class import BoatClass
from app.model.competition import Competition
from app.model.member_list import MemberList
from app.model.race import Race
from app.model.race_day import RaceDay
from app.model.sail_entry import SailResolver
from app.model.sailor import Sailor
from app.services.notice import Notice, competition_heading, notice_text, table_cells, table_title
from app.services.scoring import competition_results, current_results, final_results

ANN = Sailor("   12", "DF65", "Ann", "Smith")
BOB = Sailor("   07", "DF65", "Bob", "Jones")
RESOLVER = SailResolver(MemberList([ANN, BOB]), [BoatClass("df65", "DF65")])


def results(race_count=None):
    day1 = RaceDay("Day 1", [Race("A", ["12", "7"]), Race("B", ["7", "12"])])
    day2 = RaceDay("Day 2", [Race("A", ["12"])])
    comp = Competition("DF65 2026", 2026, ["df65"], race_count, "", [day1, day2])
    return competition_results(comp, RESOLVER)


def notice(tables, **details) -> Notice:
    return Notice("Chasewater Model Boat Club", details.pop("title", "DF65 2026"), 2026,
                  "Results", "1 December 2026", tables, **details)


class NoticeTests(unittest.TestCase):
    def test_totals_only_cells(self):
        cells = table_cells(current_results(results()))
        self.assertEqual(cells.headings, ["Place", "Sail numbers", "Name", "Races", "Points", "Average"])
        self.assertEqual(cells.rows, [["1", "12", "Ann Smith", "3", "4", "1.33"],
                                      ["2", "07", "Bob Jones", "2", "3", "1.50"]])

    def test_race_days_have_a_column_each(self):
        cells = table_cells(current_results(results()), totals_only=False)
        self.assertEqual(cells.headings[3:5], ["Day 1", "Day 2"])      # no dates: the names
        self.assertEqual(cells.groups[3:5], ["Race", "Race"])
        self.assertEqual([row[3:5] for row in cells.rows], [["3", "1"], ["3", ""]])

    def test_final_table_title_says_how_many_races(self):
        self.assertEqual(table_title(final_results(results(2))), "Final results (best 2 races)")
        self.assertEqual(table_title(current_results(results(2))), "Current results")

    def test_year_not_repeated(self):
        self.assertEqual(competition_heading(notice([])), "DF65 2026")
        self.assertEqual(competition_heading(notice([], title="event")), "event 2026")

    def test_text(self):
        text = notice_text(notice([current_results(results()), final_results(results(3))],
                                  logo=Path("logo.png")))
        lines = text.splitlines()
        self.assertEqual(lines[:3], ["[logo]  Chasewater Model Boat Club", "DF65 2026",
                                     "Results - 1 December 2026"])
        self.assertIn("Place  Sail numbers  Name       Races  Points  Average", lines)
        self.assertIn("    1  12            Ann Smith      3       4     1.33", lines)
        self.assertIn("Final results (best 3 races)", lines)
        self.assertIn("    1  12            Ann Smith          3       4       3       4", lines)

    def test_no_tables(self):
        self.assertIn("No tables chosen.", notice_text(notice([])))
