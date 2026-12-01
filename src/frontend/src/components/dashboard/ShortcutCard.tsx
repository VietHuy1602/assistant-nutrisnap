/**
 * src/frontend/src/components/dashboard/ShortcutCard.tsx
 * Lối tắt ở Tổng quan: nội dung đã có trang riêng thì Tổng quan chỉ hiện tóm tắt một dòng
 * và bấm cả thẻ để mở trang đó (không lặp lại toàn bộ nội dung).
 */

import React from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, type LucideIcon } from 'lucide-react';

interface ShortcutCardProps {
  to: string;
  icon: LucideIcon;
  title: string;
  summary: React.ReactNode;
  /** Tên trang đích, đọc cho trình đọc màn hình: "Mở <tên trang>" */
  pageName: string;
  /** Thanh tiến độ 0–100 (tùy chọn) */
  progress?: number;
  /** Nội dung nhỏ bên phải (ví dụ số Lá) */
  aside?: React.ReactNode;
}

export const ShortcutCard: React.FC<ShortcutCardProps> = ({ to, icon: Icon, title, summary, pageName, progress, aside }) => (
  <Link
    to={to}
    className="group flex min-h-16 items-center gap-3 rounded-3xl border border-slate-200 bg-white p-4 shadow-sm transition-colors hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-nutri-focus focus-visible:ring-offset-2"
  >
    <span aria-hidden="true" className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-nutri-selected text-nutri-primary">
      <Icon className="h-5 w-5" strokeWidth={2.2} />
    </span>
    <span className="min-w-0 flex-1">
      <span className="block text-sm font-bold text-slate-900">{title}</span>
      <span className="block text-sm leading-5 text-slate-500">{summary}</span>
      <span className="sr-only">Mở {pageName}</span>
      {progress !== undefined && (
        <span aria-hidden="true" className="mt-1.5 block h-1.5 overflow-hidden rounded-full bg-slate-100">
          <span className="block h-full rounded-full bg-nutri-primary" style={{ width: `${Math.max(0, Math.min(100, progress))}%` }} />
        </span>
      )}
    </span>
    {aside && <span className="shrink-0">{aside}</span>}
    <ChevronRight aria-hidden="true" className="h-5 w-5 shrink-0 text-slate-400 transition-transform group-hover:translate-x-0.5" />
  </Link>
);
