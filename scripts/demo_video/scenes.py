"""Danh sách cảnh, tiêu đề góc màn hình và lời thuyết minh cho video demo NutriSnap.

Mỗi cảnh ánh xạ tới các đoạn "scene:<key>" ... "end:<key>" trong marks.json do record.py tạo.
Lời thuyết minh KHÔNG chứa số calo/macro: mọi con số chỉ hiển thị trên màn hình từ backend.
"""

DISCLAIMER = "Số liệu dinh dưỡng chỉ mang tính chất ước tính tham khảo, không thay thế tư vấn y khoa."

# zoom: (x, y, w) vùng cắt trong khung 1920x1080 (tỉ lệ 16:9) rồi phóng về 1080p; None = toàn khung.
SCENES = [
    {
        "key": "intro", "card": "intro", "title": None,
        "text": "NutriSnap, trợ lý dinh dưỡng AI giúp ghi bữa ăn nhanh, chính xác và bền vững, "
                "dành cho người Việt.",
    },
    {
        "key": "auth", "segments": ["auth"], "title": "1 · Đăng ký / Đăng nhập",
        "text": "Bắt đầu bằng việc tạo tài khoản demo mới. Mật khẩu phải đủ mạnh, "
                "và phiên đăng nhập được giữ bằng cookie HttpOnly, nên mã thông báo không lộ ra cho JavaScript.",
    },
    {
        "key": "survey", "segments": ["survey"], "title": "2 · Khảo sát thói quen ăn uống",
        "text": "Một khảo sát ngắn gồm mười một câu hỏi về độ tuổi, mức vận động, khẩu vị, dị ứng và ngân sách. "
                "AI tổng hợp lại thành hồ sơ ăn uống để cá nhân hoá gợi ý.",
    },
    {
        "key": "goal", "segments": ["goal"], "title": "3 · Thiết lập mục tiêu",
        "text": "Trình thiết lập mục tiêu nhận chiều cao, cân nặng, rồi cho chọn Giảm cân, Duy trì hoặc Tăng cơ. "
                "Backend tính BMR, TDEE, hạn mức calo và phân bổ đạm, tinh bột, chất béo. "
                "Mọi chỉ số đều được ghi rõ là ước tính.",
    },
    {
        "key": "mealplan", "segments": ["mealplan", "shopping"], "title": "4 · Thực đơn & Danh sách đi chợ",
        "text": "Từ mục tiêu và hồ sơ, NutriSnap tạo thực đơn món Việt cho hôm nay, có cách nấu và nút đổi món. "
                "Bấm Đồng ý tất cả để lưu, và danh sách đi chợ được tạo theo thực đơn.",
    },
    {
        "key": "capture", "segments": ["capture"], "title": "5 · Chụp ảnh bữa ăn",
        "zoom": (300, 60, 1320),
        "note": "Ảnh dùng để tick món trong thực đơn – bản web chưa nhận diện món từ ảnh bằng AI",
        "text": "Ở màn Chụp món ăn, mình chụp hoặc tải ảnh cho từng món trong thực đơn, thêm ghi chú như hơi mặn, "
                "rồi lưu để tick món đó. Lưu ý: bản hiện tại dùng ảnh làm nhật ký, chưa nhận diện món bằng AI.",
    },
    {
        "key": "manual", "segments": ["manual"], "title": "6 · Nhập món thủ công",
        "zoom": (300, 60, 1320),
        "text": "Với món ngoài thực đơn, mình tìm trong cơ sở dữ liệu món Việt, ví dụ cơm tấm, chọn bữa tối rồi chọn món.",
    },
    {
        "key": "edit", "segments": ["edit"], "title": "7 · Sửa khẩu phần & thành phần ẩn",
        "zoom": (300, 60, 1320),
        "text": "Ở bước kiểm tra, mình sửa khối lượng, thêm thành phần ẩn là nước mắm pha. "
                "Calo và macro được backend tính lại ngay, kèm dòng nhắc chỉ mang tính ước tính. "
                "Chỉ khi bấm Xác nhận, bữa ăn mới được lưu.",
    },
    {
        "key": "dashboard", "segments": ["dashboard"], "title": "8 · Dashboard hôm nay",
        "text": "Dashboard cho thấy calo đã nạp, calo còn lại so với mục tiêu, ba vòng macro, "
                "cùng danh sách bữa ăn và gợi ý của Coach tuần.",
    },
    {
        "key": "chat1", "segments": [("scene:chat", "chat_q2")], "title": "9 · Trợ lý AI",
        "zoom": (420, 240, 1500),
        "text": "Trọng tâm là Trợ lý AI. Hỏi hôm nay còn bao nhiêu calo, trợ lý đọc dữ liệu thật của mình để trả lời. "
                "Hỏi bữa tối dưới bốn mươi nghìn cho sinh viên, trợ lý gợi ý món kèm giá ước tính.",
    },
    {
        "key": "chat2", "segments": [("chat_q2", "chat_q3")], "title": "9 · Trợ lý AI – ghi bữa ăn",
        "zoom": (420, 240, 1500),
        "text": "Khi nói ghi giúp một tô bún bò, trợ lý chỉ tạo bản nháp để kiểm tra. "
                "Mình phải bấm Xác nhận lưu thì bữa ăn mới vào nhật ký.",
    },
    {
        "key": "chat3", "segments": [("chat_q3", "end:chat")], "title": "9 · Trợ lý AI – đổi món & tổng kết",
        "zoom": (420, 240, 1500),
        "text": "Trợ lý còn gợi ý món thay thế lành mạnh hơn cho cơm tấm sườn, và tổng kết tiến độ trong tuần của mình.",
    },
    {
        "key": "progress", "segments": ["progress", "weekly"], "title": "10 · Tiến độ",
        "sample": True,
        "text": "Màn tiến độ vẽ xu hướng cân nặng cùng calo nạp vào theo ngày, có thể xem bảy đến chín mươi ngày. "
                "Nhìn lại tuần tóm tắt số ngày theo thực đơn, calo trung bình và ảnh món ăn.",
    },
    {
        "key": "habits", "segments": ["habits"], "title": "11 · Thói quen & Chuỗi ngày",
        "sample": True,
        "text": "Thói quen theo dõi chuỗi ngày ghi nhật ký liên tiếp, kỷ lục và các thử thách, huy hiệu.",
    },
    {
        "key": "report", "segments": ["report"], "title": "12 · Báo cáo tháng",
        "sample": True,
        "text": "Báo cáo tháng tổng kết số ngày có nhật ký, biến động cân nặng, calo trung bình và điểm mạnh, "
                "có thể xuất ảnh hoặc in PDF.",
    },
    {
        "key": "extras", "segments": ["journey", "rewards", "friends"], "title": "13 · Hành trình, Phần thưởng, Bạn bè",
        "text": "Ngoài ra còn Hành trình với các cột mốc, Phần thưởng với vườn cây và nhiệm vụ hằng ngày, "
                "và Bạn bè đồng hành bằng mã kết nối.",
    },
    {
        "key": "outro", "card": "outro", "title": None,
        "text": "NutriSnap: ghi bữa ăn ít tốn công, người dùng luôn kiểm soát và xác nhận dữ liệu, "
                "và luôn minh bạch rằng số liệu chỉ là ước tính. Đồ án CSC10014, FIT, HCMUS.",
    },
]
