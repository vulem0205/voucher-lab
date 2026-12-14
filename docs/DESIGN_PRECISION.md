# Có đủ dữ liệu để đo lợi ích của một lần đổi suất?

**Phụ lục Phase 02 · 13/12/2026 · Tính toán phục vụ thiết kế**

Hai cách xếp hạng càng giống nhau thì càng ít suất được đổi. Vì vậy, ngay cả một tập đánh giá lớn cũng có thể cung cấp rất ít thông tin về việc **nên đổi suất cho ai**.

Phần này chỉ đọc [thống kê Phase 01](audit_results.json) tại `test.rows`, `test.response_rate` và `test.assignment_rate`. Không mở bản ghi, tạo split, dự đoán độ trùng thực hay tính hiệu quả chiến dịch.

## 1. Giả định để ước lượng độ nhạy

Dùng quy mô test $N=181\,669$, tỷ lệ phản hồi gộp $p\approx0{,}03521$ và tỷ lệ cờ can thiệp $e\approx0{,}52118$ làm đầu vào lập kế hoạch. Chưa biết xác suất phân nhóm gốc. Dùng $q=0{,}20$ theo [đề xuất Gate 2](RESEARCH_DESIGN.md). Gọi $r$ là tỷ lệ suất trùng trên k suất, $s=q(1-r)$. Mỗi nhóm chỉ một chính sách chọn sẽ có khoảng $ns$ dòng trong phần cuối kích thước n.

Để có mốc so sánh đơn giản, tạm giả định dòng độc lập, phân bổ với xác suất e không đổi, xác suất nền p xấp xỉ nhau trong bốn ô và danh sách cố định. Với kiểm định chuẩn hai phía 5% và power mục tiêu 80%, chênh lệch tối thiểu có thể phát hiện (MDE) xấp xỉ

$$
\mathrm{MDE}_{swap}=(z_{0.975}+z_{0.80})\sqrt{\frac{2p(1-p)}{ns\,e(1-e)}}.
$$

Hệ số 2 đến từ hai nhóm đổi suất tách biệt. Đổi sang số phản hồi trên 10.000 trường hợp đủ điều kiện bằng cách nhân với $10\,000s$. Nếu $r=1$ thì không có lượt đổi để so sánh.

## 2. Kịch bản phần cuối 70%

| Suất trùng giả định | Dòng mỗi nhóm đổi suất, xấp xỉ | MDE chênh lệch giữa hai nhóm, điểm % | MDE trên 10.000 dòng đủ điều kiện |
|---:|---:|---:|---:|
| 25% | 19.075 | 1,06 | 15,88 |
| 50% | 12.717 | 1,30 | 12,96 |
| 75% | 6.358 | 1,83 | 9,17 |
| 90% | 2.543 | 2,90 | 5,80 |

**Vì sao hai cột MDE đi ngược chiều?** Khi danh sách trùng nhiều hơn, mỗi suất đổi phải tạo khác biệt lớn hơn mới dễ phát hiện. Đồng thời, phần thay đổi chiếm tỷ trọng nhỏ hơn trong cả chiến dịch, nên ngưỡng tính trên toàn bộ lô giảm. Không thể dựa vào cột cuối để kết luận một chính sách tốt hơn hoặc thử nghiệm có đủ lực thống kê.

## 3. Vì sao đề xuất 30% V và 70% F?

Ở cùng kịch bản trùng 50%, đổi tỷ lệ giữ lại làm thay đổi độ nhạy như sau.

| V / F | Dòng V dự kiến | Dòng F dự kiến | MDE trên 10.000 dòng đủ điều kiện |
|---|---:|---:|---:|
| 40% / 60% | 72.668 | 109.001 | 14,00 |
| 30% / 70% | 54.501 | 127.168 | 12,96 |
| 20% / 80% | 36.334 | 145.335 | 12,13 |

Giữ thêm 10 điểm phần trăm cho F từ 70% lên 80% cải thiện MDE xấp xỉ 0,84 trên 10.000 nhưng lấy đi khoảng 18.167 dòng dùng để kiểm tra thiết kế và fit nuisance models. Đề xuất lấy mức giữa. Việc chia theo hồ sơ sẽ làm quy mô thực tế dao động.

Đây là xấp xỉ theo giả định, không phải power đã đo. Liên hệ trong cụm, rủi ro nền khác nhau, điểm hòa, tầng ẩn và tỷ lệ đổi suất thực có thể làm thay đổi đáng kể con số. MDE cũng khác ngưỡng kinh doanh đáng triển khai. Không dùng kết quả F để chỉnh lại ngân sách hay tỷ lệ chia.

## 4. Tái lập từ thư mục gốc

Đoạn Python chuẩn dưới đây chỉ đọc JSON tổng hợp. Các giá trị đầu vào và các mức trùng được giữ cố định để so sánh phương án.

```python
import json
from math import sqrt
from pathlib import Path
from statistics import NormalDist

test = json.loads(Path("docs/audit_results.json").read_text(encoding="utf-8"))["test"]
p, e = test["response_rate"], test["assignment_rate"]
z = NormalDist().inv_cdf(0.975) + NormalDist().inv_cdf(0.80)
for share in (0.6, 0.7, 0.8):
    n = round(test["rows"] * share)
    for overlap in (0.25, 0.50, 0.75, 0.90):
        s = 0.20 * (1 - overlap)
        swap = z * sqrt(2 * p * (1 - p) / (n * s * e * (1 - e)))
        print(share, overlap, test["rows"] - n, n, round(n * s),
              round(100 * swap, 2), round(10_000 * s * swap, 2))
```
