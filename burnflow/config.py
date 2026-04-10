from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AppPaths:
    project_root: Path
    input_dir: Path
    data_core_dir: Path
    counter_file: Path
    last_generation_file: Path
    generation_log_file: Path
    template_dir: Path
    template_file: Path
    output_dir: Path

    @classmethod
    def from_project_root(cls, project_root: Path) -> "AppPaths":
        return cls(
            project_root=project_root,
            input_dir=project_root / "01_Input",
            data_core_dir=project_root / "03_Data_Core",
            counter_file=project_root / "03_Data_Core" / "Daily_Counter.txt",
            last_generation_file=project_root / "03_Data_Core" / "Last_Generation.json",
            generation_log_file=project_root / "03_Data_Core" / "Generation_Log.jsonl",
            template_dir=project_root / "04_Templates",
            template_file=project_root / "04_Templates" / "Burn_Template_Master.xlsx",
            output_dir=project_root / "05_Output_Generated",
        )

    def ensure_directories(self) -> None:
        self.input_dir.mkdir(parents=True, exist_ok=True)
        self.data_core_dir.mkdir(parents=True, exist_ok=True)
        self.template_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        if not self.counter_file.exists():
            self.counter_file.write_text("", encoding="utf-8")
        if not self.last_generation_file.exists():
            self.last_generation_file.write_text("{}", encoding="utf-8")
        if not self.generation_log_file.exists():
            self.last_generation_file.write_text("", encoding="utf-8")

    def get_template_file(self, customer: str = "芯朋") -> Path:
        if customer == "芯朋":
            return self.template_dir / "Burn_Template_Master.xlsx"
        else:
            return self.template_dir / "example2.xlsx"


HEADER_ALIASES = {
    "po_number": ["po编号", "po", "加工单no.", "加工单no", "no."],
    "product_name": ["品名", "产品名称", "name"],
    "material_code": ["物料代码", "料号", "material code"],
    "quantity": ["下单数量", "数量", "qty"],
    "mark": ["打印标记(mark)", "mark", "打印标记"],
    "batch_no": ["批号", "lot no", "lot"],
    "carton_no": ["外箱号", "箱号", "carton no"],
    "bin_file": ["bin文件", "bin file", "bin文件1"],
    "checksum": ["checksum", "check sum", "check sum值"],
    "laser_marking": ["二次打标印章", "打标内容", "激光打标"],
    "order_date": ["加工单日期", "date", "下单日期"],
}


TEMPLATE_FIELD_MAP = {
    "燒錄工單": {
        "B3": "work_order_no",
        "H3": "work_order_date",
        "B4": "customer_name",
        "H4": "customer_po",
        "B5": "batch_no",
        "H5": "mark",
        "B6": "incoming_qty",
        "H6": "burning_qty",
        "B7": "work_order_requirement",
        "H7": "laser_marking",
        "B8": "ic_brand",
        "H8": "ic_model",
        "B9": "checksum",
        "H9": "program_name",
        "B10": "engineering_name",
        "B11": "memo_label",
    },
    "烧录制程管制表": {
        "B3": "work_order_date",
        "H3": "work_order_no",
        "B4": "ic_model",
        "H4": "burning_qty",
        "B5": "incoming_qty",
    },
}
