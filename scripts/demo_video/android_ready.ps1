# Chờ emulator khởi động xong, mở app NutriSnap và forward cổng DevTools của WebView ra tcp:9333.
$A = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
& $A wait-for-device
while ((& $A shell getprop sys.boot_completed).Trim() -ne '1') { Start-Sleep 3 }
& $A shell pm grant com.nutrisnap.app android.permission.CAMERA 2>$null
& $A shell settings put global window_animation_scale 0.5
& $A shell am force-stop com.nutrisnap.app
& $A shell monkey -p com.nutrisnap.app 1 | Out-Null
Start-Sleep 10
$sock = & $A shell cat /proc/net/unix | Select-String -Pattern 'webview_devtools_remote_\d+' | ForEach-Object { $_.Matches[0].Value } | Select-Object -First 1
& $A forward tcp:9333 "localabstract:$sock" | Out-Null
"ready $sock"
