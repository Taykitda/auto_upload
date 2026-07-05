import asyncio
import os
import re
import sys

if __name__ == "__main__":
    project_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

from playwright.async_api import Locator, Page, async_playwright

from common.config import Config
from common.path_utils import get_file_path
from langgraph_workflow.agent_state import WorkflowAgentState

conf = Config()

_shared_uploader: "BotanyAdminUploader | None" = None

LIGHT_VALUE_MAP = {
    "强向阳直射": "direct",
    "明亮散射光": "diffuse",
    "喜阴耐暗": "low",
}

PET_TOXICITY_VALUE_MAP = {
    "宠物友好型": "safe",
    "家有萌宠禁区": "toxic",
}

DIFFICULTY_VALUE_MAP = {
    "新手推荐": "easy",
    "中级挑战": "medium",
    "骨灰磨炼": "hard",
    "中等难度": "medium",
    "高阶养护": "hard",
}

DIFFICULTY_OPTION_LABELS = {
    "新手推荐": "新手推荐 (⭐)",
    "中级挑战": "中级挑战 (⭐⭐)",
    "骨灰磨炼": "骨灰磨炼 (⭐⭐⭐)",
    "中等难度": "中级挑战 (⭐⭐)",
    "高阶养护": "骨灰磨炼 (⭐⭐⭐)",
}


