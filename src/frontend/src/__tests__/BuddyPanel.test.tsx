import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { BuddyPanel } from '../components/buddy/BuddyPanel';
import { buddyApi, type Buddy, type BuddiesResponse } from '../api/buddyApi';

const buddy = (over: Partial<Buddy> = {}): Buddy => ({ link_id: 7, name: 'Lan', today_done: 3, today_total: 8, days_active_7: 5, cheered_today: false, ...over });
const res = (over: Partial<BuddiesResponse> = {}): BuddiesResponse => ({
  my_code: 'ABC234', max_buddies: 5, buddies: [], cheers: [], unread_cheers: 0,
  cheer_options: { keep_going: 'Cố lên, bạn làm được mà!', proud: 'Mình tự hào về bạn đó!' },
  ...over,
});

describe('BuddyPanel', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('shows my code, joins a friend by code, and lists only their tick progress', async () => {
    vi.spyOn(buddyApi, 'list').mockResolvedValue(res());
    const join = vi.spyOn(buddyApi, 'join').mockResolvedValue(res({ buddies: [buddy()] }));
    const user = userEvent.setup();
    render(<MemoryRouter><BuddyPanel /></MemoryRouter>);

    expect(await screen.findByText('ABC234')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Mã của bạn bè'), 'xyz789');
    await user.click(screen.getByRole('button', { name: 'Kết nối' }));
    expect(join).toHaveBeenCalledWith('XYZ789');
    expect(await screen.findByText('Hôm nay 3/8 món · 5/7 ngày tuần này')).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Đã kết nối bạn đồng hành!');
  });

  it('asks for confirmation before removing a buddy', async () => {
    vi.spyOn(buddyApi, 'list').mockResolvedValue(res({ buddies: [buddy({ today_done: 0, today_total: 0, days_active_7: 0 })] }));
    const remove = vi.spyOn(buddyApi, 'remove').mockResolvedValue();
    const user = userEvent.setup();
    render(<MemoryRouter><BuddyPanel /></MemoryRouter>);
    await user.click(await screen.findByRole('button', { name: 'Hủy kết nối Lan' }));
    const dialog = screen.getByRole('alertdialog', { name: 'Xác nhận hủy kết nối' });
    await user.click(within(dialog).getByRole('button', { name: 'Hủy kết nối' }));
    expect(remove).toHaveBeenCalledWith(7);
    expect(await screen.findByText(/Chưa có bạn đồng hành/)).toBeInTheDocument();
  });

  it('sends a preset cheer once a day and shows received cheers', async () => {
    vi.spyOn(buddyApi, 'list').mockResolvedValue(res({
      buddies: [buddy()],
      cheers: [{ id: 1, from_name: 'Lan', message: 'Cố lên, bạn làm được mà!', created_at: '', read: false }],
      unread_cheers: 1,
    }));
    const cheer = vi.spyOn(buddyApi, 'cheer').mockResolvedValue(res({ buddies: [buddy({ cheered_today: true })] }));
    const read = vi.spyOn(buddyApi, 'markCheersRead').mockResolvedValue(res({ buddies: [buddy({ cheered_today: true })] }));
    const user = userEvent.setup();
    render(<MemoryRouter><BuddyPanel /></MemoryRouter>);

    expect(await screen.findByText('1 lời cổ vũ mới')).toBeInTheDocument();
    expect(screen.getByText('Lan: “Cố lên, bạn làm được mà!”')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Cổ vũ Lan' }));
    const sheet = screen.getByRole('dialog', { name: 'Cổ vũ Lan' });
    await user.click(within(sheet).getByRole('button', { name: /tự hào/ }));
    expect(cheer).toHaveBeenCalledWith(7, 'proud');
    expect(await screen.findByRole('button', { name: 'Đã cổ vũ Lan hôm nay' })).toBeDisabled();
    expect(read).not.toHaveBeenCalled();
  });
});
