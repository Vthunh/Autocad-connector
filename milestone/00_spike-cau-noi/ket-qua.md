# Spike C00: cầu nối Python → AutoCAD LT 2027 qua `WM_COPYDATA`

Ngày 2026-12-02. Bản thử ném đi, code ở `spike/` (chỉ để đọc lại, không phải mã sản phẩm).
Máy: Windows 11, AutoCAD LT 2027 bản TRIAL, một cửa sổ, `Drawing1.dwg` trống.

## Cách thử

`spike/send.py` tìm cửa sổ top-level của `acadlt.exe` (EnumWindows + đường dẫn exe), gửi
chuỗi kết thúc `\n` bằng `SendMessageW(WM_COPYDATA)`, `dwData = 1`, chuỗi UTF-16 có `\0`.
LISP ghi kết quả ra file, Python chờ file (100 ms × 50).

## Kết quả

| # | Thử | Kết quả |
|---|---|---|
| 1 | Biểu thức LISP gõ thẳng, ghi `PRODUCT`, `ACADVER`, `DWGNAME`, `INSUNITS` | chạy: `AutoCAD LT`, `26.0s (LMS Tech)`, `Drawing1.dwg`, `INSUNITS = 1` (**inch**: Drawing1 mặc định không phải mm) |
| 2 | `(load "job.lsp")` từ thư mục tạm | **SECURELOAD (=1) chặn** bằng hộp thoại «Security - Unsigned Executable File» (lớp `#32770`, owner là cửa sổ chính) |
| 3 | Gửi thêm biểu thức trong lúc hộp thoại còn mở | `SendMessage` trả 1, **không chạy ngay** mà xếp hàng; chạy sau khi chủ bấm «Load Once» |
| 4 | `job.lsp` (sau Load Once): `entmakex` LWPOLYLINE, `vla-AddCircle`, `vla-AddText` trong `vla-StartUndoMark`/`EndUndoMark` | 3 đối tượng; `vl-load-com` và `vla-*` chạy trên LT |
| 5 | Chữ `Phòng ngủ 4x6` trong `job.lsp` UTF-8, đọc lại bằng `(open f "w" "utf8")` | đúng từng byte UTF-8 |
| 6 | `(command "_.U")` một lần | còn 0 đối tượng: **một U xoá trọn** nhóm undo |
| 7 | Python đọc file kết quả ngay khi file xuất hiện | **đọc trúng file rỗng** một lần: LISP `open` tạo file trước khi ghi xong |

`TRUSTEDPATHS` lúc thử: rỗng. `CMDACTIVE` lúc rảnh: 0.

### Đo thêm sau khi rà spec (cùng ngày, `spike/midcmd.py`, `spike/shot.py`)

| # | Thử | Kết quả |
|---|---|---|
| 8 | Gửi `_.LINE` + 2 điểm (LINE chờ điểm thứ 3), rồi gửi biểu thức LISP | LISP **vẫn chạy** (transparent), đọc được `CMDACTIVE = 1`, `CMDNAMES = LINE` |
| 9 | Gửi biểu thức LISP lần hai, vẫn giữa LINE | vẫn `LINE`: **biểu thức + `\n` không ngắt lệnh** của chủ |
| 10 | Gửi `\n` | LINE kết thúc, `CMDACTIVE = 0` |
| 11 | `PrintWindow` (cờ 0 và `PW_RENDERFULLCONTENT`) khi LT **thu nhỏ** | ảnh 160×28 px (thanh tiêu đề): không chụp được bản vẽ |

## Rút ra cho thiết kế

1. Cầu nối A dùng được trên LT 2027. Không cần cài gì vào LT ngoài một thư mục tin cậy.
2. Không `load` file job từ thư mục không tin cậy: SECURELOAD chặn bằng hộp thoại.
3. Python phải tự dò hộp thoại đang mở của LT (cửa sổ có owner là cửa sổ chính), vì lệnh
   gửi vào lúc đó vẫn «thành công» nhưng chỉ xếp hàng.
4. Lệnh xếp hàng sẽ chạy **muộn**: hết thời hạn chờ mà không huỷ job thì có thể vẽ hai lần.
5. LISP ghi kết quả ra file tạm rồi đổi tên.

## Chưa thử

- Chủ đang gõ dở chữ ở dòng lệnh (`CMDACTIVE = 0` nhưng chuỗi bị nối vào), đang kéo grip,
  đang quét chọn, đang trong trình sửa MTEXT.
- `PrintWindow` khi LT hiện bình thường / bị cửa sổ khác che (đen hay ra hình).
- Nhiều cửa sổ LT, nhiều bản vẽ trong một cửa sổ.
- Độ dài chuỗi tối đa qua `WM_COPYDATA`; `read` một khối code dài.
- Thời gian một lượt đi-về (chưa đo, cần 3 lượt bỏ lượt đầu).
- AutoCAD full (máy có AutoCAD 2026).
