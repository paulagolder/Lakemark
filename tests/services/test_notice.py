import datetime
import unittest
from pathlib import Path

from app.model.boat_class import BoatClass
from app.model.competition import Competition
from app.model.member_list import MemberList
from app.model.race import Race
from app.model.race_day import RaceDay
from app.model.report_definition import (BY_NAME, BY_PLACES, BY_SAIL, CURRENT,
                                         DATE_LATEST_RACE_DAY, DAYS, FINAL, LEADERS, RANKING,
                                         RACE_DAY, SUMMARY, ReportDefinition, Section)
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

    def test_landscape_from_the_definition(self):
        self.assertFalse(notice(Section(CURRENT)).landscape)
        self.assertTrue(notice(Section(CURRENT), landscape=True).landscape)

    def test_dated_by_the_latest_race_day(self):
        self.assertEqual(notice(Section(CURRENT), date=DATE_LATEST_RACE_DAY).date,
                         "21 November 2026")

    def test_race_day_with_names(self):
        section = notice(Section(RACE_DAY)).sections[0]
        self.assertEqual(section.title, "Day 2 (21/11/2026)")              # the latest
        self.assertEqual(section.cells.headings, ["Place", "A"])           # B: not sailed
        self.assertEqual(section.cells.rows, [["1", "12 AS"],
                                              ["2", "99"]])              # 99: no such sailor

    def test_race_day_without_names(self):
        section = notice(Section(RACE_DAY, names=False)).sections[0]
        self.assertEqual(section.cells.rows, [["1", "12"], ["2", "99"]])

    def test_no_race_days(self):
        comp = Competition("DF65 2026", 2026, ["df65"])
        section = notice(Section(RACE_DAY), comp=comp).sections[0]
        self.assertIsNone(section.cells)
        self.assertEqual(section.empty, "No race days yet.")

    def test_ranking(self):
        section = notice(Section(RANKING)).sections[0]
        self.assertEqual(section.title, "Ranking")
        self.assertEqual(section.cells.headings, ["Sail numbers", "Name", "1", "2"])  # up to the last place
        self.assertEqual(section.cells.groups, ["", "", "Finishing place", "Finishing place"])
        self.assertEqual(section.cells.rows, [["12", "Ann Smith", "2", "1"],      # Average Points order
                                              ["07", "Bob Jones", "1", "1"],
                                              ["99", "", "", "1"]])              # none: blank
        by_places = notice(Section(RANKING, order=BY_PLACES)).sections[0]   # most 1sts, then 2nds
        self.assertEqual([row[0] for row in by_places.cells.rows], ["12", "07", "99"])
        with self.assertRaises(ValueError):
            Section(CURRENT, order=BY_PLACES)                       # the Ranking's own
        by_name = notice(Section(RANKING, order=BY_NAME)).sections[0]
        self.assertEqual([row[1] for row in by_name.cells.rows], ["Ann Smith", "Bob Jones", ""])
        # up to a date: Day 1 (7 November) only
        first = notice(Section(RANKING, until=datetime.date(2026, 11, 14))).sections[0]
        self.assertEqual(first.cells.rows, [["07", "Bob Jones", "1", "1"],       # equal: by sail
                                            ["12", "Ann Smith", "1", "1"]])
        self.assertEqual(first.note, "Up to and including 14 November 2026.")
        self.assertEqual(section.note, "Up to and including 21 November 2026.")   # the latest
        empty = notice(Section(RANKING), comp=Competition("X", 2026, ["df65"])).sections[0]
        self.assertEqual((empty.cells.rows, empty.empty), ([], "No results yet."))

    def test_latest_is_the_last_when_none_is_dated(self):
        comp = Competition("X", 2026, ["df65"], race_days=[RaceDay("First"), RaceDay("Second")])
        self.assertEqual(latest_race_day(comp).name, "Second")

    def test_latest_of_two_sessions_on_one_day_is_the_later(self):
        day = datetime.date(2026, 6, 1)
        comp = Competition("X", 2026, ["df65"], race_days=[
            RaceDay("Morning", date=day), RaceDay("Afternoon", date=day),
            RaceDay("Earlier", date=datetime.date(2026, 5, 1))])
        self.assertEqual(latest_race_day(comp).name, "Afternoon")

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
        self.assertEqual(section.title, "Best of 3 Races (Summary)")
        self.assertEqual([row[1] for row in section.cells.rows], ["12"])  # only 12 sailed 3

    def test_competition_summary(self):
        section = notice(Section(SUMMARY), comp=competition(race_count=2)).sections[0]
        self.assertEqual(section.title, "Competition Summary")
        self.assertEqual(section.cells.headings, ["", ""])                # no heading row
        self.assertEqual(section.cells.rows, [
            ["Race days", "2"], ["Races sailed", "3 (of 4 in the tables)"],
            ["Finishes", "6"], ["Competitors", "3 different sailors"],
            ["    DF65", "2"], ["    not a club sailor", "1"],
            ["Qualified", "2 with 2 races or more (in Best of 2 Races)"]])

    def test_race_day_summary(self):
        section = notice(Section(DAYS)).sections[0]
        self.assertEqual(section.cells.headings, ["Race day", "Races", "Sailors", "Finishes"])
        self.assertEqual(section.cells.rows, [["Day 1 (07/11/2026)", "2", "2", "4"],
                                              ["Day 2 (21/11/2026)", "1", "2", "2"]])

    def test_leading_sailors(self):
        section = notice(Section(LEADERS)).sections[0]
        self.assertEqual(section.note, "The top 3 on Average Points (average points per race).")
        self.assertEqual([row[:4] for row in section.cells.rows],
                         [["1", "12", "DF65", "Ann Smith"], ["2", "07", "DF65", "Bob Jones"],
                          ["3", "99", "", ""]])

    def test_leading_sailors_top_one(self):
        section = notice(Section(LEADERS, top=1)).sections[0]
        self.assertEqual([row[1] for row in section.cells.rows], ["12"])

    def test_leading_sailors_tied_for_the_last_place(self):
        comp = Competition("X", 2026, ["df65"], race_days=[
            RaceDay("Day 1", [Race("A", ["12", "7"]), Race("B", ["7", "12"])])])
        section = notice(Section(LEADERS, top=1), comp=comp).sections[0]
        self.assertEqual([row[0] for row in section.cells.rows], ["1", "1"])   # both 1.50

    def test_sections_in_order(self):
        n = notice(Section(RACE_DAY), Section(CURRENT), Section(FINAL, races=2))
        self.assertEqual([s.title for s in n.sections],
                         ["Day 2 (21/11/2026)", "Average Points (Summary)",
                          "Best of 2 Races (Summary)"])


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
        self.assertIn("    1  12 AS", lines)
        self.assertIn("Best of 3 Races (Summary)", lines)

    def test_no_tables(self):
        self.assertIn("No tables chosen.", notice_text(notice()))
