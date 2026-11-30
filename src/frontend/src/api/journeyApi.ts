/**
 * src/frontend/src/api/journeyApi.ts
 * Hành trình của tôi: "Ngày này…" và các cột mốc.
 */

import { apiClient } from './client';

export interface MemoryGroup {
  label: string;
  date: string;
  photos: Array<{ entry_id: number; food_name: string; meal_type: string; note: string | null }>;
}

export interface Milestone {
  key: string;
  title: string;
  description: string;
  date: string;
  icon: 'camera' | 'calendar' | 'check' | 'scale' | 'target' | 'users' | 'award' | 'sparkles' | string;
}

export interface Journey {
  today: string;
  memories: MemoryGroup[];
  milestones: Milestone[];
  totals: { dishes: number; active_days: number; notes: number };
}

export const journeyApi = {
  async get(signal?: AbortSignal): Promise<Journey> {
    const { data } = await apiClient.get<Journey>('/journey', { signal });
    return { ...data, memories: data.memories ?? [], milestones: data.milestones ?? [] };
  },
};
