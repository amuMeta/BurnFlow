from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(slots=True)
class SourceOrderData:
    po_number: str
    product_name: str
    material_code: str
    quantity: int
    mark: str
    batch_no: str
    carton_no: str
    bin_file: str
    checksum: str
    laser_marking: str
    order_date: date


@dataclass(slots=True)
class BurnOrderData:
    work_order_no: str
    work_order_date: str
    customer_name: str
    customer_po: str
    batch_no: str
    mark: str
    incoming_qty: int
    burning_qty: int
    work_order_requirement: str
    laser_marking: str
    ic_brand: str
    ic_model: str
    checksum: str
    program_name: str
    engineering_name: str
    memo_label: str
