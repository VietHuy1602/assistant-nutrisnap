/**
 * src/frontend/src/pages/HabitPage.tsx
 * Trang quản lý Thói quen (/habits) theo đặc tả Tuần 6 (Mục 9.1).
 * Tích hợp HabitCalendar, HabitStreakBadge (kèm mục "Phong độ & thói quen") và HabitMilestone.
 */

import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Camera, Calendar as CalendarIcon } from 'lucide-react';
import { useHabitMonth } from '../hooks/useHabitMonth';
import { HabitCalendar } from '../components/HabitCalendar';
import { HabitStreakBadge } from '../components/habit/HabitStreakBadge';
import { HabitInsightsPanel } from '../components/habit/HabitInsightsPanel';
import { CoachChallengesPanel } from '../components/habit/CoachChallengesPanel';
import { currentMonthKey, todayDateKey, parseMonthKey } from '../utils/month';
import type { CalendarMonth } from '../types/habit';

export const HabitPage: React.FC = () => {
  const todayStr = todayDateKey();
  const currentKey = currentMonthKey();

  const [month, setMonth] = useState<CalendarMonth>(() => {
    const parsed = parseMonthKey(currentKey);
    return parsed || { year: 2026, month: 10 };
  });

  const [selectedDate, setSelectedDate] = useState<string | undefined>(todayStr);

  const { habitStatus, days, loadState, errorMessage, refetch } = useHabitMonth(month, todayStr);

  const isCompletelyEmpty =
    loadState === 'ready' && habitStatus && habitStatus.streak.totalLoggedDays === 0;

  return (
    <div className="space-y-6 max-w-6xl mx-auto px-4 sm:px-6 py-4">
      {/* Page Header */}
      <div className="flex items-start gap-3">
        <span aria-hidden="true" className="grid h-10 w-10 shrink-0 place-items-center rounded-2xl bg-nutri-selected text-nutri-primary">
          <CalendarIcon className="h-5 w-5" />
        </span>
        <div>
          <h1 className="text-xl font-bold text-slate-900 sm:text-2xl">Thói quen & Chuỗi ngày</h1>
          <p className="mt-0.5 text-sm text-slate-500">Ghi nhật ký đều đặn mỗi ngày, theo nhịp của riêng bạn.</p>
        </div>

      </div>

      {/* Cards Summary Grid */}
      {habitStatus && (
        <div className="flex flex-col gap-3">
          <HabitStreakBadge streak={habitStatus.streak} />
          {/* Mục nhỏ ngay dưới Chuỗi ngày: trạng thái phong độ + nhận diện thói quen & xu hướng (gộp) */}
          <HabitInsightsPanel backOnTrack={habitStatus.backOnTrack} />
        </div>
      )}

      {/* Coach tuần này + Thử thách & huy hiệu (gộp, chuyển bằng tab) */}
      <CoachChallengesPanel logChallenge={habitStatus?.sevenDayChallenge} />

      {/* Empty State Banner (nếu chưa có bất kỳ bữa ăn nào) */}
      {isCompletelyEmpty && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-6 text-center space-y-3">
          <p className="text-base font-bold text-emerald-950">
            Bắt đầu ghi bữa ăn để thấy lịch của bạn!
          </p>
          <p className="text-xs text-emerald-800 max-w-md mx-auto">
            Mỗi lần bạn lưu một bữa ăn, ngày đó sẽ được tự động đánh dấu hoàn thành trên lịch mà
            không cần thao tác check-in phức tạp.
          </p>
          <div className="pt-1">
            <Link
              to="/capture"
              className="inline-flex min-h-12 items-center gap-2 px-5 py-2.5 rounded-xl bg-nutri-primary hover:bg-nutri-dark text-white text-xs font-bold"
            >
              <Camera className="w-4 h-4" />
              <span>Chụp bữa ăn ngay</span>
            </Link>
          </div>
        </div>
      )}

      {/* Habit Calendar Component */}
      <HabitCalendar
        month={month}
        today={todayStr}
        days={days}
        loadState={loadState}
        source="verified"
        selectedDate={selectedDate}
        errorMessage={errorMessage}
        onMonthChange={setMonth}
        onDateSelect={setSelectedDate}
        onRetry={refetch}
      />

      {/* Footer non-punitive notice */}
      <footer className="text-center py-4 border-t border-slate-100 text-xs text-slate-400">
        <p>
          Thói quen được ghi nhận khi bạn lưu bữa ăn. Không có ngày nào bị tính là thất bại.
        </p>
        <p className="mt-1 text-xs text-slate-400/80">
          {habitStatus?.disclaimer}
        </p>
      </footer>
    </div>
  );
};

export default HabitPage;
