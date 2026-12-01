import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app.services import notice_pdf
from app.model.report_definition import CURRENT, FINAL, RACE_DAY, Section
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
        data = make_pdf(notice(totals_only=False))
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertEqual(data.count(b"/Type /Page\n") + data.count(b"/Type /Page>"), 1)
        self.assertIn(b"/MediaBox [0 0 595.28 841.89]", data)            # A4 in points

    def test_logo(self):
        logo = Path(__file__).parents[2] / "app" / "resources" / "lakemark.png"
        with_logo = make_pdf(notice(logo=logo))
        self.assertIn(b"/Subtype /Image", with_logo)

    def test_a_logo_that_cannot_be_read_is_left_out(self):
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / "logo.png"
            bad.write_text("not an image")
            self.assertTrue(make_pdf(notice(logo=bad)).startswith(b"%PDF"))

    def test_letters_outside_latin_1(self):
        n = notice()
        n.report_title = "Results – summer"                # an en dash
        self.assertTrue(make_pdf(n).startswith(b"%PDF"))

    def test_write(self):
        with tempfile.TemporaryDirectory() as folder:
            path = notice_pdf.write_notice_pdf(notice(), Path(folder) / "report.pdf")
            self.assertTrue(path.read_bytes().startswith(b"%PDF"))


class NoFpdfTests(unittest.TestCase):
    def test_without_fpdf2(self):
        with mock.patch.dict(sys.modules, {"fpdf": None}):
            with self.assertRaises(PdfUnavailable):
                make_pdf(notice())
