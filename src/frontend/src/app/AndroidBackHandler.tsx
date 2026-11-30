/**
 * src/app/AndroidBackHandler.tsx
 * Nút Back hệ thống trên Android (Capacitor):
 * 1. Có bảng/hộp thoại đang mở -> đóng nó.
 * 2. Đang ở một tab -> về Tổng quan; đang ở trang con -> quay lại trang trước.
 * 3. Đang ở trang gốc -> bấm thêm lần nữa trong 2 giây để thoát.
 */

import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Capacitor } from '@capacitor/core';
import { closeTopOverlay } from './backStack';

const ROOT_PATHS = new Set(['/', '/login', '/register', '/onboarding']);
// Các tab của thanh điều hướng dưới: Back quay về Tổng quan (đích bắt đầu), đúng quy ước Material
const TAB_PATHS = new Set(['/capture', '/meal-plan', '/habits', '/goal-setup']);
const EXIT_WINDOW_MS = 2000;

export function AndroidBackHandler() {
  const navigate = useNavigate();
  const location = useLocation();
  const pathRef = useRef(location.pathname);
  pathRef.current = location.pathname;
  const lastPress = useRef(0);
  const [hint, setHint] = useState(false);

  useEffect(() => {
    if (!Capacitor.isNativePlatform()) return;
    let remove: (() => void) | undefined;
    let cancelled = false;
    void import('@capacitor/app').then(({ App }) =>
      App.addListener('backButton', () => {
        if (closeTopOverlay()) return;
        const path = pathRef.current;
        if (TAB_PATHS.has(path)) {
          navigate('/', { replace: true });
          return;
        }
        if (!ROOT_PATHS.has(path)) {
          const idx = (window.history.state as { idx?: number } | null)?.idx ?? 0;
          if (idx > 0) navigate(-1);
          else navigate('/', { replace: true });
          return;
        }
        const now = Date.now();
        if (now - lastPress.current < EXIT_WINDOW_MS) {
          void App.exitApp();
          return;
        }
        lastPress.current = now;
        setHint(true);
        window.setTimeout(() => setHint(false), EXIT_WINDOW_MS);
      }).then((h) => {
        if (cancelled) void h.remove();
        else remove = () => void h.remove();
      }),
    );
    return () => {
      cancelled = true;
      remove?.();
    };
  }, [navigate]);

  if (!hint) return null;
  return (
    <div role="status" className="fixed inset-x-0 bottom-28 z-[60] flex justify-center px-4 pointer-events-none">
      <span className="rounded-full bg-slate-900/90 px-4 py-2 text-sm font-medium text-white shadow-lg">Bấm Back lần nữa để thoát</span>
    </div>
  );
}
