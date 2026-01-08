# print("--- CHƯƠNG TRÌNH BẮT ĐẦU CHẠY ---")

from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.window import Window

def main():
    # 1. Khởi tạo Spark Session
    spark = SparkSession.builder \
        .appName("CryptoAdvancedAnalysis") \
        .master("local[*]") \
        .getOrCreate()

    spark.sparkContext.setLogLevel("WARN")

    # 2. Đọc dữ liệu (Lấy từ kết quả bước Tiền xử lý)
    # Lưu ý: Đảm bảo đường dẫn này đúng với nơi bạn chạy lệnh submit
    input_path = "data/processed/btc_1m_ohlcv.csv" 
    print(f"Đang đọc dữ liệu từ: {input_path}")
    
    df = spark.read.option("header", "true").csv(input_path)

    # Đổi tên cột 'minute' (từ file csv) thành 'timestamp' để khớp với code bên dưới
    if "minute" in df.columns:
        df = df.withColumnRenamed("minute", "timestamp")

    # Cast dữ liệu sang kiểu số
    df = df.withColumn("close", F.col("close").cast("double")) \
           .withColumn("timestamp", F.col("timestamp").cast("timestamp"))

    # ---------------------------------------------------------
    # BƯỚC 1: TÍNH TOÁN BOLLINGER BANDS (20, 2)
    # ---------------------------------------------------------
    window_bb = Window.orderBy("timestamp").rowsBetween(-19, 0) # Cửa sổ 20 nến

    df = df.withColumn("SMA_20", F.avg("close").over(window_bb)) \
           .withColumn("STD_20", F.stddev("close").over(window_bb)) \
           .withColumn("UpperBand", F.col("SMA_20") + 2 * F.col("STD_20")) \
           .withColumn("LowerBand", F.col("SMA_20") - 2 * F.col("STD_20"))

    # ---------------------------------------------------------
    # BƯỚC 2: TÍNH TOÁN RSI (14)
    # ---------------------------------------------------------
    # RSI khó tính trên Big Data vì cần loop. Ở đây ta dùng xấp xỉ SMA cho đơn giản.
    
    # a. Tính thay đổi giá (Diff)
    w_lag = Window.orderBy("timestamp")
    df = df.withColumn("diff", F.col("close") - F.lag("close", 1).over(w_lag))

    # b. Tách Gain (Lãi) và Loss (Lỗ)
    df = df.withColumn("gain", F.when(F.col("diff") > 0, F.col("diff")).otherwise(0)) \
           .withColumn("loss", F.when(F.col("diff") < 0, -F.col("diff")).otherwise(0))

    # c. Tính Average Gain/Loss trong 14 cây nến gần nhất
    window_rsi = Window.orderBy("timestamp").rowsBetween(-13, 0)
    df = df.withColumn("avg_gain", F.avg("gain").over(window_rsi)) \
           .withColumn("avg_loss", F.avg("loss").over(window_rsi))

    # d. Tính RS và RSI
    # RSI = 100 - (100 / (1 + RS))
    df = df.withColumn("rs", F.col("avg_gain") / F.col("avg_loss")) \
           .withColumn("RSI", 100 - (100 / (1 + F.col("rs")))) \
           # Xử lý trường hợp chia cho 0 nếu avg_loss = 0
    df = df.fillna(100, subset=["RSI"]) 

    # ---------------------------------------------------------
    # BƯỚC 3: CHIẾN THUẬT KẾT HỢP (HYBRID STRATEGY)
    # ---------------------------------------------------------
    # MUA: Giá < LowerBand (Giá rẻ) VÀ RSI < 30 (Lực bán đã cạn - Quá bán)
    # BÁN: Giá > UpperBand (Giá đắt) VÀ RSI > 70 (Lực mua đã căng - Quá mua)
    
    df = df.withColumn("Signal", 
        F.when((F.col("close") < F.col("LowerBand")) & (F.col("RSI") < 30), 1)   # MUA MẠNH
         .when((F.col("close") > F.col("UpperBand")) & (F.col("RSI") > 70), -1)  # BÁN MẠNH
         .otherwise(0)
    )

    # ---------------------------------------------------------
    # BƯỚC 4: BACKTEST NHANH (TÍNH LÃI LỖ)
    # ---------------------------------------------------------
    # Lấy tín hiệu hôm qua để áp dụng cho giá hôm nay
    df = df.withColumn("Prev_Signal", F.lag("Signal", 1).over(w_lag))
    
    # PnL = (Giá nay - Giá xưa) * Hướng lệnh (1 hoặc -1)
    # Đây là mô phỏng đơn giản: Giả sử giữ lệnh đúng 1 phút rồi đóng.
    df = df.withColumn("Instant_PnL", (F.col("close") - F.lag("close", 1).over(w_lag)) * F.col("Prev_Signal"))

    # Tính tổng lợi nhuận tích lũy (Cumulative Profit)
    w_sum = Window.orderBy("timestamp").rowsBetween(Window.unboundedPreceding, 0)
    df = df.withColumn("Total_Profit", F.sum("Instant_PnL").over(w_sum))

    # ---------------------------------------------------------
    # BƯỚC 5: XUẤT KẾT QUẢ
    # ---------------------------------------------------------
    # Chọn các cột quan trọng để team Dashboard vẽ biểu đồ
    final_cols = ["timestamp", "close", "UpperBand", "LowerBand", "RSI", "Signal", "Total_Profit"]
    result_df = df.select(final_cols)

    print("=== KẾT QUẢ TÍN HIỆU (10 dòng có tín hiệu Mua/Bán) ===")
    result_df.filter(F.col("Signal") != 0).show(10, truncate=False)

    print("=== TỔNG KẾT HIỆU QUẢ ===")
    # Lấy giá trị Total_Profit ở dòng cuối cùng
    try:
        last_row = result_df.filter(F.col("Total_Profit").isNotNull()) \
                            .orderBy(F.col("timestamp").desc()).first()
        print(f"Tổng lợi nhuận giả định: {last_row['Total_Profit']:.2f} USD")
    except:
        print("Chưa đủ dữ liệu để tính lợi nhuận.")

    # Lưu file để team sau dùng
    output_path = "data/processed/btc_analysis_advanced.csv"
    # Coalesce(1) để gom về 1 file CSV cho dễ đọc (chỉ dùng khi dữ liệu < vài GB)
    result_df.coalesce(1).write.mode("overwrite").option("header", "true").csv(output_path)
    print(f"Đã lưu file kết quả tại: {output_path}")

    spark.stop()

if __name__ == "__main__":
    main()