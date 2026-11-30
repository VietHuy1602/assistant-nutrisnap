/**
 * src/frontend/src/components/rewards/GardenPlant.tsx
 * Hình vẽ cây trong "Vườn của tôi" theo giai đoạn (0 hạt mầm … 5 cổ thụ), chậu và đồ trang trí đã chọn.
 * SVG tự vẽ, không dùng emoji.
 */

import React from 'react';

const POTS: Record<string, { body: string; rim: string }> = {
  pot_clay: { body: '#C2410C', rim: '#9A3412' },
  pot_wood: { body: '#A16207', rim: '#713F12' },
  pot_ceramic: { body: '#0F766E', rim: '#115E59' },
  pot_gold: { body: '#EAB308', rim: '#A16207' },
};

export const GardenPlant: React.FC<{ stage: number; pot?: string | null; deco?: string | null; size?: number; label: string }> = ({
  stage,
  pot,
  deco,
  size = 120,
  label,
}) => {
  const p = POTS[pot ?? 'pot_clay'] ?? POTS.pot_clay;
  const h = [6, 22, 40, 52, 58, 66][Math.max(0, Math.min(stage, 5))]; // chiều cao thân
  const top = 92 - h;
  const leaf = '#16A34A';
  const leafDark = '#15803D';
  return (
    <svg viewBox="0 0 120 130" width={size} height={size * (130 / 120)} role="img" aria-label={label}>
      <ellipse cx="60" cy="124" rx="40" ry="4" fill="#0F172A" opacity="0.08" />
      {deco === 'deco_fence' && (
        <g fill="#B45309" opacity="0.9">
          {[14, 26, 88, 100].map((x) => (
            <rect key={x} x={x} y="100" width="5" height="22" rx="2" />
          ))}
          <rect x="12" y="106" width="20" height="3" rx="1.5" />
          <rect x="86" y="106" width="20" height="3" rx="1.5" />
        </g>
      )}
      {stage === 0 ? (
        <ellipse cx="60" cy="90" rx="6" ry="4" fill="#A16207" />
      ) : (
        <>
          <path d={`M60 94 C60 ${top + 20} 61 ${top + 8} 60 ${top}`} stroke={leafDark} strokeWidth={stage >= 4 ? 5 : 3} fill="none" strokeLinecap="round" />
          {/* Lá */}
          <path d={`M60 ${top + 14} C46 ${top + 6} 40 ${top + 16} 38 ${top + 22} C48 ${top + 26} 56 ${top + 22} 60 ${top + 14}Z`} fill={leaf} />
          <path d={`M60 ${top + 8} C74 ${top} 82 ${top + 8} 84 ${top + 14} C72 ${top + 20} 64 ${top + 16} 60 ${top + 8}Z`} fill={leaf} />
          {stage >= 2 && (
            <>
              <path d={`M60 ${top + 30} C44 ${top + 24} 34 ${top + 34} 32 ${top + 40} C44 ${top + 44} 54 ${top + 40} 60 ${top + 30}Z`} fill={leafDark} />
              <path d={`M60 ${top + 26} C76 ${top + 20} 86 ${top + 28} 88 ${top + 34} C76 ${top + 40} 66 ${top + 36} 60 ${top + 26}Z`} fill={leafDark} />
            </>
          )}
          {stage >= 4 && <circle cx="60" cy={top + 2} r="20" fill={leaf} opacity="0.9" />}
          {stage === 5 && <circle cx="60" cy={top - 4} r="26" fill={leafDark} opacity="0.85" />}
          {/* Hoa */}
          {stage === 3 && [[-10, 2], [12, -2], [0, -8]].map(([dx, dy], i) => (
            <g key={i} transform={`translate(${60 + dx} ${top + dy})`}>
              {[0, 72, 144, 216, 288].map((a) => (
                <ellipse key={a} rx="3.2" ry="5" fill="#F472B6" transform={`rotate(${a}) translate(0 -4)`} />
              ))}
              <circle r="2.4" fill="#FACC15" />
            </g>
          ))}
          {/* Quả */}
          {stage >= 4 && [[-12, 6], [10, 10], [2, -6], [-4, 14], [14, -4]].slice(0, stage === 5 ? 5 : 3).map(([dx, dy], i) => (
            <circle key={i} cx={60 + dx} cy={top + dy} r="4.5" fill="#EF4444" stroke="#B91C1C" strokeWidth="1" />
          ))}
        </>
      )}
      {/* Chậu */}
      <path d="M34 96 H86 L80 124 H40 Z" fill={p.body} />
      <rect x="30" y="90" width="60" height="10" rx="3" fill={p.rim} />
      {deco === 'deco_butterfly' && (
        <g transform="translate(92 40)">
          <ellipse cx="-4" cy="0" rx="5" ry="7" fill="#FACC15" transform="rotate(-20)" />
          <ellipse cx="4" cy="0" rx="5" ry="7" fill="#FDE047" transform="rotate(20)" />
          <rect x="-0.8" y="-6" width="1.6" height="12" rx="0.8" fill="#713F12" />
        </g>
      )}
    </svg>
  );
};
