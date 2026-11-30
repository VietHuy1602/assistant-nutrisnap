/**
 * src/components/dashboard/StepsCard.tsx
 * Số bước chân hôm nay (từ Health Connect) ở Tổng quan; chỉ hiện khi đã kết nối.
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, Footprints } from 'lucide-react';
import { healthApi, type HealthSummary } from '../../api/healthApi';
import { HEALTH_SYNCED_EVENT } from '../../hooks/useHealthSync';
import { Card, CardHeader, btn } from '../ui/kit';

export const StepsCard: React.FC = () => {
  const [data, setData] = useState<HealthSummary | null>(null);

  useEffect(() => {
    const load = () => healthApi.summary().then(setData).catch(() => undefined);
    void load();
    window.addEventListener(HEALTH_SYNCED_EVENT, load);
    return () => window.removeEventListener(HEALTH_SYNCED_EVENT, load);
  }, []);

  if (!data?.connected) return null;
  const max = Math.max(1, ...data.days.map((d) => d.steps));
  return (
    <Card label="Bước chân">
      <CardHeader
        icon={Footprints}
        title={data.today_steps !== null ? `${data.today_steps.toLocaleString('vi-VN')} bước hôm nay` : 'Chưa có số bước hôm nay'}
        description={data.avg_steps_7 !== null ? `Trung bình 7 ngày: ${data.avg_steps_7.toLocaleString('vi-VN')} bước` : undefined}
        action={
          <Link to="/health" className={btn.ghost} aria-label="Cài đặt kết nối sức khỏe">
            <ChevronRight aria-hidden="true" className="h-4 w-4" />
          </Link>
        }
      />
      {data.days.length > 1 && (
        <div className="mt-4 flex h-16 items-end gap-1.5" aria-hidden="true">
          {data.days.map((d) => (
            <div key={d.date} className="flex flex-1 flex-col items-center gap-1">
              <div className="w-full rounded-md bg-nutri-primary/70" style={{ height: `${Math.max(6, (d.steps / max) * 52)}px` }} />
              <span className="text-xs text-slate-400">{d.date.slice(8, 10)}</span>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
};
