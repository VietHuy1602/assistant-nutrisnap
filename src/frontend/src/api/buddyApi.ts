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
  cheered_today: boolean;
  level_name?: string;
}

export interface Cheer {
  id: number;
  from_name: string;
  message: string;
  created_at: string;
  read: boolean;
}

export interface GroupChallenge {
  id: number;
  kind: 'active_days' | 'team_dishes';
  title: string;
  target: number;
  unit: string;
  team: boolean;
  start_date: string;
  end_date: string;
  days_left: number;
  team_value: number;
  completed: boolean;
  active: boolean;
  members: Array<{ name: string; is_me: boolean; value: number; done: boolean }>;
}

export const GROUP_KINDS: Array<{ kind: GroupChallenge['kind']; title: string; description: string }> = [
  { kind: 'active_days', title: 'Mỗi người chụp món 5/7 ngày', description: 'Cả nhóm cùng hoàn thành khi ai cũng có 5 ngày chụp món.' },
  { kind: 'team_dishes', title: 'Cả nhóm chụp 100 món', description: 'Cộng dồn số món mọi người chụp trong 7 ngày.' },
];

export interface BuddiesResponse {
  my_code: string;
  max_buddies: number;
  buddies: Buddy[];
  cheers: Cheer[];
  unread_cheers: number;
  cheer_options: Record<string, string>;
}

const normalize = (data: BuddiesResponse): BuddiesResponse => ({
  ...data,
  buddies: Array.isArray(data.buddies) ? data.buddies : [],
  cheers: Array.isArray(data.cheers) ? data.cheers : [],
  unread_cheers: data.unread_cheers ?? 0,
  cheer_options: data.cheer_options ?? {},
});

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
  async cheer(linkId: number, kind: string): Promise<BuddiesResponse> {
    const { data } = await apiClient.post<BuddiesResponse>(`/buddies/${linkId}/cheer`, { kind });
    return normalize(data);
  },
  async markCheersRead(): Promise<BuddiesResponse> {
    const { data } = await apiClient.post<BuddiesResponse>('/buddies/cheers/read');
    return normalize(data);
  },
  async groups(signal?: AbortSignal): Promise<GroupChallenge[]> {
    const { data } = await apiClient.get<GroupChallenge[]>('/buddies/groups', { signal });
    return Array.isArray(data) ? data : [];
  },
  async createGroup(kind: GroupChallenge['kind'], linkIds: number[]): Promise<GroupChallenge[]> {
    const { data } = await apiClient.post<GroupChallenge[]>('/buddies/groups', { kind, link_ids: linkIds });
    return data;
  },
  async leaveGroup(id: number): Promise<GroupChallenge[]> {
    const { data } = await apiClient.post<GroupChallenge[]>(`/buddies/groups/${id}/leave`);
    return data;
  },
  async remove(linkId: number): Promise<void> {
    await apiClient.delete(`/buddies/${linkId}`);
  },
};
