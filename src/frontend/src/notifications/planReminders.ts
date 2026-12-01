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
import type { WeeklyCheckin } from '../api/coachApi';

export const SUGGEST_HOUR = 20;
export const SHOPPING_HOUR = 6;
const DAYS_AHEAD = 7;
const CHANNEL_ID = 'plan-reminders';
export const KIND_SUGGEST = 'nutrisnap-plan-suggest';
export const KIND_SHOPPING = 'nutrisnap-shopping';
export const ACTION_TYPE_SUGGEST = 'PLAN_SUGGEST';
export const KIND_COACH = 'nutrisnap-weekly-coach';
export const COACH_SUNDAY_HOUR = 19;
export const COACH_MIDWEEK_HOUR = 12;
export const KIND_WEIGHT = 'nutrisnap-weight';
export const WEIGHT_HOUR_VN = 6; // 6:00 sáng giờ Việt Nam
const VN_OFFSET_MS = 7 * 3600 * 1000; // Việt Nam UTC+7, không đổi giờ theo mùa

const pad = (n: number) => String(n).padStart(2, '0');
export const dayKey = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const MEAL_SHORT: Record<string, string> = { breakfast: 'Sáng', lunch: 'Trưa', snack: 'Phụ', dinner: 'Tối' };

/** ID cố định theo loại + ngày (vd 7 + 11 + 30 -> 71130) để lên lịch lại không bị trùng. */
export function planReminderId(kind: 'suggest' | 'shopping' | 'coach' | 'weight', date: Date): number {
  const prefix = kind === 'weight' ? 6 : kind === 'suggest' ? 7 : kind === 'shopping' ? 8 : 9;
  return Number(`${prefix}${date.getMonth() + 1}${pad(date.getDate())}`);
}

function listNames(names: string[], max = 4): string {
  const shown = names.slice(0, max).join(', ');
  return names.length > max ? `${shown} (+${names.length - max})` : shown;
}

export interface PlanScheduleInput {
  tomorrow: TomorrowSuggestion | null; // gợi ý cho ngày mai (so với `now`)
  coveredDates: Set<string>; // các ngày đã có thực đơn đồng ý
  shopping: Record<string, ShoppingList | undefined>; // danh sách đi chợ đã biết theo ngày
  coach?: WeeklyCheckin | null; // Coach tổng kết tuần (Chủ nhật 19h) và hỏi thăm giữa tuần (thứ Tư 12h)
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
  out.push(...buildCoachSchedule(now, input.coach ?? null));
  out.push(...buildWeightSchedule(now));
  return out;
}

/** 6:00 sáng giờ Việt Nam mỗi ngày (7 ngày tới, lên lịch lại mỗi khi mở app): nhắc ghi cân nặng. */
export function buildWeightSchedule(now: Date): LocalNotificationSchema[] {
  const out: LocalNotificationSchema[] = [];
  const vn = new Date(now.getTime() + VN_OFFSET_MS); // đọc ngày theo giờ Việt Nam bằng các hàm getUTC*
  for (let offset = 0; offset <= DAYS_AHEAD; offset += 1) {
    const at = new Date(Date.UTC(vn.getUTCFullYear(), vn.getUTCMonth(), vn.getUTCDate() + offset, WEIGHT_HOUR_VN, 0) - VN_OFFSET_MS);
    if (at.getTime() <= now.getTime()) continue;
    const vnDay = new Date(at.getTime() + VN_OFFSET_MS);
    const key = `${vnDay.getUTCFullYear()}-${pad(vnDay.getUTCMonth() + 1)}-${pad(vnDay.getUTCDate())}`;
    out.push({
      ...base(at),
      id: planReminderId('weight', new Date(vnDay.getUTCFullYear(), vnDay.getUTCMonth(), vnDay.getUTCDate())),
      title: 'Ghi cân nặng sáng nay nhé',
      body: 'Cân sau khi thức dậy, trước khi ăn sáng để số liệu chính xác và lộ trình cập nhật đúng.',
      largeBody: 'Cân sau khi thức dậy, trước khi ăn sáng để số liệu chính xác. Mỗi lần cân giúp lộ trình và calo của bạn được điều chỉnh đúng.',
      largeIcon: 'notif_mascot_running',
      extra: { kind: KIND_WEIGHT, date: key },
    });
  }
  return out;
}

