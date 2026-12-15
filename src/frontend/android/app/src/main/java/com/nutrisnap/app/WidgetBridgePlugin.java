package com.nutrisnap.app;

import android.content.Context;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/** Cầu nối JS -> widget: app gửi số calo hôm nay (đã tính ở backend), plugin lưu lại và vẽ lại widget. */
@CapacitorPlugin(name = "WidgetBridge")
public class WidgetBridgePlugin extends Plugin {

    @PluginMethod
    public void update(PluginCall call) {
        Integer target = call.getInt("target");
        Integer consumed = call.getInt("consumed");
        Integer remaining = call.getInt("remaining");
        String date = call.getString("date");
        if (target == null || consumed == null || remaining == null || date == null) {
            call.reject("Thiếu dữ liệu cho widget.");
            return;
        }
        Context ctx = getContext();
        ctx.getSharedPreferences(CalorieWidgetProvider.PREFS, Context.MODE_PRIVATE).edit()
                .putInt("target", target)
                .putInt("consumed", consumed)
                .putInt("remaining", remaining)
                .putString("date", date)
                .apply();
        CalorieWidgetProvider.refreshAll(ctx);
        call.resolve(new JSObject());
    }

    /** Đăng xuất: xóa số liệu để widget không hiện dữ liệu của tài khoản cũ. */
    @PluginMethod
    public void clear(PluginCall call) {
        Context ctx = getContext();
        ctx.getSharedPreferences(CalorieWidgetProvider.PREFS, Context.MODE_PRIVATE).edit().clear().apply();
        CalorieWidgetProvider.refreshAll(ctx);
        call.resolve(new JSObject());
    }
}
