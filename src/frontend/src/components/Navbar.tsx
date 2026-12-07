import React from 'react';
import { NavLink, Link, useLocation, useNavigate } from 'react-router-dom';
import { ArrowLeft, Sparkles, Target, LayoutDashboard, LogOut, Camera, FileText, Flame, Users, UtensilsCrossed } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { draftStore } from '../storage/draftStore';
import { MobileAccountMenu } from './MobileAccountMenu';
import { headerPill } from './ui/kit';

// Tên màn hình hiện trên thanh trên cùng (di động). Trang con có nút quay lại về trang cha.
const SCREEN_TITLES: Record<string, string> = {
  '/capture': 'Chụp ảnh',
  '/meal-plan': 'Thực đơn',
  '/habits': 'Thói quen',
  '/goal-setup': 'Mục tiêu',
  '/weekly-recap': 'Nhìn lại tuần',
  '/log-meal': 'Ghi món thủ công',
  '/monthly-report': 'Báo cáo tháng',
  '/admin': 'Quản trị',
  '/shopping': 'Đi chợ',
  '/journey': 'Hành trình',
  '/health': 'Sức khỏe',
  '/rewards': 'Phần thưởng',
  '/gifts': 'Đổi quà',
  '/friends': 'Bạn bè',
  '/roadmap': 'Lộ trình',
  '/security': 'Bảo mật',
  '/friends/chat': 'Trò chuyện',
};
const PARENT_PATH: Record<string, string> = {
  '/weekly-recap': '/capture',
  '/log-meal': '/capture',
  '/monthly-report': '/',
  '/shopping': '/meal-plan',
  '/journey': '/habits',
  '/health': '/',
  '/rewards': '/',
  '/gifts': '/rewards',
  '/friends': '/',
  '/roadmap': '/',
  '/security': '/',
  '/friends/chat': '/friends',
};

