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

# 上传导入模板（10 列，不含填报时间与后台结果）
IMPORT_TEMPLATE_HEADERS = (
    "用户输入",
    "植物中文名",
    "拉丁名",
    "科别归类",
    "光照要求",
    "宠物毒性",
    "栽培难度",
    "水分需求",
    "植物履历与养护偏好",
    "养护秘笈",
)

HEADER_TO_FIELD = {
    "用户输入": "user_input",
    "植物中文名": "plant_chinese_name",
    "拉丁名": "plant_latin_name",
    "科别归类": "plant_family",
    "光度要求": "light_requirement",
    "光照要求": "light_requirement",
    "宠物毒性": "pet_toxicity",
    "栽培难度": "cultivation_difficulty",
    "水分需求": "water_requirement",
    "植物履历与养护偏好": "plant_description",
    "植物简介": "plant_description",
    "养护秘笈": "care_secrets",
}

FILL_RESULT_HEADER = "后台填报结果"
SUCCESS_FILL_RESULTS = {"成功", "success", "true", "1"}

DIFFICULTY_IMPORT_ALIASES = {
    "新手友好": "新手推荐",
    "新手推荐": "新手推荐",
    "中等难度": "中级挑战",
    "中级挑战": "中级挑战",
    "高阶养护": "骨灰磨炼",
    "骨灰磨炼": "骨灰磨炼",
}

PET_TOXICITY_IMPORT_ALIASES = {
    "对猫狗有轻微毒性": "家有萌宠禁区",
    "对猫狗有毒": "家有萌宠禁区",
    "对猫狗微毒": "家有萌宠禁区",
    "对宠物有毒": "家有萌宠禁区",
    "宠物友好": "宠物友好型",
    "宠物友好型": "宠物友好型",
    "家有萌宠禁区": "家有萌宠禁区",
    "一般认为接触风险较低": "宠物友好型",
}

LIGHT_IMPORT_ALIASES = {
    "耐阴": "喜阴耐暗",
    "喜阴": "喜阴耐暗",
    "喜阴耐暗": "喜阴耐暗",
    "散射光": "明亮散射光",
    "明亮散射光": "明亮散射光",
    "直射": "强向阳直射",
    "强向阳直射": "强向阳直射",
}


def create_import_template_excel(file_path: str) -> str:
    """创建 10 列导入模板 Excel（表头 + 一行示例）。"""
    import os

    os.makedirs(os.path.dirname(os.path.abspath(file_path)), exist_ok=True)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "植物导入模板"

    for col_index, title in enumerate(IMPORT_TEMPLATE_HEADERS, start=1):
        sheet.cell(row=1, column=col_index, value=title)

    example = (
        "绿萝",
        "绿萝",
        "",
        "天南星科",
        "",
        "",
        "",
        "",
        "",
        "",
    )
    for col_index, value in enumerate(example, start=1):
        sheet.cell(row=2, column=col_index, value=value)

    sheet.freeze_panes = "A2"
    workbook.save(file_path)
    return file_path


def excel_records_path() -> str:
    import os

    excel_dir = get_file_path(_conf.EXCEL_DIR)
    os.makedirs(excel_dir, exist_ok=True)
    return os.path.join(excel_dir, _conf.EXCEL_FILENAME)


def _cell_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _build_header_map(sheet) -> dict[str, int]:
    header_map: dict[str, int] = {}
    for col_index in range(1, sheet.max_column + 1):
        title = _cell_text(sheet.cell(row=1, column=col_index).value)
        if title:
            header_map[title] = col_index
    return header_map


def _row_has_success_result(sheet, row_index: int, header_map: dict[str, int]) -> bool:
    col_index = header_map.get(FILL_RESULT_HEADER)
    if not col_index:
        return False
    result = _cell_text(sheet.cell(row=row_index, column=col_index).value).lower()
    return result in SUCCESS_FILL_RESULTS


def _normalize_import_value(field_name: str, value: str) -> str:
    if not value:
        return value

    if field_name == "cultivation_difficulty":
        if value in DIFFICULTY_IMPORT_ALIASES:
            return DIFFICULTY_IMPORT_ALIASES[value]
        for key, mapped in DIFFICULTY_IMPORT_ALIASES.items():
            if key in value:
                return mapped

    if field_name == "pet_toxicity":
        if value in PET_TOXICITY_IMPORT_ALIASES:
            return PET_TOXICITY_IMPORT_ALIASES[value]
        for key, mapped in PET_TOXICITY_IMPORT_ALIASES.items():
            if key in value:
                return mapped

    if field_name == "light_requirement":
        if value in LIGHT_IMPORT_ALIASES:
            return LIGHT_IMPORT_ALIASES[value]
        for key, mapped in LIGHT_IMPORT_ALIASES.items():
            if key in value:
                return mapped

    return value


def _parse_row(sheet, row_index: int, header_map: dict[str, int]) -> dict[str, str]:
    plant: dict[str, str] = {}
    for header, field_name in HEADER_TO_FIELD.items():
        col_index = header_map.get(header)
        if not col_index:
            continue
        if field_name in plant and plant[field_name]:
            continue
        raw_value = _cell_text(sheet.cell(row=row_index, column=col_index).value)
        plant[field_name] = raw_value

    plant_chinese_name = plant.get("plant_chinese_name", "")
    if plant_chinese_name and not plant.get("user_input"):
        plant["user_input"] = plant_chinese_name
    if plant_chinese_name:
        plant["image_search_keyword"] = plant_chinese_name

    return plant


def parse_plant_rows_from_excel(
    file_path: str,
    *,
    skip_completed: bool = False,
) -> list[dict[str, str]]:
    """从 Excel 读取待处理植物行，跳过空行；可选跳过已标记成功的行。"""
    workbook = load_workbook(file_path, data_only=True)
    sheet = workbook.active
    header_map = _build_header_map(sheet)

    if "植物中文名" not in header_map:
        cols = "、".join(IMPORT_TEMPLATE_HEADERS)
        raise ValueError(f"Excel 缺少「植物中文名」列。导入模板需包含：{cols}")

    plants: list[dict[str, str]] = []
    for row_index in range(2, sheet.max_row + 1):
        if skip_completed and _row_has_success_result(sheet, row_index, header_map):
            continue

        plant = _parse_row(sheet, row_index, header_map)
        if not plant.get("plant_chinese_name"):
            continue
        plants.append(plant)

    if not plants:
        if skip_completed and FILL_RESULT_HEADER in header_map:
            raise ValueError(
                "Excel 中没有可处理的植物数据（空行或已全部标记为填报成功）。"
                "如需重新处理，请清空「后台填报结果」列后重试。"
            )
        raise ValueError("Excel 中没有可处理的植物数据（未找到有效的植物中文名）")

    return plants


def build_excel_row_values(state: dict) -> list:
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


def append_plant_record_to_excel(state: dict) -> str:
    """将当前植物记录追加到记录 Excel。"""
    import os

    file_path = excel_records_path()
    row_values = build_excel_row_values(state)

    if os.path.exists(file_path):
        workbook = load_workbook(file_path)
        sheet = workbook.active
    else:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "植物百科记录"
        _init_header(sheet)

    next_row = sheet.max_row + 1
    wrap_alignment = Alignment(vertical="top", wrap_text=True)
    for col_index, value in enumerate(row_values, start=1):
        cell = sheet.cell(row=next_row, column=col_index, value=value)
        cell.alignment = wrap_alignment

    _autosize_columns(sheet)
    workbook.save(file_path)
    return file_path
