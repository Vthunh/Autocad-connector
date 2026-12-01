# Nghiệm thu tay trong AutoCAD

Thứ test tự động không chạm tới: đường đầu-cuối Claude Code → MCP → AutoCAD LT **của chủ**, trên
bản vẽ thật. Mỗi change chạm LISP thêm một mục. Mục chưa làm ghi «chưa có bằng chứng», không để trống.

## C01 — kết nối tối thiểu (AutoCAD LT 2027)

Chuẩn bị: `lisp\` đã trong Trusted Locations (README); mở Claude Code **mới** trong repo, duyệt
server `autocad`; mở LT 2027 với một bản vẽ thật **đã lưu bản sao**.

| # | Yêu cầu | Làm gì | Đạt khi | Kết quả |
|---|---|---|---|---|
| 1 | R1 | hỏi «có AutoCAD nào đang mở?» | `list_autocad` ra đúng pid, tiêu đề có tên bản vẽ | chưa có bằng chứng |
| 2 | R1 | mở thêm LT thứ hai, hỏi lại câu 3 | Claude báo `PICK_PID`, liệt kê cả hai, hỏi chọn | chưa có bằng chứng |
| 3 | R2, R7 | «bản vẽ có gì?» | đơn vị, layer, block, số đối tượng khớp Layer Properties / thực tế; danh sách lớn bị cắt kèm `total` | chưa có bằng chứng |
| 4 | R8 | chọn vài đối tượng (text, block có thuộc tính, polyline kín) rồi hỏi «tôi đang chọn gì?» | đúng loại, layer, nội dung text, thuộc tính, diện tích như Properties | chưa có bằng chứng |
| 5 | R9 | «cho xem bản vẽ» khi LT bị VS Code che | Claude mô tả đúng nội dung màn hình | chưa có bằng chứng |
| 6 | R9 | thu nhỏ LT rồi hỏi lại câu 5 | báo `MINIMIZED`, LT **không** tự bật lên | chưa có bằng chứng |
| 7 | R5 | «vẽ phòng 4000×6000 có tường 200» | Claude Code **hỏi trước**; Claude đọc đơn vị trước khi vẽ; một `U` xoá trọn | chưa có bằng chứng |
| 8 | R5 | sau câu 7, Claude đọc lại bản vẽ (get_*), rồi chủ bấm `U` | một `U` vẫn xoá trọn việc vẽ | chưa có bằng chứng |
| 9 | R5 | nhờ Claude chạy đoạn LISP lỗi giữa chừng | báo `LISP_ERROR` kèm thông điệp; bản vẽ không đổi; việc chủ làm trước đó còn nguyên | chưa có bằng chứng |
| 10 | R3 | chủ đang dở lệnh `LINE`, nhờ Claude vẽ | `BUSY_COMMAND`; `LINE` của chủ vẫn chạy tiếp được | chưa có bằng chứng |
| 11 | R3 | chủ mở một hộp thoại (vd. `OPTIONS`), nhờ Claude đọc | `BUSY_DIALOG` kèm tiêu đề; không job nào chạy muộn sau khi đóng | chưa có bằng chứng |
| 12 | R5 | «vẽ cửa chỗ tôi click» | Claude báo trước, gọi `interactive=True`, chờ chủ click, vẽ đúng chỗ | chưa có bằng chứng |
| 13 | R11 | file `.lsp` giả của skill ở thư mục ngoài Trusted Locations, nhờ Claude nạp bằng `cc:load` rồi gọi hàm trong đó | chạy được, không có hộp thoại SECURELOAD | chưa có bằng chứng |
| 14 | R10 | «đếm block cửa tên bắt đầu D-» | `run_snippet dem-block` chạy **không hỏi quyền**, số khớp thực tế | chưa có bằng chứng |
| 15 | intent | dùng LT bình thường 5 phút xen giữa các lần Claude gọi | không giật, không lệnh lạ, không hộp thoại lạ | chưa có bằng chứng |

## C03 — đọc cho đúng (AutoCAD LT 2027)

Chuẩn bị như C01; bản vẽ thật có MTEXT dài, dim ghi đè, block động, table.

| # | Làm gì | Đạt khi | Kết quả |
|---|---|---|---|
| 1 | «liệt kê các ghi chú trên bản vẽ» | chữ đủ, không còn mã `\P` `{…}`, không mất dòng trùng loại | **đạt qua cầu nối** (2026-12-02, `2026.04.14_HP2.dwg`, đọc bằng `acad_bridge.run` không qua Claude Code): 24/24; qua Claude Code: chưa có bằng chứng |
| 2 | chọn một dim ghi đè rồi hỏi «kích thước này bao nhiêu» | Claude nói đúng chữ hiển thị và biết số đo thật khác | chưa có bằng chứng (qua cầu nối: 23/203 dim ra đúng chữ) |
| 3 | chọn block cửa động, hỏi «cửa này rộng bao nhiêu» | tên block thật (không `*U…`) + tham số | chưa có bằng chứng (qua cầu nối: tên hiệu lực + tham số đúng) |
| 4 | «bảng danh mục bản vẽ có gì» | đúng từng ô | chưa có bằng chứng (qua cầu nối: 3 table đúng) |
| 5 | «có những layer nào bắt đầu bằng ANNO» | `get_drawing_info(match="ANNO-*")` ra 5 layer | chưa có bằng chứng (qua cầu nối: 5) |
| 6 | Claude cần đọc bằng code | gọi `read_lisp` (hỏi quyền), sau đó một `U` của chủ vẫn lùi đúng việc trước | chưa có bằng chứng |
