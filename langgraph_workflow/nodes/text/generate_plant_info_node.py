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


def generate_plant_info_node(state: WorkflowAgentState) -> dict:
    """
    根据植物中文名称，调用大模型生成表单所需的结构化百科字段。
    图片实际下载由后续节点处理，此处仅生成图片搜索关键词。
    """

    plant_chinese_name = (state.get("plant_chinese_name") or "").strip()
    if not plant_chinese_name:
        return {
            "output": "植物中文名称不能为空，无法生成百科信息",
        }

    try:
        response = my_llm.invoke(_build_prompt(plant_chinese_name))
        content = getattr(response, "content", response)
        plant_info = parse_json_content(str(content))
        validate_plant_info(plant_info)

        return {
            "plant_latin_name": plant_info["plant_latin_name"],
            "plant_family": plant_info["plant_family"],
            "light_requirement": plant_info["light_requirement"],
            "pet_toxicity": plant_info["pet_toxicity"],
            "cultivation_difficulty": plant_info["cultivation_difficulty"],
            "water_requirement": plant_info["water_requirement"],
            "plant_description": plant_info["plant_description"],
            "care_secrets": plant_info["care_secrets"],
            "image_search_keyword": plant_info["image_search_keyword"],
            "output": "",
        }
    except Exception as exc:
        return {
            "output": f"大模型生成植物信息失败: {exc}",
        }


def _build_prompt(plant_chinese_name: str) -> str:
    return f"""
你是一个植物百科内容助手。请根据植物中文名称，生成后台「新增科普百科植物」表单需要的结构化字段。

植物中文名称：
{plant_chinese_name}

要求：
1. 只返回 JSON，不要返回 Markdown，不要解释。
2. plant_family 填写该植物真实所属的标准中文科名，通常以「科」结尾，例如 {FAMILY_EXAMPLES}。
3. light_requirement 只能从这些值中选择：{", ".join(LIGHT_OPTIONS)}
4. pet_toxicity 只能从这些值中选择：{", ".join(PET_TOXICITY_OPTIONS)}
5. cultivation_difficulty 只能从这些值中选择：{", ".join(DIFFICULTY_OPTIONS)}
6. water_requirement 用一句话描述浇水规律，例如「见干见湿，避免积水」。
7. plant_description 写 80 到 200 个中文字，包含原产地、分类、形态特点、养护偏好等。
8. care_secrets 写 80 到 200 个中文字，描述独特养护要点与避坑经验。
9. image_search_keyword 填写适合搜索该植物缩略图的中文关键词，例如「{plant_chinese_name} 盆栽」。

JSON 格式：
{{
  "plant_latin_name": "拉丁学名",
  "plant_family": "桑科",
  "light_requirement": "明亮散射光",
  "pet_toxicity": "家有萌宠禁区",
  "cultivation_difficulty": "新手推荐",
  "water_requirement": "见干见湿，避免积水",
  "plant_description": "植物历史履历与养护偏好详细描述",
  "care_secrets": "养护秘笈",
  "image_search_keyword": "{plant_chinese_name} 盆栽"
}}
""".strip()


if __name__ == "__main__":
    test_cases = ["琴叶榕", ""]

    for plant_chinese_name in test_cases:
        print("=" * 40)
        print(f"植物名称: {plant_chinese_name!r}")
        result = generate_plant_info_node({"plant_chinese_name": plant_chinese_name})
        print(f"生成结果: {result}")
