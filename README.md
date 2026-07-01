# 🐉 PyQTrans v2.0 — Trình Dịch Trung-Việt Thông Minh & Hiện Đại

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.80%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Vue.js](https://img.shields.io/badge/Vue.js-3.x-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)
[![Vite](https://img.shields.io/badge/Vite-8.x-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

**PyQTrans v2.0** là công cụ dịch thuật Trung - Việt chuyên nghiệp, tối ưu hóa đặc biệt cho dịch truyện (VietPhrase & Hán Việt). Hệ thống kết hợp khả năng xử lý ngôn ngữ của Backend **FastAPI** và giao diện tương tác thời gian thực mượt mà của **Vue 3** với phong cách **Warm Parchment & Editorial Ink** (Giao diện giấy màu kem/giấy da ấm áp và chữ đen mực in thanh lịch, thiết kế phẳng Flat UI, không bo góc 0px).

---

## 📖 Mục lục
- [🚀 Tính năng nổi bật](#-tính-năng-nổi-bật)
- [🛠️ Công nghệ sử dụng](#-công-nghệ-sử-dụng)
- [📂 Cấu trúc thư mục](#-cấu-trúc-thư-mục)
- [📦 Hướng dẫn cài đặt và khởi chạy](#-hướng-dẫn-cài-đặt-và-khởi-chạy)
- [⌨️ Phím tắt & Thao tác tương tác nhanh](#-phím-tắt--thao-tác-tương-tác-nhanh)
- [🧠 Thuật toán & Luồng xử lý lõi](#-thuật-toán--luồng-xử-lý-lõi)
- [🌐 Tài liệu API Endpoints](#-tài-liệu-api-endpoints)
- [📄 Tài liệu liên quan](#-tài-liệu-liên-quan)

---

## 🚀 Tính năng nổi bật

- **Giao diện 3 cột chuyên nghiệp:** Hiển thị song song ba cột tương ứng: **Chữ Hán gốc**, **Dịch VietPhrase**, và **Phiên âm Hán Việt**.
- **Đồng bộ Hover & Highlight:** Rê chuột vào một từ ở bất kỳ cột nào sẽ tự động làm nổi bật từ tương ứng ở cả 3 cột, giúp người dịch dễ dàng đối chiếu và tra cứu ngữ cảnh.
- **Thuật toán ghép từ thông minh (SMART):** Ngoài thuật toán khớp từ tham lam dài nhất (Longest Match), PyQTrans cung cấp thuật toán **SMART** giúp đánh giá ngữ cảnh xung quanh để phân ranh giới từ tối ưu, giảm thiểu sai sót khi dịch các từ ghép phức tạp.
- **Quản lý từ điển trực tiếp & Tiện lợi:**
  - Tra cứu và thêm/sửa/xóa từ điển hệ thống ngay trên giao diện dịch.
  - Phân loại trực quan nguồn gốc từ dịch qua các badge màu sắc (VietPhrase, Names, Hán Việt...).
- **Tra cứu từ điển ngoài phụ trợ:** Hỗ trợ tìm kiếm từ khóa trong các từ điển bổ sung **CC-CEDICT** (Trung - Anh) và **Thiều Chửu** (Giải nghĩa Hán tự) trực tiếp qua popover tra cứu nhanh.
- **Thiết kế Flat UI sang trọng:** Giao diện Warm Parchment & Editorial Ink (Theme sáng phẳng, 0px border-radius) tối ưu cho việc đọc văn bản trong thời gian dài mà không mỏi mắt.
- **Sao chép 1-Click thông minh:** Hỗ trợ các nút sao chép nhanh kết hợp các chuyển động mượt mà (micro-interactions) cho từng cột văn bản.

---

## 🛠️ Công nghệ sử dụng

### Backend (Python FastAPI)
- **FastAPI / Uvicorn:** Cung cấp RESTful API tốc độ cao, hỗ trợ tự động tải từ điển lúc khởi động.
- **Pydantic:** Xác thực dữ liệu chặt chẽ thông qua các mô hình dữ liệu.
- **RegEx Engine:** Xử lý các quy luật ngữ pháp và luật nhân biến đổi linh hoạt.

### Frontend (Vue.js 3)
- **Vue 3 (Composition API):** Quản lý trạng thái và giao diện Single Page Application (SPA).
- **Vite:** Công cụ build siêu tốc và tối ưu hóa tài nguyên tĩnh.
- **Axios:** Thực hiện giao tiếp mạng HTTP không đồng bộ với Backend.
- **Vanilla CSS (Editorial Style):** Giao diện phẳng, tông màu kem giấy cổ điển nhẹ nhàng và dễ chịu.

---

## 📂 Cấu trúc thư mục

```text
PyQTrans/
├── backend/                  # Mã nguồn Backend (FastAPI)
│   ├── api/                  # Định nghĩa API Routes & Pydantic Schemas
│   │   ├── models.py         # Pydantic Schemas (TranslateRequest, v.v.)
│   │   └── routes.py         # RESTful API Endpoints
│   ├── core/                 # Lõi xử lý ngôn ngữ & Thuật toán dịch
│   │   ├── constants.py      # Hằng số, cấu hình dịch và Enums
│   │   ├── dict_loader.py    # Nạp từ điển định dạng KEY=VALUE hoặc Luật Nhân
│   │   ├── luat_nhan.py      # Xử lý quy luật biến đổi (Luật Nhân Engine)
│   │   ├── translator.py     # Thuật toán ghép từ (Longest Match / SMART)
│   │   ├── translator_instance.py # Singleton của Translator
│   │   └── utils.py          # Xử lý chuỗi Unicode CJK, viết hoa, phân tách từ
│   └── main.py               # Điểm khởi chạy FastAPI
├── frontend/                 # Mã nguồn Frontend (Vue 3, Vite, Axios)
│   ├── src/
│   │   ├── components/       # Các Tab tính năng (Dịch, Từ điển, Cài đặt)
│   │   │   ├── TranslateTab.vue    # Tab dịch chính, giao diện 3 cột tương tác
│   │   │   ├── DictManagerTab.vue  # Quản lý từ điển hệ thống
│   │   │   └── SettingsTab.vue     # Cấu hình dịch thuật
│   │   ├── services/
│   │   │   └── api.js        # Cấu hình API Client (Axios)
│   │   ├── App.vue           # Quản lý giao diện chính & thanh điều hướng
│   │   ├── main.js           # Điểm khởi đầu Vue
│   │   └── style.css         # Thiết kế CSS Warm Parchment & Flat UI
│   ├── package.json          # Quản lý thư viện Node.js
│   └── vite.config.js
├── data/                     # Thư mục chứa các tệp từ điển gốc (.txt)
│   ├── VietPhrase.txt        # Từ điển VietPhrase gốc
│   ├── Names.txt             # Từ điển Tên riêng (nhân vật, địa danh)
│   ├── ChinesePhienAmWords.txt # Từ điển phiên âm Hán Việt đơn chữ
│   ├── LuatNhan.txt          # Từ điển quy luật ngữ pháp
│   ├── ThieuChuu.txt         # Từ điển Thiều Chửu bổ sung
│   └── cedict_ts.u8          # Từ điển CC-CEDICT bổ sung
├── main.py                   # Script khởi chạy nhanh toàn cục (Backend + Browser)
├── requirements.txt          # Danh sách thư viện Python cần thiết
├── DOC.md                    # Tài liệu kỹ thuật chi tiết
└── TODO.md                   # Nhật ký phát triển và danh sách công việc
```

---

## 📦 Hướng dẫn cài đặt và khởi chạy

Yêu cầu tiên quyết:
- Đã cài đặt **Python 3.8+**
- Đã cài đặt **Node.js 16+** (dành cho việc phát triển/build frontend)

### 1. Khởi chạy nhanh toàn bộ dự án (Khuyên dùng)
Trong chế độ này, tài nguyên tĩnh của Frontend sẽ được build và Backend FastAPI sẽ phục vụ giao diện trực tiếp trên một cổng duy nhất (`8000`), đồng thời tự động mở trình duyệt web.

**Bước 1:** Cài đặt các thư viện Python:
```bash
pip install -r requirements.txt
```

**Bước 2:** Di chuyển vào thư mục frontend, cài đặt dependencies và build dự án:
```bash
cd frontend
npm install
npm run build
cd ..
```

**Bước 3:** Chạy tập tin khởi động chính ở thư mục gốc:
```bash
python main.py
```
Hệ thống sẽ tải toàn bộ từ điển, khởi chạy server tại `http://127.0.0.1:8000` và tự động mở trình duyệt web của bạn.

---

### 2. Khởi chạy độc lập (Chế độ phát triển)
Sử dụng khi bạn muốn phát triển hoặc thay đổi mã nguồn và cần tính năng Hot Reload.

**Chạy Backend (FastAPI):**
```bash
python -m uvicorn backend.main:app --reload --port 8000
```
*Tài liệu API tương tác Swagger UI sẽ khả dụng tại: `http://127.0.0.1:8000/docs`*

**Chạy Frontend (Vite Dev Server):**
```bash
cd frontend
npm install
npm run dev
```
*Truy cập giao diện phát triển tại: `http://localhost:5173`. Vite sẽ tự động proxy các yêu cầu dịch sang cổng `8000`.*

---

## ⌨️ Phím tắt & Thao tác tương tác nhanh

Để tối ưu hóa năng suất dịch thuật và quản lý từ điển, PyQTrans cung cấp các tương tác chuột và phím tắt thông minh trong tab [Dịch thuật](file:///D:/LT/PyQTrans/frontend/src/components/TranslateTab.vue):

### Thao tác Chuột tại Cột dịch
| Thao tác | Hành động | Mục đích |
| :--- | :--- | :--- |
| **Click thường / Ctrl + Click** | Chọn cả cụm từ/từ đang bấm | Chọn toàn bộ cụm VietPhrase/Hán Việt chứa ký tự đó và tự động điền vào biểu mẫu biên tập từ điển bên dưới. |
| **Shift + Click** | Chọn chính xác vị trí ký tự tiếng Trung đơn lẻ | Cho phép người dùng tùy chọn chính xác khoảng ký tự (start to end) trong cụm từ lớn để tạo nghĩa mới. |
| **Bôi đen tự do trong Textarea gốc** | Chọn văn bản tự do | Điền đoạn chữ đã chọn vào form biên tập từ điển và kích hoạt tra cứu nhanh. |

### Phím tắt khi đang chỉnh sửa từ điển
Khi con trỏ chuột không nằm trong các ô nhập liệu (input/textarea) của giao diện, bạn có thể ấn nhanh các phím sau để lưu nghĩa vào từ điển đích ngay lập tức:
- **Phím `V`:** Lưu nhanh cụm từ vào từ điển **VietPhrase**.
- **Phím `N`:** Lưu nhanh cụm từ vào từ điển **Names (Tên riêng)**.
- **Phím `P`:** Lưu nhanh cụm từ vào từ điển **Phiên âm Hán Việt**.

---

## 🧠 Thuật toán & Luồng xử lý lõi

Quy trình xử lý dịch thuật từ `/api/translate` diễn ra qua 4 giai đoạn chính được triển khai trong lớp [Translator](file:///D:/LT/PyQTrans/backend/core/translator.py#L35):

```mermaid
flowchart TD
    A[Văn bản gốc tiếng Trung] --> B[Chuẩn hóa văn bản & Ánh xạ chỉ mục gốc]
    B --> C[Phân đoạn Token gốc & Latin]
    C --> D[Khớp từ điển Names - Tham lam dài nhất]
    D --> E[Khớp từ điển Quy luật - Luật Nhân]
    E --> F[Dịch VietPhrase - Longest Match / SMART Algorithm]
    F --> G[Tái thiết lập định dạng & Viết hoa chữ đầu câu]
    G --> H[Kết quả đầu ra: Tokens tương tác & Text dịch]
```

1. **Chuẩn hóa & Symmetrical Mapping:** Lớp [Translator](file:///D:/LT/PyQTrans/backend/core/translator.py#L35) chuẩn hóa các dấu câu full-width sang half-width và lưu lại bản đồ vị trí chỉ mục gốc nhằm đảm bảo sự tương tác hover khớp chính xác tuyệt đối giữa 3 cột.
2. **Khớp từ điển ưu tiên:** Nếu bật cấu hình `prioritizeNames`, từ điển `Names.txt` được quét đầu tiên bằng phương thức đối sánh tham lam dài nhất để tránh dịch sai danh từ riêng thành nghĩa phổ thông.
3. **Luật nhân ngữ pháp:** Sử dụng công cụ regex động trong [LuatNhanEngine](file:///D:/LT/PyQTrans/backend/core/luat_nhan.py#L7) để dịch các quy luật ngữ pháp dạng `{0}子` hay `最{0}`.
4. **Thuật toán SMART:** Đánh giá điểm tin cậy (Confidence Score) của các liên kết từ xung quanh để đưa ra phương án phân từ tốt nhất thay vì luôn chọn cụm từ dài nhất một cách máy móc (giúp giải quyết tốt các trường hợp giao thoa cụm từ).

---

## 🌐 Tài liệu API Endpoints

Hệ thống cung cấp các REST API sau thông qua router được định nghĩa trong [backend/api/routes.py](file:///D:/LT/PyQTrans/backend/api/routes.py):

### 1. Dịch thuật
* **Endpoint:** `POST /api/translate`
* **Mô tả:** Dịch văn bản tiếng Trung sang tiếng Việt.
* **Mô hình yêu cầu:** [TranslateRequest](file:///D:/LT/PyQTrans/backend/api/models.py#L7)
* **Mô hình phản hồi:** [TranslateResponse](file:///D:/LT/PyQTrans/backend/api/models.py#L27)

### 2. Quản lý Từ điển
* **Endpoint:** `GET /api/dict/stats`
  * **Mô tả:** Lấy thông tin thống kê số lượng từ của tất cả từ điển hệ thống.
* **Endpoint:** `GET /api/dict/search`
  * **Mô tả:** Tìm kiếm từ khóa trong các từ điển (`vietphrase`, `names`, `han_viet`, `luat_nhan`).
* **Endpoint:** `GET /api/dict/lookup`
  * **Mô tả:** Tra cứu chi tiết một từ Hán tự trong từ điển Thiều Chửu và CC-CEDICT.
* **Endpoint:** `POST /api/dict/{dict_type}`
  * **Mô tả:** Thêm mới hoặc cập nhật một từ trong từ điển chỉ định.
* **Endpoint:** `DELETE /api/dict/{dict_type}`
  * **Mô tả:** Xóa một từ khỏi từ điển chỉ định.

---

## 📄 Tài liệu liên quan

- Để tìm hiểu sâu hơn về kiến trúc chi tiết, sơ đồ thiết kế và tài liệu API đầy đủ, vui lòng đọc [DOC.md](file:///D:/LT/PyQTrans/DOC.md).
- Để theo dõi tiến độ phát triển và các đầu việc cần làm, xem [TODO.md](file:///D:/LT/PyQTrans/TODO.md).
- Mã nguồn và các hằng số dịch thuật chính được cấu hình tại [backend/core/constants.py](file:///D:/LT/PyQTrans/backend/core/constants.py) và [backend/core/utils.py](file:///D:/LT/PyQTrans/backend/core/utils.py).
- Giao diện CSS được viết chi tiết tại [frontend/src/style.css](file:///D:/LT/PyQTrans/frontend/src/style.css).
