"""Create the portable, single-sheet .xlsx attachment in memory."""
from collections import defaultdict
from io import BytesIO
import json
from math import ceil
from textwrap import wrap

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.properties import PageSetupProperties

from .ui import slot_label
from .workflow import names_by_id

HEADERS = ("excel.role", "excel.available", "excel.preferred", "excel.assigned")
WIDTHS = (29, 47, 42, 29)
INK, TEAL, MINT, RULE = "19313B", "15565B", "DDF0EA", "D6E2E5"


def paint(cell, value=None, *, bg=None, fg=INK, bold=False, size=11, line=False):
    if value is not None:
        cell.value = value
        # Names and roles are always literal text, including strings starting with '='.
        cell.data_type = "s"
    cell.font = Font(name="Calibri", size=size, bold=bold, color=fg)
    cell.alignment = Alignment(vertical="center", horizontal="left", wrap_text=True, indent=1)
    if bg:
        cell.fill = PatternFill("solid", fgColor=bg)
    if line:
        side = Side(style="thin", color=RULE)
        cell.border = Border(bottom=side, right=side)


def band(sheet, row, label, bg, fg="FFFFFF"):
    sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
    paint(sheet.cell(row, 1), label, bg=bg, fg=fg, bold=True, size=12)
    sheet.row_dimensions[row].height = 27


def cell_chunks(names):
    """Keep names whole if a very large roster reaches Excel's cell text limit."""
    chunks, current, size = [], [], 0
    for name in names:
        units = len(name.encode("utf-16-le")) // 2 + (2 if current else 0)
        if size + units > 32767:
            chunks.append(", ".join(current))
            current, size = [], 0
            units = len(name.encode("utf-16-le")) // 2
        current.append(name)
        size += units
    return chunks + [", ".join(current)]


def build_report(db, pid):
    t = db.locale
    spec = db.poll(pid)["spec"]
    rows = db.answers(pid)
    full_names = names_by_id(rows)
    available, preferred = defaultdict(list), defaultdict(list)
    absent = []
    for answer in rows:
        if answer["step"] != 4:
            continue
        name = full_names[answer["uid"]]
        dates = json.loads(answer["available"])
        if not dates:
            absent.append(name)
            continue
        role_names = [spec["roles"][i] for i in json.loads(answer["roles"])]
        desired = set(json.loads(answer["desired"]))
        for slot in dates:
            for role in role_names:
                available[slot, role].append(name)
                if slot in desired:
                    preferred[slot, role].append(name)

    book = Workbook()
    sheet = book.active
    sheet.title = t("excel.sheet")
    sheet.sheet_view.showGridLines = False
    sheet.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_view.zoomScale = 85
    for i, width in enumerate(WIDTHS, 1):
        sheet.column_dimensions[get_column_letter(i)].width = width

    row = 1
    for idx, slot in enumerate(spec["slots"]):
        band(sheet, row, slot_label(slot, t), TEAL)
        row += 1
        for col, label in enumerate(HEADERS, 1):
            paint(sheet.cell(row, col), t(label), bg="F5EACF" if col == 4 else MINT, bold=True, line=True)
        sheet.row_dimensions[row].height = 32
        row += 1
        for number, role in enumerate(slot["roles"]):
            people = cell_chunks(available[idx, role])
            wish = cell_chunks(preferred[idx, role])
            for part in range(max(len(people), len(wish))):
                values = (role, people[part] if part < len(people) else "", wish[part] if part < len(wish) else "", None)
                height_lines = 1
                for col, value in enumerate(values, 1):
                    bg = ("FFF9ED" if col == 4 else ("FFFFFF" if number % 2 == 0 else "F5F9F9"))
                    paint(sheet.cell(row, col), value or None, bg=bg, bold=col == 1, line=True)
                    if value:
                        height_lines = max(height_lines, len(wrap(value, width=int(WIDTHS[col-1] * .82))))
                sheet.row_dimensions[row].height = min(409, max(28, ceil(height_lines * 16 + 8)))
                row += 1
        sheet.row_dimensions[row].height = 12
        row += 1

    band(sheet, row, t("excel.absent"), "4E626E")
    for name in absent or [t("excel.all_available")]:
        row += 1
        sheet.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
        paint(sheet.cell(row, 1), name, bg="F1F5F6")
        sheet.row_dimensions[row].height = 23
    sheet.print_area = f"A1:D{row}"
    book.properties.title = t("excel.title", pid=pid)
    out = BytesIO()
    book.save(out)
    return t("excel.filename", date=spec["slots"][0]["date"], pid=pid), out.getvalue()
