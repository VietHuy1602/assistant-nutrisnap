/**
 * src/frontend/src/api/coachApi.ts
 * Coach tổng kết tuần và mục tiêu nhỏ mỗi tuần.
 */

import { apiClient } from './client';

export interface WeeklyGoalProgress {
  key: string;
  title: string;
  target: number;
  value: number;
  unit: string;
  done: boolean;
}

export interface WeeklyCheckin {
  today: string;
  goal_week_start: string;
  goal_week_end: string;
  stage: 'pick' | 'tracking' | 'done';
  starts_tomorrow: boolean;
  summary: string[];
  goal: WeeklyGoalProgress | null;
  options: Array<{ key: string; title: string; reason: string }>;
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
