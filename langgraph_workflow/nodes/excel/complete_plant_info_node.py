import os
import sys

if __name__ == "__main__":
    project_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    )
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

from common.llm import my_llm
from common.plant_excel_utils import IMPORT_TEMPLATE_HEADERS
from langgraph_workflow.agent_state import WorkflowAgentState
from langgraph_workflow.nodes.plant_info_utils import (
    DIFFICULTY_ALIASES,
    DIFFICULTY_OPTIONS,
    FAMILY_EXAMPLES,
    LIGHT_OPTIONS,
    PET_TOXICITY_OPTIONS,
    REQUIRED_FIELDS,
    parse_json_content,
    validate_plant_info,
)

FIELD_LABELS = {
    "plant_latin_name": "拉丁名",
    "plant_family": "科别归类",
    "light_requirement": "光照要求",
    "pet_toxicity": "宠物毒性",
    "cultivation_difficulty": "栽培难度",
    "water_requirement": "水分需求",
    "plant_description": "植物履历与养护偏好",
    "care_secrets": "养护秘笈",
    "image_search_keyword": "图片搜索关键词",
}

TEXT_FIELDS = (
    "plant_latin_name",
    "plant_family",
    "water_requirement",
    "plant_description",
    "care_secrets",
    "image_search_keyword",
)


def _normalize_difficulty(value: str) -> str:
    text = (value or "").strip()
    if text in DIFFICULTY_ALIASES:
        return DIFFICULTY_ALIASES[text]
    return text


def _missing_fields(state: WorkflowAgentState) -> list[str]:
    return [
        field
        for field in REQUIRED_FIELDS
        if not str(state.get(field) or "").strip()
    ]


def _needs_llm_completion(state: WorkflowAgentState) -> bool:
    if _missing_fields(state):
        return True

    light = (state.get("light_requirement") or "").strip()
    pet = (state.get("pet_toxicity") or "").strip()
    difficulty = _normalize_difficulty(state.get("cultivation_difficulty") or "")

    if light and light not in LIGHT_OPTIONS:
        return True
    if pet and pet not in PET_TOXICITY_OPTIONS:
        return True
    if difficulty and difficulty not in DIFFICULTY_OPTIONS:
        return True
    return False


def _format_existing_info(state: WorkflowAgentState) -> str:
    lines = []
    for field in REQUIRED_FIELDS:
        label = FIELD_LABELS.get(field, field)
        value = str(state.get(field) or "").strip() or "（空，请补全）"
        lines.append(f"- {label}: {value}")
    return "\n".join(lines)


def _build_completion_prompt(state: WorkflowAgentState) -> str:
    plant_chinese_name = (state.get("plant_chinese_name") or "").strip()
    user_input = (state.get("user_input") or "").strip()
    missing = _missing_fields(state)
    missing_text = "、".join(FIELD_LABELS.get(f, f) for f in missing) if missing else "无"

    template_cols = "、".join(IMPORT_TEMPLATE_HEADERS)

    return f"""
你是一个植物百科内容助手。用户按以下 Excel 列导入了植物信息（部分列可能为空）：
{template_cols}

请检查并补全后台「新增科普百科植物」表单所需的结构化字段。

植物中文名称：{plant_chinese_name}
用户输入：{user_input or plant_chinese_name}

Excel 当前已有信息：
{_format_existing_info(state)}

当前缺失字段：{missing_text}

要求：
1. 只返回 JSON，不要 Markdown，不要解释。
2. Excel 中已有且内容合理的字段请尽量保留原意；空白字段必须补全。
3. 若「光照要求」「宠物毒性」「栽培难度」写的是描述性文字，请改写成后台规范选项。
4. plant_family 填写真实标准中文科名，通常以「科」结尾，例如 {FAMILY_EXAMPLES}。
5. light_requirement 只能选：{", ".join(LIGHT_OPTIONS)}
6. pet_toxicity 只能选：{", ".join(PET_TOXICITY_OPTIONS)}
7. cultivation_difficulty 只能选：{", ".join(DIFFICULTY_OPTIONS)}
8. water_requirement 用一句话描述浇水规律。
9. plant_description 写 80～200 字，含原产地、形态、养护偏好。
10. care_secrets 写 80～200 字，含实操养护要点。
11. image_search_keyword 填写该植物中文关键词。

JSON 格式：
{{
  "plant_latin_name": "拉丁学名",
  "plant_family": "科别",
  "light_requirement": "明亮散射光",
  "pet_toxicity": "家有萌宠禁区",
  "cultivation_difficulty": "新手推荐",
  "water_requirement": "见干见湿，避免积水",
  "plant_description": "植物履历与养护偏好",
  "care_secrets": "养护秘笈",
  "image_search_keyword": "{plant_chinese_name}"
}}
""".strip()


def _merge_plant_info(state: WorkflowAgentState, plant_info: dict) -> dict:
    merged: dict[str, str] = {}

    for field in TEXT_FIELDS:
        existing = str(state.get(field) or "").strip()
        generated = str(plant_info.get(field) or "").strip()
        merged[field] = existing or generated

    merged["light_requirement"] = plant_info["light_requirement"]
    merged["pet_toxicity"] = plant_info["pet_toxicity"]
    merged["cultivation_difficulty"] = plant_info["cultivation_difficulty"]

    if not merged.get("image_search_keyword"):
        merged["image_search_keyword"] = (
            state.get("plant_chinese_name") or state.get("user_input") or ""
        )

    return merged


def complete_plant_info_node(state: WorkflowAgentState) -> dict:
    """Excel 导入后，由大模型检查并补全缺失或不规范的百科字段。"""

    plant_chinese_name = (state.get("plant_chinese_name") or "").strip()
    if not plant_chinese_name:
        return {"output": "植物中文名称不能为空，无法补全百科信息"}

    if not _needs_llm_completion(state):
        keyword = (state.get("image_search_keyword") or plant_chinese_name).strip()
        return {"image_search_keyword": keyword, "output": ""}

    try:
        response = my_llm.invoke(_build_completion_prompt(state))
        content = getattr(response, "content", response)
        plant_info = parse_json_content(str(content))
        validate_plant_info(plant_info)
        merged = _merge_plant_info(state, plant_info)

        return {
            "plant_latin_name": merged["plant_latin_name"],
            "plant_family": merged["plant_family"],
            "light_requirement": merged["light_requirement"],
            "pet_toxicity": merged["pet_toxicity"],
            "cultivation_difficulty": merged["cultivation_difficulty"],
            "water_requirement": merged["water_requirement"],
            "plant_description": merged["plant_description"],
            "care_secrets": merged["care_secrets"],
            "image_search_keyword": merged["image_search_keyword"],
            "output": "",
        }
    except Exception as exc:
        return {"output": f"大模型补全植物信息失败: {exc}"}


if __name__ == "__main__":
    demo_cases = [
        {
            "plant_chinese_name": "绿萝",
            "user_input": "绿萝",
            "plant_latin_name": "",
            "plant_family": "天南星科",
            "light_requirement": "",
            "pet_toxicity": "",
            "cultivation_difficulty": "",
            "water_requirement": "",
            "plant_description": "",
            "care_secrets": "",
            "image_search_keyword": "",
            "output": "",
        },
    ]
    for demo_state in demo_cases:
        print("=" * 40, demo_state["plant_chinese_name"])
        print(complete_plant_info_node(demo_state))
