import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { FriendChatPage } from '../pages/FriendChatPage';
import { FriendsPage } from '../pages/FriendsPage';
import { buddyApi, type BuddiesResponse } from '../api/buddyApi';
import { rewardsApi, type RewardsSummary } from '../api/rewardsApi';

const buddies: BuddiesResponse = {
  my_code: 'ABC234', max_buddies: 5, cheers: [], unread_cheers: 0, cheer_options: {},
  buddies: [{ link_id: 7, name: 'Lan', today_done: 2, today_total: 6, days_active_7: 4, cheered_today: false, unread_messages: 2, last_message: 'Mai đi chợ không?' }],
};

describe('Bạn bè', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('gathers buddies, chat entry, group challenges and the leaderboard setting on one page', async () => {
    vi.spyOn(buddyApi, 'list').mockResolvedValue(buddies);
    vi.spyOn(buddyApi, 'groups').mockResolvedValue([]);
    vi.spyOn(rewardsApi, 'summary').mockResolvedValue({ leaderboard_opt_in: false } as RewardsSummary);
    const opt = vi.spyOn(rewardsApi, 'setLeaderboard').mockResolvedValue({ leaderboard_opt_in: true } as RewardsSummary);
    const user = userEvent.setup();
    render(<MemoryRouter><FriendsPage /></MemoryRouter>);
    const chat = await screen.findByRole('link', { name: 'Nhắn tin với Lan, 2 tin chưa đọc' });
    expect(chat).toHaveAttribute('href', '/friends/chat?id=7');
    expect(chat).toHaveTextContent('Mai đi chợ không?');
    expect(screen.getByRole('button', { name: 'Cổ vũ Lan' })).toBeInTheDocument();
    await user.click(await screen.findByRole('switch', { name: 'Tham gia bảng xếp hạng nhóm' }));
    expect(opt).toHaveBeenCalledWith(true);
    expect(screen.getByRole('switch', { name: 'Tham gia bảng xếp hạng nhóm' })).toHaveAttribute('aria-checked', 'true');
  });

  it('chat shows the conversation and sends a message with Enter', async () => {
    vi.spyOn(buddyApi, 'messages').mockResolvedValue({
      link_id: 7, name: 'Lan', messages: [{ id: 1, is_me: false, body: 'Chào bạn!', created_at: new Date().toISOString() }],
    });
    const send = vi.spyOn(buddyApi, 'sendMessage').mockResolvedValue({
      link_id: 7, name: 'Lan', messages: [
        { id: 1, is_me: false, body: 'Chào bạn!', created_at: new Date().toISOString() },
        { id: 2, is_me: true, body: 'Hôm nay ăn phở', created_at: new Date().toISOString() },
      ],
    });
    const user = userEvent.setup();
    render(<MemoryRouter initialEntries={['/friends/chat?id=7']}><FriendChatPage /></MemoryRouter>);
    expect(await screen.findByRole('heading', { name: 'Lan' })).toBeInTheDocument();
    expect(screen.getByText('Chào bạn!')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Tin nhắn'), 'Hôm nay ăn phở{Enter}');
    expect(send).toHaveBeenCalledWith(7, 'Hôm nay ăn phở');
    expect(await screen.findByText('Hôm nay ăn phở')).toBeInTheDocument();
    expect(screen.getByLabelText('Tin nhắn')).toHaveValue('');
  });

  it('chat with someone who is no longer a buddy shows a way back', async () => {
    vi.spyOn(buddyApi, 'messages').mockRejectedValue(new Error('404'));
    render(<MemoryRouter initialEntries={['/friends/chat?id=99']}><FriendChatPage /></MemoryRouter>);
    expect(await screen.findByText('Không mở được cuộc trò chuyện')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Về trang Bạn bè' })).toHaveAttribute('href', '/friends');
  });
});
