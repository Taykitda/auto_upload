import os
import sys

if __name__ == "__main__":
    project_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    )
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

from common.plant_excel_utils import parse_plant_rows_from_excel
from langgraph_workflow.agent_state import WorkflowAgentState


def _apply_plant_to_state(plant: dict[str, str]) -> dict:
    return {
        "user_input": plant.get("user_input") or plant.get("plant_chinese_name") or "",
        "is_plant_found": True,
        "plant_chinese_name": plant.get("plant_chinese_name") or "",
        "plant_latin_name": plant.get("plant_latin_name") or "",
        "plant_family": plant.get("plant_family") or "",
        "light_requirement": plant.get("light_requirement") or "",
        "pet_toxicity": plant.get("pet_toxicity") or "",
        "cultivation_difficulty": plant.get("cultivation_difficulty") or "",
        "water_requirement": plant.get("water_requirement") or "",
        "plant_description": plant.get("plant_description") or "",
        "care_secrets": plant.get("care_secrets") or "",
        "image_search_keyword": plant.get("image_search_keyword") or "",
        "plant_image_url": "",
        "plant_image_path_list": [],
        "is_fill_success": False,
        "is_human_approved": False,
        "output": "",
    }


def parse_plant_excel_node(state: WorkflowAgentState) -> dict:
    """从上传的 Excel 提取植物信息，后续由大模型补全缺失字段。"""

    excel_path = (state.get("source_excel_path") or "").strip()
    if not excel_path or not os.path.exists(excel_path):
        return {
            "is_plant_found": False,
            "output": "Excel 文件不存在或路径无效",
        }

    try:
        plant_queue = parse_plant_rows_from_excel(excel_path)
    except Exception as exc:
        return {
            "is_plant_found": False,
            "output": f"Excel 解析失败: {exc}",
        }

    first_plant = plant_queue[0]
    return {
        "input_mode": "excel",
        "source_excel_path": excel_path,
        "plant_queue": plant_queue,
        "current_plant_index": 0,
        "total_plant_count": len(plant_queue),
        "batch_completed_count": 0,
        **_apply_plant_to_state(first_plant),
    }


if __name__ == "__main__":
    from common.path_utils import get_file_path

    demo_state: WorkflowAgentState = {
        "source_excel_path": get_file_path("excel/plant_botany_records.xlsx"),
        "user_input": "",
        "is_plant_found": False,
        "plant_chinese_name": "",
        "plant_latin_name": "",
        "plant_family": "",
        "light_requirement": "",
        "pet_toxicity": "",
        "cultivation_difficulty": "",
        "water_requirement": "",
        "plant_description": "",
        "care_secrets": "",
        "image_source": "baidu",
        "image_search_keyword": "",
        "plant_image_url": "",
        "plant_image_path_list": [],
        "output": "",
        "is_fill_success": False,
        "excel_file_path": "",
    }
    print(parse_plant_excel_node(demo_state))
