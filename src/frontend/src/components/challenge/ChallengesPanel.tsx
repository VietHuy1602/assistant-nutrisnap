/**
 * src/frontend/src/components/challenge/ChallengesPanel.tsx
 * Một khu vực thử thách duy nhất ở trang Thói quen:
 * - Thử thách "Ghi nhật ký 7 ngày" (từ trạng thái thói quen của backend, trước đây là thẻ riêng).
 * - Các thử thách theo checklist ảnh món, kèm bộ sưu tập huy hiệu.
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Award, CalendarCheck, Camera, NotebookPen, PenLine, Salad, Sunrise, Trophy, type LucideIcon, ChevronRight } from 'lucide-react';
import { challengeApi, type ChallengesResponse } from '../../api/challengeApi';
import type { SevenDayChallenge } from '../../api/habitContract';
import { Mascot } from '../common/Mascot';

const ddmmyyyy = (iso: string) => iso.split('-').reverse().join('/');

const CHALLENGE_ICONS: Record<string, LucideIcon> = {
  sunrise: Sunrise,
  salad: Salad,
  trophy: Trophy,
  calendar: CalendarCheck,
  camera: Camera,
  award: Award,
  pen: PenLine,
  log: NotebookPen,
};

const ChallengeIcon: React.FC<{ name: string; earned?: boolean; className?: string }> = ({ name, earned = true, className = 'h-6 w-6' }) => {
  const Icon = CHALLENGE_ICONS[name] ?? Award;
  return <Icon aria-hidden="true" className={`${className} shrink-0 ${earned ? 'text-nutri-primary' : 'text-slate-400'}`} strokeWidth={2} />;
};

function ProgressBar({ label, value, max, done }: { label: string; value: number; max: number; done: boolean }) {
  const pct = Math.round((Math.min(value, max) / Math.max(max, 1)) * 100);
  return (
    <div role="progressbar" aria-label={label} aria-valuenow={value} aria-valuemin={0} aria-valuemax={max} className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100">
      <div className={`h-full rounded-full ${done ? 'bg-nutri-primary' : 'bg-nutri-primary/60'}`} style={{ width: `${pct}%` }} />
    </div>
  );
}

interface ChallengesPanelProps {
  /** Thử thách ghi nhật ký 7 ngày từ /reports/habit-status (nếu có) */
  logChallenge?: SevenDayChallenge | null;
  /** Nằm trong khối "Coach & thử thách": không có khung/mascot riêng */
  embedded?: boolean;
}

