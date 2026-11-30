/**
 * src/components/buddy/GroupChallengesPanel.tsx
 * Thử thách nhóm 7 ngày với bạn đồng hành: xem tiến độ từng người (chỉ con số), tạo mới, rời nhóm.
 */

import React, { useEffect, useState } from 'react';
import { Flag, Plus, Trophy, Users } from 'lucide-react';
import { buddyApi, GROUP_KINDS, type Buddy, type GroupChallenge } from '../../api/buddyApi';
import { normalizeAxiosError } from '../../utils/apiError';
import { rewardsApi } from '../../api/rewardsApi';
import { Card, CardHeader, Notice, Sheet, btn, focusRing } from '../ui/kit';

function Progress({ value, max, label }: { value: number; max: number; label: string }) {
  const pct = Math.round((Math.min(value, max) / Math.max(max, 1)) * 100);
  return (
    <div role="progressbar" aria-label={label} aria-valuenow={value} aria-valuemin={0} aria-valuemax={max} className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100">
      <div className="h-full rounded-full bg-nutri-primary" style={{ width: `${pct}%` }} />
    </div>
  );
}

/** Bảng xếp hạng Lá tuần này – chỉ những thành viên đã bật trong mục Phần thưởng. */
const GroupLeaderboard: React.FC<{ groupId: number }> = ({ groupId }) => {
  const [rows, setRows] = useState<Array<{ name: string; is_me: boolean; leaves: number }>>([]);
  useEffect(() => {
    const controller = new AbortController();
    rewardsApi.leaderboard(groupId, controller.signal).then(setRows).catch(() => setRows([]));
    return () => controller.abort();
  }, [groupId]);
  if (rows.length < 2) return null;
  return (
    <div className="mt-3 rounded-2xl bg-slate-50 px-3 py-2" aria-label="Bảng xếp hạng Lá tuần này">
      <p className="text-xs font-semibold text-slate-500">Bảng xếp hạng Lá tuần này</p>
      <ol className="mt-1 space-y-0.5">
        {rows.map((r, i) => (
          <li key={`${r.name}-${i}`} className={`flex justify-between text-sm ${r.is_me ? 'font-semibold text-slate-900' : 'text-slate-700'}`}>
            <span>{i + 1}. {r.is_me ? `${r.name} (bạn)` : r.name}</span>
            <span className="tabular-nums">{r.leaves} Lá</span>
          </li>
        ))}
      </ol>
    </div>
  );
};

