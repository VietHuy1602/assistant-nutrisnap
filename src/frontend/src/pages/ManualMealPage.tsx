/**
 * src/frontend/src/pages/ManualMealPage.tsx
 * Ghi bữa ăn thủ công từ CSDL món ăn (Two-Step Confirmation: chọn món -> kiểm tra -> lưu).
 * Không còn chụp/nhận diện món ăn bằng AI; ảnh bữa ăn được lưu ở trang Nhật ký (checklist).
 */

import React, { useReducer, useState } from 'react';
import { ArrowLeft, AlertCircle, Check } from 'lucide-react';
import { initialDraftState, mealDraftReducer } from '../components/meal/mealDraftReducer';
import { ManualEntryPanel } from '../components/meal/ManualEntryPanel';
import { MealReviewList } from '../components/meal/MealReviewList';
import { SaveSuccess } from '../components/meal/SaveSuccess';
import { getDefaultMealTypeByHour } from '../utils/date';
import { mealApi } from '../api/mealApi';
import { emitMealLogged } from '../utils/mealEvents';
import { useConnectivity } from '../app/ConnectivityProvider';
import { draftStore } from '../storage/draftStore';
import { useDraftAutosave } from '../offline/useDraftAutosave';
import styles from '../components/meal/CaptureSurface.module.css';
import { useNavigate, useSearchParams } from 'react-router-dom';

const MEAL_TYPES = ['breakfast', 'lunch', 'snack', 'dinner'];

export type ManualMealMode = 'manualEntry' | 'review' | 'saved';

export interface ManualMealPageProps {
  onSaved?: () => void;
  onClose?: () => void;
}

