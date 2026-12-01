/**
 * src/frontend/src/components/dashboard/EnergyBurnedCard.tsx
 * "Tổng calo đã tiêu thụ" ở Tổng quan, đặt cạnh "Tổng calo đã nạp":
 * BMR (tính từ mục tiêu, hôm nay theo phần ngày đã qua) + calo vận động do điện thoại/đồng hồ đo (Health Connect).
 * Không quy đổi bước chân ra calo. Ăn thêm nhờ vận động: 50% calo vận động, tối đa 300 kcal/ngày.
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Activity, ChevronRight, Footprints, HeartPulse } from 'lucide-react';
import { healthApi, type EnergyDay } from '../../api/healthApi';
import { HEALTH_SYNCED_EVENT } from '../../hooks/useHealthSync';

const kcal = (n: number | null | undefined) => Math.round(n ?? 0).toLocaleString('vi-VN');

export const EnergyBurnedCard: React.FC<{ date: string; isToday: boolean }> = ({ date, isToday }) => {
  const [data, setData] = useState<EnergyDay | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    const load = () => healthApi.energy(date, controller.signal).then(setData).catch(() => undefined);
    void load();
    window.addEventListener(HEALTH_SYNCED_EVENT, load);
    return () => {
      controller.abort();
      window.removeEventListener(HEALTH_SYNCED_EVENT, load);
    };
  }, [date]);

  if (!data?.has_goal || data.total_burned === null) return null;

  return (
    <section aria-label="Tổng calo đã tiêu thụ" className="rounded-3xl border border-slate-200/80 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-medium text-slate-900">Tổng calo đã tiêu thụ</h2>
          <p className="mt-1 flex items-baseline gap-2">
            <strong className="text-3xl font-bold tabular-nums text-slate-900">{kcal(data.total_burned)}</strong>
            <span className="text-sm text-slate-500">kcal{isToday ? ' tới giờ' : ''}</span>
          </p>
        </div>
        <Activity aria-hidden="true" className="h-6 w-6 text-sky-500" />
      </div>

      <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
        <div className="rounded-2xl bg-slate-50 px-3 py-2">
          <dt className="flex items-center gap-1 text-xs text-slate-500"><HeartPulse aria-hidden="true" className="h-3.5 w-3.5" /> Cơ thể nghỉ (BMR)</dt>
          <dd className="font-bold tabular-nums text-slate-900">{kcal(data.bmr_so_far)} kcal</dd>
        </div>
        <div className="rounded-2xl bg-slate-50 px-3 py-2">
          <dt className="flex items-center gap-1 text-xs text-slate-500"><Footprints aria-hidden="true" className="h-3.5 w-3.5" /> Vận động</dt>
          <dd className="font-bold tabular-nums text-slate-900">{data.active_kcal === null ? 'Chưa có' : `${kcal(data.active_kcal)} kcal`}</dd>
        </div>
      </dl>

      {data.active_kcal !== null && data.activity_bonus > 0 ? (
        <p className="mt-3 rounded-2xl bg-sky-50 px-3 py-2 text-sm text-slate-800">
          Ăn thêm được <strong className="tabular-nums">+{kcal(data.activity_bonus)} kcal</strong> nhờ vận động
          <span className="block text-xs text-slate-500">Tính 50% calo vận động, tối đa 300 kcal/ngày để không ăn bù quá tay.</span>
        </p>
      ) : data.active_kcal === null ? (
        <Link to="/health" className="mt-3 flex min-h-12 items-center gap-1 text-sm font-semibold text-nutri-primary">
          {data.health_connected ? 'Cho phép đọc calo vận động trong Kết nối sức khỏe' : 'Kết nối sức khỏe để cộng calo vận động'}
          <ChevronRight aria-hidden="true" className="h-4 w-4" />
        </Link>
      ) : null}
      <p className="mt-2 text-xs text-slate-500">BMR tính theo công thức Mifflin–St Jeor từ mục tiêu của bạn; calo vận động do điện thoại/đồng hồ đo.</p>
    </section>
  );
};
