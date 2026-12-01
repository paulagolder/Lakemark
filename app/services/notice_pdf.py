"""notice_pdf.py - a report (notice.Notice) as an A4 PDF, for the club's notice board.

    write_notice_pdf(notice, path)
    data = notice_pdf(notice)               # the PDF itself, as bytes

The page has the club's logo and title, the competition's title and year, the report's title
and date, then each section's table with its heading and note, its headings on a dark band as on the web
pages. The tables' type is as large as lets everything fit on the one page: smaller with many
columns (the race days) or many rows. At the smallest (5 points) a notice too long for the page
carries on over the next, the table's headings repeated.

Needs fpdf2 (pip install fpdf2); without it these raise PdfUnavailable.
"""

from __future__ import annotations

from pathlib import Path

from ..storage.errors import StorageError
from .notice import Notice, TableCells, competition_heading

MARGIN = 15                     # mm, all round
LOGO_HEIGHT = 20                # mm
BAND = (0x4d, 0x59, 0x62)       # the headings' band, as on the web pages
GREY = (0x55, 0x55, 0x55)
RULE = (0xbb, 0xbb, 0xbb)
FONT = "Helvetica"
SIZES = [10, 9, 8, 7.5, 7, 6.5, 6, 5.5, 5]     # the tables' type, largest first


class PdfUnavailable(StorageError):
    """fpdf2 is not installed, so no PDF can be made."""


def write_notice_pdf(notice: Notice, path) -> Path:
    path = Path(path)
    data = notice_pdf(notice)
    try:
        path.write_bytes(data)
    except OSError as exc:
        raise StorageError(f"Could not write {path.name}: {exc.strerror or exc}") from exc
    return path


def notice_pdf(notice: Notice) -> bytes:
    try:
        from fpdf import FPDF
        from fpdf.fonts import FontFace
    except ImportError as exc:
        raise PdfUnavailable("Making a PDF needs fpdf2, which is not installed "
                             "(pip install fpdf2).") from exc

    for largest in SIZES:                   # the largest type that fits on one page
        pdf = _page(notice, largest, FPDF, FontFace)
        if pdf.pages_count == 1:
            break
    return bytes(pdf.output())


def _page(notice: Notice, largest: float, FPDF, FontFace):
    """The notice, its tables' type no larger than largest (in points)."""
    pdf = FPDF(orientation="portrait", unit="mm", format="A4")
    pdf.set_margins(MARGIN, MARGIN, MARGIN)
    pdf.set_auto_page_break(True, margin=MARGIN)
    pdf.set_title(_text(f"{competition_heading(notice)} - {notice.report_title}"))
    pdf.set_creator("LakeMark")
    pdf.add_page()

    # The club: its logo, with its title beside it.
    top = pdf.get_y()
    left, height = MARGIN, 10
    if notice.logo is not None:
        try:
            info = pdf.image(str(notice.logo), x=MARGIN, y=top, h=LOGO_HEIGHT)
            left, height = MARGIN + info.rendered_width + 5, LOGO_HEIGHT
        except Exception:                   # a logo that cannot be read: go without it
            pass
    pdf.set_xy(left, top + (height - 10) / 2)
    pdf.set_font(FONT, "B", 20)
    pdf.cell(0, 10, _text(notice.club_title))
    pdf.set_y(top + height + 3)

    pdf.set_font(FONT, "B", 16)
    pdf.cell(0, 8, _text(competition_heading(notice)), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(FONT, "", 12)
    pdf.set_text_color(*GREY)
    title = " - ".join(t for t in (notice.report_title, notice.date) if t)
    pdf.cell(0, 7, _text(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)
    pdf.set_draw_color(*RULE)
    pdf.line(MARGIN, pdf.get_y() + 2, pdf.w - MARGIN, pdf.get_y() + 2)
    pdf.ln(6)

    for section in notice.sections:
        pdf.set_font(FONT, "B", 13)
        pdf.cell(0, 8, _text(section.title), new_x="LMARGIN", new_y="NEXT")
        if section.note:
            pdf.set_font(FONT, "", 9)
            pdf.set_text_color(*GREY)
            pdf.multi_cell(0, 4.5, _text(section.note), new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(0)
        pdf.ln(2)
        if section.cells is not None and section.cells.rows:
            _table(pdf, section.cells, largest, FontFace)
        else:
            pdf.set_font(FONT, "I", 10)
            pdf.cell(0, 6, _text(section.empty), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(6)
    return pdf


def _table(pdf, cells: TableCells, largest: float, FontFace) -> None:
    grouped = any(cells.groups)
    spans = _group_spans(cells.groups)
    usable = pdf.w - 2 * MARGIN
    for size in [s for s in SIZES if s <= largest]:     # the largest type that fits across
        pad = 1.5 if size >= 8 else 0.8     # mm, each side of a cell's text
        widths = _column_widths(pdf, cells, spans, size, pad)
        if sum(widths) <= usable:
            break
    pdf.set_draw_color(*RULE)
    headings = FontFace(emphasis="BOLD", color=255, fill_color=BAND)
    aligns = ["RIGHT" if numeric else "LEFT" for numeric in cells.numeric]
    pdf.set_font(FONT, "", size)
    with pdf.table(width=min(sum(widths), usable), col_widths=widths, align="LEFT",
                   line_height=size * 0.5, headings_style=headings,
                   num_heading_rows=2 if grouped else 1, text_align=aligns,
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
        else:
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
