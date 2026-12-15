/**
 * src/frontend/src/components/checklist/MealPhotoSheet.tsx
 * Sau khi chụp 1 ảnh cho cả bữa: chọn các món đã ăn trong bữa, nhập số gam thật của từng món (bắt buộc,
 * không đoán) và ghi chú riêng nếu muốn. Calo xem trước = calo/100 g của món trong thực đơn × gam / 100.
 */

import React, { useEffect, useState } from 'react';
import { Check, MessageSquarePlus } from 'lucide-react';
import type { MealPhotoItem } from '../../api/diaryApi';
import { Sheet, focusRing, parseGrams } from './ChecklistParts';

export interface MealDish {
  foodId: number;
  foodName: string;
  /** khẩu phần & calo trong thực đơn: chỉ để gợi ý và tính calo/100 g, không điền sẵn */
  planGrams?: number | null;
  planCalories?: number | null;
  /** đã chụp trước đó (chụp lại): điền lại số gam/ghi chú người dùng đã nhập */
  savedGrams?: number | null;
  savedNote?: string | null;
}

interface Row {
  eaten: boolean;
  grams: string;
  note: string;
  noteOpen: boolean;
}

const kcalOf = (d: MealDish, grams: number | null) =>
  grams !== null && d.planGrams && d.planCalories ? (d.planCalories / d.planGrams) * grams : null;

