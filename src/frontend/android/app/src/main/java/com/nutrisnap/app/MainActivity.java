package com.nutrisnap.app;

import android.os.Bundle;

import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(WidgetBridgePlugin.class); // widget màn hình chính (calo còn lại hôm nay)
        super.onCreate(savedInstanceState);
    }
}
