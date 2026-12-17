# Ghi chú quay & dựng video demo NutriSnap (bản Android)

- `nutrisnap_demo.mp4`: H.264 High, **1080x1920 (dọc)**, 30 fps, AAC 48 kHz, dài **4:14**.
- Phụ đề **tiếng Anh** chèn sẵn vào hình (font Inter SemiBold, nằm sát đáy khung, có cả trên thẻ mở đầu/kết), kèm `nutrisnap_demo.srt` (tiếng Anh).
- `nutrisnap_demo_vi.srt`: phụ đề tiếng Việt cùng mốc, đúng theo lời thuyết minh, để đọc theo khi lồng tiếng. Lời thuyết minh đầy đủ ở `script.md`; bản dịch tiếng Anh nằm ở trường `en` trong `scripts/demo_video/scenes_android.py`.
- Thẻ mở đầu và thẻ kết chỉ có ảnh thương hiệu, không có chữ chèn thêm.
- Giọng đọc trong `nutrisnap_demo.mp4` vẫn là tiếng Việt (TTS); phụ đề là tiếng Anh.
- Bản web 1920x1080 làm trước đó được giữ trong `web/`.

## Bản không tiếng (để tự lồng tiếng)
- `nutrisnap_demo_khong_tieng.mp4`: không có âm thanh và không có phụ đề.
- `nutrisnap_demo_khong_tieng_co_phu_de.mp4`: không có âm thanh, vẫn giữ phụ đề tiếng Anh chèn sẵn.
- Cả hai có cùng mốc hình với bản có tiếng. Có thể đọc theo `script.md` hoặc `nutrisnap_demo.srt` để khớp từng cảnh.
- Mỗi cảnh chừa khoảng lặng 0,5 s ở đầu và 0,9 s ở cuối.

## Cách quay
- App Android thật: APK debug Capacitor (`npm run android:lan` + `gradlew assembleDebug`), chạy trên emulator **Pixel 7 Pro** (Android Studio SDK).
- App gọi backend FastAPI trên PC qua `10.0.2.2:8000`, Gemini đang chạy thật.
- Hình là màn hình thật của máy Android, quay bằng `adb screenrecord` (thấy cả thanh trạng thái, bàn phím ảo Android và app camera native).
- Thao tác tự động: `scripts/demo_video/record_android.py` điều khiển WebView của app qua Chrome DevTools (`adb forward`), và điều khiển app camera bằng `adb input` + `uiautomator`.
- Chuẩn bị emulator: `scripts/demo_video/android_ready.ps1`.
- Dựng: `python scripts/demo_video/build.py <take> <out> --android`. Lời thuyết minh của bản Android nằm ở `scripts/demo_video/scenes_android.py`.
- Khung máy 1080x2340 được thu vừa chiều cao 1920. Hai bên là nền xanh nhạt.
- Nhạc nền là hợp âm tự tổng hợp bằng ffmpeg, không dùng nhạc có bản quyền. Giọng đọc là TTS.

## Tài khoản demo
- Tài khoản mới tạo ngay trong video: username `dryandroid01`, email `dryandroid01@nutrisnap.app`.
- Không dùng được đuôi `.test`: email-validator của backend từ chối vì là tên miền dành riêng.
- Mật khẩu chỉ hiện dạng che. Không có API key hay dữ liệu cá nhân thật nào trên màn hình.
- Các tài khoản thử còn lại trong DB: `demothu01`, `dryrun02`–`dryrun04`, `nutrisnapdemo` (dùng cho bản web). Có thể xoá trong trang Admin.