class BotanyAdminUploader:
    def __init__(self, headless: bool = False):
        self.admin_url = conf.ADMIN_URL
        self.cookie_path = get_file_path("cookie/botany_admin_state.json")
        os.makedirs(os.path.dirname(self.cookie_path), exist_ok=True)
        self.headless = headless
        self.playwright = None
        self.browser = None
        self.context = None
        self.page: Page | None = None
        self.form: Locator | None = None

    async def launch(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=self.headless)
        if os.path.exists(self.cookie_path):
            self.context = await self.browser.new_context(storage_state=self.cookie_path)
        else:
            self.context = await self.browser.new_context()
        self.page = await self.context.new_page()
        await self.page.goto(self.admin_url, wait_until="domcontentloaded", timeout=60000)

    async def close(self):
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()

    async def wait_seconds(self, seconds: float):
        await self.page.wait_for_timeout(int(seconds * 1000))

    async def save_login_state(self):
        await self.context.storage_state(path=self.cookie_path)

    async def is_on_login_page(self, timeout_ms: int = 3000) -> bool:
        login_button = self.page.get_by_role("button", name="建立安全连接")
        try:
            await login_button.wait_for(state="visible", timeout=timeout_ms)
            return True
        except Exception:
            return False

    async def wait_for_manual_login(self, max_rounds: int = 100, wait_seconds: int = 10):
        for _ in range(max_rounds):
            if await self.is_on_login_page():
                print("当前为登录页，请在浏览器中手动登录...")
                await self.wait_seconds(wait_seconds)
            else:
                print("已进入后台管理页面")
                return

    async def open_add_plant_modal(self):
        await self.page.get_by_role("button", name="全网业务数据中心").click()
        wiki_btn = self.page.get_by_role("button", name=re.compile(r"科普智慧百科"))
        await wiki_btn.wait_for(state="visible", timeout=10000)
        await wiki_btn.click()
        add_btn = self.page.get_by_role("button", name="新增百科植物")
        await add_btn.wait_for(state="visible", timeout=10000)
        await add_btn.click()
        await self.page.get_by_role("heading", name="新增科普百科植物").wait_for(
            state="visible", timeout=15000
        )
        self.form = self.page.locator("form").filter(
            has=self.page.get_by_role("button", name="提交并录入百科库")
        )
        await self.form.wait_for(state="visible", timeout=15000)
        await self.form.get_by_placeholder("例如：琴叶榕").wait_for(
            state="visible", timeout=15000
        )

    async def fill_input_by_placeholder(self, placeholder: str, value: str):
        if not value:
            return
        field = self.form.get_by_placeholder(placeholder, exact=False)
        await field.wait_for(state="visible", timeout=15000)
        await field.click()
        await field.fill(value)

    async def select_nth(self, index: int, option_label: str, fallback_value: str = ""):
        field = self.form.locator("select").nth(index)
        await field.wait_for(state="visible", timeout=15000)
        try:
            await field.select_option(label=option_label)
        except Exception:
            if fallback_value:
                await field.select_option(value=fallback_value)

    async def fill_form(self, state: WorkflowAgentState):
        await self.fill_input_by_placeholder("例如：琴叶榕", state["plant_chinese_name"])
        await self.fill_input_by_placeholder("例如：Ficus lyrata", state["plant_latin_name"])
        await self.fill_input_by_placeholder("如：天南星科", state["plant_family"])

        light = (state.get("light_requirement") or "明亮散射光").strip()
        await self.select_nth(
            0,
            option_label=light,
            fallback_value=LIGHT_VALUE_MAP.get(light, "diffuse"),
        )

        pet_toxicity = (state.get("pet_toxicity") or "宠物友好型").strip()
        await self.select_nth(
            1,
            option_label=pet_toxicity,
            fallback_value=PET_TOXICITY_VALUE_MAP.get(pet_toxicity, "safe"),
        )

        difficulty = (state.get("cultivation_difficulty") or "新手推荐").strip()
        await self.select_nth(
            2,
            option_label=DIFFICULTY_OPTION_LABELS.get(difficulty, "新手推荐 (⭐)"),
            fallback_value=DIFFICULTY_VALUE_MAP.get(difficulty, "easy"),
        )

        await self.fill_input_by_placeholder("见干见湿", state["water_requirement"])

        textareas = self.form.locator("textarea")
        await textareas.nth(0).wait_for(state="visible", timeout=15000)
        await textareas.nth(0).click()
        await textareas.nth(0).fill(state["plant_description"])
        await textareas.nth(1).click()
        await textareas.nth(1).fill(state["care_secrets"])

    async def upload_thumbnail(self, state: WorkflowAgentState):
        image_path = _resolve_image_path(state)
        if image_path:
            file_input = self.form.locator('input[type="file"][accept="image/*"]')
            await file_input.wait_for(state="attached", timeout=15000)
            await file_input.set_input_files(image_path)
            print(f"已选择本地图片: {image_path}")

            uploading_btn = self.form.get_by_role("button", name="上传中...")
            try:
                await uploading_btn.wait_for(state="visible", timeout=3000)
                await uploading_btn.wait_for(state="hidden", timeout=45000)
            except Exception:
                await self.wait_seconds(1.5)

            thumb_input = self.form.get_by_placeholder("https", exact=False)
            preview = self.form.locator("img[alt='Upload preview']")
            for _ in range(20):
                current_value = await thumb_input.input_value()
                if current_value.strip():
                    print(f"缩略图已上传: {current_value}")
                    return
                if await preview.count() > 0 and await preview.first.is_visible():
                    print("缩略图预览已显示")
                    return
                await self.wait_seconds(0.5)

            raise RuntimeError("图片上传后未检测到缩略图链接或预览")
            return

        image_url = (state.get("plant_image_url") or "").strip()
        if image_url:
            await self.fill_input_by_placeholder("https", image_url)
            return

        raise RuntimeError("缺少可上传的本地图片或图片直链")

    async def submit_form(self):
        submit_btn = self.form.get_by_role("button", name="提交并录入百科库")
        await submit_btn.wait_for(state="visible", timeout=15000)
        await submit_btn.click()
        await self.page.get_by_role("heading", name="新增科普百科植物").wait_for(
            state="hidden", timeout=30000
        )
        print("表单提交成功")


def _resolve_image_path(state: WorkflowAgentState) -> str:
    for path in state.get("plant_image_path_list") or []:
        abs_path = path if os.path.isabs(path) else get_file_path(path)
        if os.path.exists(abs_path):
            return abs_path
    return ""


