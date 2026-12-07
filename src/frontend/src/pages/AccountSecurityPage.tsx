/**
 * src/frontend/src/pages/AccountSecurityPage.tsx
 * Bảo mật tài khoản: email đăng nhập, cách đăng nhập (mật khẩu / Google đã liên kết) và lịch sử 20 lần đăng nhập
 * gần nhất (thành công / thất bại, thiết bị, IP) để người dùng tự phát hiện đăng nhập lạ.
 */

import React, { useEffect, useState } from 'react';
import { CheckCircle2, KeyRound, ShieldAlert, ShieldCheck, XCircle } from 'lucide-react';
import { authApi, type AccountSecurity } from '../api/authApi';
import { Card, CardHeader, Notice } from '../components/ui/kit';

const REASON: Record<string, string> = {
  sai_thong_tin: 'Sai mật khẩu',
  tai_khoan_bi_khoa: 'Tài khoản bị khóa',
  token_khong_hop_le: 'Phiên Google không hợp lệ',
  tao_tai_khoan: 'Tạo tài khoản',
};
const when = (iso: string) =>
  new Date(iso).toLocaleString('vi-VN', { hour: '2-digit', minute: '2-digit', day: '2-digit', month: '2-digit', year: 'numeric' });

export const AccountSecurityPage: React.FC = () => {
  const [data, setData] = useState<AccountSecurity | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    authApi.security(controller.signal).then(setData).catch(() => {
      if (!controller.signal.aborted) setError('Không tải được thông tin bảo mật. Vui lòng thử lại.');
    });
    return () => controller.abort();
  }, []);

  if (!data) {
    return <div className="mx-auto max-w-lg py-10 text-center text-sm text-slate-500">{error ? <Notice kind="error">{error}</Notice> : 'Đang tải…'}</div>;
  }
  const google = data.identities.find((i) => i.provider === 'google');
  const failed = data.events.filter((e) => !e.success).length;

  return (
    <div className="mx-auto flex w-full max-w-lg flex-col gap-4 pb-6">
      <Card label="Bảo mật tài khoản">
        <CardHeader level="h1" icon={ShieldCheck} title="Bảo mật tài khoản" description={data.email} />
        <ul className="mt-4 space-y-2">
          <li className="flex items-center gap-3 rounded-2xl border border-slate-200 p-3">
            <KeyRound aria-hidden="true" className="h-5 w-5 shrink-0 text-nutri-primary" />
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-semibold text-slate-900">Mật khẩu</span>
              <span className="block text-xs text-slate-500">
                {data.has_password ? 'Đăng nhập bằng email/tên đăng nhập và mật khẩu.' : 'Tài khoản tạo bằng Google, chưa có mật khẩu.'}
              </span>
            </span>
          </li>
          <li className="flex items-center gap-3 rounded-2xl border border-slate-200 p-3">
            <span aria-hidden="true" className="grid h-5 w-5 shrink-0 place-items-center text-sm font-black text-[#4285F4]">G</span>
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-semibold text-slate-900">Google</span>
              <span className="block text-xs text-slate-500">
                {google ? `Đã liên kết ${google.email ?? ''}${google.last_login_at ? ` · lần cuối ${when(google.last_login_at)}` : ''}` : 'Chưa liên kết. Đăng nhập bằng Google với cùng email để liên kết.'}
              </span>
            </span>
            {google && <CheckCircle2 aria-label="Đã liên kết" className="h-5 w-5 shrink-0 text-nutri-primary" />}
          </li>
        </ul>
      </Card>

      <Card label="Lịch sử đăng nhập">
        <CardHeader
          icon={failed ? ShieldAlert : ShieldCheck}
          title="Lịch sử đăng nhập"
          description={failed ? `${failed} lần thất bại gần đây – nếu không phải bạn, hãy đổi mật khẩu.` : '20 lần đăng nhập gần nhất.'}
        />
        {data.events.length === 0 ? (
          <p className="mt-3 text-sm text-slate-500">Chưa có dữ liệu đăng nhập.</p>
        ) : (
          <ol className="mt-3 divide-y divide-slate-100">
            {data.events.map((e, i) => (
              <li key={i} className="flex items-start gap-3 py-2.5">
                {e.success
                  ? <CheckCircle2 aria-label="Thành công" className="mt-0.5 h-4 w-4 shrink-0 text-nutri-primary" />
                  : <XCircle aria-label="Thất bại" className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />}
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold text-slate-900">
                    {e.method === 'google' ? 'Google' : 'Mật khẩu'}
                    {e.reason && <span className="font-normal text-slate-500"> · {REASON[e.reason] ?? e.reason}</span>}
                  </span>
                  <span className="block text-xs text-slate-500">{[e.device, e.ip].filter(Boolean).join(' · ') || 'Không rõ thiết bị'}</span>
                </span>
                <span className="shrink-0 text-xs tabular-nums text-slate-500">{when(e.created_at)}</span>
              </li>
            ))}
          </ol>
        )}
      </Card>
    </div>
  );
};

export default AccountSecurityPage;
