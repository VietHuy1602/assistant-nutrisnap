/**
 * src/frontend/src/pages/RewardsPage.tsx
 * Phần thưởng: số Lá, cấp độ & quyền lợi, vườn của tôi, nhiệm vụ hôm nay, huy hiệu mở khóa gì,
 * cửa hàng đổi Lá (giữ chuỗi, chậu cây, trang trí, khung ảnh, giao diện), phân tích khẩu vị, bảng xếp hạng, lịch sử.
 */

import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Award, Check, Gift, Leaf, Lock, ShieldCheck, Sparkles, Trophy } from 'lucide-react';
import { rememberEquipped, rewardsApi, type RewardsSummary, type Shop, type ShopItem } from '../api/rewardsApi';
import { mealPlanApi, type NoteInsight } from '../api/mealPlanApi';
import { normalizeAxiosError } from '../utils/apiError';
import { Card, CardHeader, Notice, Sheet, btn, focusRing } from '../components/ui/kit';
import { GardenPlant } from '../components/rewards/GardenPlant';
import { LeafCount, LevelBar, QuestList } from '../components/rewards/RewardParts';

const CATEGORIES: Array<{ key: ShopItem['category']; title: string }> = [
  { key: 'freeze', title: 'Giữ chuỗi' },
  { key: 'pot', title: 'Chậu cây' },
  { key: 'deco', title: 'Trang trí vườn' },
  { key: 'frame', title: 'Khung ảnh chia sẻ' },
  { key: 'theme', title: 'Giao diện' },
  { key: 'feature', title: 'Tính năng mở khóa' },
];
const ddmm = (iso: string) => `${iso.slice(8, 10)}/${iso.slice(5, 7)}`;

