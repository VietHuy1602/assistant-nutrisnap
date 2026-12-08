/**
 * src/frontend/src/components/cooking/CookingMode.tsx
 * Chế độ nấu từng bước: mỗi lần chỉ hiện một bước, có đồng hồ chạy theo thời gian thực cho bước đó
 * (và hẹn giờ nếu bước ghi số phút). Vướng ở đâu thì hỏi AI ngay về đúng bước đang làm.
 * Chỉ khi bấm "Hoàn thành bước" mới sang bước tiếp theo.
 */

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { Check, ChevronLeft, ChevronDown, Minus, Pause, Play, Plus, RotateCcw, Send, Sparkles, Timer, X } from 'lucide-react';
import { mealPlanApi, type CookTurn, type Recipe } from '../../api/mealPlanApi';
import { focusRing } from '../ui/kit';

const QUICK_QUESTIONS = ['Làm sao biết đã xong bước này?', 'Không có nguyên liệu này thì thay bằng gì?'];

const clock = (sec: number) => {
  const s = Math.max(0, Math.round(sec));
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
};

function errorText(err: unknown) {
  const detail = (err as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  return typeof detail === 'string' ? detail : 'Chưa hỏi được AI, bạn thử lại nhé.';
}

/** Đồng hồ thời gian thực: giây đã trôi qua kể từ `since` (cập nhật mỗi giây). */
function useNow(): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, []);
  return now;
}

/** Hẹn giờ đếm ngược cho một bước. */
const StepTimer: React.FC<{ minutes: number; now: number }> = ({ minutes, now }) => {
  const [total, setTotal] = useState(minutes * 60);
  const [endAt, setEndAt] = useState<number | null>(null);
  const [left, setLeft] = useState(minutes * 60);
  const [rang, setRang] = useState(false);
  const remaining = endAt ? Math.max(0, (endAt - now) / 1000) : left;

  useEffect(() => {
    if (endAt && remaining <= 0 && !rang) {
      setRang(true);
      setEndAt(null);
      setLeft(0);
      try { navigator.vibrate?.([400, 200, 400]); } catch { /* máy không hỗ trợ rung */ }
    }
  }, [endAt, remaining, rang]);

  const start = () => { setRang(false); setEndAt(Date.now() + (left > 0 ? left : total) * 1000); if (left <= 0) setLeft(total); };
  const pause = () => { setLeft(remaining); setEndAt(null); };
  const reset = () => { setEndAt(null); setLeft(total); setRang(false); };
  const adjust = (d: number) => {
    const next = Math.min(180 * 60, Math.max(60, total + d * 60));
    setTotal(next);
    if (!endAt) setLeft(next);
  };

  return (
    <div className={`rounded-2xl border p-3 ${rang ? 'border-amber-300 bg-amber-50' : 'border-slate-200 bg-white'}`}>
      <div className="flex items-center justify-between gap-2">
        <p className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-700">
          <Timer className="h-4 w-4 text-nutri-primary" aria-hidden="true" /> Hẹn giờ
        </p>
        {!endAt && (
          <div className="flex items-center gap-1">
            <button type="button" onClick={() => adjust(-1)} aria-label="Bớt 1 phút" className={`grid h-12 w-12 place-items-center rounded-full text-slate-600 hover:bg-slate-100 ${focusRing}`}><Minus className="h-4 w-4" aria-hidden="true" /></button>
            <span className="w-14 text-center text-sm font-semibold tabular-nums text-slate-700">{Math.round(total / 60)} phút</span>
            <button type="button" onClick={() => adjust(1)} aria-label="Thêm 1 phút" className={`grid h-12 w-12 place-items-center rounded-full text-slate-600 hover:bg-slate-100 ${focusRing}`}><Plus className="h-4 w-4" aria-hidden="true" /></button>
          </div>
        )}
      </div>
      <div className="mt-1 flex items-center justify-between gap-3">
        <p className={`text-4xl font-bold tabular-nums ${rang ? 'text-amber-700' : 'text-slate-900'}`} aria-live="off">{clock(remaining)}</p>
        <div className="flex items-center gap-2">
          {(endAt || left !== total) && (
            <button type="button" onClick={reset} aria-label="Đặt lại hẹn giờ" className={`grid h-12 w-12 place-items-center rounded-full border border-slate-200 text-slate-600 ${focusRing}`}><RotateCcw className="h-5 w-5" aria-hidden="true" /></button>
          )}
          <button type="button" onClick={endAt ? pause : start} aria-label={endAt ? 'Tạm dừng hẹn giờ' : 'Bắt đầu hẹn giờ'}
            className={`grid h-12 w-12 place-items-center rounded-full bg-nutri-primary text-white ${focusRing}`}>
            {endAt ? <Pause className="h-5 w-5" aria-hidden="true" /> : <Play className="h-5 w-5" aria-hidden="true" />}
          </button>
        </div>
      </div>
      {rang && <p role="alert" className="mt-1 text-sm font-bold text-amber-800">Hết giờ! Kiểm tra món rồi bấm “Hoàn thành bước”.</p>}
    </div>
  );
};