## Chức năng đã quay
1. Đăng ký (bàn phím Android, kiểm tra độ mạnh mật khẩu) → tự đăng nhập. Phiên đăng nhập giữ bằng cookie HttpOnly.
2. Khảo sát onboarding 11 câu → AI tổng hợp hồ sơ ăn uống.
3. Wizard mục tiêu: thông số cơ thể → Giảm cân → an toàn & ngân sách → BMR/TDEE/hạn mức calo/macro, ghi rõ "Ước tính".
4. Thực đơn hôm nay ("Tạo thực đơn mới", "Đồng ý tất cả") và Danh sách đi chợ.
5. Chụp ảnh: bấm "Chụp" ở món trong thực đơn → **app camera native của Android** mở ra → chụp → ✓ → quay lại app → ghi chú "Ăn hết, hơi mặn" → "Lưu & tick".
6. Nhập thủ công: tìm "Cơm tấm", chọn Bữa Tối.
7. Sửa khẩu phần: 100 g → 300 g, thêm thành phần ẩn "Nước mắm pha" 30 g. Backend tính lại, có dòng ước tính, bấm "Xác nhận lưu bữa ăn".
8. Tổng quan (Dashboard): calo đã nạp / còn lại, 3 vòng macro, xu hướng cân nặng, Coach tuần.
9. Trợ lý AI, đủ 5 câu: (1) còn bao nhiêu calo (trả lời bằng dữ liệu thật); (2) bữa tối dưới 40k cho sinh viên; (3) "Ghi giúp mình 1 tô bún bò" → thẻ "Kiểm tra trước khi lưu", phải bấm **Xác nhận lưu**; (4) đổi món lành mạnh hơn cho cơm tấm sườn; (5) tổng kết tiến độ tuần.
10. Tiến độ: biểu đồ cân nặng/calo theo ngày, và màn Nhìn lại tuần.
11. Thói quen & Chuỗi ngày.
12. Báo cáo tháng 11/2026.
13. Hành trình, Phần thưởng, Bạn bè.
- Dòng "Số liệu dinh dưỡng chỉ mang tính chất ước tính tham khảo, không thay thế tư vấn y khoa." xuất hiện trong màn Trợ lý AI (chữ của app). Thẻ mở đầu/kết không còn dòng này vì đã bỏ chữ trên thẻ; phụ đề cảnh kết nói rõ số liệu chỉ là ước tính.
- Mọi số calo/macro do backend trả về. Lời thuyết minh không đọc con số nào.

## Bỏ qua / giới hạn
- **Ảnh trong cảnh Chụp ảnh không phải món ăn.**
  - Emulator không có camera thật, nên ảnh chụp là cảnh giả lập (hình ngôi nhà pixel) của Android Emulator. Trên video có chú thích rõ.
  - Tôi đã thử cho camera ảo hiện ảnh món ăn (chế độ virtualscene/poster, videoplayback) nhưng emulator này không nhận. Mọi file cấu hình emulator đã thử sửa đều được khôi phục về như cũ.
  - Muốn có ảnh món ăn thật thì quay lại cảnh này trên điện thoại thật (`.\scripts\dev_android.ps1 -Lan`).
- **Nhận diện món từ ảnh bằng AI: không có.** `POST /api/v1/meals/preview` đang trả cứng "Phở bò tái 400 g", và app chỉ dùng ảnh làm nhật ký để tick món. Lời thuyết minh và chú thích nói rõ điều này.
- **Nhập bằng giọng nói: bỏ qua.** Component `VoiceNotePanel` không được gắn vào màn nào. Biểu tượng micro trên bàn phím là của Android, không phải của app.
- **"Thêm 1 muỗng dầu ăn": thay bằng "Nước mắm pha".** CSDL món không có mục "dầu ăn".
- **Admin, Health Connect, Quà tặng, Chat bạn bè: không quay.** Admin cần tài khoản quản trị. Health Connect cần dữ liệu sức khoẻ trên máy. Hai màn còn lại cần người dùng thứ hai.
- **Nhịp dựng:** cắt chờ loading/AI (giữ ≤ 0,6 s), tăng tốc đoạn gõ phím tối đa 2x.
- **Mốc thời gian của bản quay này là ước tính.** `screenrecord` ghi thành 4 đoạn; thời điểm bắt đầu từng đoạn được ước tính (170 s + ~1 s), nên có thể lệch khoảng 1 s. Đã xem khung hình mẫu, các cảnh khớp. Script nay đã lưu mốc thật vào `parts.json` cho lần quay sau.

## Dữ liệu mẫu
- Lịch sử bữa ăn và cân nặng của **13 ngày trước ngày quay** (bỏ trống 2 ngày) được tạo bằng script qua chính API `/meals/log` và `/weight`, nên calo vẫn do backend tính.
- Các màn Tiến độ, Thói quen, Báo cáo tháng có nhãn **"Lịch sử 13 ngày trước: dữ liệu mẫu"**.
- Dữ liệu của ngày quay là thao tác thật trong video.

## Lưu ý về app
- Báo cáo tháng ghi "Mục tiêu: 2265.31 kcal" (TDEE), trong khi Tổng quan dùng hạn mức 1.715 kcal. Hai màn đang không nhất quán.
- Chat lúc mở có thể hiện nhãn "Chế độ cơ bản" vài giây trước khi chuyển sang "AI đang kết nối".
