"""Kiểm thử đồng bộ Health Connect: cân nặng qua kiểm tra hợp lệ, bước chân upsert, giới hạn ngày."""
from datetime import date, timedelta

import pytest
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from src.backend.models.schema import DailySteps, User, WeightLog
from src.backend.services import goal_service, health_sync_service
from src.backend.services.health_sync_service import (
    HealthSyncRequest,
    StepsPoint,
    WeightPoint,
    health_summary,
    sync_health,
)

TODAY = date(2026, 11, 30)


@pytest.fixture()
def session(monkeypatch):
    monkeypatch.setattr(health_sync_service, "get_vn_today", lambda: TODAY)
    monkeypatch.setattr(goal_service, "get_vn_today", lambda: TODAY)
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(User(id=1, username="u1", email="u1@example.com", password_hash="x"))
        s.commit()
        yield s


def test_sync_weights_and_steps(session):
    req = HealthSyncRequest(
        weights=[WeightPoint(date=TODAY - timedelta(days=2), kg=72.4), WeightPoint(date=TODAY - timedelta(days=2), kg=72.2),
                 WeightPoint(date=TODAY, kg=72.0), WeightPoint(date=TODAY - timedelta(days=90), kg=75)],
        steps=[StepsPoint(date=TODAY, steps=6500), StepsPoint(date=TODAY - timedelta(days=1), steps=9000),
               StepsPoint(date=TODAY - timedelta(days=1), steps=9100), StepsPoint(date=TODAY, steps=500_000)],
    )
    out = sync_health(session, 1, req)
    assert out.weights_saved == 2 and out.weights_skipped == 0  # 1 lần cân/ngày (lần sau cùng), bỏ dữ liệu quá 60 ngày
    weights = {w.logged_date: w.weight_kg for w in session.exec(select(WeightLog)).all()}
    assert weights == {TODAY - timedelta(days=2): 72.2, TODAY: 72.0}
    steps = {r.day: r.steps for r in session.exec(select(DailySteps)).all()}
    assert steps == {TODAY: 6500, TODAY - timedelta(days=1): 9100}  # bỏ 500.000 bước bất thường

    summary = health_summary(session, 1)
    assert summary.connected and summary.today_steps == 6500 and summary.avg_steps_7 == 7800 and summary.latest_weight == 72.0
    # Đồng bộ lại cùng dữ liệu không ghi trùng
    assert sync_health(session, 1, req).weights_saved == 0


def test_implausible_weight_is_skipped(session):
    sync_health(session, 1, HealthSyncRequest(weights=[WeightPoint(date=TODAY - timedelta(days=1), kg=70)]))
    out = sync_health(session, 1, HealthSyncRequest(weights=[WeightPoint(date=TODAY, kg=40)]))
    assert out.weights_saved == 0 and out.weights_skipped == 1
    assert health_summary(session, 1).connected is False  # chưa có bước chân nào
