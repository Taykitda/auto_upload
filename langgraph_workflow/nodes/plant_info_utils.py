import json
import re
from typing import Any

REQUIRED_FIELDS = (
    "plant_latin_name",
    "plant_family",
    "light_requirement",
    "pet_toxicity",
    "cultivation_difficulty",
    "water_requirement",
    "plant_description",
    "care_secrets",
    "image_search_keyword",
)

FAMILY_EXAMPLES = "天南星科、景天科、大戟科、天门冬科、桑科、蔷薇科、百合科等"
LIGHT_OPTIONS = ("强向阳直射", "明亮散射光", "喜阴耐暗")
PET_TOXICITY_OPTIONS = ("宠物友好型", "家有萌宠禁区")
DIFFICULTY_OPTIONS = ("新手推荐", "中级挑战", "骨灰磨炼")
DIFFICULTY_ALIASES = {
    "新手友好": "新手推荐",
    "中等难度": "中级挑战",
    "高阶养护": "骨灰磨炼",
}


def parse_json_content(content: str) -> dict[str, Any]:
    text = content.strip()

    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            raise ValueError("模型返回内容不是 JSON")
        return json.loads(match.group(0))


def validate_plant_info(plant_info: dict[str, Any]) -> None:
    missing_fields = [
        field for field in REQUIRED_FIELDS if not str(plant_info.get(field, "")).strip()
    ]
    if missing_fields:
        raise ValueError(f"模型返回缺少字段: {', '.join(missing_fields)}")

    if plant_info["light_requirement"] not in LIGHT_OPTIONS:
        raise ValueError("light_requirement 不在允许选项中")

    if plant_info["pet_toxicity"] not in PET_TOXICITY_OPTIONS:
        raise ValueError("pet_toxicity 不在允许选项中")

    if plant_info["cultivation_difficulty"] in DIFFICULTY_ALIASES:
        plant_info["cultivation_difficulty"] = DIFFICULTY_ALIASES[
            plant_info["cultivation_difficulty"]
        ]
    if plant_info["cultivation_difficulty"] not in DIFFICULTY_OPTIONS:
        raise ValueError("cultivation_difficulty 不在允许选项中")
