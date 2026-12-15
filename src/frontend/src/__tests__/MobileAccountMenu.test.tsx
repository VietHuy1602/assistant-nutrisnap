import { describe, expect, it, vi } from 'vitest';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { MobileAccountMenu } from '../components/MobileAccountMenu';
import { buddyApi } from '../api/buddyApi';

function setup() {
  vi.spyOn(buddyApi, 'unread').mockResolvedValue({ cheers: 0, messages: 0 });
  const logout = vi.fn().mockResolvedValue(undefined);
  const user = userEvent.setup();
  render(<MemoryRouter><MobileAccountMenu username="Nguyễn An" onLogout={logout} /><button>Nội dung trang</button></MemoryRouter>);
  return { user, logout, trigger: screen.getByRole('button', { name: 'Tài khoản' }) };
}

describe('Mobile account navigation', () => {
  it('exposes secondary destinations, dismisses with Escape, and restores trigger focus', async () => {
    const { user, trigger } = setup();
    expect(trigger).toHaveAttribute('aria-expanded', 'false');
    await user.click(trigger);
    const nav = screen.getByRole('navigation', { name: 'Tài khoản' });
    expect(within(nav).getByText('Nguyễn An')).toBeInTheDocument();
    expect(within(nav).getByRole('link', { name: 'Mục tiêu' })).toHaveAttribute('href', '/goal-setup'); // Đổi quà đã chuyển xuống thanh điều hướng dưới
    expect(within(nav).queryByRole('link', { name: 'Đổi quà' })).not.toBeInTheDocument();
    expect(within(nav).getByRole('link', { name: 'Báo cáo tháng' })).toHaveAttribute('href', '/monthly-report');
    await user.tab();
    expect(within(nav).getByRole('switch', { name: 'Chế độ tối' })).toHaveFocus();
    await user.tab();
    expect(within(nav).getByRole('link', { name: 'Bạn bè' })).toHaveFocus(); // ngay dưới Chế độ tối, trên Báo cáo tháng
    expect(within(nav).getByRole('link', { name: 'Bạn bè' })).toHaveAttribute('href', '/friends');
    await user.tab();
    expect(within(nav).getByRole('link', { name: 'Báo cáo tháng' })).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('navigation', { name: 'Tài khoản' })).not.toBeInTheDocument();
    expect(trigger).toHaveFocus();
  });

  it('closes after navigation or an outside interaction without stealing outside focus', async () => {
    const { user, trigger } = setup();
    await user.click(trigger);
    await user.click(screen.getByRole('link', { name: 'Báo cáo tháng' }));
    expect(trigger).toHaveAttribute('aria-expanded', 'false');
    await user.click(trigger);
    await user.click(screen.getByRole('button', { name: 'Nội dung trang' }));
    expect(trigger).toHaveAttribute('aria-expanded', 'false');
    expect(screen.getByRole('button', { name: 'Nội dung trang' })).toHaveFocus();
  });

  it('dismisses on Tab out and delegates logout exactly once', async () => {
    const { user, trigger, logout } = setup();
    await user.click(trigger);
    // Công tắc giao diện → Bạn bè → Báo cáo tháng → … → Đăng xuất
    await user.tab();
    await user.tab(); // Bạn bè
    await user.tab();
    await user.tab(); // Mục tiêu
    await user.tab(); // Hành trình của tôi
    await user.tab(); // Kết nối sức khỏe
    await user.tab(); // Bảo mật tài khoản
    await user.tab();
    expect(screen.getByRole('button', { name: 'Đăng xuất' })).toHaveFocus();
    await user.tab();
    expect(trigger).toHaveAttribute('aria-expanded', 'false');
    await user.click(trigger);
    await user.click(screen.getByRole('button', { name: 'Đăng xuất' }));
    expect(logout).toHaveBeenCalledTimes(1);
    expect(trigger).toHaveAttribute('aria-expanded', 'false');
  });

  it('toggles dark mode from the switch above Mục tiêu and remembers it', async () => {
    document.documentElement.classList.remove('dark');
    const { user, trigger } = setup();
    await user.click(trigger);
    const toggle = screen.getByRole('switch', { name: 'Chế độ tối' });
    expect(toggle).toHaveAttribute('aria-checked', 'false');
    await user.click(toggle);
    expect(toggle).toHaveAttribute('aria-checked', 'true');
    expect(document.documentElement).toHaveClass('dark');
    expect(window.localStorage.getItem('nutrisnap-theme')).toBe('dark');
    await user.click(toggle);
    expect(document.documentElement).not.toHaveClass('dark');
  });

  it('shows unread messages and cheers from friends on the trigger and the Bạn bè item', async () => {
    vi.spyOn(buddyApi, 'unread').mockResolvedValue({ cheers: 1, messages: 2 });
    const user = userEvent.setup();
    render(<MemoryRouter><MobileAccountMenu username="An" onLogout={vi.fn()} /></MemoryRouter>);
    const trigger = await screen.findByRole('button', { name: 'Tài khoản, 3 thông báo chưa đọc từ bạn bè' });
    await user.click(trigger);
    expect(screen.getByRole('link', { name: 'Bạn bè 3 chưa đọc' })).toHaveAttribute('href', '/friends');
  });
});
