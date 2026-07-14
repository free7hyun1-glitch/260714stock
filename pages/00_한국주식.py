import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta

# 페이지 설정
st.set_page_config(
    page_title="한국 AI·반도체 주식 분석기",
    page_icon="⚡",
    layout="wide"
)

st.title("⚡ 한국 AI · 반도체 대표주식 대시보드")
st.markdown("국내 반도체 대형주 및 AI 밸류체인(HBM, 온디바이스, 핵심 장비)의 실시간 주가와 기술적 지표를 분석합니다.")

# 사이드바 - 한국 AI/반도체 테마별 구성
st.sidebar.header("🇰🇷 반도체/AI 기업 선택")

krx_presets = {
    "삼성전자 (종합 반도체/파운드리)": "005930.KS",
    "SK하이닉스 (HBM/메모리 대장주)": "000660.KS",
    "한미반도체 (HBM TC 본더 필수장비)": "042700.KS",
    "리노공업 (온디바이스 AI 핀/소켓 테스트)": "058470.KQ",
    "이오테크닉스 (레이저 마킹/다이싱 장비)": "039030.KQ",
    "HPSP (고압 수소 어닐링 장비)": "403870.KQ",
    "가온칩스 (AI 디자인하우스 파트너)": "399720.KQ",
    "직접 입력 (6자리 코드+시장)": "CUSTOM"
}

selected_preset = st.sidebar.selectbox("테마별 핵심 종목", list(krx_presets.keys()))

if selected_preset == "직접 입력 (6자리 코드+시장)":
    raw_code = st.sidebar.text_input("종목코드 입력 (예: 005930)", "005930")
    market_type = st.sidebar.radio("소속 시장", ["코스피 (.KS)", "코스닥 (.KQ)"])
    ticker = f"{raw_code}.KS" if "코스피" in market_type else f"{raw_code}.KQ"
else:
    ticker = krx_presets[selected_preset]

# 조회 기간 설정
st.sidebar.subheader("📅 조회 기간")
today = datetime.today()
default_start = today - timedelta(days=365) # 기본 1년

start_date = st.sidebar.date_input("시작일", default_start)
end_date = st.sidebar.date_input("종료일", today)

# 지표 커스텀
st.sidebar.subheader("🛠️ 분석 지표 설정")
ma_fast = st.sidebar.slider("단기 이평선 (일)", 5, 50, 20)
ma_slow = st.sidebar.slider("장기 이평선 (일)", 10, 200, 60)
show_rsi = st.sidebar.checkbox("RSI (상대강도지수) 차트 추가", value=True)

# 데이터 로드 (한국 주식 최적화 캐싱)
@st.cache_data(ttl=1800) # 30분 단위 캐싱
def get_krx_data(symbol, start, end):
    try:
        # 야후 파이낸스는 한국 주식 데이터를 가져올 때 날짜 형식을 엄격히 따릅니다.
        df = yf.download(symbol, start=start, end=end)
        return df
    except Exception as e:
        st.error(f"데이터 조회 실패: 종목코드와 기간을 확인하세요. ({e})")
        return None

if start_date > end_date:
    st.sidebar.error("시작일이 종료일보다 늦을 수 없습니다.")
