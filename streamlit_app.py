#######################
# Import libraries
import streamlit as st
import pandas as pd
import altair as alt
import plotly.express as px

#######################
# Page configuration
st.set_page_config(
    page_title="US Population Dashboard",
    page_icon="🏂",
    layout="wide",
    initial_sidebar_state="expanded")

alt.themes.enable("default")

#######################
# CSS styling
st.markdown("""
<style>

/* page paddings */
[data-testid="block-container"] {
    padding-left: 2rem;
    padding-right: 2rem;
    padding-top: 1rem;
    padding-bottom: 0rem;
    margin-bottom: -7rem;
}

[data-testid="stVerticalBlock"] {
    padding-left: 0rem;
    padding-right: 0rem;
}

/* ===== KPI metric card ===== */
[data-testid="stMetric"] {
    background-color: #ffffff;     /* ← 흰색 카드 */
    color: #111111;                /* 본문 글자 */
    text-align: center;
    padding: 15px 0;
    border: 1px solid #eaeaea;     /* 은은한 테두리 */
    border-radius: 10px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.06);
}

[data-testid="stMetricLabel"] {
  display: flex;
  justify-content: center;
  align-items: center;
  color: #6b7280;                  /* 라벨 색상(회색) */
  font-weight: 600;
}

/* 일부 버전에서 값/델타가 별도 testid로 잡힐 수 있어 보강 */
div[data-testid="stMetricValue"] { color: #111111; }
div[data-testid="stMetricDelta"] { color: inherit; }

[data-testid="stMetricDeltaIcon-Up"],
[data-testid="stMetricDeltaIcon-Down"] {
    position: relative;
    left: 38%;
    -webkit-transform: translateX(-50%);
    -ms-transform: translateX(-50%);
    transform: translateX(-50%);
}

</style>
""", unsafe_allow_html=True)

#######################
# Load data
df_reshaped = pd.read_csv('radioStation.csv', encoding="cp949")  # 분석 데이터