export const CookingMode: React.FC<{ recipe: Recipe; onClose: () => void }> = ({ recipe, onClose }) => {
  const total = recipe.steps.length;
  const [step, setStep] = useState(0);
  const [done, setDone] = useState(false);
  const [stepStart, setStepStart] = useState(() => Date.now());
  const [cookStart] = useState(() => Date.now());
  const [finishedAt, setFinishedAt] = useState<number | null>(null);
  const [chats, setChats] = useState<Record<number, CookTurn[]>>({});
  const [question, setQuestion] = useState('');
  const [asking, setAsking] = useState(false);
  const [askError, setAskError] = useState<string | null>(null);
  const [showIngredients, setShowIngredients] = useState(false);
  const now = useNow();
  const chatEnd = useRef<HTMLDivElement>(null);
  const titleRef = useRef<HTMLHeadingElement>(null);

  // Giữ màn hình sáng khi đang nấu (nếu WebView hỗ trợ) và khóa cuộn trang phía sau
  useEffect(() => {
    let lock: { release: () => Promise<void> } | null = null;
    const nav = navigator as Navigator & { wakeLock?: { request: (t: 'screen') => Promise<{ release: () => Promise<void> }> } };
    nav.wakeLock?.request('screen').then((l) => { lock = l; }).catch(() => undefined);
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => {
      lock?.release().catch(() => undefined);
      document.body.style.overflow = prev;
      window.removeEventListener('keydown', onKey);
    };
  }, [onClose]);

  useEffect(() => { titleRef.current?.focus(); }, [step, done]);
  useEffect(() => { chatEnd.current?.scrollIntoView?.({ block: 'nearest' }); }, [chats, asking]);

  const goTo = useCallback((i: number) => {
    setStep(i);
    setStepStart(Date.now());
    setQuestion('');
    setAskError(null);
  }, []);

  const complete = () => {
    if (step + 1 < total) goTo(step + 1);
    else { setDone(true); setFinishedAt(Date.now()); }
  };

  const ask = async (text: string) => {
    const q = text.trim().slice(0, 300);
    if (!q || asking) return;
    setAsking(true);
    setAskError(null);
    setQuestion('');
    const history = chats[step] ?? [];
    try {
      const a = await mealPlanApi.askCookingStep(recipe.food_id, step, q, history);
      setChats((c) => ({ ...c, [step]: [...(c[step] ?? []), { q, a }] }));
    } catch (err) {
      setAskError(errorText(err));
      setQuestion(q);
    } finally {
      setAsking(false);
    }
  };

  const title = recipe.step_titles?.[step];
  // Bước dạng "Sơ chế: ..." thì không lặp lại tên bước trong nội dung
  const raw = recipe.steps[step];
  const body = title && raw.toLowerCase().startsWith(`${title.toLowerCase()}:`) ? raw.slice(title.length + 1).trim() : raw;
  const minutes = recipe.step_minutes?.[step] ?? null;
  const turns = chats[step] ?? [];

  // Gắn thẳng vào body để nằm trên thanh trên và thanh tab của app
  return createPortal(
    <div role="dialog" aria-modal="true" aria-label={`Nấu ${recipe.food_name}`} className="fixed inset-0 z-[70] flex flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white px-4 pb-3 pt-[calc(0.75rem+env(safe-area-inset-top,0px))]">
        <div className="flex items-center gap-2">
          <button type="button" onClick={onClose} aria-label="Thoát chế độ nấu" className={`-ml-2 grid h-12 w-12 place-items-center rounded-full text-slate-600 hover:bg-slate-100 ${focusRing}`}>
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
          <div className="min-w-0 flex-1">
            <p className="truncate text-base font-bold text-slate-900">{recipe.food_name}</p>
            <p className="text-xs text-slate-500 tabular-nums">
              {done ? 'Đã nấu xong' : `Bước ${step + 1}/${total}`} · Tổng {clock(((finishedAt ?? now) - cookStart) / 1000)}
            </p>
          </div>
        </div>
        <div className="mt-2 flex gap-1" aria-hidden="true">
          {recipe.steps.map((_, i) => (
            <span key={i} className={`h-1.5 flex-1 rounded-full ${done || i < step ? 'bg-nutri-primary' : i === step ? 'bg-nutri-primary/50' : 'bg-slate-200'}`} />
          ))}
        </div>
      </header>

      {done ? (
        <main className="flex flex-1 flex-col items-center justify-center gap-3 px-6 text-center">
          <span className="grid h-16 w-16 place-items-center rounded-full bg-nutri-selected text-nutri-primary"><Check className="h-8 w-8" strokeWidth={3} aria-hidden="true" /></span>
          <h2 ref={titleRef} tabIndex={-1} className="text-xl font-bold text-slate-900 outline-none">Xong món {recipe.food_name}!</h2>
          <p className="text-sm text-slate-600">Bạn đã hoàn thành {total} bước trong {clock(((finishedAt ?? now) - cookStart) / 1000)}. Ăn xong nhớ chụp ảnh bữa ăn để tick vào checklist.</p>
          <button type="button" onClick={onClose} className={`mt-2 inline-flex min-h-12 items-center rounded-full bg-nutri-primary px-6 text-sm font-bold text-white ${focusRing}`}>Đóng</button>
        </main>
      ) : (
        <>
          <main className="flex-1 space-y-3 overflow-y-auto px-4 py-4">
            <section className="rounded-3xl border border-slate-200 bg-white p-4">
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-bold uppercase tracking-wide text-nutri-primary">Bước {step + 1}</p>
                <p className="text-xs tabular-nums text-slate-500">Đang làm {clock((now - stepStart) / 1000)}</p>
              </div>
              {title && <h2 ref={titleRef} tabIndex={-1} className="mt-1 text-lg font-bold text-slate-900 outline-none">{title}</h2>}
              <p ref={title ? undefined : titleRef} tabIndex={title ? undefined : -1} className="mt-1 text-lg leading-relaxed text-slate-800 outline-none">{body}</p>
            </section>

            {minutes !== null && <StepTimer key={step} minutes={minutes} now={now} />}

            <section className="rounded-2xl border border-slate-200 bg-white">
              <button type="button" onClick={() => setShowIngredients((v) => !v)} aria-expanded={showIngredients}
                className={`flex min-h-12 w-full items-center justify-between rounded-2xl px-3 text-sm font-semibold text-slate-700 ${focusRing}`}>
                Nguyên liệu ({recipe.ingredients.length})
                <ChevronDown className={`h-4 w-4 transition-transform motion-reduce:transition-none ${showIngredients ? 'rotate-180' : ''}`} aria-hidden="true" />
              </button>
              {showIngredients && (
                <ul className="space-y-0.5 px-3 pb-3 text-sm">
                  {recipe.ingredients.map((ing, i) => (
                    <li key={i} className="flex justify-between gap-2 text-slate-700"><span>{ing.name}</span><span className="text-slate-500">{ing.amount}</span></li>
                  ))}
                </ul>
              )}
            </section>

            <section aria-label="Hỏi AI về bước này" className="rounded-2xl border border-slate-200 bg-white p-3">
              <p className="inline-flex items-center gap-1.5 text-sm font-bold text-slate-800">
                <Sparkles className="h-4 w-4 text-nutri-primary" aria-hidden="true" /> Vướng ở bước này? Hỏi AI
              </p>
              {turns.length === 0 && !asking && (
                <div className="mt-2 flex flex-wrap gap-2">
                  {QUICK_QUESTIONS.map((q) => (
                    <button key={q} type="button" onClick={() => void ask(q)}
                      className={`min-h-12 rounded-full border border-slate-200 px-3 text-left text-sm text-slate-700 hover:bg-slate-50 ${focusRing}`}>{q}</button>
                  ))}
                </div>
              )}
              <div className="mt-2 space-y-2" aria-live="polite">
                {turns.map((t, i) => (
                  <div key={i} className="space-y-1.5">
                    <p className="ml-8 rounded-2xl rounded-br-md bg-nutri-selected px-3 py-2 text-sm text-slate-800">{t.q}</p>
                    <p className="mr-8 whitespace-pre-line rounded-2xl rounded-bl-md bg-slate-100 px-3 py-2 text-sm text-slate-800">{t.a}</p>
                  </div>
                ))}
                {asking && <p className="mr-8 rounded-2xl bg-slate-100 px-3 py-2 text-sm text-slate-500">AI đang trả lời…</p>}
                {askError && <p role="alert" className="text-sm font-semibold text-rose-700">{askError}</p>}
                <div ref={chatEnd} />
              </div>
              <form className="mt-2 flex items-center gap-2" onSubmit={(e) => { e.preventDefault(); void ask(question); }}>
                <label htmlFor="cook-question" className="sr-only">Câu hỏi về bước {step + 1}</label>
                <input id="cook-question" value={question} onChange={(e) => setQuestion(e.target.value.slice(0, 300))} disabled={asking}
                  placeholder="Ví dụ: lửa to hay nhỏ?" enterKeyHint="send"
                  className={`h-12 min-w-0 flex-1 rounded-full border border-slate-200 px-4 text-base ${focusRing}`} />
                <button type="submit" disabled={asking || !question.trim()} aria-label="Gửi câu hỏi"
                  className={`grid h-12 w-12 shrink-0 place-items-center rounded-full bg-nutri-primary text-white disabled:opacity-50 ${focusRing}`}>
                  <Send className="h-5 w-5" aria-hidden="true" />
                </button>
              </form>
            </section>
          </main>

          <footer className="grid grid-cols-[auto_1fr] gap-2 border-t border-slate-200 bg-white px-4 pt-3 pb-[calc(0.75rem+env(safe-area-inset-bottom,0px))]">
            <button type="button" onClick={() => goTo(step - 1)} disabled={step === 0} aria-label="Bước trước"
              className={`inline-flex min-h-12 items-center gap-1 rounded-full border border-slate-200 px-4 text-sm font-semibold text-slate-700 disabled:opacity-40 ${focusRing}`}>
              <ChevronLeft className="h-4 w-4" aria-hidden="true" /> Trước
            </button>
            <button type="button" onClick={complete}
              className={`inline-flex min-h-12 items-center justify-center gap-2 rounded-full bg-nutri-primary text-sm font-bold text-white hover:bg-nutri-dark ${focusRing}`}>
              <Check className="h-4 w-4" aria-hidden="true" />
              {step + 1 < total ? 'Hoàn thành bước' : 'Hoàn thành món'}
            </button>
          </footer>
        </>
      )}
    </div>,
    document.body,
  );
};