else:
    with st.spinner("KRX 시장에서 주가 정보를 가져오는 중..."):
        df = get_krx_data(ticker, start_date, end_date)

    if df is not None and not df.empty:
        # 야후 파이낸스 멀티인덱스 컬럼 정리
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        # 1. 원화 단위 정보 요약 (Key Metrics)
        last_close = int(df['Close'].iloc[-1])
        prev_close = int(df['Close'].iloc[-2]) if len(df) > 1 else last_close
        price_change = last_close - prev_close
        pct_change = (price_change / prev_close) * 100

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("현재가 (종가)", f"{last_close:,} 원")
        col2.metric("전일 대비 변동", f"{price_change:+,} 원", f"{pct_change:+.2f}%")
        col3.metric("기간 내 최고가", f"{int(df['High'].max()):,} 원")
        col4.metric("기간 내 최저가", f"{int(df['Low'].min()):,} 원")

        # 이동평균 및 RSI 계산
        df['MA_Fast'] = df['Close'].rolling(window=ma_fast).mean()
        df['MA_Slow'] = df['Close'].rolling(window=ma_slow).mean()

        if show_rsi:
            delta = df['Close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / (loss + 1e-10) # 0 나누기 방지
            df['RSI'] = 100 - (100 / (1 + rs))

        # 2. 인터랙티브 Plotly 멀티 차트 구현
        rows = 3 if show_rsi else 2
        row_heights = [0.6, 0.2, 0.2] if show_rsi else [0.7, 0.3]

        fig = make_subplots(
            rows=rows, cols=1, 
            shared_xaxes=True, 
            vertical_spacing=0.04,
            row_heights=row_heights
        )

        # Row 1: 한국 스타일 캔들스틱 (상승 빨강, 하락 파랑)
        fig.add_trace(go.Candlestick(
            x=df.index, open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'],
            name="주가",
            increasing_line_color='#FF3B30', increasing_fillcolor='#FF3B30', # 상승 빨강
            decreasing_line_color='#007AFF', decreasing_fillcolor='#007AFF'  # 하락 파랑
        ), row=1, col=1)

        # 이평선 트레이스 추가
        fig.add_trace(go.Scatter(x=df.index, y=df['MA_Fast'], name=f'{ma_fast}일 이동평균선', line=dict(color='#FFD60A', width=1.5)), row=1, col=1)
        fig.add_trace(go.Scatter(x=df.index, y=df['MA_Slow'], name=f'{ma_slow}일 이동평균선', line=dict(color='#30D158', width=1.5)), row=1, col=1)

        # Row 2: 거래량 바 차트
        fig.add_trace(go.Bar(
            x=df.index, y=df['Volume'], name="거래량", 
            marker_color='#8E8E93', opacity=0.6
        ), row=2, col=1)

        # Row 3: 기술적 보조지표 RSI
        if show_rsi:
            fig.add_trace(go.Scatter(x=df.index, y=df['RSI'], name="RSI (14)", line=dict(color='#BF5AF2', width=1.5)), row=3, col=1)
            fig.add_hline(y=70, line_dash="dash", line_color="#FF453A", annotation_text="과매수 (70)", row=3, col=1)
            fig.add_hline(y=30, line_dash="dash", line_color="#32D74B", annotation_text="과매도 (30)", row=3, col=1)
            fig.update_yaxes(range=[10, 90], row=3, col=1)

        # 레이아웃 고도화 (한국어 전용 맑은고딕/나눔고딕 폰트 패밀리 지정으로 깨짐 예방)
        fig.update_layout(
            title=f"📈 {selected_preset if selected_preset != '직접 입력 (6자리 코드+시장)' else ticker} 기술적 분석 차트",
            template="plotly_dark",
            height=750,
            xaxis_rangeslider_visible=False,
            margin=dict(l=60, r=40, t=60, b=40),
            font=dict(family="Malgun Gothic, Nanum Gothic, Apple SD Gothic Neo, sans-serif")
        )
        
        # 축 레이블 한글화 및 포맷팅
        fig.update_yaxes(tickformat=",.0f", title="가격 (원)", row=1, col=1)
        fig.update_yaxes(tickformat=",.0f", title="거래량", row=2, col=1)

        st.plotly_chart(fig, use_container_width=True)

        # 3. 데이터 테이블 섹션
        with st.expander("📊 상세 데이터 확인 및 엑셀 변환(CSV)"):
            st.markdown("최근 30거래일 기준 거래 데이터 명세입니다.")
            st.dataframe(df.tail(30).style.format("{:,.0f}", subset=['Open', 'High', 'Low', 'Close', 'Volume']), use_container_width=True)
            
            csv = df.to_csv().encode('utf-8')
            st.download_button(
                label="📁 전기간 데이터 다운로드 (CSV)",
                data=csv,
                file_name=f"KRX_{ticker}_data.csv",
                mime="text/csv"
            )
    else:
        st.info("데이터가 준비되지 않았습니다. 사이드바에서 올바른 종목과 일자를 선택했는지 확인하세요.")
