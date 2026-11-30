/**
 * src/frontend/src/components/dashboard/MemoryCard.tsx
 * "Ngày này tháng trước" ở Tổng quan: lối tắt tới Hành trình (nơi xem ảnh), chỉ hiện khi có ảnh của 1 tuần / 1 tháng / 1 năm trước.
 */

import React, { useEffect, useState } from 'react';
import { History } from 'lucide-react';
import { ShortcutCard } from './ShortcutCard';
import { journeyApi, type MemoryGroup } from '../../api/journeyApi';

export const MemoryCard: React.FC = () => {
  const [memory, setMemory] = useState<MemoryGroup | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    journeyApi
      .get(controller.signal)
      // Ưu tiên kỷ niệm xa nhất (1 năm > 1 tháng > 1 tuần)
      .then((j) => setMemory(j.memories[j.memories.length - 1] ?? null))
      .catch(() => undefined);
    return () => controller.abort();
  }, []);

  if (!memory) return null;
  const ddmmyyyy = memory.date.split('-').reverse().join('/');
  return (
    <ShortcutCard
      to="/journey"
      icon={History}
      title={`Ngày này ${memory.label}`}
      summary={`${memory.photos.length} món bạn đã chụp ngày ${ddmmyyyy}`}
      pageName="Hành trình của tôi để xem ảnh"
    />
  );
};
