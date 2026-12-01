import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { RoadmapPage } from '../pages/RoadmapPage';
import { roadmapApi, type Roadmap } from '../api/roadmapApi';

const road = (over: Partial<Roadmap> = {}): Roadmap => ({
  has_goal: true, goal_type: 'lose_weight', start_date: '2026-11-04', start_weight: 70, current_weight: 67.6, target_weight: 64,
  remaining_kg: 3.6, pace_kg_week: 0.5, planned_end_date: '2027-01-27', actual_rate_kg_week: -0.6, projected_end_date: '2027-01-14',
  days_ahead: 6, status: 'ahead', message: 'Bạn đang nhanh hơn lộ trình 6 ngày.',
  planned: [{ date: '2026-11-04', weight: 70 }, { date: '2027-01-27', weight: 64 }],
  actual: [{ date: '2026-11-04', weight: 70 }, { date: '2026-12-02', weight: 67.6 }],
  milestones: [{ weight: 69, planned_date: '2026-11-18', reached_date: '2026-11-18' }, { weight: 68, planned_date: '2026-12-02', reached_date: '2026-12-02' }, { weight: 67, planned_date: '2026-12-16', reached_date: null }],
  adjustment: { status: 'suggest', message: 'Đề xuất giảm hạn mức từ 1.450 xuống 1.250 kcal/ngày.', intake_days: 21, weight_logs: 4, avg_intake: 1450, weight_change_kg: 0, estimated_tdee: 1450, current_target: 1450, suggested_target: 1250 },
  week: { week_start: '2026-11-30', week_end: '2026-12-06', daily_target: 1450, budget: 10150, consumed: 3950, remaining: 6200, days_left: 5, today_allowance: 1240, safety_floor: 1200, unlogged_days: 0,
    days: ['2026-11-30', '2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06'].map((d, i) => ({ date: d, consumed: [2500, 1450, 0, 0, 0, 0, 0][i], is_today: i === 2, is_future: i > 2 })) },
  ...over,
});

describe('Lộ trình', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('shows remaining kg, planned vs actual dates, milestones and the weekly budget', async () => {
    vi.spyOn(roadmapApi, 'get').mockResolvedValue(road());
    render(<MemoryRouter><RoadmapPage /></MemoryRouter>);
    expect(await screen.findByText('Nhanh hơn lộ trình')).toBeInTheDocument();
    expect(screen.getByText('27/01/2027')).toBeInTheDocument(); // theo kế hoạch
    expect(screen.getByText('14/01/2027')).toBeInTheDocument(); // theo tốc độ thực tế
    expect(screen.getByText('Đạt 18/11/2026')).toBeInTheDocument();
    expect(screen.getByText('Dự kiến 16/12/2026')).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: 'Calo đã dùng trong tuần' })).toHaveAttribute('aria-valuenow', '3950');
    expect(screen.getByText(/1\.240 kcal/)).toBeInTheDocument();
  });

  it('applies the calorie adjustment only after confirmation', async () => {
    vi.spyOn(roadmapApi, 'get').mockResolvedValue(road());
    const apply = vi.spyOn(roadmapApi, 'applyAdjustment').mockResolvedValue(road({ adjustment: { ...road().adjustment!, status: 'ok', message: 'Hạn mức hiện tại phù hợp.', suggested_target: null } }));
    const user = userEvent.setup();
    render(<MemoryRouter><RoadmapPage /></MemoryRouter>);
    await user.click(await screen.findByRole('button', { name: 'Xem và điều chỉnh' }));
    const sheet = screen.getByRole('dialog', { name: 'Điều chỉnh hạn mức calo' });
    expect(apply).not.toHaveBeenCalled();
    await user.click(within(sheet).getByRole('button', { name: 'Đồng ý' }));
    expect(apply).toHaveBeenCalled();
    expect(await screen.findByText('Đã cập nhật hạn mức calo thành 1.250 kcal/ngày.')).toBeInTheDocument();
  });

  it('asks to set a goal when there is none', async () => {
    vi.spyOn(roadmapApi, 'get').mockResolvedValue(road({ has_goal: false, message: 'Hãy đặt mục tiêu để có lộ trình riêng cho bạn.' }));
    render(<MemoryRouter><RoadmapPage /></MemoryRouter>);
    expect(await screen.findByRole('link', { name: 'Đặt mục tiêu' })).toHaveAttribute('href', '/goal-setup');
  });
});
