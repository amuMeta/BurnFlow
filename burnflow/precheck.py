from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import io

from openpyxl import load_workbook
from docx import Document

from burnflow.utils import extract_customer_order_no, extract_detail_rows_from_docx


@dataclass(slots=True)
class PrecheckResult:
    source_name: str
    customer_order_no: str
    detail_count: int
    issues: list[str]
    warnings: list[str]

    @property
    def ok(self) -> bool:
        return not self.issues

    def to_dict(self) -> dict[str, object]:
        return {
            "source_name": self.source_name,
            "customer_order_no": self.customer_order_no,
            "detail_count": self.detail_count,
            "issues": self.issues,
            "warnings": self.warnings,
            "ok": self.ok,
        }


def precheck_workbook_bytes(file_bytes: bytes, source_name: str, customer: str = '芯朋') -> PrecheckResult:
    """
    检查工作簿文件的有效性
    
    Args:
        file_bytes: 文件内容
        source_name: 源文件名
        customer: 客户名称，默认为'芯朋'
        
    Returns:
        检查结果对象
    """
    issues: list[str] = []
    warnings: list[str] = []

    # 检查文件类型
    if customer == '芯朋':
        if not source_name.lower().endswith('.xlsx'):
            return PrecheckResult(source_name, '', 0, ['文件格式错误，仅支持 .xlsx。'], [])
    else:
        if not source_name.lower().endswith('.docx'):
            return PrecheckResult(source_name, '', 0, ['文件格式错误，仅支持 .docx。'], [])

    try:
        if customer == '芯朋':
            workbook = load_workbook(io.BytesIO(file_bytes), data_only=True)
            sheet = workbook.active
            
            customer_order_no = str(_read_cell(sheet, 'B7')).strip()
            if not customer_order_no:
                issues.append('源文件 B7 缺少客户订单号。')

            detail_count = 0
            for row_idx in range(12, sheet.max_row + 1):
                product_name = str(_read_cell(sheet, f'A{row_idx}')).strip()
                quantity = _read_cell(sheet, f'E{row_idx}')
                mark_value = str(_read_cell(sheet, f'F{row_idx}')).strip()
                batch_no = str(_read_cell(sheet, f'G{row_idx}')).strip()
                marking_content = str(_read_cell(sheet, f'Q{row_idx}')).strip()

                if product_name.startswith('合计'):
                    break

                has_any_value = any(
                    value not in ('', None)
                    for value in (product_name, quantity, mark_value, batch_no, marking_content)
                )
                if not has_any_value:
                    continue

                detail_count += 1

                if quantity in ('', None):
                    issues.append(f'第 {row_idx} 行缺少下单数量（E{row_idx}）。')
                if not batch_no:
                    issues.append(f'第 {row_idx} 行缺少批号（G{row_idx}）。')
                if not mark_value:
                    warnings.append(f'第 {row_idx} 行 Mark 为空（F{row_idx}）。')
                if not marking_content:
                    warnings.append(f'第 {row_idx} 行打标内容为空（Q{row_idx}）。')
        else:
            # 处理扬贺扬的docx文件
            doc = Document(io.BytesIO(file_bytes))
            
            # 提取客户订单号
            customer_order_no = extract_customer_order_no(doc)
            
            if not customer_order_no:
                issues.append('源文件缺少客户订单号。')
            
            # 提取明细行
            detail_rows = extract_detail_rows_from_docx(doc)
            detail_count = len(detail_rows)
            
            # 验证明细行
            for detail in detail_rows:
                if not detail['incoming_qty']:
                    issues.append(f'第 {detail["row_idx"]} 行缺少下单数量。')
                if not detail['batch_no']:
                    issues.append(f'第 {detail["row_idx"]} 行缺少批号。')
                if not detail['mark']:
                    warnings.append(f'第 {detail["row_idx"]} 行 Mark 为空。')
                if not detail['marking_content']:
                    warnings.append(f'第 {detail["row_idx"]} 行打标内容为空。')
    except Exception as exc:
        return PrecheckResult(source_name, '', 0, [f'文件无法读取：{exc}'], [])

    if detail_count == 0:
        if customer == '芯朋':
            issues.append('未在第 12 行之后识别到有效明细行。')
        else:
            issues.append('未识别到有效明细行。')

    return PrecheckResult(source_name, customer_order_no, detail_count, issues, warnings)


def _read_cell(ws, cell_ref: str):
    value = ws[cell_ref].value
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%d')
    if value is None:
        return ''
    return value
