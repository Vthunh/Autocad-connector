# Intent: Claude đọc và vẽ trực tiếp trên bản vẽ AutoCAD LT đang mở

Author: vthunh (chủ repo). Status: accepted (2026-12-02).

## Problem

Làm bản vẽ kiến trúc, nội thất trong AutoCAD LT 2027, muốn nhờ Claude thì hôm nay phải tự
mô tả bản vẽ bằng lời hoặc chụp màn hình, rồi tự tay vẽ lại những gì Claude gợi ý. Claude
không biết bản vẽ đang có gì (layer, block, text, kích thước, đối tượng đang chọn) và không
vẽ được gì vào bản vẽ.

LT không có .NET, ObjectARX, VBA, và chương trình ngoài không điều khiển được LT qua COM.
Cửa duy nhất là AutoLISP (có trong LT từ 2024). Spike C00 đã chứng minh Python gửi được
LISP vào LT đang mở qua `WM_COPYDATA` (`milestone/00_spike-cau-noi/ket-qua.md`).

## Proposed outcome

Mở AutoCAD LT với một bản vẽ, rồi trong Claude Code ở repo này:

- «Bản vẽ có gì?», «Cái tôi đang chọn là gì?» — Claude trả lời từ chính bản vẽ.
- «Cho xem bản vẽ» — Claude nhìn được cửa sổ bản vẽ.
- «Vẽ …» — Claude viết **một đoạn LISP** làm trọn việc (vòng lặp, tính toán, nhiều đối
  tượng), LT chạy, Claude nhận lại kết quả gọn. Kiểu «Code Mode»: một chương trình thay vì
  hàng chục lệnh lẻ. Một lần `U` trong LT xoá trọn việc Claude vừa vẽ.

Thành công: không phải mô tả tay hay dán ảnh nữa; một việc vẽ là một lần chủ duyệt.

## Affected users and systems

- Một người dùng: chủ repo, trên máy cá nhân.
- AutoCAD LT 2027 (thư mục `lisp/` của repo được thêm vào Trusted Locations).
- Claude Code (MCP, cấu hình trong repo).
- Skill chuẩn của từng công ty (ví dụ `ZMA-ISO-Autocad` trong `vthunh-claude-kit`) dùng
  connector này, nhưng **nằm ngoài repo**.

## Constraints

- **Repo chỉ lo kết nối.** Không chứa tên layer, màu, template, block hay chuẩn của công ty
  nào. Chuẩn nằm trong skill riêng. Repo là public.
- **Nhiều bản AutoCAD.** Bản đầu nhắm LT 2027 nhưng không gắn chết: nhận diện bản qua
  `PRODUCT`/`ACADVER`; phần LISP chỉ dùng hàm có trên cả LT lẫn AutoCAD full.
- **Không mất dữ liệu:** Claude không tự lưu đè `.dwg`; mỗi lần vẽ một `U` hoàn tác trọn.
- **Không phá thao tác của chủ:** không chen vào khi chủ đang dở một lệnh, không tự bấm
  Esc huỷ lệnh của chủ.
- Không tắt SECURELOAD, không tự sửa `TRUSTEDPATHS`: việc tin thư mục nào là của chủ.
- Bản vẽ thật có thể rất lớn: mọi kết quả trả về đều có giới hạn.
- Đơn vị không mặc định là mm: connector báo đơn vị của bản vẽ, không tự giả định.
- Repo giữ **test và ghi chép** (`docs/`, `milestone/`, `scripts/check.ps1`), theo khuôn
  Sketchup-connector.

**Ngoài phạm vi:** đọc/ghi `.dwg` khi AutoCAD đóng (`accoreconsole`, DXF); hàm nghiệp vụ
kiến trúc (tường, cửa…); chuẩn công ty; AutoCAD trên Mac; Claude Desktop.

## Open questions

(Đã giải ở `spec.md`, mục «Open questions carried from intent.md».)

1. Code LISP tự do (vẽ/sửa) có phải chủ duyệt mỗi lần không? Đề xuất: có (quyền `ask`),
   như `eval_ruby` của Sketchup-connector; snippet chỉ đọc chạy không hỏi.
2. `scripts/check.ps1` tự mở LT để test, hay chủ mở sẵn một LT cho test?
3. Có cần hỗ trợ ngay AutoCAD full 2026 (máy đã cài) hay chỉ giữ đường cho sau?
