/**
 * src/frontend/src/native/widgetBridge.ts
 * Gửi calo hôm nay (đã tính ở backend) cho widget màn hình chính Android (WidgetBridgePlugin.java).
 * Trên web hoặc khi plugin chưa có: không làm gì.
 */

import { Capacitor, registerPlugin } from '@capacitor/core';

interface WidgetBridgePlugin {
  update(data: { date: string; target: number; consumed: number; remaining: number }): Promise<void>;
  clear(): Promise<void>;
}

const WidgetBridge = registerPlugin<WidgetBridgePlugin>('WidgetBridge');
const enabled = () => Capacitor.isNativePlatform() && Capacitor.getPlatform() === 'android';

export async function updateCalorieWidget(date: string, target: number, consumed: number, remaining: number): Promise<void> {
  if (!enabled()) return;
  try {
    await WidgetBridge.update({ date, target: Math.round(target), consumed: Math.round(consumed), remaining: Math.round(remaining) });
  } catch {
    /* widget là phần phụ: lỗi không ảnh hưởng app */
  }
}

export async function clearCalorieWidget(): Promise<void> {
  if (!enabled()) return;
  try {
    await WidgetBridge.clear();
  } catch {
    /* bỏ qua */
  }
}
