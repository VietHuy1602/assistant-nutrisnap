/**
 * src/frontend/src/notifications/planReminders.ts
 * Thông báo cục bộ về thực đơn (không cần server push):
 * - 20:00: nếu NGÀY MAI chưa có thực đơn đã đồng ý -> gợi ý thực đơn ngày mai, có nút "Đồng ý" ngay trên thông báo.
 * - 06:00: nếu hôm đó có thực đơn -> nhắc nguyên liệu cần mua cho các món chưa tick.
 * Lên lịch lại mỗi khi mở app, quay lại app hoặc vừa đồng ý thực đơn; chỉ chạy trên app native.
 */

import { Capacitor } from '@capacitor/core';
import { LocalNotifications, type LocalNotificationSchema } from '@capacitor/local-notifications';
import type { ShoppingList, TomorrowSuggestion } from '../api/mealPlanApi';

export const SUGGEST_HOUR = 20;
export const SHOPPING_HOUR = 6;
const DAYS_AHEAD = 7;
const CHANNEL_ID = 'plan-reminders';
export const KIND_SUGGEST = 'nutrisnap-plan-suggest';
export const KIND_SHOPPING = 'nutrisnap-shopping';
export const ACTION_TYPE_SUGGEST = 'PLAN_SUGGEST';

const pad = (n: number) => String(n).padStart(2, '0');
export const dayKey = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const MEAL_SHORT: Record<string, string> = { breakfast: 'Sáng', lunch: 'Trưa', snack: 'Phụ', dinner: 'Tối' };

/** ID cố định theo loại + ngày (vd 7 + 11 + 30 -> 71130) để lên lịch lại không bị trùng. */
export function planReminderId(kind: 'suggest' | 'shopping', date: Date): number {
  return Number(`${kind === 'suggest' ? 7 : 8}${date.getMonth() + 1}${pad(date.getDate())}`);
}

function listNames(names: string[], max = 4): string {
  const shown = names.slice(0, max).join(', ');
  return names.length > max ? `${shown} (+${names.length - max})` : shown;
}

export interface PlanScheduleInput {
  tomorrow: TomorrowSuggestion | null; // gợi ý cho ngày mai (so với `now`)
  coveredDates: Set<string>; // các ngày đã có thực đơn đồng ý
  shopping: Record<string, ShoppingList | undefined>; // danh sách đi chợ đã biết theo ngày
}

const base = (at: Date) => ({
  smallIcon: 'ic_stat_nutrisnap',
  iconColor: '#107C41',
  channelId: CHANNEL_ID,
  schedule: { at, allowWhileIdle: true },
  isExactNotification: false,
  summaryText: 'NutriSnap',
});

export function buildPlanSchedule(now: Date, input: PlanScheduleInput): LocalNotificationSchema[] {
  const out: LocalNotificationSchema[] = [];
  for (let offset = 0; offset < DAYS_AHEAD; offset += 1) {
    const day = new Date(now.getFullYear(), now.getMonth(), now.getDate() + offset);
    const next = new Date(day.getFullYear(), day.getMonth(), day.getDate() + 1);

    // 20:00: gợi ý thực đơn cho ngày hôm sau nếu chưa có
    const evening = new Date(day.getFullYear(), day.getMonth(), day.getDate(), SUGGEST_HOUR, 0);
    if (evening.getTime() > now.getTime() && !input.coveredDates.has(dayKey(next))) {
      const specific = offset === 0 && input.tomorrow && !input.tomorrow.covered && input.tomorrow.date === dayKey(next) ? input.tomorrow.plan?.plan[0] : undefined;
      const body = specific
        ? specific.meals.map((m) => `${MEAL_SHORT[m.meal_type] ?? m.label}: ${m.items.map((i) => i.food_name).join(', ')}`).join(' · ')
        : 'Ngày mai chưa có thực đơn. Bấm để xem gợi ý hợp mục tiêu và khẩu vị của bạn.';
      out.push({
        ...base(evening),
        id: planReminderId('suggest', day),
        title: specific ? 'Thực đơn ngày mai đã sẵn sàng' : 'Lên thực đơn cho ngày mai nhé',
        body,
        largeBody: specific ? `${body}\n\nBấm “Đồng ý” để lưu, hoặc mở app để đổi món.` : body,
        largeIcon: 'notif_mascot_eating',
        actionTypeId: specific ? ACTION_TYPE_SUGGEST : undefined,
        extra: { kind: KIND_SUGGEST, date: dayKey(next), specific: Boolean(specific) },
      });
    }

    // 06:00: nhắc mua nguyên liệu cho các món chưa tick của ngày đó
    const morning = new Date(day.getFullYear(), day.getMonth(), day.getDate(), SHOPPING_HOUR, 0);
    const key = dayKey(day);
    if (morning.getTime() > now.getTime() && input.coveredDates.has(key)) {
      const list = input.shopping[key];
      if (list && list.dishes.length === 0) continue; // đã ăn hết món: không cần nhắc
      const ingredientNames = (list?.ingredients ?? []).map((i) => i.name);
      const body = ingredientNames.length
        ? `Cần mua: ${listNames(ingredientNames, 5)}`
        : list?.dishes.length
          ? `Hôm nay có ${list.dishes.length} món: ${listNames(list.dishes.map((d) => d.food_name), 3)}. Xem nguyên liệu cần mua.`
          : 'Xem nguyên liệu cần mua cho thực đơn hôm nay.';
      out.push({
        ...base(morning),
        id: planReminderId('shopping', day),
        title: 'Đi chợ cho thực đơn hôm nay',
        body,
        largeBody: body,
        largeIcon: 'notif_mascot_snap',
        extra: { kind: KIND_SHOPPING, date: key },
      });
    }
  }
  return out;
}

