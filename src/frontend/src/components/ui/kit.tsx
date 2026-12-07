/**
 * src/frontend/src/components/ui/kit.tsx
 * Bộ thành phần giao diện dùng chung để các màn hình mới đồng bộ với DESIGN.md:
 * thẻ trắng bo 3xl, nút xanh thương hiệu (nutri-primary), vùng chạm >= 48px, icon lucide, chữ thường tiếng Việt.
 * Chỉ dùng các lớp màu đã có bản tối trong index.css để chế độ tối tự khớp.
 */

import React from 'react';
import type { LucideIcon } from 'lucide-react';
import { useBackClose } from '../../app/backStack';

export const focusRing = 'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus focus-visible:ring-offset-2';

// Nút trên thanh trên cùng (AI Coach, tài khoản): cùng một kiểu viên thuốc 48px, nền trắng, viền mảnh,
// màu thương hiệu chỉ dùng ở biểu tượng – không gradient, không đổ bóng màu.
export const headerPill =
  `flex h-12 min-w-12 shrink-0 items-center gap-1.5 rounded-full border border-slate-200 bg-white text-sm font-semibold text-slate-800 transition-colors hover:bg-slate-50 active:bg-slate-100 ${focusRing}`;

export const btn = {
  primary: `inline-flex min-h-12 items-center justify-center gap-2 rounded-full bg-nutri-primary px-5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-nutri-dark disabled:opacity-50 ${focusRing}`,
  secondary: `inline-flex min-h-12 items-center justify-center gap-2 rounded-full border border-nutri-border bg-white px-5 text-sm font-semibold text-slate-800 transition-colors hover:bg-slate-50 disabled:opacity-50 ${focusRing}`,
  ghost: `inline-flex min-h-12 items-center justify-center gap-1.5 rounded-full px-3 text-sm font-semibold text-nutri-primary transition-colors hover:bg-nutri-selected disabled:opacity-50 ${focusRing}`,
};

/** Thẻ nội dung chuẩn: nền trắng, viền mảnh, bo 3xl. Không lồng thẻ trong thẻ. */
export const Card: React.FC<{ label?: string; className?: string; children: React.ReactNode; as?: 'section' | 'div' | 'article' }> = ({
  label,
  className = '',
  children,
  as: Tag = 'section',
}) => (
  <Tag aria-label={label} className={`rounded-3xl border border-slate-200 bg-white p-5 shadow-sm ${className}`}>
    {children}
  </Tag>
);

/** Tiêu đề thẻ: icon + tiêu đề + mô tả ngắn, tùy chọn một thao tác bên phải. */
export const CardHeader: React.FC<{
  icon?: LucideIcon;
  title: string;
  description?: React.ReactNode;
  action?: React.ReactNode;
  level?: 'h1' | 'h2' | 'h3';
}> = ({ icon: Icon, title, description, action, level = 'h2' }) => {
  const Heading = level;
  return (
    <div className="flex items-start gap-3">
      {Icon && (
        <span aria-hidden="true" className="grid h-10 w-10 shrink-0 place-items-center rounded-2xl bg-nutri-selected text-nutri-primary">
          <Icon className="h-5 w-5" strokeWidth={2.2} />
        </span>
      )}
      <div className="min-w-0 flex-1">
        <Heading className={`${level === 'h1' ? 'text-xl' : 'text-base'} font-bold leading-snug text-slate-900`}>{title}</Heading>
        {description && <p className="mt-0.5 text-sm text-slate-500">{description}</p>}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
};

/** Thông báo ngắn trong trang (thành công / lỗi), có vai trò ARIA phù hợp. */
export const Notice: React.FC<{ kind: 'ok' | 'error' | 'info'; children: React.ReactNode }> = ({ kind, children }) => (
  <p
    role={kind === 'error' ? 'alert' : 'status'}
    className={`rounded-2xl border px-3 py-2 text-sm font-medium ${
      kind === 'ok'
        ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
        : kind === 'error'
          ? 'border-amber-200 bg-amber-50 text-amber-900'
          : 'border-slate-200 bg-slate-50 text-slate-700'
    }`}
  >
    {children}
  </p>
);

/** Trạng thái trống: icon, câu chính, câu phụ và một thao tác. */
export const EmptyState: React.FC<{ icon: LucideIcon; title: string; description?: string; action?: React.ReactNode }> = ({
  icon: Icon,
  title,
  description,
  action,
}) => (
  <div className="rounded-2xl border border-dashed border-slate-200 p-5 text-center">
    <Icon aria-hidden="true" className="mx-auto h-8 w-8 text-nutri-primary" />
    <p className="mt-2 font-semibold text-slate-800">{title}</p>
    {description && <p className="mt-1 text-sm text-slate-500">{description}</p>}
    {action && <div className="mt-3 flex justify-center">{action}</div>}
  </div>
);

/** Bảng trượt từ dưới lên (hộp thoại) – nút Back Android đóng được. */
export const Sheet: React.FC<{ label: string; onClose: () => void; children: React.ReactNode }> = ({ label, onClose, children }) => {
  useBackClose(true, onClose);
  return (
    <div role="dialog" aria-modal="true" aria-label={label} className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/60 p-3 sm:items-center" onClick={onClose}>
      <div className="max-h-[90vh] w-full max-w-md overflow-y-auto rounded-3xl bg-white p-5 shadow-xl" onClick={(e) => e.stopPropagation()}>
        {children}
      </div>
    </div>
  );
};
