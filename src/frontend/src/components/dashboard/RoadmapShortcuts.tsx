/**
 * src/frontend/src/components/dashboard/RoadmapShortcuts.tsx
 * Lối tắt ở Tổng quan tới trang Lộ trình: một thẻ gộp "còn bao nhiêu kg + dự kiến ngày đạt" và "ngân sách calo tuần".
 */

import React, { useEffect, useState } from 'react';
import { Route } from 'lucide-react';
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
export const RoadmapBudgetCard: React.FC = () => {
  const r = useRoadmap();
  if (!r?.has_goal) return null;
  const date = r.projected_end_date ?? r.planned_end_date;
  const road = r.status === 'maintain'
    ? `Giữ cân quanh ${r.target_weight?.toLocaleString('vi-VN')} kg · hiện ${r.current_weight?.toLocaleString('vi-VN')} kg`
    : r.status === 'reached'
      ? `Đã đạt ${r.target_weight?.toLocaleString('vi-VN')} kg`
      : `Còn ${r.remaining_kg?.toLocaleString('vi-VN')} kg${date ? ` · dự kiến ${vnDate(date)}` : ''}`;
  const wk = r.week;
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
