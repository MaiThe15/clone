# Financial Data Analysis & Dashboard Pipeline

Dự án này là một hệ thống tự động hóa hoàn toàn bằng Docker, thực hiện quy trình:
1. **Xử lý dữ liệu:** Chuyển đổi dữ liệu Tick (Raw) sang nến 1 phút (OHLC 1M).
2. **Phân tích kỹ thuật:** Tính toán chỉ báo RSI và Bollinger Bands.
3. **Hiển thị (Visualization):** Tự động khởi chạy Dashboard tương tác để xem biểu đồ và kết quả phân tích.

## 📂 Cấu trúc dự án

- **input.csv**: File dữ liệu đầu vào (Cần đổi tên từ file raw gốc).
- **tick_to_1m.py**: Script chuyển đổi dữ liệu Tick -> 1 Minute.
- **analysis_rsi_bb.py**: Script tính toán chỉ báo kỹ thuật (RSI, BB).
- **app_dashboard.py**: Giao diện Dashboard (viết bằng Streamlit).
- **run_pipeline.sh**: Script điều phối tự động chạy 3 file trên theo thứ tự.
- **Dockerfile & docker-compose.yml**: Cấu hình môi trường chạy ảo hóa.

## 🚀 Yêu cầu hệ thống

- [Docker](https://docs.docker.com/get-docker/) đã được cài đặt.
- [Docker Compose](https://docs.docker.com/compose/install/) (thường đi kèm với Docker Desktop/Engine mới nhất).

## 🛠 Hướng dẫn chạy (Quick Start)

### Bước 1: Chuẩn bị dữ liệu
Copy file dữ liệu gốc của bạn vào thư mục này và đổi tên thành **`input.csv`**.
*(Hệ thống mặc định đọc file có tên là `input.csv`)*.

### Bước 2: Khởi chạy hệ thống
Mở Terminal tại thư mục dự án và chạy lệnh sau:

```bash
sudo docker compose up --build
