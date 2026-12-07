/**
 * src/frontend/src/pages/MealDiaryPage.tsx
 * Chụp ảnh bữa ăn: mỗi bữa trong thực đơn đã đồng ý (sáng, trưa, phụ, tối) chỉ cần chụp 1 ảnh chung,
 * rồi nhập số gam từng món đã ăn -> các món đó được tick. Xem lại ảnh và ghi chú các ngày trước qua lịch tháng.
 * Ảnh không được nhận diện món ăn, chỉ dùng làm nhật ký.
 */

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Camera, CheckCircle2, ChevronLeft, ChevronRight, Edit3, RotateCcw, Sparkles, UtensilsCrossed } from 'lucide-react';
import { diaryApi, type ChecklistDay, type ChecklistEntry, type ChecklistMeal, type ChecklistMonth, type MealPhotoItem } from '../api/diaryApi';
import { DishPhoto, EntrySheet, focusRing } from '../components/checklist/ChecklistParts';
import { MealPhotoSheet, type MealDish } from '../components/checklist/MealPhotoSheet';
import { DateNavigator } from '../components/dashboard/DateNavigator';
import { isNativeCameraAvailable, takeNativePhoto } from '../utils/nativeCamera';
import { prepareImageForUpload, validateImageFile } from '../utils/image';
import { formatVNDate, toLocalISODate } from '../utils/date';
import { formatMonthDisplay, shiftMonthKey } from '../utils/month';
import { monthGrid } from '../utils/habitCalendar';
import { normalizeAxiosError } from '../utils/apiError';
import { MealIcon } from '../components/common/MealIcon';

const WEEKDAYS = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];
const fmt = (n: number) => Math.round(n).toLocaleString('vi-VN');
const errText = (err: unknown, fallback: string) => normalizeAxiosError(err).message || fallback;

/** Các món trong thực đơn của bữa (kèm số gam/ghi chú đã lưu nếu chụp lại) để nhập trong bảng sau khi chụp */
const dishesOf = (meal: ChecklistMeal): MealDish[] =>
  meal.items.filter((i) => i.in_plan).map((i) => ({
    foodId: i.food_id, foodName: i.food_name, planGrams: i.grams, planCalories: i.calories,
    savedGrams: i.entry?.grams, savedNote: i.entry?.note,
  }));

