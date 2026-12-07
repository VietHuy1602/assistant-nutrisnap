/**
 * src/frontend/src/components/checklist/ChecklistParts.tsx
 * Thành phần dùng chung cho checklist món ăn: ảnh món (tải kèm cookie), ô tick,
 * bảng ghi chú sau khi chụp và bảng xem lại ảnh + sửa ghi chú.
 */

import React, { useEffect, useState } from 'react';
import { Check, Camera, Trash2, X } from 'lucide-react';
import { diaryApi, type ChecklistEntry } from '../../api/diaryApi';
import { useBackClose } from '../../app/backStack';

export const focusRing = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus';

export function formatTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

/** Ảnh của một món đã tick */
export const DishPhoto: React.FC<{ entryId: number; className?: string; alt: string }> = ({ entryId, className = '', alt }) => {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    let created: string | null = null;
    diaryApi
      .getPhotoUrl(entryId, controller.signal)
      .then((u) => {
        created = u;
        setUrl(u);
      })
      .catch(() => undefined);
    return () => {
      controller.abort();
      if (created) URL.revokeObjectURL(created);
    };
  }, [entryId]);
  if (!url) return <div className={`${className} animate-pulse bg-slate-100`} aria-hidden="true" />;
  return <img src={url} alt={alt} className={`${className} object-cover`} />;
};

/** Ô tick tròn */
export const TickMark: React.FC<{ done: boolean; size?: 'sm' | 'md' }> = ({ done, size = 'md' }) => {
  const box = size === 'sm' ? 'h-6 w-6' : 'h-8 w-8';
  const icon = size === 'sm' ? 'h-3.5 w-3.5' : 'h-5 w-5';
  return done ? (
    <span role="img" aria-label="Đã tick" className={`grid ${box} shrink-0 place-items-center rounded-full bg-nutri-primary text-white`}>
      <Check className={icon} strokeWidth={3} />
    </span>
  ) : (
    <span role="img" aria-label="Chưa tick" className={`block ${box} shrink-0 rounded-full border-2 border-slate-300`} />
  );
};

export const Sheet: React.FC<{ label: string; onClose: () => void; children: React.ReactNode }> = ({ label, onClose, children }) => {
  useBackClose(true, onClose);
  return (
  <div role="dialog" aria-modal="true" aria-label={label} className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/70 p-3 sm:items-center" onClick={onClose}>
    <div className="max-h-[92vh] w-full max-w-md overflow-y-auto rounded-3xl bg-white p-4 shadow-xl" onClick={(e) => e.stopPropagation()}>
      {children}
    </div>
  </div>
  );
};

/** Số gam hợp lệ cho một khẩu phần (giống kiểm tra ở backend: > 0 và ≤ 3000 g) */
export function parseGrams(raw: string): number | null {
  const n = Number(raw.replace(',', '.'));
  return Number.isFinite(n) && n > 0 && n <= 3000 ? Math.round(n * 10) / 10 : null;
}

