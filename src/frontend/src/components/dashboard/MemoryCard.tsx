/**
 * src/frontend/src/components/dashboard/MemoryCard.tsx
 * "Ngày này tháng trước" ở Tổng quan: chỉ hiện khi có ảnh của 1 tuần / 1 tháng / 1 năm trước.
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight, History } from 'lucide-react';
import { journeyApi, type MemoryGroup } from '../../api/journeyApi';
import { Card, CardHeader, btn } from '../ui/kit';
import { MemoryPhotos } from '../journey/JourneyParts';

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
  return (
    <Card label={`Ngày này ${memory.label}`}>
      <CardHeader
        icon={History}
        title={`Ngày này ${memory.label}`}
        description="Nhìn lại những món bạn đã ăn."
        action={
          <Link to="/journey" className={btn.ghost} aria-label="Xem hành trình">
            Hành trình <ChevronRight aria-hidden="true" className="h-4 w-4" />
          </Link>
        }
      />
      <div className="mt-3">
        <MemoryPhotos group={memory} max={3} />
      </div>
    </Card>
  );
};
