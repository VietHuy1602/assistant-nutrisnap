/**
 * src/frontend/src/components/habit/HabitInsightsPanel.tsx
 * "Phong độ & thói quen" – mục nhỏ ngay dưới Chuỗi ngày duy trì ở trang Thói quen, gộp:
 * - Trạng thái phong độ / Quay lại đường đua (không phạt lỗi, giữ nguyên hạn mức calo) từ /reports/habit-status.
 * - Nhận diện thói quen & xu hướng 14 ngày (bỏ bữa sáng, thiếu đạm, ăn khuya) từ /analytics/patterns.
 * Chỉ hiển thị trường backend trả về, không tự tính số liệu.
 */

import React, { useEffect, useState } from 'react';
import { CalendarClock, Lightbulb, ShieldCheck, Sparkles, TrendingUp } from 'lucide-react';
import type { BackOnTrack } from '../../api/habitContract';
import type { NormalizedPatternInsights } from '../../api/progressContract';
import { progressApi } from '../../api/progressApi';

export const HabitInsightsPanel: React.FC<{ backOnTrack: BackOnTrack }> = ({ backOnTrack }) => {
  const [insights, setInsights] = useState<NormalizedPatternInsights | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    progressApi.getPatternInsights(14, controller.signal).then(setInsights).catch(() => {
      if (!controller.signal.aborted) setFailed(true);
    });
    return () => controller.abort();
  }, []);

  const back = backOnTrack.active;
  const patterns = insights?.isSufficientData ? insights.patterns : [];

  return (
    <section aria-label="Phong độ và thói quen" className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex flex-wrap items-center gap-2">
        <span aria-hidden="true" className={`grid h-8 w-8 place-items-center rounded-lg ${back ? 'bg-amber-50 text-amber-700' : 'bg-emerald-50 text-emerald-700'}`}>
          {back ? <TrendingUp className="h-4 w-4" /> : <Sparkles className="h-4 w-4" />}
        </span>
        <h2 className="whitespace-nowrap text-base font-bold text-slate-900">Phong độ & thói quen</h2>
        <span className={`ml-auto whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold ${back ? 'bg-amber-50 text-amber-800' : 'bg-emerald-50 text-emerald-800'}`}>
          {back ? 'Quay lại đường đua' : 'Giữ phong độ'}
        </span>
      </div>

      <p role="status" className="mt-2 text-sm leading-6 text-slate-700">{backOnTrack.encouragementMessage}</p>
      {backOnTrack.suggestedMicroAction && (
        <p className="mt-2 flex items-start gap-2 rounded-xl bg-slate-50 px-3 py-2 text-sm text-slate-700">
          <Lightbulb aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <span><strong>Gợi ý nhỏ:</strong> {backOnTrack.suggestedMicroAction}</span>
        </p>
      )}

      <h3 className="mt-4 text-sm font-semibold text-slate-900">Thói quen 14 ngày qua</h3>
      {insights === null && !failed ? (
        <div className="mt-2 h-12 animate-pulse rounded-xl bg-slate-100" aria-hidden="true" />
      ) : patterns.length > 0 ? (
        <ul className="mt-2 space-y-2">
          {patterns.map((p) => (
            <li key={p.pattern_code} className="rounded-xl border border-slate-200 px-3 py-2">
              <p className="text-sm font-semibold text-slate-900">{p.title}</p>
              {p.recommendation && <p className="text-xs leading-5 text-slate-600">{p.recommendation}</p>}
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 flex items-start gap-2 text-sm text-slate-600">
          <CalendarClock aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" />
          <span>
            {failed
              ? 'Chưa tải được nhận diện thói quen.'
              : insights?.isSufficientData
                ? 'Chưa thấy thói quen nào cần lưu ý. Tiếp tục như vậy nhé!'
                : insights?.message || `Cần ít nhất ${insights?.minimumRequiredDays ?? 5} ngày ghi bữa ăn để nhận diện thói quen (hiện có ${insights?.loggedDaysCount ?? 0} ngày).`}
          </span>
        </p>
      )}

      <p className="mt-3 flex items-center gap-1.5 border-t border-slate-100 pt-2 text-xs text-slate-500">
        <ShieldCheck aria-hidden="true" className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
        {/* Ưu tiên hạn mức calo ngày (giống Tổng quan); habit-status trả TDEE ở nextDayTargetCalories */}
        Giữ nguyên mục tiêu {(insights?.lockedDailyTargetCalories || backOnTrack.nextDayTargetCalories || 0).toLocaleString('vi-VN')} kcal, không cắt giảm.
      </p>
    </section>
  );
};
