/**
 * src/components/dashboard/StepsCard.tsx
 * Bước chân hôm nay ở Tổng quan: lối tắt tới Kết nối sức khỏe (có biểu đồ 7 ngày), chỉ hiện khi đã kết nối.
 * compact: một dòng gọn nằm cuối thẻ "calo đã nạp & đã tiêu thụ".
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, Footprints } from 'lucide-react';
import { ShortcutCard } from './ShortcutCard';
import { healthApi, type HealthSummary } from '../../api/healthApi';
import { HEALTH_SYNCED_EVENT } from '../../hooks/useHealthSync';

export const StepsCard: React.FC<{ compact?: boolean }> = ({ compact = false }) => {
  const [data, setData] = useState<HealthSummary | null>(null);

  useEffect(() => {
    const load = () => healthApi.summary().then(setData).catch(() => undefined);
    void load();
    window.addEventListener(HEALTH_SYNCED_EVENT, load);
    return () => window.removeEventListener(HEALTH_SYNCED_EVENT, load);
  }, []);

  if (!data?.connected) return null;
  const today = data.today_steps !== null ? `${data.today_steps.toLocaleString('vi-VN')} bước hôm nay` : 'Chưa có số bước hôm nay';
  const avg = data.avg_steps_7 !== null ? `TB 7 ngày ${data.avg_steps_7.toLocaleString('vi-VN')}` : null;
  if (compact) {
    return (
      <Link
        to="/health"
        aria-label={`Bước chân: ${today}${avg ? `, ${avg}` : ''}. Mở Kết nối sức khỏe`}
        className="mt-3 flex min-h-12 items-center gap-3 border-t border-emerald-100 pt-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus"
      >
        <span aria-hidden="true" className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-sky-50 text-sky-600">
          <Footprints className="h-4 w-4" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block font-semibold text-slate-900">{today}</span>
          {avg && <span className="block text-xs text-slate-500">{avg}</span>}
        </span>
        <ChevronRight aria-hidden="true" className="h-5 w-5 shrink-0 text-slate-400" />
      </Link>
    );
  }
  return (
    <ShortcutCard
      to="/health"
      icon={Footprints}
      title="Bước chân"
      summary={[
        data.today_steps !== null ? `${data.today_steps.toLocaleString('vi-VN')} bước hôm nay` : 'Chưa có số bước hôm nay',
        data.avg_steps_7 !== null ? `TB 7 ngày ${data.avg_steps_7.toLocaleString('vi-VN')}` : null,
      ].filter(Boolean).join(' · ')}
      pageName="Kết nối sức khỏe"
    />
  );
};
