/**
 * src/frontend/src/components/buddy/BuddyPanel.tsx
 * Bạn đồng hành (trang Bạn bè): chia sẻ mã mời, nhập mã của bạn bè, xem số món đã tick hôm nay của nhau,
 * nhắn tin, cổ vũ / tặng Lá và hủy kết nối.
 * Chỉ hiển thị tên và số món – không có ảnh, ghi chú, calo hay cân nặng.
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Copy, RefreshCw, Users, UserMinus, Heart, MessageCircle } from 'lucide-react';
import { BUDDY_UNREAD_EVENT, buddyApi, type BuddiesResponse, type Buddy } from '../../api/buddyApi';
import { normalizeAxiosError } from '../../utils/apiError';
import { Sheet } from '../ui/kit';
import { rewardsApi } from '../../api/rewardsApi';
import { isNativeApp } from '../../export/saveNativeFile';
import { useBackClose } from '../../app/backStack';

const focus = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus';

export const BuddyPanel: React.FC = () => {
  const [data, setData] = useState<BuddiesResponse | null>(null);
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [confirmRemove, setConfirmRemove] = useState<Buddy | null>(null);
  const [cheering, setCheering] = useState<Buddy | null>(null);
  useBackClose(!!confirmRemove, () => setConfirmRemove(null));

  useEffect(() => {
    const controller = new AbortController();
    buddyApi.list(controller.signal).then(setData).catch(() => undefined);
    return () => controller.abort();
  }, []);

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setMsg(null);
    try {
      await fn();
    } catch (err) {
      setMsg({ ok: false, text: normalizeAxiosError(err).message || 'Có lỗi xảy ra, vui lòng thử lại.' });
    } finally {
      setBusy(false);
    }
  };

  const shareCode = async () => {
    if (!data) return;
    const text = `Cùng mình giữ thói quen ăn uống trên NutriSnap nhé! Nhập mã bạn đồng hành: ${data.my_code}`;
    try {
      if (isNativeApp()) {
        const { Share } = await import('@capacitor/share');
        await Share.share({ title: 'Mã bạn đồng hành NutriSnap', text });
      } else {
        await navigator.clipboard.writeText(data.my_code);
        setMsg({ ok: true, text: 'Đã sao chép mã mời.' });
      }
    } catch {
      /* người dùng đóng bảng chia sẻ */
    }
  };

  if (!data) return null;
  const full = data.buddies.length >= data.max_buddies;

  return (
    <section aria-label="Bạn đồng hành" className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center gap-2">
        <Users className="h-5 w-5 text-nutri-primary" aria-hidden="true" />
        <h2 className="text-base font-bold text-slate-900">Bạn đồng hành</h2>
      </div>
      <p className="mt-1 text-sm text-slate-500">
        Kết nối với bạn bè để thấy tiến độ tick món hằng ngày của nhau. Bạn đồng hành chỉ thấy tên và số món đã tick, không thấy ảnh, ghi chú, calo hay cân nặng.
      </p>

      {data.cheers.length > 0 && (
        <div className="mt-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-3" aria-label="Lời cổ vũ nhận được">
          <div className="flex items-center justify-between gap-2">
            <p className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
              <Heart className="h-4 w-4 text-nutri-primary" aria-hidden="true" />
              {data.unread_cheers > 0 ? `${data.unread_cheers} lời cổ vũ mới` : 'Lời cổ vũ gần đây'}
            </p>
            {data.unread_cheers > 0 && (
              <button type="button" onClick={() => void run(async () => {
                setData(await buddyApi.markCheersRead());
                window.dispatchEvent(new Event(BUDDY_UNREAD_EVENT));
              })} className={`min-h-12 rounded-full px-3 text-sm font-semibold text-nutri-primary ${focus}`}>
                Đã xem
              </button>
            )}
          </div>
          <ul className="mt-1 space-y-1">
            {data.cheers.slice(0, 5).map((c) => (
              <li key={c.id} className={`text-sm ${c.read ? 'text-slate-600' : 'font-semibold text-slate-900'}`}>
                {c.from_name}: “{c.message}”
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-2 rounded-2xl bg-nutri-selected p-3">
        <span className="text-xs font-semibold text-slate-600">Mã của bạn</span>
        <span className="rounded-xl bg-white px-3 py-1.5 font-mono text-lg font-bold tracking-widest text-slate-900 ring-1 ring-nutri-border" aria-label={`Mã mời ${data.my_code.split('').join(' ')}`}>
          {data.my_code}
        </span>
        <button type="button" onClick={() => void shareCode()} className={`inline-flex min-h-12 items-center gap-1.5 rounded-full bg-nutri-primary px-4 text-sm font-semibold text-white hover:bg-nutri-dark ${focus}`}>
          <Copy className="h-4 w-4" aria-hidden="true" /> {isNativeApp() ? 'Gửi mã' : 'Sao chép'}
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => void run(async () => {
            const next = await buddyApi.resetCode();
            setData({ ...data, my_code: next });
            setMsg({ ok: true, text: 'Đã đổi mã mời, mã cũ không dùng được nữa.' });
          })}
          aria-label="Đổi mã mời"
          className={`grid h-12 w-12 place-items-center rounded-full text-nutri-primary hover:bg-white ${focus}`}
        >
          <RefreshCw className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      <form
        className="mt-3 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (!code.trim()) return;
          void run(async () => {
            setData(await buddyApi.join(code));
            setCode('');
            setMsg({ ok: true, text: 'Đã kết nối bạn đồng hành!' });
          });
        }}
      >
        <label htmlFor="buddy-code" className="sr-only">Mã của bạn bè</label>
        <input
          id="buddy-code"
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase().slice(0, 12))}
          placeholder="Nhập mã của bạn bè"
          disabled={full}
          autoCapitalize="characters"
          autoComplete="off"
          className={`min-h-12 flex-1 rounded-full border border-slate-200 px-4 font-mono text-sm uppercase tracking-widest ${focus}`}
        />
        <button type="submit" disabled={busy || full || !code.trim()} className={`min-h-12 rounded-full bg-nutri-primary px-5 text-sm font-bold text-white disabled:opacity-50 ${focus}`}>
          Kết nối
        </button>
      </form>
      {full && <p className="mt-1 text-xs text-slate-500">Bạn đã có tối đa {data.max_buddies} bạn đồng hành.</p>}
      {msg && <p role={msg.ok ? 'status' : 'alert'} className={`mt-2 text-xs font-semibold ${msg.ok ? 'text-emerald-700' : 'text-amber-700'}`}>{msg.text}</p>}

      {data.buddies.length > 0 ? (
        <ul className="mt-4 space-y-2">
          {data.buddies.map((b) => {
            const pct = b.today_total ? Math.round((b.today_done / b.today_total) * 100) : 0;
            return (
              <li key={b.link_id} className="rounded-2xl border border-slate-200 p-3">
                <div className="flex items-center gap-3">
                  <span aria-hidden="true" className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-nutri-selected text-sm font-bold text-nutri-primary ring-1 ring-nutri-border">
                    {b.name.charAt(0).toUpperCase()}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-slate-900">
                      {b.name}
                      {b.level_name && <span className="ml-2 rounded-full bg-nutri-selected px-2 py-0.5 text-xs font-medium text-nutri-primary">{b.level_name}</span>}
                    </p>
                    <p className="text-xs text-slate-500">
                      {b.today_total ? `Hôm nay ${b.today_done}/${b.today_total} món` : 'Hôm nay chưa có thực đơn'} · {b.days_active_7}/7 ngày tuần này
                    </p>
                    <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
                      <div className="h-full rounded-full bg-nutri-primary" style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                  <button type="button" onClick={() => setConfirmRemove(b)} aria-label={`Hủy kết nối ${b.name}`} className={`grid h-12 w-12 shrink-0 place-items-center rounded-full text-slate-400 hover:bg-rose-50 hover:text-rose-600 ${focus}`}>
                    <UserMinus className="h-4 w-4" aria-hidden="true" />
                  </button>
                </div>
                <div className="mt-2 flex gap-2">
                  <Link
                    to={`/friends/chat?id=${b.link_id}`}
                    aria-label={b.unread_messages ? `Nhắn tin với ${b.name}, ${b.unread_messages} tin chưa đọc` : `Nhắn tin với ${b.name}`}
                    className={`flex min-h-12 min-w-0 flex-1 items-center gap-2 rounded-full bg-nutri-selected px-4 text-sm font-semibold text-nutri-primary hover:bg-emerald-100 ${focus}`}
                  >
                    <MessageCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span className="min-w-0 flex-1 truncate">{b.last_message ? b.last_message.split('\n')[0] : 'Nhắn tin'}</span>
                    {!!b.unread_messages && (
                      <span aria-hidden="true" className="grid h-6 min-w-6 shrink-0 place-items-center rounded-full bg-rose-600 px-1.5 text-xs font-bold text-white">{b.unread_messages}</span>
                    )}
                  </Link>
                  <button
                    type="button"
                    onClick={() => setCheering(b)}
                    disabled={b.cheered_today}
                    aria-label={b.cheered_today ? `Đã cổ vũ ${b.name} hôm nay` : `Cổ vũ ${b.name}`}
                    className={`inline-flex min-h-12 shrink-0 items-center gap-1 rounded-full border border-nutri-border px-4 text-sm font-semibold text-nutri-primary hover:bg-nutri-selected disabled:border-slate-200 disabled:text-slate-400 disabled:hover:bg-transparent ${focus}`}
                  >
                    <Heart className="h-4 w-4" aria-hidden="true" fill={b.cheered_today ? 'currentColor' : 'none'} />
                    {b.cheered_today ? 'Đã cổ vũ' : 'Cổ vũ'}
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="mt-4 rounded-2xl border border-dashed border-slate-200 p-4 text-center text-sm text-slate-500">
          Chưa có bạn đồng hành. Gửi mã của bạn cho một người bạn để cùng nhau giữ thói quen.
        </p>
      )}

      {cheering && (
        <Sheet label={`Cổ vũ ${cheering.name}`} onClose={() => setCheering(null)}>
          <h2 className="text-base font-bold text-slate-900">Cổ vũ {cheering.name}</h2>
          <p className="mt-1 text-sm text-slate-500">Chọn một lời động viên. Mỗi ngày bạn gửi được một lời cho mỗi người.</p>
          <ul className="mt-3 flex flex-col gap-2">
            {Object.entries(data.cheer_options).map(([kind, text]) => (
              <li key={kind}>
                <button
                  type="button"
                  onClick={() => {
                    const target = cheering;
                    setCheering(null);
                    void run(async () => {
                      setData(await buddyApi.cheer(target.link_id, kind));
                      setMsg({ ok: true, text: `Đã gửi lời cổ vũ tới ${target.name}.` });
                    });
                  }}
                  className={`flex min-h-12 w-full items-center gap-2 rounded-2xl border border-slate-200 px-4 text-left text-sm font-semibold text-slate-800 hover:border-emerald-300 hover:bg-emerald-50 ${focus}`}
                >
                  <Heart className="h-4 w-4 shrink-0 text-nutri-primary" aria-hidden="true" /> {text}
                </button>
              </li>
            ))}
          </ul>
          <h3 className="mt-5 text-sm font-semibold text-slate-800">Hoặc tặng Lá</h3>
          <p className="text-xs text-slate-500">Mỗi ngày tặng tối đa 100 Lá. Lá được tặng không tính vào cấp độ.</p>
          <div className="mt-2 grid grid-cols-3 gap-2">
            {[10, 20, 50].map((amount) => (
              <button
                key={amount}
                type="button"
                onClick={() => {
                  const target = cheering;
                  setCheering(null);
                  void run(async () => {
                    await rewardsApi.gift(target.link_id, amount);
                    setMsg({ ok: true, text: `Đã tặng ${amount} Lá cho ${target.name}.` });
                  });
                }}
                className={`min-h-12 rounded-full border border-nutri-border text-sm font-semibold text-nutri-primary hover:bg-nutri-selected ${focus}`}
              >
                {amount} Lá
              </button>
            ))}
          </div>
        </Sheet>
      )}

      {confirmRemove && (
        <div role="alertdialog" aria-modal="true" aria-label="Xác nhận hủy kết nối" className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 p-3 sm:items-center">
          <div className="w-full max-w-sm rounded-3xl bg-white p-5">
            <p className="font-bold text-slate-900">Hủy kết nối với {confirmRemove.name}?</p>
            <p className="mt-1 text-sm text-slate-500">Hai bạn sẽ không còn thấy tiến độ của nhau. Có thể kết nối lại bằng mã mời.</p>
            <div className="mt-4 grid grid-cols-2 gap-2">
              <button type="button" onClick={() => setConfirmRemove(null)} className={`min-h-12 rounded-full border border-slate-200 text-sm font-semibold ${focus}`}>Giữ lại</button>
              <button
                type="button"
                onClick={() => {
                  const b = confirmRemove;
                  setConfirmRemove(null);
                  void run(async () => {
                    await buddyApi.remove(b.link_id);
                    setData({ ...data, buddies: data.buddies.filter((x) => x.link_id !== b.link_id) });
                  });
                }}
                className={`min-h-12 rounded-full bg-rose-600 text-sm font-bold text-white ${focus}`}
              >
                Hủy kết nối
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
