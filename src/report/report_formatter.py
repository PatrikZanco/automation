from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

_HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
_HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
_SUMMARY_LABEL_FILL = PatternFill("solid", fgColor="BDD7EE")
_ALERT_FILL = PatternFill("solid", fgColor="FFE699")
_THIN_BORDER = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)
_CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
_LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)


class ReportFormatter:
    def __init__(self, report_path: Path):
        self._path = report_path

    def format(self):
        wb = load_workbook(self._path)

        self._format_resumo(wb["Resumo"])
        self._format_detail_sheet(wb["Detalhamento"])
        self._format_detail_sheet(wb["Alertas"], highlight_all=True)

        wb.save(self._path)

    def _format_resumo(self, ws):
        ws.row_dimensions[1].height = 20
        for cell in ws[1]:
            cell.font = _HEADER_FONT
            cell.fill = _HEADER_FILL
            cell.alignment = _CENTER
            cell.border = _THIN_BORDER

        for row in ws.iter_rows(min_row=2):
            row[0].fill = _SUMMARY_LABEL_FILL
            row[0].font = Font(bold=True)
            for cell in row:
                cell.alignment = _LEFT
                cell.border = _THIN_BORDER

        ws.column_dimensions["A"].width = 35
        ws.column_dimensions["B"].width = 20

    def _format_detail_sheet(self, ws, highlight_all: bool = False):
        if ws.max_row < 1:
            return

        ws.row_dimensions[1].height = 22
        for cell in ws[1]:
            cell.font = _HEADER_FONT
            cell.fill = _HEADER_FILL
            cell.alignment = _CENTER
            cell.border = _THIN_BORDER

        div_col_idx = self._find_column(ws, "Divergências")

        for row in ws.iter_rows(min_row=2):
            is_alert = highlight_all
            if not is_alert and div_col_idx:
                val = row[div_col_idx - 1].value
                is_alert = bool(val and str(val).strip())

            for cell in row:
                cell.border = _THIN_BORDER
                cell.alignment = _LEFT
                if is_alert:
                    cell.fill = _ALERT_FILL

        self._auto_width(ws)

    def _find_column(self, ws, header: str) -> int | None:
        for cell in ws[1]:
            if cell.value == header:
                return cell.column
        return None

    def _auto_width(self, ws):
        for col in ws.columns:
            max_len = max(
                (len(str(cell.value)) for cell in col if cell.value is not None),
                default=10,
            )
            ws.column_dimensions[get_column_letter(col[0].column)].width = min(max_len + 4, 45)
