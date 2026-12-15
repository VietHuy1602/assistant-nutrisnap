/**
 * src/notifications/usePlanReminders.ts
 * Đồng bộ thông báo thực đơn (20h gợi ý ngày mai, 6h đi chợ) khi mở app, quay lại app,
 * vừa đồng ý thực đơn hoặc vừa chụp món. Xử lý khi người dùng bấm thông báo / nút "Đồng ý".
 */

import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { mealPlanApi, type ShoppingList } from '../api/mealPlanApi';
import { coachApi } from '../api/coachApi';
import { onMealLogged } from '../utils/mealEvents';
import { dayKey, isPlanRemindersSupported, onPlanReminderTapped, syncPlanReminders, SHOPPING_HOUR } from './planReminders';

export const PLAN_CHANGED_EVENT = 'nutrisnap:plan-changed';
export const emitPlanChanged = () => window.dispatchEvent(new Event(PLAN_CHANGED_EVENT));

export function usePlanReminders(enabled: boolean): void {
  const navigate = useNavigate();

  useEffect(() => {
    if (!enabled || !isPlanRemindersSupported()) return;
    let cancelled = false;

    const refresh = async () => {
      try {
        const now = new Date();
        const tomorrow = await mealPlanApi.tomorrow();
        const covered = new Set(tomorrow.covered_dates);
        const shopping: Record<string, ShoppingList | undefined> = {};
        const today = dayKey(now);
        const tmr = dayKey(new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1));
        if (now.getHours() < SHOPPING_HOUR && covered.has(today)) shopping[today] = await mealPlanApi.shoppingList(today);
        if (covered.has(tmr)) shopping[tmr] = await mealPlanApi.shoppingList(tmr);
        const coach = await coachApi.weekly().catch(() => null);
        if (!cancelled) await syncPlanReminders({ tomorrow, coveredDates: covered, shopping, coach }, now);
      } catch {
        // Mất mạng: giữ lịch thông báo hiện có
      }
    };

    void refresh();
    const onChange = () => void refresh();
    window.addEventListener(PLAN_CHANGED_EVENT, onChange);
    const offMeal = onMealLogged(onChange);
    const onVisible = () => {
      if (document.visibilityState === 'visible') void refresh();
    };
    document.addEventListener('visibilitychange', onVisible);

    const offTap = onPlanReminderTapped((tap) => {
      if (tap.kind === 'shopping') {
        navigate('/shopping');
        return;
      }
      if (tap.kind === 'coach') {
        navigate('/habits'); // Coach tuần nằm trong "Coach & thử thách" ở trang Thói quen
        return;
      }
      if (tap.kind === 'weight') {
        navigate('/?weigh=1'); // mở Tổng quan và bảng ghi cân nặng
        return;
      }
      if (tap.action === 'accept') {
        mealPlanApi
          .acceptTomorrow()
          .then(() => {
            emitPlanChanged();
            navigate('/meal-plan');
          })
          .catch(() => navigate('/meal-plan?tomorrow=1'));
        return;
      }
      navigate('/meal-plan?tomorrow=1');
    });

    return () => {
      cancelled = true;
      window.removeEventListener(PLAN_CHANGED_EVENT, onChange);
      offMeal();
      offTap();
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [enabled, navigate]);
}