export const MealPhotoSheet: React.FC<{
  mealLabel: string;
  photo: Blob;
  dishes: MealDish[];
  saving: boolean;
  error?: string | null;
  onSave: (items: MealPhotoItem[]) => void;
  onCancel: () => void;
}> = ({ mealLabel, photo, dishes, saving, error, onSave, onCancel }) => {
  const [rows, setRows] = useState<Record<number, Row>>(() =>
    Object.fromEntries(dishes.map((d) => [d.foodId, {
      eaten: true,
      grams: d.savedGrams ? String(d.savedGrams) : '',
      note: d.savedNote ?? '',
      noteOpen: Boolean(d.savedNote),
    }])),
  );
  const [preview, setPreview] = useState<string | null>(null);
  useEffect(() => {
    const u = URL.createObjectURL(photo);
    setPreview(u);
    return () => URL.revokeObjectURL(u);
  }, [photo]);

  const set = (id: number, patch: Partial<Row>) => setRows((r) => ({ ...r, [id]: { ...r[id], ...patch } }));
  const eaten = dishes.filter((d) => rows[d.foodId].eaten);
  const missing = eaten.filter((d) => parseGrams(rows[d.foodId].grams) === null).length;
  const totalKcal = eaten.reduce((sum, d) => sum + (kcalOf(d, parseGrams(rows[d.foodId].grams)) ?? 0), 0);
  const canSave = eaten.length > 0 && missing === 0 && !saving;

  const save = () => {
    if (!canSave) return;
    onSave(eaten.map((d) => ({ food_id: d.foodId, grams: parseGrams(rows[d.foodId].grams)!, note: rows[d.foodId].note })));
  };

  return (
    <Sheet label={`Lưu ảnh ${mealLabel.toLowerCase()}`} onClose={saving ? () => undefined : onCancel}>
      <h2 className="text-lg font-bold text-slate-900">{mealLabel}</h2>
      <p className="text-sm text-slate-500">Bỏ chọn món chưa ăn, cân và nhập số gam từng món để tính calo.</p>
      {preview && <img src={preview} alt={`Ảnh ${mealLabel.toLowerCase()}`} className="mt-3 h-36 w-full rounded-2xl object-cover" />}

      <ul className="mt-3 divide-y divide-slate-100 rounded-2xl border border-slate-200">
        {dishes.map((d) => {
          const row = rows[d.foodId];
          const grams = parseGrams(row.grams);
          const kcal = kcalOf(d, grams);
          const invalid = row.eaten && row.grams !== '' && grams === null;
          const inputId = `meal-grams-${d.foodId}`;
          return (
            <li key={d.foodId} className="p-3">
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  role="checkbox"
                  aria-checked={row.eaten}
                  aria-label={`Đã ăn ${d.foodName}`}
                  onClick={() => set(d.foodId, { eaten: !row.eaten })}
                  className={`-m-2 grid h-12 w-12 shrink-0 place-items-center rounded-xl ${focusRing}`}
                >
                  <span className={`grid h-6 w-6 place-items-center rounded-md border-2 ${row.eaten ? 'border-nutri-primary bg-nutri-primary text-white' : 'border-slate-300'}`}>
                    {row.eaten && <Check className="h-4 w-4" strokeWidth={3} aria-hidden="true" />}
                  </span>
                </button>
                <div className="min-w-0 flex-1">
                  <p className={`truncate text-sm font-semibold ${row.eaten ? 'text-slate-900' : 'text-slate-400 line-through'}`}>{d.foodName}</p>
                  {/* Dòng phụ: calo xem trước khi đã nhập gam, nếu chưa thì khẩu phần trong thực đơn để tham khảo */}
                  {invalid ? (
                    <p className="text-xs font-semibold text-rose-700">Từ 1 đến 3000 g</p>
                  ) : row.eaten && kcal !== null ? (
                    <p className="text-xs font-bold tabular-nums text-nutri-primary">≈ {Math.round(kcal).toLocaleString('vi-VN')} kcal</p>
                  ) : d.planGrams ? (
                    <p className="text-xs text-slate-500">Thực đơn: {Math.round(d.planGrams)} g</p>
                  ) : null}
                </div>
                {row.eaten && (
                  <>
                    <div className="flex shrink-0 items-center gap-1">
                      <label htmlFor={inputId} className="sr-only">Số gam {d.foodName}</label>
                      <input
                        id={inputId}
                        inputMode="decimal"
                        placeholder="Nhập"
                        value={row.grams}
                        onChange={(e) => set(d.foodId, { grams: e.target.value.replace(/[^0-9.,]/g, '').slice(0, 6) })}
                        aria-invalid={invalid}
                        className={`h-12 w-[4.5rem] rounded-xl border px-2 text-right text-base font-semibold tabular-nums placeholder:text-sm placeholder:font-normal placeholder:text-slate-400 ${invalid ? 'border-rose-400' : 'border-slate-200'} ${focusRing}`}
                      />
                      <span className="text-sm text-slate-500">g</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => set(d.foodId, { noteOpen: !row.noteOpen })}
                      aria-label={`Thêm ghi chú cho ${d.foodName}`}
                      aria-expanded={row.noteOpen}
                      className={`-mr-2 grid h-12 w-10 shrink-0 place-items-center rounded-xl ${row.noteOpen || row.note ? 'text-nutri-primary' : 'text-slate-400'} hover:text-nutri-primary ${focusRing}`}
                    >
                      <MessageSquarePlus className="h-5 w-5" aria-hidden="true" />
                    </button>
                  </>
                )}
              </div>
              {row.eaten && row.noteOpen && (
                <input
                  aria-label={`Ghi chú ${d.foodName}`}
                  value={row.note}
                  onChange={(e) => set(d.foodId, { note: e.target.value.slice(0, 500) })}
                  placeholder="Ví dụ: hơi mặn, ăn không hết…"
                  className={`mt-2 h-12 w-full rounded-xl border border-slate-200 px-3 text-sm ${focusRing}`}
                />
              )}
            </li>
          );
        })}
      </ul>

      <div className="mt-3 flex items-baseline justify-between text-sm">
        <span className="text-slate-600">{eaten.length} món đã ăn</span>
        <span className="font-bold tabular-nums text-slate-900">Tổng ≈ {Math.round(totalKcal).toLocaleString('vi-VN')} kcal</span>
      </div>
      {missing > 0 && eaten.length > 0 && <p className="mt-1 text-xs text-slate-500">Còn {missing} món chưa nhập số gam.</p>}
      {error && <p role="alert" className="mt-1 text-xs font-semibold text-rose-700">{error}</p>}

      <div className="mt-3 grid grid-cols-2 gap-2">
        <button type="button" onClick={onCancel} disabled={saving} className={`min-h-12 rounded-full border border-slate-200 text-sm font-semibold text-slate-600 ${focusRing}`}>
          Hủy
        </button>
        <button type="button" onClick={save} disabled={!canSave}
          className={`inline-flex min-h-12 items-center justify-center gap-2 rounded-full bg-nutri-primary text-sm font-bold text-white disabled:opacity-50 ${focusRing}`}>
          <Check className="h-4 w-4" aria-hidden="true" />
          {saving ? 'Đang lưu…' : `Lưu ${mealLabel.toLowerCase()}`}
        </button>
      </div>
    </Sheet>
  );
};
