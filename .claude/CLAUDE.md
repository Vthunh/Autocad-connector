# Quy trình làm việc (AI-native SDLC, bản rút gọn)

Lý thuyết ở skill `claude-sdlc-by-anthropic`. File này chỉ nói **ở repo này làm ra sao**.
Chép từ Sketchup-connector: repo một người, hai thành phần (`mcp/` Python, `lisp/` AutoLISP), chạy
trên máy cá nhân: không có agent planner/reviewer/simplifier, không có hook, không có GitHub CI.

## Đọc gì trước

1. `CLAUDE.md` ở root — lệnh, convention, kiến trúc.
2. `milestone/ROADMAP.md` — change nào đang mở, ở giai đoạn nào.

## Luật cứng

1. Không implement khi chưa có `plan.md` được chủ chấp nhận.
2. Mỗi giai đoạn kết thúc bằng artifact commit vào git.
3. Chạy `scripts\check.ps1` và **dán output thật** trước khi báo xong. Thứ chỉ kiểm được bằng tay
   trong AutoCAD thì ghi vào `docs/nghiem-thu.md`, mục nào chưa có bằng chứng ghi rõ «chưa có bằng chứng».
4. Sửa bug thì sửa code, không sửa test. Viết test fail trước, xác nhận fail đúng lý do.
5. Agent không tự duyệt code mình viết: chủ duyệt trước khi merge.
6. **Agent không phát hành**: không tăng `cc:*version*`, không tạo tag, không push khi chủ chưa bảo.
7. Implementation lệch plan → sửa `plan.md` trong cùng commit.
8. Không chạy test trên AutoCAD của chủ: tầng 2 chỉ chạy qua `check.ps1` trên LT nó tự mở.

## Vòng đời một change

| Loại change | Artifact cần | Cổng người |
|---|---|---|
| **Lớn**: đổi giao thức job/kết quả, thêm tool **sửa** bản vẽ, đổi cách cài | `intent.md` → `spec.md` → `plan.md` | duyệt intent, giải quyết «Areas of concern» trong spec, chấp nhận plan |
| **Nhỏ**: thêm hàm/tool chỉ đọc, snippet, sửa bug, đổi chữ | `plan.md` | chấp nhận plan |

Sau khi code: `scripts\check.ps1` xanh → nghiệm thu tay trong AutoCAD nếu change chạm LISP → chủ
duyệt diff → merge. Báo cáo ở mỗi mắt xích, không im lặng chạy hết chuỗi.

## `milestone/`

```
milestone/
├── ROADMAP.md         # bảng tổng, append-only
├── _MAU/              # khuôn mẫu intent / spec / plan
└── NN_ten-khong-dau/  # mỗi change một thư mục; đã cấp số thì không đổi
```

Commit message gắn số change: `feat(C01): ...`, `plan(C01): ...`, `docs(C01): ...`.
