import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { CoachChallengesPanel } from '../components/habit/CoachChallengesPanel';
import { coachApi, type WeeklyCheckin } from '../api/coachApi';
import { challengeApi } from '../api/challengeApi';

const pick: WeeklyCheckin = {
  today: '2026-12-03', goal_week_start: '2026-11-30', goal_week_end: '2026-12-06', stage: 'pick', starts_tomorrow: false,
  summary: ['7 ngày qua bạn ăn theo thực đơn 5/7 ngày, chụp 30 món.'], goal: null, midweek: true,
  options: [{ key: 'veg', title: 'Ăn món rau 5/7 ngày', reason: 'Tuần qua có 3/7 ngày bạn ăn món rau.', category: 'Dinh dưỡng', difficulty: 'Vừa', recommended: true }],
  message: 'Mình đã tổng kết tuần của bạn. Chọn một mục tiêu nhỏ cho tuần này nhé!',
};

describe('Coach & thử thách (trang Thói quen)', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('shows the weekly coach goal picker even midweek, and switches to challenges & badges by tab', async () => {
    vi.spyOn(coachApi, 'weekly').mockResolvedValue(pick);
    vi.spyOn(challengeApi, 'list').mockResolvedValue({ challenges: [
      { id: 'breakfast7', title: 'Bữa sáng đều đặn', description: '7 ngày liên tiếp có bữa sáng', icon: 'sunrise', progress: 3, target: 7, completed: false, badge_earned_on: null },
    ] } as never);
    const user = userEvent.setup();
    render(<MemoryRouter><CoachChallengesPanel now={new Date(2026, 11, 3, 9, 0)} /></MemoryRouter>);

    expect(screen.getByRole('heading', { name: 'Coach & thử thách' })).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: /Ăn món rau 5\/7 ngày/ })).toBeVisible(); // thứ Năm vẫn chọn được
    expect(screen.getByRole('tab', { name: 'Mục tiêu tuần' })).toHaveAttribute('aria-selected', 'true');

    await user.click(screen.getByRole('tab', { name: 'Thử thách' }));
    expect(screen.getByRole('tab', { name: 'Thử thách' })).toHaveAttribute('aria-selected', 'true');
    expect(await screen.findByText('Bữa sáng đều đặn')).toBeVisible();
    expect(screen.queryByRole('button', { name: /Ăn món rau 5\/7 ngày/ })).not.toBeInTheDocument(); // tab kia đang ẩn

    await user.keyboard('{ArrowLeft}');
    expect(screen.getByRole('tab', { name: 'Mục tiêu tuần' })).toHaveFocus();
  });
});
