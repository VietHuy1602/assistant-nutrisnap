import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { HabitInsightsPanel } from '../components/habit/HabitInsightsPanel';
import { progressApi } from '../api/progressApi';

const back = { active: false, encouragementMessage: 'Bạn đang giữ nhịp rất tốt.', suggestedMicroAction: 'Thêm một phần rau vào bữa trưa.', nextDayTargetCalories: 1850, calorieAdjustmentApplied: false } as never;

describe('Phong độ & thói quen', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('combines the form status with 14-day habit patterns from the backend', async () => {
    vi.spyOn(progressApi, 'getPatternInsights').mockResolvedValue({
      isSufficientData: true, loggedDaysCount: 12, minimumRequiredDays: 5, lockedDailyTargetCalories: 1850, message: '', disclaimer: '',
      patterns: [{ pattern_code: 'skipping_breakfast', title: 'Hay bỏ bữa sáng', severity: 'gentle_reminder', recommendation: 'Một bữa sáng nhẹ giúp đỡ đói buổi trưa.' }],
    } as never);
    render(<HabitInsightsPanel backOnTrack={back} />);
    expect(screen.getByText('Giữ phong độ')).toBeInTheDocument();
    expect(screen.getByText('Bạn đang giữ nhịp rất tốt.')).toBeInTheDocument();
    expect(await screen.findByText('Hay bỏ bữa sáng')).toBeInTheDocument();
    expect(screen.getByText(/1\.850 kcal/)).toBeInTheDocument();
  });

  it('explains how many logged days are still needed', async () => {
    vi.spyOn(progressApi, 'getPatternInsights').mockResolvedValue({
      isSufficientData: false, loggedDaysCount: 2, minimumRequiredDays: 5, lockedDailyTargetCalories: null, message: '', disclaimer: '', patterns: [],
    } as never);
    render(<HabitInsightsPanel backOnTrack={back} />);
    expect(await screen.findByText(/Cần ít nhất 5 ngày ghi bữa ăn.*hiện có 2 ngày/)).toBeInTheDocument();
  });
});
