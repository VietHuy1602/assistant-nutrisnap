import { describe, expect, it, vi } from 'vitest';
import { renderHook } from '@testing-library/react';
import { closeTopOverlay, overlayCount, useBackClose } from '../app/backStack';

describe('backStack (nút Back Android đóng lớp phủ trên cùng)', () => {
  it('closes the most recently opened overlay first and unregisters on close', () => {
    const a = vi.fn();
    const b = vi.fn();
    const first = renderHook(({ open }) => useBackClose(open, a), { initialProps: { open: true } });
    const second = renderHook(({ open }) => useBackClose(open, b), { initialProps: { open: true } });
    expect(overlayCount()).toBe(2);
    expect(closeTopOverlay()).toBe(true);
    expect(b).toHaveBeenCalledTimes(1);
    expect(a).not.toHaveBeenCalled();
    second.rerender({ open: false });
    expect(overlayCount()).toBe(1);
    first.unmount();
    expect(overlayCount()).toBe(0);
    expect(closeTopOverlay()).toBe(false);
  });
});
