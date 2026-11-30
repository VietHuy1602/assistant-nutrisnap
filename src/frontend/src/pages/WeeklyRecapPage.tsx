/**
 * src/frontend/src/pages/WeeklyRecapPage.tsx
 * "Nhìn lại tuần": ảnh ghép các món đã chụp, số ngày ăn theo thực đơn, calo, cân nặng,
 * món được ghi chú thích nhất. Có thể xuất ảnh tổng kết để chia sẻ.
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, ChevronLeft, ChevronRight, Heart, Share2 } from 'lucide-react';
import { diaryApi, type WeeklyRecap } from '../api/diaryApi';
import { DishPhoto, focusRing } from '../components/checklist/ChecklistParts';
import { Mascot } from '../components/common/Mascot';
import { toLocalISODate } from '../utils/date';
import { isNativeApp, saveAndShareNativeFile } from '../export/saveNativeFile';
import { savedFrame } from '../api/rewardsApi';

const ddmm = (iso: string) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;
function shiftDays(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00`);
  d.setDate(d.getDate() + n);
  return toLocalISODate(d);
}

function loadImage(url: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = url;
  });
}

/** Vẽ ảnh tổng kết tuần (1080x1350) để chia sẻ */
async function renderRecapImage(recap: WeeklyRecap): Promise<Blob> {
  const W = 1080;
  const H = 1350;
  const canvas = document.createElement('canvas');
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw new Error('Thiết bị không hỗ trợ tạo ảnh.');
  const frame = savedFrame(); // khung ảnh mua/mở khóa bằng Lá
  const grad = ctx.createLinearGradient(0, 0, W, H);
  grad.addColorStop(0, '#ecfccb');
  grad.addColorStop(1, '#d1fae5');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = '#0f172a';
  ctx.font = 'bold 56px Inter, sans-serif';
  ctx.fillText('Tuần ăn uống của tôi', 60, 110);
  ctx.font = '600 34px Inter, sans-serif';
  ctx.fillStyle = '#047857';
  ctx.fillText(`${ddmm(recap.start)} – ${ddmm(recap.end)} · NutriSnap`, 60, 165);

  const photos = recap.photos.slice(0, 9);
  const cell = 300;
  const gap = 20;
  const urls: string[] = [];
  try {
    for (let i = 0; i < photos.length; i++) {
      const url = await diaryApi.getPhotoUrl(photos[i].entry_id);
      urls.push(url);
      const img = await loadImage(url);
      const x = 60 + (i % 3) * (cell + gap);
      const y = 210 + Math.floor(i / 3) * (cell + gap);
      const s = Math.min(img.width, img.height);
      ctx.save();
      ctx.beginPath();
      ctx.roundRect(x, y, cell, cell, 28);
      ctx.clip();
      ctx.drawImage(img, (img.width - s) / 2, (img.height - s) / 2, s, s, x, y, cell, cell);
      ctx.restore();
    }
  } finally {
    urls.forEach((u) => URL.revokeObjectURL(u));
  }

  const stats = [
    [`${recap.days_with_ticks}/7`, 'ngày ăn theo thực đơn'],
    [`${recap.dishes_ticked}`, 'món đã chụp'],
    [recap.weight_change === null ? '—' : `${recap.weight_change > 0 ? '+' : ''}${recap.weight_change} kg`, 'cân nặng'],
  ];
  stats.forEach(([value, label], i) => {
    const x = 60 + i * 330;
    ctx.fillStyle = '#ffffff';
    ctx.beginPath();
    ctx.roundRect(x, 1200 - 40, 300, 150, 28);
    ctx.fill();
    ctx.fillStyle = '#0f172a';
    ctx.font = 'bold 52px Inter, sans-serif';
    ctx.fillText(value, x + 28, 1225);
    ctx.fillStyle = '#475569';
    ctx.font = '500 26px Inter, sans-serif';
    ctx.fillText(label, x + 28, 1270);
  });

  if (frame) {
    const colors: Record<string, [string, string]> = {
      frame_leaf: ['#16A34A', '#65A30D'],
      frame_sunset: ['#F97316', '#EC4899'],
      frame_gold: ['#CA8A04', '#FDE047'],
    };
    const [c1, c2] = colors[frame] ?? colors.frame_leaf;
    const fg = ctx.createLinearGradient(0, 0, W, H);
    fg.addColorStop(0, c1);
    fg.addColorStop(1, c2);
    ctx.strokeStyle = fg;
    ctx.lineWidth = 28;
    ctx.beginPath();
    ctx.roundRect(14, 14, W - 28, H - 28, 40);
    ctx.stroke();
  }

  return await new Promise<Blob>((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('Không tạo được ảnh.'))), 'image/png'),
  );
}

