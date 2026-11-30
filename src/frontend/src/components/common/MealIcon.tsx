/**
 * src/frontend/src/components/common/MealIcon.tsx
 * Biểu tượng bữa ăn thống nhất (thay emoji): Sáng = bình minh, Trưa = mặt trời, Phụ = táo, Tối = trăng.
 */

import React from 'react';
import { Apple, Moon, Sun, Sunrise, Utensils, type LucideIcon } from 'lucide-react';

const MEAL_ICONS: Record<string, { Icon: LucideIcon; tone: string }> = {
  breakfast: { Icon: Sunrise, tone: 'text-amber-600' },
  lunch: { Icon: Sun, tone: 'text-orange-500' },
  snack: { Icon: Apple, tone: 'text-rose-500' },
  dinner: { Icon: Moon, tone: 'text-indigo-500' },
};

export const MealIcon: React.FC<{ mealType: string; className?: string }> = ({ mealType, className = 'h-5 w-5' }) => {
  const { Icon, tone } = MEAL_ICONS[mealType] ?? { Icon: Utensils, tone: 'text-nutri-muted' };
  return <Icon aria-hidden="true" className={`${className} shrink-0 ${tone}`} strokeWidth={2.2} />;
};
