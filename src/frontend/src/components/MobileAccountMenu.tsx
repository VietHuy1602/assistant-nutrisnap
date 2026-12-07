import { useEffect, useId, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ChevronDown, FileText, LogOut, Moon, ShieldCheck, Sun, Activity, Flag, Gift, Users } from 'lucide-react';
import { BUDDY_UNREAD_EVENT, buddyApi } from '../api/buddyApi';
import { useTheme } from '../theme/theme';
import { useBackClose } from '../app/backStack';

interface Props {
  username?: string;
  isAdmin?: boolean;
  onLogout: () => Promise<void>;
}

export function MobileAccountMenu({ username, isAdmin = false, onLogout }: Props) {
  const [open, setOpen] = useState(false);
  useBackClose(open, () => setOpen(false));
  const containerRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const panelId = useId();
  const { pathname } = useLocation();

  useEffect(() => { setOpen(false); }, [pathname]);

  // Số tin nhắn + lời cổ vũ chưa đọc từ bạn bè (chấm đỏ trên ảnh đại diện và số trên mục "Bạn bè")
  const [unread, setUnread] = useState(0);
  useEffect(() => {
    if (isAdmin) return;
    let alive = true;
    const load = () => buddyApi.unread().then((u) => { if (alive) setUnread(u.cheers + u.messages); }).catch(() => undefined);
    void load();
    window.addEventListener(BUDDY_UNREAD_EVENT, load);
    return () => {
      alive = false;
      window.removeEventListener(BUDDY_UNREAD_EVENT, load);
    };
  }, [isAdmin, pathname]);
  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: PointerEvent) => {
      if (event.target instanceof Node && !containerRef.current?.contains(event.target)) setOpen(false);
    };
    document.addEventListener('pointerdown', onPointerDown);
    return () => document.removeEventListener('pointerdown', onPointerDown);
  }, [open]);

  const initial = username?.charAt(0).toUpperCase() || 'U';
  const [theme, setTheme] = useTheme();
  const isDark = theme === 'dark';
  const itemClass = 'flex min-h-12 min-w-12 items-center gap-3 rounded-2xl px-3 py-2.5 text-base font-medium text-nutri-ink hover:bg-nutri-selected focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus focus-visible:ring-offset-2';

  return (
    <div ref={containerRef} className="relative" onBlur={(event) => {
      if (event.relatedTarget instanceof Node && !event.currentTarget.contains(event.relatedTarget)) setOpen(false);
    }} onKeyDown={(event) => {
      if (event.key === 'Escape' && open) {
        event.preventDefault();
        setOpen(false);
        triggerRef.current?.focus();
      }
    }}>
      <button ref={triggerRef} type="button" aria-label={unread ? `Tài khoản, ${unread} thông báo chưa đọc từ bạn bè` : 'Tài khoản'} aria-expanded={open} aria-controls={panelId}
        onClick={() => setOpen(value => !value)}
        className="relative flex min-h-12 min-w-12 items-center justify-center gap-1.5 rounded-full bg-gradient-to-r from-slate-900 via-indigo-800 to-purple-700 py-1 pl-1 pr-2.5 text-white shadow-[0_0_14px_rgba(99,102,241,0.55)] ring-2 ring-cyan-300/70 hover:brightness-110 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus focus-visible:ring-offset-2">
        <span aria-hidden="true" className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-violet-500 to-sky-500 text-sm font-bold text-white ring-2 ring-white/30">{initial}</span>
        <ChevronDown aria-hidden="true" className={`h-4 w-4 text-white transition-transform ${open ? 'rotate-180' : ''}`} />
        {unread > 0 && <span aria-hidden="true" className="absolute -right-0.5 -top-0.5 h-3.5 w-3.5 rounded-full bg-rose-600 ring-2 ring-white" />}
      </button>
      {open && <nav id={panelId} aria-label="Tài khoản" className="absolute right-0 top-full z-40 mt-2 w-72 max-w-[calc(100vw-2rem)] space-y-1 rounded-3xl border border-slate-100 bg-white p-2.5 shadow-2xl shadow-indigo-900/15">
        <div className="flex items-center gap-3 rounded-2xl bg-gradient-to-r from-sky-100 via-violet-100 to-pink-100 px-3 py-3.5">
          {/* Viền cầu vồng quanh ảnh đại diện */}
          <span aria-hidden="true" className="shrink-0 rounded-full bg-gradient-to-br from-emerald-400 via-sky-400 to-fuchsia-500 p-[3px]">
            <span className="flex h-12 w-12 items-center justify-center rounded-full border-2 border-white bg-gradient-to-br from-violet-500 to-sky-500 text-lg font-bold text-white">{initial}</span>
          </span>
          <div className="min-w-0">
            <p className="break-words text-base font-bold text-nutri-ink">{username || 'Tài khoản'}</p>
            <p className="text-xs text-slate-600">Thành viên NutriSnap <span aria-hidden="true">✨</span></p>
          </div>
        </div>
        {/* Công tắc chế độ Sáng / Tối */}
        <button
          type="button"
          role="switch"
          aria-checked={isDark}
          onClick={() => setTheme(isDark ? 'light' : 'dark')}
          className={`${itemClass} w-full justify-between bg-slate-50 hover:bg-slate-100`}
        >
          <span className="flex items-center gap-3">
            <span aria-hidden="true" className={`grid h-8 w-8 shrink-0 place-items-center rounded-full text-white ${isDark ? 'bg-gradient-to-br from-indigo-500 to-slate-800' : 'bg-gradient-to-br from-amber-300 to-orange-400'}`}>
              {isDark ? <Moon className="h-5 w-5" /> : <Sun className="h-5 w-5" />}
            </span>
            Chế độ tối
          </span>
          <span aria-hidden="true" className={`relative h-7 w-12 shrink-0 rounded-full transition-colors ${isDark ? 'bg-nutri-primary' : 'bg-slate-300'}`}>
            <span className={`absolute top-0.5 h-6 w-6 rounded-full bg-white shadow transition-all ${isDark ? 'left-[22px]' : 'left-0.5'}`} />
          </span>
        </button>
        {!isAdmin && <>
        <Link to="/friends" className={itemClass} onClick={() => setOpen(false)}>
          <span aria-hidden="true" className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-nutri-selected text-nutri-primary"><Users className="h-5 w-5" /></span>
          <span className="flex-1">Bạn bè</span>
          {unread > 0 && <span className="grid h-6 min-w-6 place-items-center rounded-full bg-rose-600 px-1.5 text-xs font-bold text-white">{unread}<span className="sr-only"> chưa đọc</span></span>}
        </Link>
        <Link to="/monthly-report" className={itemClass} onClick={() => setOpen(false)}>
          <span aria-hidden="true" className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-nutri-selected text-nutri-primary"><FileText className="h-5 w-5" /></span>
          Báo cáo tháng
        </Link>
        <Link to="/gifts" className={itemClass} onClick={() => setOpen(false)}>
          <span aria-hidden="true" className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-nutri-selected text-nutri-primary"><Gift className="h-5 w-5" /></span>
          Đổi quà
        </Link>
        <Link to="/journey" className={itemClass} onClick={() => setOpen(false)}>
          <span aria-hidden="true" className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-nutri-selected text-nutri-primary"><Flag className="h-5 w-5" /></span>
          Hành trình của tôi
        </Link>
        <Link to="/health" className={itemClass} onClick={() => setOpen(false)}>
          <span aria-hidden="true" className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-nutri-selected text-nutri-primary"><Activity className="h-5 w-5" /></span>
          Kết nối sức khỏe
        </Link>
        <Link to="/security" className={itemClass} onClick={() => setOpen(false)}>
          <span aria-hidden="true" className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-nutri-selected text-nutri-primary"><ShieldCheck className="h-5 w-5" /></span>
          Bảo mật tài khoản
        </Link>
        </>}
        {isAdmin && (
          <Link to="/admin" className={itemClass} onClick={() => setOpen(false)}>
            <span aria-hidden="true" className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-nutri-selected text-nutri-primary"><ShieldCheck className="h-5 w-5" /></span>
            Quản trị
          </Link>
        )}
        <div className="mx-2 my-1 border-t border-slate-200" />
        <button type="button" onClick={() => { setOpen(false); void onLogout(); }} className={`${itemClass} w-full border border-rose-300 bg-gradient-to-r from-rose-50 to-orange-50 text-rose-600 hover:from-rose-100 hover:to-orange-100`}>
          <LogOut aria-hidden="true" className="h-5 w-5 shrink-0" />Đăng xuất
        </button>
      </nav>}
    </div>
  );
}
