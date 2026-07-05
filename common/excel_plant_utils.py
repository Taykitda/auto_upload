import os
from datetime import datetime
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font

from common.config import Config
from common.path_utils import get_file_path

_conf = Config()

EXCEL_HEADERS = (
    "填报时间",
    "用户输入",
    "植物中文名",
    "拉丁名",
    "科别归类",
    "光度要求",
    "宠物毒性",
    "栽培难度",
    "水分需求",
    "植物履历与养护偏好",
    "养护秘笈",
    "后台填报结果",
)

HEADER_TO_FIELD = {
    "用户输入": "user_input",
    "植物中文名": "plant_chinese_name",
    "拉丁名": "plant_latin_name",
    "科别归类": "plant_family",
    "光度要求": "light_requirement",
    "宠物毒性": "pet_toxicity",
    "栽培难度": "cultivation_difficulty",
    "水分需求": "water_requirement",
    "植物履历与养护偏好": "plant_description",
    "养护秘笈": "care_secrets",
}

IGNORED_HEADERS = {"填报时间", "后台填报结果", "图片搜索关键词", "配图路径"}


def records_excel_path() -> str:
    excel_dir = get_file_path(_conf.EXCEL_DIR)
    os.makedirs(excel_dir, exist_ok=True)
    return os.path.join(excel_dir, _conf.EXCEL_FILENAME)


def _normalize_cell(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _build_header_map(sheet) -> dict[str, int]:
    header_map: dict[str, int] = {}
    for col_index in range(1, sheet.max_column + 1):
        title = _normalize_cell(sheet.cell(row=1, column=col_index).value)
        if title:
            header_map[title] = col_index
    return header_map


def _row_has_required_fields(row_data: dict[str, str]) -> bool:
    return bool(row_data.get("plant_chinese_name"))


def _should_skip_import_row(row_data: dict[str, str]) -> bool:
    fill_result = _normalize_cell(row_data.get("fill_result"))
    return fill_result == "成功"


def parse_excel_plant_rows(file_path: str, skip_processed: bool = True) -> list[dict[str, Any]]:
    """从 Excel 解析待处理植物行，返回包含 row_number 与字段的字典列表。"""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Excel 文件不存在: {file_path}")

    workbook = load_workbook(file_path)
    sheet = workbook.active
    header_map = _build_header_map(sheet)

    missing_headers = [title for title in HEADER_TO_FIELD if title not in header_map]
    if missing_headers:
        raise ValueError(f"Excel 缺少必要列: {', '.join(missing_headers)}")

    rows: list[dict[str, Any]] = []
    for row_number in range(2, sheet.max_row + 1):
        row_data: dict[str, str] = {"excel_row_number": row_number}
        for header, field_name in HEADER_TO_FIELD.items():
            col_index = header_map[header]
            row_data[field_name] = _normalize_cell(
                sheet.cell(row=row_number, column=col_index).value
            )

        if "后台填报结果" in header_map:
            row_data["fill_result"] = _normalize_cell(
                sheet.cell(
                    row=row_number, column=header_map["后台填报结果"]
                ).value
            )

        if not _row_has_required_fields(row_data):
            continue
        if skip_processed and _should_skip_import_row(row_data):
            continue

        row_data["image_search_keyword"] = (
            f"{row_data['plant_chinese_name']} 盆栽 绿植"
        )
        rows.append(row_data)

    return rows


def row_to_state_fields(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "user_input": row.get("user_input") or row.get("plant_chinese_name") or "",
        "plant_chinese_name": row.get("plant_chinese_name") or "",
        "plant_latin_name": row.get("plant_latin_name") or "",
        "plant_family": row.get("plant_family") or "",
        "light_requirement": row.get("light_requirement") or "",
        "pet_toxicity": row.get("pet_toxicity") or "",
        "cultivation_difficulty": row.get("cultivation_difficulty") or "",
        "water_requirement": row.get("water_requirement") or "",
        "plant_description": row.get("plant_description") or "",
        "care_secrets": row.get("care_secrets") or "",
        "image_search_keyword": row.get("image_search_keyword")
        or f"{row.get('plant_chinese_name', '')} 盆栽 绿植",
        "excel_source_row_number": row.get("excel_row_number"),
    }


def _init_header(sheet) -> None:
    header_font = Font(bold=True)
    header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for col_index, title in enumerate(EXCEL_HEADERS, start=1):
        cell = sheet.cell(row=1, column=col_index, value=title)
        cell.font = header_font
        cell.alignment = header_alignment
    sheet.freeze_panes = "A2"


def _autosize_columns(sheet) -> None:
    for col_index, title in enumerate(EXCEL_HEADERS, start=1):
        max_length = len(title)
        column_letter = sheet.cell(row=1, column=col_index).column_letter
        for row in sheet.iter_rows(
            min_row=2,
            max_row=sheet.max_row,
            min_col=col_index,
            max_col=col_index,
        ):
            value = row[0].value
            if value is None:
                continue
            max_length = max(max_length, min(len(str(value)), 80))
        sheet.column_dimensions[column_letter].width = max_length + 2


def build_record_row(state: dict[str, Any]) -> list[str]:
    fill_result = "成功" if state.get("is_fill_success") else "失败"
    return [
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        state.get("user_input") or "",
        state.get("plant_chinese_name") or "",
        state.get("plant_latin_name") or "",
        state.get("plant_family") or "",
        state.get("light_requirement") or "",
        state.get("pet_toxicity") or "",
        state.get("cultivation_difficulty") or "",
        state.get("water_requirement") or "",
        state.get("plant_description") or "",
        state.get("care_secrets") or "",
        fill_result,
    ]


def save_plant_record_to_excel(state: dict[str, Any], file_path: str | None = None) -> str:
    """将植物记录写入 Excel：同源文件优先更新原行，否则追加到记录表。"""
    target_path = os.path.abspath(file_path or records_excel_path())
    row_values = build_record_row(state)
    source_path = os.path.abspath(state.get("excel_source_path") or "")
    source_row_number = state.get("excel_source_row_number")

    if os.path.exists(target_path):
        workbook = load_workbook(target_path)
        sheet = workbook.active
    else:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "植物百科记录"
        _init_header(sheet)

    current_headers = tuple(
        _normalize_cell(sheet.cell(row=1, column=i).value)
        for i in range(1, len(EXCEL_HEADERS) + 1)
    )
    if current_headers != EXCEL_HEADERS:
        _init_header(sheet)

    target_row = None
    if (
        source_path
        and source_path == target_path
        and source_row_number
        and source_row_number >= 2
    ):
        target_row = source_row_number
    else:
        target_row = sheet.max_row + 1

    wrap_alignment = Alignment(vertical="top", wrap_text=True)
    for col_index, value in enumerate(row_values, start=1):
        cell = sheet.cell(row=target_row, column=col_index, value=value)
        cell.alignment = wrap_alignment

    _autosize_columns(sheet)
    workbook.save(target_path)
    return target_path
