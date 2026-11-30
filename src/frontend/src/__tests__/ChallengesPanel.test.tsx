import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { ChallengesPanel } from '../components/challenge/ChallengesPanel';
import { challengeApi } from '../api/challengeApi';

describe('ChallengesPanel', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('shows progress for each challenge and earned badges', async () => {
    vi.spyOn(challengeApi, 'list').mockResolvedValue({
      today: '2026-11-30', badges_earned: 1,
      challenges: [
        { id: 'breakfast7', title: 'Bữa sáng đều đặn', description: '7 ngày', icon: 'sunrise', progress: 7, target: 7, completed: true, badge_earned_on: '2026-11-28' },
        { id: 'collector50', title: 'Nhà sưu tầm món ngon', description: '50 món', icon: 'camera', progress: 16, target: 50, completed: false, badge_earned_on: null },
      ],
    });
    render(<MemoryRouter><ChallengesPanel /></MemoryRouter>);
    expect(await screen.findByText('Đã đạt 1/2 huy hiệu. Hoàn thành bằng cách ghi bữa và chụp món theo thực đơn.')).toBeInTheDocument();
    expect(screen.getByText('16/50')).toBeInTheDocument();
    expect(screen.getByText('Đã đạt')).toBeInTheDocument();
    expect(screen.getByRole('img', { name: 'Huy hiệu Bữa sáng đều đặn, đạt ngày 28/11/2026' })).toBeInTheDocument();
    expect(screen.getByRole('img', { name: 'Huy hiệu Nhà sưu tầm món ngon, chưa đạt' })).toBeInTheDocument();
  });

  it('shows the 7-day logging challenge from habit status even when checklist challenges fail', async () => {
    vi.spyOn(challengeApi, 'list').mockRejectedValue(new Error('offline'));
    render(<MemoryRouter><ChallengesPanel logChallenge={{ completedDays: 4, targetDays: 7, progressPct: 57, isCompleted: false, badgeName: 'Khởi Đầu Vững Chắc' }} /></MemoryRouter>);
    expect(await screen.findByText('4 / 7 ngày')).toBeInTheDocument();
    expect(screen.getByText('Khởi Đầu Vững Chắc')).toBeInTheDocument();
    expect(screen.queryByText('Bộ sưu tập huy hiệu')).toBeNull();
  });
});