/** Ô nhập số gam đã ăn + xem trước calo. Calo/100 g lấy từ dữ liệu món trong thực đơn, không đoán. */
export const GramsField: React.FC<{
  id: string;
  value: string;
  onChange: (v: string) => void;
  /** calo trên 100 g của món (từ dữ liệu món) để xem trước calo */
  kcalPer100?: number | null;
  /** khẩu phần trong thực đơn, chỉ để gợi ý (không điền sẵn) */
  planGrams?: number | null;
}> = ({ id, value, onChange, kcalPer100, planGrams }) => {
  const grams = parseGrams(value);
  const per100 = kcalPer100 ?? null;
  return (
    <div className="mt-3">
      <label htmlFor={id} className="block text-sm font-semibold text-slate-800">
        Bạn đã ăn bao nhiêu gam? <span className="text-rose-600" aria-hidden="true">*</span>
      </label>
      <div className="mt-1 flex items-center gap-2">
        <input
          id={id}
          inputMode="decimal"
          value={value}
          onChange={(e) => onChange(e.target.value.replace(/[^0-9.,]/g, '').slice(0, 6))}
          aria-describedby={`${id}-help`}
          aria-invalid={value !== '' && grams === null}
          className={`min-h-12 w-32 rounded-2xl border border-slate-200 px-4 text-base font-semibold tabular-nums ${focusRing}`}
        />
        <span className="text-sm font-semibold text-slate-600">gam</span>
        {grams !== null && per100 !== null && (
          <span className="ml-auto rounded-full bg-nutri-selected px-3 py-1 text-sm font-bold tabular-nums text-nutri-primary">
            ≈ {Math.round((per100 * grams) / 100).toLocaleString('vi-VN')} kcal
          </span>
        )}
      </div>
      <p id={`${id}-help`} className="mt-1 text-xs text-slate-500">
        {value !== '' && grams === null
          ? 'Nhập số gam từ 1 đến 3000.'
          : planGrams
            ? `Cân món ăn rồi nhập số gam thật. Khẩu phần trong thực đơn: ${Math.round(planGrams)} g.`
            : 'Cân món ăn rồi nhập số gam thật để tính calo.'}
      </p>
    </div>
  );
};

/** Sau khi chụp: xem trước ảnh, nhập số gam (bắt buộc) và ghi chú rồi lưu để tick */
export const NoteSheet: React.FC<{
  dishName: string;
  photo: Blob;
  saving: boolean;
  planGrams?: number | null;
  planCalories?: number | null;
  onSave: (note: string, grams: number) => void;
  onCancel: () => void;
}> = ({ dishName, photo, saving, planGrams, planCalories, onSave, onCancel }) => {
  const [note, setNote] = useState('');
  const [gramsText, setGramsText] = useState('');
  const grams = parseGrams(gramsText);
  const [preview, setPreview] = useState<string | null>(null);
  useEffect(() => {
    const u = URL.createObjectURL(photo);
    setPreview(u);
    return () => URL.revokeObjectURL(u);
  }, [photo]);

  return (
    <Sheet label={`Ghi chú cho ${dishName}`} onClose={saving ? () => undefined : onCancel}>
      <h2 className="text-lg font-bold text-slate-900">{dishName}</h2>
      <p className="text-sm text-slate-500">Nhập số gam đã ăn để tính calo, thêm ghi chú nếu muốn, rồi lưu để tick món này.</p>
      {preview && <img src={preview} alt={`Ảnh ${dishName}`} className="mt-3 aspect-video w-full rounded-2xl object-cover" />}
      <GramsField
        id="dish-grams"
        value={gramsText}
        onChange={setGramsText}
        planGrams={planGrams}
        kcalPer100={planGrams && planCalories ? (planCalories / planGrams) * 100 : null}
      />
      <label htmlFor="dish-note" className="mt-3 block text-sm font-semibold text-slate-800">Ghi chú</label>
      <textarea
        id="dish-note"
        value={note}
        onChange={(e) => setNote(e.target.value.slice(0, 500))}
        rows={3}
        placeholder="Ví dụ: ăn hết nửa phần, hơi mặn, thêm rau…"
        className={`mt-1 w-full rounded-2xl border border-slate-200 p-3 text-sm ${focusRing}`}
      />
      <p className="text-right text-xs text-slate-400">{note.length}/500</p>
      <div className="mt-2 grid grid-cols-2 gap-2">
        <button type="button" onClick={onCancel} disabled={saving} className={`min-h-12 rounded-full border border-slate-200 text-sm font-semibold text-slate-600 ${focusRing}`}>
          Hủy
        </button>
        <button
          type="button"
          onClick={() => grams !== null && onSave(note, grams)}
          disabled={saving || grams === null}
          className={`inline-flex min-h-12 items-center justify-center gap-2 rounded-full bg-nutri-primary text-sm font-bold text-white disabled:opacity-60 ${focusRing}`}
        >
          <Check className="h-4 w-4" aria-hidden="true" />
          {saving ? 'Đang lưu…' : 'Lưu & tick'}
        </button>
      </div>
    </Sheet>
  );
};

