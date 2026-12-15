import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { WeeklyCoachCard } from '../components/dashboard/WeeklyCoachCard';
import { coachApi, type WeeklyCheckin } from '../api/coachApi';

const base: WeeklyCheckin = {
  today: '2026-11-30', goal_week_start: '2026-11-30', goal_week_end: '2026-12-06', stage: 'pick', starts_tomorrow: false,
  summary: ['7 ngày qua bạn ăn theo thực đơn 5/7 ngày, chụp 30 món.'], goal: null, midweek: false,
  options: [{ key: 'veg', title: 'Ăn món rau 5/7 ngày', reason: 'Tuần qua có 2/7 ngày bạn ăn món rau trong thực đơn.' }],
  message: 'Mình đã tổng kết tuần của bạn. Chọn một mục tiêu nhỏ cho tuần này nhé!',
};

describe('WeeklyCoachCard', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('on Monday shows the summary and saves the chosen goal, then tracks it', async () => {
    vi.spyOn(coachApi, 'weekly').mockResolvedValue(base);
    const set = vi.spyOn(coachApi, 'setGoal').mockResolvedValue({
      ...base, stage: 'tracking', options: [], message: 'Mục tiêu “Ăn món rau 5/7 ngày”: đã được 1/5 ngày, còn 4 nữa.',
      goal: { key: 'veg', title: 'Ăn món rau 5/7 ngày', target: 5, value: 1, unit: 'ngày', done: false },
    });
    const user = userEvent.setup();
    render(<WeeklyCoachCard now={new Date(2026, 10, 30, 9, 0)} />);
    expect(await screen.findByText('7 ngày qua bạn ăn theo thực đơn 5/7 ngày, chụp 30 món.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Ăn món rau 5\/7 ngày/ }));
    expect(set).toHaveBeenCalledWith('veg');
    expect(await screen.findByRole('progressbar', { name: 'Tiến độ Ăn món rau 5/7 ngày' })).toHaveAttribute('aria-valuenow', '1');
  });

  it('hides the goal picker midweek when no goal was chosen', async () => {
    vi.spyOn(coachApi, 'weekly').mockResolvedValue(base);
    const { container } = render(<WeeklyCoachCard now={new Date(2026, 11, 3, 9, 0)} />);
    await new Promise((r) => setTimeout(r, 0));
    expect(container).toBeEmptyDOMElement();
  });

  it('midweek "Đổi mục tiêu" opens varied, data-based options and keeps the current goal until one is chosen', async () => {
    const tracking: WeeklyCheckin = {
      ...base, stage: 'tracking', message: 'Mục tiêu “Chụp ít nhất 1 món mỗi ngày”: đã được 1/7 ngày, còn 6 nữa.',
      goal: { key: 'daily_photo', title: 'Chụp ít nhất 1 món mỗi ngày', target: 7, value: 1, unit: 'ngày', done: false, category: 'Ghi nhật ký' },
      options: [
        { key: 'breakfast', title: 'Ăn sáng 4/7 ngày', reason: 'Tuần qua bạn chụp bữa sáng 2/7 ngày.', category: 'Dinh dưỡng', difficulty: 'Vừa', recommended: true },
        { key: 'steps', title: 'Đi 6.500 bước 4/7 ngày', reason: 'Tuần qua có 2/7 ngày bạn đi đủ 6.500 bước.', category: 'Vận động', difficulty: 'Vừa' },
        { key: 'new_dishes', title: 'Thử 2 món mới', reason: 'Tuần qua bạn thử 1 món lần đầu.', category: 'Khám phá', difficulty: 'Dễ' },
      ],
    };
    vi.spyOn(coachApi, 'weekly').mockResolvedValue(tracking);
    const clear = vi.spyOn(coachApi, 'clearGoal');
    const set = vi.spyOn(coachApi, 'setGoal').mockResolvedValue({
      ...tracking, options: [], goal: { key: 'steps', title: 'Đi 6.500 bước 4/7 ngày', target: 4, value: 1, unit: 'ngày', done: false },
    });
    const user = userEvent.setup();
    render(<WeeklyCoachCard now={new Date(2026, 11, 3, 9, 0)} />); // thứ Năm
    await user.click(await screen.findByRole('button', { name: 'Đổi mục tiêu' }));
    expect(clear).not.toHaveBeenCalled(); // không xóa mục tiêu cũ
    expect(screen.getByText('Coach đề xuất')).toBeInTheDocument();
    expect(screen.getByText('Vận động')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Giữ mục tiêu hiện tại' }));
    expect(screen.queryByText('Coach đề xuất')).not.toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: 'Tiến độ Chụp ít nhất 1 món mỗi ngày' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Đổi mục tiêu' }));
    await user.click(screen.getByRole('button', { name: /Đi 6\.500 bước/ }));
    expect(set).toHaveBeenCalledWith('steps');
    expect(await screen.findByRole('progressbar', { name: 'Tiến độ Đi 6.500 bước 4/7 ngày' })).toBeInTheDocument();
  });
});
