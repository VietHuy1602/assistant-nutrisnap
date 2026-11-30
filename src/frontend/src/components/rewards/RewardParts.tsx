/**
 * src/frontend/src/components/rewards/RewardParts.tsx
 * Thành phần dùng chung của phần thưởng: số Lá, danh sách nhiệm vụ, thanh cấp độ.
 */

import React from 'react';
import { Check, Circle, Leaf } from 'lucide-react';
import type { Level, Quest } from '../../api/rewardsApi';

export const LeafCount: React.FC<{ value: number; className?: string }> = ({ value, className = '' }) => (
  <span className={`inline-flex items-center gap-1 font-bold tabular-nums text-nutri-primary ${className}`}>
    <Leaf aria-hidden="true" className="h-4 w-4" fill="currentColor" fillOpacity={0.2} />
    {value.toLocaleString('vi-VN')} <span className="sr-only">Lá</span><span aria-hidden="true">Lá</span>
  </span>
);

export const QuestList: React.FC<{ quests: Quest[]; bonus: Quest }> = ({ quests, bonus }) => (
  <ul className="flex flex-col gap-2">
    {[...quests, bonus].map((q) => (
      <li key={q.key} className={`flex min-h-12 items-center gap-3 rounded-2xl px-3 py-2 ${q.done ? 'bg-emerald-50' : 'bg-slate-50'}`}>
        {q.done ? (
          <span role="img" aria-label="Đã xong" className="grid h-6 w-6 shrink-0 place-items-center rounded-full bg-nutri-primary text-white">
            <Check className="h-4 w-4" strokeWidth={3} />
          </span>
        ) : (
          <Circle role="img" aria-label="Chưa xong" className="h-6 w-6 shrink-0 text-slate-300" />
        )}
        <span className={`min-w-0 flex-1 text-sm ${q.done ? 'font-semibold text-slate-900' : 'text-slate-700'} ${q.key === 'bonus' ? 'italic' : ''}`}>{q.title}</span>
        <span className={`text-xs font-bold tabular-nums ${q.done ? 'text-nutri-primary' : 'text-slate-500'}`}>+{q.points}</span>
      </li>
    ))}
  </ul>
);

export const LevelBar: React.FC<{ level: Level }> = ({ level }) => {
  const pct = level.next_at ? Math.min(100, Math.round((level.lifetime / level.next_at) * 100)) : 100;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="font-semibold text-slate-900">Cấp {level.index + 1} · {level.name}</span>
        <span className="text-xs tabular-nums text-slate-500">{level.next_at ? `${level.lifetime}/${level.next_at} Lá` : 'Cấp cao nhất'}</span>
      </div>
      <div role="progressbar" aria-label="Tiến độ lên cấp" aria-valuenow={level.lifetime} aria-valuemin={0} aria-valuemax={level.next_at ?? level.lifetime} className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100">
        <div className="h-full rounded-full bg-nutri-primary" style={{ width: `${pct}%` }} />
      </div>
      {level.next_name && <p className="mt-1 text-xs text-slate-500">Lên “{level.next_name}” để mở quyền lợi mới.</p>}
    </div>
  );
};
