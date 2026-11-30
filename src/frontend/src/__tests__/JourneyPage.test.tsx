import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { JourneyPage } from '../pages/JourneyPage';
import { MemoryCard } from '../components/dashboard/MemoryCard';
import { journeyApi, type Journey } from '../api/journeyApi';
import { diaryApi } from '../api/diaryApi';

const journey: Journey = {
  today: '2026-11-30',
  totals: { dishes: 120, active_days: 40, notes: 25 },
  memories: [
    { label: '1 tuần trước', date: '2026-11-23', photos: [{ entry_id: 1, food_name: 'Phở bò', meal_type: 'breakfast', note: null }] },
    { label: '1 tháng trước', date: '2026-10-30', photos: [{ entry_id: 2, food_name: 'Cá kho', meal_type: 'lunch', note: 'Ngon' }] },
  ],
  milestones: [
    { key: 'dishes_100', title: '100 món đã chụp', description: 'Bộ sưu tập món ăn của bạn ngày càng dày.', date: '2026-11-20', icon: 'sparkles' },
    { key: 'first_photo', title: 'Chụp món đầu tiên', description: 'Khởi đầu hành trình với Phở bò.', date: '2026-10-16', icon: 'camera' },
  ],
};

describe('Journey', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('shows totals, memories and milestones grouped by month', async () => {
    vi.spyOn(journeyApi, 'get').mockResolvedValue(journey);
    vi.spyOn(diaryApi, 'getPhotoUrl').mockResolvedValue('blob:x');
    render(<MemoryRouter><JourneyPage /></MemoryRouter>);
    expect(await screen.findByText('120')).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Ngày này 1 tháng trước' })).toHaveTextContent('Bạn đã ghi: “Ngon”');
    const nov = screen.getByRole('region', { name: 'Tháng 11/2026' });
    expect(within(nov).getByText('100 món đã chụp')).toBeInTheDocument();
    expect(within(screen.getByRole('region', { name: 'Tháng 10/2026' })).getByText('Chụp món đầu tiên')).toBeInTheDocument();
  });

  it('dashboard memory card prefers the oldest memory and hides when there is none', async () => {
    vi.spyOn(diaryApi, 'getPhotoUrl').mockResolvedValue('blob:x');
    const spy = vi.spyOn(journeyApi, 'get').mockResolvedValue(journey);
    const view = render(<MemoryRouter><MemoryCard /></MemoryRouter>);
    expect(await screen.findByText('Ngày này 1 tháng trước')).toBeInTheDocument();
    view.unmount();
    spy.mockResolvedValue({ ...journey, memories: [] });
    const { container } = render(<MemoryRouter><MemoryCard /></MemoryRouter>);
    await new Promise((r) => setTimeout(r, 0));
    expect(container).toBeEmptyDOMElement();
  });
});
