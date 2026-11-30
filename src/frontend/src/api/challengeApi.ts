/**
 * src/frontend/src/api/challengeApi.ts
 * Thử thách ngắn hạn & huy hiệu (tính từ checklist ảnh món theo thực đơn).
 */

import { apiClient } from './client';

export interface Challenge {
  id: string;
  title: string;
  description: string;
  icon: string;
  progress: number;
  target: number;
  completed: boolean;
  badge_earned_on: string | null;
}

export interface ChallengesResponse {
  today: string;
  challenges: Challenge[];
  badges_earned: number;
}

export const challengeApi = {
  async list(signal?: AbortSignal): Promise<ChallengesResponse> {
    const { data } = await apiClient.get<ChallengesResponse>('/challenges', { signal });
    return { ...data, challenges: Array.isArray(data.challenges) ? data.challenges : [] };
  },
};
