/**
 * src/components/dashboard/StepsCard.tsx
 * Bước chân hôm nay ở Tổng quan: lối tắt tới Kết nối sức khỏe (có biểu đồ 7 ngày), chỉ hiện khi đã kết nối.
 */

import React, { useEffect, useState } from 'react';
import { Footprints } from 'lucide-react';
import { ShortcutCard } from './ShortcutCard';
import { healthApi, type HealthSummary } from '../../api/healthApi';
import { HEALTH_SYNCED_EVENT } from '../../hooks/useHealthSync';

export const StepsCard: React.FC = () => {
  const [data, setData] = useState<HealthSummary | null>(null);

  useEffect(() => {
    const load = () => healthApi.summary().then(setData).catch(() => undefined);
    void load();
    window.addEventListener(HEALTH_SYNCED_EVENT, load);
    return () => window.removeEventListener(HEALTH_SYNCED_EVENT, load);
  }, []);

  if (!data?.connected) return null;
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
