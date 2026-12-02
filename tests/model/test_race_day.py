import datetime
import unittest

from app.model.limits import MAX_PLACES, MAX_RACES
from app.model.race import Race
from app.model.race_day import (
    RaceDay,
    dated_name,
    default_races,
    format_date,
    is_dated_name,
    redated_name,
    parse_date,
)


NOW = datetime.datetime(2026, 11, 24, 9, 30, 45)


class VersionTests(unittest.TestCase):
    def day(self, version: int, rows=(("12", "7"),)) -> RaceDay:
        day = RaceDay.from_table("Day", ["A", "B"], [list(r) for r in rows])
        day.version, day.saved = version, datetime.datetime(2026, 11, 20, 18, 2)
        return day

    def test_versions_are_not_part_of_equality(self):
        self.assertEqual(self.day(1), self.day(5))

    def test_a_new_race_day_is_version_1(self):
        day = RaceDay("Day").stamped(None, NOW)
        self.assertEqual((day.version, day.saved), (1, datetime.datetime(2026, 11, 24, 9, 30)))

    def test_a_change_is_the_next_version(self):
        day = self.day(0, rows=[["7", "12"]]).stamped(self.day(3), NOW)
        self.assertEqual((day.version, day.saved), (4, datetime.datetime(2026, 11, 24, 9, 30)))

    def test_no_change_keeps_the_version(self):
        earlier = self.day(3)
        day = self.day(0).stamped(earlier, NOW)
        self.assertEqual((day.version, day.saved), (3, earlier.saved))

    def test_saved_before_versions_becomes_version_1(self):
        self.assertEqual(self.day(0).stamped(self.day(0), NOW).version, 1)

    def test_version_text(self):
        self.assertEqual(self.day(4).version_text, "version 4, saved 20/11/2026 18:02")
        self.assertIn("before versions", self.day(0).version_text)


class RaceDayTests(unittest.TestCase):
    def test_needs_a_name(self):
        for bad in ("", "   ", None):
            with self.assertRaises(ValueError):
                RaceDay(bad)

    def test_name_is_stripped(self):
        self.assertEqual(RaceDay("  Day 1 ").name, "Day 1")

    def test_default_races(self):
        self.assertEqual(RaceDay("d").columns, ["Race A", "Race B", "Race C", "Race D"])
        self.assertEqual(default_races(2), [Race("Race A"), Race("Race B")])

    def test_table_view_of_the_races(self):
        day = RaceDay("d", [Race("A", ["12", "7"]), Race("B", ["7"])])
        self.assertEqual(day.columns, ["A", "B"])
        self.assertEqual(day.rows, [["12", "7"], ["7", ""]])
        self.assertEqual(day.races[1].finishers, ["7", ""])          # races are made equal length

    def test_from_table(self):
        day = RaceDay.from_table("d", ["A", "B"], [["12", "7"], ["7", "12"]])
        self.assertEqual(day.races, [Race("A", ["12", "7"]), Race("B", ["7", "12"])])

    def test_pads_short_rows_and_stringifies(self):
        day = RaceDay.from_table("d", ["A", "B", "C"], [["x"], [1, 2]])
        self.assertEqual(day.rows, [["x", "", ""], ["1", "2", ""]])

    def test_drops_trailing_empty_rows_but_keeps_inner_ones(self):
        day = RaceDay.from_table("d", ["A", "B"],
                                 [["a", ""], ["", ""], ["b", ""], ["", " "], ["", ""]])
        self.assertEqual(day.rows, [["a", ""], ["", ""], ["b", ""]])

    def test_too_many_races(self):
        with self.assertRaises(ValueError):
            RaceDay.from_table("d", [f"c{i}" for i in range(MAX_RACES + 1)], [])
        with self.assertRaises(ValueError):
            RaceDay("d", default_races(MAX_RACES + 1))

    def test_no_races(self):
        with self.assertRaises(ValueError):
            RaceDay.from_table("d", [], [])
        with self.assertRaises(ValueError):
            RaceDay("d", [])

    def test_too_many_rows(self):
        with self.assertRaises(ValueError):
            RaceDay.from_table("d", ["A"], [[str(i)] for i in range(MAX_PLACES + 1)])
        self.assertEqual(len(RaceDay("d", [Race("A", ["1"] + [""] * MAX_PLACES)]).rows), 1)

    def test_extra_text_beyond_columns_is_an_error_but_extra_blanks_are_not(self):
        with self.assertRaises(ValueError):
            RaceDay.from_table("d", ["A", "B"], [["1", "2", "3"]])
        self.assertEqual(RaceDay.from_table("d", ["A", "B"], [["1", "2", " "]]).rows, [["1", "2"]])

    def test_failed_set_table_leaves_old_races_unchanged(self):
        day = RaceDay.from_table("d", ["A", "B"], [["1", "2"]])
        with self.assertRaises(ValueError):
            day.set_table(["A", "B"], [["1", "2", "oops"]])
        self.assertEqual((day.columns, day.rows), (["A", "B"], [["1", "2"]]))

    def test_default_races_are_not_shared_between_days(self):
        a, b = RaceDay("a"), RaceDay("b")
        a.races.append(Race("extra"))
        self.assertNotIn("extra", b.columns)

    def test_given_races_are_copied(self):
        race = Race("A", ["1"])
        day = RaceDay("d", [race])
        race.finishers.append("2")
        self.assertEqual(day.rows, [["1"]])



