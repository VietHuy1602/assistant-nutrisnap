/**
 * src/pages/HealthConnectPage.tsx
 * Kết nối Health Connect: giải thích dữ liệu đọc (bước chân, cân nặng), xin quyền, đồng bộ,
 * bật/tắt tự đồng bộ, mở cài đặt quyền. Trên web: chỉ giải thích (Health Connect chỉ có trên Android).
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Activity, Footprints, RefreshCw, Scale, Settings, ShieldCheck } from 'lucide-react';
import { healthApi, type HealthSummary } from '../api/healthApi';
import { syncHealthNow } from '../hooks/useHealthSync';
import {
  hasHealthPermissions,
  healthAvailability,
  installHealthConnect,
  isAutoSyncOn,
  openHealthConnectSettings,
  requestHealthPermissions,
  setAutoSync,
  type HealthAvailability,
} from '../utils/healthConnect';
import { Card, CardHeader, Notice, btn, focusRing } from '../components/ui/kit';

const fmt = (n: number) => n.toLocaleString('vi-VN');
const timeAgo = (iso: string) => {
  const d = new Date(iso);
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')} ${d.toLocaleDateString('vi-VN')}`;
};

export const HealthConnectPage: React.FC = () => {
  const [availability, setAvailability] = useState<HealthAvailability | null>(null);
  const [granted, setGranted] = useState(false);
  const [auto, setAuto] = useState(isAutoSyncOn());
  const [summary, setSummary] = useState<HealthSummary | null>(null);
  const [busy, setBusy] = useState<'connect' | 'sync' | null>(null);
  const [notice, setNotice] = useState<{ kind: 'ok' | 'error' | 'info'; text: string } | null>(null);

  const refresh = useCallback(async () => {
    const a = await healthAvailability();
    setAvailability(a);
    setGranted(a === 'available' ? await hasHealthPermissions() : false);
    healthApi.summary().then(setSummary).catch(() => undefined);
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const sync = async () => {
    setBusy('sync');
    setNotice(null);
    try {
      const r = await syncHealthNow(30);
      const parts = [`${r.steps_saved} ngày bước chân`, `${r.weights_saved} lần cân`];
      setNotice({ kind: 'ok', text: `Đã đồng bộ ${parts.join(', ')}.${r.weights_skipped ? ` Bỏ qua ${r.weights_skipped} lần cân bất thường.` : ''}` });
      setSummary(await healthApi.summary());
    } catch {
      setNotice({ kind: 'error', text: 'Chưa đồng bộ được. Kiểm tra kết nối mạng rồi thử lại.' });
    } finally {
      setBusy(null);
    }
  };

  const connect = async () => {
    setBusy('connect');
    setNotice(null);
    const ok = await requestHealthPermissions();
    setGranted(ok);
    setBusy(null);
    if (ok) {
      setAutoSync(true);
      setAuto(true);
      await sync();
    } else {
      setNotice({ kind: 'info', text: 'Bạn chưa cho phép đọc bước chân và cân nặng. Có thể cấp quyền sau trong cài đặt Health Connect.' });
    }
  };

  const toggleAuto = () => {
    setAutoSync(!auto);
    setAuto(!auto);
  };

  return (
    <div className="mx-auto flex w-full max-w-lg flex-col gap-4 pb-6">
      <Card label="Kết nối sức khỏe">
        <CardHeader level="h1" icon={Activity} title="Kết nối sức khỏe" description="Tự lấy số bước chân và cân nặng từ Health Connect để bạn khỏi nhập tay." />
        <ul className="mt-4 flex flex-col gap-2 text-sm text-slate-700">
          <li className="flex items-start gap-2"><Footprints aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-nutri-primary" /> Số bước chân mỗi ngày: xem mức vận động.</li>
          <li className="flex items-start gap-2"><Scale aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-nutri-primary" /> Cân nặng: tự cập nhật biểu đồ cân nặng.</li>
          <li className="flex items-start gap-2"><Activity aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-nutri-primary" /> Calo vận động (do điện thoại/đồng hồ đo): cộng vào Tổng calo đã tiêu thụ. Không bắt buộc.</li>
          <li className="flex items-start gap-2"><ShieldCheck aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-nutri-primary" /> Chỉ đọc các dữ liệu này, không ghi vào Health Connect, bạn đồng hành không thấy.</li>
        </ul>
      </Card>

      {notice && <Notice kind={notice.kind}>{notice.text}</Notice>}

      {availability === null && <p className="py-4 text-center text-sm text-slate-500">Đang kiểm tra Health Connect…</p>}

      {availability === 'unsupported' && (
        <Notice kind="info">Health Connect chỉ có trên ứng dụng NutriSnap cho Android. Mở app trên điện thoại để kết nối.</Notice>
      )}

      {availability === 'unavailable' && (
        <Card label="Cài Health Connect">
          <CardHeader icon={Settings} title="Máy chưa có Health Connect" description="Android 14 trở lên có sẵn; máy cũ hơn cần cài ứng dụng Health Connect từ Google Play." />
          <button type="button" onClick={() => void installHealthConnect()} className={`${btn.primary} mt-4 w-full`}>Cài Health Connect</button>
        </Card>
      )}

      {availability === 'available' && !granted && (
        <button type="button" onClick={() => void connect()} disabled={busy !== null} className={`${btn.primary} w-full`}>
          {busy === 'connect' ? 'Đang mở Health Connect…' : 'Kết nối Health Connect'}
        </button>
      )}

      {availability === 'available' && granted && (
        <Card label="Đồng bộ">
          <div className="flex items-center justify-between gap-3">
            <div>
              <p className="text-base font-bold text-slate-900">Tự đồng bộ khi mở app</p>
              <p className="text-sm text-slate-500">Tối đa 30 phút một lần.</p>
            </div>
            <button
              type="button"
              role="switch"
              aria-checked={auto}
              aria-label="Tự đồng bộ khi mở app"
              onClick={toggleAuto}
              className={`relative h-8 w-14 shrink-0 rounded-full transition-colors ${auto ? 'bg-nutri-primary' : 'bg-slate-300'} ${focusRing}`}
            >
              <span className={`absolute top-1 h-6 w-6 rounded-full bg-white shadow transition-all ${auto ? 'left-7' : 'left-1'}`} />
            </button>
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            <button type="button" onClick={() => void sync()} disabled={busy !== null} className={btn.primary}>
              <RefreshCw aria-hidden="true" className={`h-4 w-4 ${busy === 'sync' ? 'animate-spin motion-reduce:animate-none' : ''}`} />
              {busy === 'sync' ? 'Đang đồng bộ…' : 'Đồng bộ ngay'}
            </button>
            <button type="button" onClick={() => void openHealthConnectSettings()} className={btn.secondary}>Quản lý quyền</button>
          </div>
        </Card>
      )}

      {summary?.connected && (
        <Card label="Dữ liệu đã đồng bộ">
          <h2 className="text-base font-bold text-slate-900">Dữ liệu đã đồng bộ</h2>
          <dl className="mt-3 grid grid-cols-3 gap-2 text-center">
            {[
              ['Hôm nay', summary.today_steps !== null ? `${fmt(summary.today_steps)} bước` : '—'],
              ['TB 7 ngày', summary.avg_steps_7 !== null ? `${fmt(summary.avg_steps_7)} bước` : '—'],
              ['Cân nặng', summary.latest_weight !== null ? `${summary.latest_weight} kg` : '—'],
            ].map(([label, value]) => (
              <div key={label} className="rounded-2xl bg-slate-50 px-2 py-3">
                <dt className="text-xs text-slate-500">{label}</dt>
                <dd className="mt-0.5 text-sm font-bold tabular-nums text-slate-900">{value}</dd>
              </div>
            ))}
          </dl>
          {summary.days.length > 1 && (() => {
            const max = Math.max(1, ...summary.days.map((d) => d.steps));
            return (
              <div className="mt-4">
                <h3 className="text-sm font-bold text-slate-900">Bước chân 7 ngày</h3>
                <div className="mt-2 flex h-20 items-end gap-1.5" role="img" aria-label={`Bước chân 7 ngày: ${summary.days.map((d) => `ngày ${d.date.slice(8, 10)} ${fmt(d.steps)} bước`).join(', ')}`}>
                  {summary.days.map((d) => (
                    <div key={d.date} className="flex flex-1 flex-col items-center gap-1">
                      <div className="w-full rounded-md bg-nutri-primary/70" style={{ height: `${Math.max(6, (d.steps / max) * 60)}px` }} />
                      <span className="text-xs text-slate-500">{d.date.slice(8, 10)}</span>
                    </div>
                  ))}
                </div>
              </div>
            );
          })()}
          {summary.last_synced_at && <p className="mt-3 text-xs text-slate-500">Đồng bộ lần cuối: {timeAgo(summary.last_synced_at)}</p>}
        </Card>
      )}
    </div>
  );
};

export default HealthConnectPage;
