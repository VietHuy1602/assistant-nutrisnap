import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { MealDiaryPage } from '../pages/MealDiaryPage';
import { diaryApi, type ChecklistDay, type ChecklistEntry } from '../api/diaryApi';
import { toLocalISODate } from '../utils/date';

vi.mock('../utils/nativeCamera', () => ({ isNativeCameraAvailable: () => false, takeNativePhoto: vi.fn() }));

const today = toLocalISODate(new Date());
const entry = (over: Partial<ChecklistEntry> = {}): ChecklistEntry => ({
  id: 1, entry_date: today, meal_type: 'breakfast', food_id: 10, food_name: 'Phở bò', note: 'Ăn hết', created_at: `${today}T01:00:00Z`, ...over,
});
const day = (tickedBreakfast: boolean, hasPlan = true): ChecklistDay => ({
  date: today, today, has_plan: hasPlan, plan_id: hasPlan ? 3 : null,
  done: tickedBreakfast ? 1 : 0, total: hasPlan ? 3 : 0,
  meals: hasPlan ? [
    { meal_type: 'breakfast', label: 'Bữa sáng', items: [{ food_id: 10, food_name: 'Phở bò', grams: 350, calories: 420, in_plan: true, entry: tickedBreakfast ? entry() : null }] },
    { meal_type: 'lunch', label: 'Bữa trưa', items: [
      { food_id: 20, food_name: 'Cơm trắng', grams: 150, calories: 200, in_plan: true, entry: null },
      { food_id: 21, food_name: 'Cá kho', grams: 120, calories: 250, in_plan: true, entry: null },
    ] },
  ] : [],
});

describe('MealDiaryPage – mỗi bữa chụp 1 ảnh', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('shows one card per meal with a single capture button, and the captured meal with grams and kcal', async () => {
    vi.spyOn(diaryApi, 'getDay').mockResolvedValue({
      ...day(false),
      meals: day(false).meals.map((m) => m.meal_type === 'breakfast'
        ? { ...m, items: [{ ...m.items[0], entry: entry({ grams: 300, calories: 360 }) }] } : m),
    });
    vi.spyOn(diaryApi, 'getMonth').mockResolvedValue({ month: today.slice(0, 7), today, days: [] });
    vi.spyOn(diaryApi, 'getPhotoUrl').mockResolvedValue('blob:photo');
    render(<MemoryRouter><MealDiaryPage /></MemoryRouter>);

    expect(await screen.findByText('Đã chụp 1/2 bữa')).toBeInTheDocument();
    const breakfast = screen.getByRole('region', { name: 'Bữa sáng' });
    expect(within(breakfast).getByText('Đã chụp')).toBeInTheDocument();
    expect(within(breakfast).getByText('300 g')).toBeInTheDocument();
    expect(within(breakfast).getByText('“Ăn hết”')).toBeInTheDocument();
    expect(within(breakfast).getByRole('button', { name: 'Chụp lại bữa sáng' })).toBeEnabled();
    const lunch = screen.getByRole('region', { name: 'Bữa trưa' });
    // Một nút chụp cho cả bữa, không còn nút chụp từng món
    expect(within(lunch).getAllByRole('button', { name: /^Chụp/ })).toHaveLength(1);
    expect(within(lunch).getByRole('button', { name: 'Chụp bữa trưa' })).toBeEnabled();
    expect(screen.queryByText(/Chuỗi/)).toBeNull();
  });

  it('one photo for the whole meal, grams required per eaten dish (no guessing), uploads all dishes together', async () => {
    const getDay = vi.spyOn(diaryApi, 'getDay').mockResolvedValue(day(false));
    vi.spyOn(diaryApi, 'getMonth').mockResolvedValue({ month: today.slice(0, 7), today, days: [] });
    const upload = vi.spyOn(diaryApi, 'uploadMealPhoto').mockResolvedValue([]);
    const user = userEvent.setup();
    render(<MemoryRouter><MealDiaryPage /></MemoryRouter>);

    await user.click(await screen.findByRole('button', { name: 'Chụp bữa trưa' }));
    await user.upload(screen.getByTestId('diary-file-input'), new File(['x'], 'trua.jpg', { type: 'image/jpeg' }));
    const sheet = await screen.findByRole('dialog', { name: 'Lưu ảnh bữa trưa' });
    const save = within(sheet).getByRole('button', { name: 'Lưu bữa trưa' });
    expect(save).toBeDisabled(); // chưa nhập gam thì không lưu được
    await user.type(within(sheet).getByLabelText('Số gam Cơm trắng'), '150');
    expect(save).toBeDisabled(); // còn Cá kho chưa có gam
    await user.click(within(sheet).getByRole('checkbox', { name: 'Đã ăn Cá kho' })); // không ăn Cá kho
    expect(save).toBeEnabled();
    await user.click(within(sheet).getByRole('checkbox', { name: 'Đã ăn Cá kho' })); // ăn lại
    await user.type(within(sheet).getByLabelText('Số gam Cá kho'), '120');
    await user.click(within(sheet).getByRole('button', { name: 'Thêm ghi chú cho Cá kho' }));
    await user.type(within(sheet).getByLabelText('Ghi chú Cá kho'), 'Hơi mặn');
    // calo xem trước = calo/100 g của món trong thực đơn × gam (Cơm 200 kcal/150 g → 150 g = 200 kcal)
    expect(within(sheet).getByText(/Tổng ≈ 450 kcal/)).toBeInTheDocument();
    await user.click(save);

    await waitFor(() => expect(upload).toHaveBeenCalledWith('lunch', expect.any(Blob), [
      { food_id: 20, grams: 150, note: '' },
      { food_id: 21, grams: 120, note: 'Hơi mặn' },
    ]));
    expect(await screen.findByRole('status')).toHaveTextContent('Đã lưu bữa trưa (2 món).');
    expect(getDay.mock.calls.length).toBeGreaterThanOrEqual(2);
  });

  it('points to the meal plan when today has no accepted plan', async () => {
    vi.spyOn(diaryApi, 'getDay').mockResolvedValue(day(false, false));
    vi.spyOn(diaryApi, 'getMonth').mockResolvedValue({ month: today.slice(0, 7), today, days: [] });
    render(<MemoryRouter><MealDiaryPage /></MemoryRouter>);
    expect(await screen.findByText('Hôm nay chưa có thực đơn')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Mở Thực đơn' })).toHaveAttribute('href', '/meal-plan');
  });
});
