# Thiết kế nghiên cứu phân bổ voucher theo phản hồi tăng thêm

**Phase 02 · Thiết kế 1.0 · 13/12/2026 · Đã duyệt tại Gate 2 theo D005–D007**

> Nếu chỉ có 2.000 suất cho 10.000 trường hợp đủ điều kiện, chúng ta sẽ có thêm bao nhiêu phản hồi khi ưu tiên người có mức tăng phản hồi dự kiến cao nhất thay vì người có xác suất phản hồi cao nhất khi được phân voucher?

Đây là **kịch bản so sánh** với hạn mức bằng nhau. Tỷ lệ 20% giúp đặt một quyết định cụ thể trước khi thấy kết quả. Chưa biết ngân sách, mệnh giá hay chi phí thật. Một dòng là một trường hợp trong mẫu, chưa xác minh là một khách hàng duy nhất.

**Với bằng chứng hiện có, chỉ nên báo cáo chênh lệch quan sát.** Thiết kế dưới đây chỉ cho phép diễn giải nhân quả nếu có đủ bằng chứng cho các điều kiện ở mục 3. Gate 1 đã duyệt Lazada cho phản hồi nhị phân. Gate 2 quyết định cách đánh giá. Chưa chia dữ liệu, ước lượng tác động hay huấn luyện chính sách trong Phase 02.

Đọc kèm [báo cáo dữ liệu](DATA_AUDIT_REPORT.md), [góc nhìn hành vi và các giả thuyết cạnh tranh](BEHAVIORAL_HYPOTHESES.md), [tính độ nhạy của thiết kế](DESIGN_PRECISION.md) và [nguồn nghiên cứu](RESEARCH_LOG.md).

## 1. Câu hỏi và đối tượng quyết định

| Ưu tiên | Câu hỏi | Đại lượng cần đọc |
|---|---|---|
| Chính | Cùng 20% số suất, quy tắc xếp hạng theo uplift U có hơn quy tắc xếp hạng theo khả năng phản hồi khi được can thiệp R? | Chênh lệch U trừ R trên 10.000 trường hợp đủ điều kiện |
| Phụ | U có hơn phát ngẫu nhiên cùng số suất? Có đáng phát so với không phát? | U trừ random, U trừ none, kèm độ bất định |
| Phụ | Can thiệp trung bình và lợi thế của xếp hạng khác nhau thế nào? | ATE theo điều kiện nhận diện, Uplift@K, Qini và AUUC |
| Khám phá | Phần nào của hai danh sách thực sự thay đổi? Kết quả có phụ thuộc nhóm mà chính sách cũ ít tiếp cận? | Tỷ lệ trùng, hai nhóm đổi suất, độ chồng lấp và độ nhạy |
| Ngoài khả năng hiện tại | Nhắc nhớ, giá trị ưu đãi, phản kháng, chờ khuyến mãi hay chuyển kênh giải thích hành vi đến đâu? | Tách giả thuyết và thiết kế đo bổ sung. Không gán động cơ từ mã biến |

**Quần thể đích** là những trường hợp được đại diện bởi mẫu công khai `full_testset.csv`, với phân phối đặc trưng của chính mẫu này. Thước đo cuối áp dụng trên phần khóa của mẫu. Không suy rộng sang toàn Lazada, người dùng MoMo hay chiến dịch tương lai. `full_trainset.csv` là dữ liệu theo chính sách cũ, dùng để tạo quy tắc xếp hạng.

