from __future__ import annotations

import re
from datetime import timedelta

from burnflow.counter import next_daily_sequence
from burnflow.models import BurnOrderData, SourceOrderData


def build_burn_order_data(source: SourceOrderData, counter_file) -> BurnOrderData:
    target_date = source.order_date + timedelta(days=1)
    sequence = next_daily_sequence(counter_file, target_date)
    work_order_no = f"USJP{target_date:%Y%m%d}-{sequence:02d}"
    ic_model = extract_ic_model(source.product_name)
    program_name = source.bin_file
    engineering_name = build_engineering_name(source.product_name, source.checksum)
    memo_label = f"{source.product_name} 外箱号：{source.carton_no}"

    return BurnOrderData(
        work_order_no=work_order_no,
        work_order_date=f"{target_date.month}/{target_date.day}/{str(target_date.year)[-2:]}",
        customer_name="芯朋",
        customer_po=source.po_number,
        batch_no=source.batch_no,
        mark=source.mark,
        incoming_qty=source.quantity,
        burning_qty=source.quantity,
        work_order_requirement="二次打标+烧录",
        laser_marking=source.laser_marking,
        ic_brand="CHIPOWN",
        ic_model=ic_model,
        checksum=source.checksum,
        program_name=program_name,
        engineering_name=engineering_name,
        memo_label=memo_label,
    )


def extract_ic_model(product_name: str) -> str:
    match = re.match(r"([A-Za-z0-9]+)", product_name.strip())
    if not match:
        return product_name.strip()
    return match.group(1)


def build_engineering_name(product_name: str, checksum: str) -> str:
    suffix_match = re.search(r"([A-Za-z0-9_-]+(?:\([^)]*\))?)", product_name.strip())
    name_part = suffix_match.group(1) if suffix_match else product_name.strip()
    return f"{name_part}-{checksum}.g20"
