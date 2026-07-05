import os
import re
import sys
from datetime import datetime

if __name__ == "__main__":
    project_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

import dashscope
import requests
from dashscope import MultiModalConversation

from common.baidu_image_utils import download_remote_image as download_baidu_image
from common.baidu_image_utils import search_baidu_image_urls
from common.config import Config
from common.path_utils import get_file_path
from langgraph_workflow.agent_state import WorkflowAgentState

_conf = Config()
PICTURE_DIR = "picture"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
}

DEFAULT_NEGATIVE_PROMPT = (
    "低分辨率，低画质，肢体畸形，手指畸形，画面过饱和，蜡像感，人脸无细节，"
    "过度光滑，画面具有AI感。构图混乱。文字模糊，扭曲。"
)

dashscope.base_http_api_url = "https://dashscope.aliyuncs.com/api/v1"


def fetch_plant_image_node(state: WorkflowAgentState) -> dict:
    """根据植物信息生成或爬取配图，并保存到 picture 目录。"""
    source = (state.get("image_source") or _conf.IMAGE_SOURCE or "ai").strip().lower()
    if source == "baidu":
        return _fetch_baidu_image(state)
    return _fetch_ai_image(state)


def _extract_image_url(response) -> str | None:
    try:
        output = response.output
        if not output:
            return None
        choices = output.get("choices") or []
        if not choices:
            return None
        content = choices[0].get("message", {}).get("content") or []
        for item in content:
            if isinstance(item, dict) and item.get("image"):
                return item["image"]
        return None
    except (AttributeError, IndexError, KeyError, TypeError):
        return None


def _download_remote_image(url: str, save_path: str) -> bool:
    try:
        dir_name = os.path.dirname(os.path.abspath(save_path))
        if dir_name:
            os.makedirs(dir_name, exist_ok=True)
        resp = requests.get(url, headers=HEADERS, timeout=60)
        resp.raise_for_status()
        with open(save_path, "wb") as file:
            file.write(resp.content)
        return True
    except (OSError, requests.RequestException):
        return False


def _generate_plant_image_prompt(state: WorkflowAgentState) -> str:
    plant_name = (state.get("plant_chinese_name") or state.get("user_input") or "").strip()
    keyword = (state.get("image_search_keyword") or "").strip()
    subject = plant_name or keyword or "观叶植物"

    return (
        f"高质量室内{subject}盆栽摄影，叶片清晰、色彩自然，"
        f"简洁明亮背景，适合植物百科配图，无文字。"
    )


def _build_save_path(plant_name: str, ext: str = "png") -> str:
    out_dir = get_file_path(PICTURE_DIR)
    os.makedirs(out_dir, exist_ok=True)
    prefix = datetime.now().strftime("%Y%m%d%H%M%S")
    safe_name = _safe_filename(plant_name)
    return os.path.join(out_dir, f"{prefix}_{safe_name}_1.{ext}")


def generate_and_download_image(
    prompt: str,
    save_path: str,
    *,
    api_key: str | None = None,
    model: str | None = None,
    size: str | None = None,
    negative_prompt: str = DEFAULT_NEGATIVE_PROMPT,
    prompt_extend: bool | None = None,
) -> tuple[bool, str | None]:
    messages = [{"role": "user", "content": [{"text": prompt}]}]

    response = MultiModalConversation.call(
        api_key=api_key or _conf.BAILIAN_API_KEY,
        model=model or _conf.IMAGE_MODEL,
        messages=messages,
        result_format="message",
        stream=False,
        watermark=False,
        prompt_extend=_conf.IMAGE_PROMPT_EXTEND if prompt_extend is None else prompt_extend,
        negative_prompt=negative_prompt,
        size=size or _conf.IMAGE_SIZE,
    )

    if response.status_code != 200:
        return False, None

    image_url = _extract_image_url(response)
    if not image_url:
        return False, None

    return _download_remote_image(image_url, save_path), image_url


def _fetch_ai_image(state: WorkflowAgentState) -> dict:
    plant_name = (state.get("plant_chinese_name") or state.get("user_input") or "").strip()
    if not plant_name and not (state.get("image_search_keyword") or "").strip():
        return {
            "output": "缺少植物名称或图片关键词，无法生成植物图片",
            "plant_image_url": "",
            "plant_image_path_list": [],
        }

    if not _conf.BAILIAN_API_KEY:
        return {
            "output": "未配置 BAILIAN_API_KEY，无法调用百炼生图",
            "plant_image_url": "",
            "plant_image_path_list": [],
        }

    try:
        prompt = _generate_plant_image_prompt(state)
        save_path = _build_save_path(plant_name or "plant", ext="png")
        ok, image_url = generate_and_download_image(prompt, save_path)
        if not ok:
            return {
                "output": "百炼生图失败或图片下载失败",
                "plant_image_url": image_url or "",
                "plant_image_path_list": [],
            }

        print(f"图片生成成功: {save_path}")
        return {
            "image_source": "ai",
            "plant_image_url": image_url or "",
            "plant_image_path_list": [save_path],
            "output": "",
        }
    except Exception as exc:
        return {
            "output": f"百炼生图失败: {exc}",
            "plant_image_url": "",
            "plant_image_path_list": [],
        }


def _fetch_baidu_image(state: WorkflowAgentState) -> dict:
    plant_chinese_name = (state.get("plant_chinese_name") or "").strip()
    keyword = (
        state.get("image_search_keyword") or plant_chinese_name or state.get("user_input") or ""
    ).strip()

    if not keyword:
        return {
            "output": "缺少图片搜索关键词，无法下载植物图片",
            "plant_image_url": "",
            "plant_image_path_list": [],
        }

    try:
        urls = search_baidu_image_urls(keyword, max_count=4)
        if not urls:
            return {
                "output": f"未搜索到相关图片: {keyword}",
                "plant_image_url": "",
                "plant_image_path_list": [],
            }

        safe_name = _safe_filename(plant_chinese_name or keyword)
        save_path = _build_save_path(safe_name, ext="jpg")
        for url in urls:
            if download_baidu_image(url, save_path):
                print("图片下载成功：", save_path)
                return {
                    "image_source": "baidu",
                    "plant_image_url": url,
                    "plant_image_path_list": [save_path],
                    "output": "",
                }

        return {
            "output": f"图片下载失败: {urls[0]}",
            "plant_image_url": urls[0],
            "plant_image_path_list": [],
        }
    except Exception as exc:
        return {
            "output": f"爬取植物图片失败: {exc}",
            "plant_image_url": "",
            "plant_image_path_list": [],
        }


def _safe_filename(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|\r\n]+', "_", name)[:20] or "plant"


if __name__ == "__main__":
    demo_state: WorkflowAgentState = {
        "user_input": "琴叶榕",
        "plant_chinese_name": "琴叶榕",
        "plant_latin_name": "Ficus lyrata",
        "plant_family": "桑科",
        "plant_description": "琴叶榕叶片宽大呈提琴形，是热门室内观叶植物。",
        "image_search_keyword": "琴叶榕",
        "image_source": "ai",
        "plant_image_url": "",
        "plant_image_path_list": [],
        "output": "",
    }

    print("=" * 40)
    print(f"测试参数: {demo_state}")
    result = fetch_plant_image_node(demo_state)
    print(f"配图结果: {result}")
