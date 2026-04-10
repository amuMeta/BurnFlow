from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile
import io

from openpyxl import load_workbook
from docx import Document

from burnflow.config import AppPaths
from burnflow.utils import (
    extract_customer_order_no,
    extract_detail_rows_from_docx,
    extract_date_from_docx,
)


DETAIL_START_ROW = 12
FIXED_SOFTWARE_NAME = "SAP5814.EXE-V1.00B"
FIXED_CUSTOMER_NAME = "芯朋"
FIXED_WORK_ORDER_REQUIREMENT = "二次打标+烧录"
CONTENT_TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"


class BurnOrderGenerator:
    def __init__(self, paths: AppPaths) -> None:
        self.paths = paths

    def generate(self, source_path: Path, customer: str = "芯朋") -> list[Path]:
        return generate_burn_order(str(source_path), self.paths, customer)


def generate_burn_order(
    source_file_path: str, paths: AppPaths | None = None, customer: str = "芯朋"
) -> list[Path]:
    """
    生成烧录工单

    Args:
        source_file_path: 源文件路径
        paths: 应用路径配置
        customer: 客户名称，默认为'芯朋'

    Returns:
        生成的工单文件路径列表

    Raises:
        FileNotFoundError: 如果源文件或模板文件不存在
        ValueError: 如果源文件类型不符合要求
    """
    app_paths = paths or AppPaths.from_project_root(
        Path(__file__).resolve().parent.parent
    )
    app_paths.ensure_directories()

    source_path = Path(source_file_path)
    if not source_path.exists():
        raise FileNotFoundError(f"Source file not found: {source_path}")

    # 根据客户类型检查文件类型
    if customer == "芯朋":
        if source_path.suffix.lower() != ".xlsx":
            raise ValueError("Source file must be an .xlsx workbook.")
    else:
        if source_path.suffix.lower() != ".docx":
            raise ValueError("Source file must be a .docx document.")

    if not app_paths.template_file.exists():
        raise FileNotFoundError(f"Template file not found: {app_paths.template_file}")

    if customer == "芯朋":
        try:
            source_workbook = load_workbook(source_path, data_only=True)
            source_sheet = source_workbook.active
        except Exception as exc:
            raise ValueError(f"Failed to read source workbook: {exc}") from exc

        customer_order_no = _read_cell(source_sheet, "B7")
        source_date = _read_cell(source_sheet, "G9")
        if source_date:
            source_date = source_date.replace("-", "/")
        detail_rows = _collect_detail_rows(source_sheet)
        if not detail_rows:
            raise ValueError("No valid detail rows found from row 12 onward.")
    else:
        try:
            doc = Document(source_path)
        except Exception as exc:
            raise ValueError(f"Failed to read source document: {exc}") from exc

        # 提取客户订单号
        customer_order_no = extract_customer_order_no(doc)

        if not customer_order_no:
            raise ValueError("No customer order number found in document.")

        # 提取日期
        source_date = extract_date_from_docx(doc)

        # 提取明细行
        detail_rows = extract_detail_rows_from_docx(doc)

        if not detail_rows:
            raise ValueError("No valid detail rows found in document.")

    current_date = date.today()
    current_date_str = current_date.strftime("%Y-%m-%d")
    output_paths: list[Path] = []

    template_file = app_paths.get_template_file(customer)

    # 确定使用的日期和工单号生成方式
    if customer == "芯朋":
        use_date = source_date
    else:
        use_date = source_date if source_date else current_date_str

    for detail in detail_rows:
        if customer == "芯朋":
            work_order_id = _generate_work_order_id(
                app_paths.counter_file, current_date
            )
        else:
            if source_date:
                work_order_id = _generate_work_order_id_from_date_str(
                    app_paths.counter_file, source_date
                )
            else:
                work_order_id = _generate_work_order_id(
                    app_paths.counter_file, current_date
                )

        try:
            template_workbook = load_workbook(template_file)
            target_sheet = template_workbook.worksheets[0]
        except Exception as exc:
            raise ValueError(f"Failed to read template workbook: {exc}") from exc

        if customer == "芯朋":
            # 芯朋的逻辑
            _write_cell(target_sheet, "E5", source_date)
            _write_cell(target_sheet, "W5", work_order_id)
            _write_cell(target_sheet, "E6", FIXED_CUSTOMER_NAME)
            _write_cell(target_sheet, "M6", customer_order_no)
            _write_cell(target_sheet, "E8", detail["batch_no"])
            _write_cell(target_sheet, "L8", detail["mark"])
            _write_cell(target_sheet, "X8", FIXED_SOFTWARE_NAME)
            _write_cell(target_sheet, "E9", detail["incoming_qty"])
            _write_cell(target_sheet, "L9", detail["incoming_qty"])
            _write_cell(target_sheet, "E10", FIXED_WORK_ORDER_REQUIREMENT)
            _write_cell(target_sheet, "T10", detail["marking_content"])
            ic_model = _extract_ic_model_from_mark(detail["mark"])
            _write_cell(target_sheet, "Q20", ic_model)
        else:
            # 扬贺扬的逻辑
            _write_cell(target_sheet, "E5", source_date)
            _write_cell(target_sheet, "W5", work_order_id)
            _write_cell(target_sheet, "E6", "扬贺扬")
            _write_cell(target_sheet, "M6", detail["batch_no"])
            _write_cell(target_sheet, "Y6", detail.get("dc_value", ""))
            _write_cell(target_sheet, "E8", detail["incoming_qty"])
            _write_cell(target_sheet, "L8", detail["incoming_qty"])
            _write_cell(target_sheet, "Q18", detail.get("ic_model", ""))
            _write_cell(target_sheet, "E22", detail.get("software_version", ""))
            _write_cell(target_sheet, "S22", detail.get("test_range", ""))

        output_path = app_paths.output_dir / f"{work_order_id}.xlsx"
        template_workbook.save(output_path)
        _restore_template_controls(template_file, output_path)
        output_paths.append(output_path)

    return output_paths


