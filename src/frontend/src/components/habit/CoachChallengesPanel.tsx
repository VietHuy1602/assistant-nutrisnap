/**
 * src/frontend/src/components/habit/CoachChallengesPanel.tsx
 * "Coach & thử thách" ở trang Thói quen: gộp Coach tuần này (mục tiêu nhỏ của tuần) và Thử thách & huy hiệu
 * vào một thẻ, chuyển qua lại bằng 2 tab. Cả hai phần đều được tải sẵn (ẩn bằng hidden) để chuyển tab tức thì.
 */

import React, { useId, useRef, useState } from 'react';
import { Target, Trophy, type LucideIcon } from 'lucide-react';
import type { SevenDayChallenge } from '../../api/habitContract';
import { ChallengesPanel } from '../challenge/ChallengesPanel';
import { Mascot } from '../common/Mascot';
import { WeeklyCoachCard } from '../dashboard/WeeklyCoachCard';
import { focusRing } from '../ui/kit';

type Tab = 'coach' | 'challenges';
const TABS: Array<{ key: Tab; label: string; icon: LucideIcon }> = [
  { key: 'coach', label: 'Mục tiêu tuần', icon: Target },
  { key: 'challenges', label: 'Thử thách', icon: Trophy },
];

export const CoachChallengesPanel: React.FC<{ logChallenge?: SevenDayChallenge | null; now?: Date }> = ({ logChallenge, now }) => {
  const [tab, setTab] = useState<Tab>('coach');
  const id = useId();
  const refs = useRef<Record<Tab, HTMLButtonElement | null>>({ coach: null, challenges: null });

  // Mũi tên trái/phải chuyển tab (mẫu tablist chuẩn)
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
    e.preventDefault();
    const next: Tab = tab === 'coach' ? 'challenges' : 'coach';
    setTab(next);
    refs.current[next]?.focus();
  };

  return (
    <section aria-labelledby={`${id}-title`} className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center gap-3">
        <Mascot pose="thinking" size={52} className="shrink-0" />
        <div className="min-w-0">
          <h2 id={`${id}-title`} className="text-base font-bold text-slate-900">Coach & thử thách</h2>
          <p className="text-sm text-slate-500">Mục tiêu nhỏ mỗi tuần và huy hiệu bạn đã đạt.</p>
        </div>
      </div>

      <div role="tablist" aria-label="Coach & thử thách" onKeyDown={onKey} className="mt-4 grid grid-cols-2 gap-1 rounded-full bg-slate-100 p-1">
        {TABS.map(({ key, label, icon: Icon }) => {
          const active = tab === key;
          return (
            <button
              key={key}
              ref={(el) => { refs.current[key] = el; }}
              type="button"
              role="tab"
              id={`${id}-tab-${key}`}
              aria-selected={active}
              aria-controls={`${id}-panel-${key}`}
              tabIndex={active ? 0 : -1}
              onClick={() => setTab(key)}
              className={`flex min-h-12 items-center justify-center gap-1.5 rounded-full px-2 text-sm font-semibold transition-colors ${
                active ? 'bg-white text-nutri-primary shadow-sm' : 'text-slate-600 hover:text-slate-900'
              } ${focusRing}`}
            >
              <Icon aria-hidden="true" className="h-4 w-4 shrink-0" />
              <span className="truncate">{label}</span>
            </button>
          );
        })}
      </div>

      <div role="tabpanel" id={`${id}-panel-coach`} aria-labelledby={`${id}-tab-coach`} hidden={tab !== 'coach'} className="mt-4">
        <WeeklyCoachCard now={now} embedded />
      </div>
      <div role="tabpanel" id={`${id}-panel-challenges`} aria-labelledby={`${id}-tab-challenges`} hidden={tab !== 'challenges'} className="mt-4">
        <ChallengesPanel logChallenge={logChallenge} embedded />
      </div>
    </section>
  );
};
