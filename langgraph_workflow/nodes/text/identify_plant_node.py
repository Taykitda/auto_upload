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
from langgraph_workflow.nodes.plant_info_utils import parse_json_content


def identify_plant_node(state: WorkflowAgentState) -> dict:
    """
    从用户输入中判断是否为真实存在的植物，并提取标准中文名称。
    若无法识别，返回「没有这植物」。
    """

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
        plant_chinese_name = str(result.get("plant_chinese_name", "")).strip()

        if not exists or not plant_chinese_name:
            return {
                "is_plant_found": False,
                "plant_chinese_name": "",
                "output": "没有这植物",
            }

        return {
            "is_plant_found": True,
            "plant_chinese_name": plant_chinese_name,
            "output": "",
        }
    except Exception:
        return {
            "is_plant_found": False,
            "plant_chinese_name": "",
            "output": "没有这植物",
        }


def _build_prompt(user_input: str) -> str:
    return f"""
你是一个植物识别助手。请根据用户输入，判断其是否指向一种真实存在的植物，并提取标准中文名称。

用户输入：
{user_input}

要求：
1. 只返回 JSON，不要返回 Markdown，不要解释。
2. 若用户输入是俗名、商品名、英文名、拉丁学名或模糊描述，请尽量识别为常见且真实存在的植物，并给出标准中文名。
3. 若输入不是植物、无法对应到任何真实植物、或是虚构名称，则 exists 设为 false。
4. plant_chinese_name 仅在 exists 为 true 时填写标准中文名，否则留空字符串。

JSON 格式：
{{
  "exists": true,
  "plant_chinese_name": "植物中文名称"
}}
""".strip()


if __name__ == "__main__":
    test_cases = [
        "琴叶榕",
        "Ficus lyrata",
        "今天天气不错",
        "",
    ]

    for user_input in test_cases:
        print("=" * 40)
        print(f"用户输入: {user_input!r}")
        result = identify_plant_node({"user_input": user_input})
        print(f"识别结果: {result}")