export const isPlanRemindersSupported = (): boolean => Capacitor.isNativePlatform();

let setupDone = false;
async function ensureSetup(): Promise<boolean> {
  let perm = await LocalNotifications.checkPermissions();
  if (perm.display === 'prompt' || perm.display === 'prompt-with-rationale') perm = await LocalNotifications.requestPermissions();
  if (perm.display !== 'granted') return false;
  if (!setupDone) {
    if (Capacitor.getPlatform() === 'android') {
      await LocalNotifications.createChannel({
        id: CHANNEL_ID,
        name: 'Thực đơn & đi chợ',
        description: 'Gợi ý thực đơn ngày mai lúc 20h và nhắc nguyên liệu cần mua lúc 6h',
        importance: 4,
        visibility: 1,
        vibration: true,
      });
    }
    await LocalNotifications.registerActionTypes({
      types: [{ id: ACTION_TYPE_SUGGEST, actions: [{ id: 'accept', title: 'Đồng ý' }, { id: 'view', title: 'Xem & đổi món' }] }],
    });
    setupDone = true;
  }
  return true;
}

async function cancelOurs(): Promise<void> {
  const { notifications } = await LocalNotifications.getPending();
  const ours = notifications.filter((n) => {
    const kind = (n.extra as { kind?: string } | undefined)?.kind;
    return kind === KIND_SUGGEST || kind === KIND_SHOPPING;
  });
  if (ours.length) await LocalNotifications.cancel({ notifications: ours.map((n) => ({ id: n.id })) });
}

export async function syncPlanReminders(input: PlanScheduleInput, now: Date = new Date()): Promise<void> {
  if (!isPlanRemindersSupported()) return;
  try {
    if (!(await ensureSetup())) return;
    await cancelOurs();
    const schedule = buildPlanSchedule(now, input);
    if (schedule.length) await LocalNotifications.schedule({ notifications: schedule });
  } catch (err) {
    console.warn('[planReminders] Không lên lịch được thông báo thực đơn', err);
  }
}

export async function cancelPlanReminders(): Promise<void> {
  if (!isPlanRemindersSupported()) return;
  try {
    await cancelOurs();
  } catch {
    // không có gì để huỷ
  }
}

export type PlanReminderTap = { kind: 'suggest'; action: 'accept' | 'view'; date: string } | { kind: 'shopping'; date: string };

export function onPlanReminderTapped(handler: (tap: PlanReminderTap) => void): () => void {
  if (!isPlanRemindersSupported()) return () => {};
  const sub = LocalNotifications.addListener('localNotificationActionPerformed', (event) => {
    const extra = event.notification.extra as { kind?: string; date?: string } | undefined;
    if (extra?.kind === KIND_SUGGEST) handler({ kind: 'suggest', action: event.actionId === 'accept' ? 'accept' : 'view', date: extra.date ?? '' });
    else if (extra?.kind === KIND_SHOPPING) handler({ kind: 'shopping', date: extra.date ?? '' });
  });
  return () => {
    void sub.then((s) => s.remove());
  };
}
