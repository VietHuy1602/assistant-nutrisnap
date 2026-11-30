"""Bữa ăn ghi từ 0h–7h sáng giờ Việt Nam (vẫn là hôm trước theo UTC) phải thuộc đúng ngày Việt Nam."""
from datetime import UTC, date, datetime

from src.backend.models.schema import to_vn, vn_date_of


def test_early_morning_meal_belongs_to_vietnam_day():
    utc_late = datetime(2026, 11, 30, 23, 5, tzinfo=UTC)  # 06:05 sáng 01/12 giờ VN
    assert vn_date_of(utc_late) == date(2026, 12, 1)
    assert vn_date_of(utc_late.replace(tzinfo=None)) == date(2026, 12, 1)  # giá trị đọc từ CSDL không có múi giờ = UTC
    assert to_vn(datetime(2026, 12, 1, 14, 30, tzinfo=UTC)).hour == 21  # 14:30 UTC = 21:30 VN (ăn khuya)
    assert vn_date_of(date(2026, 12, 1)) == date(2026, 12, 1)
