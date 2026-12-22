import csv
from pathlib import Path

from utils import clean_text

FIELDS = [
    "source", "priority", "match_score", "match_reason",
    "Jobid", "jobTitle", "companyName", "location",
    "WorkPlace", "JobType", "jobNature", "jobLevel",
    "experience", "eduRec", "Salary", "Vacancies",
    "publishDate", "deadline", "AdType",
    "listing_type", "location_category", "job_url",
    "website", "short_name", "job_title_bn",
    "org_name_bn", "view_count", "also_on",
]


def save_csv(path, jobs):
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        for job in jobs:
            writer.writerow({field: clean_text(job.get(field)) for field in FIELDS})


def save_excel(path, jobs, keyword):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.formatting.rule import ColorScaleRule
        from openpyxl.utils import get_column_letter
        from openpyxl.worksheet.table import Table, TableStyleInfo
    except ImportError:
        print("openpyxl not installed; skipping formatted Excel workbook.")
        return

    wb = Workbook()
    ws = wb.active
    ws.title = "Job Matches"

    ws.append([f"Job search results — {keyword}"])
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(FIELDS))
    ws["A1"].font = Font(bold=True, size=16, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor="17365D")
    ws["A1"].alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 30

    ws.append([f"Collected: {len(jobs)}", "Sorted by estimated keyword relevance"])
    ws.merge_cells(start_row=2, start_column=2, end_row=2, end_column=len(FIELDS))
    ws["A2"].font = Font(italic=True, color="555555")

    ws.append(FIELDS)
    header_row = 3
    for cell in ws[header_row]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for job in jobs:
        ws.append([clean_text(job.get(field)) for field in FIELDS])

    thin_grey = Side(style="thin", color="D9E2F3")
    for row in ws.iter_rows(min_row=4):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = Border(bottom=thin_grey)
        if row[1].value == "High":
            row[1].fill = PatternFill("solid", fgColor="C6EFCE")
        elif row[1].value == "Medium":
            row[1].fill = PatternFill("solid", fgColor="FFEB9C")
        else:
            row[1].fill = PatternFill("solid", fgColor="FCE4D6")

    last_row, last_col = ws.max_row, ws.max_column
    if last_row >= 4:
        ref = f"A{header_row}:{get_column_letter(last_col)}{last_row}"
        table = Table(displayName="JobResults", ref=ref)
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2", showFirstColumn=False,
            showLastColumn=False, showRowStripes=True, showColumnStripes=False
        )
        ws.add_table(table)
        score_col = FIELDS.index("match_score") + 1
        score_letter = get_column_letter(score_col)
        ws.conditional_formatting.add(
            f"{score_letter}4:{score_letter}{last_row}",
            ColorScaleRule(
                start_type="min", start_color="F8696B",
                mid_type="percentile", mid_value=50, mid_color="FFEB84",
                end_type="max", end_color="63BE7B"
            )
        )

    widths = {
        "source": 14, "priority": 12, "match_score": 12, "match_reason": 38,
        "Jobid": 13, "jobTitle": 38, "companyName": 30, "location": 35,
        "WorkPlace": 14, "JobType": 14, "jobNature": 16, "jobLevel": 16,
        "experience": 18, "eduRec": 55, "Salary": 22, "Vacancies": 12,
        "publishDate": 18, "deadline": 18, "AdType": 10,
        "listing_type": 14, "location_category": 28, "job_url": 48
    }
    for index, field in enumerate(FIELDS, start=1):
        ws.column_dimensions[get_column_letter(index)].width = widths.get(field, 18)

    ws.freeze_panes = "A4"
    ws.sheet_view.showGridLines = False
    temp_path = Path(path).with_name(Path(path).stem + ".tmp.xlsx")
    wb.save(temp_path)
    temp_path.replace(path)
