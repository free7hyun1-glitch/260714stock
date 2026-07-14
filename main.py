import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta

# 페이지 설정
st.set_page_config(
    page_title="인터랙티브 주식 분석 대시보드",
    page_icon="📈",
    layout="wide"
)

st.title("📈 인터랙티브 주식 데이터 분석기")
st.markdown("야후 파이낸스 데이터를 활용하여 실시간 주가 분석 및 기술적 지표를 시각화합니다.")

# 사이드바 설정 - 검색 및 옵션
st.sidebar.header("🔍 검색 및 설정")

# 인기 티커 추천 및 직접 입력
ticker_dict = {
    "애플 (AAPL)": "AAPL",
    "마이크로소프트 (MSFT)": "MSFT",
    "엔비디아 (NVDA)": "NVDA",
    "테슬라 (TSLA)": "TSLA",
    "삼성전자 (005930.KS)": "005930.KS",
    "직접 입력": "CUSTOM"
}

selected_preset = st.sidebar.selectbox("추천 주식 선택", list(ticker_dict.keys()))

if selected_preset == "직접 입력":
    ticker = st.sidebar.text_input("티커 심볼 입력 (예: AAPL, TSLA, 005930.KS)", "AAPL").upper()
else:
    ticker = ticker_dict[selected_preset]

# 날짜 범위 선택
today = datetime.today()
one_year_ago = today - timedelta(days=365)

start_date = st.sidebar.date_input("시작일", one_year_ago)
end_date = st.sidebar.date_input("종료일", today)

# 기술적 지표 설정
st.sidebar.subheader("🛠️ 기술적 지표 추가")
ma_fast = st.sidebar.number_input("단기 이동평균선 (MA)", min_value=5, max_value=100, value=20)
ma_slow = st.sidebar.number_input("장기 이동평균선 (MA)", min_value=10, max_value=200, value=50)
show_rsi = st.sidebar.checkbox("RSI 지표 보기", value=True)

# 데이터 불러오기 함수
@st.cache_data(ttl=3600)  # 1시간 동안 캐시 유지
def load_data(symbol, start, end):
    try:
        df = yf.download(symbol, start=start, end=end)
        return df
    except Exception as e:
        st.error(f"데이터를 불러오는 중 오류가 발생했습니다: {e}")
        return None

if start_date > end_date:
    st.error("시작일은 종료일보다 빨라야 합니다.")
else:
    with st.spinner("야후 파이낸스에서 데이터를 가져오는 중..."):
        df = load_data(ticker, start_date, end_date)

    if df is not None and not df.empty:
        # 다중 인덱스 컬럼 문제 방지를 위한 단일화
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        # 1. 요약 정보 (Key Metrics)
        last_close = df['Close'].iloc[-1]
        prev_close = df['Close'].iloc[-2] if len(df) > 1 else last_close
        price_change = last_close - prev_close
        pct_change = (price_change / prev_close) * 100

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("최근 종가", f"${last_close:,.2f}" if "KS" not in ticker else f"{int(last_close):,}원")
        col2.metric("전일 대비 변동폭", f"${price_change:,.2f}" if "KS" not in ticker else f"{int(price_change):,}원", f"{pct_change:+.2f}%")
        col3.metric("기간 내 최고가", f"${df['High'].max():,.2f}" if "KS" not in ticker else f"{int(df['High'].max()):,}원")
        col4.metric("기간 내 최저가", f"${df['Low'].min():,.2f}" if "KS" not in ticker else f"{int(df['Low'].min()):,}원")

        # 데이터 계산
        df[f'MA_{ma_fast}'] = df['Close'].rolling(window=ma_fast).mean()
        df[f'MA_{ma_slow}'] = df['Close'].rolling(window=ma_slow).mean()

        # RSI 계산
        if show_rsi:
            delta = df['Close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            df['RSI'] = 100 - (100 / (1 + rs))

        # 2. 메인 차트 그리기 (Plotly)
        # RSI 포함 여부에 따라 서브플롯 행 수 결정
        rows = 3 if show_rsi else 2
        row_heights = [0.6, 0.2, 0.2] if show_rsi else [0.7, 0.3]

        fig = make_subplots(
            rows=rows, 
            cols=1, 
            shared_xaxes=True, 
            vertical_spacing=0.05,
            row_heights=row_heights
        )

        # Row 1: 캔들스틱 차트
        fig.add_trace(go.Candlestick(
            x=df.index,
            open=df['Open'],
            high=df['High'],
            low=df['Low'],
            close=df['Close'],
            name="주가 (OHLC)"
        ), row=1, col=1)

        # 이동평균선 추가
        fig.add_trace(go.Scatter(x=df.index, y=df[f'MA_{ma_fast}'], mode='lines', name=f'{ma_fast}일 MA', line=dict(width=1.5)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df[f'MA_{ma_slow}'], mode='lines', name=f'{ma_slow}일 MA', line=dict(width=1.5)), row=1, col=1)

        # Row 2: 거래량 (Volume)
        fig.add_trace(go.Bar(
            x=df.index,
            y=df['Volume'],
            name="거래량",
            marker_color='orange',
            opacity=0.7
        ), row=2, col=1)

        # Row 3: RSI 지표
        if show_rsi:
            fig.add_trace(go.Scatter(x=df.index, y=df['RSI'], mode='lines', name="RSI (14)", line=dict(color='purple')), row=3, col=1)
            # 과매수/과매도 기준선
            fig.add_hline(y=70, line_dash="dash", line_color="red", annotation_text="과매수 (70)", row=3, col=1)
            fig.add_hline(y=30, line_dash="dash", line_color="green", annotation_text="과매도 (30)", row=3, col=1)
            fig.update_yaxes(range=[10, 90], row=3, col=1)

        # 레이아웃 스타일 설정
        fig.update_layout(
            title=f"{ticker} 주가 분석 차트",
            yaxis_title="가격",
            yaxis2_title="거래량",
            yaxis3_title="RSI" if show_rsi else None,
            xaxis_rangeslider_visible=False,  # 아래쪽 슬라이더 숨김 (깔끔하게)
            height=700,
            template="plotly_dark",
            margin=dict(l=50, r=50, t=50, b=50)
        )

        st.plotly_chart(fig, use_container_width=True)

        # 3. 데이터 테이블 보기
        with st.expander("📊 원본 데이터 및 다운로드"):
            st.dataframe(df.tail(30), use_container_width=True)
            csv = df.to_csv().encode('utf-8')
            st.download_button(
                label="CSV 파일 다운로드",
                data=csv,
                file_name=f"{ticker}_stock_data.csv",
                mime="text/csv"
            )
            
    else:
        st.warning("데이터를 찾을 수 없습니다. 티커 이름이나 인터넷 연결을 확인해 주세요.")
