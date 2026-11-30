import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { WeeklyRecapPage } from '../pages/WeeklyRecapPage';
import { diaryApi } from '../api/diaryApi';

describe('WeeklyRecapPage', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('shows the week stats, favourite dish, photos and notes', async () => {
    vi.spyOn(diaryApi, 'getPhotoUrl').mockResolvedValue('blob:x');
    vi.spyOn(diaryApi, 'getWeekRecap').mockResolvedValue({
      start: '2026-11-24', end: '2026-11-30', days_with_ticks: 5, dishes_ticked: 20, dishes_planned: 28,
      avg_calories: 1950, weight_start: 72, weight_end: 71.4, weight_change: -0.6,
      favorite_dish: 'Phở bò', favorite_count: 3, notes_count: 6,
      photos: [{ entry_id: 1, food_name: 'Phở bò', entry_date: '2026-11-30', note: 'Ngon' }],
      highlight_notes: [{ entry_id: 1, food_name: 'Phở bò', entry_date: '2026-11-30', note: 'Ngon' }],
    });
    render(<MemoryRouter><WeeklyRecapPage /></MemoryRouter>);

    expect(await screen.findByText('24/11 – 30/11')).toBeInTheDocument();
    expect(screen.getByText('5/7')).toBeInTheDocument();
    expect(screen.getByText('20 (71%)')).toBeInTheDocument();
    expect(screen.getByText('-0.6 kg')).toBeInTheDocument();
    expect(screen.getByText('Phở bò', { selector: 'strong' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Chia sẻ ảnh tổng kết tuần' })).toBeEnabled();
  });
});
