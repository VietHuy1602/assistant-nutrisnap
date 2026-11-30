/**
 * src/components/dashboard/CheersCard.tsx
 * Lời cổ vũ mới từ bạn đồng hành, hiện ở Tổng quan cho tới khi người dùng bấm "Cảm ơn".
 */

import React, { useEffect, useState } from 'react';
import { Heart } from 'lucide-react';
import { buddyApi, type Cheer } from '../../api/buddyApi';
import { Card, CardHeader, btn } from '../ui/kit';

export const CheersCard: React.FC = () => {
  const [unread, setUnread] = useState<Cheer[]>([]);

  useEffect(() => {
    const controller = new AbortController();
    buddyApi.list(controller.signal).then((d) => setUnread(d.cheers.filter((c) => !c.read))).catch(() => undefined);
    return () => controller.abort();
  }, []);

  if (!unread.length) return null;
  const names = [...new Set(unread.map((c) => c.from_name))];
  return (
    <Card label="Lời cổ vũ mới">
      <CardHeader icon={Heart} title={`${names.join(', ')} đã cổ vũ bạn`} />
      <ul className="mt-3 space-y-1">
        {unread.slice(0, 3).map((c) => (
          <li key={c.id} className="rounded-2xl bg-slate-50 px-3 py-2 text-sm text-slate-800">“{c.message}”</li>
        ))}
      </ul>
      <button
        type="button"
        onClick={() => {
          setUnread([]);
          void buddyApi.markCheersRead().catch(() => undefined);
        }}
        className={`${btn.secondary} mt-3`}
      >
        Cảm ơn
      </button>
    </Card>
  );
};
