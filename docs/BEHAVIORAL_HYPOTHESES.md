# Điều gì có thể nằm sau một phản hồi?

**Phụ lục Phase 02 · 13/12/2026 · Giả thuyết nghiên cứu, chưa phải kết quả Lazada**

Một người phản hồi sau khi được phân voucher có thể đã định phản hồi từ trước. Cũng có thể thông báo khiến họ nhớ đến dịch vụ, ưu đãi làm thay đổi quyết định, hoặc họ chỉ thực hiện hành động sớm hơn. Với một cờ can thiệp và một nhãn nhị phân, những câu chuyện này có thể để lại cùng một dấu vết.

[Thiết kế chính](RESEARCH_DESIGN.md) đánh giá việc đổi danh sách. Phụ lục này xác định lời giải thích nào có thể thu hẹp bằng dữ liệu hiện có và lời giải thích nào cần một thí nghiệm khác. Mọi phân tích bổ sung dưới đây trên Lazada chỉ có tính khám phá, giới hạn ở train và V sau khi được duyệt, không dùng F để tìm nhóm thú vị.

## 1. Một con số trung bình có thể che khuất hai phản ứng trái chiều

Giả sử có thể nhận diện hai tỷ lệ phản hồi tiềm năng $p_1=P(Y(1)=1)$ và $p_0=P(Y(0)=1)$. Với nhãn nhị phân, có bốn khả năng về mặt toán học.

| Không phân | Có phân | Cách đọc |
|---:|---:|---|
| 0 | 0 | Cả hai tình huống đều không ghi nhận phản hồi |
| 0 | 1 | Chỉ phản hồi khi được phân |
| 1 | 0 | Chỉ phản hồi khi không được phân |
| 1 | 1 | Cả hai tình huống đều ghi nhận phản hồi |

Gọi $b$ là tỷ lệ thuộc hàng thứ hai và $h$ là tỷ lệ thuộc hàng thứ ba. Khi đó $ATE=b-h$. Một mức tăng trung bình có thể cùng tồn tại với việc một bộ phận giảm phản hồi. Ngay cả khi biết chính xác hai tỷ lệ biên, thường chỉ có thể đặt giới hạn

$$
\max(0,p_1-p_0)\le b\le\min(p_1,1-p_0),\qquad
\max(0,p_0-p_1)\le h\le\min(p_0,1-p_1).
$$

