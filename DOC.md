# Tài liệu Kỹ thuật PyQTrans Web 2.0

Chào mừng bạn đến với tài liệu kỹ thuật chi tiết của hệ thống **PyQTrans** — Trình dịch Trung - Việt thông minh, hiện đại tối ưu hóa cho dịch truyện (VietPhrase & Hán Việt).

Tài liệu này bao gồm sơ đồ kiến trúc, luồng hoạt động của hệ thống từ Backend đến Frontend, các thuật toán lõi, chi tiết API và hướng dẫn vận hành.

---

## 1. Tổng quan Kiến trúc Hệ thống

PyQTrans được thiết kế theo mô hình client-server tách biệt (Decoupled Client-Server Architecture):

```mermaid
graph TD
    subgraph Frontend [Vue.js 3 Frontend]
        App[App.vue - Main Hub]
        TransTab[TranslateTab.vue - 3-Pane View]
        DictTab[DictManagerTab.vue - Editor]
        SetTab[SettingsTab.vue - Options]
        APIClient[services/api.js - Axios Client]
    end

    subgraph Backend [FastAPI Backend]
        API[main.py - FastAPI Application]
        Routes[api/routes.py - Router]
        Translator[core/translator.py - Engine]
        LuatNhan[core/luat_nhan.py - Rules Engine]
        Loader[core/dict_loader.py - Dictionary Loader]
    end

    subgraph Dictionaries [Tệp Từ điển gốc]
        VP[VietPhrase.txt]
        Names[Names.txt]
        HV[ChinesePhienAmWords.txt]
        LN[LuatNhan.txt]
    end

    App --> TransTab & DictTab & SetTab
    TransTab & DictTab --> APIClient
    APIClient -- HTTP Requests --> API
    API --> Routes
    Routes --> Translator
    Translator --> LuatNhan & Loader
    Loader --> Dictionaries
```

---

## 2. Cấu trúc Thư mục Dự án

```text
PyQTrans/
├── backend/                  # Mã nguồn Backend (FastAPI)
│   ├── api/                  # Khai báo Router & Schema dữ liệu
│   │   ├── models.py         # Pydantic Schemas
│   │   └── routes.py         # RESTful API Endpoints
│   ├── core/                 # Lõi Translator & Thuật toán Dịch
│   │   ├── constants.py      # Enums, Dataclasses & Hằng số
│   │   ├── dict_loader.py    # Trình nạp từ điển định dạng KEY=VALUE
│   │   ├── luat_nhan.py      # Công cụ dịch Quy luật (Luật Nhân)
│   │   ├── translator.py     # Thuật toán ghép từ, dịch thông minh
│   │   ├── translator_instance.py # Singleton Instance của Translator
│   │   └── utils.py          # Hàm tiện ích xử lý chuỗi Unicode CJK
│   └── main.py               # Tệp khởi chạy server FastAPI
├── frontend/                 # Mã nguồn Frontend (Vue 3, Vite, Axios)
│   ├── src/
│   │   ├── assets/           # Logo & Tài nguyên tĩnh
│   │   ├── components/       # Các Tab Giao diện
│   │   │   ├── TranslateTab.vue    # Tab Dịch & Tra cứu tương tác
│   │   │   ├── DictManagerTab.vue  # Tab Quản lý & Sửa từ điển
│   │   │   └── SettingsTab.vue     # Tab Cấu hình dịch
│   │   ├── services/
│   │   │   └── api.js        # Cấu hình API Client (Axios)
│   │   ├── App.vue           # Quản lý Trạng thái & Giao diện chính
│   │   ├── main.js           # Điểm khởi đầu của ứng dụng Vue
│   │   └── style.css         # Thiết kế CSS Cyberpunk Glassmorphism
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
├── ChinesePhienAmWords.txt   # Từ điển Phiên âm Hán Việt
├── VietPhrase.txt            # Từ điển VietPhrase gốc
├── Names.txt                 # Từ điển Tên riêng (Nhân vật, Địa danh)
├── LuatNhan.txt              # Từ điển Quy luật (Luật nhân biến đổi)
├── TODO.md                   # Tiến độ phát triển dự án
└── DOC.md                    # Tài liệu này
```

---

## 3. Luồng dịch thuật Backend & Thuật toán Lõi

Khi một yêu cầu dịch được gửi từ Frontend đến `/api/translate`, hệ thống thực hiện qua các bước chuẩn hóa và phân tích sau:

