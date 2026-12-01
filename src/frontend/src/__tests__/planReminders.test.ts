import { describe, expect, it } from 'vitest';
import { buildPlanSchedule, planReminderId, KIND_SHOPPING, KIND_SUGGEST, ACTION_TYPE_SUGGEST } from '../notifications/planReminders';
import type { MealPlan, ShoppingList, TomorrowSuggestion } from '../api/mealPlanApi';

const plan = (date: string) => ({
  start_date: date, days: 1, target_calories: 2000, target_protein_g: 100, goal_type: 'maintain', daily_budget_vnd: 0, disclaimer: '',
  plan: [{ date, totals: { calories: 1900, protein_g: 90, carbs_g: 200, fat_g: 50, price_vnd: 0 }, meals: [
    { meal_type: 'breakfast', label: 'Bữa sáng', target_calories: 0, totals: {}, items: [{ food_id: 1, food_name: 'Phở bò' }] },
    { meal_type: 'lunch', label: 'Bữa trưa', target_calories: 0, totals: {}, items: [{ food_id: 2, food_name: 'Cơm trắng' }, { food_id: 3, food_name: 'Cá kho' }] },
  ] }],
}) as unknown as MealPlan;
const suggestion = (date: string): TomorrowSuggestion => ({ date, covered: false, suggestion_id: 5, plan: plan(date), covered_dates: [] });
const of = (list: ReturnType<typeof buildPlanSchedule>, kind: string) => list.filter((n) => (n.extra as { kind: string }).kind === kind);

describe('buildPlanSchedule', () => {
  it('20h tonight lists tomorrow dishes with an accept action when tomorrow has no plan', () => {
    const now = new Date(2026, 10, 30, 9, 0);
    const list = buildPlanSchedule(now, { tomorrow: suggestion('2026-12-01'), coveredDates: new Set(), shopping: {} });
    const tonight = of(list, KIND_SUGGEST)[0];
    expect(tonight.schedule?.at?.getHours()).toBe(20);
    expect(tonight.body).toBe('Sáng: Phở bò · Trưa: Cơm trắng, Cá kho');
    expect(tonight.actionTypeId).toBe(ACTION_TYPE_SUGGEST);
    expect((tonight.extra as { date: string }).date).toBe('2026-12-01');
    // Các tối sau: thông báo chung, không có nút Đồng ý mù
    expect(of(list, KIND_SUGGEST).slice(1).every((n) => !n.actionTypeId)).toBe(true);
  });

  it('skips evenings whose next day is already planned (weekly plan)', () => {
    const now = new Date(2026, 10, 30, 21, 0); // đã qua 20h hôm nay
    const covered = new Set(['2026-12-01', '2026-12-02', '2026-12-03']);
    const dates = of(buildPlanSchedule(now, { tomorrow: null, coveredDates: covered, shopping: {} }), KIND_SUGGEST)
      .map((n) => (n.extra as { date: string }).date);
    expect(dates).toEqual(['2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07']);
  });

  it('6h shopping reminder only for planned days, lists ingredients of unticked dishes, skips finished days', () => {
    const now = new Date(2026, 10, 30, 22, 0);
    const shoppingTomorrow: ShoppingList = {
      date: '2026-12-01', has_plan: true, missing_recipes: 0,
      dishes: [{ food_id: 3, food_name: 'Cá kho', meal_type: 'lunch', meal_label: 'Bữa trưa', has_recipe: true }],
      ingredients: ['Cá lóc', 'Nước mắm', 'Đường', 'Tiêu', 'Hành tím', 'Ớt'].map((n) => ({ key: n, name: n, amounts: [], dishes: ['Cá kho'] })),
    };
    const done: ShoppingList = { date: '2026-12-02', has_plan: true, missing_recipes: 0, dishes: [], ingredients: [] };
    const list = buildPlanSchedule(now, {
      tomorrow: null,
      coveredDates: new Set(['2026-12-01', '2026-12-02', '2026-12-03']),
      shopping: { '2026-12-01': shoppingTomorrow, '2026-12-02': done },
    });
    const shop = of(list, KIND_SHOPPING);
    expect(shop.map((n) => (n.extra as { date: string }).date)).toEqual(['2026-12-01', '2026-12-03']);
    expect(shop[0].schedule?.at?.getHours()).toBe(6);
    expect(shop[0].body).toBe('Cần mua: Cá lóc, Nước mắm, Đường, Tiêu, Hành tím (+1)');
  });

  it('uses unique ids per kind and day', () => {
    const list = buildPlanSchedule(new Date(2026, 11, 28, 1, 0), {
      tomorrow: null, coveredDates: new Set(['2026-12-28', '2026-12-30']), shopping: {},
    });
    expect(new Set(list.map((n) => n.id)).size).toBe(list.length);
    expect(planReminderId('suggest', new Date(2026, 10, 30))).toBe(71130);
    expect(planReminderId('shopping', new Date(2026, 10, 30))).toBe(81130);
  });
});

