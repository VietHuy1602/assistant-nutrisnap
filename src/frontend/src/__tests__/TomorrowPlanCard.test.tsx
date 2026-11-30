import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { TomorrowPlanCard } from '../components/dashboard/TomorrowPlanCard';
import { mealPlanApi, type MealPlan } from '../api/mealPlanApi';

const plan = {
  start_date: '2026-12-01', days: 1, target_calories: 2000, target_protein_g: 100, goal_type: 'maintain', daily_budget_vnd: 0, disclaimer: '',
  plan: [{ date: '2026-12-01', totals: { calories: 1890, protein_g: 0, carbs_g: 0, fat_g: 0, price_vnd: 0 }, meals: [
    { meal_type: 'breakfast', label: 'Bữa sáng', target_calories: 0, totals: {}, items: [{ food_id: 1, food_name: 'Phở bò' }] },
  ] }],
} as unknown as MealPlan;

describe('TomorrowPlanCard', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('stays hidden before 20h', () => {
    const spy = vi.spyOn(mealPlanApi, 'tomorrow');
    const { container } = render(<MemoryRouter><TomorrowPlanCard now={new Date(2026, 10, 30, 19, 59)} /></MemoryRouter>);
    expect(container).toBeEmptyDOMElement();
    expect(spy).not.toHaveBeenCalled();
  });

  it('from 20h shows tomorrow suggestion and accepts it', async () => {
    vi.spyOn(mealPlanApi, 'tomorrow').mockResolvedValue({ date: '2026-12-01', covered: false, suggestion_id: 3, plan, covered_dates: [] });
    const accept = vi.spyOn(mealPlanApi, 'acceptTomorrow').mockResolvedValue({ date: '2026-12-01', covered: true, suggestion_id: null, plan: null, covered_dates: ['2026-12-01'] });
    const user = userEvent.setup();
    render(<MemoryRouter><TomorrowPlanCard now={new Date(2026, 10, 30, 20, 5)} /></MemoryRouter>);
    expect(await screen.findByText('Phở bò')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Đổi món' })).toHaveAttribute('href', '/meal-plan?tomorrow=1');
    await user.click(screen.getByRole('button', { name: 'Đồng ý' }));
    expect(accept).toHaveBeenCalled();
    expect(await screen.findByText('Đã lưu thực đơn ngày mai')).toBeInTheDocument();
  });

  it('shows nothing when tomorrow is already planned', async () => {
    vi.spyOn(mealPlanApi, 'tomorrow').mockResolvedValue({ date: '2026-12-01', covered: true, suggestion_id: null, plan: null, covered_dates: ['2026-12-01'] });
    const { container } = render(<MemoryRouter><TomorrowPlanCard now={new Date(2026, 10, 30, 21, 0)} /></MemoryRouter>);
    await new Promise((r) => setTimeout(r, 0));
    expect(container).toBeEmptyDOMElement();
  });
});