### 3.1. Chuẩn hóa Văn bản Nguồn (Standardization)
Để đảm bảo thuật toán khớp từ điển hoạt động chính xác, chuỗi đầu vào tiếng Trung được chuẩn hóa bằng phương thức `standardize_with_mapping`:
- Chuyển đổi các dấu câu bản địa Trung Quốc sang dấu câu Latin tương ứng (ví dụ: `，` thành `, `, `。` thành `.`).
- Thu gọn nhiều khoảng trắng liên tục thành một khoảng trắng đơn.
- **Ánh xạ Chỉ mục gốc (Symmetrical Mapping)**: Tạo bản đồ lưu lại vị trí của từng ký tự sau khi chuẩn hóa về chỉ mục gốc trong chuỗi văn bản ban đầu. Việc này cho phép hiển thị tương tác đồng bộ (hover/highlight) chính xác giữa văn bản dịch và văn bản gốc.

### 3.2. Token hóa (Tokenization)
Văn bản chuẩn hóa được chia thành các phân đoạn xen kẽ chữ Hán và ký tự Latin/chữ số bằng hàm `tokenize_latin_chinese`. Các phân đoạn Latin được giữ nguyên, chỉ các khối ký tự CJK (chữ Hán) mới được đưa vào công cụ dịch.

### 3.3. Quy trình Dịch của Bộ dịch (Translation Pipeline)
Đối với từng khối ký tự chữ Hán, bộ dịch thực hiện:

1. **Khớp từ điển Names (Tên riêng)**:
   - Tra cứu ưu tiên trước (nếu bật cấu hình `prioritizeNames`).
   - Quét tham lam dài nhất trước (Longest Match) để phát hiện danh từ riêng và bóc tách chúng ra trước để tránh bị dịch nhầm thành các cụm từ thông dụng.