export const WeeklyRecapPage: React.FC = () => {
  const today = toLocalISODate(new Date());
  const [end, setEnd] = useState(today);
  const [recap, setRecap] = useState<WeeklyRecap | null>(null);
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const [sharing, setSharing] = useState(false);
  const [shareMsg, setShareMsg] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setStatus('loading');
    diaryApi
      .getWeekRecap(end, controller.signal)
      .then((r) => {
        setRecap(r);
        setStatus('ready');
      })
      .catch(() => {
        if (!controller.signal.aborted) setStatus('error');
      });
    return () => controller.abort();
  }, [end]);

  const share = async () => {
    if (!recap) return;
    setSharing(true);
    setShareMsg(null);
    try {
      const blob = await renderRecapImage(recap);
      const name = `nutrisnap-tuan-${recap.end}.png`;
      if (isNativeApp()) {
        await saveAndShareNativeFile(blob, name, 'Tuần ăn uống của tôi');
      } else {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = name;
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 2000);
      }
      setShareMsg('Đã tạo ảnh tổng kết tuần.');
    } catch {
      setShareMsg('Chưa tạo được ảnh, vui lòng thử lại.');
    } finally {
      setSharing(false);
    }
  };

  const pct = recap && recap.dishes_planned ? Math.round((recap.dishes_ticked / recap.dishes_planned) * 100) : null;

  return (
    <div className="w-full max-w-lg mx-auto flex flex-col gap-4 pb-6">
      <Link to="/capture" className={`hidden min-h-12 items-center gap-1.5 self-start text-sm font-semibold text-slate-500 lg:inline-flex ${focusRing} rounded-lg`}>
        <ArrowLeft className="h-4 w-4" aria-hidden="true" /> Quay lại
      </Link>

      <header className="flex items-center gap-3 rounded-3xl bg-nutri-selected p-4 ring-1 ring-nutri-border/60">
        <Mascot pose="celebrate" size={72} />
        <div className="min-w-0 flex-1">
          <h1 className="text-xl font-bold text-slate-900">Nhìn lại tuần</h1>
          <p className="text-sm text-slate-600">{recap ? `${ddmm(recap.start)} – ${ddmm(recap.end)}` : 'Đang tải…'}</p>
          <div className="mt-1 flex gap-1">
            <button type="button" onClick={() => setEnd(shiftDays(end, -7))} aria-label="Tuần trước" className={`grid h-12 w-12 place-items-center rounded-full bg-white ring-1 ring-slate-200 ${focusRing}`}>
              <ChevronLeft className="h-4 w-4" aria-hidden="true" />
            </button>
            <button type="button" onClick={() => setEnd(shiftDays(end, 7) > today ? today : shiftDays(end, 7))} disabled={end >= today} aria-label="Tuần sau" className={`grid h-12 w-12 place-items-center rounded-full bg-white ring-1 ring-slate-200 disabled:opacity-40 ${focusRing}`}>
              <ChevronRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </header>

      {status === 'loading' && !recap && <p className="py-8 text-center text-sm text-slate-500">Đang tổng kết tuần…</p>}
      {status === 'error' && <p role="alert" className="rounded-2xl border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">Không tải được tổng kết tuần.</p>}

      {recap && (
        <>
          <section aria-label="Số liệu tuần" className="grid grid-cols-2 gap-3">
            {[
              ['Ngày ăn theo thực đơn', `${recap.days_with_ticks}/7`],
              ['Món đã chụp', `${recap.dishes_ticked}${pct !== null ? ` (${pct}%)` : ''}`],
              ['Calo trung bình/ngày', recap.avg_calories ? `${Math.round(recap.avg_calories).toLocaleString('vi-VN')} kcal` : '—'],
              ['Cân nặng', recap.weight_change === null ? '—' : `${recap.weight_change > 0 ? '+' : ''}${recap.weight_change} kg`],
            ].map(([label, value]) => (
              <div key={label} className="rounded-3xl border border-slate-200 bg-white p-4">
                <p className="text-xs font-semibold text-slate-500">{label}</p>
                <p className="mt-1 text-2xl font-extrabold text-slate-900">{value}</p>
              </div>
            ))}
          </section>

          {recap.favorite_dish && (
            <section className="flex items-center gap-3 rounded-3xl border border-nutri-border bg-white p-4">
              <Heart className="h-6 w-6 shrink-0 text-nutri-primary" aria-hidden="true" />
              <p className="text-sm text-slate-800">
                Món bạn khen nhiều nhất: <strong>{recap.favorite_dish}</strong> ({recap.favorite_count} lần ghi chú tích cực)
              </p>
            </section>
          )}

          <section aria-label="Ảnh các món trong tuần" className="rounded-3xl border border-slate-200 bg-white p-4">
            <h2 className="mb-3 text-base font-bold text-slate-900">Ảnh món ăn trong tuần</h2>
            {recap.photos.length === 0 ? (
              <p className="text-sm text-slate-500">Tuần này chưa có ảnh món nào. Chụp món theo thực đơn để có bộ sưu tập nhé!</p>
            ) : (
              <div className="grid grid-cols-3 gap-2">
                {recap.photos.map((p) => (
                  <figure key={p.entry_id} className="relative">
                    <DishPhoto entryId={p.entry_id} className="aspect-square w-full rounded-2xl" alt={p.food_name} />
                    <figcaption className="absolute inset-x-1 bottom-1 truncate rounded-lg bg-slate-900/70 px-1.5 py-0.5 text-xs font-semibold text-white">
                      {ddmm(p.entry_date)} · {p.food_name}
                    </figcaption>
                  </figure>
                ))}
              </div>
            )}
          </section>

          {recap.highlight_notes.length > 0 && (
            <section aria-label="Ghi chú nổi bật" className="rounded-3xl border border-slate-200 bg-white p-4">
              <h2 className="mb-2 text-base font-bold text-slate-900">Ghi chú của bạn</h2>
              <ul className="space-y-2">
                {recap.highlight_notes.map((n) => (
                  <li key={n.entry_id} className="text-sm text-slate-700">
                    <span className="font-semibold">{n.food_name}</span> <span className="text-xs text-slate-400">({ddmm(n.entry_date)})</span>: “{n.note}”
                  </li>
                ))}
              </ul>
            </section>
          )}

          <button
            type="button"
            onClick={() => void share()}
            disabled={sharing || recap.photos.length === 0}
            className={`inline-flex min-h-12 items-center justify-center gap-2 rounded-full bg-nutri-primary text-sm font-bold text-white disabled:opacity-50 ${focusRing}`}
          >
            <Share2 className="h-4 w-4" aria-hidden="true" />
            {sharing ? 'Đang tạo ảnh…' : 'Chia sẻ ảnh tổng kết tuần'}
          </button>
          {shareMsg && <p role="status" className="text-center text-xs text-slate-600">{shareMsg}</p>}
        </>
      )}
    </div>
  );
};

export default WeeklyRecapPage;
