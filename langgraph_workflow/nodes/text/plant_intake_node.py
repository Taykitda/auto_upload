import os
import sys

if __name__ == "__main__":
    project_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    )
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

from common.llm import my_llm
from langgraph_workflow.agent_state import WorkflowAgentState
from langgraph_workflow.nodes.plant_info_utils import (
    DIFFICULTY_OPTIONS,
    FAMILY_EXAMPLES,
    LIGHT_OPTIONS,
    PET_TOXICITY_OPTIONS,
    parse_json_content,
    validate_plant_info,
)


def plant_intake_node(state: WorkflowAgentState) -> dict:
    """文本模式：一次 LLM 调用完成植物识别与百科字段生成。"""

    user_input = (state.get("user_input") or "").strip()
    if not user_input:
        return {
            "is_plant_found": False,
            "plant_chinese_name": "",
            "output": "没有这植物",
        }

    try:
        response = my_llm.invoke(_build_prompt(user_input))
        content = getattr(response, "content", response)
        result = parse_json_content(str(content))

        exists = bool(result.get("exists"))
        plant_chinese_name = str(result.get("plant_chinese_name") or "").strip()
        if not exists or not plant_chinese_name:
            return {
                "is_plant_found": False,
                "plant_chinese_name": "",
                "output": "没有这植物",
            }

        validate_plant_info(result)

        return {
            "is_plant_found": True,
            "plant_chinese_name": plant_chinese_name,
            "plant_latin_name": result["plant_latin_name"],
            "plant_family": result["plant_family"],
            "light_requirement": result["light_requirement"],
            "pet_toxicity": result["pet_toxicity"],
            "cultivation_difficulty": result["cultivation_difficulty"],
            "water_requirement": result["water_requirement"],
            "plant_description": result["plant_description"],
            "care_secrets": result["care_secrets"],
            "image_search_keyword": result["image_search_keyword"],
            "output": "",
        }
    except Exception as exc:
        return {
            "is_plant_found": False,
            "plant_chinese_name": "",
            "output": f"大模型识别并生成植物信息失败: {exc}",
        }


def _build_prompt(user_input: str) -> str:
    return f"""
你是植物百科助手。根据用户输入判断是否为真实植物，并一次性生成后台表单所需的结构化字段。

用户输入：
{user_input}

要求：
1. 只返回 JSON，不要 Markdown，不要解释。
2. 若输入不是植物或无法识别，设 exists 为 false，plant_chinese_name 留空，其它字段可省略。
3. 若可识别，exists 为 true，plant_chinese_name 填标准中文名。
4. plant_family 填真实中文科名，通常以「科」结尾，例如 {FAMILY_EXAMPLES}。
5. light_requirement 只能选：{", ".join(LIGHT_OPTIONS)}
6. pet_toxicity 只能选：{", ".join(PET_TOXICITY_OPTIONS)}
7. cultivation_difficulty 只能选：{", ".join(DIFFICULTY_OPTIONS)}
8. water_requirement 一句话描述浇水规律。
9. plant_description、care_secrets 各 80～150 字。
10. image_search_keyword 填中文关键词，如「植物名 盆栽」。

JSON 格式（exists 为 true 时填写全部字段）：
{{
  "exists": true,
  "plant_chinese_name": "植物中文名",
  "plant_latin_name": "拉丁学名",
  "plant_family": "桑科",
  "light_requirement": "明亮散射光",
  "pet_toxicity": "家有萌宠禁区",
  "cultivation_difficulty": "新手推荐",
  "water_requirement": "见干见湿，避免积水",
  "plant_description": "植物履历与养护偏好",
  "care_secrets": "养护秘笈",
  "image_search_keyword": "植物名 盆栽"
}}
""".strip()
