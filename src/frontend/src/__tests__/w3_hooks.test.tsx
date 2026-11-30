/**
 * src/frontend/src/__tests__/w3_hooks.test.tsx
 * Unit & Integration tests for W3 Custom Hooks:
 * - useRecognizeFood (with 5s slow indicator & abort support)
 * - useMealPreview (400ms debounce & in-flight abort)
 * - useFoodSearch (300ms debounce & min 2 chars)
 * - useCamera (stream lifecycle & unmount track stopping)
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useMealPreview } from '../hooks/useMealPreview';
import { useFoodSearch } from '../hooks/useFoodSearch';
import { mealApi } from '../api/mealApi';
import { foodApi } from '../api/foodApi';
import type { MealItemInput } from '../types/api';

vi.mock('../api/mealApi');
vi.mock('../api/foodApi');

describe('W3 Hooks — useMealPreview', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('7. Debounce 400ms trước khi gọi mealApi.previewMeal', async () => {
    vi.useFakeTimers();

    vi.mocked(mealApi.previewMeal).mockResolvedValue({
      status: 'pending_confirmation',
      meal_type: 'lunch',
      logged_at: '2026-10-23T12:00:00Z',
      nutrition: {
        items: [],
        total_weight_g: 200,
        total_calories: 450,
        total_protein_g: 15,
        total_carbs_g: 80,
        total_fat_g: 5,
        total_estimated_price_vnd: 30000,
        disclaimer: 'Ước tính',
      },
      disclaimer: 'Ước tính',
      success: true,
      total_calories: 450,
    });

    const items: MealItemInput[] = [
      { food_id: 1, food_name: 'Cơm', estimated_gram: 200 },
    ];

    const { result } = renderHook(() => useMealPreview(items, 'lunch'));

    // Ngay lúc đầu chưa gọi
    expect(mealApi.previewMeal).not.toHaveBeenCalled();

    // Tua 300ms: vẫn chưa gọi
    act(() => {
      vi.advanceTimersByTime(300);
    });
    expect(mealApi.previewMeal).not.toHaveBeenCalled();

    // Tua tiếp 100ms (tổng 400ms): gọi API
    await act(async () => {
      vi.advanceTimersByTime(100);
    });

    expect(mealApi.previewMeal).toHaveBeenCalledTimes(1);
    expect(result.current.preview?.total_calories).toBe(450);
  });

  it('8. Không gọi preview khi danh sách món chưa hợp lệ (chưa chọn món / 0g)', async () => {
    vi.useFakeTimers();

    const unlinkedItems: MealItemInput[] = [
      { food_id: null, food_name: 'Chưa chọn', estimated_gram: 100 },
    ];

    renderHook(() => useMealPreview(unlinkedItems, 'lunch'));

    act(() => {
      vi.advanceTimersByTime(500);
    });

    expect(mealApi.previewMeal).not.toHaveBeenCalled();
  });
});

describe('W3 Hooks — useFoodSearch', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it('9. Không tìm kiếm khi từ khóa ít hơn 2 ký tự', async () => {
    vi.useFakeTimers();
    const { result } = renderHook(() => useFoodSearch());

    act(() => {
      result.current.setQuery('p');
      vi.advanceTimersByTime(400);
    });

    expect(foodApi.searchFoods).not.toHaveBeenCalled();
    expect(result.current.results).toHaveLength(0);
  });

  it('10. Debounce 300ms và trả về kết quả tìm kiếm món ăn', async () => {
    vi.useFakeTimers();

    vi.mocked(foodApi.searchFoods).mockResolvedValueOnce({
      total: 1,
      items: [
        {
          id: 1,
          food_name: 'Phở bò',
          calories_per_100g: 135,
          protein_per_100g: 8.2,
          carbs_per_100g: 16.5,
          fat_per_100g: 3.8,
          avg_price_vnd: 45000,
        },
      ],
    });

    const { result } = renderHook(() => useFoodSearch());

    act(() => {
      result.current.setQuery('phở');
    });

    expect(foodApi.searchFoods).not.toHaveBeenCalled();

    await act(async () => {
      vi.advanceTimersByTime(300);
    });

    expect(foodApi.searchFoods).toHaveBeenCalledWith('phở', expect.anything());
    expect(result.current.results).toHaveLength(1);
    expect(result.current.results[0].food_name).toBe('Phở bò');
  });
});