export const RewardsPage: React.FC = () => {
  const [data, setData] = useState<RewardsSummary | null>(null);
  const [shop, setShop] = useState<Shop | null>(null);
  const [confirm, setConfirm] = useState<ShopItem | null>(null);
  const [notice, setNotice] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [taste, setTaste] = useState<NoteInsight[] | null>(null);

  const load = useCallback(async () => {
    const [s, sh] = await Promise.all([rewardsApi.claim(), rewardsApi.shop()]);
    setData(s);
    setShop(sh);
    rememberEquipped(s.equipped);
  }, []);

  useEffect(() => {
    load().catch(() => setNotice({ kind: 'error', text: 'Không tải được phần thưởng. Vui lòng thử lại.' }));
  }, [load]);

  useEffect(() => {
    if (data?.owned.includes('taste_report') && taste === null) mealPlanApi.insights().then(setTaste).catch(() => setTaste([]));
  }, [data, taste]);

  const run = async (fn: () => Promise<void>, ok?: string) => {
    setBusy(true);
    setNotice(null);
    try {
      await fn();
      if (ok) setNotice({ kind: 'ok', text: ok });
    } catch (err) {
      setNotice({ kind: 'error', text: normalizeAxiosError(err).message || 'Có lỗi xảy ra, vui lòng thử lại.' });
    } finally {
      setBusy(false);
    }
  };

  const buy = (item: ShopItem) =>
    run(async () => {
      setShop(await rewardsApi.buy(item.key));
      setData(await rewardsApi.summary());
    }, `Đã mua ${item.name}.`);

  const equip = (item: ShopItem, on: boolean) =>
    run(async () => {
      const s = await rewardsApi.equip(item.category, on ? item.key : null);
      setData(s);
      rememberEquipped(s.equipped);
      setShop(await rewardsApi.shop());
    });

  if (!data || !shop) {
    return <div className="mx-auto max-w-lg py-10 text-center text-sm text-slate-500">{notice ? <Notice kind="error">{notice.text}</Notice> : 'Đang tải phần thưởng…'}</div>;
  }
  const g = data.garden;

  return (
    <div className="mx-auto flex w-full max-w-lg flex-col gap-4 pb-6">
      <Card label="Phần thưởng của tôi">
        <CardHeader level="h1" icon={Leaf} title="Phần thưởng" description="Hoàn thành nhiệm vụ, nhận Lá để đổi vật phẩm và quà." action={<LeafCount value={data.balance} />} />
        <div className="mt-4"><LevelBar level={data.level} /></div>
        {data.level.perks_unlocked.length > 0 && (
          <ul className="mt-3 space-y-1">
            {data.level.perks_unlocked.map((p) => (
              <li key={p} className="flex items-start gap-2 text-sm text-slate-700"><Check aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-nutri-primary" />{p}</li>
            ))}
          </ul>
        )}
        <Link to="/gifts" className={`${btn.secondary} mt-4 w-full`}><Gift aria-hidden="true" className="h-4 w-4" /> Đổi quà bằng Lá</Link>
      </Card>

      {notice && <Notice kind={notice.kind}>{notice.text}</Notice>}

      <Card label="Vườn của tôi">
        <h2 className="text-base font-bold text-slate-900">Vườn của tôi</h2>
        <div className="mt-2 flex items-center gap-4">
          <GardenPlant stage={g.stage} pot={g.pot} deco={g.deco} size={130} label={`Cây của bạn: ${g.stage_name}`} />
          <div className="min-w-0 flex-1 text-sm text-slate-700">
            <p className="text-lg font-bold text-slate-900">{g.stage_name}</p>
            <p>Đã tưới {g.watered_days} ngày{g.watered_today ? ', hôm nay đã tưới.' : '. Chụp món hôm nay để tưới cây.'}</p>
            {g.next_stage_at && <p className="mt-1 text-slate-500">Còn {g.next_stage_at - g.watered_days} ngày nữa thành {g.next_stage_name?.toLowerCase()}.</p>}
            <p className="mt-1 text-slate-500">Lỡ một ngày cây chỉ đứng yên, không héo.</p>
          </div>
        </div>
        <div className="mt-3 flex items-center gap-2 rounded-2xl bg-slate-50 px-3 py-2 text-sm text-slate-700">
          <ShieldCheck aria-hidden="true" className="h-4 w-4 shrink-0 text-nutri-primary" />
          Còn {data.freezes} lượt giữ chuỗi
          {data.freeze_days.length > 0 && <span className="text-slate-500"> · đã dùng ngày {data.freeze_days.map(ddmm).join(', ')}</span>}
        </div>
      </Card>

      <Card label="Nhiệm vụ hôm nay">
        <h2 className="text-base font-bold text-slate-900">Nhiệm vụ hôm nay</h2>
        <p className="mt-0.5 text-sm text-slate-500">Lá được cộng tự động khi bạn hoàn thành.</p>
        <div className="mt-3"><QuestList quests={data.quests} bonus={data.bonus} /></div>
      </Card>

      <Card label="Huy hiệu mở khóa">
        <CardHeader icon={Award} title="Huy hiệu mở khóa gì?" description="Mỗi huy hiệu tặng Lá và một vật phẩm dùng được." />
        <ul className="mt-3 flex flex-col gap-2">
          {data.badge_rewards.map((b) => (
            <li key={b.badge_id} className={`flex min-h-12 items-center gap-3 rounded-2xl px-3 py-2 ${b.earned ? 'bg-emerald-50' : 'bg-slate-50'}`}>
              {b.earned ? <Trophy aria-hidden="true" className="h-5 w-5 shrink-0 text-nutri-primary" /> : <Lock aria-hidden="true" className="h-5 w-5 shrink-0 text-slate-400" />}
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-semibold text-slate-900">{b.title}</span>
                <span className="block text-xs text-slate-500">+{b.leaves} Lá · mở khóa {b.item_name}</span>
              </span>
              <span className="text-xs font-semibold text-slate-500">{b.earned ? 'Đã nhận' : 'Chưa đạt'}</span>
            </li>
          ))}
        </ul>
      </Card>

      <Card label="Cửa hàng">
        <CardHeader icon={Sparkles} title="Cửa hàng đổi Lá" description={shop.discount_pct ? `Bạn được giảm ${shop.discount_pct}% nhờ cấp độ.` : 'Lên cấp để được giảm giá.'} />
        {CATEGORIES.map((c) => {
          const items = shop.items.filter((i) => i.category === c.key);
          if (!items.length) return null;
          return (
            <section key={c.key} aria-label={c.title} className="mt-4">
              <h3 className="text-sm font-semibold text-slate-500">
                {c.title}
                {c.key === 'freeze' && ` · đã mua ${shop.freeze_bought_this_month}/${shop.freeze_monthly_limit} lượt tháng này`}
              </h3>
              <ul className="mt-2 flex flex-col gap-2">
                {items.map((it) => {
                  const equipable = ['pot', 'deco', 'frame', 'theme'].includes(it.category) && it.owned;
                  return (
                    <li key={it.key} className="flex items-center gap-3 rounded-2xl border border-slate-200 px-3 py-2.5">
                      <span className="min-w-0 flex-1">
                        <span className="block text-sm font-semibold text-slate-900">{it.name}{it.category === 'freeze' && it.quantity > 0 ? ` (đang có ${it.quantity})` : ''}</span>
                        <span className="block text-xs text-slate-500">{it.description}</span>
                        {!it.owned && it.reason && <span className="block text-xs text-amber-700">{it.reason}</span>}
                      </span>
                      {equipable ? (
                        it.key === 'pot_clay' && it.equipped ? (
                          <span className="text-xs font-semibold text-nutri-primary">Đang dùng</span>
                        ) : (
                          <button type="button" disabled={busy} onClick={() => void equip(it, !it.equipped)} className={it.equipped ? btn.secondary : btn.ghost}>
                            {it.equipped ? 'Bỏ dùng' : 'Dùng'}
                          </button>
                        )
                      ) : it.owned && it.category === 'feature' ? (
                        <span className="text-xs font-semibold text-nutri-primary">Đã mở</span>
                      ) : it.price !== null ? (
                        <button type="button" disabled={busy || !it.can_buy} onClick={() => setConfirm(it)} className={`${btn.primary} px-4`}>
                          <Leaf aria-hidden="true" className="h-4 w-4" /> {it.price}
                        </button>
                      ) : (
                        <Lock aria-label="Chưa mở khóa" className="h-5 w-5 text-slate-400" />
                      )}
                    </li>
                  );
                })}
              </ul>
            </section>
          );
        })}
      </Card>

      {data.owned.includes('taste_report') && (
        <Card label="Phân tích khẩu vị">
          <CardHeader icon={Sparkles} title="Phân tích khẩu vị" description="Tổng hợp từ ghi chú khi chụp món trong 30 ngày qua." />
          {taste === null ? (
            <p className="mt-3 text-sm text-slate-500">Đang phân tích…</p>
          ) : taste.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">Chưa đủ ghi chú để phân tích. Viết thêm ghi chú khi chụp món nhé.</p>
          ) : (
            <div className="mt-3 grid gap-3">
              {([['prefer', 'Bạn thích'], ['avoid', 'Bạn hay chê'], ['smaller', 'Bạn hay ăn không hết']] as const).map(([kind, label]) => {
                const rows = taste.filter((t) => t.kind === kind);
                if (!rows.length) return null;
                return (
                  <div key={kind}>
                    <p className="text-sm font-semibold text-slate-900">{label} ({rows.length} món)</p>
                    <p className="text-sm text-slate-600">{rows.map((r) => `${r.food_name} (${r.count} lần)`).join(', ')}</p>
                  </div>
                );
              })}
            </div>
          )}
        </Card>
      )}

      <Card label="Bảng xếp hạng nhóm">
        <div className="flex items-center justify-between gap-3">
          <div>
            <p className="text-base font-bold text-slate-900">Bảng xếp hạng trong thử thách nhóm</p>
            <p className="text-sm text-slate-500">Chỉ hiện số Lá kiếm được trong tuần, không hiện cân nặng hay calo.</p>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={data.leaderboard_opt_in}
            aria-label="Tham gia bảng xếp hạng nhóm"
            onClick={() => void run(async () => setData(await rewardsApi.setLeaderboard(!data.leaderboard_opt_in)))}
            className={`relative h-8 w-14 shrink-0 rounded-full transition-colors ${data.leaderboard_opt_in ? 'bg-nutri-primary' : 'bg-slate-300'} ${focusRing}`}
          >
            <span className={`absolute top-1 h-6 w-6 rounded-full bg-white shadow transition-all ${data.leaderboard_opt_in ? 'left-7' : 'left-1'}`} />
          </button>
        </div>
      </Card>

      {data.history.length > 0 && (
        <Card label="Lịch sử Lá">
          <h2 className="text-base font-bold text-slate-900">Lịch sử Lá</h2>
          <ul className="mt-2 divide-y divide-slate-100">
            {data.history.map((h, i) => (
              <li key={i} className="flex items-center justify-between gap-3 py-2 text-sm">
                <span className="min-w-0 flex-1 text-slate-700">{h.note}</span>
                <span className={`font-semibold tabular-nums ${h.amount >= 0 ? 'text-nutri-primary' : 'text-slate-500'}`}>{h.amount >= 0 ? `+${h.amount}` : h.amount}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}

      {confirm && (
        <Sheet label={`Mua ${confirm.name}`} onClose={() => setConfirm(null)}>
          <p className="text-lg font-bold text-slate-900">Mua {confirm.name}?</p>
          <p className="mt-1 text-sm text-slate-500">{confirm.description}</p>
          <p className="mt-2 text-sm text-slate-700">Giá: <LeafCount value={confirm.price ?? 0} /> · Bạn đang có <LeafCount value={shop.balance} /></p>
          <div className="mt-4 grid grid-cols-2 gap-2">
            <button type="button" onClick={() => setConfirm(null)} className={btn.secondary}>Hủy</button>
            <button type="button" onClick={() => { const it = confirm; setConfirm(null); void buy(it); }} className={btn.primary}>Mua</button>
          </div>
        </Sheet>
      )}
    </div>
  );
};

export default RewardsPage;
