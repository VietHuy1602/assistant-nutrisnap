/**
 * src/frontend/src/pages/ShoppingListPage.tsx
 * Đi chợ: nguyên liệu cần mua cho các món CHƯA tick trong thực đơn của ngày (hôm nay / ngày mai).
 * Trạng thái "đã mua" chỉ lưu trên máy (localStorage), không gửi lên máy chủ.
 */

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, ChefHat, PartyPopper, ShoppingBasket, Sparkles, UtensilsCrossed } from 'lucide-react';
import { mealPlanApi, type ShoppingList } from '../api/mealPlanApi';
import { Card, CardHeader, EmptyState, Notice, btn, focusRing } from '../components/ui/kit';
import { MealIcon } from '../components/common/MealIcon';
import { toLocalISODate } from '../utils/date';

const storageKey = (date: string) => `nutrisnap-shopping-${date}`;

function readBought(date: string): Set<string> {
  try {
    const raw = window.localStorage.getItem(storageKey(date));
    return new Set(raw ? (JSON.parse(raw) as string[]) : []);
  } catch {
    return new Set();
  }
}

function saveBought(date: string, keys: Set<string>) {
  try {
    window.localStorage.setItem(storageKey(date), JSON.stringify([...keys]));
  } catch {
    // Bộ nhớ bị chặn: vẫn dùng được trong phiên hiện tại
  }
}