export const ChallengesPanel: React.FC<ChallengesPanelProps> = ({ logChallenge, embedded = false }) => {
  const [data, setData] = useState<ChallengesResponse | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    challengeApi.list(controller.signal).then(setData).catch(() => {
      if (!controller.signal.aborted) setFailed(true);
    });
    return () => controller.abort();
  }, []);

  if (failed && !logChallenge) return null;

  const challenges = data?.challenges ?? [];
  const active = [...challenges].sort((a, b) => Number(a.completed) - Number(b.completed) || b.progress / b.target - a.progress / a.target);
  const earned = challenges.filter((c) => c.badge_earned_on).length + (logChallenge?.isCompleted ? 1 : 0);
  const totalBadges = challenges.length + (logChallenge ? 1 : 0);

  const rewardsLink = (
    <Link to="/rewards" className="inline-flex min-h-12 items-center gap-1 text-sm font-semibold text-nutri-primary">
      Huy hiệu thưởng Lá và vật phẩm · Xem phần thưởng <ChevronRight aria-hidden="true" className="h-4 w-4" />
    </Link>
  );

  return (
    <section
      aria-label="Thử thách và huy hiệu"
      className={embedded ? '' : 'rounded-3xl border border-slate-200 bg-white p-5 shadow-sm'}
    >
      {embedded ? (
        <div>
          <p className="text-sm text-slate-500">Đã đạt <strong className="text-slate-800">{earned}/{totalBadges}</strong> huy hiệu. Hoàn thành bằng cách ghi bữa và chụp món theo thực đơn.</p>
          {rewardsLink}
        </div>
      ) : (
        <div className="flex items-center gap-3">
          <Mascot pose={earned ? 'celebrate' : 'running'} size={56} />
          <div>
            <h2 className="text-base font-bold text-slate-900">Thử thách & huy hiệu</h2>
            <p className="text-sm text-slate-500">Đã đạt {earned}/{totalBadges} huy hiệu. Hoàn thành bằng cách ghi bữa và chụp món theo thực đơn.</p>
            <div className="mt-1">{rewardsLink}</div>
          </div>
        </div>
      )}

      <ul className="mt-4 grid gap-3 sm:grid-cols-2">
        {logChallenge && (
          <li className={`rounded-2xl border p-3 ${logChallenge.isCompleted ? 'border-emerald-200 bg-emerald-50' : 'border-slate-200'}`}>
            <div className="flex items-start gap-2">
              <ChallengeIcon name="log" />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-bold text-slate-900">Ghi nhật ký 7 ngày</p>
                <p className="text-xs text-slate-500">Ghi ít nhất một bữa mỗi ngày trong 7 ngày gần nhất</p>
              </div>
              <span className={`text-xs font-bold ${logChallenge.isCompleted ? 'text-nutri-primary' : 'text-slate-600'}`}>
                {logChallenge.completedDays} / {logChallenge.targetDays} ngày
              </span>
            </div>
            <ProgressBar label="Tiến độ Ghi nhật ký 7 ngày" value={logChallenge.completedDays} max={logChallenge.targetDays} done={logChallenge.isCompleted} />
            <p className="mt-2 text-xs text-slate-500">
              Huy hiệu: <strong className="text-slate-800">{logChallenge.badgeName}</strong>
            </p>
          </li>
        )}
        {active.map((c) => (
          <li key={c.id} className={`rounded-2xl border p-3 ${c.completed ? 'border-emerald-200 bg-emerald-50' : 'border-slate-200'}`}>
            <div className="flex items-start gap-2">
              <ChallengeIcon name={c.icon} />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-bold text-slate-900">{c.title}</p>
                <p className="text-xs text-slate-500">{c.description}</p>
              </div>
              <span className={`text-xs font-bold ${c.completed ? 'text-nutri-primary' : 'text-slate-600'}`}>
                {c.completed ? 'Đã đạt' : `${c.progress}/${c.target}`}
              </span>
            </div>
            <ProgressBar label={`Tiến độ ${c.title}`} value={c.progress} max={c.target} done={c.completed} />
          </li>
        ))}
        {!data && !failed && <li className="h-24 animate-pulse rounded-2xl bg-slate-100" aria-hidden="true" />}
      </ul>

      {challenges.length > 0 && (
        <>
          <h3 className="mt-5 text-sm font-bold text-slate-900">Bộ sưu tập huy hiệu</h3>
          <div className="mt-2 flex flex-wrap gap-2">
            {challenges.map((c) => (
              <div
                key={c.id}
                title={c.badge_earned_on ? `${c.title} – đạt ngày ${ddmmyyyy(c.badge_earned_on)}` : `${c.title} – chưa đạt`}
                aria-label={c.badge_earned_on ? `Huy hiệu ${c.title}, đạt ngày ${ddmmyyyy(c.badge_earned_on)}` : `Huy hiệu ${c.title}, chưa đạt`}
                role="img"
                className={`grid h-14 w-14 place-items-center rounded-2xl ${c.badge_earned_on ? 'bg-amber-50 ring-2 ring-amber-300' : 'bg-slate-100 opacity-50'}`}
              >
                <ChallengeIcon name={c.icon} earned={!!c.badge_earned_on} className="h-7 w-7" />
              </div>
            ))}
          </div>
        </>
      )}
    </section>
  );
};
