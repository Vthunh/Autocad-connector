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

## Đo cho plan C01 (2026-12-02, `spike/meas.py`, `spike/m8.py`)

LT 2027 TRIAL, `Drawing1` thử. Thời gian: 3 lượt, bỏ lượt đầu.

| # | Đo | Kết quả | Quyết định |
|---|---|---|---|
| M1 | `(load` file 5 KB ở thư mục tin cậy`)` + job, đi-về | trung vị 30 ms (29–44); đợt hai 62 ms (21–67) | giữ **nạp lại mỗi lần** |
| M2 | `PrintWindow` khi LT bị VS Code che | cờ `PW_RENDERFULLCONTENT` (2): **ra hình bản vẽ** (cả đường đang chọn); cờ 0: vùng vẽ trống | `screen.py` dùng cờ 2; thu nhỏ → `MINIMIZED` |
| M3 | chủ gõ dở `LI` (không Enter), Claude gửi job | autocomplete thành lệnh **`LIST`**, job chạy với `CMDACTIVE = 1` | rủi ro đã biết: gõ dở `E` + đang chọn có thể thành `ERASE` (một `U` lấy lại). Ghi vào mô tả `run_lisp` và `docs/testing.md` |
| M4 | `(alert)` đang mở | `IsWindowEnabled(main) = 0`; hộp thoại `#32770` «AutoCAD LT Message» có owner = main; palette `HwndWrapper` luôn có, tiêu đề rỗng | `busy_dialog` dựa vào `IsWindowEnabled` |
| M5 | `read` job: comment `;`, `;` trong chuỗi, `\"` `\`, tiếng Việt, 2 000 dòng | **đạt hết** (`open … "r" "utf8"`, ghép `"\n"`, `(read (strcat "(progn\n" s "\n)"))`) | không cần lọc comment phía Python |
| M6a | job lỗi ngay, trong `StartUndoMark/EndUndoMark` + `_.U` | LINE chủ vẽ trước **còn nguyên** | không cần thay đổi «mồi» |
| M6b | lỗi sau 1 `entmakex` | trở về như cũ | — |
| M6c | lỗi sau `(command …)` trong `vl-catch-all-apply` | **lỗi bị nuốt** (trả `nil`); `command` bỏ dở → phần code sau bị **bỏ qua im lặng** | `cc:run` dùng **`*error*`** thay `vl-catch-all-apply`; trong `*error*`: `vla-EndUndoMark`, `(command-s "_.U")`. Đã đo 4 ca: lỗi ngay / sau entmake / sau `command` xong → giữ nguyên LINE của chủ; thành công → một `U` xoá trọn |
| M6c' | code bỏ dở lệnh (`(command "_.LINE" "0,0")`) dưới `*error*` | LISP **treo chờ người nhập**, job sau bị từ chối tới khi lệnh kết thúc | mô tả `run_lisp`: kết thúc lệnh đủ tham số, ưu tiên `command-s` / `entmake` / `vla-` |
| M7 | chủ chọn 1 đối tượng, job `(ssget "_I")` | 1 (lặp lại vẫn 1) | — |
| M7b | `sssetfirst` ở job A, `ssget "_I"` ở job B | 1 | test dùng cách này |
| M8 | `acadlt.exe /nologo /t acadltiso.dwt` → LISP chạy được | 6,1 / 6,7 / 6,9 s; không hộp thoại chặn (tab Start có); `INSUNITS = 4` | `check.ps1` chờ tối đa 120 s |
| M8b | `(command "_.QUIT" "_Y")` | tắt không hỏi, 5,8 / 3,3 / 3,5 s, exit 0 | `check.ps1` dùng QUIT; quá 30 s mới `Stop-Process` |