2. **Khớp từ điển Luật Nhân (Quy luật biến đổi)**:
   - Các luật nhân dạng `{0}子=con {0}` hay `最{0}=nhất {0}` được dịch bằng Engine Regular Expression động trong [luat_nhan.py](file:///E:/LT/Transtesst/backend/core/luat_nhan.py).
3. **Phân đoạn & Khớp VietPhrase**:
   - Sử dụng một trong hai thuật toán:
     - **Longest Match**: Thuật toán tham lam cổ điển, cố gắng khớp cụm từ dài nhất tìm thấy trong từ điển từ vị trí hiện tại.
     - **SMART Algorithm**: Thuật toán thông minh đánh giá ngữ cảnh. Nếu việc dịch một từ ngắn hơn tạo cơ hội cho các chữ tiếp theo tạo thành một cụm từ dài hơn (có điểm tin cậy cao hơn), nó sẽ phân bổ ranh giới phân tách từ tối ưu hơn để tránh dịch cụ thể hóa sai nghĩa.
4. **Phục dựng định dạng và Chữ in hoa**:
   - Nếu từ điển chứa nhiều nghĩa (phân tách bằng dấu gạch chéo `/`), tùy chọn cấu hình `wrap` quyết định việc bọc chúng trong dấu ngoặc vuông `[ ]`.
   - Viết hoa các chữ cái đầu tiên của câu hoặc danh từ riêng đúng cách.

---

## 4. API Endpoints (Hợp đồng dữ liệu)

### `POST /api/translate`
Thực hiện dịch văn bản tiếng Trung sang tiếng Việt.

* **Request Body**:
  ```json
  {
    "text": "教学楼",
    "mode": "vietphrase_one",
    "wrap": "none",
    "algorithm": "smart",
    "prioritize_names": true
  }
  ```
* **Response Body**:
  ```json
  {
    "text": "Lầu dạy học",
    "source_ranges": [{"start": 0, "length": 3}],
    "output_ranges": [{"start": 0, "length": 11}],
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
      }
    ]
  }
  ```

### `GET /api/dict/stats`
Lấy số lượng từ hiện có trong các từ điển hệ thống.
* **Response**:
  ```json
  {
    "names_count": 86324,
    "vietphrase_count": 684210,
    "han_viet_count": 13500,
    "luat_nhan_count": 142
  }
  ```

### `GET /api/dict/search`
Tìm kiếm từ khóa trong từ điển.
* **Params**: `q` (Từ khóa cần tìm), `dict_type` (vietphrase | names | han_viet | luat_nhan), `limit` (giới hạn số kết quả trả về).

### `POST /api/dict/{dict_type}`
Thêm hoặc cập nhật một mục trong từ điển chỉ định.
* **Request Body**: `{ "key": "chữ Hán", "value": "nghĩa tiếng Việt" }`

### `DELETE /api/dict/{dict_type}`
Xóa một từ khỏi từ điển chỉ định.
* **Query Params**: `key` (Từ khóa cần xóa).

---

## 5. Tương tác & Trạng thái tại Giao diện (Frontend)

Trang Web của PyQTrans được xây dựng trên một giao diện Single Page Application hiện đại với thiết kế Cyberpunk/Glassmorphism.

```mermaid
sequenceDiagram
    participant User as Người dùng
    participant UI as Giao diện Vue (TranslateTab)
    participant Clipboard as Clipboard Browser
    participant API as API Server (FastAPI)

    User->>UI: Dán chữ Hán & Click "Dịch văn bản"
    UI->>API: POST /api/translate (Payload cài đặt)
    API-->>UI: Trả về văn bản đã dịch & danh sách Tokens
    UI-->>User: Hiển thị 3 cột: Trung Quốc | VietPhrase | Hán Việt

    Note over UI, User: Đồng bộ Hover & Highlight
    User->>UI: Hover vào một Token bất kỳ
    UI->>UI: Đặt hoveredTokenId = token.id
    UI-->>User: Highlight đồng thời ở cả 3 Cột dịch thuật

    Note over UI, User: Quản lý từ điển nhanh
    User->>UI: Click chọn một Token hoặc bôi đen văn bản tự do
    UI->>UI: Nạp dữ liệu vào form biên tập chi tiết từ
    UI->>API: Tra cứu tự động nghĩa hiện tại trong từ điển
    API-->>UI: Cập nhật các badge định danh từ điển (VP, Names, HV)
    User->>UI: Chỉnh sửa nghĩa & bấm Lưu (hoặc nhấn Hotkeys: V, N, P)
    UI->>API: POST /api/dict/{type} (Ghi đè/thêm nghĩa mới)

    Note over UI, User: Sao chép nhanh văn bản
    User->>UI: Click "Sao chép" tại cột dịch
    UI->>Clipboard: Sao chép chuỗi ghép từ các Tokens
    UI->>UI: Đặt copiedState = true & hiển thị Notification Toast
    UI-->>User: Chuyển nút sang "Đã sao chép" trong 2 giây
```

### Các Tính năng Tương tác Đặc biệt:
1. **Đồng bộ Hover 3 Pane**: Sử dụng sự kiện `mouseenter` và `mouseleave` kết hợp thuộc tính `:class` động trong Vue để highlight đồng bộ từ tương ứng ở cả 3 pane (Chữ Hán gốc, VietPhrase, Hán Việt).
2. **Biên tập nhanh từ tại chỗ**:
   - Nhấp vào một token chữ Hán sẽ ngay lập tức điền từ đó vào biểu mẫu chỉnh sửa từ điển ở bên dưới.
   - Hỗ trợ các phím tắt nhanh (`V` để lưu VietPhrase, `N` để lưu Tên riêng, `P` để lưu Phiên âm) giúp tốc độ làm từ điển nhanh gấp 5 lần so với nhập liệu thủ công.
3. **Sao chép Một Click (New)**:
   - Các nút sao chép chuyên biệt đầu mỗi pane cho phép người dùng trích xuất văn bản tương ứng ra clipboard ngay lập tức.
   - Giao diện nút thay đổi trạng thái linh hoạt và trực quan (Micro-interaction), chuyển sang dấu check xanh lá `Đã sao chép` trước khi tự động quay lại ban đầu.

---

## 6. Hướng dẫn Chạy cục bộ (Local Setup)

### 6.1. Khởi chạy Backend (Python FastAPI)
1. Hãy chắc chắn rằng bạn đã ở thư mục gốc của dự án.
2. Cài đặt các gói phụ thuộc:
   ```bash
   pip install fastapi uvicorn pydantic
   ```
3. Chạy Server Backend:
   ```bash
   python -m uvicorn backend.main:app --reload --port 8000
   ```
   *Lưu ý: Server sẽ tự động nạp 4 từ điển lớn ở thư mục gốc khi khởi động.*

### 6.2. Khởi chạy Frontend (Vue 3 / Vite)
1. Di chuyển vào thư mục frontend:
   ```bash
   cd frontend
   ```
2. Cài đặt các thư viện phụ thuộc:
   ```bash
   npm install
   ```
3. Chạy môi trường phát triển (Dev server):
   ```bash
   npm run dev
   ```
4. Truy cập giao diện tại địa chỉ được cung cấp trên terminal (mặc định: `http://localhost:5173`). Giao diện sẽ tự động chuyển tiếp các yêu cầu dịch thuật tới API Backend tại cổng `8000`.
