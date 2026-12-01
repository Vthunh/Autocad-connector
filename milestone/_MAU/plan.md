# Plan: <tiêu đề> (from intent.md <ngày> / spec.md <ngày>)

## Files that change

<Liệt kê đường dẫn cụ thể, đánh dấu file mới. Không viết "các file liên quan".>

## Order of work

1.
2.
3.

## Risks

<Cái gì có thể hỏng. Bước nào rủi ro nhất. Giới hạn hệ thống ngoài (rate limit, quota,
thời gian chạy). Ghi cả phương án đã cân nhắc rồi loại và lý do loại.>

## Proof

<Test nào chứng minh nó chạy, lệnh nào chạy chúng, và kết quả nào được coi là đạt.
Với UI: screenshot phải khớp mock nào.>

---

<!--
Ghi chú về mẫu này (xoá khi dùng thật):

- Sinh ra trong PLAN MODE, nơi Claude đọc được codebase mà không sửa gì.
- Đưa Claude cả intent.md và spec.md trước khi hỏi plan.
- CHẤT VẤN plan trước khi chấp nhận: thay đổi này làm hỏng gì, bước nào rủi ro nhất,
  phương án nào đã bị loại bỏ và vì sao.
- Chuẩn để dừng lặp: một kỹ sư chưa từng thấy hội thoại vẫn implement được CHỈ TỪ plan.
- Commit plan.md. Play PR review sẽ đối chiếu diff cuối cùng với chính file này.
- Implementation lệch plan thì cập nhật plan.md TRONG CÙNG COMMIT đó. Cân nhắc hook
  cưỡng chế đồng bộ.

Ví dụ đầy đủ (từ bài gốc):

# Plan: claims status self-service (from intent.md 2026-06-02)

## Files that change
portal/src/claims/StatusPanel.tsx (new), claims-api/routes/status.py,
claims-api/tests/test_status.py

## Order of work
1. Add the status endpoint behind existing auth.
2. Panel against the endpoint.
3. Wire into the portal nav.

## Risks
The claims-core API rate-limits at 50 rps; the panel must cache.

## Proof
test_status.py covers the four claim states; screenshot matches the
approved mock.
-->
