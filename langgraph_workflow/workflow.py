import asyncio
import uuid

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, RunnableConfig

from common.config import Config
from common.output_graph_utils import output_pic_graph
from common.path_utils import get_file_path
from langgraph_workflow.agent_state import WorkflowAgentState
from langgraph_workflow.checkpointer import checkpointer_manager
from langgraph_workflow.nodes.excel.complete_plant_info_node import complete_plant_info_node
from langgraph_workflow.nodes.excel.load_next_plant_node import load_next_plant_node
from langgraph_workflow.nodes.excel.parse_plant_excel_node import parse_plant_excel_node
from langgraph_workflow.nodes.export_plant_excel_node import export_plant_excel_node
from langgraph_workflow.nodes.fetch_plant_image_node import fetch_plant_image_node
from langgraph_workflow.nodes.fill_plant_form_node import fill_plant_form_node
from langgraph_workflow.nodes.human_approval_node import human_approval_node
from langgraph_workflow.nodes.text.plant_intake_node import plant_intake_node

_conf = Config()


def _internal_runnable_config(thread_id: str) -> RunnableConfig:
    return RunnableConfig(configurable={"thread_id": thread_id})


def _has_error_output(state: WorkflowAgentState) -> bool:
    return bool((state.get("output") or "").strip())


def _is_awaiting_approval(state: dict) -> bool:
    return bool(state.get("__interrupt__"))


def _is_excel_mode(state: WorkflowAgentState) -> bool:
    return (state.get("input_mode") or "").strip().lower() == "excel"


def _has_more_plants(state: WorkflowAgentState) -> bool:
    plant_queue = state.get("plant_queue") or []
    current_index = state.get("current_plant_index") or 0
    return bool(plant_queue) and current_index + 1 < len(plant_queue)


def _requires_human_approval(state: WorkflowAgentState) -> bool:
    return state.get("require_human_approval", True) is not False


def _internal_state_to_response(state: dict, thread_id: str) -> dict:
    total_count = state.get("total_plant_count") or 0
    current_index = state.get("current_plant_index") or 0
    return {
        "thread_id": thread_id,
        "input_mode": state.get("input_mode") or "text",
        "is_plant_found": state.get("is_plant_found"),
        "plant_chinese_name": state.get("plant_chinese_name") or "",
        "plant_latin_name": state.get("plant_latin_name") or "",
        "plant_family": state.get("plant_family") or "",
        "light_requirement": state.get("light_requirement") or "",
        "pet_toxicity": state.get("pet_toxicity") or "",
        "cultivation_difficulty": state.get("cultivation_difficulty") or "",
        "water_requirement": state.get("water_requirement") or "",
        "plant_description": state.get("plant_description") or "",
        "care_secrets": state.get("care_secrets") or "",
        "image_search_keyword": state.get("image_search_keyword") or "",
        "plant_image_url": state.get("plant_image_url") or "",
        "plant_image_path_list": state.get("plant_image_path_list") or [],
        "is_fill_success": state.get("is_fill_success"),
        "is_human_approved": state.get("is_human_approved"),
        "awaiting_approval": _is_awaiting_approval(state),
        "excel_file_path": state.get("excel_file_path") or "",
        "total_plant_count": total_count,
        "current_plant_index": current_index,
        "current_plant_number": current_index + 1 if total_count else 0,
        "batch_completed_count": state.get("batch_completed_count") or 0,
        "require_human_approval": _requires_human_approval(state),
        "output": state.get("output") or "",
    }


