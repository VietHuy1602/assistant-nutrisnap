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

describe('MealDiaryPage – chụp từng món trong thực đơn', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('lists planned dishes, ticks the photographed one with its note, and has no streak', async () => {
    vi.spyOn(diaryApi, 'getDay').mockResolvedValue(day(true));
    vi.spyOn(diaryApi, 'getMonth').mockResolvedValue({ month: today.slice(0, 7), today, days: [] });
    vi.spyOn(diaryApi, 'getPhotoUrl').mockResolvedValue('blob:photo');
    render(<MemoryRouter><MealDiaryPage /></MemoryRouter>);

    expect(await screen.findByText('Đã chụp 1/3 món')).toBeInTheDocument();
    const breakfast = screen.getByRole('region', { name: 'Bữa sáng' });
    expect(within(breakfast).getByRole('img', { name: 'Đã tick' })).toBeInTheDocument();
    expect(within(breakfast).getByText('“Ăn hết”')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Chụp Cá kho' })).toBeEnabled();
    expect(screen.queryByText(/Chuỗi/)).toBeNull();
  });

  it('requires the eaten grams after the photo (no guessing), then uploads it with the note', async () => {
    const getDay = vi.spyOn(diaryApi, 'getDay').mockResolvedValue(day(false));
    vi.spyOn(diaryApi, 'getMonth').mockResolvedValue({ month: today.slice(0, 7), today, days: [] });
    const upload = vi.spyOn(diaryApi, 'uploadPhoto').mockResolvedValue(entry({ id: 9, meal_type: 'lunch', food_id: 21, food_name: 'Cá kho' }));
    const user = userEvent.setup();
    render(<MemoryRouter><MealDiaryPage /></MemoryRouter>);

    await user.click(await screen.findByRole('button', { name: 'Chụp Cá kho' }));
    await user.upload(screen.getByTestId('diary-file-input'), new File(['x'], 'ca.jpg', { type: 'image/jpeg' }));
    const sheet = await screen.findByRole('dialog', { name: 'Ghi chú cho Cá kho' });
    await user.type(within(sheet).getByLabelText('Ghi chú'), 'Hơi mặn');
    const save = within(sheet).getByRole('button', { name: 'Lưu & tick' });
    expect(save).toBeDisabled(); // chưa nhập số gam thì không lưu được
    await user.type(within(sheet).getByLabelText(/Bạn đã ăn bao nhiêu gam/), '180');
    await user.click(save);

    await waitFor(() => expect(upload).toHaveBeenCalledWith('lunch', 21, expect.any(Blob), 'Hơi mặn', 180));
    expect(await screen.findByRole('status')).toHaveTextContent('Đã tick “Cá kho”!');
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