export const ShoppingListPage: React.FC = () => {
  const today = toLocalISODate(new Date());
  const tomorrow = toLocalISODate(new Date(Date.now() + 86_400_000));
  const [date, setDate] = useState(today);
  const [data, setData] = useState<ShoppingList | null>(null);
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const [generating, setGenerating] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [bought, setBought] = useState<Set<string>>(() => readBought(today));

  const load = useCallback(async (generate = false) => {
    if (generate) setGenerating(true);
    else setStatus('loading');
    setNotice(null);
    try {
      const res = await mealPlanApi.shoppingList(date, generate);
      setData(res);
      setStatus('ready');
      if (generate && res.missing_recipes > 0) setNotice('Chưa lấy được nguyên liệu cho một vài món. Bạn có thể thử lại sau.');
    } catch {
      if (generate) setNotice('Chưa lấy được nguyên liệu lúc này, vui lòng thử lại.');
      else setStatus('error');
    } finally {
      setGenerating(false);
    }
  }, [date]);

  useEffect(() => {
    setBought(readBought(date));
    void load();
  }, [date, load]);

  const toggle = (key: string) => {
    setBought((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      saveBought(date, next);
      return next;
    });
  };

  const ingredients = data?.ingredients ?? [];
  const remaining = useMemo(() => ingredients.filter((i) => !bought.has(i.key)), [ingredients, bought]);
  const done = ingredients.filter((i) => bought.has(i.key));
  const withoutRecipe = (data?.dishes ?? []).filter((d) => !d.has_recipe);

  return (
    <div className="mx-auto flex w-full max-w-lg flex-col gap-4 pb-6">
      <Card label="Danh sách đi chợ">
        <CardHeader
          level="h1"
          icon={ShoppingBasket}
          title="Danh sách đi chợ"
          description="Nguyên liệu cho các món trong thực đơn mà bạn chưa ăn."
        />
        <div role="radiogroup" aria-label="Chọn ngày" className="mt-4 grid grid-cols-2 gap-1 rounded-full bg-slate-100 p-1">
          {[
            { value: today, label: 'Hôm nay' },
            { value: tomorrow, label: 'Ngày mai' },
          ].map((o) => (
            <button
              key={o.value}
              type="button"
              role="radio"
              aria-checked={date === o.value}
              onClick={() => setDate(o.value)}
              className={`min-h-12 rounded-full text-sm font-semibold transition-colors ${focusRing} ${
                date === o.value ? 'bg-white text-nutri-primary shadow-sm' : 'text-slate-600'
              }`}
            >
              {o.label}
            </button>
          ))}
        </div>
        {data && data.has_plan && ingredients.length > 0 && (
          <p className="mt-3 text-sm text-slate-600">
            Đã mua {done.length}/{ingredients.length} nguyên liệu cho {data.dishes.length} món.
          </p>
        )}
      </Card>

      {status === 'loading' && !data && <p className="py-8 text-center text-sm text-slate-500">Đang soạn danh sách…</p>}
      {status === 'error' && (
        <Notice kind="error">
          Không tải được danh sách.{' '}
          <button type="button" onClick={() => void load()} className={`font-semibold underline ${focusRing}`}>Thử lại</button>
        </Notice>
      )}
      {notice && <Notice kind="info">{notice}</Notice>}

      {data && !data.has_plan && (
        <EmptyState
          icon={UtensilsCrossed}
          title={date === today ? 'Hôm nay chưa có thực đơn' : 'Ngày mai chưa có thực đơn'}
          description="Đồng ý một thực đơn để có danh sách nguyên liệu cần mua."
          action={<Link to="/meal-plan" className={btn.primary}>Mở Thực đơn</Link>}
        />
      )}

      {data && data.has_plan && data.dishes.length === 0 && (
        <EmptyState icon={PartyPopper} title="Bạn đã ăn hết các món trong thực đơn" description="Không còn nguyên liệu nào cần mua cho ngày này." />
      )}

      {data && data.has_plan && remaining.length > 0 && (
        <Card label="Cần mua">
          <h2 className="text-base font-bold text-slate-900">Cần mua ({remaining.length})</h2>
          <ul className="mt-2 divide-y divide-slate-100">
            {remaining.map((i) => (
              <li key={i.key}>
                <label className="flex min-h-12 cursor-pointer items-start gap-3 py-2.5">
                  <input type="checkbox" checked={false} onChange={() => toggle(i.key)} className="mt-0.5 h-5 w-5 shrink-0 accent-emerald-700" />
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-semibold text-slate-900">{i.name}</span>
                    <span className="block text-xs text-slate-500">{i.amounts.join(' · ')}</span>
                  </span>
                </label>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {data && data.has_plan && done.length > 0 && (
        <Card label="Đã mua">
          <h2 className="text-base font-bold text-slate-900">Đã mua ({done.length})</h2>
          <ul className="mt-2 divide-y divide-slate-100">
            {done.map((i) => (
              <li key={i.key}>
                <label className="flex min-h-12 cursor-pointer items-center gap-3 py-2">
                  <input type="checkbox" checked onChange={() => toggle(i.key)} className="h-5 w-5 shrink-0 accent-emerald-700" />
                  <span className="text-sm text-slate-500 line-through">{i.name}</span>
                  <Check aria-hidden="true" className="ml-auto h-4 w-4 text-nutri-primary" />
                </label>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {data && data.has_plan && withoutRecipe.length > 0 && (
        <Card label="Món chưa có nguyên liệu">
          <CardHeader
            icon={ChefHat}
            title={`${withoutRecipe.length} món chưa có danh sách nguyên liệu`}
            description="NutriSnap có thể soạn nguyên liệu cho các món này bằng AI (mất vài giây)."
          />
          <ul className="mt-3 flex flex-col gap-1.5">
            {withoutRecipe.map((d) => (
              <li key={`${d.meal_type}-${d.food_id}`} className="flex items-center gap-2 text-sm text-slate-700">
                <MealIcon mealType={d.meal_type} className="h-4 w-4" />
                <span className="text-slate-500">{d.meal_label}:</span> {d.food_name}
              </li>
            ))}
          </ul>
          <button type="button" onClick={() => void load(true)} disabled={generating} className={`${btn.secondary} mt-4 w-full`}>
            <Sparkles aria-hidden="true" className="h-4 w-4" />
            {generating ? 'Đang soạn nguyên liệu…' : 'Soạn nguyên liệu cho các món này'}
          </button>
        </Card>
      )}
    </div>
  );
};

export default ShoppingListPage;
