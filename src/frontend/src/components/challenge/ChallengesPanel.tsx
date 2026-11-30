/**
 * src/frontend/src/components/challenge/ChallengesPanel.tsx
 * Thử thách ngắn hạn kèm thanh tiến độ và bộ sưu tập huy hiệu đã đạt.
 */

import React, { useEffect, useState } from 'react';
import { challengeApi, type ChallengesResponse } from '../../api/challengeApi';
import { Mascot } from '../common/Mascot';

const ddmmyyyy = (iso: string) => iso.split('-').reverse().join('/');

export const ChallengesPanel: React.FC = () => {
  const [data, setData] = useState<ChallengesResponse | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    challengeApi.list(controller.signal).then(setData).catch(() => {
      if (!controller.signal.aborted) setFailed(true);
    });
    return () => controller.abort();
  }, []);

  if (failed) return null;
  if (!data) return <div className="h-40 animate-pulse rounded-2xl bg-slate-100" aria-hidden="true" />;

  const active = [...data.challenges].sort((a, b) => Number(a.completed) - Number(b.completed) || b.progress / b.target - a.progress / a.target);
  const badges = data.challenges.filter((c) => c.badge_earned_on);

  return (
    <section aria-label="Thử thách và huy hiệu" className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center gap-3">
        <Mascot pose={badges.length ? 'celebrate' : 'running'} size={56} />
        <div>
          <h2 className="text-lg font-bold text-slate-900">Thử thách & huy hiệu</h2>
          <p className="text-xs text-slate-500">Đã đạt {data.badges_earned}/{data.challenges.length} huy hiệu. Hoàn thành bằng cách chụp món theo thực đơn.</p>
        </div>
      </div>

      <ul className="mt-4 grid gap-3 sm:grid-cols-2">
        {active.map((c) => {
          const pct = Math.round((c.progress / Math.max(c.target, 1)) * 100);
          return (
            <li key={c.id} className={`rounded-2xl border p-3 ${c.completed ? 'border-emerald-200 bg-emerald-50' : 'border-slate-200'}`}>
              <div className="flex items-start gap-2">
                <span aria-hidden="true" className="text-2xl leading-none">{c.icon}</span>
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-bold text-slate-900">{c.title}</p>
                  <p className="text-xs text-slate-500">{c.description}</p>
                </div>
                <span className={`text-xs font-bold ${c.completed ? 'text-emerald-700' : 'text-slate-600'}`}>
                  {c.completed ? 'Đạt ✓' : `${c.progress}/${c.target}`}
                </span>
              </div>
              <div
                role="progressbar"
                aria-label={`Tiến độ ${c.title}`}
                aria-valuenow={c.progress}
                aria-valuemin={0}
                aria-valuemax={c.target}
                className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100"
              >
                <div className={`h-full rounded-full ${c.completed ? 'bg-emerald-500' : 'bg-gradient-to-r from-lime-400 to-emerald-500'}`} style={{ width: `${pct}%` }} />
              </div>
            </li>
          );
        })}
      </ul>

      <h3 className="mt-5 text-sm font-bold text-slate-900">Bộ sưu tập huy hiệu</h3>
      <div className="mt-2 flex flex-wrap gap-2">
        {data.challenges.map((c) => (
          <div
            key={c.id}
            title={c.badge_earned_on ? `${c.title} – đạt ngày ${ddmmyyyy(c.badge_earned_on)}` : `${c.title} – chưa đạt`}
            aria-label={c.badge_earned_on ? `Huy hiệu ${c.title}, đạt ngày ${ddmmyyyy(c.badge_earned_on)}` : `Huy hiệu ${c.title}, chưa đạt`}
            role="img"
            className={`grid h-14 w-14 place-items-center rounded-2xl text-2xl ${c.badge_earned_on ? 'bg-gradient-to-br from-amber-100 to-yellow-200 ring-2 ring-amber-300' : 'bg-slate-100 grayscale opacity-40'}`}
          >
            {c.icon}
          </div>
        ))}
      </div>
    </section>
  );
};
