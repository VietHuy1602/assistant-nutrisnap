/**
 * src/api/healthApi.ts
 * Gửi số bước chân / cân nặng / calo vận động đọc từ Health Connect lên máy chủ, lấy tóm tắt và năng lượng tiêu hao.
 */

import { apiClient } from './client';
import type { HealthReadout } from '../utils/healthConnect';

export interface HealthSummary {
  connected: boolean;
  last_synced_at: string | null;
  today_steps: number | null;
  avg_steps_7: number | null;
  days: Array<{ date: string; steps: number }>;
  latest_weight: number | null;
}

/** Tổng calo đã tiêu thụ trong ngày: BMR (theo phần ngày đã qua) + calo vận động đo được */
export interface EnergyDay {
  date: string;
  has_goal: boolean;
  bmr_day: number | null;
  bmr_so_far: number | null;
  active_kcal: number | null;
  total_burned: number | null;
  activity_bonus: number;
  health_connected: boolean;
}

export interface HealthSyncResult {
  weights_saved: number;
  weights_skipped: number;
  steps_saved: number;
}

export const healthApi = {
  async sync(data: HealthReadout): Promise<HealthSyncResult> {
    const { data: res } = await apiClient.post<HealthSyncResult>('/health/sync', data);
    return res;
  },
  async energy(date: string, signal?: AbortSignal): Promise<EnergyDay> {
    const { data } = await apiClient.get<EnergyDay>('/health/energy', { params: { target_date: date }, signal });
    return data;
  },
  async summary(signal?: AbortSignal): Promise<HealthSummary> {
    const { data } = await apiClient.get<HealthSummary>('/health/summary', { signal });
    return { ...data, days: data.days ?? [] };
  },
};