def _collect_detail_rows(source_sheet) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for row_idx in range(DETAIL_START_ROW, source_sheet.max_row + 1):
        product_name = _read_cell(source_sheet, f"A{row_idx}")
        incoming_qty = _read_cell(source_sheet, f"E{row_idx}")
        mark_value = _read_cell(source_sheet, f"F{row_idx}")
        batch_no = _read_cell(source_sheet, f"G{row_idx}")
        marking_content = _read_cell(source_sheet, f"Q{row_idx}")

        if isinstance(product_name, str) and product_name.strip().startswith("合计"):
            break

        if _is_empty_detail_row(
            product_name, incoming_qty, mark_value, batch_no, marking_content
        ):
            continue

        if batch_no == "" or incoming_qty == "":
            raise ValueError(f"Detail row {row_idx} is missing required values.")

        rows.append(
            {
                "row_idx": row_idx,
                "product_name": product_name,
                "incoming_qty": incoming_qty,
                "mark": mark_value,
                "batch_no": batch_no,
                "marking_content": marking_content,
            }
        )

    return rows


def _is_empty_detail_row(*values: object) -> bool:
    for value in values:
        if value not in (None, ""):
            return False
    return True


def _generate_work_order_id(counter_file: Path, current_date: date) -> str:
    date_key = current_date.strftime("%Y%m%d")
    sequence = 1

    try:
        counter_file.parent.mkdir(parents=True, exist_ok=True)
        if counter_file.exists():
            raw_content = counter_file.read_text(encoding="utf-8").strip()
            stored_date, stored_sequence = _parse_counter(raw_content)
            if stored_date == date_key:
                sequence = stored_sequence + 1
        counter_file.write_text(f"{date_key}|{sequence}", encoding="utf-8")
    except Exception:
        sequence = 1
        try:
            counter_file.write_text(f"{date_key}|1", encoding="utf-8")
        except Exception:
            pass

    return f"USJP{date_key}-{sequence:02d}"


def _generate_work_order_id_from_date_str(counter_file: Path, date_str: str) -> str:
    """
    根据日期字符串生成工单编号

    Args:
        counter_file: 计数器文件路径
        date_str: 日期字符串，格式为 YYYY/M/D

    Returns:
        工单编号字符串，格式为 USJPYYYYMMDD-NN
    """
    # 解析日期字符串 "2026/04/02" -> year=2026, month=4, day=2
    parts = date_str.split("/")
    if len(parts) != 3:
        # 如果格式不对，使用当前日期
        current_date = date.today()
        date_key = current_date.strftime("%Y%m%d")
    else:
        year, month, day = parts
        date_key = f"{year}{int(month):02d}{int(day):02d}"

    sequence = 1

    try:
        counter_file.parent.mkdir(parents=True, exist_ok=True)
        if counter_file.exists():
            raw_content = counter_file.read_text(encoding="utf-8").strip()
            stored_date, stored_sequence = _parse_counter(raw_content)
            if stored_date == date_key:
                sequence = stored_sequence + 1
        counter_file.write_text(f"{date_key}|{sequence}", encoding="utf-8")
    except Exception:
        sequence = 1
        try:
            counter_file.write_text(f"{date_key}|1", encoding="utf-8")
        except Exception:
            pass

    return f"USJP{date_key}-{sequence:02d}"


def _parse_counter(content: str) -> tuple[str, int]:
    if not content:
        return "", 0

    parts = content.split("|")
    if len(parts) != 2:
        return "", 0

    stored_date = parts[0].strip()
    stored_sequence_text = parts[1].strip()
    if len(stored_date) != 8 or not stored_date.isdigit():
        return "", 0
    if not stored_sequence_text.isdigit():
        return "", 0

    return stored_date, int(stored_sequence_text)