def _validate_fill_state(state: WorkflowAgentState) -> str | None:
    required_fields = {
        "plant_chinese_name": "植物中文名称",
        "plant_latin_name": "拉学名",
        "plant_family": "科别归类",
        "water_requirement": "水分需求规律",
        "plant_description": "植物历史履历与养护偏好详细描述",
        "care_secrets": "养护秘笈",
    }
    missing = [
        label
        for key, label in required_fields.items()
        if not str(state.get(key, "")).strip()
    ]
    if missing:
        return f"缺少必填字段: {', '.join(missing)}"

    if not _resolve_image_path(state) and not (state.get("plant_image_url") or "").strip():
        return "缺少植物缩略图，请先爬取图片或提供图片链接"

    return None


def _should_keep_browser(state: WorkflowAgentState) -> bool:
    if (state.get("input_mode") or "").strip().lower() != "excel":
        return False
    plant_queue = state.get("plant_queue") or []
    current_index = state.get("current_plant_index") or 0
    return current_index + 1 < len(plant_queue)


async def _close_shared_browser() -> None:
    global _shared_uploader
    if _shared_uploader is None:
        return
    try:
        await _shared_uploader.close()
    except Exception:
        pass
    _shared_uploader = None


async def _auto_fill_botany_admin(state: WorkflowAgentState, headless: bool = False) -> bool:
    global _shared_uploader
    keep_browser = _should_keep_browser(state)
    uploader = _shared_uploader

    try:
        if uploader is None:
            uploader = BotanyAdminUploader(headless=headless)
            await uploader.launch()
            await uploader.wait_for_manual_login()
            await uploader.save_login_state()
            _shared_uploader = uploader

        await uploader.open_add_plant_modal()
        await uploader.fill_form(state)
        await uploader.upload_thumbnail(state)
        await uploader.submit_form()
        await uploader.save_login_state()

        if not keep_browser:
            await _close_shared_browser()
        return True
    except Exception as exc:
        print(f"自动填报失败: {exc}")
        await _close_shared_browser()
        return False


def fill_plant_form_node(state: WorkflowAgentState) -> dict:
    """使用 Playwright 打开后台，填写并提交「新增科普百科植物」表单。"""

    error = _validate_fill_state(state)
    if error:
        return {
            "is_fill_success": False,
            "output": error,
        }

    is_success = asyncio.run(
        _auto_fill_botany_admin(state, headless=conf.PLAYWRIGHT_HEADLESS)
    )
    if is_success:
        return {
            "is_fill_success": True,
            "output": "",
        }

    return {
        "is_fill_success": False,
        "output": "后台百科植物填报失败",
    }


if __name__ == "__main__":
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
        "plant_description": "琴叶榕原产于非洲西部，是桑科榕属常绿乔木，叶片宽大呈提琴形，是热门室内观叶植物。",
        "care_secrets": "养护时注意避免长期积水，保持明亮散射光，冬季减少浇水并避免冷风直吹。",
        "image_source": "baidu",
        "image_search_keyword": "琴叶榕 盆栽",
        "plant_image_url": "",
        "plant_image_path_list": [],
        "output": "",
        "is_fill_success": False,
        "excel_file_path": "",
    }

    picture_dir = get_file_path("picture")
    if os.path.isdir(picture_dir):
        images = sorted(
            [
                os.path.join(picture_dir, name)
                for name in os.listdir(picture_dir)
                if name.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))
            ]
        )
        if images:
            demo_state["plant_image_path_list"] = [images[-1]]

    print("=" * 40)
    print("测试填报参数:")
    print(f"  植物: {demo_state['plant_chinese_name']}")
    print(f"  图片: {demo_state['plant_image_path_list']}")
    result = fill_plant_form_node(demo_state)
    print(f"填报结果: {result}")
