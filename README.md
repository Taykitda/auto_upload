# 植物百科自动上传系统

基于 **LangGraph + FastAPI + Playwright** 的植物百科信息自动化流水线。支持文本输入或 Excel 批量导入，自动识别植物、生成百科字段、AI 配图、人工审核（可选跳过），并填报至 MicroNature 后台，同时写入 Excel 记录表。

---

## 功能特性

- **文本模式**：输入植物名称 → LLM 识别 → 生成百科信息 → AI 配图 → 人工审核（可编辑）→ 自动填报后台
- **Excel 批量模式**：上传表格直接读取植物信息，跳过 LLM 生成，逐条爬图 / 生图并填报
- **跳过人工审核**：批量模式下可开启开关，全自动连续填报
- **AI 配图**：默认使用阿里云百炼 `qwen-image-2.0-pro` 生图（可切换百度图片爬取）
- **Excel 记录**：每次成功填报后追加写入 `excel/plant_botany_records.xlsx`
- **Web 界面**：深色主题前端，步骤进度、审核编辑、批量进度展示

---

## 技术栈

| 类别 | 技术 |
|------|------|
| 工作流 | LangGraph |
| 大模型 | LangChain OpenAI 兼容接口 |
| 生图 | DashScope（百炼） |
| 后端 | FastAPI + Uvicorn |
| 浏览器自动化 | Playwright |
| Excel | openpyxl |
| 前端 | 原生 HTML / CSS / JavaScript |

---

## 项目结构

```
auto_upload_botany_info/
├── app/
│   ├── server.py              # FastAPI 入口
│   └── static/                # 前端页面
│       ├── index.html
│       ├── css/style.css
│       └── js/app.js
├── langgraph_workflow/
│   ├── workflow.py            # 工作流编排
│   ├── agent_state.py         # 状态定义
│   ├── checkpointer.py        # 检查点（MemorySaver）
│   └── nodes/                 # 工作流节点
│       ├── plant_info_utils.py    # 百科字段校验（公共）
│       ├── fetch_plant_image_node.py
│       ├── human_approval_node.py
│       ├── fill_plant_form_node.py
│       ├── export_plant_excel_node.py
│       ├── text/                  # 文本输入流程
│       │   ├── identify_plant_node.py
│       │   └── generate_plant_info_node.py
│       └── excel/                 # Excel 批量流程
│           ├── parse_plant_excel_node.py
│           ├── complete_plant_info_node.py
│           └── load_next_plant_node.py
├── common/
│   ├── config.py              # 环境变量配置
│   ├── llm.py                 # LLM 客户端
│   └── plant_excel_utils.py   # Excel 读写工具
├── excel/                     # 填报记录表目录
├── picture/                   # 植物配图保存目录
├── uploads/                   # 上传的 Excel 临时目录
├── cookie/                    # 后台登录 Cookie（本地，勿提交）
├── requirements.txt
└── README.md
```

---

## 工作流说明

### 文本输入模式

```
识别植物 → 生成百科 → 爬取/生图 → 人工审核 → 自动填报 → 写入 Excel
```

### Excel 批量模式

```
解析表格 → LLM 补全缺失字段 → 爬取/生图 → [人工审核] → 自动填报 → 写入 Excel → 下一条循环
```

> 开启「跳过人工审核」后，爬图完成后直接进入自动填报。

```mermaid
flowchart LR
    A[输入] --> B{模式}
    B -->|文本| C[识别植物]
    B -->|Excel| D[解析表格]
    C --> E[生成百科]
    E --> F[配图]
    D --> F
    F --> G{需审核?}
    G -->|是| H[人工审核]
    G -->|否| I[自动填报]
    H --> I
    I --> J[写入 Excel]
    J --> K{还有下一条?}
    K -->|是| F
    K -->|否| L[完成]
```

---

## 环境要求

- Python 3.10+
- Chromium（Playwright 自动安装）
- 可访问的大模型 API
- 阿里云百炼 API Key（AI 配图）
- 可访问的 MicroNature 后台地址

---

## 快速开始

### 1. 克隆项目

```bash
git clone <你的 Gitee 仓库地址>
cd auto_upload_botany_info
```

### 2. 创建虚拟环境并安装依赖

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Linux / macOS
source venv/bin/activate

pip install -r requirements.txt
playwright install chromium
```

### 3. 配置环境变量

在项目根目录创建 `.env` 文件：

```env
# 大模型（OpenAI 兼容接口）
MODEL_API_KEY=your_api_key
MODEL_BASE_URL=https://your-llm-endpoint/v1
MODEL_NAME=your_model_name

# 百炼生图
BAILIAN_API_KEY=your_bailian_api_key

# 配图来源：ai（百炼生图）| baidu（百度图片爬取）
IMAGE_SOURCE=ai
IMAGE_MODEL=qwen-image-2.0-pro
IMAGE_SIZE=2048*2048

# 后台管理地址
ADMIN_URL=http://192.168.22.136:3000/houtaiadmin

