import React from 'react';
import { UseFormReturn } from 'react-hook-form';
import { GoalFormValues } from '../../schemas/goalSchemas';
import { FormField } from '../FormField';
import { ACTIVITY_LEVEL_LABELS } from '../../constants/copy';
import { ActivityLevel, Gender } from '../../types/api';
import { Bike, Dumbbell, Footprints, Sofa, Trophy, type LucideIcon } from 'lucide-react';

// Nhãn kỹ thuật cho từng mức vận động (CSS không còn tô màu riêng từng thẻ)
const ACTIVITY_TONES: Record<ActivityLevel, string> = {
  sedentary: 'sand',
  light: 'peach',
  moderate: 'mint',
  active: 'sky',
  very_active: 'lilac',
};

// Biểu tượng minh họa, chỉ hiện ở thẻ đang được chọn
const ACTIVITY_ICONS: Record<ActivityLevel, LucideIcon> = {
  sedentary: Sofa,
  light: Footprints,
  moderate: Bike,
  active: Dumbbell,
  very_active: Trophy,
};

interface StepBodyProps {
  form: UseFormReturn<GoalFormValues>;
}

export const StepBody: React.FC<StepBodyProps> = ({ form }) => {
  const {
    register,
    watch,
    setValue,
    formState: { errors },
  } = form;

  const currentGender = watch('gender');
  const currentActivity = watch('activity_level');

  const genders: Array<{ value: Gender; label: string }> = [
    { value: 'male', label: 'Nam' },
    { value: 'female', label: 'Nữ' },
    { value: 'other', label: 'Khác' },
  ];

  const activityOptions: Array<{ value: ActivityLevel; label: string; desc: string }> = [
    { value: 'sedentary', ...ACTIVITY_LEVEL_LABELS.sedentary },
    { value: 'light', ...ACTIVITY_LEVEL_LABELS.light },
    { value: 'moderate', ...ACTIVITY_LEVEL_LABELS.moderate },
    { value: 'active', ...ACTIVITY_LEVEL_LABELS.active },
    { value: 'very_active', ...ACTIVITY_LEVEL_LABELS.very_active },
  ];

  return (
    <div className="space-y-8 text-nutri-ink">
      <div>
        <h2 className="text-xl font-semibold tracking-tight text-nutri-ink">Thông số cơ thể cơ bản</h2>
        <p className="mt-2 text-sm leading-6 text-nutri-muted">
          Nhập thông tin hiện tại để ước tính nhu cầu năng lượng của bạn.
        </p>
      </div>

      {/* Giới tính */}
      <fieldset className="min-w-0 space-y-3" aria-describedby={errors.gender ? 'gender-error' : undefined}>
        <legend className="text-sm font-semibold text-nutri-ink">
          Giới tính sinh học <span className="text-nutri-error" aria-hidden="true">*</span>
        </legend>
        <div className="grid grid-cols-1 gap-3 min-[360px]:grid-cols-3">
          {genders.map((item) => {
            const isSelected = currentGender === item.value;
            return (
              <label
                key={item.value}
                className="nutri-choice nutri-pill"
                data-selected={isSelected}
              >
                <input
                  type="radio"
                  name="gender"
                  value={item.value}
                  checked={isSelected}
                  onChange={() => setValue('gender', item.value, { shouldValidate: true })}
                  aria-invalid={!!errors.gender}
                  aria-describedby={errors.gender ? 'gender-error' : undefined}
                  className="h-4 w-4 shrink-0 accent-emerald-600"
                />
                <span className="text-sm font-semibold">{item.label}</span>
              </label>
            );
          })}
        </div>
        {errors.gender?.message && (
          <p id="gender-error" role="alert" className="text-sm text-nutri-error">
            {errors.gender.message}
          </p>
        )}
      </fieldset>

      {/* Tuổi, Chiều cao, Cân nặng */}
      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 [&>*:last-child]:sm:col-span-2">
        <FormField
          id="age"
          label="Tuổi (năm)"
          error={errors.age?.message}
          required
        >
          <input
            id="age"
            type="number"
            min={10}
            max={120}
            placeholder="Ví dụ: 25"
            aria-invalid={!!errors.age}
            aria-describedby={errors.age ? 'age-error' : undefined}
            {...register('age', {
              setValueAs: (v) => (v === '' || isNaN(Number(v)) ? undefined : Number(v)),
            })}
            className="nutri-input"
          />
        </FormField>

        <FormField
          id="height_cm"
          label="Chiều cao (cm)"
          error={errors.height_cm?.message}
          required
        >
          <input
            id="height_cm"
            type="number"
            step="0.5"
            min={80}
            max={250}
            placeholder="Ví dụ: 172"
            aria-invalid={!!errors.height_cm}
            aria-describedby={errors.height_cm ? 'height_cm-error' : undefined}
            {...register('height_cm', {
              setValueAs: (v) => (v === '' || isNaN(Number(v)) ? undefined : Number(v)),
            })}
            className="nutri-input"
          />
        </FormField>

        <FormField
          id="current_weight_kg"
          label="Cân nặng hiện tại (kg)"
          error={errors.current_weight_kg?.message}
          required
        >
          <input
            id="current_weight_kg"
            type="number"
            step="0.1"
            min={25}
            max={300}
            placeholder="Ví dụ: 68.5"
            aria-invalid={!!errors.current_weight_kg}
            aria-describedby={errors.current_weight_kg ? 'current_weight_kg-error' : undefined}
            {...register('current_weight_kg', {
              setValueAs: (v) => (v === '' || isNaN(Number(v)) ? undefined : Number(v)),
            })}
            className="nutri-input"
          />
        </FormField>
      </div>

      {/* Mức độ vận động */}
      <fieldset className="min-w-0 space-y-3" aria-describedby={errors.activity_level ? 'activity_level-error' : undefined}>
        <legend className="text-sm font-semibold text-nutri-ink">
          Mức độ vận động hàng ngày <span className="text-nutri-error" aria-hidden="true">*</span>
        </legend>
        <div className="space-y-2.5">
          {activityOptions.map((opt) => {
            const isSelected = currentActivity === opt.value;
            return (
              <label
                key={opt.value}
                className="nutri-choice"
                data-selected={isSelected}
                data-tone={ACTIVITY_TONES[opt.value]}
              >
                <input
                  type="radio"
                  name="activity_level"
                  value={opt.value}
                  checked={isSelected}
                  onChange={() => setValue('activity_level', opt.value, { shouldValidate: true })}
                  aria-labelledby={`activity-${opt.value}-label`}
                  aria-describedby={`activity-${opt.value}-description${errors.activity_level ? ' activity_level-error' : ''}`}
                  aria-invalid={!!errors.activity_level}
                  className="mt-1 h-4 w-4 shrink-0 accent-emerald-600"
                />
                <span className="min-w-0 flex-1">
                  <span id={`activity-${opt.value}-label`} className="block text-sm font-semibold">
                    {opt.label}
                  </span>
                  <span id={`activity-${opt.value}-description`} className="mt-1 block text-sm leading-5 text-nutri-muted">{opt.desc}</span>
                </span>
                {isSelected && (
                  <span aria-hidden="true" className="absolute right-3 top-1/2 -translate-y-1/2 text-nutri-primary">
                    {React.createElement(ACTIVITY_ICONS[opt.value], { className: 'h-7 w-7', strokeWidth: 2 })}
                  </span>
                )}
              </label>
            );
          })}
        </div>
        {errors.activity_level?.message && (
          <p id="activity_level-error" role="alert" className="text-sm text-nutri-error">
            {errors.activity_level.message}
          </p>
        )}
      </fieldset>
    </div>
  );
};
