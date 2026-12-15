/**
 * src/frontend/src/api/coachApi.ts
 * Coach tổng kết tuần và mục tiêu nhỏ mỗi tuần.
 */

import { apiClient } from './client';

export interface WeeklyGoalProgress {
  key: string;
  title: string;
  category?: string;
  target: number;
  value: number;
  unit: string;
  done: boolean;
}

/** Mục tiêu Coach đề xuất từ số liệu thật của người dùng (chỉ tiêu vừa sức theo mức hiện tại). */
export interface WeeklyGoalOption {
  key: string;
  title: string;
  reason: string;
  category?: string;
  difficulty?: string; // Dễ / Vừa / Thử thách
  target?: number;
  unit?: string;
  recommended?: boolean;
}

export interface WeeklyCheckin {
  today: string;
  goal_week_start: string;
  goal_week_end: string;
  stage: 'pick' | 'tracking' | 'done';
  starts_tomorrow: boolean;
  summary: string[];
  goal: WeeklyGoalProgress | null;
  options: WeeklyGoalOption[];
  midweek: boolean;
  message: string;
}

const norm = (d: WeeklyCheckin): WeeklyCheckin => ({ ...d, summary: d.summary ?? [], options: d.options ?? [] });

export const coachApi = {
  async weekly(signal?: AbortSignal): Promise<WeeklyCheckin> {
    return norm((await apiClient.get<WeeklyCheckin>('/coach/weekly', { signal })).data);
  },
  async setGoal(goalKey: string): Promise<WeeklyCheckin> {
    return norm((await apiClient.post<WeeklyCheckin>('/coach/weekly-goal', { goal_key: goalKey })).data);
  },
  async clearGoal(): Promise<WeeklyCheckin> {
    return norm((await apiClient.delete<WeeklyCheckin>('/coach/weekly-goal')).data);
  },
};
