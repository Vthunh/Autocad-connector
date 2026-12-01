# Intent: <tiêu đề ngắn, bằng lời của người đề xuất>

Author: <tên, bộ phận>. Status: draft | accepted | closed.

## Problem

<Hôm nay không làm được gì. Ai bị ảnh hưởng. Đo được bằng gì nếu có.>

## Proposed outcome

<Tốt hơn thì trông ra sao, mô tả từ phía người dùng.>

## Affected users and systems

<Vai trò nào, đội nào, service/API nào.>

## Constraints

<Ràng buộc bắt buộc: dữ liệu, xác thực, quy định, deadline. Ghi cả cái gì ngoài phạm vi.>

## Open questions

<Câu chưa trả lời được. Không tự đoán — để mở, giai đoạn Design sẽ giải hoặc chuyển tiếp.>

---

<!--
Ghi chú về mẫu này (xoá khi dùng thật):

- Viết bằng ngôn ngữ của người đề xuất. KHÔNG cần ngôn ngữ trang trọng, KHÔNG cần thuật
  ngữ kỹ thuật.
- Người đề xuất brainstorm với Claude tới khi ý tưởng đủ cụ thể (phạm vi, người dùng,
  ràng buộc, thế nào là thành công), rồi mới nhờ Claude viết ra file này.
- Người đề xuất ĐỌC LẠI và sửa chỗ Claude hiểu sai, TRƯỚC khi commit.
- Commit vào intent home (thường là thư mục `intent/` trong repo sản phẩm). Tác giả và
  timestamp trong git chính là bằng chứng.
- Cùng mẫu này dùng cho intent do agent giám sát sinh ra ở Giai đoạn 6: "Problem" là bất
  thường kèm bằng chứng, "Affected systems" là service bị ảnh hưởng.

Ví dụ đầy đủ (từ bài gốc):

# Intent: claims status self-service
Author: J. Ortiz (claims operations). Status: draft.

## Problem
Customers phone the contact center to ask where their claim is.
Handlers spend roughly a third of call time on status-only queries.

## Proposed outcome
Customers see claim status, next step and expected date in the portal.

## Affected users and systems
Claims handlers, portal team, claims-core API.

## Constraints
No new PII in the portal session. Existing authentication only.

## Open questions
Do third-party loss adjusters need access too?
-->
