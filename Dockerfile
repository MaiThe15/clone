# Sử dụng Python 3.9 bản nhẹ
FROM python:3.9-slim

# Thiết lập thư mục làm việc
WORKDIR /app

# Cài đặt các thư viện cần thiết
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy toàn bộ code vào trong Docker
COPY . .

# Cấp quyền thực thi cho file script pipeline
RUN chmod +x run_pipeline.sh

# Mở cổng cho Streamlit
EXPOSE 8501

# Lệnh chạy mặc định
CMD ["bash", "run_pipeline.sh"]

