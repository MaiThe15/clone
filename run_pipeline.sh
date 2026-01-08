#!/bin/bash

echo "--- BẮT ĐẦU XỬ LÝ DỮ LIỆU ---"

# 1. Chuyển đổi tick sang nến 1 phút
# (Đảm bảo file này xuất ra file mà file sau đọc được, ví dụ: ohlc_1m.csv)
python tick_to_1m.py

echo "--- ĐANG TÍNH TOÁN RSI & BB ---"

# 2. Tính toán chỉ báo
python analysis_rsi_bb.py

echo "--- KHỞI ĐỘNG DASHBOARD ---"

# 3. Chạy web
streamlit run app_dashboard.py --server.address=0.0.0.0
