# 🐉 Tài liệu Kỹ thuật Chi tiết PyQTrans v2.0

Tài liệu này cung cấp cái nhìn toàn diện và chi tiết nhất về kiến trúc hệ thống, luồng hoạt động, cấu trúc mã nguồn, các thuật toán xử lý cốt lõi và tương tác giao diện của ứng dụng **PyQTrans v2.0** — Hệ thống dịch Trung - Việt tối ưu cho dịch thuật văn học mạng.

---

## 📖 Mục lục
- [1. Sơ đồ Kiến trúc & Luồng Dữ liệu Tổng quát](#1-sơ-đồ-kiến-trúc--luồng-dữ-liệu-tổng-quát)
- [2. Chi tiết Cấu trúc Mã nguồn & Vai trò từng File](#2-chi-tiết-cấu-trúc-mã-nguồn--vai-trò-từng-file)
- [3. Thuật toán Dịch thuật Lõi (Core Translation Engine)](#3-thuật-toán-dịch-thuật-lõi-core-translation-engine)
- [4. Symmetrical Mapping (Ánh xạ chỉ mục đối xứng)](#4-symmetrical-mapping-ánh-xạ-chỉ-mục-đối-xứng)
- [5. Thuật toán Phân cụm từ SMART vs Longest Match](#5-thuật-toán-phân-cụm-từ-smart-vs-longest-match)
- [6. Động cơ Quy luật Luật Nhân (Luật Nhân Engine)](#6-động-cơ-quy-luật-luật-nhân-luật-nhân-engine)
- [7. Đặc tả RESTful API (API Specification)](#7-đặc-tả-restful-api-api-specification)
- [8. Cơ chế Tương tác Tối ưu ở Frontend (Vue 3)](#8-cơ-chế-tương-tác-tối-ưu-ở-frontend-vue-3)
- [9. Hướng dẫn Khởi chạy & Khắc phục Sự cố](#9-hướng-dẫn-khởi-chạy--khắc-phục-sự-cố)

---

## 1. Sơ đồ Kiến trúc & Luồng Dữ liệu Tổng quát

PyQTrans hoạt động theo mô hình Client-Server không đồng bộ:

```mermaid
graph TD
    subgraph Frontend [Vue.js 3 - Giao diện Editorial]
        App[App.vue - Main Hub & Stats]
        TransTab[TranslateTab.vue - 3-Column Reader]
        DictTab[DictManagerTab.vue - CRUD Manager]
        SetTab[SettingsTab.vue - Config Editor]
        APIClient[services/api.js - Axios Connector]
    end

    subgraph Backend [FastAPI - Động cơ dịch thuật]
        API[main.py - Entry Point]
        Routes[api/routes.py - API Routers]
        Models[api/models.py - Pydantic Schemas]
        Inst[core/translator_instance.py - Singleton instance]
        Translator[core/translator.py - Translation logic]
        LuatNhan[core/luat_nhan.py - RegEx Rule Compiler]
        Loader[core/dict_loader.py - Key=Value Parser]
        Utils[core/utils.py - CJK Checks & Titlecasing]
        Constants[core/constants.py - Enums & CharRanges]
    end

    subgraph Storage [Từ điển gốc - Data Files]
        VP[data/VietPhrase.txt]
        Names[data/Names.txt]
        HV[data/ChinesePhienAmWords.txt]
        LN[data/LuatNhan.txt]
        TC[data/ThieuChuu.txt]
        CED[data/cedict_ts.u8]
    end

    %% Giao tiếp Client - Server
    TransTab & DictTab & SetTab --> APIClient
    APIClient -- HTTP API Request --> Routes
    Routes -- Validate Request --> Models
    Routes -- Call Translator --> Inst
    Inst --> Translator

    %% Tải dữ liệu lúc khởi chạy (Startup Event)
    API -- Startup Load --> Translator
    Translator --> Loader
    Loader -- Load text files --> Storage
    Translator --> LuatNhan
```

---

## 2. Chi tiết Cấu trúc Mã nguồn & Vai trò từng File

### 2.1. Thư mục Gốc (Root)
* **[main.py](file:///D:/LT/PyQTrans/main.py):** Tập tin khởi động ứng dụng dành cho người dùng cuối. Nó kiểm tra cài đặt thư viện, khởi chạy server Uvicorn chạy ngầm và tự động mở trình duyệt đến địa chỉ `http://127.0.0.1:8000` thông qua một luồng phụ (`threading.Thread`).

### 2.2. Thư mục Backend (`backend/`)
* **[backend/main.py](file:///D:/LT/PyQTrans/backend/main.py):** Khai báo ứng dụng FastAPI chính, cấu hình CORS Middleware, đăng ký router API, thiết lập sự kiện `startup` để tải toàn bộ các tệp từ điển vào bộ nhớ RAM, và tự động cấu hình tĩnh (static mount) phục vụ giao diện Vue 3 đã build (`frontend/dist`) nếu có.
* **[backend/api/models.py](file:///D:/LT/PyQTrans/backend/api/models.py):** Chứa các schema dữ liệu Pydantic dùng cho việc xác thực đầu vào và định dạng đầu ra của API:
  - `TranslateRequest`: Nhận văn bản gốc, chế độ dịch (`mode`), định dạng dấu ngoặc (`wrap`), thuật toán (`algorithm`) và cấu hình ưu tiên Tên riêng (`prioritize_names`).
  - `TranslateResponse`: Trả về văn bản dịch đầy đủ, danh sách token, mảng vị trí ký tự gốc và đích phục vụ hover highlight.
  - `DictUpdateRequest` & `DictStats`: Các cấu trúc để quản lý từ điển.
* **[backend/api/routes.py](file:///D:/LT/PyQTrans/backend/api/routes.py):** Triển khai các router API chính (`/api/translate`, `/api/dict/stats`, `/api/dict/search`, `/api/dict/lookup`, và các thao tác POST/DELETE từ điển). File này chứa logic tách dòng (`splitlines`) nhằm giữ nguyên định dạng xuống dòng của văn bản gốc sau khi dịch.
* **[backend/core/constants.py](file:///D:/LT/PyQTrans/backend/core/constants.py):** Định nghĩa các hằng số hệ thống, bao gồm dải Unicode CJK, độ dài cụm từ tối đa (`MAX_PHRASE_LENGTH = 20`), bản đồ chuẩn hóa dấu câu full-width sang half-width (`FULLWIDTH_PUNCT_MAP`), và các Enums như `TranslationMode`, `WrapMode`, và `Algorithm`.
* **[backend/core/dict_loader.py](file:///D:/LT/PyQTrans/backend/core/dict_loader.py):** Cung cấp các hàm đọc ghi tệp từ điển dạng phẳng (`KEY=VALUE`). `load_key_value_dict` hỗ trợ sắp xếp các cụm từ theo chiều dài khóa giảm dần (Longest Key First) để thuận tiện cho việc so khớp tham lam.
* **[backend/core/luat_nhan.py](file:///D:/LT/PyQTrans/backend/core/luat_nhan.py):** Trình biên dịch và khớp các luật ngữ pháp (Luật Nhân) bằng Regular Expression động.
* **[backend/core/translator.py](file:///D:/LT/PyQTrans/backend/core/translator.py):** Lõi dịch thuật chính của hệ thống. Chứa lớp `Translator` để quản lý các bản đồ từ điển (VietPhrase, Names, Hán Việt, CC-CEDICT, Thiều Chửu), thực hiện tiền xử lý chuẩn hóa chuỗi và chạy thuật toán so khớp từ.
* **[backend/core/translator_instance.py](file:///D:/LT/PyQTrans/backend/core/translator_instance.py):** Khởi tạo một phiên bản Singleton duy nhất của lớp `Translator` để chia sẻ tài nguyên từ điển dùng chung trên toàn ứng dụng nhằm tối ưu bộ nhớ RAM.
* **[backend/core/utils.py](file:///D:/LT/PyQTrans/backend/core/utils.py):** Chứa các hàm tiện ích như `is_cjk` để phát hiện chữ Hán, `tokenize_latin_chinese` phân đoạn văn bản, `to_titlecase_word` để viết hoa chữ cái đầu (kể cả khi từ nằm trong ngoặc vuông `[`), và chuyển đổi độ rộng ký tự ASCII.

### 2.3. Thư mục Giao diện (`frontend/`)
* **[frontend/src/App.vue](file:///D:/LT/PyQTrans/frontend/src/App.vue):** Bố cục chính của ứng dụng. Quản lý trạng thái cài đặt toàn cục, nạp và hiển thị số lượng từ trong cơ sở dữ liệu từ điển ở Header, điều hướng tab và kết nối nút dịch nhanh ở thanh tiêu đề.
* **[frontend/src/style.css](file:///D:/LT/PyQTrans/frontend/src/style.css):** Định nghĩa toàn bộ phong cách giao diện của PyQTrans. Giao diện được thiết kế theo tông màu giấy kem cổ điển (`#f5f3ef` và `#ffffff`), chữ đen mực in (`#181011`), góc cạnh phẳng hoàn toàn (`border-radius: 0px`) và loại bỏ hoàn toàn đổ bóng (`box-shadow: none`).
* **[frontend/src/services/api.js](file:///D:/LT/PyQTrans/frontend/src/services/api.js):** Cấu hình Axios Client kết nối với các API Backend.
* **[frontend/src/components/TranslateTab.vue](file:///D:/LT/PyQTrans/frontend/src/components/TranslateTab.vue):** Thành phần phức tạp nhất. Thực hiện render giao diện 3 cột dịch thuật, xử lý tính toán vị trí hover highlight đồng bộ, quản lý các sự kiện bàn phím (phím tắt) và chuột (Shift+Click, Ctrl+Click), quản lý Popover tra cứu nhanh từ điển ngoài và form lưu từ điển nhanh tại chỗ.
* **[frontend/src/components/DictManagerTab.vue](file:///D:/LT/PyQTrans/frontend/src/components/DictManagerTab.vue):** Giao diện quản lý cơ sở dữ liệu từ điển. Cung cấp bộ lọc loại từ điển, thanh tìm kiếm từ khóa, danh sách kết quả, form thêm/sửa từ và hộp thoại xác nhận xóa.
* **[frontend/src/components/SettingsTab.vue](file:///D:/LT/PyQTrans/frontend/src/components/SettingsTab.vue):** Giao diện chỉnh sửa cấu hình dịch thuật. Lưu trữ các tùy chọn vào LocalStorage để đồng bộ mỗi lần tải trang.

---

## 3. Thuật toán Dịch thuật Lõi (Core Translation Engine)

Khi nhận yêu cầu dịch, động cơ `Translator` thực hiện qua các bước nghiêm ngặt sau:

```text
1. Tiền xử lý & Chuẩn hóa (standardize_with_mapping):
   - Chuyển đổi dấu câu tiếng Trung (，。！？：) sang dấu câu Latin tương đương (, . ! ? : ).
   - Thu gọn nhiều khoảng trắng liên tiếp thành một khoảng trắng đơn.
   - Ghi nhận index ánh xạ từ chuỗi sau chuẩn hóa về chuỗi gốc (std_to_orig).

2. Phân tách khối (Tokenization):
   - Sử dụng tokenize_latin_chinese để chia chuỗi thành các phân đoạn Latin và chữ Hán (CJK).
   - Phân đoạn Latin: Giữ nguyên vị trí và ký tự gốc.
   - Phân đoạn CJK: Đưa vào quy trình dịch thông qua _translate_block.

3. Quy trình dịch trong CJK Block (_translate_block):
   - Bước A: Khớp từ điển Names (Tên riêng) nếu prioritizingNames = True.
     Sử dụng thuật toán tham lam tìm từ khóa dài nhất trong Names.txt từ vị trí hiện tại.
     Tách block thành các đoạn: [Name] - [Khoảng trống (gap)] - [Name]...
   
   - Bước B: Dịch từng phân đoạn.
     + Nếu phân đoạn là "Name":
       Lấy nghĩa của Names và đưa sang định dạng đầu ra.
     + Nếu phân đoạn là "Khoảng trống (gap)":
       Chạy vòng lặp duyệt từ trái sang phải trên các chữ Hán còn lại.
       * Cố gắng tìm cụm từ dài nhất khớp với VietPhrase.txt (tối đa 20 ký tự).
       * Nếu khớp và đang bật thuật toán SMART: Kiểm tra xem cụm từ hiện tại có giao thoa với
         cụm từ dài hơn nào ở các vị trí tiếp theo không (_is_longest_phrase_in_sentence).
         Nếu có giao thoa với từ có độ tin cậy cao hơn, bỏ qua khớp hiện tại để nhường chỗ.
       * Nếu không khớp VietPhrase trực tiếp: Thử khớp thông qua Luật Nhân (Luật Nhân Engine).
       * Nếu không khớp Luật Nhân: Lấy ký tự Hán Việt đơn từ và thêm vào danh sách từ chưa dịch (untranslated).

4. Phục dựng định dạng và Viết hoa (_format_word):
   - Thêm khoảng trắng phân tách các từ thích hợp.
   - Viết hoa chữ đầu câu nếu từ nằm sau dấu chấm (.), hỏi chấm (?), chấm than (!), hai chấm (:), xuống dòng hoặc đầu chuỗi.
   - Bọc dấu ngoặc vuông [ ] xung quanh cụm từ có nhiều nghĩa nếu cấu hình wrap = "bracket".

5. Chuẩn hóa khoảng trắng & Trả kết quả:
   - Thu gọn các khoảng trắng thừa do quá trình ghép từ tạo ra.
   - Sử dụng raw_to_clean để cập nhật lại chỉ mục vị trí đầu ra thích hợp.
```

---

## 4. Symmetrical Mapping (Ánh xạ chỉ mục đối xứng)

Để frontend có thể highlight chính xác từ tương ứng ở cả 3 pane khi người dùng hover vào một token bất kỳ, hệ thống cần duy trì liên kết index bất chấp sự chênh lệch độ dài và sự biến đổi ký tự giữa nguyên bản tiếng Trung và các bản dịch.

Hệ thống triển khai cơ chế này qua hai cấp độ ánh xạ:

### Cấp độ 1: Ánh xạ Đầu vào (Standardization Mapping)
Trong phương thức `standardize_with_mapping` của [translator.py](file:///D:/LT/PyQTrans/backend/core/translator.py#L329):
- Ta tạo một mảng số nguyên `std_to_orig` có độ dài bằng độ dài chuỗi sau khi chuẩn hóa.
- Mỗi phần tử tại chỉ mục `i` trong `std_to_orig` chứa chỉ mục gốc tương ứng của ký tự đó trong chuỗi nguyên bản ban đầu.
- Ví dụ:
  - Chuỗi gốc: `“教学楼”` (độ dài 5 ký tự, bao gồm cả dấu ngoặc kép bản địa `“` và `”`).
  - Chuỗi chuẩn hóa: `"教学楼"` (dấu ngoặc kép được chuẩn hóa thành `"` và `"`, độ dài 5).
  - Mảng `std_to_orig`: `[0, 1, 2, 3, 4]`.
  - Nếu ký tự dấu câu full-width `，` (1 ký tự) đổi thành `, ` (dấu phẩy + khoảng trắng - 2 ký tự), cả hai phần tử mới này đều ánh xạ về chỉ mục gốc của `，`.

### Cấp độ 2: Thu gọn Khoảng trắng Đầu ra (Output Mapping)
Sau khi ghép bản dịch tiếng Việt, các từ được ngăn cách bởi khoảng trắng, và các khoảng trắng dư thừa được loại bỏ bằng `_collapse_spaces_and_strip_mapping` để tạo ra chuỗi đầu ra sạch (`cleaned_text`).
- Mảng `raw_to_clean` ghi lại vị trí mới của từng ký tự sau khi loại bỏ khoảng trắng dư thừa.
- Vị trí của các token dịch (`CharRange`) sẽ được hiệu chỉnh thông qua `_map_output_range` để chỉ chính xác vị trí của từ đó trong chuỗi `cleaned_text` cuối cùng.

---

## 5. Thuật toán Phân cụm từ SMART vs Longest Match

Khi thực hiện phân tách từ chữ Hán sang VietPhrase, PyQTrans cung cấp hai tùy chọn thuật toán:

### 5.1. Longest Match (Khớp tham lam dài nhất)
- Bắt đầu tại vị trí `i`, thuật toán quét từ độ dài tối đa `MAX_PHRASE_LENGTH` (20) giảm dần về 1.
- Gặp cụm từ đầu tiên xuất hiện trong từ điển VietPhrase, nó sẽ lập tức chấp nhận bản dịch đó và nhảy qua độ dài vừa khớp để tiếp tục.
- **Hạn chế:** Dễ rơi vào bẫy chia từ sai nếu có một cụm từ dài hơn bắt đầu lùi lại phía sau 1 hoặc 2 chữ.

### 5.2. SMART Algorithm (Thuật toán đánh giá ngữ cảnh)
Được triển khai trong phương thức `_is_longest_phrase_in_sentence` của [translator.py](file:///D:/LT/PyQTrans/backend/core/translator.py#L734):
- Khi tìm thấy cụm từ khớp có độ dài `phrase_len` tại vị trí `start`, thuật toán không chấp nhận ngay.
- Nó sẽ duyệt các chỉ mục tiếp theo nằm trong phạm vi của cụm từ đó (từ `start + 1` đến `start + phrase_len - 1`).
- Tại mỗi chỉ mục này, nó quét thử về phía trước xem có cụm từ nào tồn tại trong từ điển mà có độ dài lớn hơn khoảng cách còn lại tới cuối từ đang xét hay không.
- Nếu tìm thấy một cụm từ dài hơn (có điểm tin cậy cao hơn) bắt đầu từ bên trong cụm từ hiện tại và kéo dài ra ngoài ranh giới của cụm từ hiện tại, thuật toán sẽ từ chối cụm từ hiện tại tại `start` để nhường chỗ cho cụm từ dài hơn ở phía sau.
- **Ví dụ minh họa:**
  - Chuỗi tiếng Trung: `ABCDE`
  - Từ điển có các từ: `AB` (độ dài 2), `BCD` (độ dài 3).
  - Tại vị trí 0 (`A`), thuật toán Longest Match sẽ lấy ngay `AB` làm từ khớp đầu tiên, để lại `CDE`. Kết quả phân từ: `[AB] [C] [D] [E]`.
  - Thuật toán SMART: Khi thấy `AB` khớp ở vị trí 0, nó kiểm tra vị trí tiếp theo (`B`). Tại `B`, nó phát hiện từ `BCD` có độ dài 3 (lớn hơn khoảng cách còn lại của `AB` từ vị trí `B` là 1). Do đó, nó bỏ qua `AB`, dịch chữ `A` đơn lẻ, và sau đó khớp trọn vẹn cụm `BCD`. Kết quả phân từ: `[A] [BCD] [E]`. Điều này giúp bản dịch tự nhiên và đúng ngữ nghĩa hơn.

---

## 6. Động cơ Quy luật Luật Nhân (Luật Nhân Engine)

Luật nhân được sử dụng để dịch các từ có quy luật ngữ pháp biến đổi mà không cần phải định nghĩa hàng triệu từ biến thể trong từ điển gốc. Được quản lý bởi lớp [LuatNhanEngine](file:///D:/LT/PyQTrans/backend/core/luat_nhan.py#L7).

### 6.1. Nguyên lý Hoạt động
Các quy luật được lưu trong tệp `LuatNhan.txt` dưới dạng:
```text
{0}子=con {0}
最{0}=nhất {0}
```
Khi khởi tạo, [LuatNhanEngine](file:///D:/LT/PyQTrans/backend/core/luat_nhan.py#L7) sẽ biên dịch các quy luật này thành các biểu thức chính quy (Regular Expressions) bằng cách thay thế `{0}` bằng nhóm chụp không tham lam `(.+?)`:
- `{0}子` $\rightarrow$ `^(.+?)子$`
- `最{0}` $\rightarrow$ `^最(.+?)$`

### 6.2. Quy trình So khớp
1. Khi động cơ dịch duyệt qua một đoạn chữ Hán không có trong từ điển gốc, nếu độ dài đoạn lớn hơn hoặc bằng 3 ký tự, nó sẽ thử so khớp với danh sách Luật Nhân.
2. Nếu regex của luật khớp với chuỗi chữ Hán, nhóm chụp `(.+?)` sẽ trích xuất ra một chuỗi con.
3. Hệ thống tra cứu chuỗi con này trong từ điển VietPhrase/Names. Nếu chuỗi con dịch được thành công (ví dụ: `Hổ` / `Mèo`), hệ thống sẽ thế nghĩa dịch này vào vị trí `{0}` của template luật nhân để tạo ra từ đích dịch hoàn chỉnh (ví dụ: `con hổ` / `con mèo`).
4. Nếu chuỗi con chứa nhiều nghĩa phân tách bằng dấu `/`, hệ thống sẽ tự động nhân bản nghĩa đó tương ứng (ví dụ: `con hổ/con cọp`).

---

## 7. Đặc tả RESTful API (API Specification)

Toàn bộ giao tiếp giữa Frontend và Backend diễn ra qua các JSON endpoints sau:

### 7.1. Dịch văn bản
* **Route:** `POST /api/translate`
* **Mẫu Yêu cầu (Request Schema):**
```json
{
  "text": "教学楼是一个很美的地方。",
  "mode": "vietphrase_one",
  "wrap": "none",
  "algorithm": "smart",
  "prioritize_names": true
}
```
* **Mẫu Phản hồi thành công (200 OK):**
```json
{
  "text": "Lầu dạy học là một rất đẹp địa phương.",
  "source_ranges": [
    { "start": 0, "length": 3 },
    { "start": 3, "length": 2 }
  ],
  "output_ranges": [
    { "start": 0, "length": 11 },
    { "start": 12, "length": 6 }
  ],
  "untranslated": [],
  "tokens": [
    {
      "id": 0,
      "chinese": "教学楼",
      "vietphrase": "lầu dạy học/lớp học",
      "han_viet": "giáo học lâu",
      "is_chinese": true,
      "src_start": 0,
      "src_len": 3
    },
    {
      "id": 1,
      "chinese": " avatar ",
      "vietphrase": " avatar ",
      "han_viet": " avatar ",
      "is_chinese": false,
      "src_start": 3,
      "src_len": 8
    }
  ]
}
```

### 7.2. Lấy thông số từ điển
* **Route:** `GET /api/dict/stats`
* **Phản hồi:**
```json
{
  "names_count": 86324,
  "vietphrase_count": 684210,
  "han_viet_count": 13500,
  "luat_nhan_count": 142
}
```

### 7.3. Tìm kiếm trong từ điển hệ thống
* **Route:** `GET /api/dict/search`
* **Tham số truy vấn (Query Params):**
  - `q`: Từ khóa cần tìm (Chữ Hán hoặc nghĩa dịch).
  - `dict_type`: Loại từ điển cần lọc (`names` | `vietphrase` | `han_viet` | `luat_nhan`).
  - `exact`: Tìm chính xác tuyệt đối (`true` / `false`).
  - `limit`: Giới hạn kết quả (Mặc định 100).
* **Phản hồi:**
```json
[
  {
    "key": "教学楼",
    "value": "lầu dạy học/lớp học",
    "dict_type": "vietphrase"
  }
]
```

### 7.4. Tra cứu nhanh từ điển phụ trợ ngoài
* **Route:** `GET /api/dict/lookup`
* **Tham số truy vấn (Query Params):** `q` (Chữ Hán cần tra cứu giải nghĩa).
* **Phản hồi:** Trả về kết quả khớp nguyên từ và kết quả bóc tách từng chữ đơn lẻ từ hai từ điển CC-CEDICT và Thiều Chửu.
```json
{
  "query": "教学",
  "whole_word": {
    "cedict": [
      {
        "traditional": "教學",
        "simplified": "教学",
        "pinyin": "jiao4 xue2",
        "meanings": ["education", "teaching"]
      }
    ],
    "thieuchuu": null
  },
  "characters": [
    {
      "char": "教",
      "cedict": [...],
      "thieuchuu": {
        "char": "教",
        "pronunciation": "giáo",
        "pinyin": "jiào",
        "explanation": "Dạy bảo. Chức quan trông coi về việc giáo dục..."
      }
    }
  ]
}
```

---

## 8. Cơ chế Tương tác Tối ưu ở Frontend (Vue 3)

Tab [TranslateTab.vue](file:///D:/LT/PyQTrans/frontend/src/components/TranslateTab.vue) chứa đựng phần lớn logic tương tác phức tạp của ứng dụng:

### 8.1. Đồng bộ hóa Hover 3 Pane
- Giao diện render các Token chữ Hán dưới dạng các thẻ span có thuộc tính class `word-token` kèm thuộc tính dữ liệu `data-id`.
- Khi người dùng rê chuột (`mouseenter`) vào một token, biến reactive `hoveredTokenId` được gán bằng ID của token đó.
- Vue sẽ tự động kích hoạt cập nhật giao diện thông qua class động `:class="{ 'highlight-sync': token.id === hoveredTokenId }"`. Class này lập tức được áp dụng đồng thời cho token tương ứng trên cả 3 cột (Gốc, VietPhrase, Hán Việt), đổi màu nền của chúng sang màu xám graphite nổi bật.
- Khi chuột rời đi (`mouseleave`), `hoveredTokenId` được đặt lại thành `null`.

### 8.2. Logic Chọn cụm từ và Ký tự đơn lẻ
Tương tác chuột được tối ưu hóa cho công việc biên tập từ điển nhanh:

- **Chọn Cụm từ (Normal Click / Ctrl + Click):**
  - Kích hoạt sự kiện `selectToken` hoặc `selectChar`.
  - Thiết lập vùng chỉ mục `selectedCharStart` và `selectedCharEnd` bao quát toàn bộ ranh giới của token được chọn (`src_start` tới `src_start + src_len - 1`).
  - Hệ thống trích xuất từ khóa, tự động điền thông tin nghĩa tương ứng hiện tại vào form chỉnh sửa từ điển ở bên dưới, và gọi API tìm kiếm để cập nhật trạng thái các từ điển.

- **Chọn Ký tự đơn lẻ (Shift + Click):**
  - Nếu người dùng bấm `Shift + Click` vào một ký tự chữ Hán, hệ thống sẽ xác định chỉ mục chính xác của ký tự đó trong văn bản gốc.
  - Nếu đây là lượt click đầu tiên, chỉ mục này được đặt làm điểm đầu (`selectedCharStart`). Lượt click thứ hai (hoặc click giữ Shift di chuyển) sẽ đặt làm điểm cuối (`selectedCharEnd`).
  - Hệ thống cắt chuỗi con tương ứng từ chữ Hán gốc để nạp vào form chỉnh sửa, cho phép tạo từ điển mới cho các cụm từ nằm ngoài ranh giới cắt chữ mặc định của thuật toán.

### 8.3. Hệ thống phím tắt biên tập từ điển (Hotkeys)
- Lắng nghe sự kiện `keydown` trên phạm vi đối tượng window.
- Nếu sự kiện phát sinh khi tiêu điểm đang nằm trong thẻ `input` hoặc `textarea`, hệ thống sẽ bỏ qua để không cản trở việc nhập liệu bình thường.
- Khi tiêu điểm nằm ngoài ô nhập liệu, phím tắt sẽ hoạt động:
  - **Ấn phím `V` / `v`:** Kích hoạt gửi API cập nhật nghĩa vào từ điển **VietPhrase**.
  - **Ấn phím `N` / `n`:** Kích hoạt gửi API cập nhật nghĩa vào từ điển **Names**.
  - **Ấn phím `P` / `p`:** Kích hoạt gửi API cập nhật nghĩa vào từ điển **Hán Việt**.
- Sau khi cập nhật thành công, hệ thống gửi sự kiện emit `update-stats` để cập nhật số lượng từ trên thanh tiêu đề và gọi hàm dịch lại tự động (`translateText(true)`) với tham số giữ nguyên vùng chọn hiện tại, giúp cập nhật bản dịch mới lập tức mà không mất tiêu điểm biên dịch.

---

## 9. Hướng dẫn Khởi chạy & Khắc phục Sự cố

### 9.1. Khởi chạy dự án
* Làm theo hướng dẫn cài đặt trong [README.md](file:///D:/LT/PyQTrans/README.md).
* Khuyến khích sử dụng chế độ build frontend tĩnh (`npm run build`) và khởi chạy thông qua `python main.py` ở thư mục gốc để giảm thiểu hao phí tài nguyên mạng do chạy hai cổng độc lập.

### 9.2. Khắc phục sự cố thường gặp

#### 1. Lỗi không tải được từ điển (CRITICAL: Failed to load dictionaries)
- **Nguyên nhân:** Thiếu các file từ điển trong thư mục `data/`.
- **Cách xử lý:** Đảm bảo thư mục `data/` ở thư mục gốc chứa tối thiểu 3 tệp tin: `VietPhrase.txt`, `Names.txt`, và `ChinesePhienAmWords.txt`. Nếu thiếu tệp nào, hệ thống sẽ không thể khởi tạo bộ dịch và báo lỗi trên cửa sổ terminal.

#### 2. Lỗi lệch chỉ mục Hover Highlight sau khi bôi đen / chèn văn bản Latin
- **Nguyên nhân:** Giao thức chuẩn hóa khoảng trắng gặp xung đột khi văn bản gốc chứa quá nhiều ký tự khoảng trắng bản địa liên tục.
- **Cách xử lý:** Bật tùy chọn thuật toán **SMART** trong tab Cài đặt dịch để công cụ tiền xử lý tự động tính toán lại symmetrical mapping trước khi phân đoạn mã thông tin.