def build_langgraph(checkpointer) -> CompiledStateGraph:
    graph_builder = StateGraph(WorkflowAgentState)

    graph_builder.add_node(parse_plant_excel_node.__name__, parse_plant_excel_node)
    graph_builder.add_node(complete_plant_info_node.__name__, complete_plant_info_node)
    graph_builder.add_node(plant_intake_node.__name__, plant_intake_node)
    graph_builder.add_node(fetch_plant_image_node.__name__, fetch_plant_image_node)
    graph_builder.add_node(human_approval_node.__name__, human_approval_node)
    graph_builder.add_node(fill_plant_form_node.__name__, fill_plant_form_node)
    graph_builder.add_node(export_plant_excel_node.__name__, export_plant_excel_node)
    graph_builder.add_node(load_next_plant_node.__name__, load_next_plant_node)

    def route_start(state: WorkflowAgentState):
        if _is_excel_mode(state):
            return parse_plant_excel_node.__name__
        return plant_intake_node.__name__

    def route_after_intake(state: WorkflowAgentState):
        if _has_error_output(state) or not state.get("is_plant_found"):
            return END
        return fetch_plant_image_node.__name__

    def route_after_parse(state: WorkflowAgentState):
        if _has_error_output(state) or not state.get("is_plant_found"):
            return END
        return complete_plant_info_node.__name__

    def route_after_complete(state: WorkflowAgentState):
        if _has_error_output(state):
            return END
        return fetch_plant_image_node.__name__

    def route_after_fetch(state: WorkflowAgentState):
        if _has_error_output(state):
            return END
        if not _requires_human_approval(state):
            return fill_plant_form_node.__name__
        return human_approval_node.__name__

    def route_after_approval(state: WorkflowAgentState):
        if _has_error_output(state):
            return END
        if state.get("is_human_approved"):
            return fill_plant_form_node.__name__
        return END

    def route_after_fill(state: WorkflowAgentState):
        if state.get("is_fill_success"):
            return export_plant_excel_node.__name__
        return END

    def route_after_export(state: WorkflowAgentState):
        if _is_excel_mode(state) and _has_more_plants(state):
            return load_next_plant_node.__name__
        return END

    graph_builder.add_conditional_edges(
        START,
        route_start,
        path_map=[parse_plant_excel_node.__name__, plant_intake_node.__name__],
    )
    graph_builder.add_conditional_edges(
        plant_intake_node.__name__,
        route_after_intake,
        path_map=[fetch_plant_image_node.__name__, END],
    )
    graph_builder.add_conditional_edges(
        parse_plant_excel_node.__name__,
        route_after_parse,
        path_map=[complete_plant_info_node.__name__, END],
    )
    graph_builder.add_conditional_edges(
        complete_plant_info_node.__name__,
        route_after_complete,
        path_map=[fetch_plant_image_node.__name__, END],
    )
    graph_builder.add_conditional_edges(
        fetch_plant_image_node.__name__,
        route_after_fetch,
        path_map=[human_approval_node.__name__, fill_plant_form_node.__name__, END],
    )
    graph_builder.add_conditional_edges(
        human_approval_node.__name__,
        route_after_approval,
        path_map=[fill_plant_form_node.__name__, END],
    )
    graph_builder.add_conditional_edges(
        fill_plant_form_node.__name__,
        route_after_fill,
        path_map=[export_plant_excel_node.__name__, END],
    )
    graph_builder.add_conditional_edges(
        export_plant_excel_node.__name__,
        route_after_export,
        path_map=[load_next_plant_node.__name__, END],
    )
    graph_builder.add_edge(load_next_plant_node.__name__, complete_plant_info_node.__name__)

    return graph_builder.compile(checkpointer=checkpointer)


graph = build_langgraph(checkpointer_manager.memory)


async def start_workflow(
    user_input: str,
    thread_id: str | None = None,
    image_source: str = "baidu",
) -> dict:
    """
    文本模式：识别并生成 -> 配图 -> 人工审核 -> 自动填报 -> 导出 Excel。
    """
    tid = thread_id or str(uuid.uuid4())
    config = _internal_runnable_config(tid)
    final_state = await asyncio.to_thread(
        graph.invoke,
        {
            "user_input": user_input,
            "input_mode": "text",
            "image_source": image_source or _conf.IMAGE_SOURCE or "baidu",
        },
        config,
    )
    return _internal_state_to_response(final_state, tid)


async def start_excel_workflow(
    source_excel_path: str,
    thread_id: str | None = None,
    image_source: str = "baidu",
    require_human_approval: bool = True,
) -> dict:
    """
    Excel 模式：解析表格 -> LLM 补全 -> 爬图 -> [人工审核] -> 自动填报 -> 导出 Excel（支持多条循环）。
    """
    tid = thread_id or str(uuid.uuid4())
    config = _internal_runnable_config(tid)
    final_state = await asyncio.to_thread(
        graph.invoke,
        {
            "user_input": "",
            "input_mode": "excel",
            "source_excel_path": source_excel_path,
            "image_source": image_source or _conf.IMAGE_SOURCE or "baidu",
            "require_human_approval": require_human_approval,
        },
        config,
    )
    return _internal_state_to_response(final_state, tid)


async def resume_workflow(
    thread_id: str,
    approved: bool,
    plant_edits: dict | None = None,
) -> dict:
    """人工审核通过后继续执行，或拒绝后结束工作流；可携带审核阶段修改的植物字段。"""
    config = _internal_runnable_config(thread_id)

    if approved and plant_edits:
        resume_value: bool | dict = {"approved": True, **plant_edits}
    else:
        resume_value = approved

    final_state = await asyncio.to_thread(
        graph.invoke,
        Command(resume=resume_value),
        config,
    )
    return _internal_state_to_response(final_state, thread_id)


async def run_workflow(
    user_input: str,
    image_source: str = "baidu",
) -> dict:
    """兼容旧接口，等同 start_workflow。"""
    return await start_workflow(user_input, image_source=image_source)


if __name__ == "__main__":
    output_pic_graph(
        build_langgraph(checkpointer=None),
        get_file_path("langgraph_workflow/graph.jpg"),
    )

    async def _demo():
        print("=== 运行植物百科工作流 ===")
        result = await start_workflow("琴叶榕")
        print(result)

    try:
        asyncio.run(_demo())
    finally:
        checkpointer_manager.close()
