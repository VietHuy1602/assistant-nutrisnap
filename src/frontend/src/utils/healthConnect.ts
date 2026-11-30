/**
 * src/utils/healthConnect.ts
 * Đọc số bước chân và cân nặng từ Health Connect (Android) qua plugin capacitor-health.
 * Chỉ xin 2 quyền đọc: READ_STEPS, READ_WEIGHT. Trên web: không hỗ trợ.
 */

import { Capacitor } from '@capacitor/core';
import type { HealthPermission } from 'capacitor-health';

export type HealthAvailability = 'unsupported' | 'unavailable' | 'available';
const PERMISSIONS: HealthPermission[] = ['READ_STEPS', 'READ_WEIGHT'];

// Bọc plugin trong object: plugin Capacitor là Proxy, nếu trả thẳng từ hàm async thì `await`
// sẽ gọi Proxy.then() sang native và treo mãi.
const plugin = async () => {
  const mod = await import('capacitor-health');
  return { Health: mod.Health };
};
const pad = (n: number) => String(n).padStart(2, '0');
const localDay = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

export async function healthAvailability(): Promise<HealthAvailability> {
  if (!Capacitor.isNativePlatform() || Capacitor.getPlatform() !== 'android') return 'unsupported';
  try {
    const { available } = await (await plugin()).Health.isHealthAvailable();
    return available ? 'available' : 'unavailable';
  } catch {
    return 'unavailable';
  }
}

// Android trả { permissions: { READ_STEPS: true, ... } }; kiểu khai báo của plugin là mảng các object
const allGranted = (res: { permissions: unknown }) => {
  const raw = res.permissions;
  const entries: Array<Record<string, boolean>> = Array.isArray(raw) ? raw : raw && typeof raw === 'object' ? [raw as Record<string, boolean>] : [];
  return PERMISSIONS.every((p) => entries.some((entry) => entry[p] === true));
};

export async function hasHealthPermissions(): Promise<boolean> {
  try {
    return allGranted(await (await plugin()).Health.checkHealthPermissions({ permissions: PERMISSIONS }));
  } catch {
    return false;
  }
}

export async function requestHealthPermissions(): Promise<boolean> {
  try {
    return allGranted(await (await plugin()).Health.requestHealthPermissions({ permissions: PERMISSIONS }));
  } catch {
    return false;
  }
}

export async function openHealthConnectSettings(): Promise<void> {
  await (await plugin()).Health.openHealthConnectSettings();
}

export async function installHealthConnect(): Promise<void> {
  await (await plugin()).Health.showHealthConnectInPlayStore();
}

export interface HealthReadout {
  weights: Array<{ date: string; kg: number }>;
  steps: Array<{ date: string; steps: number }>;
}

/** Đọc dữ liệu `days` ngày gần nhất: tổng bước chân theo ngày và các lần cân. */
export async function readHealthData(days = 30, now: Date = new Date()): Promise<HealthReadout> {
  const { Health } = await plugin();
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate() - (days - 1));
  const range = { startDate: start.toISOString(), endDate: now.toISOString() };
  const [stepsRes, weightRes] = await Promise.all([
    Health.queryAggregated({ ...range, dataType: 'steps', bucket: 'day' }).catch(() => ({ aggregatedData: [] })),
    Health.queryRecords({ ...range, dataType: 'weight' }).catch(() => ({ records: [] })),
  ]);
  return {
    steps: stepsRes.aggregatedData
      .map((s) => ({ date: localDay(new Date(s.startDate)), steps: Math.round(s.value) }))
      .filter((s) => s.steps > 0),
    weights: weightRes.records
      .map((r) => ({ date: localDay(new Date(r.startDate)), kg: Math.round(r.value * 10) / 10 }))
      .filter((w) => w.kg > 0),
  };
}

const AUTO_KEY = 'nutrisnap-health-autosync';
const LAST_KEY = 'nutrisnap-health-last-sync';

export function isAutoSyncOn(): boolean {
  try {
    return window.localStorage.getItem(AUTO_KEY) === 'on';
  } catch {
    return false;
  }
}

export function setAutoSync(on: boolean): void {
  try {
    window.localStorage.setItem(AUTO_KEY, on ? 'on' : 'off');
  } catch {
    // bỏ qua
  }
}

export function lastLocalSync(): number {
  try {
    return Number(window.localStorage.getItem(LAST_KEY) || 0);
  } catch {
    return 0;
  }
}

export function markLocalSync(at = Date.now()): void {
  try {
    window.localStorage.setItem(LAST_KEY, String(at));
  } catch {
    // bỏ qua
  }
}
