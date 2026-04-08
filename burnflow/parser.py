from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from burnflow.config import HEADER_ALIASES
from burnflow.models import SourceOrderData


class SourceParserError(Exception):
    """Raised when source order parsing fails."""


class SourceOrderParser:
    def parse(self, source_path: Path) -> SourceOrderData:
        if source_path.suffix.lower() != ".xlsx":
            raise SourceParserError("Only .xlsx files are supported.")

        workbook = load_workbook(source_path, data_only=True)
        worksheet = workbook.active

        header_map = self._build_header_map(worksheet)
        row_values = self._first_data_row(worksheet)

        return SourceOrderData(
            po_number=self._read_text(row_values, header_map, "po_number"),
            product_name=self._read_text(row_values, header_map, "product_name"),
            material_code=self._read_text(row_values, header_map, "material_code"),
            quantity=self._read_int(row_values, header_map, "quantity"),
            mark=self._read_text(row_values, header_map, "mark"),
            batch_no=self._read_text(row_values, header_map, "batch_no"),
            carton_no=self._read_text(row_values, header_map, "carton_no"),
            bin_file=self._read_text(row_values, header_map, "bin_file"),
            checksum=self._read_text(row_values, header_map, "checksum"),
            laser_marking=self._read_text(row_values, header_map, "laser_marking"),
            order_date=self._read_date(row_values, header_map, "order_date"),
        )

    def _build_header_map(self, worksheet) -> dict[str, int]:
        for row in worksheet.iter_rows(min_row=1, max_row=10):
            normalized = [self._normalize(cell.value) for cell in row]
            if not any(normalized):
                continue

            header_map: dict[str, int] = {}
            for field_name, aliases in HEADER_ALIASES.items():
                for idx, value in enumerate(normalized):
                    if value and value in {self._normalize(alias) for alias in aliases}:
                        header_map[field_name] = idx
                        break

            if len(header_map) >= 6:
                header_map["_header_row"] = row[0].row
                return header_map

        raise SourceParserError("Unable to identify header row from source workbook.")

    def _first_data_row(self, worksheet) -> list[Any]:
        for row in worksheet.iter_rows(min_row=2, values_only=True):
            if any(value not in (None, "") for value in row):
                return list(row)
        raise SourceParserError("Source workbook does not contain data rows.")

    def _read_text(self, row_values: list[Any], header_map: dict[str, int], field_name: str) -> str:
        idx = self._header_index(header_map, field_name)
        value = row_values[idx] if idx < len(row_values) else None
        if value is None:
            raise SourceParserError(f"Missing required field: {field_name}")
        return str(value).strip()

    def _read_int(self, row_values: list[Any], header_map: dict[str, int], field_name: str) -> int:
        text = self._read_text(row_values, header_map, field_name)
        try:
            return int(float(text))
        except ValueError as exc:
            raise SourceParserError(f"Invalid integer field: {field_name}={text}") from exc

    def _read_date(self, row_values: list[Any], header_map: dict[str, int], field_name: str):
        idx = self._header_index(header_map, field_name)
        value = row_values[idx] if idx < len(row_values) else None

        if isinstance(value, datetime):
            return value.date()

        if hasattr(value, "year") and hasattr(value, "month") and hasattr(value, "day"):
            return value

        if value is None:
            raise SourceParserError(f"Missing required date field: {field_name}")

        text = str(value).strip()
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y"):
            try:
                return datetime.strptime(text, fmt).date()
            except ValueError:
                continue

        raise SourceParserError(f"Unsupported date format: {text}")

    @staticmethod
    def _normalize(value: Any) -> str:
        if value is None:
            return ""
        return str(value).strip().lower().replace(" ", "")

    @staticmethod
    def _header_index(header_map: dict[str, int], field_name: str) -> int:
        if field_name not in header_map:
            raise SourceParserError(f"Required header not found: {field_name}")
        return header_map[field_name]
