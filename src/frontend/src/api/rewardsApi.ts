/**
 * src/frontend/src/api/rewardsApi.ts
 * Phần thưởng: Lá, nhiệm vụ mỗi ngày, vườn, cấp độ, cửa hàng, tặng Lá, bảng xếp hạng nhóm, đổi quà minh họa.
 */

import { apiClient } from './client';

export interface Quest { key: string; title: string; points: number; done: boolean; claimed: boolean }
export interface Level { index: number; name: string; perk: string; lifetime: number; next_name: string | null; next_at: number | null; perks_unlocked: string[] }
export interface Garden { stage: number; stage_name: string; watered_days: number; next_stage_at: number | null; next_stage_name: string | null; watered_today: boolean; pot: string; deco: string | null }
export interface BadgeReward { badge_id: string; title: string; leaves: number; item_key: string; item_name: string; earned: boolean }

export interface RewardsSummary {
  today: string;
  balance: number;
  level: Level;
  quests: Quest[];
  bonus: Quest;
  garden: Garden;
  freezes: number;
  freeze_days: string[];
  owned: string[];
  equipped: { pot: string | null; deco: string | null; frame: string | null; theme: string | null };
  leaderboard_opt_in: boolean;
  badge_rewards: BadgeReward[];
  history: Array<{ amount: number; note: string; created_at: string }>;
  earned_now: Array<{ amount: number; note: string }>;
}

export interface ShopItem {
  key: string; name: string; category: 'freeze' | 'pot' | 'deco' | 'frame' | 'theme' | 'feature'; description: string;
  price: number | null; base_price: number | null; owned: boolean; quantity: number; equipped: boolean; can_buy: boolean; reason: string | null;
}
export interface Shop { balance: number; discount_pct: number; freeze_bought_this_month: number; freeze_monthly_limit: number; items: ShopItem[] }

export interface Prize { key: string; name: string; icon: string; cost: number; can_redeem: boolean }
export interface Prizes { balance: number; prizes: Prize[]; redemptions: Array<{ prize_name: string; icon: string; cost: number; code: string; created_at: string }> }

const THEME_KEY = 'nutrisnap-reward-theme';
const FRAME_KEY = 'nutrisnap-reward-frame';
export const REWARDS_CHANGED_EVENT = 'nutrisnap:rewards-changed';

/** Lưu vật phẩm đang dùng trên máy để áp giao diện ngay khi mở app. */
export function rememberEquipped(eq: RewardsSummary['equipped']): void {
  try {
    window.localStorage.setItem(THEME_KEY, eq.theme ?? '');
    window.localStorage.setItem(FRAME_KEY, eq.frame ?? '');
  } catch {
    // bỏ qua
  }
  applyRewardTheme(eq.theme);
  window.dispatchEvent(new Event(REWARDS_CHANGED_EVENT));
}

export function savedFrame(): string | null {
  try {
    return window.localStorage.getItem(FRAME_KEY) || null;
  } catch {
    return null;
  }
}

export function applyRewardTheme(theme?: string | null): void {
  const t = theme === undefined ? (() => { try { return window.localStorage.getItem(THEME_KEY); } catch { return null; } })() : theme;
  const root = document.documentElement;
  ['theme_ocean', 'theme_sunset', 'theme_royal'].forEach((k) => root.classList.toggle(k.replace('_', '-'), t === k));
}

const norm = (s: RewardsSummary): RewardsSummary => ({ ...s, quests: s.quests ?? [], badge_rewards: s.badge_rewards ?? [], history: s.history ?? [], earned_now: s.earned_now ?? [], owned: s.owned ?? [] });

export const rewardsApi = {
  async summary(signal?: AbortSignal): Promise<RewardsSummary> {
    return norm((await apiClient.get<RewardsSummary>('/rewards/summary', { signal })).data);
  },
  async claim(): Promise<RewardsSummary> {
    return norm((await apiClient.post<RewardsSummary>('/rewards/claim')).data);
  },
  async shop(signal?: AbortSignal): Promise<Shop> {
    return (await apiClient.get<Shop>('/rewards/shop', { signal })).data;
  },
  async buy(itemKey: string): Promise<Shop> {
    return (await apiClient.post<Shop>('/rewards/shop/buy', { item_key: itemKey })).data;
  },
  async equip(category: string, itemKey: string | null): Promise<RewardsSummary> {
    return norm((await apiClient.post<RewardsSummary>('/rewards/equip', { category, item_key: itemKey })).data);
  },
  async setLeaderboard(on: boolean): Promise<RewardsSummary> {
    return norm((await apiClient.post<RewardsSummary>('/rewards/settings', { leaderboard_opt_in: on })).data);
  },
  async gift(linkId: number, amount: number): Promise<number> {
    return (await apiClient.post<{ balance: number }>('/rewards/gift', { link_id: linkId, amount })).data.balance;
  },
  async leaderboard(groupId: number, signal?: AbortSignal): Promise<Array<{ name: string; is_me: boolean; leaves: number }>> {
    return (await apiClient.get(`/rewards/leaderboard/${groupId}`, { signal })).data;
  },
  async prizes(signal?: AbortSignal): Promise<Prizes> {
    return (await apiClient.get<Prizes>('/rewards/prizes', { signal })).data;
  },
  async redeem(prizeKey: string): Promise<Prizes> {
    return (await apiClient.post<Prizes>('/rewards/prizes/redeem', { prize_key: prizeKey })).data;
  },
};
