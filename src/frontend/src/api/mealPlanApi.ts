/**
 * src/frontend/src/api/mealPlanApi.ts
 * Thực đơn gợi ý: tạo, đổi món không thích, lưu thực đơn đã đồng ý. Số liệu do backend tính sẵn.
 */

import { apiClient } from './client';

export type MealType = 'breakfast' | 'lunch' | 'snack' | 'dinner';

export interface PlanItem {
  food_id: number;
  food_name: string;
  role: 'main' | 'rice' | 'protein' | 'veg' | 'soup' | 'snack' | 'side';
  grams: number;
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  price_vnd: number;
}

export interface PlanTotals {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  price_vnd: number;
}

export interface PlanMeal {
  meal_type: MealType;
  label: string;
  items: PlanItem[];
  totals: PlanTotals;
  target_calories: number;
}

export interface PlanDay {
  date: string;
  meals: PlanMeal[];
  totals: PlanTotals;
}

export interface Recipe {
  food_id: number;
  food_name: string;
  servings: number;
  time_minutes: number;
  difficulty: string;
  ingredients: Array<{ name: string; amount: string }>;
  steps: string[];
  /** tên ngắn từng bước (phần tổng quát) */
  step_titles?: string[];
  /** số phút ghi trong từng bước, để gợi ý hẹn giờ khi nấu */
  step_minutes?: Array<number | null>;
  tip?: string;
}

export interface CookTurn {
  q: string;
  a: string;
}

export type ReplaceReason = 'taste' | 'ingredient' | 'allergy' | 'too_heavy' | 'too_expensive' | 'hard_to_cook' | 'ate_recently' | 'other';

export const REPLACE_REASONS: Array<{ key: ReplaceReason; label: string }> = [
  { key: 'taste', label: 'Không hợp khẩu vị' },
  { key: 'ingredient', label: 'Không thích nguyên liệu chính' },
  { key: 'allergy', label: 'Dị ứng / không ăn được' },
  { key: 'too_heavy', label: 'Nhiều calo, nhiều dầu mỡ' },
  { key: 'too_expensive', label: 'Giá quá cao' },
  { key: 'hard_to_cook', label: 'Khó nấu, mất thời gian' },
  { key: 'ate_recently', label: 'Mới ăn gần đây' },
  { key: 'other', label: 'Lý do khác' },
];

export interface MealPlan {
  start_date: string;
  days: number;
  target_calories: number;
  target_protein_g: number;
  goal_type: string;
  daily_budget_vnd: number;
  plan: PlanDay[];
  disclaimer: string;
  replace_message?: string;
}

export interface NoteInsight {
  food_id: number;
  food_name: string;
  kind: 'avoid' | 'smaller' | 'prefer';
  reason: string;
  count: number;
  message: string;
}

export interface TomorrowSuggestion {
  date: string;
  covered: boolean;
  suggestion_id: number | null;
  plan: MealPlan | null;
  covered_dates: string[];
}

export interface ShoppingIngredient {
  key: string;
  name: string;
  amounts: string[];
  dishes: string[];
}

export interface ShoppingList {
  date: string;
  has_plan: boolean;
  dishes: Array<{ food_id: number; food_name: string; meal_type: MealType; meal_label: string; has_recipe: boolean }>;
  ingredients: ShoppingIngredient[];
  missing_recipes: number;
}

export const mealPlanApi = {
  async insights(): Promise<NoteInsight[]> {
    const res = await apiClient.get<{ insights: NoteInsight[] }>('/meal-plan/insights');
    return Array.isArray(res.data?.insights) ? res.data.insights : [];
  },
  async generate(days: number): Promise<MealPlan> {
    const res = await apiClient.post<MealPlan>('/meal-plan/generate', { days });
    return res.data;
  },
  async replace(plan: MealPlan, dayIndex: number, mealType: MealType, foodId: number, reason: ReplaceReason = 'taste', note?: string): Promise<MealPlan> {
    const { replace_message: _ignored, ...clean } = plan;
    const res = await apiClient.post<MealPlan>('/meal-plan/replace', { plan: clean, day_index: dayIndex, meal_type: mealType, food_id: foodId, reason, note });
    return res.data;
  },
  async regenerateDays(plan: MealPlan, dayIndexes: number[]): Promise<MealPlan> {
    const { replace_message: _ignored, ...clean } = plan;
    const res = await apiClient.post<MealPlan>('/meal-plan/regenerate-days', { plan: clean, day_indexes: dayIndexes });
    return res.data;
  },
  async recipe(foodId: number): Promise<Recipe> {
    const res = await apiClient.get<Recipe>(`/meal-plan/recipe/${foodId}`);
    return res.data;
  },
  /** Hỏi AI về đúng bước đang nấu (kèm vài câu hỏi trước đó ở bước này) */
  async askCookingStep(foodId: number, stepIndex: number, question: string, history: CookTurn[] = []): Promise<string> {
    const res = await apiClient.post<{ answer: string }>(`/meal-plan/recipe/${foodId}/ask`, {
      step_index: stepIndex, question, history: history.slice(-3),
    });
    return res.data.answer;
  },
  async accept(plan: MealPlan): Promise<void> {
    await apiClient.post('/meal-plan/accept', { plan });
  },
  /** Gợi ý thực đơn ngày mai (chỉ khi ngày mai chưa có thực đơn đã đồng ý). */
  async tomorrow(regenerate = false): Promise<TomorrowSuggestion> {
    const res = await apiClient.get<TomorrowSuggestion>('/meal-plan/tomorrow', { params: regenerate ? { regenerate: true } : undefined });
    return { ...res.data, covered_dates: res.data.covered_dates ?? [] };
  },
  async acceptTomorrow(): Promise<TomorrowSuggestion> {
    const res = await apiClient.post<TomorrowSuggestion>('/meal-plan/tomorrow/accept');
    return res.data;
  },
  /** Nguyên liệu cần mua cho các món CHƯA tick trong ngày. generate=true: tạo công thức (AI) cho món còn thiếu. */
  async shoppingList(date?: string, generate = false): Promise<ShoppingList> {
    const params: Record<string, string | boolean> = {};
    if (date) params.date = date;
    if (generate) params.generate = true;
    const res = await apiClient.get<ShoppingList>('/meal-plan/shopping-list', { params, timeout: generate ? 60_000 : undefined });
    return { ...res.data, dishes: res.data.dishes ?? [], ingredients: res.data.ingredients ?? [] };
  },
  async current(): Promise<MealPlan | null> {
    const res = await apiClient.get<{ plan: MealPlan | null }>('/meal-plan/current');
    return res.data.plan;
  },
};
