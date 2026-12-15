"""[Bản ANDROID] Danh sách cảnh, tiêu đề góc màn hình và lời thuyết minh cho video demo NutriSnap.

Mỗi cảnh ánh xạ tới các đoạn "scene:<key>" ... "end:<key>" trong marks.json do record.py tạo.
Lời thuyết minh KHÔNG chứa số calo/macro: mọi con số chỉ hiển thị trên màn hình từ backend.
"""

DISCLAIMER = "Số liệu dinh dưỡng chỉ mang tính chất ước tính tham khảo, không thay thế tư vấn y khoa."

# zoom: (x, y, w) vùng cắt trong khung 1920x1080 (tỉ lệ 16:9) rồi phóng về 1080p; None = toàn khung.
SCENES = [
    {
        "key": "intro", "en": "NutriSnap is an AI nutrition assistant that makes logging meals fast, accurate and sustainable for Vietnamese users. This is a demo of the Android app.", "card": "intro", "title": None,
        "text": "NutriSnap, trợ lý dinh dưỡng AI giúp ghi bữa ăn nhanh, chính xác và bền vững, "
                "dành cho người Việt. Đây là bản demo trên ứng dụng Android.",
    },
    {
        "key": "auth", "en": "We start by creating a new demo account. The password must be strong enough, and the session is kept in an HttpOnly cookie, so the token is never exposed to JavaScript.", "segments": ["auth"], "title": "1 · Đăng ký / Đăng nhập",
        "text": "Bắt đầu bằng việc tạo tài khoản demo mới. Mật khẩu phải đủ mạnh, "
                "và phiên đăng nhập được giữ bằng cookie HttpOnly, nên mã thông báo không lộ ra cho JavaScript.",
    },
    {
        "key": "survey", "en": "A short survey of eleven questions covers age, activity level, taste, allergies and budget. AI summarizes the answers into an eating profile to personalize suggestions.", "segments": ["survey"], "title": "2 · Khảo sát thói quen ăn uống",
        "text": "Một khảo sát ngắn gồm mười một câu hỏi về độ tuổi, mức vận động, khẩu vị, dị ứng và ngân sách. "
                "AI tổng hợp lại thành hồ sơ ăn uống để cá nhân hoá gợi ý.",
    },
    {
        "key": "goal", "en": "The goal wizard takes your height and weight, then lets you choose Lose weight, Maintain or Build muscle. The backend calculates BMR, TDEE, a calorie budget and the protein, carb and fat split. Every figure is clearly labeled as an estimate.", "segments": ["goal"], "title": "3 · Thiết lập mục tiêu",
        "text": "Trình thiết lập mục tiêu nhận chiều cao, cân nặng, rồi cho chọn Giảm cân, Duy trì hoặc Tăng cơ. "
                "Backend tính BMR, TDEE, hạn mức calo và phân bổ đạm, tinh bột, chất béo. "
                "Mọi chỉ số đều được ghi rõ là ước tính.",
    },
    {
        "key": "mealplan", "en": "From your goal and profile, NutriSnap builds a Vietnamese meal plan for today, with cooking steps and a swap button. Tap Accept all to save it, and a shopping list is generated from the plan.", "segments": ["mealplan", "shopping"], "title": "4 · Thực đơn & Danh sách đi chợ",
        "text": "Từ mục tiêu và hồ sơ, NutriSnap tạo thực đơn món Việt cho hôm nay, có cách nấu và nút đổi món. "
                "Bấm Đồng ý tất cả để lưu, và danh sách đi chợ được tạo theo thực đơn.",
    },
    {
        "key": "capture", "en": "Tap Capture on a dish in the meal plan and the app opens the phone camera. After taking the photo, we add a note and save to tick that dish. The current version uses photos as a food journal; it does not recognize dishes with AI yet.", "segments": ["capture"], "title": "5 · Chụp ảnh bữa ăn",
        "note": "Emulator không có camera thật: ảnh là cảnh giả lập của Android Emulator",
        "text": "Bấm Chụp ở một món trong thực đơn, app mở camera của điện thoại. Chụp xong, mình thêm ghi chú "
                "rồi lưu để tick món đó. Bản hiện tại dùng ảnh làm nhật ký, chưa nhận diện món bằng AI.",
    },
    {
        "key": "manual", "en": "For dishes outside the plan, we search the Vietnamese food database, for example broken rice, choose dinner and pick the dish.", "segments": ["manual"], "title": "6 · Nhập món thủ công",
        "text": "Với món ngoài thực đơn, mình tìm trong cơ sở dữ liệu món Việt, ví dụ cơm tấm, chọn bữa tối rồi chọn món.",
    },
    {
        "key": "edit", "en": "In the review step, we change the portion size and add a hidden ingredient: fish sauce dip. The backend recalculates calories and macros right away, with a reminder that the numbers are estimates. The meal is saved only after tapping Confirm.", "segments": ["edit"], "title": "7 · Sửa khẩu phần & thành phần ẩn",
        "text": "Ở bước kiểm tra, mình sửa khối lượng, thêm thành phần ẩn là nước mắm pha. "
                "Calo và macro được backend tính lại ngay, kèm dòng nhắc chỉ mang tính ước tính. "
                "Chỉ khi bấm Xác nhận, bữa ăn mới được lưu.",
    },
    {
        "key": "dashboard", "en": "The Overview screen shows calories eaten, calories remaining against the goal, three macro rings, the list of meals and tips from the weekly Coach.", "segments": ["dashboard"], "title": "8 · Dashboard hôm nay",
        "text": "Màn Tổng quan cho thấy calo đã nạp, calo còn lại so với mục tiêu, ba vòng macro, "
                "cùng danh sách bữa ăn và gợi ý của Coach tuần.",
    },
    {
        "key": "chat1", "en": "The highlight is the AI Assistant. Ask how many calories are left today, and it answers from your real data. Ask for a dinner under forty thousand dong for a student, and it suggests dishes with estimated prices.", "segments": [("scene:chat", "chat_q2")], "title": "9 · Trợ lý AI",
        "text": "Trọng tâm là Trợ lý AI. Hỏi hôm nay còn bao nhiêu calo, trợ lý đọc dữ liệu thật của mình để trả lời. "
                "Hỏi bữa tối dưới bốn mươi nghìn cho sinh viên, trợ lý gợi ý món kèm giá ước tính.",
    },
    {
        "key": "chat2", "en": "When asked to log a bowl of bun bo, the assistant only creates a draft for review. We have to tap Confirm save before the meal goes into the journal.", "segments": [("chat_q2", "chat_q3")], "title": "9 · Trợ lý AI – ghi bữa ăn",
        "text": "Khi nói ghi giúp một tô bún bò, trợ lý chỉ tạo bản nháp để kiểm tra. "
                "Mình phải bấm Xác nhận lưu thì bữa ăn mới vào nhật ký.",
    },
    {
        "key": "chat3", "en": "The assistant can also suggest a healthier alternative to broken rice with pork chop, and summarize your progress for the week.", "segments": [("chat_q3", "end:chat")], "title": "9 · Trợ lý AI – đổi món & tổng kết",
        "text": "Trợ lý còn gợi ý món thay thế lành mạnh hơn cho cơm tấm sườn, và tổng kết tiến độ trong tuần của mình.",
    },
    {
        "key": "progress", "en": "The Progress screen charts weight trends and daily calorie intake, over seven to ninety days. The weekly review summarizes days on plan, average calories and meal photos.", "segments": ["progress", "weekly"], "title": "10 · Tiến độ",
        "sample": True,
        "text": "Màn tiến độ vẽ xu hướng cân nặng cùng calo nạp vào theo ngày, có thể xem bảy đến chín mươi ngày. "
                "Nhìn lại tuần tóm tắt số ngày theo thực đơn, calo trung bình và ảnh món ăn.",
    },
    {
        "key": "habits", "en": "Habits tracks your streak of consecutive logging days, your best record, and challenges and badges.", "segments": ["habits"], "title": "11 · Thói quen & Chuỗi ngày",
        "sample": True,
        "text": "Thói quen theo dõi chuỗi ngày ghi nhật ký liên tiếp, kỷ lục và các thử thách, huy hiệu.",
    },
    {
        "key": "report", "en": "The monthly report summarizes logged days, weight change, average calories and strengths, and can be exported as an image or printed to PDF.", "segments": ["report"], "title": "12 · Báo cáo tháng",
        "sample": True,
        "text": "Báo cáo tháng tổng kết số ngày có nhật ký, biến động cân nặng, calo trung bình và điểm mạnh, "
                "có thể xuất ảnh hoặc in PDF.",
    },
    {
        "key": "extras", "en": "There is also Journey with milestones, Rewards with a garden and daily quests, and Friends who keep you on track through a connection code.", "segments": ["journey", "rewards", "friends"], "title": "13 · Hành trình, Phần thưởng, Bạn bè",
        "text": "Ngoài ra còn Hành trình với các cột mốc, Phần thưởng với vườn cây và nhiệm vụ hằng ngày, "
                "và Bạn bè đồng hành bằng mã kết nối.",
    },
    {
        "key": "outro", "en": "NutriSnap: meal logging with little effort, users always stay in control and confirm their data, and it is always clear that the numbers are only estimates. Project CSC10014, FIT, HCMUS.", "card": "outro", "title": None,
        "text": "NutriSnap: ghi bữa ăn ít tốn công, người dùng luôn kiểm soát và xác nhận dữ liệu, "
                "và luôn minh bạch rằng số liệu chỉ là ước tính. Đồ án CSC10014, FIT, HCMUS.",
    },
]
