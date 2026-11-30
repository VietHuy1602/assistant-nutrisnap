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
});
