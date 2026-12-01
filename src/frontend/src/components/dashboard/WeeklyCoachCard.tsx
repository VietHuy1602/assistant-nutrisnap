/**
 * src/frontend/src/components/dashboard/WeeklyCoachCard.tsx
 * Coach tổng kết tuần: lời Coach + vài câu tổng kết 7 ngày qua, chọn MỘT mục tiêu nhỏ cho tuần,
 * theo dõi tiến độ; "Hỏi Coach" mở khung chat AI với câu hỏi về tuần này.
 * Các lựa chọn do backend đề xuất từ số liệu thật (ảnh món, bước chân, cân nặng, món mới), chia nhóm,
 * chỉ tiêu vừa sức theo mức hiện tại. Gợi ý chọn hiện vào Chủ nhật – thứ Ba; "Đổi mục tiêu" mở danh sách
 * bất cứ lúc nào mà không mất mục tiêu đang có.
 */

import React, { useEffect, useState } from 'react';
import { Compass, Footprints, MessageCircle, NotebookPen, Salad, Scale, Target, type LucideIcon } from 'lucide-react';
import { coachApi, type WeeklyCheckin, type WeeklyGoalOption } from '../../api/coachApi';
import { useOptionalChat } from '../../context/ChatContext';
import { Mascot } from '../common/Mascot';
import { Card, Notice, btn, focusRing } from '../ui/kit';

const PICK_WEEKDAYS = new Set([0, 1, 2]); // Chủ nhật, thứ Hai, thứ Ba

const CATEGORY_ICONS: Record<string, LucideIcon> = {
  'Dinh dưỡng': Salad,
  'Ghi nhật ký': NotebookPen,
  'Vận động': Footprints,
  'Khám phá': Compass,
  'Theo dõi': Scale,
};

const DIFFICULTY_STYLE: Record<string, string> = {
  Dễ: 'bg-emerald-50 text-emerald-700',
  Vừa: 'bg-amber-50 text-amber-700',
  'Thử thách': 'bg-rose-50 text-rose-700',
};

