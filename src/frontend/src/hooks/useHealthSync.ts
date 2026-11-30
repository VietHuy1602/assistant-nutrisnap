/**
 * src/hooks/useHealthSync.ts
 * Tự đồng bộ Health Connect khi mở / quay lại app (nếu người dùng đã bật), tối đa 30 phút một lần.
 */

import { useEffect } from 'react';
import { healthApi } from '../api/healthApi';
import { hasHealthPermissions, healthAvailability, isAutoSyncOn, lastLocalSync, markLocalSync, readHealthData } from '../utils/healthConnect';

const MIN_INTERVAL_MS = 30 * 60 * 1000;
export const HEALTH_SYNCED_EVENT = 'nutrisnap:health-synced';

export async function syncHealthNow(days = 30) {
  const data = await readHealthData(days);
  const result = await healthApi.sync(data);
  markLocalSync();
  window.dispatchEvent(new Event(HEALTH_SYNCED_EVENT));
  return result;
}

export function useHealthSync(enabled: boolean): void {
  useEffect(() => {
    if (!enabled) return;
    let running = false;
    const maybeSync = async () => {
      if (running || !isAutoSyncOn() || Date.now() - lastLocalSync() < MIN_INTERVAL_MS) return;
      running = true;
      try {
        if ((await healthAvailability()) !== 'available' || !(await hasHealthPermissions())) return;
        await syncHealthNow(7);
      } catch {
        // Mất mạng hoặc Health Connect lỗi: thử lại lần sau
      } finally {
        running = false;
      }
    };
    void maybeSync();
    const onVisible = () => {
      if (document.visibilityState === 'visible') void maybeSync();
    };
    document.addEventListener('visibilitychange', onVisible);
    return () => document.removeEventListener('visibilitychange', onVisible);
  }, [enabled]);
}
