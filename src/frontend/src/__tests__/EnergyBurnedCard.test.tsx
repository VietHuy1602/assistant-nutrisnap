import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { EnergyBurnedSection as EnergyBurnedCard } from '../components/dashboard/EnergyBurnedCard';
import { healthApi, type EnergyDay } from '../api/healthApi';

const energy = (over: Partial<EnergyDay> = {}): EnergyDay => ({
  date: '2026-12-01', has_goal: true, bmr_day: 1440, bmr_so_far: 720, active_kcal: 420, total_burned: 1140,
  activity_bonus: 210, health_connected: true, ...over,
});

describe('Tổng calo đã tiêu thụ', () => {
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('shows BMR + measured activity and the capped eat-back bonus', async () => {
    vi.spyOn(healthApi, 'energy').mockResolvedValue(energy());
    render(<MemoryRouter><EnergyBurnedCard date="2026-12-01" isToday /></MemoryRouter>);
    expect(await screen.findByText('1.140')).toBeInTheDocument();
    expect(screen.getByText('Cơ thể nghỉ').nextSibling).toHaveTextContent('720');
    expect(screen.getByText('Vận động').nextSibling).toHaveTextContent('420');
    expect(screen.getByText('+210 kcal')).toBeInTheDocument();
  });

  it('never invents activity calories: points to Health Connect when there is no measured data', async () => {
    vi.spyOn(healthApi, 'energy').mockResolvedValue(energy({ active_kcal: null, total_burned: 720, activity_bonus: 0, health_connected: false }));
    render(<MemoryRouter><EnergyBurnedCard date="2026-12-01" isToday /></MemoryRouter>);
    expect(await screen.findByText('Chưa có')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Kết nối sức khỏe để cộng calo vận động/ })).toHaveAttribute('href', '/health');
  });

  it('is hidden without a goal (no BMR to compute from)', async () => {
    vi.spyOn(healthApi, 'energy').mockResolvedValue(energy({ has_goal: false, bmr_day: null, bmr_so_far: null, total_burned: null }));
    const { container } = render(<MemoryRouter><EnergyBurnedCard date="2026-12-01" isToday /></MemoryRouter>);
    await new Promise((r) => setTimeout(r, 0));
    expect(container).toBeEmptyDOMElement();
  });
});