interface NavbarProps {
  currentTab?: string;
  onSelectTab?: (tab: string) => void;
  onOpenChat: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({ onOpenChat }) => {
  const { user, logout, hasGoal } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const screenTitle = SCREEN_TITLES[pathname];
  const parentPath = PARENT_PATH[pathname];
  const goBack = () => {
    const idx = (window.history.state as { idx?: number } | null)?.idx ?? 0;
    if (idx > 0) navigate(-1);
    else navigate(parentPath ?? '/', { replace: true });
  };

  const handleLogout = async () => {
    try {
      await draftStore.clearAll();
    } catch {
      // ignore error during draft cleanup
    }
    await logout();
    navigate('/login', { replace: true });
  };

  const prefetchCapture = () => {
    import('../pages/MealDiaryPage');
  };

  const prefetchHabits = () => {
    import('../pages/HabitPage');
  };

  const prefetchReports = () => {
    import('../pages/MonthlyReportPage');
  };

  const initial = user?.username ? user.username.charAt(0).toUpperCase() : 'U';

  return (
    <header className="sticky top-0 z-30 bg-white border-b border-slate-200/80 shadow-xs">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 min-h-16 flex flex-nowrap items-center justify-between gap-3 py-3 lg:py-0">
        {/* Di động: tên màn hình (kèm nút quay lại ở trang con) thay cho logo */}
        {screenTitle && (
          <div className="flex min-w-0 flex-1 items-center gap-1 lg:hidden">
            {parentPath ? (
              <button
                type="button"
                onClick={goBack}
                aria-label="Quay lại"
                className="-ml-2 grid h-12 w-12 shrink-0 place-items-center rounded-full text-slate-700 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus"
              >
                <ArrowLeft className="h-6 w-6" aria-hidden="true" />
              </button>
            ) : (
              <Link to="/" aria-label="Về Tổng quan" className="grid h-12 w-12 shrink-0 place-items-center rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus">
                <img src="/branding/nutrisnap-logo-icon.webp" alt="" aria-hidden="true" width={40} height={40} className="h-10 w-10 -rotate-6 object-contain" />
              </Link>
            )}
            <span className="truncate text-xl font-bold text-slate-900">{screenTitle}</span>
          </div>
        )}

        {/* Brand Logo */}
        <Link to="/" className={`${screenTitle ? 'hidden lg:flex' : 'flex'} min-h-12 min-w-0 items-center gap-2 rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus focus-visible:ring-offset-2 lg:min-h-12`}>
          <img
            src="/branding/nutrisnap-logo-icon.webp"
            alt=""
            aria-hidden="true"
            width={52}
            height={52}
            className="h-11 w-11 shrink-0 -rotate-6 object-contain drop-shadow-md lg:h-[52px] lg:w-[52px]"
          />
          <div>
            <span className="whitespace-nowrap text-lg font-bold tracking-tight text-slate-900 sm:text-xl">
              Nutri<span className="text-nutri-primary">Snap</span>
            </span>
            <span className="hidden sm:inline-block ml-2 text-xs font-medium px-2 py-0.5 rounded-full bg-emerald-100 text-nutri-primary">
              AI Assistant
            </span>
          </div>
        </Link>

        <div className="flex shrink-0 items-center gap-2 lg:hidden">
          {/* Cùng kiểu với nút tài khoản: viên thuốc 48px, nền trắng, viền mảnh; màu thương hiệu chỉ ở biểu tượng */}
          <button type="button" onClick={onOpenChat} aria-label="Mở trợ lý ảo AI" aria-haspopup="dialog" aria-controls="assistant-title"
            className={`${headerPill} ${screenTitle ? 'w-12 justify-center' : 'pl-3 pr-4'}`}>
            <Sparkles aria-hidden="true" className="h-5 w-5 shrink-0 text-nutri-primary" />
            {/* Ở màn con, thanh trên hiện tên màn hình: chỉ giữ icon để tên không bị cắt (vẫn có aria-label) */}
            <span aria-hidden="true" className={screenTitle ? 'hidden' : ''}>AI Coach</span>
          </button>
          <MobileAccountMenu username={user?.username} isAdmin={Boolean(user?.is_admin)} onLogout={handleLogout} />
        </div>

        {/* Desktop destinations stay in the header; compact layouts use BottomNav. */}
        <nav aria-label="Điều hướng chính" className="hidden w-full flex-wrap items-center justify-between gap-1 lg:flex lg:w-auto sm:gap-2">
          <NavLink
            to="/"
            aria-label="Tổng quan"
            end
            className={({ isActive }) =>
              `flex min-h-12 min-w-11 items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus ${
                isActive
                  ? 'bg-emerald-50 text-nutri-primary font-semibold'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`
            }
          >
            <LayoutDashboard className="w-4 h-4" />
            <span className="hidden sm:inline">Tổng quan</span>
          </NavLink>

          {/* Thực đơn là tính năng chính: đứng ngay sau Tổng quan (giống thanh dưới trên di động) */}
          <NavLink
            to="/meal-plan"
            aria-label="Thực đơn"
            className={({ isActive }) =>
              `flex min-h-12 min-w-11 items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus ${
                isActive
                  ? 'bg-emerald-50 text-nutri-primary font-semibold'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`
            }
          >
            <UtensilsCrossed className="w-4 h-4" aria-hidden="true" />
            <span className="hidden sm:inline">Thực đơn</span>
          </NavLink>

          {hasGoal && (
            <NavLink
              to="/capture"
              aria-label="Chụp món ăn"
              onMouseEnter={prefetchCapture}
              onFocus={prefetchCapture}
              className={({ isActive }) =>
                `flex min-h-12 min-w-11 items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus ${
                  isActive
                    ? 'bg-emerald-50 text-nutri-primary font-semibold'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                }`
              }
            >
              <Camera className="w-4 h-4" />
              <span className="hidden sm:inline">Chụp món ăn</span>
            </NavLink>
          )}

          <NavLink
            to="/habits"
            aria-label="Thói quen"
            onMouseEnter={prefetchHabits}
            onFocus={prefetchHabits}
            className={({ isActive }) =>
              `flex min-h-12 min-w-11 items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus ${
                isActive
                  ? 'bg-emerald-50 text-nutri-primary font-semibold'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <Flame className="w-4 h-4" aria-hidden="true" />
                <span className="hidden sm:inline" aria-current={isActive ? 'page' : undefined}>Thói quen</span>
              </>
            )}
          </NavLink>

          <NavLink
            to="/goal-setup"
            aria-label="Mục tiêu"
            className={({ isActive }) =>
              `flex min-h-12 min-w-11 items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus ${
                isActive
                  ? 'bg-emerald-50 text-nutri-primary font-semibold'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`
            }
          >
            <Target className="w-4 h-4" />
            <span className="hidden sm:inline">Mục tiêu</span>
          </NavLink>

          <NavLink
            to="/friends"
            aria-label="Bạn bè"
            className={({ isActive }) =>
              `flex min-h-12 min-w-11 items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus ${
                isActive
                  ? 'bg-emerald-50 text-nutri-primary font-semibold'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <Users className="w-4 h-4" aria-hidden="true" />
                <span className="hidden sm:inline" aria-current={isActive ? 'page' : undefined}>Bạn bè</span>
              </>
            )}
          </NavLink>

          <NavLink
            to="/monthly-report"
            aria-label="Báo cáo tháng"
            onMouseEnter={prefetchReports}
            onFocus={prefetchReports}
            className={({ isActive }) =>
              `flex min-h-12 min-w-11 items-center justify-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus ${
                isActive
                  ? 'bg-emerald-50 text-nutri-primary font-semibold'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <FileText className="w-4 h-4" aria-hidden="true" />
                <span className="hidden sm:inline" aria-current={isActive ? 'page' : undefined}>Báo cáo tháng</span>
              </>
            )}
          </NavLink>

          {/* Quick Chat Assistant Trigger */}
          <button
            type="button"
            onClick={onOpenChat}
            aria-haspopup="dialog"
            aria-controls="assistant-title"
            className={`${headerPill} whitespace-nowrap px-4 sm:ml-2`}
          >
            <Sparkles className="w-4 h-4 text-nutri-primary" aria-hidden="true" />
            <span>Trợ lý AI</span>
          </button>

          {/* User profile & Logout (P1) */}
          <div className="flex items-center gap-2 ml-2 pl-2 border-l border-slate-200">
            <div
              title={user?.username || 'Tài khoản'}
              className="w-9 h-9 rounded-full bg-nutri-selected border border-slate-200 flex items-center justify-center text-sm font-bold text-nutri-dark"
            >
              {initial}
            </div>
            <span className="hidden lg:inline text-xs font-semibold text-slate-700 max-w-[100px] truncate">
              {user?.username}
            </span>
            <button
              type="button"
              onClick={handleLogout}
              title="Đăng xuất"
              aria-label="Đăng xuất"
              className="flex min-h-12 min-w-11 items-center justify-center rounded-lg text-nutri-muted hover:text-amber-700 hover:bg-amber-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </nav>
      </div>
    </header>
  );
};
