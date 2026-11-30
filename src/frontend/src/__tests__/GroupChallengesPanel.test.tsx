import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { GroupChallengesPanel } from '../components/buddy/GroupChallengesPanel';
import { CheersCard } from '../components/dashboard/CheersCard';
import { buddyApi, type BuddiesResponse, type GroupChallenge } from '../api/buddyApi';

const buddies: BuddiesResponse = {
  my_code: 'ABC234', max_buddies: 5, cheer_options: {}, unread_cheers: 1,
  cheers: [{ id: 1, from_name: 'Lan', message: 'Cố lên, bạn làm được mà!', created_at: '', read: false }],
  buddies: [{ link_id: 7, name: 'Lan', today_done: 1, today_total: 8, days_active_7: 3, cheered_today: false }],
};
const group: GroupChallenge = {
  id: 3, kind: 'active_days', title: 'Mỗi người chụp món 5/7 ngày', target: 5, unit: 'ngày', team: false,
  start_date: '2026-11-30', end_date: '2026-12-06', days_left: 6, team_value: 3, completed: false, active: true,
  members: [{ name: 'Tester', is_me: true, value: 2, done: false }, { name: 'Lan', is_me: false, value: 1, done: false }],
};

describe('Group challenges & cheers', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('creates a group challenge with chosen buddies and shows member progress', async () => {
    vi.spyOn(buddyApi, 'list').mockResolvedValue(buddies);
    vi.spyOn(buddyApi, 'groups').mockResolvedValue([]);
    const create = vi.spyOn(buddyApi, 'createGroup').mockResolvedValue([group]);
    const user = userEvent.setup();
    render(<GroupChallengesPanel />);
    await user.click(await screen.findByRole('button', { name: 'Tạo thử thách nhóm' }));
    const sheet = screen.getByRole('dialog', { name: 'Tạo thử thách nhóm' });
    expect(within(sheet).getByRole('button', { name: 'Bắt đầu' })).toBeDisabled();
    await user.click(within(sheet).getByRole('checkbox', { name: 'Lan' }));
    await user.click(within(sheet).getByRole('button', { name: 'Bắt đầu' }));
    expect(create).toHaveBeenCalledWith('active_days', [7]);
    expect(await screen.findByText('Tester (bạn)')).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: 'Tiến độ của Lan' })).toHaveAttribute('aria-valuenow', '1');
  });

  it('dashboard card shows unread cheers until thanked', async () => {
    vi.spyOn(buddyApi, 'list').mockResolvedValue(buddies);
    const read = vi.spyOn(buddyApi, 'markCheersRead').mockResolvedValue({ ...buddies, cheers: [], unread_cheers: 0 });
    const user = userEvent.setup();
    const { container } = render(<CheersCard />);
    expect(await screen.findByText('Lan đã cổ vũ bạn')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Cảm ơn' }));
    expect(read).toHaveBeenCalled();
    expect(container).toBeEmptyDOMElement();
  });
});
