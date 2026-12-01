/**
 * src/utils/healthConnect.ts
 * Đọc số bước chân, cân nặng và calo vận động (do điện thoại/đồng hồ đo) từ Health Connect (Android)
 * qua plugin capacitor-health. Chỉ xin quyền đọc. Trên web: không hỗ trợ.
 * Bắt buộc: READ_STEPS, READ_WEIGHT. Tùy chọn: READ_ACTIVE_CALORIES (không cho thì vẫn đồng bộ bước chân, cân nặng).
 */

import { Capacitor } from '@capacitor/core';
import type { HealthPermission } from 'capacitor-health';

export type HealthAvailability = 'unsupported' | 'unavailable' | 'available';
const PERMISSIONS: HealthPermission[] = ['READ_STEPS', 'READ_WEIGHT']; // bắt buộc
const REQUESTED: HealthPermission[] = [...PERMISSIONS, 'READ_ACTIVE_CALORIES']; // xin cả quyền tùy chọn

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
    return allGranted(await (await plugin()).Health.requestHealthPermissions({ permissions: REQUESTED }));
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
  /** Calo vận động mỗi ngày do thiết bị đo (rỗng nếu chưa cấp quyền hoặc không có nguồn ghi) */
  active_calories: Array<{ date: string; kcal: number }>;
}

/** Đọc dữ liệu `days` ngày gần nhất: tổng bước chân theo ngày và các lần cân. */
export async function readHealthData(days = 30, now: Date = new Date()): Promise<HealthReadout> {
  const { Health } = await plugin();
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate() - (days - 1));
  const range = { startDate: start.toISOString(), endDate: now.toISOString() };
  const [stepsRes, weightRes, activeRes] = await Promise.all([
    Health.queryAggregated({ ...range, dataType: 'steps', bucket: 'day' }).catch(() => ({ aggregatedData: [] })),
    Health.queryRecords({ ...range, dataType: 'weight' }).catch(() => ({ records: [] })),
    Health.queryAggregated({ ...range, dataType: 'active-calories', bucket: 'day' }).catch(() => ({ aggregatedData: [] })),
  ]);
  return {
    steps: stepsRes.aggregatedData
      .map((s) => ({ date: localDay(new Date(s.startDate)), steps: Math.round(s.value) }))
      .filter((s) => s.steps > 0),
    weights: weightRes.records
      .map((r) => ({ date: localDay(new Date(r.startDate)), kg: Math.round(r.value * 10) / 10 }))
      .filter((w) => w.kg > 0),
    active_calories: activeRes.aggregatedData
      .map((a) => ({ date: localDay(new Date(a.startDate)), kcal: Math.round(a.value) }))
      .filter((a) => a.kcal > 0),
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
