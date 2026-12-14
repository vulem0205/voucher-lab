# Có nên thay cách chọn người nhận voucher?

[Trang chính](../README.md) · [Demo chạy ngoại tuyến](phase06/VoucherLab.html) · [Phương pháp](METHODS.md) · [Đối chiếu bằng SQL](../sql/voucher_audit.sql)

**Giữ R làm mốc so sánh. Chỉ cân nhắc thay bằng U sau một thử nghiệm mới.** Đây là đề xuất từ một nghiên cứu độc lập trên mẫu Lazada. R là quy tắc đối chứng do nghiên cứu đặt ra. Chưa có thông tin về chính sách thực tế của bất kỳ ví điện tử nào.

## Cùng 25.435 suất, điều gì thực sự thay đổi?

R ưu tiên hồ sơ có xác suất phản hồi dự báo cao ở nhánh can thiệp. U dùng chung dự báo đó nhưng trừ đi xác suất phản hồi dự báo ở đối chứng. Trong tổng số 127.177 dòng đánh giá, hai danh sách cùng chọn **16.583** dòng. Còn **8.852 suất** chuyển từ nhóm chỉ R chọn sang nhóm chỉ U chọn. Một lần chuyển làm hai dòng đổi trạng thái.

| Nhóm | Đối chứng | Có cờ can thiệp | Chênh lệch |
| --- | ---: | ---: | ---: |
| Chỉ U chọn | 2,800% | 3,542% | +0,742 điểm phần trăm |
| Chỉ R chọn | 12,079% | 12,138% | +0,059 điểm phần trăm |

Nếu chỉ xem nhóm có cờ can thiệp, 12,138% trông hấp dẫn hơn 3,542%. Cột đối chứng làm thay đổi cách đọc vì nhóm chỉ R chọn cũng có tỷ lệ nền quan sát cao. Nhu cầu sẵn có hoặc cách mẫu được chọn đều có thể đóng góp. Chưa biết mỗi cá nhân sẽ phản ứng ra sao nếu phân khác đi.

[Đối chiếu từ số đếm](phase05/summary.json) cho **+4,75 phản hồi trên 10.000 dòng đủ điều kiện**, khoảng mô tả 95% **[−5,78 đến +14,81]**. Quy về 10.000 suất đổi, điểm ước lượng là +68,31. Dùng mẫu số đầu khi nói về toàn chiến dịch. Khoảng chứa 0 chưa cho phép kết luận hai quy tắc tương đương.

## Hai quyết định khác nhau

![Sáu phép so sánh theo từng mốc đối chiếu](phase05/figures/comparators.png)

Ở độ phủ 20%, cả sáu khoảng U trừ ngẫu nhiên nằm trên 0, trong khi cả sáu khoảng U trừ R đều chứa 0. Sáu cách tính dùng chung mẫu đánh giá. Một đội đang phân ngẫu nhiên có lý do để thử xếp hạng. Đội đang dùng R cần bằng chứng riêng nếu muốn chuyển sang U.

## Tăng số suất có đáng tiền?

Giả định mỗi phản hồi tăng thêm đáng giá một đơn vị và một suất tốn 0,005 đơn vị. Theo DR dùng tỷ lệ phân nhóm chung, ròng U so với không phân là **+12,52 [−1,13 đến +25,65]** trên 10.000 dòng ở 20%. Khi số suất tăng gấp đôi, điểm ước lượng ròng còn **+11,54**. Giá trị tăng thêm chưa bù chi phí phần mở rộng theo kịch bản này. Dữ liệu chưa cho biết ngân sách tối ưu hoặc lợi nhuận thật.

## Thử nghiệm đề xuất

Ở một chiến dịch mới, ghép mỗi trường hợp chỉ U chọn với một trường hợp chỉ R chọn. Khi các cặp độc lập, bốc thăm trong mỗi cặp để giao đúng một suất. Đo **tổng phản hồi của hai thành viên**. Chỉ đo người nhận sẽ bỏ qua phản hồi nền của người còn lại.

Trước khi chạy, cần chốt đơn vị phân nhóm, cửa sổ phản hồi, mức cải thiện nhỏ nhất đáng đầu tư, cỡ mẫu và điều kiện dừng. Tách log phân nhóm, tiếp xúc, sử dụng ưu đãi. Theo dõi chi phí thực, khiếu nại và dịch chuyển giữa merchant. Nếu có ảnh hưởng chéo giữa các cặp, phải xem xét thiết kế theo cụm. Đây là đề xuất chưa triển khai.

[Đọc thiết kế gốc](RESEARCH_DESIGN.md) · [Các giả thuyết hành vi](BEHAVIORAL_HYPOTHESES.md) · [Giới hạn dữ liệu](DATA_AUDIT_REPORT.md)
