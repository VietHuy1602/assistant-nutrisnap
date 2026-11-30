import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { ShoppingListPage } from '../pages/ShoppingListPage';
import { mealPlanApi, type ShoppingList } from '../api/mealPlanApi';

const list = (over: Partial<ShoppingList> = {}): ShoppingList => ({
  date: '2026-11-30', has_plan: true, missing_recipes: 1,
  dishes: [
    { food_id: 2, food_name: 'Thịt kho', meal_type: 'lunch', meal_label: 'Bữa trưa', has_recipe: true },
    { food_id: 3, food_name: 'Canh chua', meal_type: 'lunch', meal_label: 'Bữa trưa', has_recipe: false },
  ],
  ingredients: [
    { key: 'nuoc mam', name: 'Nước mắm', amounts: ['2 muỗng (Thịt kho)'], dishes: ['Thịt kho'] },
    { key: 'thit ba chi', name: 'Thịt ba chỉ', amounts: ['200 g (Thịt kho)'], dishes: ['Thịt kho'] },
  ],
  ...over,
});

describe('ShoppingListPage', () => {
  beforeEach(() => window.localStorage.clear());
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('lists ingredients to buy, moves checked items to "Đã mua" and remembers them', async () => {
    vi.spyOn(mealPlanApi, 'shoppingList').mockResolvedValue(list());
    const user = userEvent.setup();
    const view = render(<MemoryRouter><ShoppingListPage /></MemoryRouter>);
    const toBuy = await screen.findByRole('region', { name: 'Cần mua' });
    expect(within(toBuy).getByText('Thịt ba chỉ')).toBeInTheDocument();
    await user.click(within(toBuy).getByRole('checkbox', { name: /Nước mắm/ }));
    expect(within(screen.getByRole('region', { name: 'Đã mua' })).getByText('Nước mắm')).toBeInTheDocument();
    expect(screen.getByText('Đã mua 1/2 nguyên liệu cho 2 món.')).toBeInTheDocument();
    view.unmount();
    render(<MemoryRouter><ShoppingListPage /></MemoryRouter>);
    expect(await screen.findByRole('region', { name: 'Đã mua' })).toHaveTextContent('Nước mắm');
  });

  it('offers to prepare ingredients for dishes without a recipe', async () => {
    const spy = vi.spyOn(mealPlanApi, 'shoppingList').mockResolvedValue(list());
    const user = userEvent.setup();
    render(<MemoryRouter><ShoppingListPage /></MemoryRouter>);
    await user.click(await screen.findByRole('button', { name: 'Soạn nguyên liệu cho các món này' }));
    expect(spy).toHaveBeenLastCalledWith(expect.any(String), true);
  });

  it('points to the meal plan when the day has no plan', async () => {
    vi.spyOn(mealPlanApi, 'shoppingList').mockResolvedValue(list({ has_plan: false, dishes: [], ingredients: [], missing_recipes: 0 }));
    render(<MemoryRouter><ShoppingListPage /></MemoryRouter>);
    expect(await screen.findByRole('link', { name: 'Mở Thực đơn' })).toHaveAttribute('href', '/meal-plan');
  });
});
