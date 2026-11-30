/**
 * src/frontend/src/pages/FriendsPage.tsx
 * Bạn bè: gom mọi tính năng liên quan tới bạn đồng hành vào một chỗ (mở từ menu tài khoản):
 * mã mời & kết nối, tiến độ hôm nay của nhau, nhắn tin, cổ vũ / tặng Lá, thử thách nhóm và bảng xếp hạng.
 */

import React, { useEffect, useState } from 'react';
import { Trophy, Users } from 'lucide-react';
import { BuddyPanel } from '../components/buddy/BuddyPanel';
import { GroupChallengesPanel } from '../components/buddy/GroupChallengesPanel';
import { Card, CardHeader, Notice, focusRing } from '../components/ui/kit';
import { rewardsApi } from '../api/rewardsApi';
import { normalizeAxiosError } from '../utils/apiError';

/** Bật/tắt bảng xếp hạng trong thử thách nhóm (chỉ hiện số Lá kiếm được trong tuần). */
const LeaderboardSetting: React.FC = () => {
  const [on, setOn] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    rewardsApi.summary().then((s) => setOn(s.leaderboard_opt_in)).catch(() => setOn(null));
  }, []);

  if (on === null) return null;
  const toggle = async () => {
    setBusy(true);
    setError(null);
    try {
      setOn((await rewardsApi.setLeaderboard(!on)).leaderboard_opt_in);
    } catch (err) {
      setError(normalizeAxiosError(err).message || 'Không lưu được, vui lòng thử lại.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card label="Bảng xếp hạng nhóm">
      <div className="flex items-center gap-3">
        <span aria-hidden="true" className="grid h-10 w-10 shrink-0 place-items-center rounded-2xl bg-nutri-selected text-nutri-primary">
          <Trophy className="h-5 w-5" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-base font-bold text-slate-900">Bảng xếp hạng trong thử thách nhóm</p>
          <p className="text-sm text-slate-500">Chỉ hiện số Lá kiếm được trong tuần, không hiện cân nặng hay calo.</p>
        </div>
        <button
          type="button"
          role="switch"
          aria-checked={on}
          aria-label="Tham gia bảng xếp hạng nhóm"
          disabled={busy}
          onClick={() => void toggle()}
          className={`relative h-8 w-14 shrink-0 rounded-full transition-colors ${on ? 'bg-nutri-primary' : 'bg-slate-300'} ${focusRing}`}
        >
          <span className={`absolute top-1 h-6 w-6 rounded-full bg-white shadow transition-all ${on ? 'left-7' : 'left-1'}`} />
        </button>
      </div>
      {error && <div className="mt-3"><Notice kind="error">{error}</Notice></div>}
    </Card>
  );
};

export const FriendsPage: React.FC = () => (
  <div className="mx-auto flex w-full max-w-lg flex-col gap-4 pb-6">
    <Card label="Bạn bè">
      <CardHeader
        level="h1"
        icon={Users}
        title="Bạn bè"
        description="Kết nối, nhắn tin, cổ vũ và cùng làm thử thách với bạn đồng hành."
      />
    </Card>
    <BuddyPanel />
    <GroupChallengesPanel />
    <LeaderboardSetting />
  </div>
);

export default FriendsPage;
