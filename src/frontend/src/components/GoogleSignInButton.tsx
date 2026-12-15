/**
 * src/frontend/src/components/GoogleSignInButton.tsx
 * Nút "Tiếp tục với Google" ở trang Đăng nhập / Đăng ký. Chỉ hiện khi app có VITE_GOOGLE_WEB_CLIENT_ID và máy chủ
 * đã bật đăng nhập Google (GOOGLE_CLIENT_IDS). Logo "G" theo hướng dẫn thương hiệu của Google cho nút đăng nhập.
 */

import React, { useEffect, useState } from 'react';
import { authApi } from '../api/authApi';
import { useAuth } from '../context/AuthContext';
import { normalizeAxiosError } from '../utils/apiError';
import { GoogleSignInCancelled, getGoogleIdToken, isGoogleSignInConfigured } from '../utils/googleSignIn';

const GoogleLogo: React.FC = () => (
  <svg aria-hidden="true" viewBox="0 0 48 48" className="h-5 w-5 shrink-0">
    <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
    <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
    <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
    <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
  </svg>
);

export const GoogleSignInButton: React.FC<{ onSuccess: (hasGoal: boolean) => void; label?: string }> = ({
  onSuccess,
  label = 'Tiếp tục với Google',
}) => {
  const { loginWithGoogle } = useAuth();
  const [enabled, setEnabled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isGoogleSignInConfigured()) return;
    let alive = true;
    // Promise.resolve().then: lỗi đồng bộ (vd. API giả trong test) cũng chỉ ẩn nút, không làm hỏng trang
    Promise.resolve().then(() => authApi.googleEnabled()).then((on) => alive && setEnabled(on)).catch(() => undefined);
    return () => {
      alive = false;
    };
  }, []);

  if (!enabled) return null;

  const signIn = async () => {
    setBusy(true);
    setError(null);
    try {
      const idToken = await getGoogleIdToken();
      onSuccess(await loginWithGoogle(idToken));
    } catch (err) {
      if (err instanceof GoogleSignInCancelled) return;
      setError(normalizeAxiosError(err).message || 'Không đăng nhập được bằng Google. Vui lòng thử lại.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <div className="my-4 flex items-center gap-3 text-xs text-slate-500" aria-hidden="true">
        <span className="h-px flex-1 bg-slate-200" /> hoặc <span className="h-px flex-1 bg-slate-200" />
      </div>
      <button
        type="button"
        onClick={() => void signIn()}
        disabled={busy}
        className="flex min-h-12 w-full items-center justify-center gap-3 rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800 shadow-sm transition-colors hover:bg-slate-50 disabled:opacity-60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus"
      >
        <GoogleLogo />
        {busy ? 'Đang kết nối Google…' : label}
      </button>
      {error && <p role="alert" className="mt-2 text-center text-xs font-medium text-rose-700">{error}</p>}
    </div>
  );
};