export const ManualMealPage: React.FC<ManualMealPageProps> = ({ onSaved, onClose }) => {
  const navigate = useNavigate();
  const handleClose = onClose ?? (() => navigate('/capture'));
  const [mode, setMode] = useState<ManualMealMode>('manualEntry');
  const [searchParams] = useSearchParams();
  const presetMeal = searchParams.get('meal');
  const selectedMealType = presetMeal && MEAL_TYPES.includes(presetMeal) ? presetMeal : getDefaultMealTypeByHour();
  const [saveError, setSaveError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [isSavedOffline, setIsSavedOffline] = useState(false);

  const { isOnline } = useConnectivity();

  // Reducer quản lý bản nháp các món ăn trong bữa
  const [draftState, draftDispatch] = useReducer(mealDraftReducer, {
    ...initialDraftState,
    mealType: selectedMealType,
  });

  const draftPayload = React.useMemo(() => {
    const validItems = draftState.items
      .filter((it) => it.food_id !== null && it.estimated_gram > 0)
      .map((it) => ({
        foodId: it.food_id,
        name: it.food_name,
        grams: it.estimated_gram,
      }));
    return {
      mealType: draftState.mealType,
      items: validItems,
    };
  }, [draftState.mealType, draftState.items]);

  const { clearDraft } = useDraftAutosave(draftPayload, {
    enabled: !isOnline && draftPayload.items.length > 0,
  });

  const handleConfirmSaveMeal = async () => {
    setIsSaving(true);
    setSaveError(null);

    const validItems = draftState.items
      .filter((it) => it.food_id !== null && it.estimated_gram > 0)
      .map((it) => ({
        food_id: it.food_id!,
        food_name: it.food_name,
        estimated_gram: it.estimated_gram,
      }));

    if (validItems.length === 0) {
      setSaveError('Vui lòng chọn ít nhất một món ăn với trọng lượng hợp lệ.');
      setIsSaving(false);
      return;
    }

    if (!isOnline) {
      try {
        await draftStore.saveDraft({
          mealType: draftState.mealType,
          items: validItems.map((v) => ({
            foodId: v.food_id,
            name: v.food_name,
            grams: v.estimated_gram,
          })),
        });
        setIsSavedOffline(true);
        setMode('saved');
        onSaved?.();
      } catch (err: unknown) {
        const msg = err instanceof Error ? err.message : 'Không thể lưu bản nháp ngoại tuyến.';
        setSaveError(msg);
      } finally {
        setIsSaving(false);
      }
      return;
    }

    try {
      await mealApi.logMeal({
        meal_type: draftState.mealType,
        items: validItems,
        image_path: null,
      });

      await clearDraft();
      // Phát sự kiện toàn cục để Dashboard tự động refetch (mục 3.2, 4.2)
      emitMealLogged({ itemCount: validItems.length });
      onSaved?.();
      setIsSavedOffline(false);
      setMode('saved');
    } catch (err: unknown) {
      // Giữ nguyên bản nháp khi lỗi (PSC-8)
      const msg = err instanceof Error ? err.message : 'Đã xảy ra lỗi khi lưu bữa ăn. Vui lòng thử lại.';
      setSaveError(msg);
    } finally {
      setIsSaving(false);
    }
  };

  const handleResetFlow = () => {
    draftDispatch({ type: 'RESET' });
    setSaveError(null);
    setIsSavedOffline(false);
    setMode('manualEntry');
  };

  return (
    <div className={styles.capture}>
      {mode !== 'saved' && (
        <div className="mb-4 hidden lg:block">
          <button
            type="button"
            onClick={handleClose}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 rounded-lg p-1"
          >
            <ArrowLeft className="w-4 h-4" aria-hidden="true" />
            <span>Quay lại nhật ký</span>
          </button>
        </div>
      )}

      {mode === 'manualEntry' && (
        <ManualEntryPanel
          mealType={draftState.mealType}
          items={draftState.items}
          dispatch={draftDispatch}
          onProceedToReview={() => setMode('review')}
        />
      )}

      {/* Trạng thái 7: Kiểm tra & Sửa khẩu phần trước khi lưu (Two-Step Confirmation Step 2) */}
      {mode === 'review' && (
        <div className="flex flex-col gap-4">
          {saveError && (
            <div role="alert" className="flex items-center gap-2 p-3.5 bg-amber-50 border border-amber-200 rounded-2xl text-xs text-amber-800">
              <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" aria-hidden="true" />
              <span>{saveError}</span>
            </div>
          )}

          <MealReviewList
            state={draftState}
            dispatch={draftDispatch}
            onConfirmSave={handleConfirmSaveMeal}
            onCancel={() => setMode('manualEntry')}
            isSaving={isSaving}
          />
        </div>
      )}

      {/* Trạng thái 8: Đã lưu thành công */}
      {mode === 'saved' && (
        isSavedOffline ? (
          <div className="w-full max-w-lg mx-auto bg-white p-8 rounded-3xl border border-slate-200 shadow-sm text-center space-y-4">
            <div className="w-14 h-14 mx-auto rounded-full bg-emerald-50 border border-emerald-200 flex items-center justify-center text-emerald-600">
              <Check className="w-7 h-7" />
            </div>
            <h2 className="text-lg font-bold text-slate-900">Đã lưu nháp ngoại tuyến</h2>
            <p className="text-xs text-slate-600 leading-relaxed">
              Bản ghi bữa ăn ({draftState.items.length} món) đã được mã hóa an toàn trên thiết bị của bạn.
              Khi có mạng lại, hệ thống sẽ nhắc bạn duyệt và đồng bộ lên máy chủ.
            </p>
            <div className="pt-2">
              <button
                type="button"
                onClick={handleResetFlow}
                className="inline-flex min-h-12 items-center justify-center px-6 py-2.5 rounded-xl bg-nutri-primary hover:bg-nutri-dark text-white text-xs font-semibold shadow-xs transition-colors"
              >
                Ghi nhận bữa ăn khác
              </button>
            </div>
          </div>
        ) : (
          <SaveSuccess
            itemCount={draftState.items.length}
            mealType={draftState.mealType}
            onReset={handleResetFlow}
          />
        )
      )}
    </div>
  );
};

export default ManualMealPage;
