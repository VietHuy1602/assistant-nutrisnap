/**
 * src/frontend/src/components/dashboard/TodayPlanCard.tsx
 * Thực đơn của ngày ở Tổng quan. Checklist từng món đã có ở trang Chụp ảnh, nên khi có thực đơn
 * Tổng quan chỉ hiện lối tắt "Đã chụp x/y bữa" để mở trang đó; chưa có thực đơn thì gợi ý chụp / tạo thực đơn.
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Camera, ListChecks, Sparkles } from 'lucide-react';
import { ShortcutCard } from './ShortcutCard';
import { mealPlanApi, type MealPlan, type PlanItem, type PlanMeal } from '../../api/mealPlanApi';
import { diaryApi } from '../../api/diaryApi';
import type { DailyDashboardMeal } from '../../types/api';
import { Mascot } from '../common/Mascot';
import { formatVNDate, toLocalISODate } from '../../utils/date';

const fmt = (n: number) => Math.round(n).toLocaleString('vi-VN');
const norm = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/gi, 'd').toLowerCase().trim();
const captureBtn = 'inline-flex items-center justify-center gap-1.5 rounded-full bg-nutri-primary font-semibold text-white shadow-sm transition-colors hover:bg-nutri-dark focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus focus-visible:ring-offset-2';

export interface MealCheck {
  meal: PlanMeal;
  dishes: Array<{ item: PlanItem; done: boolean }>;
  extras: string[];
}

// Backend lưu loại bữa bằng tiếng Việt ("Sáng"...), thực đơn dùng mã tiếng Anh
const MEAL_ALIASES: Record<string, string[]> = {
  breakfast: ['breakfast', 'sáng', 'sang'],
  lunch: ['lunch', 'trưa', 'trua'],
  snack: ['snack', 'phụ', 'phu'],
  dinner: ['dinner', 'tối', 'toi'],
};
const sameMeal = (stored: string, planned: string) => (MEAL_ALIASES[planned] ?? [planned]).includes(stored.trim().toLowerCase());

/**
 * Đối chiếu từng món của bữa trong thực đơn.
 * `ticked` (khóa `${meal_type}-${food_id}` từ checklist ảnh) là nguồn chính, giống mục Chụp ảnh và Thực đơn;
 * khi không tải được checklist thì mới so với các món đã ghi cùng bữa.
 */
export function checkMeal(planned: PlanMeal, logged: DailyDashboardMeal[], ticked?: Set<string>): MealCheck {
  const eaten = logged.filter((m) => sameMeal(m.meal_type, planned.meal_type)).flatMap((m) => m.items);
  const used = new Set<number>();
  const dishes = planned.items.map((item) => {
    if (ticked) return { item, done: ticked.has(`${planned.meal_type}-${item.food_id}`) };
    const idx = eaten.findIndex((it, i) => !used.has(i) && ((it.food_id != null && it.food_id === item.food_id) || norm(it.food_name) === norm(item.food_name)));
    if (idx >= 0) used.add(idx);
    return { item, done: idx >= 0 };
  });
  const extras = ticked ? [] : eaten.filter((_, i) => !used.has(i)).map((it) => it.food_name);
  return { meal: planned, dishes, extras };
}

interface Props {
  date: string;
  meals: DailyDashboardMeal[];
}

export const TodayPlanCard: React.FC<Props> = ({ date, meals }) => {
  const [plan, setPlan] = useState<MealPlan | null | undefined>(undefined);
  const isToday = date === toLocalISODate();

  useEffect(() => {
    let alive = true;
    mealPlanApi.current().then((p) => alive && setPlan(p)).catch(() => alive && setPlan(null));
    return () => { alive = false; };
  }, []);

  const [ticked, setTicked] = useState<Set<string> | undefined>(undefined);
  useEffect(() => {
    const controller = new AbortController();
    diaryApi
      .getDay(date, controller.signal)
      .then((d) => setTicked(new Set(d.meals.flatMap((m) => m.items.filter((i) => i.in_plan && i.entry).map((i) => `${m.meal_type}-${i.food_id}`)))))
      .catch(() => setTicked(undefined));
    return () => controller.abort();
  }, [date, meals]);

  const day = plan?.plan.find((d) => d.date === date);
  const checks = day ? day.meals.map((m) => checkMeal(m, meals, ticked)) : [];
  const done = checks.reduce((s, c) => s + c.dishes.filter((d) => d.done).length, 0);
  // Mỗi bữa chụp 1 ảnh: tiến độ tính theo bữa (bữa có ít nhất 1 món đã chụp)
  const mealsTotal = checks.filter((c) => c.dishes.length > 0).length;
  const mealsDone = checks.filter((c) => c.dishes.some((d) => d.done)).length;
  const pct = mealsTotal ? Math.round((mealsDone / mealsTotal) * 100) : 0;
  const nothingLogged = meals.length === 0 && done === 0;

  if (day) {
    return (
      <ShortcutCard
        to={isToday ? '/capture' : `/capture?date=${date}`}
        icon={ListChecks}
        title={isToday ? 'Thực đơn hôm nay' : `Thực đơn ngày ${formatVNDate(date)}`}
        summary={mealsTotal > 0 && mealsDone === mealsTotal ? `Đã chụp đủ ${mealsTotal} bữa theo thực đơn` : `Đã chụp ${mealsDone}/${mealsTotal} bữa · kế hoạch ${fmt(day.totals.calories)} kcal`}
        pageName="Chụp ảnh để chụp từng bữa"
        progress={pct}
      />
    );
  }

  const noDayLabel = isToday ? 'Chưa ghi nhận bữa ăn nào hôm nay' : `Chưa ghi nhận bữa ăn ngày ${formatVNDate(date)}`;
  const title = nothingLogged ? noDayLabel : 'Bạn chưa có thực đơn cho ngày này';
  const subtitle = nothingLogged ? 'Mỗi bữa chụp 1 ảnh theo thực đơn để tick vào checklist.' : 'Tạo thực đơn để có checklist món ăn mỗi ngày.';

  return (
    <section aria-labelledby="meal-checklist-title" className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-col items-center gap-2 px-4 pt-5 pb-5 text-center">
        <Mascot pose="eating" size={104} />
        <h2 id="meal-checklist-title" className="max-w-sm text-base font-bold text-slate-800">{title}</h2>
        <p className="max-w-sm text-sm leading-6 text-nutri-muted">{subtitle}</p>

        <div className="mt-1 flex flex-wrap justify-center gap-2">
            <Link to="/capture" className={`${captureBtn} min-h-12 px-5 text-sm`}>
              <Camera className="h-4 w-4" aria-hidden="true" />
              <span>{nothingLogged && isToday ? 'Chụp bữa ăn đầu tiên' : 'Ghi bữa ăn mới'}</span>
            </Link>
            {plan !== undefined && (
              <Link to="/meal-plan" className="inline-flex min-h-12 items-center gap-1.5 rounded-full border border-emerald-200 px-5 text-sm font-semibold text-emerald-700 hover:bg-emerald-50">
                <Sparkles className="h-4 w-4" aria-hidden="true" /> Tạo thực đơn
              </Link>
            )}
        </div>
      </div>
    </section>
  );
};
