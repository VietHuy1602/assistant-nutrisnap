/**
 * src/frontend/src/api/roadmapApi.ts
 * Lộ trình tới mục tiêu: dự báo ngày đạt mục tiêu, calo thích ứng, ngân sách calo tuần (tính ở backend từ dữ liệu đã ghi).
 */

import { apiClient } from './client';

export interface RoadmapPoint { date: string; weight: number }
export interface RoadmapMilestone { weight: number; planned_date: string | null; reached_date: string | null }

export interface RoadmapAdjustment {
  status: 'ok' | 'suggest' | 'not_enough_data';
  message: string;
  intake_days: number;
  weight_logs: number;
  avg_intake: number | null;
  weight_change_kg: number | null;
  estimated_tdee: number | null;
  current_target: number | null;
  suggested_target: number | null;
}

export interface WeeklyBudget {
  week_start: string;
  week_end: string;
  daily_target: number;
  budget: number;
  consumed: number;
  remaining: number;
  days_left: number;
  today_allowance: number;
  safety_floor: number;
  unlogged_days: number;
  days: Array<{ date: string; consumed: number; is_today: boolean; is_future: boolean }>;
}

export interface Roadmap {
  has_goal: boolean;
  goal_type: string | null;
  start_date: string | null;
  start_weight: number | null;
  current_weight: number | null;
  target_weight: number | null;
  remaining_kg: number | null;
  pace_kg_week: number | null;
  planned_end_date: string | null;
  actual_rate_kg_week: number | null;
  projected_end_date: string | null;
  days_ahead: number | null;
  status: 'no_goal' | 'maintain' | 'need_weight' | 'on_track' | 'ahead' | 'behind' | 'reached' | 'off_course';
  message: string;
  planned: RoadmapPoint[];
  actual: RoadmapPoint[];
  milestones: RoadmapMilestone[];
  adjustment: RoadmapAdjustment | null;
  week: WeeklyBudget | null;
}

const norm = (r: Roadmap): Roadmap => ({
  ...r,
  planned: r.planned ?? [],
  actual: r.actual ?? [],
  milestones: r.milestones ?? [],
});

export const ROADMAP_CHANGED_EVENT = 'nutrisnap:roadmap-changed';

export const roadmapApi = {
  async get(signal?: AbortSignal): Promise<Roadmap> {
    return norm((await apiClient.get<Roadmap>('/roadmap', { signal })).data);
  },
  async applyAdjustment(): Promise<Roadmap> {
    return norm((await apiClient.post<Roadmap>('/roadmap/apply-adjustment')).data);
  },
};

export const vnDate = (iso: string | null | undefined): string => (iso ? iso.split('-').reverse().join('/') : '—');
export const kcal = (n: number | null | undefined): string => Math.round(n ?? 0).toLocaleString('vi-VN');
