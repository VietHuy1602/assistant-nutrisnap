import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { BuddyPanel } from '../components/buddy/BuddyPanel';
import { buddyApi } from '../api/buddyApi';

describe('BuddyPanel', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('shows my code, joins a friend by code, and lists only their tick progress', async () => {
    vi.spyOn(buddyApi, 'list').mockResolvedValue({ my_code: 'ABC234', max_buddies: 5, buddies: [] });
    const join = vi.spyOn(buddyApi, 'join').mockResolvedValue({
      my_code: 'ABC234', max_buddies: 5,
      buddies: [{ link_id: 7, name: 'Lan', today_done: 3, today_total: 8, days_active_7: 5 }],
    });
    const user = userEvent.setup();
    render(<BuddyPanel />);

    expect(await screen.findByText('ABC234')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Mã của bạn bè'), 'xyz789');
    await user.click(screen.getByRole('button', { name: 'Kết nối' }));
    expect(join).toHaveBeenCalledWith('XYZ789');
    expect(await screen.findByText('Hôm nay 3/8 món · 5/7 ngày tuần này')).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Đã kết nối bạn đồng hành!');
  });

  it('asks for confirmation before removing a buddy', async () => {
    vi.spyOn(buddyApi, 'list').mockResolvedValue({ my_code: 'ABC234', max_buddies: 5, buddies: [{ link_id: 7, name: 'Lan', today_done: 0, today_total: 0, days_active_7: 0 }] });
    const remove = vi.spyOn(buddyApi, 'remove').mockResolvedValue();
    const user = userEvent.setup();
    render(<BuddyPanel />);
    await user.click(await screen.findByRole('button', { name: 'Hủy kết nối Lan' }));
    const dialog = screen.getByRole('alertdialog', { name: 'Xác nhận hủy kết nối' });
    await user.click(within(dialog).getByRole('button', { name: 'Hủy kết nối' }));
    expect(remove).toHaveBeenCalledWith(7);
    expect(await screen.findByText(/Chưa có bạn đồng hành/)).toBeInTheDocument();
  });
});
