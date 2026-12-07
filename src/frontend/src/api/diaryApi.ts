/**
 * src/frontend/src/api/diaryApi.ts
 * Checklist món ăn theo thực đơn đã đồng ý: mỗi bữa chụp 1 ảnh chung, nhập số gam từng món để tick.
 * Ảnh tải về bằng apiClient (kèm cookie) rồi tạo object URL, vì thẻ <img> cross-origin
 * trong WebView Android không gửi cookie phiên.
 */

import { apiClient } from './client';
import { ENDPOINTS } from './endpoints';

export type ChecklistMealType = 'breakfast' | 'lunch' | 'snack' | 'dinner';

export interface MealPhotoItem {
  food_id: number;
  grams: number;
  note?: string;
}

export interface ChecklistEntry {
  id: number;
  entry_date: string; // YYYY-MM-DD
  meal_type: ChecklistMealType;
  food_id: number;
  food_name: string;
  note: string | null;
  created_at: string;
  /** Số gam người dùng nhập khi chụp; calo do backend tính từ dữ liệu món (null nếu chưa nhập) */
  grams?: number | null;
  calories?: number | null;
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

export interface RecapPhoto {
  entry_id: number;
  food_name: string;
  entry_date: string;
  note: string | null;
}

export interface WeeklyRecap {
  start: string;
  end: string;
  days_with_ticks: number;
  dishes_ticked: number;
  dishes_planned: number;
  avg_calories: number | null;
  weight_start: number | null;
  weight_end: number | null;
  weight_change: number | null;
  favorite_dish: string | null;
  favorite_count: number;
  notes_count: number;
  photos: RecapPhoto[];
  highlight_notes: RecapPhoto[];
}

export const diaryApi = {
  async getWeekRecap(end: string, signal?: AbortSignal): Promise<WeeklyRecap> {
    const { data } = await apiClient.get<WeeklyRecap>(ENDPOINTS.DIARY_WEEK_RECAP, { params: { end }, signal });
    return { ...data, photos: data.photos ?? [], highlight_notes: data.highlight_notes ?? [] };
  },

  async getDay(date: string, signal?: AbortSignal): Promise<ChecklistDay> {
    const { data } = await apiClient.get<ChecklistDay>(ENDPOINTS.DIARY_DAY, { params: { date }, signal });
    return { ...data, meals: Array.isArray(data.meals) ? data.meals : [] };
  },

  async getMonth(month: string, signal?: AbortSignal): Promise<ChecklistMonth> {
    const { data } = await apiClient.get<ChecklistMonth>(ENDPOINTS.DIARY_MONTH, { params: { month }, signal });
    return { ...data, days: Array.isArray(data.days) ? data.days : [] };
  },

  /** Chụp 1 ảnh cho cả bữa hôm nay: mỗi món đã ăn gửi kèm số gam (bắt buộc) và ghi chú riêng */
  async uploadMealPhoto(mealType: ChecklistMealType, photo: Blob, items: MealPhotoItem[]): Promise<ChecklistEntry[]> {
    const form = new FormData();
    form.append('meal_type', mealType);
    form.append('items', JSON.stringify(items.map((i) => ({ food_id: i.food_id, grams: i.grams, note: i.note?.trim() || null }))));
    const ext = photo.type === 'image/png' ? 'png' : photo.type === 'image/webp' ? 'webp' : 'jpg';
    form.append('photo', photo, `meal.${ext}`);
    const { data } = await apiClient.post<ChecklistEntry[]>(ENDPOINTS.DIARY_MEAL_PHOTO, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },

  async uploadPhoto(mealType: ChecklistMealType, foodId: number, photo: Blob, note: string | undefined, grams: number): Promise<ChecklistEntry> {
    const form = new FormData();
    form.append('meal_type', mealType);
    form.append('food_id', String(foodId));
    form.append('grams', String(grams));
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

  /** Sửa ghi chú và số gam (backend tính lại calo) */
  async updateEntry(entryId: number, changes: { note?: string; grams?: number }): Promise<ChecklistEntry> {
    const body: Record<string, unknown> = {};
    if (changes.note !== undefined) body.note = changes.note.trim() || null;
    if (changes.grams !== undefined) body.grams = changes.grams;
    const { data } = await apiClient.patch<ChecklistEntry>(ENDPOINTS.DIARY_ENTRY(entryId), body);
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