#######################
# Sidebar
with st.sidebar:
    # ---------- 데이터 소스 ----------
    st.markdown("### 데이터 & 설정")
    enc = st.selectbox("CSV 인코딩", ["cp949", "euc-kr", "utf-8"], index=0,
                       help="업로드한 CSV가 한글일 경우 cp949/euc-kr을 먼저 시도하세요.")
    up = st.file_uploader("CSV 업로드 (컬럼: 공원명, 용도, 주소, 위도, 경도)", type=["csv"])

    # 업로드가 있으면 우선 사용, 없으면 상단 Load data에서 읽은 df_reshaped를 사용
    df = None
    if up is not None:
        try:
            df = pd.read_csv(up, encoding=enc)
        except Exception as e:
            st.error(f"업로드한 CSV를 읽는 중 오류가 발생했습니다: {e}")
    if df is None:
        df = df_reshaped.copy()

    # 기대 컬럼 확인
    expected_cols = {"공원명", "용도", "주소", "위도", "경도"}
    if not expected_cols.issubset(set(df.columns)):
        st.warning(
            "예상 컬럼이 없습니다. 실제 데이터에는 `공원명, 용도, 주소, 위도, 경도` 컬럼이 있어야 합니다.\n"
            "사이드바 필터는 데이터가 준비되면 자동으로 활성화됩니다."
        )
        st.stop()

    # ---------- 전처리(시도/시군구 파생, 좌표 정리) ----------
    def _parse_addr(addr: str):
        if pd.isna(addr):
            return pd.Series(["미상", "미상"])
        parts = str(addr).split()
        sido = parts[0] if len(parts) > 0 else "미상"
        sigungu = parts[1] if len(parts) > 1 else "미상"
        return pd.Series([sido, sigungu])

    if "시도" not in df.columns or "시군구" not in df.columns:
        df[["시도", "시군구"]] = df["주소"].apply(_parse_addr)

    for c in ["위도", "경도"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df[df["위도"].between(33, 39) & df["경도"].between(124, 132)].dropna(subset=["위도", "경도"])

    # 옵션 생성
    park_options = sorted(df["공원명"].dropna().unique().tolist())
    usage_all = df["용도"].astype(str).dropna().unique().tolist()
    usage_order = [u for u in ["2G", "3G", "4G", "5G"] if u in usage_all] or sorted(usage_all)
    sido_options = sorted(df["시도"].dropna().unique().tolist())

    # 최초 기본값
    if "filters_initialized" not in st.session_state:
        st.session_state.selected_parks = park_options
        st.session_state.selected_usage = usage_order
        st.session_state.selected_sido = sido_options
        st.session_state.selected_sigungu = []
        st.session_state.keyword = ""
        st.session_state.keyword_mode = "미적용"
        st.session_state.theme = "Blues"
        st.session_state.cluster = True
        st.session_state.rank_metric = "총량"
        st.session_state.filters_initialized = True

    # ---------- 필터 UI ----------
    st.markdown("### 필터")
    st.multiselect("공원 선택", options=park_options,
                   default=st.session_state.selected_parks, key="selected_parks")

    st.multiselect("세대(용도)", options=usage_order,
                   default=st.session_state.selected_usage, key="selected_usage")

    selected_sido = st.multiselect("시도", options=sido_options,
                                   default=st.session_state.selected_sido, key="selected_sido")

    if selected_sido:
        sigungu_opts = sorted(df[df["시도"].isin(selected_sido)]["시군구"].dropna().unique().tolist())
    else:
        sigungu_opts = sorted(df["시군구"].dropna().unique().tolist())
    st.multiselect("시군구", options=sigungu_opts,
                   default=st.session_state.selected_sigungu, key="selected_sigungu")

    st.text_input("주소 키워드", value=st.session_state.keyword, key="keyword")
    st.radio("키워드 적용", options=["포함", "제외", "미적용"],
             index=["포함", "제외", "미적용"].index(st.session_state.keyword_mode),
             key="keyword_mode", horizontal=True)

    st.markdown("---")
    st.selectbox("컬러 테마", ["Blues", "Viridis", "Plasma", "Cividis", "Greys"], key="theme")
    st.toggle("지도 마커 클러스터링", value=st.session_state.cluster, key="cluster")
    st.selectbox("랭킹 정렬 기준", ["총량", "5G 수", "5G 비중"], key="rank_metric")

    # ---------- 필터 초기화 ----------
    if st.button("필터 초기화"):
        st.session_state.selected_parks = park_options
        st.session_state.selected_usage = usage_order
        st.session_state.selected_sido = sido_options
        st.session_state.selected_sigungu = []
        st.session_state.keyword = ""
        st.session_state.keyword_mode = "미적용"
        st.session_state.theme = "Blues"
        st.session_state.cluster = True
        st.session_state.rank_metric = "총량"

    # ---------- 필터 적용 결과 저장(메인 패널에서 사용) ----------
    df_filtered = df.copy()
    if st.session_state.selected_parks:
        df_filtered = df_filtered[df_filtered["공원명"].isin(st.session_state.selected_parks)]
    if st.session_state.selected_usage:
        df_filtered = df_filtered[df_filtered["용도"].astype(str).isin(st.session_state.selected_usage)]
    if st.session_state.selected_sido:
        df_filtered = df_filtered[df_filtered["시도"].isin(st.session_state.selected_sido)]
    if st.session_state.selected_sigungu:
        df_filtered = df_filtered[df_filtered["시군구"].isin(st.session_state.selected_sigungu)]
    kw = st.session_state.keyword.strip()
    if kw and st.session_state.keyword_mode != "미적용":
        mask = df_filtered["주소"].astype(str).str.contains(kw, case=False, na=False)
        df_filtered = df_filtered[mask] if st.session_state.keyword_mode == "포함" else df_filtered[~mask]

    st.session_state.df_source = df
    st.session_state.df_filtered = df_filtered
    st.caption(f"현재 필터 적용 결과: **{len(df_filtered):,}개 지점**")

#######################
# Plots
# (개별 섹션에서 생성)

#######################
# Dashboard Main Panel
col = st.columns((1.5, 4.5, 2), gap='medium')

with col[0]:
    st.subheader("핵심 지표")

    df_filtered = st.session_state.get("df_filtered", df_reshaped.copy())

    # 기본 지표
    total_sites = int(len(df_filtered))
    cnt_5g = int((df_filtered["용도"].astype(str) == "5G").sum())
    pct_5g = (cnt_5g / total_sites * 100) if total_sites > 0 else 0

    kpi1, kpi2, kpi3 = st.columns(3)
    kpi1.metric("총 지점 수", f"{total_sites:,}")
    kpi2.metric("5G 비중", f"{pct_5g:.1f}%")

    # 공원별 집계 (총량 / 5G수 / 5G비중)
    if {"공원명", "용도"}.issubset(df_filtered.columns):
        park_agg = (
            df_filtered.groupby("공원명")["용도"]
            .agg(총량="size", _5G=lambda s: (s.astype(str) == "5G").sum())
            .reset_index()
        )
        park_agg["5G비중"] = park_agg["_5G"] / park_agg["총량"]
        if not park_agg.empty:
            top_5g = park_agg.sort_values("_5G", ascending=False).iloc[0]
            kpi3.metric("최다 5G 공원", f"{top_5g['공원명']}", f"{int(top_5g['_5G']):,}개")
        else:
            kpi3.metric("최다 5G 공원", "-", "0개")
    else:
        kpi3.metric("최다 5G 공원", "-", "0개")

    st.markdown("#### 세대 구성 비율")

    # 도넛 차트
    pie_df = (
        df_filtered["용도"].astype(str).value_counts().rename_axis("세대").reset_index(name="count")
        if "용도" in df_filtered.columns else pd.DataFrame({"세대": [], "count": []})
    )
    order = [u for u in ["2G", "3G", "4G", "5G"] if u in pie_df["세대"].tolist()]
    if not pie_df.empty and order:
        pie_df["세대"] = pd.Categorical(pie_df["세대"], categories=order, ordered=True)
        pie_df = pie_df.sort_values("세대")

    fig_pie = px.pie(pie_df, names="세대", values="count", hole=0.6)
    fig_pie.update_layout(height=260, margin=dict(l=0, r=0, t=10, b=10), showlegend=True)
    st.plotly_chart(fig_pie, use_container_width=True)

    st.markdown("**Top 3 공원(총량 기준)**")
    if "공원명" in df_filtered.columns:
        top3 = (
            df_filtered.groupby("공원명").size().sort_values(ascending=False).head(3).reset_index(name="총수")
        )
        if "용도" in df_filtered.columns:
            five_g = (
                df_filtered.assign(is5g=(df_filtered["용도"].astype(str) == "5G"))
                .groupby("공원명")["is5g"].sum().reset_index(name="5G")
            )
            top3 = top3.merge(five_g, on="공원명", how="left").fillna({"5G": 0})
        st.table(top3.rename(columns={"공원명": "공원"}))
    else:
        st.info("표시할 공원 통계가 없습니다.")

with col[1]:
    st.subheader("지도 & 히트맵")

    df_filtered = st.session_state.get("df_filtered", df_reshaped.copy())
    theme = st.session_state.get("theme", "Blues")

    # 1) 위치 분포 지도
    st.markdown("#### 위치 분포 지도")

    if {"위도", "경도"}.issubset(df_filtered.columns) and not df_filtered.empty:
        lat_center = float(df_filtered["위도"].mean()) if df_filtered["위도"].notna().any() else 36.5
        lon_center = float(df_filtered["경도"].mean()) if df_filtered["경도"].notna().any() else 127.9

        map_kwargs = dict(
            lat="위도",
            lon="경도",
            hover_data={
                "공원명": "공원명" in df_filtered.columns,
                "용도": "용도" in df_filtered.columns,
                "주소": "주소" in df_filtered.columns,
                "위도": False,
                "경도": False,
            },
            height=420,
            zoom=5.8,
            center=dict(lat=lat_center, lon=lon_center)
        )

        if "용도" in df_filtered.columns:
            fig_map = px.scatter_mapbox(df_filtered, color="용도", **map_kwargs)
        else:
            fig_map = px.scatter_mapbox(df_filtered, **map_kwargs)

        fig_map.update_layout(
            mapbox_style="open-street-map",
            margin=dict(l=0, r=0, t=10, b=10),
            legend_title_text="세대(용도)" if "용도" in df_filtered.columns else ""
        )
        st.plotly_chart(fig_map, use_container_width=True)
    else:
        st.info("위치(위도/경도) 정보가 없어 지도를 표시할 수 없습니다.")

    # 2) 공원 × 세대 히트맵
    st.markdown("#### 공원 × 세대 히트맵")

    if {"공원명", "용도"}.issubset(df_filtered.columns) and not df_filtered.empty:
        mat = pd.crosstab(df_filtered["공원명"], df_filtered["용도"]).astype(int)
        col_order = [c for c in ["2G", "3G", "4G", "5G"] if c in mat.columns] + \
                    [c for c in mat.columns if c not in ["2G", "3G", "4G", "5G"]]
        mat = mat[col_order]
        mat = mat.loc[mat.sum(axis=1).sort_values(ascending=False).index]

        if mat.shape[0] > 0 and mat.shape[1] > 0:
            fig_heat = px.imshow(
                mat,
                aspect="auto",
                labels=dict(x="세대(용도)", y="공원", color="개수"),
                color_continuous_scale=theme,
                height=390
            )
            fig_heat.update_layout(margin=dict(l=0, r=0, t=10, b=10))
            st.plotly_chart(fig_heat, use_container_width=True)
        else:
            st.info("현재 필터 조건에서 히트맵을 구성할 데이터가 없습니다.")
    else:
        st.info("`공원명`과 `용도` 컬럼이 있어야 히트맵을 표시할 수 있습니다.")

with col[2]:
    st.subheader("랭킹 & 상세")

    df_filtered = st.session_state.get("df_filtered", df_reshaped.copy())
    theme = st.session_state.get("theme", "Blues")
    rank_metric = st.session_state.get("rank_metric", "총량")

    if not {"공원명", "용도"}.issubset(df_filtered.columns) or df_filtered.empty:
        st.info("랭킹을 표시하려면 `공원명`과 `용도` 컬럼이 필요합니다.")
    else:
        park_agg = (
            df_filtered.groupby("공원명")["용도"]
            .agg(총량="size", _5G=lambda s: (s.astype(str) == "5G").sum())
            .reset_index()
        )
        park_agg["5G비중"] = (park_agg["_5G"] / park_agg["총량"]).fillna(0.0)

        if park_agg.empty:
            st.info("현재 필터 조건에서 표시할 데이터가 없습니다.")
        else:
            top_n = st.slider("Top N (공원 수)", min_value=5, max_value=30, value=10, step=1)
            metric_map = {"총량": "총량", "5G 수": "_5G", "5G 비중": "5G비중"}
            metric_col = metric_map.get(rank_metric, "총량")

            rank_df = park_agg.sort_values(metric_col, ascending=False).head(top_n)

            fig_bar = px.bar(
                rank_df[::-1],
                x=metric_col,
                y="공원명",
                orientation="h",
                color=metric_col,
                color_continuous_scale=theme,
                text=rank_df[::-1][metric_col] if metric_col != "5G비중" else (rank_df[::-1][metric_col] * 100).round(1).astype(str) + "%",
                labels={metric_col: rank_metric, "공원명": ""},
                height=420
            )
            fig_bar.update_layout(
                margin=dict(l=0, r=0, t=10, b=10),
                coloraxis_showscale=False
            )
            if metric_col == "5G비중":
                fig_bar.update_xaxes(ticksuffix="%")
            st.plotly_chart(fig_bar, use_container_width=True)

            st.markdown("#### 선택 공원 상세")
            sel_options = rank_df["공원명"].tolist()
            sel_idx = 0 if sel_options else None
            selected_park = st.selectbox("공원 선택", options=sel_options, index=sel_idx) if sel_options else None

            if selected_park:
                df_p = df_filtered[df_filtered["공원명"] == selected_park]
                total_p = int(len(df_p))
                cnt_5g_p = int((df_p["용도"].astype(str) == "5G").sum())
                pct_5g_p = (cnt_5g_p / total_p * 100) if total_p > 0 else 0.0

                k1, k2, k3 = st.columns(3)
                k1.metric("총 지점 수", f"{total_p:,}")
                k2.metric("5G 수", f"{cnt_5g_p:,}")
                k3.metric("5G 비중", f"{pct_5g_p:.1f}%")

                pie_df = df_p["용도"].astype(str).value_counts().rename_axis("세대").reset_index(name="count")
                order = [u for u in ["2G", "3G", "4G", "5G"] if u in pie_df["세대"].tolist()]
                if order:
                    pie_df["세대"] = pd.Categorical(pie_df["세대"], categories=order, ordered=True)
                    pie_df = pie_df.sort_values("세대")

                fig_p = px.pie(pie_df, names="세대", values="count", hole=0.6)
                fig_p.update_layout(height=250, margin=dict(l=0, r=0, t=10, b=10))
                st.plotly_chart(fig_p, use_container_width=True)

                if {"시도", "시군구"}.issubset(df_p.columns):
                    geo_tab = (
                        df_p.groupby(["시도", "시군구"]).size().reset_index(name="개수")
                        .sort_values("개수", ascending=False).head(10)
                    )
                    st.markdown("**상위 지역(시도/시군구)**")
                    st.table(geo_tab)
                else:
                    st.caption("지역 상세를 보려면 `시도`, `시군구` 파생 컬럼이 필요합니다.")

            with st.expander("About"):
                st.markdown(
                    """
                    - **랭킹 기준**: 사이드바에서 선택한 지표(총량 / 5G 수 / 5G 비중)에 따라 정렬합니다.  
                    - **Top N**: 상단 슬라이더로 표시할 공원 개수를 조절할 수 있습니다.  
                    - **선택 공원 상세**: 선택한 공원의 세대 구성 도넛과 상위 지역 분포를 제공합니다.  
                    - **주의**: 좌표/주소 이상치가 포함되면 지도/지역 통계가 달라질 수 있습니다.
                    """
                )

