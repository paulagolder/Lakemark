"""notice_pdf.py - a report (notice.Notice) as an A4 PDF (portrait or landscape), for the
club's notice board.

    pdf = notice_pdf(notice)                # the PDF (pdf.data), its pages and what was moved
    write_pdf(pdf, path)                    # or both at once: write_notice_pdf(notice, path)

The page has the club's logo and title, the competition's title and year, the report's title
and date, then each section's table with its heading and note, the table's headings on a dark
band as on the web pages. A table's type is smaller when it has many columns (the race days), so
that it fits across the page. A section that will not fit in what is left of a page starts a
new one, so its table is not split (but the first, which stays under the heading, and one
longer than a whole page: those carry on over the next page, their headings repeated); a report
of more than one page has each page numbered at the foot.

Needs fpdf2 (pip install fpdf2); without it these raise PdfUnavailable.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..storage.errors import StorageError
from .notice import Notice, NoticeSection, TableCells, competition_heading

MARGIN = 15                     # mm, at the sides and foot
TOP_MARGIN = 8                  # mm: the heading high on the page (printers leave about 5 mm)
LOGO_HEIGHT = 20                # mm
BAND = (0x4d, 0x59, 0x62)       # the headings' band, as on the web pages
GREY = (0x55, 0x55, 0x55)
RULE = (0xbb, 0xbb, 0xbb)
FONT = "Helvetica"
SIZES = [10, 9, 8, 7.5, 7, 6.5, 6, 5.5, 5]     # a table's type, largest first


class PdfUnavailable(StorageError):
    """fpdf2 is not installed, so no PDF can be made."""


@dataclass
class NoticePdf:
    data: bytes                 # the PDF itself
    pages: int
    moved: list[str]            # the sections started on a new page, so as not to be split


def write_notice_pdf(notice: Notice, path) -> NoticePdf:
    pdf = notice_pdf(notice)
    write_pdf(pdf, path)
    return pdf


def write_pdf(pdf: NoticePdf, path) -> Path:
    path = Path(path)
    try:
        path.write_bytes(pdf.data)
    except OSError as exc:
        raise StorageError(f"Could not write {path.name}: {exc.strerror or exc}") from exc
    return path


def notice_pdf(notice: Notice) -> NoticePdf:
    try:
        from fpdf import FPDF
        from fpdf.fonts import FontFace
    except ImportError as exc:
        raise PdfUnavailable("Making a PDF needs fpdf2, which is not installed "
                             "(pip install fpdf2).") from exc

    pdf, moved = _document(notice, FPDF, FontFace, footer=False)
    if pdf.pages_count > 1:                 # made again, with each page numbered
        pdf, moved = _document(notice, FPDF, FontFace, footer=True)
    return NoticePdf(bytes(pdf.output()), pdf.pages_count, moved)


def _document(notice: Notice, FPDF, FontFace, footer: bool):
    """The notice as a PDF document, and the titles of the sections moved to a new page."""
    heading = competition_heading(notice)

    class Document(FPDF):
        def footer(self):
            if footer:
                self.set_y(-MARGIN + 3)
                self.set_font(FONT, "", 8)
                self.set_text_color(*GREY)
                self.cell(0, 5, _text(f"{heading} - {notice.report_title}"))
                self.cell(0, 5, f"page {self.page_no()} of {{nb}}", align="R")
                self.set_text_color(0)

    pdf = Document(orientation="landscape" if notice.landscape else "portrait", unit="mm",
                   format="A4")
    pdf.set_margins(MARGIN, TOP_MARGIN, MARGIN)
    pdf.set_auto_page_break(True, margin=MARGIN)
    pdf.set_title(_text(f"{heading} - {notice.report_title}"))
    pdf.set_creator("LakeMark")
    pdf.add_page()

    # The club: its logo, with its title beside it.
    top = pdf.get_y()
    left, height = MARGIN, 10
    if notice.logo is not None:
        try:
            info = pdf.image(str(notice.logo), x=MARGIN, y=top, h=LOGO_HEIGHT)
        except (OSError, ValueError):       # a logo that cannot be read: go without it
            info = None
        if info is not None:
            left, height = MARGIN + info.rendered_width + 5, LOGO_HEIGHT
    pdf.set_xy(left, top + (height - 10) / 2)
    pdf.set_font(FONT, "B", 20)
    pdf.cell(0, 10, _text(notice.club_title))
    pdf.set_y(top + height + 3)

    pdf.set_font(FONT, "B", 16)
    pdf.cell(0, 8, _text(heading), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(FONT, "", 12)
    pdf.set_text_color(*GREY)
    title = " - ".join(t for t in (notice.report_title, notice.date) if t)
    pdf.cell(0, 7, _text(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)
    pdf.set_draw_color(*RULE)
    pdf.line(MARGIN, pdf.get_y() + 2, pdf.w - MARGIN, pdf.get_y() + 2)
    pdf.ln(6)

    moved = []
    for number, section in enumerate(notice.sections):
        if number:                          # the first stays under the heading: the rest
            with pdf.offset_rendering() as trial:   # start a new page if they will not fit
                _section(trial, section, FontFace)
            if trial.page_break_triggered:
                pdf.add_page()
                moved.append(section.title)
        _section(pdf, section, FontFace)
    return pdf, moved


def _section(pdf, section: NoticeSection, FontFace) -> None:
    """The section's title, note and table (or what it says in place of an empty table)."""
    pdf.set_font(FONT, "B", 13)
    pdf.cell(0, 8, _text(section.title), new_x="LMARGIN", new_y="NEXT")
    if section.note:
        pdf.set_font(FONT, "", 9)
        pdf.set_text_color(*GREY)
        pdf.multi_cell(0, 4.5, _text(section.note), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0)
    pdf.ln(2)
    if section.cells is not None and section.cells.rows:
        _table(pdf, section.cells, FontFace)
    else:
        pdf.set_font(FONT, "I", 10)
        pdf.cell(0, 6, _text(section.empty), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)


