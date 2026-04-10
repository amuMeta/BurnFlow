from __future__ import annotations

import re
from docx import Document

# 预编译正则表达式，提高匹配效率
ORDER_NO_PATTERN = re.compile(r"[A-Za-z0-9-_.]+")
DATE_PATTERN = re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日")


def extract_customer_order_no(doc: Document) -> str:
    """
    从Word文档中提取客户订单号

    Args:
        doc: Document对象

    Returns:
        提取到的客户订单号，如果没有找到则返回空字符串
    """
    customer_order_no = ""

    # 1. 首先从段落中查找
    for paragraph in doc.paragraphs:
        text = paragraph.text
        if any(
            keyword in text
            for keyword in ["订单号", "合同编号", "合约编号", "订单编号", "合同号"]
        ):
            # 使用预编译的正则表达式，提高匹配效率
            match = ORDER_NO_PATTERN.search(text)
            if match:
                customer_order_no = match.group().strip()
                break

    # 2. 如果段落中没有找到，从表格中查找
    if not customer_order_no:
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    text = cell.text
                    if any(
                        keyword in text
                        for keyword in [
                            "订单号",
                            "合同编号",
                            "合约编号",
                            "订单编号",
                            "合同号",
                        ]
                    ):
                        # 使用预编译的正则表达式，提高匹配效率
                        match = ORDER_NO_PATTERN.search(text)
                        if match:
                            customer_order_no = match.group().strip()
                            break
                    if customer_order_no:
                        break
                if customer_order_no:
                    break

    return customer_order_no


def extract_date_from_docx(doc: Document) -> str:
    """
    从Word文档中提取日期

    Args:
        doc: Document对象

    Returns:
        格式化后的日期字符串 (YYYY/M/D)，如果没有找到则返回空字符串
    """
    for para in doc.paragraphs:
        text = para.text
        match = DATE_PATTERN.search(text)
        if match:
            year, month, day = match.groups()
            return f"{year}/{month}/{day}"

    return ""


def extract_detail_rows_from_docx(doc: Document) -> list[dict]:
    """
    从Word文档的表格中提取明细行

    Args:
        doc: Document对象

    Returns:
        明细行列表，每个元素是包含明细信息的字典
    """
    detail_rows = []
    ic_model = ""
    software_version = ""
    test_range = ""

    # 提取公共信息（软件版本、测试范围）
    for table in doc.tables:
        for i, row in enumerate(table.rows):
            cells = [cell.text.strip() for cell in row.cells]
            if not cells:
                continue

            # 从备注行（包含软体版本的行）提取软件版本和测试范围
            full_text = " ".join(cells)

            if "软体版本" in full_text or "软件版本" in full_text:
                # 提取软体版本
                if "软体版本" in full_text:
                    start = full_text.find("软体版本")
                    if start != -1:
                        version_text = full_text[start:]
                        if "V" in version_text:
                            v_start = version_text.find("V")
                            version = version_text[v_start : v_start + 10].strip()
                            software_version = version.split()[0] if version else ""
                # 提取测试范围
                if "测试范围" in full_text:
                    start = full_text.find("测试范围")
                    if start != -1:
                        range_text = full_text[start:]
                        if "Block" in range_text:
                            block_start = range_text.find("Block")
                            test_range = range_text[: block_start + 5].strip()

    # 提取明细行
    for table in doc.tables:
        for i, row in enumerate(table.rows):
            if i == 0:  # 跳过表头
                continue

            cells = [cell.text.strip() for cell in row.cells]
            if not cells or all(cell == "" for cell in cells):
                continue

            # 表格结构：序号(0), 型号规格(1), 单位数量(2), 预计交货时间(3), 批次号(4), DC(5), 工单号(6), 封装形式(7), 留样(8)
            product_name = cells[1] if len(cells) > 1 else ""
            incoming_qty = cells[2] if len(cells) > 2 else ""
            batch_no = cells[4] if len(cells) > 4 else ""
            dc_value = cells[5] if len(cells) > 5 else ""

            if not batch_no or not incoming_qty:
                continue

            # 如果产品名称包含型号，提取IC型号
            if (
                product_name
                and not product_name.startswith("测试")
                and not product_name.startswith("备注")
                and not product_name.startswith("大写")
            ):
                ic_model = product_name

            detail_rows.append(
                {
                    "row_idx": i + 1,
                    "product_name": product_name,
                    "incoming_qty": incoming_qty,
                    "mark": "",
                    "batch_no": batch_no,
                    "marking_content": "",
                    "dc_value": dc_value,
                    "ic_model": ic_model,
                    "software_version": software_version,
                    "test_range": test_range,
                }
            )

    return detail_rows
