/**
 * src/frontend/src/api/diaryApi.ts
 * Checklist món ăn theo thực đơn đã đồng ý: chụp ảnh từng món (kèm ghi chú) để tick.
 * Ảnh tải về bằng apiClient (kèm cookie) rồi tạo object URL, vì thẻ <img> cross-origin
 * trong WebView Android không gửi cookie phiên.
 */

import { apiClient } from './client';
import { ENDPOINTS } from './endpoints';

export type ChecklistMealType = 'breakfast' | 'lunch' | 'snack' | 'dinner';

export interface ChecklistEntry {
  id: number;
  entry_date: string; // YYYY-MM-DD
  meal_type: ChecklistMealType;
  food_id: number;
  food_name: string;
  note: string | null;
  created_at: string;
}

export interface ChecklistItem {
  food_id: number;
  food_name: string;
  grams?: number | null;
  calories?: number | null;
  in_plan: boolean;
  entry: ChecklistEntry | null;
}

export interface ChecklistMeal {
  meal_type: ChecklistMealType;
  label: string;
  items: ChecklistItem[];
}

export interface ChecklistDay {
  date: string;
  today: string;
  has_plan: boolean;
  plan_id: number | null;
  meals: ChecklistMeal[];
  done: number;
  total: number;
}

export interface ChecklistMonth {
  month: string;
  today: string;
  days: Array<{ date: string; done: number; total: number }>;
}

export const diaryApi = {
  async getDay(date: string, signal?: AbortSignal): Promise<ChecklistDay> {
    const { data } = await apiClient.get<ChecklistDay>(ENDPOINTS.DIARY_DAY, { params: { date }, signal });
    return { ...data, meals: Array.isArray(data.meals) ? data.meals : [] };
  },

  async getMonth(month: string, signal?: AbortSignal): Promise<ChecklistMonth> {
    const { data } = await apiClient.get<ChecklistMonth>(ENDPOINTS.DIARY_MONTH, { params: { month }, signal });
    return { ...data, days: Array.isArray(data.days) ? data.days : [] };
  },

  async uploadPhoto(mealType: ChecklistMealType, foodId: number, photo: Blob, note?: string): Promise<ChecklistEntry> {
    const form = new FormData();
    form.append('meal_type', mealType);
    form.append('food_id', String(foodId));
    if (note && note.trim()) form.append('note', note.trim());
    const ext = photo.type === 'image/png' ? 'png' : photo.type === 'image/webp' ? 'webp' : 'jpg';
    form.append('photo', photo, `dish.${ext}`);
    // apiClient mặc định gửi JSON: phải đặt multipart để axios gửi FormData kèm boundary
    const { data } = await apiClient.post<ChecklistEntry>(ENDPOINTS.DIARY_ENTRIES, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },

  async updateNote(entryId: number, note: string): Promise<ChecklistEntry> {
    const { data } = await apiClient.patch<ChecklistEntry>(ENDPOINTS.DIARY_ENTRY(entryId), { note: note.trim() || null });
    return data;
  },

  async getPhotoUrl(entryId: number, signal?: AbortSignal): Promise<string> {
    const { data } = await apiClient.get<Blob>(ENDPOINTS.DIARY_PHOTO(entryId), { responseType: 'blob', signal });
    return URL.createObjectURL(data);
  },

  async deleteEntry(entryId: number): Promise<void> {
    await apiClient.delete(ENDPOINTS.DIARY_ENTRY(entryId));
  },
};
