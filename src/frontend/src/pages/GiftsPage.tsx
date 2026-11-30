/**
 * src/frontend/src/pages/GiftsPage.tsx
 * Đổi quà: dùng Lá đổi thiết bị điện tử MINH HỌA (tai nghe, chuột, bàn phím cơ...).
 * Đây là phần thưởng giả tưởng để thử nghiệm, chưa phải quà thật.
 */

import React, { useEffect, useState } from 'react';
import { BatteryCharging, Gift, Headphones, Keyboard, Mouse, Speaker, Watch, type LucideIcon } from 'lucide-react';
import { rewardsApi, type Prize, type Prizes } from '../api/rewardsApi';
import { normalizeAxiosError } from '../utils/apiError';
import { Card, CardHeader, Notice, Sheet, btn } from '../components/ui/kit';
import { LeafCount } from '../components/rewards/RewardParts';

const ICONS: Record<string, LucideIcon> = { headphones: Headphones, mouse: Mouse, keyboard: Keyboard, speaker: Speaker, watch: Watch, battery: BatteryCharging };

export const GiftsPage: React.FC = () => {
  const [data, setData] = useState<Prizes | null>(null);
  const [confirm, setConfirm] = useState<Prize | null>(null);
  const [notice, setNotice] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    rewardsApi.prizes(controller.signal).then(setData).catch(() => setNotice({ kind: 'error', text: 'Không tải được danh sách quà.' }));
    return () => controller.abort();
  }, []);

  const redeem = async (p: Prize) => {
    setBusy(true);
    setNotice(null);
    try {
      const res = await rewardsApi.redeem(p.key);
      setData(res);
      setNotice({ kind: 'ok', text: `Đã đổi ${p.name}. Mã đổi quà: ${res.redemptions[0]?.code}.` });
    } catch (err) {
      setNotice({ kind: 'error', text: normalizeAxiosError(err).message || 'Chưa đổi được quà, vui lòng thử lại.' });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto flex w-full max-w-lg flex-col gap-4 pb-6">
      <Card label="Đổi quà">
        <CardHeader level="h1" icon={Gift} title="Đổi quà" description="Dùng Lá kiếm được từ nhiệm vụ để đổi thiết bị điện tử." action={data ? <LeafCount value={data.balance} /> : undefined} />
        <p className="mt-3 rounded-2xl bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Quà minh họa: các thiết bị và tên sản phẩm dưới đây là giả tưởng, chưa phải quà thật.
        </p>
      </Card>

      {notice && <Notice kind={notice.kind}>{notice.text}</Notice>}
      {!data && !notice && <p className="py-8 text-center text-sm text-slate-500">Đang tải quà…</p>}

      {data && (
        <ul className="grid grid-cols-2 gap-3" aria-label="Danh sách quà">
          {data.prizes.map((p) => {
            const Icon = ICONS[p.icon] ?? Gift;
            const pct = Math.min(100, Math.round((data.balance / p.cost) * 100));
            return (
              <li key={p.key} className="flex flex-col rounded-3xl border border-slate-200 bg-white p-4 shadow-sm">
                <span aria-hidden="true" className="grid h-16 w-16 place-items-center self-center rounded-2xl bg-nutri-selected text-nutri-primary">
                  <Icon className="h-8 w-8" strokeWidth={1.8} />
                </span>
                <p className="mt-3 text-sm font-semibold leading-snug text-slate-900">{p.name}</p>
                <LeafCount value={p.cost} className="mt-1 text-sm" />
                <div role="progressbar" aria-label={`Tiến độ tích Lá cho ${p.name}`} aria-valuenow={Math.min(data.balance, p.cost)} aria-valuemin={0} aria-valuemax={p.cost} className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100">
                  <div className="h-full rounded-full bg-nutri-primary" style={{ width: `${pct}%` }} />
                </div>
                <button type="button" disabled={!p.can_redeem || busy} onClick={() => setConfirm(p)} className={`${btn.primary} mt-3 w-full px-3`}>
                  {p.can_redeem ? 'Đổi quà' : `Cần thêm ${p.cost - data.balance}`}
                </button>
              </li>
            );
          })}
        </ul>
      )}

      {data && data.redemptions.length > 0 && (
        <Card label="Quà đã đổi">
          <h2 className="text-base font-bold text-slate-900">Quà đã đổi</h2>
          <ul className="mt-2 divide-y divide-slate-100">
            {data.redemptions.map((r) => {
              const Icon = ICONS[r.icon] ?? Gift;
              return (
                <li key={r.code} className="flex items-center gap-3 py-2.5">
                  <Icon aria-hidden="true" className="h-5 w-5 shrink-0 text-nutri-primary" />
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-semibold text-slate-900">{r.prize_name}</span>
                    <span className="block text-xs text-slate-500">Mã {r.code} · {new Date(r.created_at).toLocaleDateString('vi-VN')} · quà minh họa</span>
                  </span>
                  <span className="text-xs font-semibold tabular-nums text-slate-500">-{r.cost}</span>
                </li>
              );
            })}
          </ul>
        </Card>
      )}

      {confirm && (
        <Sheet label={`Đổi ${confirm.name}`} onClose={() => setConfirm(null)}>
          <p className="text-lg font-bold text-slate-900">Đổi {confirm.name}?</p>
          <p className="mt-1 text-sm text-slate-600">Sẽ trừ <LeafCount value={confirm.cost} />. Đây là quà minh họa, chưa phải quà thật.</p>
          <div className="mt-4 grid grid-cols-2 gap-2">
            <button type="button" onClick={() => setConfirm(null)} className={btn.secondary}>Hủy</button>
            <button type="button" onClick={() => { const p = confirm; setConfirm(null); void redeem(p); }} className={btn.primary}>Đổi quà</button>
          </div>
        </Sheet>
      )}
    </div>
  );
};

export default GiftsPage;
