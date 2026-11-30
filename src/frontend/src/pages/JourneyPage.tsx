/**
 * src/frontend/src/pages/JourneyPage.tsx
 * Hành trình của tôi: tổng số món / ngày / ghi chú, ảnh "Ngày này…", dòng thời gian các cột mốc.
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Flag, History } from 'lucide-react';
import { journeyApi, type Journey } from '../api/journeyApi';
import { Card, CardHeader, EmptyState, Notice, btn } from '../components/ui/kit';
import { MemoryPhotos, MilestoneTimeline, ddmmyyyy } from '../components/journey/JourneyParts';

export const JourneyPage: React.FC = () => {
  const [data, setData] = useState<Journey | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    journeyApi.get(controller.signal).then(setData).catch(() => {
      if (!controller.signal.aborted) setFailed(true);
    });
    return () => controller.abort();
  }, []);

  return (
    <div className="mx-auto flex w-full max-w-lg flex-col gap-4 pb-6">
      <Card label="Hành trình của tôi">
        <CardHeader level="h1" icon={Flag} title="Hành trình của tôi" description="Những cột mốc bạn đã đi qua cùng NutriSnap." />
        {data && (
          <dl className="mt-4 grid grid-cols-3 gap-2 text-center">
            {[
              ['Món đã chụp', data.totals.dishes],
              ['Ngày ghi nhật ký', data.totals.active_days],
              ['Ghi chú', data.totals.notes],
            ].map(([label, value]) => (
              <div key={label} className="rounded-2xl bg-slate-50 px-2 py-3">
                <dt className="text-xs text-slate-500">{label}</dt>
                <dd className="mt-0.5 text-xl font-bold tabular-nums text-slate-900">{Number(value).toLocaleString('vi-VN')}</dd>
              </div>
            ))}
          </dl>
        )}
      </Card>

      {failed && <Notice kind="error">Không tải được hành trình. Vui lòng thử lại sau.</Notice>}
      {!data && !failed && <p className="py-8 text-center text-sm text-slate-500">Đang tải hành trình…</p>}

      {data?.memories.map((g) => (
        <Card key={g.label} label={`Ngày này ${g.label}`}>
          <CardHeader icon={History} title={`Ngày này ${g.label}`} description={ddmmyyyy(g.date)} />
          <div className="mt-3">
            <MemoryPhotos group={g} />
          </div>
        </Card>
      ))}

      {data && (
        <Card label="Các cột mốc">
          <h2 className="text-base font-bold text-slate-900">Các cột mốc</h2>
          <div className="mt-3">
            {data.milestones.length ? (
              <MilestoneTimeline milestones={data.milestones} />
            ) : (
              <EmptyState
                icon={Flag}
                title="Cột mốc đầu tiên đang chờ bạn"
                description="Chụp món đầu tiên theo thực đơn để bắt đầu hành trình."
                action={<Link to="/capture" className={btn.primary}>Chụp món</Link>}
              />
            )}
          </div>
        </Card>
      )}
    </div>
  );
};

export default JourneyPage;
