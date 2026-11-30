import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ManualEntryPanel } from '../components/meal/ManualEntryPanel';

describe('Capture presentation and existing interactions', () => {
  it('exposes manual meal selection state without enabling an empty meal', async () => {
    const user = userEvent.setup();
    const dispatch = vi.fn();
    render(<ManualEntryPanel mealType="lunch" items={[]} dispatch={dispatch} onProceedToReview={vi.fn()} />);
    expect(screen.getByRole('button', { name: /Bữa Trưa/ })).toHaveAttribute('aria-pressed', 'true');
    await user.click(screen.getByRole('button', { name: /Bữa Sáng/ }));
    expect(dispatch).toHaveBeenCalledWith({ type: 'SET_MEAL_TYPE', mealType: 'breakfast' });
    expect(screen.getByRole('button', { name: 'Tiếp tục kiểm tra khẩu phần' })).toBeDisabled();
  });
});