def _table(pdf, cells: TableCells, FontFace) -> None:
    grouped = any(cells.groups)
    spans = _group_spans(cells.groups)
    usable = pdf.w - 2 * MARGIN
    for size in SIZES:                      # the largest type that fits across the page
        pad = 1.5 if size >= 8 else 0.8     # mm, each side of a cell's text
        widths = _column_widths(pdf, cells, spans, size, pad)
        if sum(widths) <= usable:
            break
    titled = any(cells.headings)            # a table of figures has no heading row
    pdf.set_draw_color(*RULE)
    headings = FontFace(emphasis="BOLD", color=255, fill_color=BAND)
    aligns = ["RIGHT" if numeric else "LEFT" for numeric in cells.numeric]
    pdf.set_font(FONT, "", size)
    with pdf.table(width=min(sum(widths), usable), col_widths=widths, align="LEFT",
                   line_height=size * 0.5, headings_style=headings,
                   num_heading_rows=2 if grouped else 1 if titled else 0,
                   first_row_as_headings=grouped or titled, text_align=aligns,
                   padding=(0.8, pad)) as table:
        if grouped:
            top, below = table.row(), table.row()
            for start, span, group in spans:
                if group:
                    top.cell(_text(group), colspan=span, align="CENTER")
                    for heading in cells.headings[start:start + span]:
                        below.cell(_text(heading))
                else:                       # a column of its own: its heading over both rows
                    top.cell(_text(cells.headings[start]), rowspan=2)
        elif titled:
            row = table.row()
            for heading in cells.headings:
                row.cell(_text(heading))
        for values in cells.rows:
            row = table.row()
            for value in values:
                row.cell(_text(value))


def _column_widths(pdf, cells: TableCells, spans, size: float, pad: float) -> list[float]:
    """Each column's width (mm) at this size of type: its widest value or heading (bold)."""
    pdf.set_font(FONT, "B", size)
    widths = [pdf.get_string_width(_text(h)) for h in cells.headings]
    for start, span, group in spans:        # a group heading wider than its one column widens it
        if group and span == 1:
            widths[start] = max(widths[start], pdf.get_string_width(_text(group)))
    pdf.set_font(FONT, "", size)
    return [max(w, *(pdf.get_string_width(_text(row[i])) for row in cells.rows)) + 2 * pad + 1
            for i, w in enumerate(widths)]


def _group_spans(groups: list[str]) -> list[tuple[int, int, str]]:
    """(first column, how many, group) for each run of columns under one group; a column with
    no group is a run of its own."""
    spans: list[tuple[int, int, str]] = []
    for i, group in enumerate(groups):
        if group and spans and spans[-1][2] == group:
            first, span, _ = spans[-1]
            spans[-1] = (first, span + 1, group)
        else:
            spans.append((i, 1, group))
    return spans


def _text(value: str) -> str:
    """The core PDF fonts have only Latin-1 letters: others are shown as '?'."""
    return value.encode("latin-1", "replace").decode("latin-1")
