"""
src/backend/services/food_blocklist.py
Danh sách món KHÔNG BAO GIỜ được gợi ý cho một người dùng, dùng chung cho mọi nơi đề xuất món
(tạo thực đơn, đổi món, gợi ý món của AI Coach, mô phỏng đổi món):

- Dị ứng / thực phẩm cần tránh khai báo khi tạo tài khoản (UserPreference.avoid_keywords, avoid_groups).
- Món người dùng đã đổi trong Thực đơn kèm lý do (FoodDislike), trừ lý do "Mới ăn gần đây" (chỉ đổi một lần).
  Lý do "Dị ứng" hoặc "Không thích nguyên liệu chính" còn tránh cả nhóm đạm của món đó (avoid_group).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from sqlmodel import Session, select

from src.backend.models.schema import FoodDislike, FoodReference, UserPreference

# Lý do đổi món chỉ có hiệu lực một lần, không chặn món vĩnh viễn
TEMPORARY_REASONS = frozenset({"ate_recently"})


@dataclass
class Blocklist:
    food_ids: set[int] = field(default_factory=set)
    groups: set[str] = field(default_factory=set)
    keywords: list[str] = field(default_factory=list)

    def blocks(self, food: FoodReference) -> bool:
        from src.backend.services.meal_plan_service import _has_tokens, protein_group

        if food.id in self.food_ids:
            return True
        if self.groups and protein_group(food) in self.groups:
            return True
        return any(_has_tokens(food.food_name, k) for k in self.keywords)

    def filter(self, foods: list[FoodReference]) -> list[FoodReference]:
        return [f for f in foods if not self.blocks(f)]


def user_blocklist(session: Session, user_id: int | None) -> Blocklist:
    if not user_id:
        return Blocklist()
    from src.backend.services.preference_service import GROUP_WORDS

    rows = session.exec(select(FoodDislike).where(FoodDislike.user_id == user_id)).all()
    food_ids = {r.food_id for r in rows if (r.reason or "") not in TEMPORARY_REASONS}
    groups = {r.avoid_group for r in rows if r.avoid_group and (r.reason or "") not in TEMPORARY_REASONS}
    keywords: list[str] = []
    pref = session.exec(select(UserPreference).where(UserPreference.user_id == user_id)).first()
    if pref:
        try:
            groups |= set(json.loads(pref.avoid_groups or "[]"))
            kws = json.loads(pref.avoid_keywords or "[]")
        except (TypeError, ValueError):
            kws = []
        # Từ chỉ nhóm đạm ("ga", "bo"...) đã lọc theo nhóm, không khớp chữ để tránh chặn nhầm ("bo" trong "bơ")
        group_words = {w for ws in GROUP_WORDS.values() for w in ws}
        keywords = [k for k in kws if k and k not in group_words]
    return Blocklist(food_ids=food_ids, groups=groups, keywords=keywords)