def _restore_template_controls(template_path: Path, output_path: Path) -> None:
    rebuilt_output = output_path.with_suffix(".rebuilt.xlsx")
    if rebuilt_output.exists():
        rebuilt_output.unlink()

    try:
        with (
            zipfile.ZipFile(template_path, "r") as template_zip,
            zipfile.ZipFile(output_path, "r") as output_zip,
        ):
            package_parts = {
                name: output_zip.read(name) for name in output_zip.namelist()
            }
            package_parts["[Content_Types].xml"] = _merge_content_types(
                template_zip, package_parts["[Content_Types].xml"]
            )
            package_parts["xl/worksheets/sheet1.xml"] = _restore_sheet1_markup(
                template_zip,
                package_parts["xl/worksheets/sheet1.xml"],
            )
            package_parts["xl/worksheets/_rels/sheet1.xml.rels"] = template_zip.read(
                "xl/worksheets/_rels/sheet1.xml.rels"
            )
            package_parts["xl/drawings/vmlDrawing1.vml"] = template_zip.read(
                "xl/drawings/vmlDrawing1.vml"
            )
            package_parts["xl/drawings/drawing1.xml"] = template_zip.read(
                "xl/drawings/drawing1.xml"
            )
            package_parts["xl/drawings/drawing2.xml"] = template_zip.read(
                "xl/drawings/drawing2.xml"
            )
            package_parts["xl/drawings/_rels/drawing1.xml.rels"] = template_zip.read(
                "xl/drawings/_rels/drawing1.xml.rels"
            )
            package_parts["xl/drawings/_rels/drawing2.xml.rels"] = template_zip.read(
                "xl/drawings/_rels/drawing2.xml.rels"
            )

            for name in template_zip.namelist():
                if name.startswith("xl/ctrlProps/") and name.endswith(".xml"):
                    package_parts[name] = template_zip.read(name)
                if name.startswith("xl/media/"):
                    package_parts[name] = template_zip.read(name)

        with zipfile.ZipFile(
            rebuilt_output, "w", compression=zipfile.ZIP_DEFLATED
        ) as rebuilt_zip:
            for name, data in package_parts.items():
                rebuilt_zip.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)

        shutil.move(str(rebuilt_output), str(output_path))
    finally:
        if rebuilt_output.exists():
            rebuilt_output.unlink()


def _merge_content_types(
    template_zip: zipfile.ZipFile, generated_content_types: bytes
) -> bytes:
    ET.register_namespace("", CONTENT_TYPES_NS)
    generated_root = ET.fromstring(generated_content_types)
    template_root = ET.fromstring(template_zip.read("[Content_Types].xml"))

    generated_defaults = {
        element.attrib.get("Extension")
        for element in generated_root.findall(f"{{{CONTENT_TYPES_NS}}}Default")
    }
    generated_overrides = {
        element.attrib.get("PartName")
        for element in generated_root.findall(f"{{{CONTENT_TYPES_NS}}}Override")
    }

    for element in template_root:
        tag = element.tag.split("}")[-1]
        if tag == "Default":
            extension = element.attrib.get("Extension")
            if extension not in generated_defaults:
                generated_root.append(element)
                generated_defaults.add(extension)
        elif tag == "Override":
            part_name = element.attrib.get("PartName")
            if part_name and part_name not in generated_overrides:
                generated_root.append(element)
                generated_overrides.add(part_name)

    result = ET.tostring(generated_root, encoding="utf-8", xml_declaration=True)
    return result.replace(b"version='1.0'", b'version="1.0"').replace(
        b"encoding='utf-8'", b'encoding="UTF-8"'
    )


def _restore_sheet1_markup(
    template_zip: zipfile.ZipFile, generated_sheet_xml: bytes
) -> bytes:
    ET.register_namespace(
        "", "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    )
    ET.register_namespace(
        "r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    )

    template_root = ET.fromstring(template_zip.read("xl/worksheets/sheet1.xml"))
    generated_root = ET.fromstring(generated_sheet_xml)

    ns = {"ss": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

    template_legacy = template_root.find("ss:legacyDrawing", ns)
    template_drawing = template_root.find("ss:drawing", ns)

    generated_legacy = generated_root.find("ss:legacyDrawing", ns)
    generated_drawing = generated_root.find("ss:drawing", ns)

    if generated_legacy is None and template_legacy is not None:
        generated_root.append(template_legacy)

    if generated_drawing is None and template_drawing is not None:
        generated_root.append(template_drawing)

    result = ET.tostring(generated_root, encoding="utf-8", xml_declaration=True)
    return result.replace(b"version='1.0'", b'version="1.0"').replace(
        b"encoding='utf-8'", b'encoding="UTF-8"'
    )


def _write_cell(worksheet, cell_ref: str, value) -> None:
    target = worksheet[cell_ref]
    if (
        getattr(target, "coordinate", None)
        and target.__class__.__name__ != "MergedCell"
    ):
        target.value = value
        return

    for merged_range in worksheet.merged_cells.ranges:
        if cell_ref in merged_range:
            worksheet[merged_range.start_cell.coordinate] = value
            return

    worksheet[cell_ref] = value


def _read_cell(worksheet, cell_ref: str):
    value = worksheet[cell_ref].value
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    if value is None:
        return ""
    return value


def _extract_ic_model_from_mark(mark: str) -> str:
    if not mark:
        return ""
    parts = mark.strip().split()
    if len(parts) >= 3:
        return parts[1]
    return ""
