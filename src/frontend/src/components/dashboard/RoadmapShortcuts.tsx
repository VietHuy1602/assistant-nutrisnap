/**
 * src/frontend/src/components/dashboard/RoadmapShortcuts.tsx
 * Lối tắt ở Tổng quan tới trang Lộ trình: (1) còn bao nhiêu kg + dự kiến ngày đạt, (2) ngân sách calo tuần.
 * Hai thẻ dùng chung một lần tải dữ liệu.
 */

import React, { useEffect, useState } from 'react';
import { Route, Wallet } from 'lucide-react';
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

/** "Lộ trình: còn 3,6 kg · dự kiến 15/03/2027" */
export const RoadmapShortcut: React.FC = () => {
  const r = useRoadmap();
  if (!r?.has_goal) return null;
  const date = r.projected_end_date ?? r.planned_end_date;
  const summary = r.status === 'maintain'
    ? `Giữ cân quanh ${r.target_weight?.toLocaleString('vi-VN')} kg · hiện ${r.current_weight?.toLocaleString('vi-VN')} kg`
    : r.status === 'reached'
      ? `Đã đạt ${r.target_weight?.toLocaleString('vi-VN')} kg`
      : `Còn ${r.remaining_kg?.toLocaleString('vi-VN')} kg${date ? ` · dự kiến ${vnDate(date)}` : ''}`;
  return <ShortcutCard to="/roadmap" icon={Route} title="Lộ trình" summary={summary} pageName="Lộ trình" />;
};

/** "Ngân sách tuần: 3.950/10.150 kcal · hôm nay nên ăn ~1.240 kcal" */
export const WeeklyBudgetShortcut: React.FC = () => {
  const wk = useRoadmap()?.week;
  if (!wk) return null;
  return (
    <ShortcutCard
      to="/roadmap"
      icon={Wallet}
      title="Ngân sách calo tuần"
      summary={`${kcal(wk.consumed)}/${kcal(wk.budget)} kcal · hôm nay nên ăn ~${kcal(wk.today_allowance)} kcal`}
      pageName="Lộ trình để xem ngân sách tuần"
      progress={(wk.consumed / Math.max(wk.budget, 1)) * 100}
    />
  );
};
