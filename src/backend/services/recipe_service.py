"""
src/backend/services/recipe_service.py
Nguyên liệu và cách nấu cho một món (1 khẩu phần). Tạo bằng Gemini một lần, lưu vào bảng food_recipes
để lần sau trả ngay, không tốn lượt gọi AI.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from sqlmodel import Session, select

from src.backend.models.schema import FoodRecipe, FoodReference

logger = logging.getLogger(__name__)

# flash-lite-latest hay lỗi dấu tiếng Việt trong văn bản dài nên không dùng cho công thức
RECIPE_MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-latest"]
RECIPE_SCHEMA: dict[str, Any] = {
    "type": "OBJECT",
    "properties": {
        "servings": {"type": "INTEGER"},
        "time_minutes": {"type": "INTEGER"},
        "difficulty": {"type": "STRING"},
        "ingredients": {
            "type": "ARRAY",
            "items": {"type": "OBJECT", "properties": {"name": {"type": "STRING"}, "amount": {"type": "STRING"}}, "required": ["name", "amount"]},
        },
        "steps": {"type": "ARRAY", "items": {"type": "STRING"}},
        "step_titles": {"type": "ARRAY", "items": {"type": "STRING"}},
        "tip": {"type": "STRING"},
    },
    "required": ["servings", "time_minutes", "difficulty", "ingredients", "steps"],
}
PROMPT = (
    "Bạn là đầu bếp món Việt. Viết công thức nấu món \"{name}\" cho 1 người ăn, đúng cách nấu phổ biến tại Việt Nam, "
    "nguyên liệu dễ mua ở chợ/siêu thị. Khẩu phần thành phẩm khoảng {grams} g.\n"
    "- ingredients: từng nguyên liệu kèm định lượng cụ thể (g, ml, muỗng, quả...), kể cả gia vị.\n"
    "- steps: 4–8 bước rõ ràng, theo thứ tự (sơ chế → nấu → nêm → trình bày); ghi rõ lửa to/nhỏ và số phút nếu có.\n"
    "- step_titles: tên ngắn 2–5 chữ cho từng bước, cùng số lượng và thứ tự với steps (ví dụ 'Sơ chế sườn').\n"
    "- difficulty: 'Dễ', 'Trung bình' hoặc 'Khó'. time_minutes: tổng thời gian.\n"
    "- tip: một mẹo giúp món lành mạnh hơn (ít dầu, ít muối...).\n"
    "Nếu là món mua sẵn/đồ uống đơn giản, ghi cách chọn mua hoặc pha chế. Chỉ trả JSON."
)


class RecipeUnavailable(Exception):
    pass


def _generate(name: str, grams: float) -> dict[str, Any]:
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key or key.startswith("YOUR_"):
        raise RecipeUnavailable("Chưa cấu hình AI.")
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=25_000, retry_options=types.HttpRetryOptions(attempts=1)))
    config = types.GenerateContentConfig(response_mime_type="application/json", response_schema=RECIPE_SCHEMA, temperature=0.3)
    last: Exception | None = None
    for model in RECIPE_MODELS:
        try:
            res = client.models.generate_content(model=model, contents=PROMPT.format(name=name, grams=int(grams)), config=config)
            data = json.loads(res.text or "{}")
            if data.get("ingredients") and data.get("steps"):
                return data
        except Exception as exc:  # model bận / hết hạn mức: thử model khác
            last = exc
            logger.info("Tạo công thức bằng %s lỗi: %s", model, exc)
    raise RecipeUnavailable(f"Chưa tạo được công thức: {last}")


_TRAILING = {"với", "cùng", "và", "cho", "ở", "rồi", "để", "trong", "của", "lên", "vào"}
_STOP = {"khoảng", "trong", "cho", "đến", "tới", "khi", "để", "mỗi"}
_MINUTES = re.compile(r"(\d+)\s*(?:(?:-|–|đến|tới)\s*(\d+)\s*)?phút", re.IGNORECASE)


def step_title(step: str) -> str:
    """Tên ngắn của một bước (cho phần tổng quát): phần trước dấu hai chấm, hoặc vế đầu tiên tối đa 6 chữ."""
    head, sep, _ = step.partition(":")
    if sep and len(head) <= 40:
        return head.strip()
    first = re.split(r"[,.;]| rồi | sau đó ", step, maxsplit=1)[0]
    words: list[str] = []
    for w in first.split():
        # dừng trước phần chi tiết: "khoảng 5 phút", "cho đến khi"...
        if len(words) >= 2 and (w[0].isdigit() or w.lower() in _STOP) or len(words) == 6:
            break
        words.append(w)
    while len(words) > 2 and words[-1].lower() in _TRAILING:
        words.pop()
    return " ".join(words)


def step_minutes(step: str) -> int | None:
    """Số phút ghi trong bước (lấy số lớn nhất, ví dụ '4 đến 5 phút' → 5) để gợi ý hẹn giờ."""
    nums = [int(n) for m in _MINUTES.finditer(step) for n in m.groups() if n]
    best = max(nums, default=0)
    return best if 0 < best <= 180 else None


def _with_guide(food_id: int, name: str, data: dict[str, Any]) -> dict[str, Any]:
    steps = [str(x) for x in data.get("steps", [])]
    titles = data.get("step_titles") or []
    if len(titles) != len(steps):  # công thức đã lưu từ trước chưa có tên bước
        titles = [step_title(x) for x in steps]
    return {"food_id": food_id, "food_name": name, **data, "steps": steps, "step_titles": titles,
            "step_minutes": [step_minutes(x) for x in steps]}


def _load(session: Session, food_id: int) -> tuple[FoodReference, dict[str, Any]]:
    food = session.get(FoodReference, food_id)
    if not food:
        raise LookupError("Không tìm thấy món.")
    row = session.exec(select(FoodRecipe).where(FoodRecipe.food_id == food_id)).first()
    if row:
        return food, json.loads(row.recipe_json)
    data = _generate(food.food_name, food.default_serving_g or 300)
    session.add(FoodRecipe(food_id=food_id, recipe_json=json.dumps(data, ensure_ascii=False)))
    session.commit()
    return food, data


def get_recipe(session: Session, food_id: int) -> dict[str, Any]:
    food, data = _load(session, food_id)
    return _with_guide(food_id, food.food_name, data)


ASK_MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-latest"]
ASK_PROMPT = (
    "Bạn là đầu bếp món Việt đang hướng dẫn người dùng app NutriSnap nấu món \"{name}\" từng bước.\n"
    "Công thức (1 khẩu phần):\nNguyên liệu: {ingredients}\n{steps}\n\n"
    "Người dùng đang ở BƯỚC {num}: {step}\n\n"
    "Trả lời câu hỏi của người dùng về bước này bằng tiếng Việt, ngắn gọn (tối đa 120 chữ), cụ thể, làm được ngay "
    "trong bếp nhà (thay thế nguyên liệu, lửa, thời gian, dấu hiệu chín, cách sửa khi lỡ tay...). "
    "Ưu tiên an toàn thực phẩm: thịt, cá, trứng phải nấu chín kỹ. Chỉ trả lời về nấu ăn và món này; "
    "câu hỏi ngoài chủ đề thì lịch sự nhắc người dùng hỏi về bước đang nấu. Không chào hỏi, không dùng markdown, "
    "không bảo người dùng báo lại để sang bước sau (họ tự bấm “Hoàn thành bước” trong app).\n"
    "{history}Câu hỏi: {question}"
)


def ask_step(session: Session, food_id: int, step_index: int, question: str,
             history: list[dict[str, str]] | None = None) -> dict[str, Any]:
    """Hỏi AI về đúng bước đang nấu; trả lời dựa trên công thức đã lưu."""
    food, data = _load(session, food_id)
    guide = _with_guide(food_id, food.food_name, data)
    steps = guide["steps"]
    if not 0 <= step_index < len(steps):
        raise IndexError("step_index")
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not key or key.startswith("YOUR_"):
        raise RecipeUnavailable("Chưa cấu hình AI.")
    past = "".join(f"Người dùng hỏi: {h['q'][:300]}\nBạn đã trả lời: {h['a'][:600]}\n" for h in (history or [])[-3:])
    prompt = ASK_PROMPT.format(
        name=food.food_name,
        ingredients=", ".join(f"{i.get('name')} {i.get('amount')}" for i in guide.get("ingredients", [])),
        steps="\n".join(f"Bước {n}: {x}" for n, x in enumerate(steps, 1)),
        num=step_index + 1, step=steps[step_index],
        history=f"Trao đổi trước đó ở bước này:\n{past}" if past else "",
        question=question.strip()[:300],
    )
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=20_000, retry_options=types.HttpRetryOptions(attempts=1)))
    config = types.GenerateContentConfig(temperature=0.4, max_output_tokens=500)
    last: Exception | None = None
    for model in ASK_MODELS:
        try:
            text = (client.models.generate_content(model=model, contents=prompt, config=config).text or "").strip()
            if text:
                return {"answer": text.replace("**", ""), "step_index": step_index}
        except Exception as exc:  # model bận / hết hạn mức: thử model khác
            last = exc
            logger.info("Hỏi bước nấu bằng %s lỗi: %s", model, exc)
    raise RecipeUnavailable(f"Chưa trả lời được: {last}")
