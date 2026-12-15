# Ghi chú quay & dựng video demo NutriSnap

- File: `nutrisnap_demo.mp4`: H.264 High, 1920x1080, 30 fps, AAC 48 kHz, dài **3:56**. Đã kiểm bằng ffmpeg.
- Phụ đề tiếng Việt burn-in, kèm `nutrisnap_demo.srt`. Lời thuyết minh đầy đủ ở `script.md`.
- Quay trên giao diện web (Vite, cổng 5173) với backend thật (FastAPI, cổng 8000) và Gemini đang chạy (`ai_live: true`).
- Quay tự động bằng Playwright (`scripts/demo_video/record.py`) và dựng bằng ffmpeg (`scripts/demo_video/build.py`, cảnh/lời ở `scenes.py`).
- Nhạc nền là hợp âm tự tổng hợp bằng ffmpeg, không dùng nhạc có bản quyền. Giọng đọc là TTS.

## Tài khoản demo
- Username `nutrisnapdemo`, email `nutrisnapdemo@nutrisnap.app`, tạo mới ngay trong video.
- Không dùng được `demo@nutrisnap.test`: backend (email-validator) từ chối đuôi `.test` vì là tên miền dành riêng, nên đổi sang `.app`.
- Mật khẩu chỉ hiện dạng che (••••). Không có API key hay dữ liệu cá nhân nào xuất hiện trên màn hình.
- Lúc chạy thử còn tạo thêm các tài khoản `demothu01`, `dryrun02`, `dryrun03`, `dryrun04`. Có thể xoá trong trang Admin nếu cần.

## Chức năng đã quay
1. Đăng ký → tự đăng nhập. Lời thuyết minh nói về kiểm tra độ mạnh mật khẩu và cookie HttpOnly.
2. Khảo sát onboarding 11 câu → AI tổng hợp hồ sơ ăn uống.
3. Wizard mục tiêu (thông số cơ thể → Giảm cân → an toàn & ngân sách) → BMR/TDEE/hạn mức calo/macro do backend tính, ghi rõ "Ước tính". *(Chức năng này chưa có trong kịch bản gốc.)*
4. Thực đơn hôm nay ("Tạo thực đơn", "Đồng ý tất cả") và Danh sách đi chợ. *(Chưa có trong kịch bản gốc.)*
5. Chụp món ăn: tải ảnh mẫu `data/benchmark/images/IMG001.png` (cơm trắng) cho món trong thực đơn, ghi chú, rồi "Lưu & tick".
6. Nhập thủ công: tìm "Cơm tấm" trong CSDL món Việt, chọn Bữa tối.
7. Sửa khẩu phần: đổi 100 g → 300 g, thêm thành phần ẩn "Nước mắm pha" 30 g. Backend tính lại calo/macro, có dòng ước tính, bấm "Xác nhận lưu bữa ăn".
8. Dashboard: calo đã nạp / còn lại, 3 vòng macro, xu hướng cân nặng, Coach tuần.
9. Trợ lý AI, đủ 5 câu: (1) còn bao nhiêu calo (trả lời bằng dữ liệu thật trong ngày); (2) bữa tối dưới 40k cho sinh viên; (3) "Ghi giúp mình 1 tô bún bò" → thẻ "Kiểm tra trước khi lưu", phải bấm **Xác nhận lưu** mới được lưu; (4) đổi món lành mạnh hơn cho cơm tấm sườn; (5) tổng kết tiến độ tuần.
10. Tiến độ: biểu đồ cân nặng/calo trên Dashboard (route `/progress` chuyển về `/`) và màn "Nhìn lại tuần". *(Chưa có trong kịch bản gốc.)*
11. Thói quen & chuỗi ngày (streak, thử thách, huy hiệu).
12. Báo cáo tháng: hiển thị tháng 11/2026, vì hôm quay là 01/12 nên tháng 12 mới có 1 ngày.
13. Hành trình, Phần thưởng, Bạn bè. *(Chưa có trong kịch bản gốc.)*
- Dòng "Số liệu dinh dưỡng chỉ mang tính chất ước tính tham khảo, không thay thế tư vấn y khoa." xuất hiện ở cảnh mở đầu, cảnh kết, và trong khung Trợ lý AI.
- Mọi số calo/macro trên màn hình đều do backend trả về. Lời thuyết minh không đọc con số nào.

## Chức năng bỏ qua / có giới hạn, và lý do
- **Nhận diện món từ ảnh bằng AI: không quay như tính năng AI.** Endpoint `POST /api/v1/meals/preview` (`src/backend/main.py`) đang trả cứng "Phở bò tái 400 g" với mọi ảnh, và giao diện web không có màn tải ảnh để nhận diện. Video chỉ quay đúng chức năng hiện có: ảnh dùng làm nhật ký để tick món trong thực đơn. Trên màn hình và trong lời thuyết minh đều ghi rõ "bản web chưa nhận diện món từ ảnh bằng AI".
- **Nhập bằng giọng nói: bỏ qua.** Component `VoiceNotePanel` có tồn tại nhưng không được gắn vào màn nào.
- **"Thêm 1 muỗng dầu ăn": thay bằng "Nước mắm pha".** CSDL món không có mục "dầu ăn", tìm từ khoá này chỉ ra món mặc định.
- **Admin, Health Connect, Quà tặng, Chat bạn bè: không quay.** Admin cần tài khoản quản trị. Health Connect chỉ có ý nghĩa trên Android. Hai màn còn lại cần thêm người dùng thứ hai.
- Nhịp dựng: các đoạn chờ loading/AI chỉ giữ ≤ 0,6 s. Đoạn gõ phím và chuyển màn được tăng tốc tối đa 2x (cột speed trong `timeline.json` của bản dựng).

## Dữ liệu mẫu
- Lịch sử bữa ăn và cân nặng của **13 ngày trước ngày quay** (bỏ trống 2 ngày) được tạo bằng script qua chính API `/meals/log` và `/weight`, nên calo vẫn do backend tính.
- Các màn Tiến độ, Thói quen và Báo cáo tháng có nhãn **"Lịch sử 13 ngày trước: dữ liệu mẫu"** ở góc phải trên.
- Dữ liệu của ngày quay là thật, thao tác ngay trong video: thực đơn, ảnh cơm trắng, bữa cơm tấm + nước mắm, bún bò từ chat.

## Lưu ý về giao diện khi quay
- Khung quay là viewport 1536x864 phóng lên 1080p. Ở độ rộng này thanh menu đôi khi xuống 2 dòng; đó là hành vi thật của app.
- Cảnh Báo cáo tháng hiển thị "Mục tiêu: 2265.31 kcal" (là TDEE), trong khi Dashboard dùng hạn mức 1.715 kcal. App đang không nhất quán ở chỗ này, có thể cần xem lại.
