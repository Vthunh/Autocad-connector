# Spec: <tiêu đề> (từ intent.md <commit SHA hoặc ngày>)

Status: draft | accepted. Reviewed by: <product owner>. Skills in force: <tên + version>.

## Requirements

<Yêu cầu chức năng, đánh số để plan.md và REVIEW.md trỏ tới được.>

1.
2.

## Design

<Thiết kế đề xuất: thành phần nào, luồng dữ liệu, hợp đồng API, thay đổi giao diện.
Đủ chi tiết để đội kỹ thuật lập plan, không đi tới mức chọn tên biến.>

## Areas of concern

<**Mục bắt buộc.** Chỗ nào không thoả mãn được đồng thời các chính sách, chỗ nào rủi ro,
chỗ nào cần chủ sở hữu chính sách phán xử. Mỗi mục ghi rõ ai là người phải quyết.>

| # | Điều lo ngại | Chính sách liên quan | Chủ sở hữu | Kết luận |
|---|---|---|---|---|
| 1 | | | | chưa giải quyết |

## Open questions carried from intent.md

<Từng câu hỏi mở trong intent.md: đã trả lời (kèm câu trả lời) hay chuyển tiếp (kèm lý do).>

## Out of scope

<Nêu rõ để plan không phình ra.>

---

<!--
Ghi chú về mẫu này (xoá khi dùng thật):

CẢNH BÁO: bài gốc của Anthropic KHÔNG quy định định dạng spec.md — nó chỉ cho prompt
sinh ra spec. Mẫu này suy ra từ prompt đó và từ những gì các play sau đọc từ spec. Đừng
trình bày nó như mẫu chính thức của Anthropic. Chi tiết ở references/nguon-goc.md.

Cách sinh: mở phiên với skills của tổ chức đang bật, đính kèm intent.md, dùng prompt:

  Read the attached intent.md and produce a requirements and design spec for
  integrating it into our existing codebase. Apply the skills available to you so
  the plan conforms to our brand guidelines, security policies and UX standards.
  Document the spec fully as spec.md, ready to hand to the engineering team.
  Describe clearly any areas of concern, especially where you cannot satisfy
  contradicting policies.

Sau đó:
- Product owner ĐỌC spec, KHÔNG viết spec.
- Xử lý mục "Areas of concern" TRƯỚC TIÊN, với từng chủ sở hữu chính sách, TRƯỚC khi
  đội kỹ thuật nhìn thấy spec.
- Commit spec.md CẠNH intent.md. Cặp file ghi lại: đã hỏi gì, đã quyết gì.
- Chấp nhận spec là thứ khởi động plan mode.
- Ghi lại version skill đang hiệu lực — đó là bằng chứng chính sách nào đã được áp.
-->
