from langgraph.types import interrupt

from langgraph_workflow.agent_state import WorkflowAgentState

_APPROVE_VALUES = {"批准", "approve", "yes", "true", "1"}

EDITABLE_PLANT_FIELDS = (
    "plant_chinese_name",
    "plant_latin_name",
    "plant_family",
    "light_requirement",
    "pet_toxicity",
    "cultivation_difficulty",
    "water_requirement",
    "plant_description",
    "care_secrets",
)


def _is_approved(decision) -> bool:
    if isinstance(decision, dict):
        approved = decision.get("approved")
        if approved is False:
            return False
        if approved is True:
            return True
        return str(approved).strip().lower() in _APPROVE_VALUES
    return decision is True or str(decision).strip().lower() in _APPROVE_VALUES


def _extract_plant_updates(decision: dict) -> dict:
    updates: dict = {}
    for field in EDITABLE_PLANT_FIELDS:
        if field not in decision:
            continue
        value = decision.get(field)
        if value is None:
            continue
        updates[field] = str(value).strip()

    plant_name = updates.get("plant_chinese_name")
    if plant_name:
        updates["image_search_keyword"] = plant_name
    return updates


def human_approval_node(state: WorkflowAgentState) -> dict:
    """人工审核植物百科信息，批准后才继续自动填报后台。"""

    decision = interrupt(
        {
            "message": "请在前端核对并修改植物百科信息与配图，确认后再提交至后台。",
            "plant_chinese_name": state.get("plant_chinese_name"),
            "plant_latin_name": state.get("plant_latin_name"),
            "plant_family": state.get("plant_family"),
            "light_requirement": state.get("light_requirement"),
            "pet_toxicity": state.get("pet_toxicity"),
            "cultivation_difficulty": state.get("cultivation_difficulty"),
            "water_requirement": state.get("water_requirement"),
            "plant_description": state.get("plant_description"),
            "care_secrets": state.get("care_secrets"),
            "plant_image_path_list": state.get("plant_image_path_list"),
        }
    )

    if not _is_approved(decision):
        return {
            "is_human_approved": False,
            "output": "人工审核未通过，已取消填报",
        }

    result = {
        "is_human_approved": True,
        "output": "",
    }
    if isinstance(decision, dict):
        result.update(_extract_plant_updates(decision))
    return result