export const MealDiaryPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const todayStr = toLocalISODate(new Date());
  // ?date=YYYY-MM-DD (từ lối tắt ở Tổng quan) mở đúng ngày đang xem, không cho ngày tương lai
  const paramDate = searchParams.get('date');
  const initialDate = paramDate && /^\d{4}-\d{2}-\d{2}$/.test(paramDate) && paramDate <= todayStr ? paramDate : todayStr;
  const [date, setDate] = useState(initialDate);
  const [day, setDay] = useState<ChecklistDay | null>(null);
  const [month, setMonth] = useState<ChecklistMonth | null>(null);
  const [monthKey, setMonthKey] = useState(initialDate.slice(0, 7));
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const [reload, setReload] = useState(0);
  const [notice, setNotice] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null);
  const [pending, setPending] = useState<{ meal: ChecklistMeal; photo: Blob } | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [viewing, setViewing] = useState<ChecklistEntry | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const targetRef = useRef<ChecklistMeal | null>(null);

  const highlightMeal = searchParams.get('meal');
  const isToday = date === todayStr;

  useEffect(() => {
    const controller = new AbortController();
    setStatus('loading');
    diaryApi
      .getDay(date, controller.signal)
      .then((d) => {
        setDay(d);
        setStatus('ready');
      })
      .catch(() => {
        if (!controller.signal.aborted) setStatus('error');
      });
    return () => controller.abort();
  }, [date, reload]);

  useEffect(() => {
    const controller = new AbortController();
    diaryApi.getMonth(monthKey, controller.signal).then(setMonth).catch(() => undefined);
    return () => controller.abort();
  }, [monthKey, reload]);

  const choosePhoto = useCallback(async (meal: ChecklistMeal) => {
    setNotice(null);
    setSaveError(null);
    if (isNativeCameraAvailable()) {
      const result = await takeNativePhoto();
      if (result.status === 'ok') setPending({ meal, photo: result.blob });
      else if (result.status === 'error') setNotice({ kind: 'error', text: result.message });
      return;
    }
    targetRef.current = meal;
    fileInputRef.current?.click();
  }, []);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    const meal = targetRef.current;
    targetRef.current = null;
    if (!file || !meal) return;
    const check = validateImageFile(file);
    if (!check.valid) {
      setNotice({ kind: 'error', text: check.error ?? 'Ảnh không hợp lệ.' });
      return;
    }
    setPending({ meal, photo: file });
  };

  const savePending = async (items: MealPhotoItem[]) => {
    if (!pending) return;
    setSaving(true);
    setSaveError(null);
    try {
      const { blob } = await prepareImageForUpload(pending.photo, { maxDimension: 1280, quality: 0.8 });
      await diaryApi.uploadMealPhoto(pending.meal.meal_type, blob, items);
      setNotice({ kind: 'ok', text: `Đã lưu ${pending.meal.label.toLowerCase()} (${items.length} món).` });
      setPending(null);
      setReload((n) => n + 1);
    } catch (err) {
      setSaveError(errText(err, 'Không lưu được ảnh. Vui lòng thử lại.'));
    } finally {
      setSaving(false);
    }
  };

  const untick = async (entry: ChecklistEntry) => {
    try {
      await diaryApi.deleteEntry(entry.id);
      setViewing(null);
      setReload((n) => n + 1);
    } catch (err) {
      setNotice({ kind: 'error', text: errText(err, 'Không bỏ tick được. Vui lòng thử lại.') });
    }
  };

  const pickDate = (d: string) => {
    setDate(d);
    setMonthKey(d.slice(0, 7));
    setNotice(null);
  };

  const monthDays = new Map((month?.days ?? []).map((d) => [d.date, d]));
  const grid = (() => {
    const [y, m] = monthKey.split('-').map(Number);
    return monthGrid({ year: y, month: m });
  })();
  // Tiến độ theo bữa: bữa có món trong thực đơn và đã chụp ít nhất 1 món
  const planMeals = (day?.meals ?? []).filter((m) => m.items.some((i) => i.in_plan));
  const mealsDone = planMeals.filter((m) => m.items.some((i) => i.in_plan && i.entry)).length;

  return (
    <div className="w-full max-w-lg mx-auto flex flex-col gap-4 pb-6">
      <input
        ref={fileInputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        capture="environment"
        className="hidden"
        onChange={handleFileChange}
        data-testid="diary-file-input"
      />

      <section aria-label="Món cần chụp" className="bg-white p-5 rounded-3xl border border-slate-200 shadow-sm flex flex-col gap-3">
        <div>
          <h1 className="text-lg font-bold text-slate-900">{isToday ? 'Chụp ảnh món ăn hôm nay' : `Nhật ký ${formatVNDate(date)}`}</h1>
          <p className="text-sm text-slate-500">Mỗi bữa chụp 1 ảnh chung, rồi nhập số gam từng món.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <DateNavigator currentDate={date} onDateChange={pickDate} />
          <Link to="/weekly-recap" className={`inline-flex min-h-12 items-center gap-1.5 rounded-full border border-slate-200 bg-white px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50 ${focusRing}`}>
            <Sparkles className="h-4 w-4 text-nutri-primary" aria-hidden="true" /> Nhìn lại tuần
          </Link>
        </div>

        {day?.has_plan && (
          <div>
            <p className="text-xs font-semibold text-slate-600">Đã chụp {mealsDone}/{planMeals.length} bữa</p>
            <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
              <div className="h-full rounded-full bg-nutri-primary transition-all" style={{ width: `${planMeals.length ? (mealsDone / planMeals.length) * 100 : 0}%` }} />
            </div>
          </div>
        )}

        {notice && (
          <div role={notice.kind === 'error' ? 'alert' : 'status'} className={`rounded-2xl px-3 py-2 text-xs font-semibold border ${notice.kind === 'ok' ? 'bg-emerald-50 text-emerald-800 border-emerald-200' : 'bg-amber-50 text-amber-900 border-amber-200'}`}>
            {notice.text}
          </div>
        )}
        {status === 'error' && (
          <div role="alert" className="flex items-center justify-between rounded-2xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
            <span>Không tải được danh sách món.</span>
            <button type="button" onClick={() => setReload((n) => n + 1)} className={`font-semibold underline ${focusRing}`}>Thử lại</button>
          </div>
        )}
        {status === 'loading' && !day && <p className="py-6 text-center text-sm text-slate-500">Đang tải…</p>}

        {day && !day.has_plan && day.meals.length === 0 && status !== 'loading' && (
          <div className="rounded-2xl border border-dashed border-emerald-200 p-5 text-center">
            <UtensilsCrossed className="mx-auto h-8 w-8 text-emerald-500" aria-hidden="true" />
            <p className="mt-2 font-semibold text-slate-800">{isToday ? 'Hôm nay chưa có thực đơn' : 'Ngày này không có thực đơn'}</p>
            {isToday && (
              <>
                <p className="mt-1 text-sm text-slate-500">Vào mục Thực đơn, chọn món và bấm “Đồng ý tất cả” để có danh sách bữa cần chụp.</p>
                <Link to="/meal-plan" className={`mt-3 inline-flex min-h-12 items-center rounded-full bg-nutri-primary px-5 text-sm font-bold text-white ${focusRing}`}>
                  Mở Thực đơn
                </Link>
              </>
            )}
          </div>
        )}
      </section>

      {day?.meals.map((meal) => {
        const planned = meal.items.filter((i) => i.in_plan);
        const captured = meal.items.filter((i) => i.entry);
        const kcal = captured.reduce((sum, i) => sum + (i.entry?.calories ?? 0), 0);
        const cover = captured[0]?.entry;
        const highlighted = highlightMeal === meal.meal_type && isToday && captured.length === 0;
        const canCapture = isToday && planned.length > 0;
        return (
          <section
            key={meal.meal_type}
            aria-label={meal.label}
            className={`rounded-3xl border bg-white p-4 shadow-sm ${highlighted ? 'border-nutri-primary ring-2 ring-nutri-primary/30' : 'border-slate-200'}`}
          >
            <div className="flex items-center gap-2">
              <span aria-hidden="true" className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-slate-50"><MealIcon mealType={meal.meal_type} /></span>
              <div className="min-w-0 flex-1">
                <h2 className="text-base font-bold text-slate-900">{meal.label}</h2>
                <p className="text-xs text-slate-500">{planned.length} món{captured.length > 0 && kcal > 0 ? ` · ${fmt(kcal)} kcal` : ''}</p>
              </div>
              {captured.length > 0 ? (
                <span className="inline-flex items-center gap-1 rounded-full bg-nutri-selected px-2.5 py-1 text-xs font-semibold text-nutri-primary">
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> Đã chụp
                </span>
              ) : (
                <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold text-slate-600">Chưa chụp</span>
              )}
            </div>

            {/* Ảnh chung của bữa (lấy từ món đầu tiên đã chụp) */}
            {cover && (
              <button type="button" onClick={() => setViewing(cover)} aria-label={`Xem ảnh ${meal.label.toLowerCase()}`} className={`mt-3 block w-full overflow-hidden rounded-2xl ${focusRing}`}>
                <DishPhoto entryId={cover.id} className="aspect-[2/1] w-full" alt={`Ảnh ${meal.label.toLowerCase()}`} />
              </button>
            )}

            <ul className="mt-3 divide-y divide-slate-100">
              {meal.items.map((item) => {
                const entry = item.entry;
                return (
                  <li key={`${item.food_id}-${item.in_plan}`}>
                    <button
                      type="button"
                      disabled={!entry}
                      onClick={() => entry && setViewing(entry)}
                      className={`flex min-h-12 w-full items-center gap-3 rounded-lg py-2 text-left ${focusRing}`}
                    >
                      <span aria-hidden="true" className={`h-2 w-2 shrink-0 rounded-full ${entry ? 'bg-nutri-primary' : 'bg-slate-300'}`} />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-medium text-slate-900">{item.food_name}</span>
                        {entry?.note && <span className="block truncate text-xs italic text-slate-500">“{entry.note}”</span>}
                        {!item.in_plan && <span className="block text-xs text-slate-500">Món đã đổi khỏi thực đơn</span>}
                      </span>
                      <span className="shrink-0 text-right text-xs tabular-nums">
                        {entry?.grams ? (
                          <><span className="block font-semibold text-slate-900">{fmt(entry.grams)} g</span><span className="block text-nutri-primary">{fmt(entry.calories ?? 0)} kcal</span></>
                        ) : entry ? (
                          <span className="font-semibold text-amber-700">Nhập gam</span>
                        ) : (
                          <span className="text-slate-500">{fmt(item.grams ?? 0)} g</span>
                        )}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>

            {canCapture && (
              captured.length === 0 ? (
                <button type="button" onClick={() => void choosePhoto(meal)}
                  className={`mt-3 inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-full bg-nutri-primary text-sm font-bold text-white hover:bg-nutri-dark ${focusRing}`}>
                  <Camera className="h-5 w-5" aria-hidden="true" /> Chụp {meal.label.toLowerCase()}
                </button>
              ) : (
                <button type="button" onClick={() => void choosePhoto(meal)}
                  className={`mt-3 inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-full border border-slate-200 text-sm font-semibold text-slate-700 hover:bg-slate-50 ${focusRing}`}>
                  <RotateCcw className="h-4 w-4" aria-hidden="true" /> Chụp lại {meal.label.toLowerCase()}
                </button>
              )
            )}
          </section>
        );
      })}

      <section aria-label="Lịch nhật ký tháng" className="bg-white p-5 rounded-3xl border border-slate-200 shadow-sm">
        <div className="mb-3 flex items-center justify-between">
          <button type="button" onClick={() => setMonthKey(shiftMonthKey(monthKey, -1))} aria-label="Tháng trước" className={`grid h-12 w-12 place-items-center rounded-xl hover:bg-slate-100 ${focusRing}`}>
            <ChevronLeft className="h-5 w-5" aria-hidden="true" />
          </button>
          <h2 className="text-sm font-bold text-slate-900">{formatMonthDisplay(monthKey)}</h2>
          <button type="button" onClick={() => setMonthKey(shiftMonthKey(monthKey, 1))} disabled={monthKey >= todayStr.slice(0, 7)} aria-label="Tháng sau" className={`grid h-12 w-12 place-items-center rounded-xl hover:bg-slate-100 disabled:opacity-30 ${focusRing}`}>
            <ChevronRight className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
        <div className="grid grid-cols-7 gap-1 text-center text-xs font-semibold text-slate-400">
          {WEEKDAYS.map((w) => <span key={w}>{w}</span>)}
        </div>
        <div className="mt-1 grid grid-cols-7 gap-1">
          {grid.flat().map((d, i) => {
            if (!d) return <span key={`e${i}`} />;
            const info = monthDays.get(d);
            const future = d > todayStr;
            const full = !!info && info.total > 0 && info.done >= info.total;
            const tone = full ? 'bg-nutri-primary text-white' : info && info.done > 0 ? 'bg-emerald-100 text-emerald-900' : info && info.total > 0 ? 'bg-slate-50 text-slate-700 ring-1 ring-inset ring-slate-200' : future ? 'text-slate-300' : 'text-slate-500 hover:bg-slate-100';
            return (
              <button
                key={d}
                type="button"
                disabled={future}
                onClick={() => pickDate(d)}
                aria-pressed={d === date}
                aria-label={`${formatVNDate(d)}: ${info ? `${info.done}/${info.total} món` : 'không có thực đơn'}`}
                className={`flex aspect-square flex-col items-center justify-center rounded-xl text-xs font-semibold ${tone} ${d === date ? 'outline outline-2 outline-offset-1 outline-slate-900' : ''} ${focusRing}`}
              >
                {Number(d.slice(8))}
                {info && info.total > 0 && !full && <span className="text-xs leading-none opacity-80">{info.done}/{info.total}</span>}
              </button>
            );
          })}
        </div>
        <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-500">
          <span className="inline-flex items-center gap-1"><span className="h-3 w-3 rounded bg-nutri-primary" /> Chụp đủ món</span>
          <span className="inline-flex items-center gap-1"><span className="h-3 w-3 rounded bg-emerald-100" /> Chụp một phần</span>
          <span className="inline-flex items-center gap-1"><span className="h-3 w-3 rounded bg-slate-50 ring-1 ring-slate-200" /> Có thực đơn, chưa chụp</span>
        </div>
      </section>

      <Link to="/log-meal" className={`inline-flex items-center justify-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-emerald-700 ${focusRing} rounded-lg`}>
        <Edit3 className="h-3.5 w-3.5" aria-hidden="true" /> Ghi món & calo thủ công
      </Link>

      {pending && (
        <MealPhotoSheet
          mealLabel={pending.meal.label}
          photo={pending.photo}
          dishes={dishesOf(pending.meal)}
          saving={saving}
          error={saveError}
          onSave={(items) => void savePending(items)}
          onCancel={() => setPending(null)}
        />
      )}
      {viewing && (
        <EntrySheet
          entry={viewing}
          canEditToday={viewing.entry_date === todayStr}
          onClose={() => setViewing(null)}
          onNoteSaved={(e) => {
            setViewing(e);
            setReload((n) => n + 1);
          }}
          onRetake={() => {
            const meal = day?.meals.find((m) => m.meal_type === viewing.meal_type);
            setViewing(null);
            if (meal) void choosePhoto(meal);
          }}
          onUntick={() => void untick(viewing)}
        />
      )}
    </div>
  );
};

export default MealDiaryPage;
