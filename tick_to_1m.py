#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    col, to_timestamp, date_trunc,
    max as smax, min as smin, sum as ssum, count,
    lag, avg, stddev, when, row_number
)
from pyspark.sql.window import Window
import os
import glob
import shutil


def ensure_dirs():
    os.makedirs("data/raw", exist_ok=True)
    os.makedirs("data/processed", exist_ok=True)
    os.makedirs("data/processed_csv", exist_ok=True)


def build_spark():
    return (SparkSession.builder
            .appName("BTC-Tick-To-1m")
            .getOrCreate())


def read_and_clean_ticks(spark, inp_csv):
    """
    Expected CSV header:
      capture_time, symbol, price, volume, event_time
    """
    raw = (spark.read
           .option("header", True)
           .option("inferSchema", True)
           .csv(inp_csv))

    raw = (raw
           .withColumn("capture_time", to_timestamp(col("capture_time")))
           .withColumn("symbol", col("symbol").cast("string"))
           .withColumn("price", col("price").cast("double"))
           .withColumn("volume", col("volume").cast("double"))
           .withColumn("event_time", col("event_time").cast("long")))

    raw = (raw
           .dropna(subset=["capture_time", "symbol", "price", "volume"])
           .filter((col("price") > 0) & (col("volume") >= 0)))

    return raw


def ticks_to_1m_ohlcv(ticks_df):
    """
    Tick -> 1 minute OHLCV
    open/close lấy theo event_time (fallback capture_time)
    """
    df = ticks_df.withColumn("minute", date_trunc("minute", col("capture_time")))

    w_order_asc = (Window.partitionBy("symbol", "minute")
                   .orderBy(col("event_time").asc(), col("capture_time").asc()))
    w_order_desc = (Window.partitionBy("symbol", "minute")
                    .orderBy(col("event_time").desc(), col("capture_time").desc()))

    df2 = (df
           .withColumn("rn_asc", row_number().over(w_order_asc))
           .withColumn("rn_desc", row_number().over(w_order_desc)))

    open_df = (df2.filter(col("rn_asc") == 1)
               .select("symbol", "minute", col("price").alias("open")))

    close_df = (df2.filter(col("rn_desc") == 1)
                .select("symbol", "minute", col("price").alias("close")))

    agg_df = (df.groupBy("symbol", "minute")
              .agg(
                  smax("price").alias("high"),
                  smin("price").alias("low"),
                  ssum("volume").alias("volume"),
                  count("*").alias("tick_count")
              ))

    ohlcv = (agg_df
             .join(open_df, ["symbol", "minute"], "left")
             .join(close_df, ["symbol", "minute"], "left")
             .orderBy("symbol", "minute"))

    return ohlcv


def add_features(ohlcv):
    """
    Features:
      return_1m, ma_5, ma_10, volatility_5, label_up_1m
    """
    w = Window.partitionBy("symbol").orderBy("minute")
    w5 = Window.partitionBy("symbol").orderBy("minute").rowsBetween(-4, 0)
    w10 = Window.partitionBy("symbol").orderBy("minute").rowsBetween(-9, 0)

    out = (ohlcv
           .withColumn("prev_close", lag("close", 1).over(w))
           .withColumn("return_1m", (col("close") - col("prev_close")) / col("prev_close"))
           .withColumn("ma_5", avg("close").over(w5))
           .withColumn("ma_10", avg("close").over(w10))
           .withColumn("volatility_5", stddev("return_1m").over(w5))
           .withColumn("next_close", lag("close", -1).over(w))
           .withColumn("label_up_1m", when(col("next_close") > col("close"), 1).otherwise(0))
           .dropna(subset=["return_1m", "ma_5", "ma_10", "volatility_5"])
           .drop("prev_close", "next_close"))

    return out


def write_single_csv(df, tmp_dir, final_csv_path):
    """
    Spark CSV output là folder part-*.csv
    Hàm này coalesce(1) rồi rename thành 1 file .csv duy nhất.
    """
    # xoá file cũ nếu có
    if os.path.exists(final_csv_path):
        os.remove(final_csv_path)

    # xoá folder tmp nếu tồn tại
    if os.path.exists(tmp_dir):
        shutil.rmtree(tmp_dir)

    df.coalesce(1).write.mode("overwrite").option("header", True).csv(tmp_dir)

    part_files = glob.glob(os.path.join(tmp_dir, "part-*.csv"))
    if not part_files:
        raise RuntimeError(f"Không tìm thấy part-*.csv trong {tmp_dir}")
    shutil.move(part_files[0], final_csv_path)

    # dọn rác Spark
    shutil.rmtree(tmp_dir)


def main():
    ensure_dirs()

    # ==== PATH trên Linux local (trong thư mục project) ====
    INP = "data/raw/bitcoin_realtime_data.csv"

    OUT_BRONZE = "data/processed/btc_ticks_bronze_spark.parquet"
    OUT_OHLCV  = "data/processed/btc_1m_ohlcv_spark.parquet"        # ✅ thêm parquet OHLCV
    OUT_GOLD   = "data/processed/btc_1m_features_spark.parquet"

    OUT_OHLCV_CSV = "data/processed/btc_1m_ohlcv.csv"               # ✅ thêm CSV
    OUT_GOLD_CSV  = "data/processed/btc_1m_features.csv"

    spark = build_spark()

    # 1) Read + clean ticks
    ticks = read_and_clean_ticks(spark, INP)

    # 2) Save BRONZE parquet
    ticks.write.mode("overwrite").parquet(OUT_BRONZE)

    # 3) Tick -> 1m OHLCV
    ohlcv = ticks_to_1m_ohlcv(ticks)

    # ✅ Save OHLCV parquet
    ohlcv.write.mode("overwrite").parquet(OUT_OHLCV)

    # 4) Add features
    features = add_features(ohlcv)

    # 5) Save GOLD parquet
    features.write.mode("overwrite").parquet(OUT_GOLD)

    # ✅ Save CSV (single file)
    write_single_csv(ohlcv,   "data/processed_csv/tmp_ohlcv_csv",   OUT_OHLCV_CSV)
    write_single_csv(features,"data/processed_csv/tmp_features_csv",OUT_GOLD_CSV)

    print("✅ DONE")
    print("Bronze Parquet:", OUT_BRONZE)
    print("OHLCV  Parquet:", OUT_OHLCV)
    print("Gold   Parquet:", OUT_GOLD)
    print("OHLCV  CSV    :", OUT_OHLCV_CSV)
    print("Gold   CSV    :", OUT_GOLD_CSV)

    features.show(10, truncate=False)
    spark.stop()


if __name__ == "__main__":
    main()
