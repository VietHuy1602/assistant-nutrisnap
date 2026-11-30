/**
 * src/frontend/src/components/dashboard/TomorrowPlanCard.tsx
 * Từ 20h, nếu ngày mai chưa có thực đơn đã đồng ý: gợi ý thực đơn ngày mai để người dùng đồng ý ngay,
 * đổi món, hoặc xin gợi ý khác. Cùng một gợi ý với thông báo 20h (máy chủ lưu lại gợi ý).
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarCheck, Check, RefreshCw } from 'lucide-react';
import { mealPlanApi, type TomorrowSuggestion } from '../../api/mealPlanApi';
import { Card, CardHeader, Notice, btn } from '../ui/kit';
import { MealIcon } from '../common/MealIcon';
import { emitPlanChanged } from '../../notifications/usePlanReminders';

export const PLAN_PROMPT_HOUR = 20;
const fmt = (n: number) => Math.round(n).toLocaleString('vi-VN');

export const TomorrowPlanCard: React.FC<{ now?: Date; onAccepted?: () => void }> = ({ now, onAccepted }) => {
  const hour = (now ?? new Date()).getHours();
  const [data, setData] = useState<TomorrowSuggestion | null>(null);
  const [busy, setBusy] = useState<'accept' | 'regen' | null>(null);
  const [accepted, setAccepted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (hour < PLAN_PROMPT_HOUR) return;
    let alive = true;
    mealPlanApi.tomorrow().then((d) => alive && setData(d)).catch(() => undefined);
    return () => {
      alive = false;
    };
  }, [hour]);

  if (hour < PLAN_PROMPT_HOUR || !data || (data.covered && !accepted)) return null;

  const day = data.plan?.plan[0];
  const run = async (kind: 'accept' | 'regen') => {
    setBusy(kind);
    setError(null);
    try {
      if (kind === 'accept') {
        await mealPlanApi.acceptTomorrow();
        setAccepted(true);
        emitPlanChanged();
        onAccepted?.();
      } else {
        setData(await mealPlanApi.tomorrow(true));
      }
    } catch {
      setError(kind === 'accept' ? 'Chưa lưu được thực đơn, vui lòng thử lại.' : 'Chưa tạo được gợi ý khác, vui lòng thử lại.');
    } finally {
      setBusy(null);
    }
  };

  if (accepted) {
    return (
      <Card label="Thực đơn ngày mai">
        <CardHeader icon={Check} title="Đã lưu thực đơn ngày mai" description="Sáng mai bạn sẽ có danh sách món và nguyên liệu cần mua." />
      </Card>
    );
  }

  return (
    <Card label="Thực đơn ngày mai">
      <CardHeader
        icon={CalendarCheck}
        title="Thực đơn ngày mai đã sẵn sàng"
        description={day ? `Khoảng ${fmt(day.totals.calories)} kcal, hợp mục tiêu của bạn.` : 'Gợi ý theo mục tiêu và khẩu vị của bạn.'}
      />
      {day && (
        <ul className="mt-4 flex flex-col gap-2">
          {day.meals.map((m) => (
            <li key={m.meal_type} className="flex items-start gap-3 rounded-2xl bg-slate-50 px-3 py-2.5">
              <MealIcon mealType={m.meal_type} className="mt-0.5 h-5 w-5" />
              <span className="min-w-0 flex-1">
                <span className="block text-xs font-semibold text-slate-500">{m.label}</span>
                <span className="block text-sm font-semibold text-slate-900">{m.items.map((i) => i.food_name).join(', ')}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
      {error && <div className="mt-3"><Notice kind="error">{error}</Notice></div>}
      <div className="mt-4 flex flex-wrap items-center gap-2">
        <button type="button" onClick={() => void run('accept')} disabled={busy !== null} className={btn.primary}>
          <Check aria-hidden="true" className="h-4 w-4" />
          {busy === 'accept' ? 'Đang lưu…' : 'Đồng ý'}
        </button>
        <Link to="/meal-plan?tomorrow=1" className={btn.secondary}>Đổi món</Link>
        <button type="button" onClick={() => void run('regen')} disabled={busy !== null} className={btn.ghost}>
          <RefreshCw aria-hidden="true" className={`h-4 w-4 ${busy === 'regen' ? 'animate-spin motion-reduce:animate-none' : ''}`} />
          Gợi ý khác
        </button>
      </div>
    </Card>
  );
};
