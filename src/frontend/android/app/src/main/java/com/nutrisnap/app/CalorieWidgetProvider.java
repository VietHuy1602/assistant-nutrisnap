package com.nutrisnap.app;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.widget.RemoteViews;

import java.text.NumberFormat;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

/**
 * Widget màn hình chính 2×1: "Còn X kcal" + "Đã nạp Y / Z" + thanh tiến độ.
 * Không tự gọi mạng: số liệu do app ghi vào SharedPreferences (WidgetBridgePlugin) mỗi khi Tổng quan tải xong.
 * Chạm vào widget để mở app.
 */
public class CalorieWidgetProvider extends AppWidgetProvider {

    static final String PREFS = "nutrisnap_widget";

    @Override
    public void onUpdate(Context context, AppWidgetManager manager, int[] ids) {
        for (int id : ids) {
            manager.updateAppWidget(id, buildViews(context));
        }
    }

    /** Vẽ lại mọi widget đang đặt trên màn hình chính. */
    static void refreshAll(Context context) {
        AppWidgetManager manager = AppWidgetManager.getInstance(context);
        int[] ids = manager.getAppWidgetIds(new ComponentName(context, CalorieWidgetProvider.class));
        for (int id : ids) {
            manager.updateAppWidget(id, buildViews(context));
        }
    }

    private static String today() {
        SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd", Locale.US);
        f.setTimeZone(TimeZone.getTimeZone("Asia/Ho_Chi_Minh"));
        return f.format(new Date());
    }

    static RemoteViews buildViews(Context context) {
        SharedPreferences p = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        RemoteViews v = new RemoteViews(context.getPackageName(), R.layout.widget_calories);
        NumberFormat nf = NumberFormat.getIntegerInstance(Locale.forLanguageTag("vi-VN"));

        boolean fresh = today().equals(p.getString("date", ""));
        int target = p.getInt("target", 0);
        if (!fresh || target <= 0) {
            v.setTextViewText(R.id.widget_title, context.getString(R.string.widget_open_app));
            v.setTextViewText(R.id.widget_sub, context.getString(R.string.widget_not_updated));
            v.setProgressBar(R.id.widget_progress, 100, 0, false);
        } else {
            int consumed = p.getInt("consumed", 0);
            int remaining = p.getInt("remaining", target - consumed);
            String title = remaining >= 0
                    ? context.getString(R.string.widget_remaining, nf.format(remaining))
                    : context.getString(R.string.widget_over, nf.format(-remaining));
            v.setTextViewText(R.id.widget_title, title);
            v.setTextViewText(R.id.widget_sub, context.getString(R.string.widget_consumed, nf.format(consumed), nf.format(target)));
            v.setProgressBar(R.id.widget_progress, 100, Math.max(0, Math.min(100, consumed * 100 / target)), false);
        }

        Intent open = new Intent(context, MainActivity.class);
        open.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent pi = PendingIntent.getActivity(context, 0, open, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        v.setOnClickPendingIntent(R.id.widget_root, pi);
        return v;
    }
}
