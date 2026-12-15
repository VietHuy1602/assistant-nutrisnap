/**
 * src/frontend/src/pages/RoadmapPage.tsx
 * Lộ trình tới mục tiêu: còn bao nhiêu kg, dự kiến đạt vào ngày nào (theo kế hoạch và theo tốc độ thực tế),
 * biểu đồ đường dự kiến so với cân nặng thật, cột mốc, đề xuất điều chỉnh calo và ngân sách calo tuần.
 * Mọi con số do backend tính từ cân nặng và calo người dùng đã ghi.
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarClock, Check, Flag, Gauge, Route, Scale, Wallet } from 'lucide-react';
import { ROADMAP_CHANGED_EVENT, kcal, roadmapApi, vnDate, type Roadmap, type RoadmapPoint } from '../api/roadmapApi';

const num = (n: number | null | undefined) => (n === null || n === undefined ? '—' : n.toLocaleString('vi-VN'));
import { Card, CardHeader, EmptyState, Notice, Sheet, btn } from '../components/ui/kit';
import { normalizeAxiosError } from '../utils/apiError';

const STATUS: Record<Roadmap['status'], { label: string; cls: string }> = {
  ahead: { label: 'Nhanh hơn lộ trình', cls: 'bg-emerald-50 text-emerald-700' },
  on_track: { label: 'Đúng lộ trình', cls: 'bg-emerald-50 text-emerald-700' },
  behind: { label: 'Chậm hơn lộ trình', cls: 'bg-amber-50 text-amber-700' },
  off_course: { label: 'Chưa đúng hướng', cls: 'bg-rose-50 text-rose-700' },
  need_weight: { label: 'Cần thêm cân nặng', cls: 'bg-slate-100 text-slate-600' },
  reached: { label: 'Đã đạt mục tiêu', cls: 'bg-emerald-50 text-emerald-700' },
  maintain: { label: 'Giữ cân', cls: 'bg-slate-100 text-slate-600' },
  no_goal: { label: 'Chưa có mục tiêu', cls: 'bg-slate-100 text-slate-600' },
};

/** Biểu đồ nhỏ: đường dự kiến (nét đứt) và cân nặng thực tế (chấm nối) */
const RoadmapChart: React.FC<{ planned: RoadmapPoint[]; actual: RoadmapPoint[]; target: number | null }> = ({ planned, actual, target }) => {
  const pts = [...planned, ...actual];
  if (pts.length < 2) return null;
  const t = (d: string) => new Date(`${d}T00:00:00`).getTime();
  const xs = pts.map((p) => t(p.date));
  const ws = pts.map((p) => p.weight).concat(target ?? []);
  const [x0, x1] = [Math.min(...xs), Math.max(...xs)];
  const [w0, w1] = [Math.min(...ws) - 0.5, Math.max(...ws) + 0.5];
  const W = 320, H = 150, P = 28;
  const sx = (d: string) => P + ((t(d) - x0) / Math.max(x1 - x0, 1)) * (W - P - 8);
  const sy = (w: number) => 8 + ((w1 - w) / Math.max(w1 - w0, 0.1)) * (H - 28);
  const path = (list: RoadmapPoint[]) => list.map((p, i) => `${i ? 'L' : 'M'}${sx(p.date).toFixed(1)},${sy(p.weight).toFixed(1)}`).join(' ');
  const label = `Đường dự kiến từ ${planned[0]?.weight ?? ''} kg tới ${target ?? ''} kg; cân nặng thực tế ${actual.map((p) => `${vnDate(p.date)}: ${p.weight} kg`).join(', ')}`;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} className="mt-3 w-full">
      {[w1 - 0.5, (w0 + w1) / 2, w0 + 0.5].map((w) => (
        <g key={w}>
          <line x1={P} x2={W - 8} y1={sy(w)} y2={sy(w)} className="stroke-slate-200" strokeWidth={1} />
          <text x={2} y={sy(w) + 4} className="fill-slate-500" fontSize={10}>{w.toFixed(1)}</text>
        </g>
      ))}
      {planned.length > 1 && <path d={path(planned)} fill="none" className="stroke-slate-400" strokeWidth={2} strokeDasharray="5 4" />}
      {actual.length > 1 && <path d={path(actual)} fill="none" className="stroke-nutri-primary" strokeWidth={2.5} />}
      {actual.map((p) => <circle key={p.date} cx={sx(p.date)} cy={sy(p.weight)} r={3} className="fill-nutri-primary" />)}
      <text x={P} y={H - 4} className="fill-slate-500" fontSize={10}>{vnDate(pts.reduce((a, b) => (t(a.date) < t(b.date) ? a : b)).date).slice(0, 5)}</text>
      <text x={W - 8} y={H - 4} textAnchor="end" className="fill-slate-500" fontSize={10}>{vnDate(pts.reduce((a, b) => (t(a.date) > t(b.date) ? a : b)).date).slice(0, 5)}</text>
    </svg>
  );
};

