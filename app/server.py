import os
import time
import uuid
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from common.config import Config
from common.path_utils import get_file_path
from langgraph_workflow.workflow import resume_workflow, start_excel_workflow, start_workflow

conf = Config()

app = FastAPI(
    title="Plant Botany Upload API",
    description="植物百科信息自动生成与后台填报 API",
)

static_dir = get_file_path("app/static")
picture_dir = get_file_path("picture")
upload_dir = get_file_path("uploads")
os.makedirs(static_dir, exist_ok=True)
os.makedirs(picture_dir, exist_ok=True)
os.makedirs(upload_dir, exist_ok=True)

app.mount("/static", StaticFiles(directory=static_dir), name="static")
app.mount("/picture", StaticFiles(directory=picture_dir), name="picture")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PlantUploadRequest(BaseModel):
    user_input: str = Field(..., min_length=1, description="用户输入的植物名称或描述")
    image_source: Optional[str] = "baidu"
    thread_id: Optional[str] = None


class PlantUploadResponse(BaseModel):
    success: bool
    thread_id: str
    input_mode: str = "text"
    awaiting_approval: bool = False
    is_human_approved: Optional[bool] = None
    is_plant_found: Optional[bool] = None
    plant_chinese_name: str = ""
    plant_latin_name: str = ""
    plant_family: str = ""
    light_requirement: str = ""
    pet_toxicity: str = ""
    cultivation_difficulty: str = ""
    water_requirement: str = ""
    plant_description: str = ""
    care_secrets: str = ""
    image_search_keyword: str = ""
    plant_image_url: str = ""
    plant_image_path_list: list[str] = Field(default_factory=list)
    is_fill_success: Optional[bool] = None
    excel_file_path: str = ""
    total_plant_count: int = 0
    current_plant_index: int = 0
    current_plant_number: int = 0
    batch_completed_count: int = 0
    require_human_approval: bool = True
    output: str = ""
    processing_time: float = 0.0


class PlantApproveRequest(BaseModel):
    thread_id: str = Field(..., min_length=1)
    approved: bool = Field(..., description="是否批准继续自动填报")
    plant_chinese_name: Optional[str] = None
    plant_latin_name: Optional[str] = None
    plant_family: Optional[str] = None
    light_requirement: Optional[str] = None
    pet_toxicity: Optional[str] = None
    cultivation_difficulty: Optional[str] = None
    water_requirement: Optional[str] = None
    plant_description: Optional[str] = None
    care_secrets: Optional[str] = None


def _build_upload_response(result: dict, thread_id: str, processing_time: float) -> PlantUploadResponse:
    output = result.get("output") or ""
    is_plant_found = result.get("is_plant_found")
    is_fill_success = result.get("is_fill_success")
    awaiting_approval = bool(result.get("awaiting_approval"))
    success = (
        bool(is_plant_found)
        and bool(is_fill_success)
        and not output
        and not awaiting_approval
    )

    return PlantUploadResponse(
        success=success,
        thread_id=result.get("thread_id", thread_id),
        input_mode=result.get("input_mode") or "text",
        awaiting_approval=awaiting_approval,
        is_human_approved=result.get("is_human_approved"),
        is_plant_found=is_plant_found,
        plant_chinese_name=result.get("plant_chinese_name", ""),
        plant_latin_name=result.get("plant_latin_name", ""),
        plant_family=result.get("plant_family", ""),
        light_requirement=result.get("light_requirement", ""),
        pet_toxicity=result.get("pet_toxicity", ""),
        cultivation_difficulty=result.get("cultivation_difficulty", ""),
        water_requirement=result.get("water_requirement", ""),
        plant_description=result.get("plant_description", ""),
        care_secrets=result.get("care_secrets", ""),
        image_search_keyword=result.get("image_search_keyword", ""),
        plant_image_url=result.get("plant_image_url", ""),
        plant_image_path_list=result.get("plant_image_path_list") or [],
        is_fill_success=is_fill_success,
        excel_file_path=result.get("excel_file_path", ""),
        total_plant_count=result.get("total_plant_count") or 0,
        current_plant_index=result.get("current_plant_index") or 0,
        current_plant_number=result.get("current_plant_number") or 0,
        batch_completed_count=result.get("batch_completed_count") or 0,
        require_human_approval=result.get("require_human_approval", True),
        output=output,
        processing_time=processing_time,
    )


@app.get("/")
async def read_root():
    index_path = get_file_path("app/static/index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {
        "message": "Plant Botany Upload API",
        "docs": "/docs",
        "upload": "POST /api/plant/upload",
    }


@app.post("/api/create_session")
async def create_session():
    return {"thread_id": str(uuid.uuid4())}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.post("/api/plant/upload", response_model=PlantUploadResponse)
async def upload_plant_info(request: PlantUploadRequest):
    user_input = request.user_input.strip()
    if not user_input:
        raise HTTPException(status_code=400, detail="user_input 不能为空")

    start_time = time.time()
    thread_id = request.thread_id or str(uuid.uuid4())

    try:
        result = await start_workflow(
            user_input=user_input,
            thread_id=thread_id,
            image_source=request.image_source or conf.IMAGE_SOURCE or "baidu",
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"工作流执行失败: {exc}") from exc

    return _build_upload_response(result, thread_id, time.time() - start_time)


@app.post("/api/plant/upload/excel", response_model=PlantUploadResponse)
async def upload_plant_excel(
    file: UploadFile = File(...),
    thread_id: Optional[str] = None,
    image_source: Optional[str] = "baidu",
    skip_human_approval: bool = Form(False),
):
    filename = (file.filename or "").strip()
    if not filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="请上传 .xlsx 格式的 Excel 文件")

    start_time = time.time()
    tid = thread_id or str(uuid.uuid4())
    saved_name = f"{tid}_{os.path.basename(filename)}"
    saved_path = os.path.join(upload_dir, saved_name)

    try:
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Excel 文件为空")
        with open(saved_path, "wb") as out_file:
            out_file.write(content)

        result = await start_excel_workflow(
            source_excel_path=saved_path,
            thread_id=tid,
            image_source=image_source or conf.IMAGE_SOURCE or "baidu",
            require_human_approval=not skip_human_approval,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Excel 工作流执行失败: {exc}") from exc

    return _build_upload_response(result, tid, time.time() - start_time)


@app.post("/api/plant/approve", response_model=PlantUploadResponse)
async def approve_plant_upload(request: PlantApproveRequest):
    start_time = time.time()
    plant_edits = {
        key: value
        for key, value in {
            "plant_chinese_name": request.plant_chinese_name,
            "plant_latin_name": request.plant_latin_name,
            "plant_family": request.plant_family,
            "light_requirement": request.light_requirement,
            "pet_toxicity": request.pet_toxicity,
            "cultivation_difficulty": request.cultivation_difficulty,
            "water_requirement": request.water_requirement,
            "plant_description": request.plant_description,
            "care_secrets": request.care_secrets,
        }.items()
        if value is not None
    }

    try:
        result = await resume_workflow(
            thread_id=request.thread_id,
            approved=request.approved,
            plant_edits=plant_edits if request.approved and plant_edits else None,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"工作流续跑失败: {exc}") from exc

    return _build_upload_response(result, request.thread_id, time.time() - start_time)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8008, reload=False)
