import os

from dotenv import load_dotenv

from common.path_utils import get_file_path

# load_dotenv(r"D:\my_duyi_project_dir\my_env\wuhan3/.env")
load_dotenv(get_file_path(".env"))

class Config:
    def __init__(self):
        self.MODEL_API_KEY = os.getenv("MODEL_API_KEY")
        self.MODEL_BASE_URL = os.getenv("MODEL_BASE_URL")
        self.MODEL_NAME = os.getenv("MODEL_NAME")

        self.BAILIAN_API_KEY = os.getenv("BAILIAN_API_KEY")

        # 配图来源：ai（百炼生图）| baidu（百度图片下载）
        self.IMAGE_SOURCE = os.getenv("IMAGE_SOURCE", "ai").strip().lower()
        self.IMAGE_MODEL = os.getenv("IMAGE_MODEL", "qwen-image-2.0-pro").strip()
        self.IMAGE_SIZE = os.getenv("IMAGE_SIZE", "1024*1024").strip()
        self.IMAGE_PROMPT_EXTEND = os.getenv(
            "IMAGE_PROMPT_EXTEND", "false"
        ).strip().lower() in {"1", "true", "yes", "on"}

        # 后台管理地址
        self.ADMIN_URL = os.getenv(
            "ADMIN_URL", "http://192.168.22.136:3000/houtaiadmin"
        ).strip()

        # Excel 导出目录与文件名（多次填报会追加到同一文件）
        self.EXCEL_DIR = os.getenv("EXCEL_DIR", "excel").strip()
        self.EXCEL_FILENAME = os.getenv(
            "EXCEL_FILENAME", "plant_botany_records.xlsx"
        ).strip()

        # Playwright 无头模式（true=不显示浏览器窗口）
        self.PLAYWRIGHT_HEADLESS = os.getenv(
            "PLAYWRIGHT_HEADLESS", "true"
        ).strip().lower() in {"1", "true", "yes", "on"}

if __name__ == "__main__":
    config = Config()
    print(config.MODEL_BASE_URL)
    print(config.MODEL_NAME)