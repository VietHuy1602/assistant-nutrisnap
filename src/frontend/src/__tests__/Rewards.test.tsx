import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { DailyQuestsCard } from '../components/dashboard/DailyQuestsCard';
import { RewardsPage } from '../pages/RewardsPage';
import { GiftsPage } from '../pages/GiftsPage';
import { rewardsApi, applyRewardTheme, type RewardsSummary, type Shop } from '../api/rewardsApi';

const summary = (over: Partial<RewardsSummary> = {}): RewardsSummary => ({
  today: '2026-11-30', balance: 245,
  level: { index: 1, name: 'Người tập ăn lành', perk: 'Mua tối đa 3 lượt giữ chuỗi mỗi tháng', lifetime: 245, next_name: 'Bạn bếp chăm chỉ', next_at: 300, perks_unlocked: ['Mua tối đa 3 lượt giữ chuỗi mỗi tháng'] },
  quests: [
    { key: 'breakfast', title: 'Chụp món bữa sáng', points: 10, done: true, claimed: true },
    { key: 'note', title: 'Viết ghi chú cho 1 món', points: 5, done: false, claimed: false },
    { key: 'veg', title: 'Ăn món rau trong thực đơn', points: 10, done: false, claimed: false },
  ],
  bonus: { key: 'bonus', title: 'Hoàn thành cả 3 nhiệm vụ', points: 15, done: false, claimed: false },
  garden: { stage: 3, stage_name: 'Cây ra hoa', watered_days: 41, next_stage_at: 50, next_stage_name: 'Cây ra quả', watered_today: true, pot: 'pot_clay', deco: null },
  freezes: 1, freeze_days: [], owned: ['pot_clay', 'theme_ocean'],
  equipped: { pot: 'pot_clay', deco: null, frame: null, theme: null }, leaderboard_opt_in: false,
  badge_rewards: [{ badge_id: 'breakfast7', title: 'Bữa sáng đều đặn', leaves: 30, item_key: 'freeze', item_name: 'Giữ chuỗi', earned: true }],
  history: [{ amount: 10, note: 'Chụp món bữa sáng', created_at: '2026-11-30T01:00:00Z' }],
  earned_now: [{ amount: 10, note: 'Chụp món bữa sáng' }],
  ...over,
});
const shop: Shop = {
  balance: 245, discount_pct: 0, freeze_bought_this_month: 0, freeze_monthly_limit: 3,
  items: [
    { key: 'pot_wood', name: 'Chậu gỗ', category: 'pot', description: 'Chậu gỗ mộc mạc.', price: 60, base_price: 60, owned: false, quantity: 0, equipped: false, can_buy: true, reason: null },
    { key: 'theme_ocean', name: 'Giao diện Biển xanh', category: 'theme', description: 'Xanh biển.', price: 120, base_price: 120, owned: true, quantity: 1, equipped: false, can_buy: false, reason: null },
  ],
};

describe('Rewards', () => {
  beforeEach(() => window.localStorage.clear());
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    document.documentElement.className = '';
  });

  it('dashboard shortcut claims leaves and links to the rewards page', async () => {
    vi.spyOn(rewardsApi, 'claim').mockResolvedValue(summary());
    render(<MemoryRouter><DailyQuestsCard /></MemoryRouter>);
    expect(await screen.findByText('Bạn vừa nhận 10 Lá: Chụp món bữa sáng.')).toBeInTheDocument();
    // nhiệm vụ & vườn đầy đủ ở trang Phần thưởng; Tổng quan chỉ là lối tắt
    expect(screen.getByRole('link', { name: /Nhiệm vụ hôm nay.*nhiệm vụ · Cây ra hoa/ })).toHaveAttribute('href', '/rewards');
    expect(screen.queryByText('Hoàn thành cả 3 nhiệm vụ')).not.toBeInTheDocument();
  });

  it('buys an item after confirming and equips a theme', async () => {
    vi.spyOn(rewardsApi, 'claim').mockResolvedValue(summary({ earned_now: [] }));
    vi.spyOn(rewardsApi, 'shop').mockResolvedValue(shop);
    const buy = vi.spyOn(rewardsApi, 'buy').mockResolvedValue({ ...shop, balance: 185 });
    vi.spyOn(rewardsApi, 'summary').mockResolvedValue(summary({ balance: 185 }));
    const equip = vi.spyOn(rewardsApi, 'equip').mockResolvedValue(summary({ equipped: { pot: 'pot_clay', deco: null, frame: null, theme: 'theme_ocean' } }));
    const user = userEvent.setup();
    render(<MemoryRouter><RewardsPage /></MemoryRouter>);
    const pots = await screen.findByRole('region', { name: 'Chậu cây' });
    await user.click(within(pots).getByRole('button', { name: /60/ }));
    await user.click(within(screen.getByRole('dialog', { name: 'Mua Chậu gỗ' })).getByRole('button', { name: 'Mua' }));
    expect(buy).toHaveBeenCalledWith('pot_wood');
    await user.click(within(screen.getByRole('region', { name: 'Giao diện' })).getByRole('button', { name: 'Dùng' }));
    expect(equip).toHaveBeenCalledWith('theme', 'theme_ocean');
    expect(document.documentElement.classList.contains('theme-ocean')).toBe(true);
  });

  it('gift page redeems a fictional prize with confirmation', async () => {
    vi.spyOn(rewardsApi, 'prizes').mockResolvedValue({ balance: 900, redemptions: [], prizes: [
      { key: 'mouse', name: 'Chuột không dây SproutClick', icon: 'mouse', cost: 800, can_redeem: true },
      { key: 'keyboard', name: 'Bàn phím cơ GreenKeys 75%', icon: 'keyboard', cost: 2000, can_redeem: false },
    ] });
    const redeem = vi.spyOn(rewardsApi, 'redeem').mockResolvedValue({ balance: 100, prizes: [], redemptions: [
      { prize_name: 'Chuột không dây SproutClick', icon: 'mouse', cost: 800, code: 'NS-ABC123', created_at: '2026-11-30T10:00:00Z' },
    ] });
    const user = userEvent.setup();
    render(<MemoryRouter><GiftsPage /></MemoryRouter>);
    expect(await screen.findByText(/Quà minh họa/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Cần thêm 1100' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'Đổi quà' }));
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Đổi quà' }));
    expect(redeem).toHaveBeenCalledWith('mouse');
    expect(await screen.findByText(/Mã đổi quà: NS-ABC123/)).toBeInTheDocument();
  });

  it('applies the saved reward theme on start', () => {
    window.localStorage.setItem('nutrisnap-reward-theme', 'theme_sunset');
    applyRewardTheme();
    expect(document.documentElement.classList.contains('theme-sunset')).toBe(true);
  });
});