const GoalOptions: React.FC<{ options: WeeklyGoalOption[]; busy: string | null; onPick: (key: string) => void }> = ({ options, busy, onPick }) => (
  <ul className="mt-2 flex flex-col gap-2">
    {options.map((o) => {
      const Icon = (o.category && CATEGORY_ICONS[o.category]) || Target;
      return (
        <li key={o.key}>
          <button
            type="button"
            onClick={() => onPick(o.key)}
            disabled={busy !== null}
            className={`flex min-h-12 w-full items-start gap-3 rounded-2xl border px-3 py-2.5 text-left transition-colors hover:border-emerald-300 hover:bg-emerald-50 disabled:opacity-60 ${o.recommended ? 'border-emerald-300 bg-emerald-50/60' : 'border-slate-200 bg-white'} ${focusRing}`}
          >
            <Icon aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0 text-nutri-primary" />
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-semibold text-slate-900">{busy === o.key ? 'Đang lưu…' : o.title}</span>
              <span className="block text-xs text-slate-500">{o.reason}</span>
              <span className="mt-1 flex flex-wrap gap-1.5">
                {o.recommended && <span className="rounded-full bg-nutri-primary px-2 py-0.5 text-xs font-semibold text-white">Coach đề xuất</span>}
                {o.category && <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">{o.category}</span>}
                {o.difficulty && <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${DIFFICULTY_STYLE[o.difficulty] ?? 'bg-slate-100 text-slate-600'}`}>{o.difficulty}</span>}
              </span>
            </span>
          </button>
        </li>
      );
    })}
  </ul>
);

/**
 * embedded: nằm trong khối "Coach & thử thách" ở trang Thói quen – không có khung thẻ riêng, không mascot/tiêu đề
 * lớn, và luôn cho chọn mục tiêu (người dùng đã chủ động mở trang Thói quen).
 */
export const WeeklyCoachCard: React.FC<{ now?: Date; embedded?: boolean }> = ({ now, embedded = false }) => {
  const weekday = (now ?? new Date()).getDay();
  const chat = useOptionalChat();
  const [data, setData] = useState<WeeklyCheckin | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [changing, setChanging] = useState(false); // đang mở danh sách để đổi mục tiêu (giữ mục tiêu cũ tới khi chọn)

  useEffect(() => {
    const controller = new AbortController();
    coachApi.weekly(controller.signal).then(setData).catch(() => undefined);
    return () => controller.abort();
  }, []);

  if (!data) return null;
  if (data.stage === 'pick' && !embedded && !PICK_WEEKDAYS.has(weekday)) return null;

  const choose = async (key: string) => {
    setBusy(key);
    setError(null);
    try {
      setData(await coachApi.setGoal(key));
      setChanging(false);
    } catch {
      setError('Chưa lưu được mục tiêu, vui lòng thử lại.');
    } finally {
      setBusy(null);
    }
  };

  const askCoach = () => {
    if (!chat) return;
    chat.openChat();
    const q = data.goal
      ? `Coach ơi, tuần này mình đặt mục tiêu “${data.goal.title}” và đang được ${data.goal.value}/${data.goal.target} ${data.goal.unit}. Gợi ý giúp mình cách đạt được nhé.`
      : 'Coach ơi, nhận xét giúp mình 7 ngày ăn uống vừa qua và nên cải thiện điều gì trước?';
    void chat.send(q);
  };

  const g = data.goal;
  const pct = g ? Math.round((g.value / Math.max(g.target, 1)) * 100) : 0;

  const body = (
    <>
      {embedded ? (
        <p className="rounded-2xl rounded-tl-sm bg-slate-50 px-3 py-2 text-sm text-slate-800">{data.message}</p>
      ) : (
        <div className="flex items-start gap-3">
          <Mascot pose={data.stage === 'done' ? 'celebrate' : 'thinking'} size={56} className="shrink-0 -mt-1" />
          <div className="min-w-0 flex-1">
            <h2 className="text-base font-bold text-slate-900">Coach tuần này</h2>
            <p className="mt-1 rounded-2xl rounded-tl-sm bg-slate-50 px-3 py-2 text-sm text-slate-800">{data.message}</p>
          </div>
        </div>
      )}

      {data.stage === 'pick' && (
        <>
          <ul className="mt-3 space-y-1 text-sm text-slate-600">
            {data.summary.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
          <p className="mt-4 text-sm font-semibold text-slate-900">
            Chọn mục tiêu cho tuần {data.starts_tomorrow ? 'tới' : 'này'}:
          </p>
          <GoalOptions options={data.options} busy={busy} onPick={(key) => void choose(key)} />
        </>
      )}

      {g && (
        <div className="mt-4">
          <div className="flex items-baseline justify-between gap-2">
            <p className="text-sm font-semibold text-slate-900">{g.title}</p>
            <span className="text-sm font-bold tabular-nums text-nutri-primary">{g.value}/{g.target} {g.unit}</span>
          </div>
          <div role="progressbar" aria-label={`Tiến độ ${g.title}`} aria-valuenow={g.value} aria-valuemin={0} aria-valuemax={g.target} className="mt-2 h-2.5 overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-nutri-primary transition-all motion-reduce:transition-none" style={{ width: `${pct}%` }} />
          </div>
          {data.starts_tomorrow && <p className="mt-2 text-xs text-slate-500">Mục tiêu bắt đầu từ thứ Hai.</p>}
        </div>
      )}

      {changing && g && (
        <div className="mt-4">
          <p className="text-sm font-semibold text-slate-900">Chọn mục tiêu khác cho tuần {data.starts_tomorrow ? 'tới' : 'này'}:</p>
          <p className="text-xs text-slate-500">Gợi ý dựa trên 7 ngày qua của bạn, chỉ tiêu vừa sức với mức hiện tại.</p>
          {data.options.length ? (
            <GoalOptions options={data.options} busy={busy} onPick={(key) => void choose(key)} />
          ) : (
            <p className="mt-2 text-sm text-slate-500">Bạn đang làm tốt mọi mục tiêu Coach theo dõi, cứ giữ nhịp này nhé.</p>
          )}
          <button type="button" onClick={() => setChanging(false)} className={`${btn.ghost} mt-2 -ml-3`}>Giữ mục tiêu hiện tại</button>
        </div>
      )}

      {error && <div className="mt-3"><Notice kind="error">{error}</Notice></div>}

      <div className="mt-4 flex flex-wrap items-center gap-2">
        {chat && (
          <button type="button" onClick={askCoach} className={btn.secondary}>
            <MessageCircle aria-hidden="true" className="h-4 w-4" /> Hỏi Coach
          </button>
        )}
        {g && !g.done && !changing && (
          <button type="button" onClick={() => setChanging(true)} disabled={busy !== null} className={btn.ghost}>
            Đổi mục tiêu
          </button>
        )}
      </div>
    </>
  );

  return embedded ? <div>{body}</div> : <Card label="Coach tuần này">{body}</Card>;
};