class DateTests(unittest.TestCase):
    def test_parse_date(self):
        oct10 = datetime.date(2026, 10, 10)
        for text in ("10/10/2026", " 10-10-2026 ", "10.10.2026", "2026-10-10", "10/10/26"):
            self.assertEqual(parse_date(text), oct10, text)
        self.assertEqual(parse_date("3/7/2026"), datetime.date(2026, 7, 3))   # day first
        self.assertIsNone(parse_date(" "))
        for bad in ("31/02/2026", "next Sunday", "2026/13/01"):
            with self.assertRaises(ValueError):
                parse_date(bad)

    def test_format_and_label(self):
        day = RaceDay("Race day 1", date=datetime.date(2026, 7, 3))
        self.assertEqual(format_date(day.date), "03/07/2026")
        self.assertEqual(day.label, "Race day 1 (03/07/2026)")
        self.assertEqual(RaceDay("Spring open").label, "Spring open")
        self.assertEqual(format_date(None), "")
        with self.assertRaises(ValueError):
            RaceDay("d", date="2026-07-03")

    def test_name_from_the_date(self):
        date = datetime.date(1978, 12, 30)
        self.assertEqual(dated_name(date), "Race Day 30-12-1978")
        day = RaceDay(" ", date=date)
        self.assertEqual(day.name, "Race Day 30-12-1978")
        self.assertEqual(day.label, "Race Day 30-12-1978")               # the date is not repeated
        self.assertEqual(RaceDay("Race Day 30-12-1978 (2)", date=date).label, "Race Day 30-12-1978 (2)")
        with self.assertRaises(ValueError):
            RaceDay(" ")                                                 # no name and no date

    def test_is_dated_name(self):
        for name in ("Race Day 30-12-1978", " Race Day 01-02-2026 (3) ",
                     "Race Day 01-02-2026 session 2"):
            self.assertTrue(is_dated_name(name), name)
        self.assertEqual(redated_name("Race Day 01-02-2026 session 2", datetime.date(2026, 2, 3)),
                         "Race Day 03-02-2026 session 2")
        self.assertEqual(redated_name("", datetime.date(2026, 2, 3)), "Race Day 03-02-2026")
        for name in ("Race day 3", "Race Day 30-12-1978 open", "Spring open", ""):
            self.assertFalse(is_dated_name(name), name)


if __name__ == "__main__":
    unittest.main()
