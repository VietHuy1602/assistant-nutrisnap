/**
 * src/frontend/src/api/buddyApi.ts
 * Bạn đồng hành: mã mời, kết nối và tiến độ tick món hôm nay của nhau.
 */

import { apiClient } from './client';

export interface Buddy {
  link_id: number;
  name: string;
  today_done: number;
  today_total: number;
  days_active_7: number;
}

export interface BuddiesResponse {
  my_code: string;
  max_buddies: number;
  buddies: Buddy[];
}

const normalize = (data: BuddiesResponse): BuddiesResponse => ({ ...data, buddies: Array.isArray(data.buddies) ? data.buddies : [] });

export const buddyApi = {
  async list(signal?: AbortSignal): Promise<BuddiesResponse> {
    const { data } = await apiClient.get<BuddiesResponse>('/buddies', { signal });
    return normalize(data);
  },
  async join(code: string): Promise<BuddiesResponse> {
    const { data } = await apiClient.post<BuddiesResponse>('/buddies/join', { code: code.trim() });
    return normalize(data);
  },
  async resetCode(): Promise<string> {
    const { data } = await apiClient.post<{ my_code: string }>('/buddies/code/reset');
    return data.my_code;
  },
  async remove(linkId: number): Promise<void> {
    await apiClient.delete(`/buddies/${linkId}`);
  },
};