# Playwright 无头模式（true=不显示浏览器，false=显示浏览器便于调试）
PLAYWRIGHT_HEADLESS=true

# Excel 记录（可选）
EXCEL_DIR=excel
EXCEL_FILENAME=plant_botany_records.xlsx
```

> `.env` 已在 `.gitignore` 中，请勿提交到 Gitee。

### 4. 启动服务

```bash
python app/server.py
```

浏览器访问：**http://127.0.0.1:8008**

API 文档：**http://127.0.0.1:8008/docs**

---

## 使用说明

### 文本输入

1. 选择 **「文本输入」** 标签
2. 输入植物名称（如：琴叶榕、龟背竹）
3. 点击 **「开始生成百科」**
4. 等待生成与配图完成后，在审核页 **核对并可修改** 各字段
5. 点击 **「确认提交至后台」**

### Excel 批量导入

1. 选择 **「Excel 批量」** 标签
2. 上传 `.xlsx` 文件（需包含 **「植物中文名」** 列）
3. 可选：开启 **「跳过人工审核」** 全自动填报
4. 点击 **「开始批量处理」**

#### Excel 导入模板（10 列）

上传表格可使用以下列（与截图模板一致，**不含**填报时间、后台填报结果）：

| 列名 | 说明 |
|------|------|
| 用户输入 | 可选，默认同植物中文名 |
| 植物中文名 | **必填** |
| 拉丁名 | 可选，空白时由大模型补全 |
| 科别归类 | 可选 |
| 光照要求 | 可选，非标准描述会由大模型改写为后台选项 |
| 宠物毒性 | 可选 |
| 栽培难度 | 可选（新手推荐 / 中级挑战 / 骨灰磨炼） |
| 水分需求 | 可选 |
| 植物履历与养护偏好 | 可选 |
| 养护秘笈 | 可选 |

仅填「植物中文名」也可导入，其余空白列会在「补全百科」步骤由大模型自动补全；已有内容会尽量保留。

模板文件：`excel/plant_import_template.xlsx`（运行 `python -c "from common.plant_excel_utils import create_import_template_excel; from common.path_utils import get_file_path; create_import_template_excel(get_file_path('excel/plant_import_template.xlsx'))"` 生成）

#### Excel 导出记录（12 列）

成功填报后追加到 `excel/plant_botany_records.xlsx`，含填报时间与后台填报结果。

| 列名 | 说明 |
|------|------|
| 填报时间 | 自动写入 |
| 用户输入 | |
| 植物中文名 | |
| 拉丁名 | |
| 科别归类 | |
| 光度要求 | |
| 宠物毒性 | |
| 栽培难度 | |
| 水分需求 | |
| 植物履历与养护偏好 | |
| 养护秘笈 | |
| 后台填报结果 | 成功 / 失败 |

参考样例：`excel/plant_botany_records_sample_5.xlsx`

### 后台登录

首次自动填报时，Playwright 会打开浏览器窗口。若跳转到登录页，请 **手动登录后台**，登录状态会保存到 `cookie/botany_admin_state.json`，后续可复用。

---

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 前端页面 |
| GET | `/health` | 健康检查 |
| POST | `/api/plant/upload` | 文本模式启动工作流 |
| POST | `/api/plant/upload/excel` | Excel 批量上传（表单：`file`、`skip_human_approval`） |
| POST | `/api/plant/approve` | 人工审核通过 / 拒绝（可携带修改后的字段） |
| POST | `/api/create_session` | 创建 thread_id |

---

## 栽培难度与后台对应

| 选项 | 后台值 |
|------|--------|
| 新手推荐 | easy |
| 中级挑战 | medium |
| 骨灰磨炼 | hard |

---

## 注意事项

1. **敏感信息**：`.env`、`cookie/` 不要提交到 Git
2. **批量耗时**：跳过审核的批量任务可能运行较久，请勿关闭页面与服务
3. **Playwright 无头模式**：默认 `PLAYWRIGHT_HEADLESS=true` 不弹出浏览器；调试时可设为 `false`
4. **配图模式**：`IMAGE_SOURCE=baidu` 时使用 Playwright 爬取百度图片，需网络可访问
5. **Excel 记录**：成功填报后会 **追加** 到 `excel/plant_botany_records.xlsx`，不会覆盖历史数据

---

## 本地调试

```bash
# 单独测试工作流
python langgraph_workflow/workflow.py

# 单独测试某个节点
python langgraph_workflow/nodes/fetch_plant_image_node.py
python langgraph_workflow/nodes/excel/parse_plant_excel_node.py
```

---

## 许可证

本项目仅供内部学习与研究使用。上传 Gitee 前请确认未包含 API Key、Cookie 等敏感文件。

---

## 更新日志

- 支持 LangGraph 人工审核中断与恢复
- 支持 Excel 批量导入与跳过审核
- 支持百炼 AI 生图
- 支持审核阶段在线编辑植物信息
- 支持填报记录追加写入 Excel
