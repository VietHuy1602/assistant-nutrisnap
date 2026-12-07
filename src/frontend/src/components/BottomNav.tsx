/**
 * src/frontend/src/components/BottomNav.tsx
 * Thanh điều hướng di động: 4 phân hệ + nút Chụp ảnh ở giữa (vùng ngón cái).
 * Thứ tự theo tần suất dùng: Tổng quan · Thực đơn (tính năng chính) · Chụp ảnh · Thói quen · Đổi quà (Mục tiêu ở menu tài khoản),
 * nên hai việc làm hằng ngày (xem thực đơn, chụp món) đều chỉ cách 1 lần chạm và nằm sát ngón cái.
 * Một màu nhấn duy nhất (nutri-primary): mục đang xem có nền nhạt quanh biểu tượng; không gradient.
 * Hiển thị trên di động (lg:hidden), NavLink tự gắn aria-current="page".
 */

import React from 'react';
import { NavLink } from 'react-router-dom';
import { Camera, Flame, Gift, LayoutGrid, UtensilsCrossed, type LucideIcon } from 'lucide-react';
import { focusRing } from './ui/kit';

interface Item {
  to: string;
  label: string;
  ariaLabel?: string;
  icon: LucideIcon;
  end?: boolean;
  isAction?: boolean;
}

const NAV_ITEMS: Item[] = [
  { to: '/', label: 'Tổng quan', ariaLabel: 'Tổng quan (di động)', icon: LayoutGrid, end: true },
  { to: '/meal-plan', label: 'Thực đơn', icon: UtensilsCrossed },
  { to: '/capture', label: 'Chụp ảnh', icon: Camera, isAction: true },
  { to: '/habits', label: 'Thói quen', icon: Flame },
  { to: '/gifts', label: 'Đổi quà', icon: Gift },
];

export const BottomNav: React.FC = () => (
  <nav
    aria-label="Điều hướng di động"
    className="fixed inset-x-3 bottom-3 z-30 rounded-[28px] border border-slate-200 bg-white px-1.5 pt-1.5 shadow-lg shadow-slate-900/10 lg:hidden pb-[calc(0.375rem+env(safe-area-inset-bottom,0px))]"
  >
    <div className="grid grid-cols-5 items-end">
      {NAV_ITEMS.map(({ to, label, ariaLabel, icon: Icon, end, isAction }) =>
        isAction ? (
          <NavLink
            key={to}
            to={to}
            aria-label={label}
            className={({ isActive }) => `group flex min-h-12 min-w-12 flex-col items-center justify-end gap-1 rounded-2xl pb-1 ${focusRing} ${isActive ? 'nav-active' : ''}`}
          >
            {({ isActive }) => (
              <>
                {/* Nút chính nổi lên giữa thanh: nền màu thương hiệu, không viền màu, không gradient */}
                <span className="-mt-7 grid h-14 w-14 place-items-center rounded-full bg-nutri-primary text-white shadow-md shadow-slate-900/20 transition-transform group-active:scale-95 motion-reduce:transition-none">
                  <Camera aria-hidden="true" className="h-7 w-7" strokeWidth={isActive ? 2.5 : 2.1} />
                </span>
                <span className={`text-xs font-semibold ${isActive ? 'text-nutri-primary' : 'text-slate-600'}`}>{label}</span>
              </>
            )}
          </NavLink>
        ) : (
          <NavLink
            key={to}
            to={to}
            end={end}
            aria-label={ariaLabel || label}
            className={({ isActive }) =>
              `flex min-h-12 min-w-12 flex-col items-center justify-center gap-1 rounded-2xl pb-1 pt-0.5 ${focusRing} ${isActive ? 'nav-active' : ''}`
            }
          >
            {({ isActive }) => (
              <>
                <span
                  aria-hidden="true"
                  className={`grid h-8 w-14 place-items-center rounded-full transition-colors motion-reduce:transition-none ${
                    isActive ? 'bg-nutri-selected text-nutri-primary' : 'text-slate-500'
                  }`}
                >
                  <Icon className="h-6 w-6" strokeWidth={isActive ? 2.4 : 2} />
                </span>
                <span className={`text-xs ${isActive ? 'font-bold text-nutri-primary' : 'font-medium text-slate-600'}`}>{label}</span>
              </>
            )}
          </NavLink>
        ),
      )}
    </div>
  </nav>
);
