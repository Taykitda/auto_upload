import os
import sys

if __name__ == "__main__":
    project_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

from common.plant_excel_utils import append_plant_record_to_excel, excel_records_path
from langgraph_workflow.agent_state import WorkflowAgentState


def export_plant_excel_node(state: WorkflowAgentState) -> dict:
    """后台填报成功后，将植物信息追加写入 Excel 表格。"""

    if not state.get("is_fill_success"):
        return {
            "excel_file_path": state.get("excel_file_path") or excel_records_path(),
        }

    try:
        excel_path = append_plant_record_to_excel(state)
        batch_completed = (state.get("batch_completed_count") or 0) + 1
        return {
            "excel_file_path": excel_path,
            "batch_completed_count": batch_completed,
        }
    except Exception as exc:
        print(f"Excel 导出失败: {exc}")
        return {
            "excel_file_path": state.get("excel_file_path") or excel_records_path(),
        }


if __name__ == "__main__":
    from common.path_utils import get_file_path

    demo_state: WorkflowAgentState = {
        "user_input": "琴叶榕",
        "is_plant_found": True,
        "plant_chinese_name": "琴叶榕",
        "plant_latin_name": "Ficus lyrata",
        "plant_family": "桑科",
        "light_requirement": "明亮散射光",
        "pet_toxicity": "家有萌宠禁区",
        "cultivation_difficulty": "新手推荐",
        "water_requirement": "见干见湿，避免积水",
        "plant_description": "琴叶榕原产于非洲西部，是桑科榕属常绿乔木。",
        "care_secrets": "避免长期积水，保持明亮散射光。",
        "image_source": "baidu",
        "image_search_keyword": "琴叶榕 盆栽",
        "plant_image_url": "",
        "plant_image_path_list": [get_file_path("picture/demo.jpg")],
        "output": "",
        "is_fill_success": True,
        "excel_file_path": "",
    }
    print(export_plant_excel_node(demo_state))
