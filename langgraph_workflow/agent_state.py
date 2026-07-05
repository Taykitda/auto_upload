from typing import List, TypedDict

from typing_extensions import NotRequired


class WorkflowAgentState(TypedDict):
    # 用户输入
    user_input: str

    # 是否识别到有效植物
    is_plant_found: bool

    # 植物中文名称
    plant_chinese_name: str
    # 拉丁名
    plant_latin_name: str
    # 科别归类
    plant_family: str
    # 光度要求
    light_requirement: str
    # 宠物毒性
    pet_toxicity: str
    # 栽培难度等级
    cultivation_difficulty: str
    # 水分需求规律
    water_requirement: str
    # 植物历史履历与养护偏好详细描述
    plant_description: str
    # 养护秘笈
    care_secrets: str

    # 配图来源：ai | baidu
    image_source: str
    # 图片搜索关键词
    image_search_keyword: str
    # 植物缩略图链接
    plant_image_url: str
    # 图片本地路径列表
    plant_image_path_list: List[str]

    # 输出的内容
    output: str
    # 填表成功
    is_fill_success: bool
    # Excel 记录文件路径
    excel_file_path: str

    # 输入模式：text | excel
    input_mode: NotRequired[str]
    # 上传的 Excel 源文件路径
    source_excel_path: NotRequired[str]
    # Excel 批量待处理队列
    plant_queue: NotRequired[List[dict]]
    # 当前处理索引（从 0 开始）
    current_plant_index: NotRequired[int]
    # 批量总数
    total_plant_count: NotRequired[int]
    # 已完成并成功写入记录表的数量
    batch_completed_count: NotRequired[int]

    # 是否启用人工审核（由前端/调用方传入）
    require_human_approval: NotRequired[bool]
    # 人工是否批准继续（审核节点 resume 后写入）
    is_human_approved: NotRequired[bool]
