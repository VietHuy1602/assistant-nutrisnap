/**
 * src/frontend/src/components/dashboard/RoadmapShortcuts.tsx
 * Lối tắt ở Tổng quan tới trang Lộ trình: một thẻ gộp "còn bao nhiêu kg + dự kiến ngày đạt" và "ngân sách calo tuần".
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, Route } from 'lucide-react';
import { ROADMAP_CHANGED_EVENT, kcal, roadmapApi, vnDate, type Roadmap } from '../../api/roadmapApi';
import { onMealLogged } from '../../utils/mealEvents';
import { ShortcutCard } from './ShortcutCard';

let shared: { at: number; promise: Promise<Roadmap> } | null = null;
function loadRoadmap(force = false): Promise<Roadmap> {
  if (force || !shared || Date.now() - shared.at > 5000) {
    shared = { at: Date.now(), promise: roadmapApi.get() };
    shared.promise.catch(() => { shared = null; });
  }
  return shared.promise;
}

function useRoadmap(): Roadmap | null {
  const [data, setData] = useState<Roadmap | null>(null);
  useEffect(() => {
    let alive = true;
    const load = (force = false) => loadRoadmap(force).then((r) => alive && setData(r)).catch(() => undefined);
    void load();
    const refresh = () => void load(true);
    const off = onMealLogged(refresh);
    window.addEventListener(ROADMAP_CHANGED_EVENT, refresh);
    return () => {
      alive = false;
      off();
      window.removeEventListener(ROADMAP_CHANGED_EVENT, refresh);
    };
  }, []);
  return data;
}

/** Một thẻ gộp: "Lộ trình" (còn bao nhiêu kg, dự kiến ngày đạt) + "Ngân sách calo tuần" (đã dùng / ngân sách, hôm nay nên ăn) */
export const RoadmapBudgetCard: React.FC<{ compact?: boolean }> = ({ compact = false }) => {
  const r = useRoadmap();
  if (!r?.has_goal) return null;
  const date = r.projected_end_date ?? r.planned_end_date;
  const road = r.status === 'maintain'
    ? `Giữ cân quanh ${r.target_weight?.toLocaleString('vi-VN')} kg · hiện ${r.current_weight?.toLocaleString('vi-VN')} kg`
    : r.status === 'reached'
      ? `Đã đạt ${r.target_weight?.toLocaleString('vi-VN')} kg`
      : `Còn ${r.remaining_kg?.toLocaleString('vi-VN')} kg${date ? ` · dự kiến ${vnDate(date)}` : ''}`;
  const wk = r.week;
  if (compact) {
    // Dòng gọn ở cuối thẻ calo (dưới dòng bước chân)
    const pct = wk ? Math.min(100, (wk.consumed / Math.max(wk.budget, 1)) * 100) : 0;
    return (
      <Link
        to="/roadmap"
        className="mt-3 flex min-h-12 items-center gap-3 border-t border-emerald-100 pt-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus"
      >
        <span aria-hidden="true" className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-nutri-selected text-nutri-primary">
          <Route className="h-4 w-4" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block font-semibold text-slate-900">{road}</span>
          {wk && (
            <span className="block text-xs text-slate-500">
              Tuần này {kcal(wk.consumed)}/{kcal(wk.budget)} kcal · hôm nay nên ăn ~{kcal(wk.today_allowance)} kcal
            </span>
          )}
          {wk && (
            <span aria-hidden="true" className="mt-1.5 block h-1.5 overflow-hidden rounded-full bg-slate-100">
              <span className="block h-full rounded-full bg-nutri-primary" style={{ width: `${pct}%` }} />
            </span>
          )}
          <span className="sr-only">Mở Lộ trình</span>
        </span>
        <ChevronRight aria-hidden="true" className="h-5 w-5 shrink-0 text-slate-400" />
      </Link>
    );
  }
  return (
    <ShortcutCard
      to="/roadmap"
      icon={Route}
      title="Lộ trình & ngân sách tuần"
      summary={
        <>
          <span className="block">{road}</span>
          {wk && (
            <span className="block">
              Tuần này {kcal(wk.consumed)}/{kcal(wk.budget)} kcal · hôm nay nên ăn ~{kcal(wk.today_allowance)} kcal
            </span>
          )}
        </>
      }
      pageName="Lộ trình"
      progress={wk ? (wk.consumed / Math.max(wk.budget, 1)) * 100 : undefined}
    />
  );
};
