from __future__ import annotations

import re
from docx import Document

# 预编译正则表达式，提高匹配效率
ORDER_NO_PATTERN = re.compile(r'[A-Za-z0-9-_.]+')


def extract_customer_order_no(doc: Document) -> str:
    """
    从Word文档中提取客户订单号
    
    Args:
        doc: Document对象
        
    Returns:
        提取到的客户订单号，如果没有找到则返回空字符串
    """
    customer_order_no = ''
    
    # 1. 首先从段落中查找
    for paragraph in doc.paragraphs:
        text = paragraph.text
        if any(keyword in text for keyword in ['订单号', '合同编号', '合约编号', '订单编号', '合同号']):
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
                    if any(keyword in text for keyword in ['订单号', '合同编号', '合约编号', '订单编号', '合同号']):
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


def extract_detail_rows_from_docx(doc: Document) -> list[dict]:
    """
    从Word文档的表格中提取明细行
    
    Args:
        doc: Document对象
        
    Returns:
        明细行列表，每个元素是包含明细信息的字典
    """
    detail_rows = []
    
    for table in doc.tables:
        for i, row in enumerate(table.rows):
            if i == 0:  # 跳过表头
                continue
            
            cells = [cell.text.strip() for cell in row.cells]
            if not cells or all(cell == '' for cell in cells):
                continue
            
            # 假设表格结构：产品名称、数量、Mark、批号、打标内容
            product_name = cells[0] if len(cells) > 0 else ''
            incoming_qty = cells[1] if len(cells) > 1 else ''
            mark_value = cells[2] if len(cells) > 2 else ''
            batch_no = cells[3] if len(cells) > 3 else ''
            marking_content = cells[4] if len(cells) > 4 else ''
            
            if not batch_no or not incoming_qty:
                continue
            
            detail_rows.append({
                "row_idx": i + 1,
                "product_name": product_name,
                "incoming_qty": incoming_qty,
                "mark": mark_value,
                "batch_no": batch_no,
                "marking_content": marking_content,
            })
    
    return detail_rows