export const GroupChallengesPanel: React.FC = () => {
  const [groups, setGroups] = useState<GroupChallenge[] | null>(null);
  const [buddies, setBuddies] = useState<Buddy[]>([]);
  const [creating, setCreating] = useState(false);
  const [kind, setKind] = useState<GroupChallenge['kind']>('active_days');
  const [picked, setPicked] = useState<number[]>([]);
  const [leaving, setLeaving] = useState<GroupChallenge | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    buddyApi.groups(controller.signal).then(setGroups).catch(() => setGroups([]));
    buddyApi.list(controller.signal).then((d) => setBuddies(d.buddies)).catch(() => undefined);
    return () => controller.abort();
  }, []);

  if (groups === null) return null;
  if (!buddies.length && !groups.length) return null; // chưa có bạn đồng hành thì chưa cần thử thách nhóm

  const create = async () => {
    setBusy(true);
    setError(null);
    try {
      setGroups(await buddyApi.createGroup(kind, picked));
      setCreating(false);
      setPicked([]);
    } catch (err) {
      setError(normalizeAxiosError(err).message || 'Chưa tạo được thử thách, vui lòng thử lại.');
    } finally {
      setBusy(false);
    }
  };

  const leave = async (g: GroupChallenge) => {
    setLeaving(null);
    try {
      setGroups(await buddyApi.leaveGroup(g.id));
    } catch {
      setError('Chưa rời được thử thách, vui lòng thử lại.');
    }
  };

  return (
    <Card label="Thử thách nhóm">
      <CardHeader
        icon={Users}
        title="Thử thách nhóm"
        description="Cùng bạn đồng hành hoàn thành một mục tiêu trong 7 ngày: cả nhóm xong thì mỗi người +50 Lá. Mọi người chỉ thấy con số tiến độ."
        action={
          buddies.length > 0 ? (
            <button type="button" onClick={() => setCreating(true)} className={btn.ghost} aria-label="Tạo thử thách nhóm">
              <Plus aria-hidden="true" className="h-4 w-4" /> Tạo
            </button>
          ) : undefined
        }
      />
      {error && !creating && <div className="mt-3"><Notice kind="error">{error}</Notice></div>}

      {groups.length === 0 ? (
        <p className="mt-4 rounded-2xl border border-dashed border-slate-200 p-4 text-center text-sm text-slate-500">
          Chưa có thử thách nhóm nào. Bấm “Tạo” để rủ bạn đồng hành cùng tham gia.
        </p>
      ) : (
        <ul className="mt-4 flex flex-col gap-3">
          {groups.map((g) => (
            <li key={g.id} className={`rounded-2xl border p-4 ${g.completed ? 'border-emerald-200 bg-emerald-50' : 'border-slate-200'}`}>
              <div className="flex items-start gap-2">
                {g.completed ? <Trophy aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0 text-nutri-primary" /> : <Flag aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0 text-nutri-primary" />}
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-bold text-slate-900">{g.title}</p>
                  <p className="text-xs text-slate-500">
                    {g.completed ? 'Cả nhóm đã hoàn thành!' : g.active ? `Còn ${g.days_left} ngày` : 'Đã kết thúc'}
                    {g.team && ` · Cả nhóm: ${g.team_value}/${g.target} ${g.unit}`}
                  </p>
                </div>
              </div>
              {g.team && <Progress value={g.team_value} max={g.target} label={`Tiến độ cả nhóm ${g.title}`} />}
              <ul className="mt-3 flex flex-col gap-2">
                {g.members.map((m) => (
                  <li key={`${g.id}-${m.name}-${m.is_me}`}>
                    <div className="flex items-baseline justify-between gap-2 text-sm">
                      <span className={m.is_me ? 'font-semibold text-slate-900' : 'text-slate-700'}>{m.is_me ? `${m.name} (bạn)` : m.name}</span>
                      <span className="tabular-nums text-slate-600">{g.team ? `${m.value} ${g.unit}` : `${m.value}/${g.target} ${g.unit}`}</span>
                    </div>
                    {!g.team && <Progress value={m.value} max={g.target} label={`Tiến độ của ${m.name}`} />}
                  </li>
                ))}
              </ul>
              <GroupLeaderboard groupId={g.id} />
              {g.active && (
                <button type="button" onClick={() => setLeaving(g)} className={`${btn.ghost} mt-2 -ml-3 text-slate-500`}>
                  Rời thử thách
                </button>
              )}
            </li>
          ))}
        </ul>
      )}

      {creating && (
        <Sheet label="Tạo thử thách nhóm" onClose={() => setCreating(false)}>
          <h2 className="text-lg font-bold text-slate-900">Tạo thử thách nhóm 7 ngày</h2>
          <fieldset className="mt-3">
            <legend className="text-sm font-semibold text-slate-800">Loại thử thách</legend>
            <div className="mt-2 flex flex-col gap-2">
              {GROUP_KINDS.map((k) => (
                <label key={k.kind} className={`flex min-h-12 cursor-pointer items-start gap-3 rounded-2xl border px-3 py-2.5 ${kind === k.kind ? 'border-emerald-400 bg-emerald-50' : 'border-slate-200'}`}>
                  <input type="radio" name="group-kind" checked={kind === k.kind} onChange={() => setKind(k.kind)} className="mt-1 h-4 w-4 accent-emerald-700" />
                  <span>
                    <span className="block text-sm font-semibold text-slate-900">{k.title}</span>
                    <span className="block text-xs text-slate-500">{k.description}</span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
          <fieldset className="mt-4">
            <legend className="text-sm font-semibold text-slate-800">Mời bạn đồng hành (1–4 người)</legend>
            <div className="mt-2 flex flex-col gap-1">
              {buddies.map((b) => {
                const on = picked.includes(b.link_id);
                return (
                  <label key={b.link_id} className="flex min-h-12 cursor-pointer items-center gap-3 rounded-2xl px-2 hover:bg-slate-50">
                    <input
                      type="checkbox"
                      checked={on}
                      disabled={!on && picked.length >= 4}
                      onChange={() => setPicked((p) => (on ? p.filter((x) => x !== b.link_id) : [...p, b.link_id]))}
                      className="h-5 w-5 accent-emerald-700"
                    />
                    <span className="text-sm font-medium text-slate-800">{b.name}</span>
                  </label>
                );
              })}
            </div>
          </fieldset>
          {error && <div className="mt-3"><Notice kind="error">{error}</Notice></div>}
          <div className="mt-4 grid grid-cols-2 gap-2">
            <button type="button" onClick={() => setCreating(false)} className={btn.secondary}>Hủy</button>
            <button type="button" onClick={() => void create()} disabled={busy || picked.length === 0} className={btn.primary}>
              {busy ? 'Đang tạo…' : 'Bắt đầu'}
            </button>
          </div>
        </Sheet>
      )}

      {leaving && (
        <Sheet label="Rời thử thách nhóm" onClose={() => setLeaving(null)}>
          <p className="font-bold text-slate-900">Rời “{leaving.title}”?</p>
          <p className="mt-1 text-sm text-slate-500">Bạn sẽ không còn thấy tiến độ của nhóm này.</p>
          <div className="mt-4 grid grid-cols-2 gap-2">
            <button type="button" onClick={() => setLeaving(null)} className={btn.secondary}>Ở lại</button>
            <button type="button" onClick={() => void leave(leaving)} className={`${btn.primary} ${focusRing}`}>Rời</button>
          </div>
        </Sheet>
      )}
    </Card>
  );
};