Đây là giới hạn xác suất của giao hai sự kiện. Chỉ thấy một trong hai kết quả ở mỗi dòng nên không thể gắn một trong bốn nhãn cho từng người. Giả định không ai giảm phản hồi sẽ ép $h=0$ và cần chứng cứ riêng. Xem [Huang và cộng sự](https://pmc.ncbi.nlm.nih.gov/articles/PMC6895397/) về nhận diện từng phần.

Giảm xác suất của một nhãn ẩn danh cũng chưa chứng minh khách hàng bị thiệt hại. Không lấy hai tỷ lệ thô trong audit thay cho $p_1,p_0$ khi chưa đủ điều kiện nhận diện.

## 2. Bốn câu hỏi có thể khảo sát bằng dữ liệu hiện có

| Câu hỏi | Phép kiểm tra đã đề xuất trên V | Điều sẽ làm thay đổi cách giải thích |
|---|---|---|
| **Xếp hạng theo khả năng phản hồi có bỏ qua dư địa tăng?** | Chia V thành 5 nhóm theo điểm phản hồi nền $\hat m^{train}_0$. Trong từng nhóm báo số mẫu, hai tỷ lệ quan sát và chênh lệch. Kiểm tra U và R phân bao nhiêu suất vào mỗi nhóm. | Về toán học $\tau(x)\le 1-m_0(x)$. Trần này có thể rất lỏng khi phản hồi hiếm. Nếu hai danh sách gần trùng nhau, chưa có lợi ích phân bổ rõ ràng từ cách xếp hạng khác. |
| **Lợi thế đến từ nhóm được thêm hay nhóm bị bỏ?** | Đọc riêng chênh lệch ở A và B cùng mốc none. Giữ cả bốn ô A/B × Z và độ bất định. | U có thể hơn R vì tránh nhóm có chênh lệch âm dù nhóm mới không cho thấy mức tăng. Hướng tiếp theo có thể là giảm số suất thay vì phát đủ. Chưa thể gọi chênh lệch âm là phản kháng. |
| **Mô hình có đang lặp lại thói quen phân bổ cũ?** | Fit một mô hình logistic dự đoán $Z$ chỉ trên train đã cách ly. Chia V thành 5 nhóm theo điểm này. So tỷ lệ được U/R chọn, tỷ lệ đổi suất và chênh lệch theo nhánh. | Nếu khác biệt tập trung ở đuôi ít hỗ trợ, ưu tiên kiểm tra ngoại suy. Điểm phản ánh hành vi của hệ thống cũ, không đo mức yêu thích voucher hay nhu cầu cá nhân. |
| **Chênh lệch có thể xuất phát từ cơ cấu nhóm?** | So chênh lệch thô với chênh lệch chuẩn hóa theo ba cấu hình `f43, f44` đã thấy trong audit. Tính riêng phần do tỷ trọng và phần trong nhóm. | Nếu thay đổi lớn hoặc đảo dấu, tính nhạy với cơ cấu mẫu quan trọng hơn một câu chuyện tâm lý. Hai biến này chưa phải tầng thiết kế được xác nhận. |

Hai phép chia 5 nhóm dùng thứ tự điểm tăng dần, cùng quy tắc phá hòa với thiết kế chính. Nếu điểm hòa, báo mức trùng và không suy diễn ranh giới tự nhiên. Không chọn nhóm tốt nhất để công bố như giả thuyết xác nhận. Không dùng điểm học từ chính sách cũ làm propensity của thí nghiệm.

### Tách thay đổi cơ cấu khỏi thay đổi trong nhóm

Với nhóm $j$ xác định bởi cặp mã, đặt $w_{zj}=P(j\mid Z=z)$ và $r_{zj}=E[Y\mid Z=z,j]$. Dùng trung bình hai trọng số $\bar w_j$ và trung bình hai tỷ lệ $\bar r_j$. Khi mỗi nhóm có cả hai nhánh,

$$
\bar Y_1-\bar Y_0 =
\underbrace{\sum_j\bar w_j(r_{1j}-r_{0j})}_{\text{chênh lệch trong nhóm}}
+\underbrace{\sum_j(w_{1j}-w_{0j})\bar r_j}_{\text{chênh lệch do cơ cấu}}.
$$

Đây là phân rã đại số, không cần gán tên cho `f43` hay `f44`. Nếu xuất hiện cấu hình khác, giữ và báo cấu hình thực. Nếu thiếu nhánh, báo không đủ hỗ trợ. Chuẩn hóa không tự khắc phục được sai lệch chọn mẫu hoặc việc đo sau can thiệp.

## 3. Những cơ chế cần dữ liệu hoặc thử nghiệm mới

Các nghiên cứu được dẫn dưới đây thuộc bối cảnh khác. Chúng giúp đặt câu hỏi cho sản phẩm fintech. Chưa có bằng chứng chúng giải thích phản hồi trong Lazada.

| Góc nhìn | Hai cách giải thích cùng một quan sát | Cách phân biệt trong một nghiên cứu tương lai |
|---|---|---|
| Chú ý và trí nhớ | Thông báo gợi nhớ nhu cầu đã có, hoặc lợi ích kinh tế mới làm thay đổi hành động | So không liên hệ, nhắc trung tính và nhắc kèm ưu đãi. Đo cả tác động lên người được phân nhưng không cần điều kiện đã mở tin. [Sahni và cộng sự](https://pubsonline.informs.org/doi/10.1287/mnsc.2016.2450) nghiên cứu hiệu ứng vượt ngoài đổi mã trong thí nghiệm email trên nền tảng vé. |
| Quyền tự chủ và ma sát | Điều kiện nhận ưu đãi gây phản cảm, hoặc chỉ tốn thêm thao tác | Giữ giá trị ưu đãi cố định, thay độc lập số bước và ngôn ngữ cho phép lựa chọn. Đo tỷ lệ bỏ dở từng bước, từ chối nhận tin và cảm nhận bị ép. [Bertini & Aydinli](https://research.vu.nl/ws/portalfiles/portal/229570148/Consumer_Reactance_to_Promotional_Favors.pdf) nghiên cứu ưu đãi đòi hỏi hành động phi tiền tệ. |
| Thời điểm và hình thành kỳ vọng | Tạo thêm nhu cầu, kéo hành động tương lai về sớm, hoặc dạy người dùng chờ khuyến mãi | Đo cả chuỗi phản hồi tích lũy trong và sau chiến dịch, duy trì nhóm đối chứng qua nhiều chu kỳ. So thời gian đến hành động tiếp theo ở giá thường. [Zhang và cộng sự](https://pubsonline.informs.org/doi/10.1287/mnsc.2019.3316) ghi nhận hành vi chiến lược sau chiến dịch Alibaba. |
| Kinh tế thanh toán | Tăng số lần thanh toán qua một ví, hoặc người dùng chuyển từ một kênh khác | Đo tổng hành động theo merchant và phương thức khi đủ quyền. Nếu chỉ thấy một ví, giới hạn kết luận ở kênh đó. [Agarwal và cộng sự](https://www.chicagofed.org/-/media/publications/working-papers/2010/wp2010-19-pdf.pdf) nghiên cứu thay thế giữa thẻ trong bối cảnh cashback tại Mỹ. |
| Merchant và thị trường hai phía | Một merchant tăng phản hồi nhờ mở rộng thị trường, hoặc hút khách từ merchant khác | Đo tổng ngành hàng, dịch chuyển giữa merchant và tồn kho. Nếu có ảnh hưởng chéo, cân nhắc randomization theo cụm thị trường hoặc mức phủ ưu đãi. |
| Tần suất và sự mệt mỏi | Phản hồi thấp vì ít nhu cầu, hoặc vì bị liên hệ quá dày | Randomize giới hạn tần suất với nhóm duy trì ít liên hệ. Ghi cả opt-out, khiếu nại và quay lại sau chiến dịch, bên cạnh phản hồi ngắn hạn. |
| Công bằng và vòng lặp dữ liệu | Nhóm ít được chọn do uplift thấp, hoặc do lịch sử ít thử nghiệm ở nhóm đó nên mô hình thiếu thông tin | Đo mức được tiếp cận và độ bất định theo các nhóm hợp lệ đã được phê duyệt. Cân nhắc phân bổ khám phá có kiểm soát. Không suy ra thuộc tính nhạy cảm từ feature ẩn danh. |
| Tài chính và phúc lợi | Nhãn tăng nhưng chi phí trợ giá tăng nhanh hơn, hoặc người dùng thực hiện giao dịch ít giá trị hay dễ hủy | Đo chi phí thực trả, hoàn hủy, biên đóng góp, khiếu nại và chỉ số trải nghiệm. Nếu chỉ có binary response, trình bày kịch bản hòa vốn có điều kiện. |

## 4. Thí nghiệm đáng ưu tiên nếu có dữ liệu sản phẩm

**Một lời nhắc rẻ hơn có đạt phần lớn lợi ích của voucher không?** Đây là đề xuất thí nghiệm tương lai. Không có ba nhánh này trong các file hiện tại.

| Nhánh | Trải nghiệm | So sánh cần đọc |
|---|---|---|
| C | Không liên hệ trong chiến dịch | Mốc hành vi nền |
| M | Lời nhắc trung tính, không có voucher | M trừ C đo tác động của gói nhắc |
| MV | Cùng kênh, thời điểm và bố cục, có thêm voucher | MV trừ M đo phần tăng khi thêm ưu đãi và thông tin về nó. MV trừ C đo tổng gói |

Nếu M và MV gần nhau, chưa thể kết luận lời nhắc đủ tốt. Cần xác định trước biên chênh lệch có ý nghĩa kinh doanh, đủ power cho phép thử non-inferiority và so chi phí thực. Nếu cần tách hiệu ứng có voucher khỏi thông báo, có thể xem xét thêm nhánh voucher tự động, không gửi tin. Cần kiểm tra việc người dùng tự thấy ưu đãi trong ứng dụng.

Trước khi chạy thực tế phải định nghĩa sự kiện, thời gian quan sát, đơn vị phân nhóm, cơ chế tránh nhiễu giữa chiến dịch, kế hoạch kiểm định nhiều đối chiếu và chỉ số bảo vệ người dùng. Đánh giá theo nhóm được phân ban đầu. So riêng người đã mở hoặc đổi mã sẽ chọn trên một hành vi sau can thiệp.

**Quy tắc viết kết quả.** Mỗi phát hiện sau này phải ghi rõ quan sát, ít nhất một giải thích cạnh tranh, bằng chứng có thể bác bỏ cách hiểu hiện tại và quyết định sản phẩm nào sẽ thay đổi nếu giả thuyết đúng.
