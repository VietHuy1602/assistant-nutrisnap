/**
 * src/frontend/src/components/journey/JourneyParts.tsx
 * Thành phần của "Hành trình": nhóm ảnh "Ngày này…" và dòng thời gian các cột mốc.
 */

import React from 'react';
import { Award, CalendarDays, Camera, CheckCircle2, Scale, Sparkles, Target, Users, type LucideIcon } from 'lucide-react';
import type { MemoryGroup, Milestone } from '../../api/journeyApi';
import { DishPhoto } from '../checklist/ChecklistParts';

const ICONS: Record<string, LucideIcon> = {
  camera: Camera,
  calendar: CalendarDays,
  check: CheckCircle2,
  scale: Scale,
  target: Target,
  users: Users,
  award: Award,
  sparkles: Sparkles,
};

export const ddmmyyyy = (iso: string) => iso.split('-').reverse().join('/');
const monthLabel = (iso: string) => `Tháng ${Number(iso.slice(5, 7))}/${iso.slice(0, 4)}`;

export const MemoryPhotos: React.FC<{ group: MemoryGroup; max?: number }> = ({ group, max = 6 }) => {
  const photos = group.photos.slice(0, max);
  const withNote = photos.find((p) => p.note);
  return (
    <div>
      <div className={`grid gap-2 ${photos.length === 1 ? 'grid-cols-1' : photos.length === 2 ? 'grid-cols-2' : 'grid-cols-3'}`}>
        {photos.map((p) => (
          <figure key={p.entry_id} className="relative">
            <DishPhoto entryId={p.entry_id} className="aspect-square w-full rounded-2xl" alt={p.food_name} />
            <figcaption className="absolute inset-x-1 bottom-1 truncate rounded-lg bg-slate-900/70 px-1.5 py-0.5 text-xs font-medium text-white">
              {p.food_name}
            </figcaption>
          </figure>
        ))}
      </div>
      {withNote && (
        <p className="mt-2 text-sm text-slate-600">
          Bạn đã ghi: “{withNote.note}” <span className="text-slate-400">({withNote.food_name})</span>
        </p>
      )}
    </div>
  );
};

export const MilestoneTimeline: React.FC<{ milestones: Milestone[] }> = ({ milestones }) => {
  const groups: Array<{ month: string; items: Milestone[] }> = [];
  for (const m of milestones) {
    const month = monthLabel(m.date);
    const last = groups[groups.length - 1];
    if (last && last.month === month) last.items.push(m);
    else groups.push({ month, items: [m] });
  }
  return (
    <div className="flex flex-col gap-5">
      {groups.map((g) => (
        <section key={g.month} aria-label={g.month}>
          <h3 className="text-sm font-semibold text-slate-500">{g.month}</h3>
          <ol className="mt-2 flex flex-col gap-3">
            {g.items.map((m) => {
              const Icon = ICONS[m.icon] ?? Sparkles;
              return (
                <li key={m.key} className="flex items-start gap-3">
                  <span aria-hidden="true" className="grid h-10 w-10 shrink-0 place-items-center rounded-2xl bg-nutri-selected text-nutri-primary">
                    <Icon className="h-5 w-5" strokeWidth={2.2} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-semibold text-slate-900">{m.title}</p>
                    <p className="text-sm text-slate-500">{m.description}</p>
                  </div>
                  <time dateTime={m.date} className="shrink-0 text-xs tabular-nums text-slate-400">{ddmmyyyy(m.date).slice(0, 5)}</time>
                </li>
              );
            })}
          </ol>
        </section>
      ))}
    </div>
  );
};
