import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# 1. CẤU HÌNH TRANG (DARK MODE & WIDE)
st.set_page_config(
    page_title="Crypto AI Analyst",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- CSS TÙY CHỈNH ĐỂ GIAO DIỆN ĐẸP HƠN ---
st.markdown("""
<style>
    /* Chỉnh màu nền tổng thể nếu muốn style riêng, hoặc dựa vào theme mặc định của Streamlit */
    .stApp {
        background-color: #0e1117;
    }
    /* Style cho các Metric Card */
    div[data-testid="stMetric"] {
        background-color: #262730;
        border: 1px solid #464b5f;
        padding: 15px 0px 15px 20px;
        border-radius: 10px;
        color: white;
    }
    /* Chỉnh màu chữ Metric */
    div[data-testid="stMetricLabel"] {
        color: #babcbf;
    }
</style>
""", unsafe_allow_html=True)

# 2. LOAD DATA
FILE_PATH = "input.csv"

@st.cache_data
def load_data():
    # Giả lập dữ liệu hoặc đọc file thật
    try:
        df = pd.read_csv(FILE_PATH)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        return df.sort_values('timestamp')
    except:
        return None

df = load_data()

# --- SIDEBAR (THANH ĐIỀU KHIỂN) ---
with st.sidebar:
    st.title("🎛 Control Panel")
    st.info("Hệ thống phân tích Bitcoin tự động sử dụng RSI & Bollinger Bands.")
    
    if df is not None:
        min_date = df['timestamp'].min().date()
        max_date = df['timestamp'].max().date()
        
        # Bộ lọc thời gian
        st.subheader("Khoảng thời gian")
        start_date = st.date_input("Bắt đầu", min_date)
        end_date = st.date_input("Kết thúc", max_date)
        
        # Filter data theo ngày chọn
        mask = (df['timestamp'].dt.date >= start_date) & (df['timestamp'].dt.date <= end_date)
        filtered_df = df.loc[mask]
    else:
        filtered_df = None
        st.error("Chưa có file input.csv!")

# --- MAIN CONTENT ---
st.title("🚀 Crypto Trading Dashboard")

if filtered_df is not None and not filtered_df.empty:
    
    # --- PHẦN 1: METRICS (DẠNG CARD) ---
    st.markdown("### 1. Hiệu suất Chiến thuật")
    
    col1, col2, col3, col4 = st.columns(4)
    
    current_price = filtered_df['close'].iloc[-1]
    last_rsi = filtered_df['RSI'].iloc[-1]
    total_signals = filtered_df[filtered_df['Signal'] != 0].shape[0]
    
    # Tính lợi nhuận (nếu có cột Total_Profit)
    profit = filtered_df['Total_Profit'].iloc[-1] if 'Total_Profit' in filtered_df.columns else 0
    profit_delta = filtered_df['Total_Profit'].iloc[-1] - filtered_df['Total_Profit'].iloc[0] if 'Total_Profit' in filtered_df.columns else 0

    col1.metric("Giá BTC hiện tại", f"${current_price:,.2f}", delta_color="off")
    col2.metric("Lợi nhuận (PnL)", f"${profit:,.2f}", delta=f"{profit_delta:,.2f}")
    col3.metric("Số tín hiệu khớp", f"{total_signals} Lệnh")
    col4.metric("Chỉ báo RSI", f"{last_rsi:.2f}", delta="Quá mua" if last_rsi > 70 else ("Quá bán" if last_rsi < 30 else "Trung tính"), delta_color="inverse")

    st.markdown("---")

    # --- PHẦN 2: TABS (CHIA NỘI DUNG) ---
    tab1, tab2 = st.tabs(["📊 Biểu đồ Phân tích", "📝 Nhật ký Giao dịch"])

    with tab1:
        # Tạo biểu đồ phức hợp
        fig = make_subplots(
            rows=3, cols=1, 
            shared_xaxes=True, 
            vertical_spacing=0.03, 
            row_heights=[0.6, 0.2, 0.2],
            subplot_titles=("Price Action & Bollinger Bands", "RSI Momentum", "Account Growth")
        )

        # 1. Candlestick (Thay cho Line chart) - Chuyên nghiệp hơn
        fig.add_trace(go.Candlestick(
            x=filtered_df['timestamp'],
            open=filtered_df['open'] if 'open' in filtered_df.columns else filtered_df['close'], # Fallback nếu không có cột open
            high=filtered_df['high'] if 'high' in filtered_df.columns else filtered_df['close'],
            low=filtered_df['low'] if 'low' in filtered_df.columns else filtered_df['close'],
            close=filtered_df['close'],
            name='OHLC'
        ), row=1, col=1)

        # Bollinger Bands
        fig.add_trace(go.Scatter(x=filtered_df['timestamp'], y=filtered_df['UpperBand'], name='Upper BB', line=dict(color='rgba(0, 255, 255, 0.5)', width=1)), row=1, col=1)
        fig.add_trace(go.Scatter(x=filtered_df['timestamp'], y=filtered_df['LowerBand'], name='Lower BB', line=dict(color='rgba(0, 255, 255, 0.5)', width=1), fill='tonexty', fillcolor='rgba(0, 255, 255, 0.05)'), row=1, col=1)

        # Signals (Mũi tên to hơn, màu neon)
        buy_sigs = filtered_df[filtered_df['Signal'] == 1]
        sell_sigs = filtered_df[filtered_df['Signal'] == -1]
        
        fig.add_trace(go.Scatter(
            x=buy_sigs['timestamp'], y=buy_sigs['close'], mode='markers', 
            marker=dict(symbol='triangle-up', size=15, color='#00ff00', line=dict(width=2, color='white')),
            name='BUY ENTRY'
        ), row=1, col=1)
        
        fig.add_trace(go.Scatter(
            x=sell_sigs['timestamp'], y=sell_sigs['close'], mode='markers', 
            marker=dict(symbol='triangle-down', size=15, color='#ff0000', line=dict(width=2, color='white')),
            name='SELL ENTRY'
        ), row=1, col=1)

        # 2. RSI (Vùng 30-70 có màu)
        fig.add_trace(go.Scatter(x=filtered_df['timestamp'], y=filtered_df['RSI'], name='RSI', line=dict(color='#ffaa00')), row=2, col=1)
        fig.add_hrect(y0=30, y1=70, row=2, col=1, fillcolor="gray", opacity=0.2, line_width=0)
        fig.add_hline(y=70, line_dash="dot", row=2, col=1, line_color="red")
        fig.add_hline(y=30, line_dash="dot", row=2, col=1, line_color="green")

        # 3. Profit Line
        if 'Total_Profit' in filtered_df.columns:
            fig.add_trace(go.Scatter(x=filtered_df['timestamp'], y=filtered_df['Total_Profit'], name='Equity', line=dict(color='#00cc96', width=2), fill='tozeroy', fillcolor='rgba(0, 204, 150, 0.1)'), row=3, col=1)

        # Style chung cho biểu đồ (Dark Theme)
        fig.update_layout(
            height=800, 
            template="plotly_dark",
            margin=dict(l=20, r=20, t=40, b=20),
            xaxis_rangeslider_visible=False,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
        )
        
        st.plotly_chart(fig, use_container_width=True)

    with tab2:
        st.markdown("### 📋 Nhật ký tín hiệu chi tiết")
        # Chỉ lấy các cột quan trọng và format màu sắc
        log_df = filtered_df[filtered_df['Signal'] != 0].copy()
        
        # Hàm tô màu cho bảng
        def highlight_signal(val):
            color = '#28a745' if val == 1 else '#dc3545'
            return f'color: {color}; font-weight: bold'

        if not log_df.empty:
            st.dataframe(
                log_df[['timestamp', 'close', 'RSI', 'Signal', 'Total_Profit']].style.applymap(highlight_signal, subset=['Signal']),
                use_container_width=True,
                height=400
            )
        else:
            st.info("Không có tín hiệu giao dịch nào trong khoảng thời gian này.")

else:
    st.warning("Không có dữ liệu hiển thị. Vui lòng kiểm tra file input.csv")