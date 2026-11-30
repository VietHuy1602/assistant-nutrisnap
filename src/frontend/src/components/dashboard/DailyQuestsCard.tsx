/**
 * src/frontend/src/components/dashboard/DailyQuestsCard.tsx
 * Tổng quan: vườn của tôi + 3 nhiệm vụ hôm nay + số Lá. Mở app là tự nhận Lá cho việc đã làm xong.
 */

import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';
import { rememberEquipped, rewardsApi, type RewardsSummary } from '../../api/rewardsApi';
import { onMealLogged } from '../../utils/mealEvents';
import { Card, Notice, btn } from '../ui/kit';
import { GardenPlant } from '../rewards/GardenPlant';
import { LeafCount, QuestList } from '../rewards/RewardParts';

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
  return (
    <Card label="Nhiệm vụ hôm nay">
      <div className="flex items-start gap-3">
        <GardenPlant stage={g.stage} pot={g.pot} deco={g.deco} size={84} label={`Cây của bạn: ${g.stage_name}`} />
        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-2">
            <h2 className="text-base font-bold text-slate-900">Nhiệm vụ hôm nay</h2>
            <LeafCount value={data.balance} className="text-sm" />
          </div>
          <p className="mt-0.5 text-sm text-slate-600">
            {g.stage_name} · đã tưới {g.watered_days} ngày
            {g.next_stage_at ? `, còn ${g.next_stage_at - g.watered_days} ngày nữa thành ${g.next_stage_name?.toLowerCase()}` : ''}.
          </p>
          <p className="mt-0.5 text-xs text-slate-500">Cấp {data.level.index + 1} · {data.level.name}</p>
        </div>
      </div>
      {earned.length > 0 && (
        <div className="mt-3">
          <Notice kind="ok">Bạn vừa nhận {earned.reduce((s, e) => s + e.amount, 0)} Lá: {earned.length <= 2 ? earned.map((e) => e.note).join(', ') : `${earned.slice(0, 2).map((e) => e.note).join(', ')} và ${earned.length - 2} phần thưởng khác`}.</Notice>
        </div>
      )}
      {info.map((e) => (
        <div key={e.note} className="mt-2"><Notice kind="info">{e.note}</Notice></div>
      ))}
      <div className="mt-3">
        <QuestList quests={data.quests} bonus={data.bonus} />
      </div>
      <Link to="/rewards" className={`${btn.ghost} mt-2 -ml-3`}>
        Phần thưởng & cửa hàng <ChevronRight aria-hidden="true" className="h-4 w-4" />
      </Link>
    </Card>
  );
};
