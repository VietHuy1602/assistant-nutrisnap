/**
 * src/api/healthApi.ts
 * Gửi số bước chân / cân nặng đọc từ Health Connect lên máy chủ và lấy tóm tắt.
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
  async summary(signal?: AbortSignal): Promise<HealthSummary> {
    const { data } = await apiClient.get<HealthSummary>('/health/summary', { signal });
    return { ...data, days: data.days ?? [] };
  },
};