Theo [DESCN §4.1](https://arxiv.org/pdf/2207.09920) và [tác giả](https://github.com/kailiang-zhong/DESCN/issues/5#issuecomment-2603791443), test đến từ thí nghiệm, train là mẫu quan sát. [Audit §5–8](DATA_AUDIT_REPORT.md) tìm thấy 67/82 biến có |SMD| từ 0,1 ở train, 0/82 ở test và 55/82 khi so hai tập. Tỷ lệ can thiệp test theo cặp `f43, f44` dao động từ 51,29% đến 54,72%. Hai biến này được chú ý sau audit, chưa xác nhận là tầng randomization. Không lấy mức cân bằng làm bằng chứng về quy trình phân nhóm.

## 2. Định nghĩa trước khi tính

- $Z$ là cờ `is_treat`, 1 có can thiệp, 0 đối chứng. Chỉ gọi $Z$ là assignment nếu nó lưu phân nhóm ban đầu. Không có biến ghi nhận xem, nhận, dùng hay đổi voucher. Không loại các trường hợp theo hành vi sau phân nhóm.
- $Y$ là `label` nhị phân. $Y=1$ nghĩa là phản hồi được ghi nhận. Loại sự kiện, thời điểm bắt đầu và cửa sổ theo dõi chưa rõ. Không đồng nhất với đơn hàng, doanh thu, hài lòng hay phúc lợi.
- $X$ là thông tin sẵn có **trước** phân nhóm trong một policy khả thi. Hiện các cột `f0–f82` chỉ là ứng viên ẩn danh. Một phép xếp hạng hồi cứu dựa trên chúng chưa chứng minh khả năng chấm điểm trước can thiệp. Loại `data_id`, `label`, `is_treat` và hằng số `f70` khỏi đầu vào xếp hạng. $Z$ chỉ dùng để chia nhánh hoặc làm biến can thiệp trong mô hình.
- $Y(1),Y(0)$ là hai phản hồi tiềm năng nếu được và không được phân voucher theo quy trình của chiến dịch. Nếu xác minh được cờ phân nhóm ban đầu, ta xét [Intention-to-Treat (ITT)](https://pmc.ncbi.nlm.nih.gov/articles/PMC28218/) theo nhóm ban đầu, kể cả khi không dùng voucher. ITT mô tả loại can thiệp được so sánh. ATE và CATE xác định lấy trung bình trên ai.

Trong quần thể đích, với $m_z(x)=E[Y(z)\mid X=x]$ và $\tau(x)=m_1(x)-m_0(x)$, ATE bằng $E[\tau(X)]$, CATE tại $x$ là $\tau(x)$. Chỉ quan sát một nhánh ở mỗi dòng. Không chấm độ chính xác ITE bằng nhãn thực, không suy ra danh tính người bị thuyết phục.

Với $\pi$ là quy tắc chọn có giá trị 0/1 hoặc xác suất phân bổ, giá trị kỳ vọng và chênh lệch chính là

$$
V(\pi)=E[m_0(X)+\pi(X)\tau(X)],\qquad
\Delta_{20}=10\,000\{V(U)-V(R)\}.
$$

Để nối mục tiêu quần thể với một lô cụ thể, đặt $\tau_i=Y_i(1)-Y_i(0)$ và $\Delta_{20,n}=(10\,000/n)\sum_i(U_i-R_i)\tau_i$. Đây là đích hữu hạn của đánh giá trên lô cuối. Mỗi danh sách chọn đúng $k=\lfloor 0.20n\rfloor$ suất. Top-k phụ thuộc cả tập điểm trong lô. So sánh hai danh sách trên **cùng lô**. Chỉ diễn giải $V$ theo nhân quả khi thỏa các điều kiện ở mục 3. [Imai và Li](https://arxiv.org/pdf/1905.05389) trình bày cách so sánh các quy tắc dưới cùng hạn mức.

## 3. Khi nào có thể nói đến tác động?

Sơ đồ biểu diễn các đường nhân quả **giả định**. Các đường nét đứt là rủi ro cần kiểm tra. Mọi phân tích đều quan sát dữ liệu đã được chọn công bố.

```mermaid
flowchart LR
    X["X trước phân nhóm"] --> Y["Phản hồi Y"]
    X -. "targeting hoặc phân tầng" .-> Z["Cờ can thiệp Z"]
    H["Yếu tố ẩn"] -. "đặc biệt ở train" .-> Z
    H --> Y
    Z --> M["Thông báo, tiếp xúc, sử dụng"]
    M --> Y
    Z --> Y
    Z -.-> S["Được giữ trong mẫu công khai"]
    Y -.-> S
    Z -.-> P["Biến có thể đo sau phân nhóm"]
    P -.-> Y
```

Nếu cả $Z$ và $Y$ ảnh hưởng việc giữ bản ghi, điều kiện hóa trên $S=1$ có thể tạo liên hệ ngay cả khi phân nhóm ban đầu ngẫu nhiên. Không điều chỉnh theo tiếp xúc, sử dụng hoặc các biến hậu can thiệp để đo tổng ITT.

| Điều kiện | Bằng chứng hoặc việc cần xác nhận | Nếu thiếu |
|---|---|---|
| Assignment và tính nhất quán | Định nghĩa cờ, biến thể voucher, cùng quy tắc đo và thời gian theo dõi hai nhánh | Dùng tên cờ và nhãn gốc. Không suy luận về redemption hoặc ITT đã xác minh |
| Trao đổi được và chọn mẫu | Đơn vị ngẫu nhiên, xác suất theo tầng, lọc sau phân nhóm, không mất mẫu phụ thuộc đồng thời vào can thiệp và kết quả | Không khẳng định $Y(z)\perp Z\mid X$ chỉ từ SMD. Giữ kết quả mô tả |
| Positivity | Cả hai nhánh có khả năng xuất hiện tại vùng cần đánh giá. Báo kích thước từng ô, đuôi propensity và cỡ mẫu hiệu dụng | Không ngoại suy từ một nhánh hoặc âm thầm cắt bỏ nhóm |
| Thứ tự thời gian | Mốc chốt từng feature trước lúc quyết định, tuổi dữ liệu và quy tắc cập nhật | Chỉ gọi là xếp hạng hồi cứu. Chưa có policy dùng được tại thời điểm phân bổ |
| Độc lập và không ảnh hưởng chéo | Đơn vị lặp, cụm, chuyển nhượng, giới hạn tồn kho, cạnh tranh giữa người nhận | Không dùng sai số chuẩn theo dòng như suy luận của RCT. Không suy ra tác động khi tăng quy mô |
| Khả năng chuyển giao | Cơ chế phản hồi và vùng hỗ trợ có thể khác giữa train và test | Mọi score từ train là ứng viên. Không dùng uplift trên train để tuyên bố hiệu quả |

**Quy tắc diễn giải được xét trước khi mở phần cuối.**

1. **Hiện tại**, báo cáo chênh lệch quan sát ở mục 4. Các ước lượng theo giả định ở mục 6 chỉ là kiểm tra độ nhạy. Chưa đủ cơ sở xác nhận causal lift.
2. Nếu xác minh được cơ chế phân nhóm ngẫu nhiên, cách chọn mẫu, tính nhất quán và điều kiện không ảnh hưởng chéo, có thể cân nhắc ITT trung bình. Đánh giá chính sách còn cần $X$ có trước quyết định và khả năng so sánh trong các nhóm được chọn. Nếu chỉ đủ căn cứ cho ITT chung, dừng diễn giải tác động ở mức đó.
3. Nếu có bằng chứng phân tầng với xác suất khác nhau, randomization theo cụm hoặc dữ liệu hậu can thiệp, giữ khóa cuối. Ghi bằng chứng và xin duyệt điều chỉnh estimand, trọng số, split hoặc suy luận khi cần. Không tự đổi cách tính sau khi biết kết quả.

## 4. Giá trị của một lần đổi suất

Hai danh sách có bốn phần. Phần cùng được chọn và phần cùng bị bỏ qua có trọng số bằng 0 trong $U-R$. Đặt $A=U\setminus R$, $B=R\setminus U$, $s=|A|/n=|B|/n$. Mỗi suất chuyển từ B sang A.

$$
\Delta_{20,n}=10\,000\,s\{\bar\tau_A-\bar\tau_B\}.
$$

Đây là đồng nhất thức cho hai policy trên lô với hiệu ứng cộng được và không ảnh hưởng chéo. Trong dữ liệu, đặt $g_G=\bar Y_{Z=1,G}-\bar Y_{Z=0,G}$ cho mỗi nhóm G. **Thước đo quan sát chính** là

$$
D_{20}=10\,000\,s(g_A-g_B).
$$

Báo $n$, $k$, số suất trùng, số suất đổi, số dòng và số phản hồi ở bốn ô A/B × Z, $g_A$, $g_B$, $D_{20}$ và $10\,000(g_A-g_B)$ trên 10.000 suất đổi. Hai mẫu số trả lời hai câu hỏi khác nhau. $D_{20}$ ước lượng $\Delta_{20,n}$ dưới phân nhóm ngẫu nhiên **trong mỗi nhóm đổi suất** và các điều kiện nhận diện khác. Chỉ trao đổi được khi điều kiện hóa trên toàn bộ $X$ chưa đảm bảo điều này.

Nếu hai danh sách trùng hoàn toàn, chênh lệch chính sách trên lô bằng 0, hiệu quả trên mỗi suất đổi không xác định. Nếu một ô cần thiết thiếu nhánh, đánh dấu không ước lượng được. Không điền 0. Nếu xác suất phân bổ khác theo $X$, xem kiểm tra chuẩn hóa ở mục 6. Một chính sách có thể hơn R ngay cả khi cả hai kém hơn không phát.

## 5. Chia dữ liệu và bảo vệ đánh giá

**Tình trạng tiếp xúc dữ liệu.** Phase 01 đã đọc toàn bộ file, tính tỷ lệ phản hồi theo nhánh, kiểm tra trùng lặp, so từng feature với nhãn để phát hiện bản sao, kiểm tra cân bằng và dự đoán $Z$ trên test. Chưa dùng kết quả chính sách để chọn quy tắc. Phần cuối chỉ được bảo vệ **từ thời điểm khóa**. Đây là kế hoạch lập sau audit. Vì đã biết tổng toàn test, tránh suy ngược số liệu phần cuối từ phần còn lại.

| Phần | Vai trò sau Gate 2 | Điều cấm |
|---|---|---|
| Train quan sát | Phát triển score, tiền xử lý, kiểm tra dịch chuyển, so sánh nội bộ | Dùng kết quả tại đây như bằng chứng causal, ghép lại với test để chia mới |
| V, khoảng 30% test | Kiểm tra thiết kế, EDA, phân tích thống kê thăm dò, kiểm tra policy và nuisance models theo cấu hình đã nêu | Dùng V để huấn luyện score chính, chọn lại hạn mức hoặc thay primary sau khi thấy kết quả |
| F, khoảng 70% test | Đánh giá cuối một lần ở Phase 05 sau khi cố định toàn bộ protocol | Dùng cho EDA, tuning, chọn biến, early stopping, lựa seed hoặc báo phương án thắng sau khi xem |

Chọn 30/70 để dành khoảng 54.501 dòng cho V và 127.168 dòng cho F theo kỳ vọng. [Tính toán độ nhạy](DESIGN_PRECISION.md) so sánh thêm 40/60 và 20/80. Không có tỷ lệ tối ưu đã được chứng minh.

### Quy trình khóa đề xuất

1. Sau duyệt, xác minh SHA-256 theo [manifest](audit_results.json). Tạo khóa hồ sơ từ 83 trường nguyên bản `f0–f82` của từng dòng CSV, ghép đúng thứ tự bằng dấu phẩy, bỏ ký tự xuống dòng. Không dùng ID, cờ hoặc nhãn để chia. Với trường hợp có ID cụm/người thật được xác minh sau này, tạm dừng và ưu tiên thiết kế theo đơn vị đó.
2. Với chuỗi byte trên, tính SHA-256 của tiền tố ASCII `lzd-v1|20261214|` nối chuỗi. Đọc toàn bộ digest thành số nguyên không dấu big-endian $h$. V nhận $10h<3\cdot2^{256}$, phần còn lại vào F. Không rút seed lại nếu cỡ nhóm lệch. Giữ các hồ sơ trùng X trong cùng phần. Cách này không bảo đảm tách đúng người.
3. Để ngăn ghi nhớ hồ sơ, tách khỏi **train dùng để fit** mọi dòng trùng X với bất kỳ dòng test nào. Không xóa dữ liệu gốc, không bỏ dòng test. Ghi số dòng train thực sự bị cách ly. Audit đếm 4.388 **dòng test** có hồ sơ khớp train. Số dòng train cần tách vẫn chưa biết. Đánh giá ảnh hưởng của biện pháp này trên V. Giữ nguyên giới hạn ngoại suy với hồ sơ phổ biến.
4. Manifest cục bộ ngoài Git và OneDrive lưu checksum nguồn, phiên bản, seed, mã dòng và vai trò. Kiểm tra bao phủ, rời nhau, trùng khóa và khả năng tái tạo. Bước tách dữ liệu chỉ xuất số dòng và mã băm kiểm tra cho F. Không công bố nhãn, thống kê nhánh hay điểm của F trong quá trình phát triển. Không chạy lại audit toàn test để chọn phương án.
5. Trước khi đọc $Z,Y$ của F, lưu checksum code, môi trường, mô hình, biến, quy tắc loại trừ, cách tính và danh sách xếp hạng từ X của F. Chạy một báo cáo đã định trước gồm cả kết quả bất lợi, lưu ghi nhận lần mở. Lỗi sau khi mở phải ghi log và đánh giá mức lộ thông tin. Không tự thử lại với cấu hình khác.

### Phân tích thống kê ban đầu ở Phase 03

Chỉ sau khi khóa, kiểm tra cân bằng, overlap và dịch chuyển giữa train đã cách ly và V. Trên V báo số lượng, tỷ lệ phản hồi từng nhánh, hiệu số tỷ lệ, khoảng 95% mô tả theo mục 7 và đối chiếu IPW/DR ở mục 6. Giả thuyết phụ $H_0:ATE=0$ chỉ được xét với suy luận nhân quả khi thỏa mục 3. Không gộp V và F để tăng power. Phân rã chênh lệch theo cơ cấu trong [phụ lục hành vi](BEHAVIORAL_HYPOTHESES.md). Các câu hỏi cần điểm U/R đợi đến Phase 04–05.

### Quy tắc xếp hạng cố định cho câu hỏi chính

Từ train đã tách hồ sơ, fit hai mô hình xác suất theo nhánh (T-learner). Đề xuất dùng histogram gradient boosting cho dữ liệu bảng, binary log loss, tối đa 100 vòng, learning rate 0,05, tối đa 15 lá, tối thiểu 100 dòng mỗi lá, L2 bằng 1, không early stopping, không cân bằng lại nhãn. Dùng cùng cấu hình cho cả hai nhánh, seed 20261215. Không khẳng định cấu hình này tối ưu. Khóa thư viện, phiên bản và các mặc định trước khi chạy. Chỉ fit preprocessing trên phần huấn luyện tương ứng.

| Quy tắc | Điểm hoặc lựa chọn | Lý do |
|---|---|---|
| U | $\hat m^{train}_1-\hat m^{train}_0$ | Ứng viên xếp hạng theo chênh lệch dự đoán. Train có confounding nên chưa thể gọi đây là CATE thật |
| R | $\hat m^{train}_1$ | Ưu tiên phản hồi dự báo cao nếu can thiệp. Dùng chính mô hình nhánh 1 của U để tách ảnh hưởng của quy tắc xếp hạng |
| Random | Chọn đều đúng k suất, dùng kỳ vọng $k/n$ | So với cùng năng lực phân bổ mà không dùng thông tin cá nhân |
| None và All | Không ai hoặc mọi người | Hai mốc quy chiếu. All vượt hạn mức chính |
| Phụ | Xếp theo $\hat m^{train}_0$ và một T-learner logistic L2 | Kiểm tra phản hồi nền và sự phụ thuộc vào họ mô hình. Không thay U hoặc R |

Top-k theo điểm giảm dần. Nếu bằng điểm, dùng chung thứ tự tăng dần của SHA-256 trên chuỗi UTF-8 `tie|20261216|<data_id>`, sau cùng dùng ID để phá va chạm. Cách này chỉ phá hòa. Không dùng thứ tự file làm tín hiệu. Luôn dùng đúng k ở so sánh chính dù score âm. Phân bổ ít hơn k là một quyết định kinh tế riêng. Nếu U không hơn R, vẫn báo đúng kết quả, không lấy mô hình phụ thay thế.

## 6. Ước lượng và đối chiếu giả định

**Phân biệt ba xác suất.** $e(x)=P(Z=1\mid X=x)$ mô tả phân nhóm trong mẫu đánh giá, $P(Y=1\mid Z=z,X=x)$ mô tả phản hồi ở nhánh z, $k/n$ là hạn mức của policy đề xuất. Không dùng propensity học từ train làm xác suất phân nhóm của test. Không dùng 20% thay cho $e$.

Ở V trước, sau đó F trong lần mở duy nhất, giữ nguyên $D_{20}$ và tính thêm các đối chiếu sau nếu có đủ hỗ trợ. Dùng $\mu_z$ cho hồi quy kết quả quan sát của mẫu thí nghiệm. Chúng tách biệt với mô hình tạo score từ train.

$$
\begin{aligned}
\Gamma_i^{IPW}&=\frac{Z_iY_i}{e_i}-\frac{(1-Z_i)Y_i}{1-e_i},\\
\Gamma_i^{DR}&=\hat\mu_1(X_i)-\hat\mu_0(X_i)
+\frac{Z_i(Y_i-\hat\mu_1(X_i))}{e_i}
-\frac{(1-Z_i)(Y_i-\hat\mu_0(X_i))}{1-e_i}.
\end{aligned}
$$

Với từng cách tính $\Gamma$, lấy trung bình để đối chiếu ATE, $10\,000\,\mathrm{mean}[(U_i-R_i)\Gamma_i]$ để đối chiếu giá trị tương đối. IPW tái trọng số theo cơ hội vào nhánh. AIPW hay doubly robust (DR) dùng thêm phần dư để hiệu chỉnh hồi quy. Dưới giả định nhận diện, overlap và điều kiện ước lượng phù hợp, DR có thể nhất quán khi mô hình phân nhóm đúng hoặc cả hai hồi quy kết quả đúng. Nó không giải quyết được confounding ẩn, nhãn sai, lọc mẫu sai hay rò rỉ thời gian. Xem [Dudík và cộng sự](https://arxiv.org/abs/1103.4601) và [Athey & Wager](https://arxiv.org/pdf/1702.02896).

- **Không biết cơ chế chính xác.** Chạy các kịch bản phụ đã định trước. Dùng (i) tỷ lệ can thiệp chung trên V, (ii) tỷ lệ theo từng cặp `f43, f44` trên V, (iii) logistic L2 theo X trên V. Chúng là mô hình làm việc. Không gọi (ii) là phân tầng đã xác minh hay mặc định 50/50. Nếu có xác suất thiết kế chính thức, xem xét theo mục 3 trước khi mở F.
- **Tách dữ liệu.** Cho V, dùng cross-fitting 5 fold theo hồ sơ với cùng quy tắc băm nhưng tiền tố `fold|20261217|`, lấy phần dư khi chia 5. Dự đoán từng fold từ bốn fold còn lại, kể cả tỷ lệ các kịch bản. Cho F, fit các nuisance model trên toàn V và đóng băng. Dùng logistic L2, hệ số phạt nghịch đảo `C=1`, có intercept, chuẩn hóa theo fold, không class weight cho $e$ ở (iii), $\mu_0,\mu_1$ và baseline logistic phụ. Không fit bất kỳ mô hình nào trên F. Xem [Chernozhukov và cộng sự](https://arxiv.org/pdf/1608.00060).
- **Độ bền.** Báo phân vị 1/50/99%, min/max, tỷ lệ $e$ ngoài khoảng từ 0,05 đến 0,95, trọng số lớn nhất và $ESS=(\sum w)^2/\sum w^2$ cho từng nhánh trong A và B, với $w=1/e$ hoặc $1/(1-e)$. Báo cả bản không cắt và bản cắt $e$ vào khoảng trên, gắn cờ thay đổi dấu. Nếu một tầng không có hỗ trợ, $e$ bằng 0 hoặc 1, hay mô hình không hội tụ, đánh dấu kịch bản không ước lượng được. Không dùng cắt để che lỗi.
- **Rò rỉ và lệch mẫu.** Chỉ trên V, lặp so sánh khi bỏ đồng thời `f43, f44` khỏi đầu vào, và khi giữ lại các hồ sơ train trùng V nhưng vẫn cách ly hồ sơ F. Ghi rõ thay đổi tập fit và điểm. Kiểm tra độ nhạy với cách chia nhóm và giả định thời điểm đo. Không diễn giải độ ổn định là bằng chứng hết rò rỉ.

## 7. Chỉ số, độ bất định và tiêu chí quyết định

**Một so sánh chính tại 20%.** Giả thuyết khoa học $H_0:\Delta_{20,n}=0$ so với $H_1:\Delta_{20,n}\ne0$, hai phía, $\alpha=0{,}05$. Khi chưa xác minh thiết kế, không công bố p-value kiểm định nhân quả. Chỉ trình bày $D_{20}$ với khoảng bất định mô tả theo giả định lấy mẫu. Nếu đủ căn cứ, kết luận nghiêng về U khi cận dưới của khoảng 95% lớn hơn 0. Cận trên dưới 0 nghiêng về R. Khoảng chứa 0 nghĩa là chưa phân biệt được, không chứng minh hai cách tương đương.

**Khoảng bất định mô tả.** Đề xuất 2.000 lần bootstrap ghép cặp trên cùng lô, seed 20261218. Lấy mẫu có hoàn lại các nhóm cùng hồ sơ X kèm mọi dòng của chúng, tính lại n, k và top-k của cả hai theo cùng thứ tự phá hòa. Giữ mô hình cố định, tính lại các đối chiếu chính và phụ trên cùng mẫu lặp, lấy percentile 2,5% và 97,5%. Báo tỷ lệ lần thiếu ô. Nếu có lần không tính được, không lặng lẽ loại lần đó để công bố CI. Báo nguyên nhân và giữ kết quả điểm nếu hợp lệ. Kiểm tra thêm bootstrap theo dòng trên V với seed 20261219. Khoảng này phụ thuộc giả định các hồ sơ độc lập, chưa gồm bất định do chọn mô hình, sai lệch chọn mẫu hay thiết kế cụm thật. Khi có nhiều điểm hòa ở ngưỡng, báo kích thước khối hòa và độ nhạy thay thứ tự phá hòa trên V với seed 20261220.

**Suy luận cho thiết kế thật.** Nếu xác minh phân nhóm ngẫu nhiên hoàn toàn theo cá thể và không có lọc phụ thuộc kết quả, điều kiện hóa trên lô, danh sách cố định và số lượng từng nhánh trong A, B. Dùng ước lượng [phương sai Neyman](https://arxiv.org/abs/2409.12498) bảo thủ $(10\,000s)^2\sum_{G\in\{A,B\},z\in\{0,1\}} S^2_{Gz}/n_{Gz}$, với $S^2_{Gz}$ là phương sai mẫu của Y trong ô. Với hiệu số tỷ lệ chung trên V, cộng phương sai của hai trung bình nhánh theo cùng nguyên tắc. Chỉ dùng xấp xỉ chuẩn khi đủ biến thiên và cỡ ô. Nếu ô có dưới 10 phản hồi hoặc dưới 10 không phản hồi, không kết luận từ xấp xỉ chuẩn. Đây là quy tắc thận trọng của dự án. Trường hợp phân tầng hoặc cụm cần suy luận phù hợp cơ chế thực, không áp dụng máy móc công thức này. Xem [Bugni và cộng sự](https://arxiv.org/abs/1806.04206).

### Chỉ số phụ

Với $q=k/n$, đặt $G_\pi(q)=\mathrm{mean}[\pi_i(q)\Gamma_i]$ và $\bar\Gamma=\mathrm{mean}[\Gamma_i]$. Báo tách riêng theo từng kịch bản của mục 6, không chọn kịch bản cho kết quả đẹp.

| Chỉ số | Quy ước |
|---|---|
| Uplift@K | $G_\pi(q)/q$ nếu $q>0$. Nhân 10.000 để báo theo số suất được phân |
| So với không phát | $10\,000G_\pi(q)$ trên 10.000 dòng đủ điều kiện |
| So với random | $10\,000[G_\pi(q)-q\bar\Gamma]$ trên cùng mẫu số. Random có giá trị kỳ vọng $q\bar\Gamma$ so với none |
| Qini và AUUC | Đường Qini đã trừ random là $G_\pi(q)-q\bar\Gamma$. Báo diện tích của đường này và AUUC của $G_\pi(q)$ riêng, tích phân hình thang, không chuẩn hóa theo oracle |
| Hạn mức | 5%, 10%, 20%, 40% để so vận hành. Cho diện tích dùng lưới 0–100% bước 1%, trục hoành theo q thực sau làm tròn, hai đầu là none và all |

Các đối chiếu phụ, khác biệt nhóm và cơ chế đều mang tính khám phá. Không chọn điểm đẹp nhất trên đường cong làm phát hiện chính. Không dùng ROC-AUC phân nhóm của Phase 01 để kết luận về xếp hạng uplift. Tham khảo [Yadlowsky và cộng sự](https://arxiv.org/pdf/2111.07966).

### Ý nghĩa kinh doanh

Cùng số suất chỉ đồng nghĩa cùng chi phí khi chi phí mỗi lần phân là hằng số. Nếu nền tảng chỉ trả khi có đổi voucher, hai danh sách cùng cỡ có thể tốn chi phí khác nhau. Dữ liệu không cho biết khoản đó. Trong mô phỏng sau này, với giá trị giả định $v$ mỗi phản hồi tăng thêm và chi phí giả định $c$ mỗi suất phân, giá trị ròng trên 10.000 dòng bằng $10\,000[vG_\pi(q)-cq]$. Chỉ xét ngưỡng hòa vốn $c/v=G_\pi(q)/q$ với $v,q>0$. Không báo cost per incremental response hữu hạn dương khi phần tăng thêm không dương.

Muốn đề xuất thử nghiệm sản phẩm cần xem xét lợi thế so với R, random và none, tính ổn định qua giả định, chi phí, giới hạn vận hành và tác hại có thể có. Chưa có ngưỡng giá trị kinh doanh do chủ dự án xác nhận. Kết quả thống kê thuận lợi tự nó chưa đủ để triển khai.

## 8. Phạm vi xin duyệt tại Gate 2

Đề xuất duyệt đồng thời ba lựa chọn sau.

1. Dùng $D_{20}$ làm đối chiếu quan sát chính, giữ $\Delta_{20,n}$ là mục tiêu nhân quả có điều kiện. So U với R tại **20% số suất**. Báo thêm random, none, all và các hạn mức phụ.
2. Tách test **30% V / 70% F** theo hồ sơ, cách ly phần trùng train, xếp hạng từ train và mở F đúng một lần. Giữ lịch sử đã quan sát thống kê toàn test.
3. Cho phép Phase 03 phân tích mô tả trên train và V sau khi khóa. Chỉ nâng mức diễn giải khi có căn cứ. Giữ giả thuyết tâm lý, hành vi và tác động kinh tế ở đúng mức bằng chứng.

Phương án thay thế nếu mục tiêu bắt buộc là kết luận ITT đã xác minh ngay từ đầu là tạm hoãn phân tích, xin protocol phân nhóm, cách lấy mẫu, mốc đo và định nghĩa dữ liệu từ bên phát hành. Đổi dataset hoặc mục tiêu cần quyết định riêng.

**Gate 2 đã được phê duyệt ngày 13/12/2026.** Chủ dự án yêu cầu triển khai Phase 03. Giữ nguyên phương pháp đã đề xuất và bảo vệ F.