/** Chủ nhật 19h: Coach tổng kết tuần (nếu chưa chọn mục tiêu tuần tới). Thứ Tư 12h: hỏi thăm tiến độ mục tiêu. */
export function buildCoachSchedule(now: Date, coach: WeeklyCheckin | null): LocalNotificationSchema[] {
  const out: LocalNotificationSchema[] = [];
  const daysToSunday = (7 - now.getDay()) % 7;
  let sunday = new Date(now.getFullYear(), now.getMonth(), now.getDate() + daysToSunday, COACH_SUNDAY_HOUR, 0);
  if (sunday.getTime() <= now.getTime()) sunday = new Date(sunday.getFullYear(), sunday.getMonth(), sunday.getDate() + 7, COACH_SUNDAY_HOUR, 0);
  const pickedForNextWeek = Boolean(coach?.starts_tomorrow && coach.goal) && sunday.getDate() === now.getDate();
  if (!pickedForNextWeek) {
    out.push({
      ...base(sunday),
      id: planReminderId('coach', sunday),
      title: 'Coach đã tổng kết tuần của bạn',
      body: 'Xem lại 7 ngày qua và chọn một mục tiêu nhỏ cho tuần tới.',
      largeBody: 'Xem lại 7 ngày qua và chọn một mục tiêu nhỏ cho tuần tới.',
      largeIcon: 'notif_mascot_thinking',
      extra: { kind: KIND_COACH, date: dayKey(sunday) },
    });
  }
  if (coach?.goal && !coach.goal.done) {
    const [y, m, d] = coach.goal_week_start.split('-').map(Number);
    const wednesday = new Date(y, m - 1, d + 2, COACH_MIDWEEK_HOUR, 0);
    if (wednesday.getTime() > now.getTime()) {
      out.push({
        ...base(wednesday),
        id: planReminderId('coach', wednesday),
        title: 'Giữa tuần rồi!',
        body: `Mục tiêu “${coach.goal.title}”: cố lên, bạn làm được mà.`,
        largeBody: `Mục tiêu “${coach.goal.title}”. Mở app để xem bạn đã đi được bao xa.`,
        largeIcon: 'notif_mascot_running',
        extra: { kind: KIND_COACH, date: dayKey(wednesday) },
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
        description: 'Gợi ý thực đơn ngày mai lúc 20h, nhắc ghi cân nặng và nguyên liệu cần mua lúc 6h',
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
    return kind === KIND_SUGGEST || kind === KIND_SHOPPING || kind === KIND_COACH || kind === KIND_WEIGHT;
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

export type PlanReminderTap =
  | { kind: 'suggest'; action: 'accept' | 'view'; date: string }
  | { kind: 'shopping'; date: string }
  | { kind: 'coach'; date: string }
  | { kind: 'weight'; date: string };

export function onPlanReminderTapped(handler: (tap: PlanReminderTap) => void): () => void {
  if (!isPlanRemindersSupported()) return () => {};
  const sub = LocalNotifications.addListener('localNotificationActionPerformed', (event) => {
    const extra = event.notification.extra as { kind?: string; date?: string } | undefined;
    if (extra?.kind === KIND_SUGGEST) handler({ kind: 'suggest', action: event.actionId === 'accept' ? 'accept' : 'view', date: extra.date ?? '' });
    else if (extra?.kind === KIND_SHOPPING) handler({ kind: 'shopping', date: extra.date ?? '' });
    else if (extra?.kind === KIND_COACH) handler({ kind: 'coach', date: extra.date ?? '' });
    else if (extra?.kind === KIND_WEIGHT) handler({ kind: 'weight', date: extra.date ?? '' });
  });
  return () => {
    void sub.then((s) => s.remove());
  };
}