/** Xem lại ảnh một món đã tick, sửa ghi chú, chụp lại hoặc bỏ tick (chỉ hôm nay) */
export const EntrySheet: React.FC<{
  entry: ChecklistEntry;
  canEditToday: boolean;
  onClose: () => void;
  onNoteSaved: (entry: ChecklistEntry) => void;
  onRetake?: () => void;
  onUntick?: () => void;
}> = ({ entry, canEditToday, onClose, onNoteSaved, onRetake, onUntick }) => {
  const [note, setNote] = useState(entry.note ?? '');
  const [gramsText, setGramsText] = useState(entry.grams ? String(entry.grams) : '');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const grams = parseGrams(gramsText);
  const noteChanged = note.trim() !== (entry.note ?? '');
  const gramsChanged = grams !== null && grams !== (entry.grams ?? null);
  const changed = noteChanged || gramsChanged;
  // calo/100 g suy ra từ chính số liệu backend đã tính cho món này
  const per100 = entry.grams && entry.calories ? (entry.calories / entry.grams) * 100 : null;

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      onNoteSaved(await diaryApi.updateEntry(entry.id, {
        ...(noteChanged ? { note } : {}),
        ...(gramsChanged && grams !== null ? { grams } : {}),
      }));
    } catch {
      setError('Không lưu được thay đổi. Vui lòng thử lại.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Sheet label={`Ảnh ${entry.food_name}`} onClose={onClose}>
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 className="text-lg font-bold text-slate-900">{entry.food_name}</h2>
          <p className="text-xs text-slate-500">Chụp lúc {formatTime(entry.created_at)} · {entry.entry_date.split('-').reverse().join('/')}</p>
        </div>
        <button type="button" onClick={onClose} aria-label="Đóng" className={`grid h-12 w-12 place-items-center rounded-xl hover:bg-slate-100 ${focusRing}`}>
          <X className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>
      <DishPhoto entryId={entry.id} className="mt-3 aspect-square w-full rounded-2xl" alt={`Ảnh ${entry.food_name}`} />
      <GramsField id="entry-grams" value={gramsText} onChange={setGramsText} kcalPer100={per100} />
      <label htmlFor="entry-note" className="mt-3 block text-sm font-semibold text-slate-800">Ghi chú</label>
      <textarea
        id="entry-note"
        value={note}
        onChange={(e) => setNote(e.target.value.slice(0, 500))}
        rows={3}
        placeholder="Chưa có ghi chú"
        className={`mt-1 w-full rounded-2xl border border-slate-200 p-3 text-sm ${focusRing}`}
      />
      {error && <p role="alert" className="mt-1 text-xs text-amber-700">{error}</p>}
      <div className="mt-2 flex flex-wrap gap-2">
        {changed && (
          <button type="button" onClick={save} disabled={saving} className={`min-h-12 rounded-full bg-nutri-primary px-4 text-sm font-bold text-white disabled:opacity-60 ${focusRing}`}>
            {saving ? 'Đang lưu…' : 'Lưu thay đổi'}
          </button>
        )}
        {canEditToday && onRetake && (
          <button type="button" onClick={onRetake} className={`inline-flex min-h-12 items-center gap-1.5 rounded-full border border-slate-200 px-4 text-sm font-semibold text-slate-700 ${focusRing}`}>
            <Camera className="h-4 w-4" aria-hidden="true" /> Chụp lại
          </button>
        )}
        {canEditToday && onUntick && (
          <button type="button" onClick={onUntick} className={`ml-auto inline-flex min-h-12 items-center gap-1.5 rounded-full px-3 text-sm font-semibold text-rose-600 hover:bg-rose-50 ${focusRing}`}>
            <Trash2 className="h-4 w-4" aria-hidden="true" /> Bỏ tick
          </button>
        )}
      </div>
    </Sheet>
  );
};