import { buildCoachSchedule, KIND_COACH } from '../notifications/planReminders';
import type { WeeklyCheckin } from '../api/coachApi';

const checkin = (over: Partial<WeeklyCheckin> = {}): WeeklyCheckin => ({
  today: '2026-12-01', goal_week_start: '2026-11-30', goal_week_end: '2026-12-06', stage: 'tracking', starts_tomorrow: false,
  summary: [], options: [], midweek: false, message: '',
  goal: { key: 'veg', title: 'Ăn món rau 5/7 ngày', target: 5, value: 1, unit: 'ngày', done: false },
  ...over,
});

describe('buildCoachSchedule', () => {
  it('schedules Sunday 19h summary and Wednesday 12h check-in for an unfinished goal', () => {
    const list = buildCoachSchedule(new Date(2026, 11, 1, 9, 0), checkin()); // thứ Ba
    expect(list.map((n) => [n.schedule?.at?.getDay(), n.schedule?.at?.getHours()])).toEqual([[0, 19], [3, 12]]);
    expect(list.every((n) => (n.extra as { kind: string }).kind === KIND_COACH)).toBe(true);
    expect(list[1].body).toContain('Ăn món rau 5/7 ngày');
  });

  it('skips the midweek check-in when the goal is done or there is none', () => {
    expect(buildCoachSchedule(new Date(2026, 11, 1, 9, 0), checkin({ goal: null, stage: 'pick' }))).toHaveLength(1);
    const done = checkin({ goal: { key: 'veg', title: 'x', target: 5, value: 5, unit: 'ngày', done: true }, stage: 'done' });
    expect(buildCoachSchedule(new Date(2026, 11, 1, 9, 0), done)).toHaveLength(1);
  });

  it('on Sunday after picking next week goal, does not nag tonight', () => {
    const sundayMorning = new Date(2026, 11, 6, 10, 0);
    const picked = checkin({ starts_tomorrow: true, goal_week_start: '2026-12-07', goal: { key: 'notes', title: 'Viết ghi chú', target: 10, value: 0, unit: 'món', done: false } });
    const list = buildCoachSchedule(sundayMorning, picked);
    expect(list.some((n) => n.schedule?.at?.getDate() === 6)).toBe(false);
    expect(list.some((n) => n.schedule?.at?.getDate() === 9 && n.schedule?.at?.getHours() === 12)).toBe(true);
  });
});

describe('nhắc ghi cân nặng 6:00 sáng giờ Việt Nam', () => {
  it('schedules every day at exactly 06:00 Asia/Ho_Chi_Minh (23:00 UTC hôm trước), regardless of device time zone', async () => {
    const { buildWeightSchedule, KIND_WEIGHT } = await import('../notifications/planReminders');
    const before6 = new Date('2026-11-30T22:30:00Z'); // 05:30 sáng 01/12 giờ VN
    const list = buildWeightSchedule(before6);
    expect(list[0].schedule?.at?.toISOString()).toBe('2026-11-30T23:00:00.000Z'); // 06:00 01/12 giờ VN
    expect(list.every((n) => (n.extra as { kind: string }).kind === KIND_WEIGHT)).toBe(true);
    expect(list.every((n) => n.schedule!.at!.getUTCHours() === 23 && n.schedule!.at!.getUTCMinutes() === 0)).toBe(true);
    expect(new Set(list.map((n) => n.id)).size).toBe(list.length);
    expect((list[0].extra as { date: string }).date).toBe('2026-12-01');

    const after6 = buildWeightSchedule(new Date('2026-11-30T23:30:00Z')); // 06:30 giờ VN: hôm nay đã qua giờ nhắc
    expect((after6[0].extra as { date: string }).date).toBe('2026-12-02');
  });
});
