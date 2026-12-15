import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { CookingMode } from '../components/cooking/CookingMode';
import { mealPlanApi, type Recipe } from '../api/mealPlanApi';

const recipe: Recipe = {
  food_id: 7, food_name: 'Bò xào cần tây', servings: 1, time_minutes: 20, difficulty: 'Dễ',
  ingredients: [{ name: 'Thịt bò', amount: '120 g' }],
  steps: ['Sơ chế: Thái thịt bò mỏng, ướp tỏi khoảng 10 phút.', 'Phi thơm tỏi, xào bò lửa to 2 đến 3 phút.'],
  step_titles: ['Sơ chế', 'Phi thơm tỏi'],
  step_minutes: [10, 3],
};

describe('CookingMode – nấu từng bước, hỏi AI theo bước', () => {
  beforeEach(() => vi.restoreAllMocks());

  it('chỉ hiện một bước, hỏi AI về đúng bước đó, bấm Hoàn thành mới sang bước sau', async () => {
    const user = userEvent.setup();
    const ask = vi.spyOn(mealPlanApi, 'askCookingStep').mockResolvedValue('Ướp 10–15 phút là đủ thấm.');
    const onClose = vi.fn();
    render(<CookingMode recipe={recipe} onClose={onClose} />);

    expect(screen.getByText('Bước 1/2', { exact: false })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Sơ chế' })).toBeInTheDocument();
    expect(screen.getByText('Thái thịt bò mỏng, ướp tỏi khoảng 10 phút.')).toBeInTheDocument(); // không lặp tên bước
    expect(screen.queryByText(recipe.steps[1])).not.toBeInTheDocument();
    expect(screen.getByText('10:00')).toBeInTheDocument(); // hẹn giờ theo số phút của bước

    await user.type(screen.getByLabelText('Câu hỏi về bước 1'), 'Ướp bao lâu?');
    await user.click(screen.getByRole('button', { name: 'Gửi câu hỏi' }));
    expect(ask).toHaveBeenCalledWith(7, 0, 'Ướp bao lâu?', []);
    expect(await screen.findByText('Ướp 10–15 phút là đủ thấm.')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /Hoàn thành bước/ }));
    expect(screen.getByText(recipe.steps[1])).toBeInTheDocument();
    expect(screen.queryByText('Ướp 10–15 phút là đủ thấm.')).not.toBeInTheDocument(); // hỏi đáp riêng từng bước

    await user.click(screen.getByRole('button', { name: /Hoàn thành món/ }));
    expect(screen.getByRole('heading', { name: /Xong món Bò xào cần tây/ })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Đóng' }));
    expect(onClose).toHaveBeenCalled();
  });

  it('báo lỗi và giữ lại câu hỏi khi AI chưa trả lời được', async () => {
    const user = userEvent.setup();
    vi.spyOn(mealPlanApi, 'askCookingStep').mockRejectedValue({ response: { data: { detail: 'AI chưa trả lời được lúc này, bạn thử hỏi lại sau nhé.' } } });
    render(<CookingMode recipe={recipe} onClose={vi.fn()} />);
    await user.click(screen.getByRole('button', { name: 'Làm sao biết đã xong bước này?' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('AI chưa trả lời được');
    expect(screen.getByLabelText('Câu hỏi về bước 1')).toHaveValue('Làm sao biết đã xong bước này?');
  });
});
