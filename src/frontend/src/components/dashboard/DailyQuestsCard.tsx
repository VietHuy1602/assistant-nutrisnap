/**
 * src/frontend/src/components/dashboard/DailyQuestsCard.tsx
 * Tổng quan: vườn của tôi + 3 nhiệm vụ hôm nay + số Lá. Mở app là tự nhận Lá cho việc đã làm xong.
 */

import React, { useEffect, useState } from 'react';
import { Sprout } from 'lucide-react';
import { rememberEquipped, rewardsApi, type RewardsSummary } from '../../api/rewardsApi';
import { onMealLogged } from '../../utils/mealEvents';
import { Notice } from '../ui/kit';
import { ShortcutCard } from './ShortcutCard';
import { LeafCount } from '../rewards/RewardParts';

export const DailyQuestsCard: React.FC = () => {
  const [data, setData] = useState<RewardsSummary | null>(null);

  useEffect(() => {
    let alive = true;
    const load = () =>
      rewardsApi
        .claim()
        .then((d) => {
          if (!alive) return;
          setData(d);
          rememberEquipped(d.equipped);
        })
        .catch(() => undefined);
    void load();
    const off = onMealLogged(() => void load());
    return () => {
      alive = false;
      off();
    };
  }, []);

  if (!data) return null;
  const g = data.garden;
  const earned = data.earned_now.filter((e) => e.amount > 0);
  const info = data.earned_now.filter((e) => e.amount === 0);
  const doneCount = data.quests.filter((q) => q.done).length;
  return (
    <div className="flex flex-col gap-2">
      {earned.length > 0 && (
        <Notice kind="ok">Bạn vừa nhận {earned.reduce((s, e) => s + e.amount, 0)} Lá: {earned.length <= 2 ? earned.map((e) => e.note).join(', ') : `${earned.slice(0, 2).map((e) => e.note).join(', ')} và ${earned.length - 2} phần thưởng khác`}.</Notice>
      )}
      {info.map((e) => (
        <Notice key={e.note} kind="info">{e.note}</Notice>
      ))}
      <ShortcutCard
        to="/rewards"
        icon={Sprout}
        title="Nhiệm vụ hôm nay"
        summary={doneCount === data.quests.length ? `Đã xong cả ${doneCount} nhiệm vụ · ${g.stage_name}` : `Đã xong ${doneCount}/${data.quests.length} nhiệm vụ · ${g.stage_name}`}
        pageName="Phần thưởng"
        progress={(doneCount / Math.max(1, data.quests.length)) * 100}
        aside={<LeafCount value={data.balance} className="text-sm" />}
      />
    </div>
  );
};
