/**
 * src/frontend/src/components/AdminLoginEvents.tsx
 * Trang Quản trị: nhật ký đăng nhập (mật khẩu / Google), số lần thất bại 24 giờ, số người dùng có liên kết Google.
 */

import React, { useEffect, useState } from 'react';
import { CheckCircle2, XCircle } from 'lucide-react';
import { adminApi, type AdminLoginEvents as Events } from '../api/adminApi';

const REASON: Record<string, string> = {
  sai_thong_tin: 'Sai thông tin', tai_khoan_bi_khoa: 'Tài khoản bị khóa', token_khong_hop_le: 'Token Google không hợp lệ', tao_tai_khoan: 'Tạo tài khoản',
};

export const AdminLoginEvents: React.FC = () => {
  const [filter, setFilter] = useState<'all' | 'failed'>('all');
  const [data, setData] = useState<Events | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let alive = true;
    setError(false);
    adminApi.loginEvents(filter === 'failed' ? false : undefined).then((d) => alive && setData(d)).catch(() => alive && setError(true));
    return () => {
      alive = false;
    };
  }, [filter]);

  return (
    <section aria-label="Nhật ký đăng nhập" className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-bold text-slate-900">Nhật ký đăng nhập</h2>
        <div role="group" aria-label="Lọc nhật ký" className="flex gap-1 rounded-full bg-slate-100 p-1 text-sm">
          {(['all', 'failed'] as const).map((f) => (
            <button key={f} type="button" aria-pressed={filter === f} onClick={() => setFilter(f)}
              className={`min-h-10 rounded-full px-3 font-semibold ${filter === f ? 'bg-white text-emerald-700 shadow-sm' : 'text-slate-600'}`}>
              {f === 'all' ? 'Tất cả' : 'Thất bại'}
            </button>
          ))}
        </div>
      </div>
      {data && (
        <p className="text-sm text-slate-600">
          {data.total.toLocaleString('vi-VN')} lượt đăng nhập · <strong className={data.failed_24h ? 'text-amber-700' : ''}>{data.failed_24h} thất bại trong 24 giờ</strong> · {data.google_users} người dùng liên kết Google
        </p>
      )}
      {error && <p role="alert" className="text-sm text-amber-700">Không tải được nhật ký đăng nhập.</p>}
      {data && data.items.length === 0 && <p className="text-sm text-slate-500">Chưa có lượt đăng nhập nào.</p>}
      {data && data.items.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-slate-500">
              <tr><th scope="col" className="py-2 pr-3">Thời gian</th><th scope="col" className="py-2 pr-3">Tài khoản</th><th scope="col" className="py-2 pr-3">Cách</th><th scope="col" className="py-2 pr-3">Kết quả</th><th scope="col" className="py-2">IP</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.items.map((e) => (
                <tr key={e.id}>
                  <td className="py-2 pr-3 whitespace-nowrap tabular-nums text-slate-600">{new Date(e.created_at).toLocaleString('vi-VN')}</td>
                  <td className="py-2 pr-3 text-slate-900">{e.email ?? <span className="text-slate-400">không rõ</span>}</td>
                  <td className="py-2 pr-3">{e.method === 'google' ? 'Google' : 'Mật khẩu'}</td>
                  <td className="py-2 pr-3">
                    <span className="inline-flex items-center gap-1">
                      {e.success ? <CheckCircle2 aria-hidden="true" className="h-4 w-4 text-emerald-600" /> : <XCircle aria-hidden="true" className="h-4 w-4 text-amber-600" />}
                      {e.success ? 'Thành công' : REASON[e.reason ?? ''] ?? 'Thất bại'}
                    </span>
                  </td>
                  <td className="py-2 tabular-nums text-slate-600">{e.ip ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
};
