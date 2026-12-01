import dataclasses
import importlib.util
import re
import sys
import tempfile
import unittest
from pathlib import Path
import zlib
from unittest import mock

from app.services import notice_pdf
from app.model.report_definition import CURRENT, DAYS, FINAL, LEADERS, RACE_DAY, SUMMARY, Section
from app.services.notice import NoticeSection, TableCells
from app.services.notice_pdf import PdfUnavailable, _group_spans, notice_pdf as make_pdf
from tests.services.test_notice import notice as make_notice

HAVE_FPDF = importlib.util.find_spec("fpdf") is not None


def notice(totals_only: bool = True, logo: Path | None = None):
    n = make_notice(Section(RACE_DAY), Section(CURRENT, totals_only=totals_only),
                    Section(FINAL, races=2, totals_only=totals_only))
    n.logo = logo
    return n


class GroupSpanTests(unittest.TestCase):
    def test_runs_of_one_group(self):
        self.assertEqual(_group_spans(["", "", "Race", "Race", "All races", "All races", "Best 2"]),
                         [(0, 1, ""), (1, 1, ""), (2, 2, "Race"), (4, 2, "All races"),
                          (6, 1, "Best 2")])


@unittest.skipUnless(HAVE_FPDF, "fpdf2 is not installed")
class NoticePdfTests(unittest.TestCase):
    def test_one_a4_page(self):
        pdf = make_pdf(notice(totals_only=False))
        self.assertTrue(pdf.data.startswith(b"%PDF"))
        self.assertEqual((pdf.pages, pdf.moved), (1, []))

    def test_the_summary_tables(self):
        pdf = make_pdf(make_notice(Section(SUMMARY), Section(DAYS), Section(LEADERS)))
        text = zlib_text(pdf.data)
        for title in ("Competition Summary", "Race Day Summary", "Leading Sailors"):
            self.assertIn(f"({title}) Tj", text)
        self.assertIn("(Race days) Tj", text)                  # a table of figures, no headings
        self.assertIn(b"/MediaBox [0 0 595.28 841.89]", pdf.data)        # A4 in points

    def test_a_table_that_does_not_fit_starts_a_new_page(self):
        n = notice()
        rows = [[str(i), str(i), f"Sailor {i}", "3", "4", "1.33"] for i in range(1, 31)]
        big = NoticeSection("Big table", cells=TableCells(
            [""] * 6, ["Place", "Sail numbers", "Name", "Races", "Points", "Average"],
            [True, False, False, True, True, True], rows))
        n.sections = [big, dataclasses.replace(big, title="Second table")]
        pdf = make_pdf(n)
        self.assertEqual((pdf.pages, pdf.moved), (2, ["Second table"]))
        page_text = zlib_text(pdf.data)
        self.assertIn("(page 2 of ) Tj (2) Tj", page_text)               # numbered at the foot

    def test_landscape(self):
        n = notice()
        n.landscape = True
        self.assertIn(b"/MediaBox [0 0 841.89 595.28]", make_pdf(n).data)  # A4 sideways

    def test_a_single_page_has_no_page_number(self):
        self.assertNotIn("page 1 of", zlib_text(make_pdf(notice()).data))

    def test_logo(self):
        logo = Path(__file__).parents[2] / "app" / "resources" / "lakemark.png"
        self.assertIn(b"/Subtype /Image", make_pdf(notice(logo=logo)).data)

    def test_a_logo_that_cannot_be_read_is_left_out(self):
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / "logo.png"
            bad.write_text("not an image")
            self.assertTrue(make_pdf(notice(logo=bad)).data.startswith(b"%PDF"))

    def test_letters_outside_latin_1(self):
        n = notice()
        n.report_title = "Results – summer"                # an en dash
        self.assertTrue(make_pdf(n).data.startswith(b"%PDF"))

    def test_write(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "report.pdf"
            pdf = notice_pdf.write_notice_pdf(notice(), path)
            self.assertEqual(path.read_bytes(), pdf.data)


def zlib_text(data: bytes) -> str:
    """The text drawn on the pages: each compressed stream unpacked, as Latin-1."""
    found = []
    for stream in re.findall(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        try:
            found.append(zlib.decompress(stream).decode("latin-1"))
        except zlib.error:
            pass
    return "".join(found)


class NoFpdfTests(unittest.TestCase):
    def test_without_fpdf2(self):
        with mock.patch.dict(sys.modules, {"fpdf": None}):
            with self.assertRaises(PdfUnavailable):
                make_pdf(notice())
