import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';

vi.mock('../utils/healthConnect', async (orig) => {
  const actual = await orig<typeof import('../utils/healthConnect')>();
  return {
    ...actual,
    healthAvailability: vi.fn(),
    hasHealthPermissions: vi.fn(),
    requestHealthPermissions: vi.fn(),
    readHealthData: vi.fn(),
    openHealthConnectSettings: vi.fn(),
    installHealthConnect: vi.fn(),
  };
});

import * as hc from '../utils/healthConnect';
import { HealthConnectPage } from '../pages/HealthConnectPage';
import { StepsCard } from '../components/dashboard/StepsCard';
import { healthApi } from '../api/healthApi';

const summary = { connected: true, last_synced_at: '2026-11-30T08:00:00Z', today_steps: 6500, avg_steps_7: 7800, latest_weight: 72, days: [
  { date: '2026-11-29', steps: 9100 }, { date: '2026-11-30', steps: 6500 }] };

describe('Health Connect', () => {
  beforeEach(() => window.localStorage.clear());
  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it('explains it is Android-only on the web', async () => {
    vi.mocked(hc.healthAvailability).mockResolvedValue('unsupported');
    vi.spyOn(healthApi, 'summary').mockResolvedValue({ ...summary, connected: false });
    render(<MemoryRouter><HealthConnectPage /></MemoryRouter>);
    expect(await screen.findByText(/chỉ có trên ứng dụng NutriSnap cho Android/)).toBeInTheDocument();
  });

  it('connects: asks permission, turns on auto sync and syncs steps + weight', async () => {
    vi.mocked(hc.healthAvailability).mockResolvedValue('available');
    vi.mocked(hc.hasHealthPermissions).mockResolvedValue(false);
    vi.mocked(hc.requestHealthPermissions).mockResolvedValue(true);
    vi.mocked(hc.readHealthData).mockResolvedValue({ steps: [{ date: '2026-11-30', steps: 6500 }], weights: [{ date: '2026-11-30', kg: 72 }], active_calories: [] });
    vi.spyOn(healthApi, 'summary').mockResolvedValue(summary);
    const sync = vi.spyOn(healthApi, 'sync').mockResolvedValue({ steps_saved: 1, weights_saved: 1, weights_skipped: 0 });
    const user = userEvent.setup();
    render(<MemoryRouter><HealthConnectPage /></MemoryRouter>);
    await user.click(await screen.findByRole('button', { name: 'Kết nối Health Connect' }));
    expect(sync).toHaveBeenCalledWith({ steps: [{ date: '2026-11-30', steps: 6500 }], weights: [{ date: '2026-11-30', kg: 72 }], active_calories: [] });
    expect(await screen.findByText('Đã đồng bộ 1 ngày bước chân, 1 lần cân.')).toBeInTheDocument();
    expect(screen.getByRole('switch', { name: 'Tự đồng bộ khi mở app' })).toHaveAttribute('aria-checked', 'true');
    expect(hc.isAutoSyncOn()).toBe(true);
  });

  it('dashboard steps card appears only when connected', async () => {
    const spy = vi.spyOn(healthApi, 'summary').mockResolvedValue(summary);
    const view = render(<MemoryRouter><StepsCard /></MemoryRouter>);
    expect(await screen.findByRole('link', { name: /6\.500 bước hôm nay/ })).toHaveAttribute('href', '/health');
    view.unmount();
    spy.mockResolvedValue({ ...summary, connected: false });
    const { container } = render(<MemoryRouter><StepsCard /></MemoryRouter>);
    await new Promise((r) => setTimeout(r, 0));
    expect(container).toBeEmptyDOMElement();
  });
});
