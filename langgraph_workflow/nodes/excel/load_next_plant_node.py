import os
import sys

if __name__ == "__main__":
    project_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    )
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

from langgraph_workflow.agent_state import WorkflowAgentState
from langgraph_workflow.nodes.excel.parse_plant_excel_node import _apply_plant_to_state


def load_next_plant_node(state: WorkflowAgentState) -> dict:
    """批量模式下加载下一条 Excel 植物记录。"""

    plant_queue = state.get("plant_queue") or []
    next_index = (state.get("current_plant_index") or 0) + 1

    if next_index >= len(plant_queue):
        return {
            "current_plant_index": next_index,
            "output": "",
        }

    next_plant = plant_queue[next_index]
    return {
        "current_plant_index": next_index,
        "is_human_approved": False,
        **_apply_plant_to_state(next_plant),
    }