export const RoadmapPage: React.FC = () => {
  const [data, setData] = useState<Roadmap | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    roadmapApi.get(controller.signal).then(setData).catch((err) => {
      if (!controller.signal.aborted) setError(normalizeAxiosError(err).message || 'Không tải được lộ trình.');
    });
    return () => controller.abort();
  }, []);

  const apply = async () => {
    setBusy(true);
    setError(null);
    try {
      const next = await roadmapApi.applyAdjustment();
      setDone(`Đã cập nhật hạn mức calo thành ${kcal(data?.adjustment?.suggested_target)} kcal/ngày.`);
      setData(next);
      window.dispatchEvent(new Event(ROADMAP_CHANGED_EVENT));
    } catch (err) {
      setError(normalizeAxiosError(err).message || 'Không cập nhật được, vui lòng thử lại.');
    } finally {
      setBusy(false);
      setConfirm(false);
    }
  };

  if (!data) {
    return <div className="mx-auto max-w-lg py-10 text-center text-sm text-slate-500">{error ? <Notice kind="error">{error}</Notice> : 'Đang tải lộ trình…'}</div>;
  }
  if (!data.has_goal) {
    return (
      <div className="mx-auto max-w-lg py-6">
        <EmptyState icon={Route} title="Chưa có lộ trình" description={data.message} action={<Link to="/goal-setup" className={btn.primary}>Đặt mục tiêu</Link>} />
      </div>
    );
  }

  const st = STATUS[data.status];
  const adj = data.adjustment;
  const wk = data.week;
  const isGoalRoad = data.status !== 'maintain';

  return (
    <div className="mx-auto flex w-full max-w-lg flex-col gap-4 pb-6">
      <Card label="Lộ trình của bạn">
        <CardHeader level="h1" icon={Route} title="Lộ trình của bạn" description={`${num(data.start_weight)} kg → ${num(data.target_weight)} kg`} />
        <div className="mt-4 flex items-end justify-between gap-3">
          <div>
            <p className="text-sm text-slate-500">{isGoalRoad ? 'Còn lại' : 'Hiện tại'}</p>
            <p className="text-3xl font-black tabular-nums text-slate-900">
              {isGoalRoad ? data.remaining_kg?.toLocaleString('vi-VN') : data.current_weight?.toLocaleString('vi-VN')} <span className="text-base font-bold text-slate-500">kg</span>
            </p>
          </div>
          <span className={`rounded-full px-3 py-1 text-sm font-semibold ${st.cls}`}>{st.label}</span>
        </div>
        <p className="mt-2 text-sm text-slate-700">{data.message}</p>
        {isGoalRoad && (
          <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
            <div className="rounded-2xl bg-slate-50 p-3">
              <dt className="flex items-center gap-1 text-xs text-slate-500"><CalendarClock aria-hidden="true" className="h-3.5 w-3.5" /> Theo kế hoạch</dt>
              <dd className="mt-0.5 font-bold text-slate-900">{vnDate(data.planned_end_date)}</dd>
              <dd className="text-xs text-slate-500">{num(data.pace_kg_week)} kg/tuần</dd>
            </div>
            <div className="rounded-2xl bg-slate-50 p-3">
              <dt className="flex items-center gap-1 text-xs text-slate-500"><Gauge aria-hidden="true" className="h-3.5 w-3.5" /> Theo tốc độ thực tế</dt>
              <dd className="mt-0.5 font-bold text-slate-900">{data.projected_end_date ? vnDate(data.projected_end_date) : 'Chưa đủ dữ liệu'}</dd>
              <dd className="text-xs text-slate-500">{data.actual_rate_kg_week !== null ? `${data.actual_rate_kg_week > 0 ? '+' : ''}${num(data.actual_rate_kg_week)} kg/tuần` : 'cần cân 2 lần cách nhau 1 tuần'}</dd>
            </div>
          </dl>
        )}
        <RoadmapChart planned={data.planned} actual={data.actual} target={data.target_weight} />
        {data.planned.length > 1 && (
          <p className="mt-1 flex flex-wrap gap-3 text-xs text-slate-500">
            <span className="flex items-center gap-1"><span aria-hidden="true" className="inline-block h-0.5 w-4 border-t-2 border-dashed border-slate-400" /> Dự kiến</span>
            <span className="flex items-center gap-1"><span aria-hidden="true" className="inline-block h-0.5 w-4 bg-nutri-primary" /> Thực tế</span>
          </p>
        )}
        <Link to="/goal-setup" className={`${btn.ghost} mt-2 -ml-3`}><Scale aria-hidden="true" className="h-4 w-4" /> Ghi cân nặng / đổi mục tiêu</Link>
      </Card>

      {data.milestones.length > 0 && (
        <Card label="Cột mốc">
          <CardHeader icon={Flag} title="Cột mốc" description="Mỗi mốc là một bước nhỏ tới mục tiêu." />
          <ol className="mt-3 space-y-2">
            {data.milestones.map((m) => (
              <li key={m.weight} className={`flex items-center gap-3 rounded-2xl border p-3 ${m.reached_date ? 'border-emerald-200 bg-emerald-50' : 'border-slate-200'}`}>
                <span aria-hidden="true" className={`grid h-8 w-8 shrink-0 place-items-center rounded-full ${m.reached_date ? 'bg-nutri-primary text-white' : 'bg-slate-100 text-slate-500'}`}>
                  {m.reached_date ? <Check className="h-4 w-4" /> : <Flag className="h-4 w-4" />}
                </span>
                <span className="flex-1 text-sm font-semibold text-slate-900">{m.weight.toLocaleString('vi-VN')} kg</span>
                <span className="text-xs text-slate-500">{m.reached_date ? `Đạt ${vnDate(m.reached_date)}` : `Dự kiến ${vnDate(m.planned_date)}`}</span>
              </li>
            ))}
          </ol>
        </Card>
      )}

      {adj && (
        <Card label="Calo theo cơ thể bạn">
          <CardHeader icon={Gauge} title="Calo theo cơ thể bạn" description="So sánh calo bạn đã ghi với cân nặng thay đổi thật." />
          <p className="mt-3 text-sm text-slate-700">{adj.message}</p>
          {adj.status === 'not_enough_data' && (
            <p className="mt-2 text-xs text-slate-500">Hiện có {adj.intake_days} ngày ghi calo và {adj.weight_logs} lần cân trong 21 ngày qua.</p>
          )}
          {adj.status === 'suggest' && (
            <>
              <p className="mt-2 text-xs text-slate-500">Chỉ chính xác khi bạn ghi đủ các bữa đã ăn. Mỗi lần điều chỉnh tối đa 200 kcal và không dưới mức an toàn.</p>
              <button type="button" onClick={() => setConfirm(true)} className={`${btn.primary} mt-3`}>Xem và điều chỉnh</button>
            </>
          )}
          {done && <div className="mt-3"><Notice kind="ok">{done}</Notice></div>}
        </Card>
      )}

      {wk && (
        <Card label="Ngân sách calo tuần">
          <CardHeader icon={Wallet} title="Ngân sách calo tuần" description={`${vnDate(wk.week_start).slice(0, 5)} – ${vnDate(wk.week_end).slice(0, 5)} · ${kcal(wk.daily_target)} kcal × 7 ngày`} />
          <div className="mt-3 flex items-baseline justify-between text-sm">
            <span className="font-semibold text-slate-900">{kcal(wk.consumed)} / {kcal(wk.budget)} kcal</span>
            <span className={wk.remaining >= 0 ? 'text-slate-500' : 'font-semibold text-amber-700'}>
              {wk.remaining >= 0 ? `còn ${kcal(wk.remaining)}` : `vượt ${kcal(-wk.remaining)}`}
            </span>
          </div>
          <div role="progressbar" aria-label="Calo đã dùng trong tuần" aria-valuenow={wk.consumed} aria-valuemin={0} aria-valuemax={wk.budget} className="mt-2 h-2.5 overflow-hidden rounded-full bg-slate-100">
            <div className={`h-full rounded-full ${wk.remaining >= 0 ? 'bg-nutri-primary' : 'bg-amber-500'}`} style={{ width: `${Math.min(100, (wk.consumed / Math.max(wk.budget, 1)) * 100)}%` }} />
          </div>
          <p className="mt-3 rounded-2xl bg-nutri-selected px-3 py-2 text-sm text-slate-800">
            Hôm nay nên ăn khoảng <strong className="tabular-nums">{kcal(wk.today_allowance)} kcal</strong> để giữ đúng ngân sách tuần
            {wk.today_allowance <= wk.safety_floor ? ' (đã ở mức an toàn tối thiểu, không cần ăn bù ít hơn)' : ''}.
          </p>
          {wk.unlogged_days > 0 && (
            <p className="mt-1 text-xs text-slate-500">{wk.unlogged_days} ngày chưa ghi bữa được tính bằng hạn mức ngày, không coi là đã nhịn ăn.</p>
          )}
          <ul className="mt-3 grid grid-cols-7 gap-1.5" aria-label="Calo từng ngày trong tuần">
            {wk.days.map((d, i) => {
              const ratio = Math.min(1.3, d.consumed / Math.max(wk.daily_target, 1));
              return (
                <li key={d.date} className="flex flex-col items-center gap-1" aria-label={`${['Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy', 'Chủ nhật'][i]}: ${kcal(d.consumed)} kcal`}>
                  <div className="flex h-16 w-full items-end overflow-hidden rounded-lg bg-slate-100">
                    <div className={`w-full rounded-lg ${d.consumed > wk.daily_target ? 'bg-amber-500' : 'bg-nutri-primary/80'}`} style={{ height: `${(ratio / 1.3) * 100}%` }} />
                  </div>
                  <span className={`text-xs ${d.is_today ? 'font-bold text-nutri-primary' : 'text-slate-500'}`}>{['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'][i]}</span>
                </li>
              );
            })}
          </ul>
        </Card>
      )}

      {error && <Notice kind="error">{error}</Notice>}

      {confirm && adj?.suggested_target && (
        <Sheet label="Điều chỉnh hạn mức calo" onClose={() => setConfirm(false)}>
          <h2 className="text-base font-bold text-slate-900">Điều chỉnh hạn mức calo?</h2>
          <p className="mt-1 text-sm text-slate-600">
            Từ <strong>{kcal(adj.current_target)}</strong> thành <strong>{kcal(adj.suggested_target)}</strong> kcal/ngày. Đạm, tinh bột, chất béo được tính lại theo tỉ lệ mục tiêu của bạn.
          </p>
          <div className="mt-4 grid grid-cols-2 gap-2">
            <button type="button" onClick={() => setConfirm(false)} className={btn.secondary}>Để sau</button>
            <button type="button" onClick={() => void apply()} disabled={busy} className={btn.primary}>{busy ? 'Đang lưu…' : 'Đồng ý'}</button>
          </div>
        </Sheet>
      )}
    </div>
  );
};

export default RoadmapPage;
