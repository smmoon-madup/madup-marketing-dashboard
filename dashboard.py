import glob
import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="마케팅 대시보드", layout="wide", page_icon="📊")

DATA_DIR = os.path.dirname(os.path.abspath(__file__))

# ── 상수 (CLAUDE.md §3-1, §5-4) ──────────────────────────────────────────────

CHANNEL_MAPPING = {
    "googleadwords_int": "구글",
    "Facebook Ads": "메타",
    "naver_search": "네이버",
}
BRAND_KW_CAMPAIGN = "NVR_CMP_01_브랜드KW"
ROAS_GREEN = 4.0    # ≥ 4.0 → 🟢
ROAS_YELLOW = 2.0   # 2.0~4.0 → 🟡  |  < 2.0 → 🔴
DOD_THRESHOLD = 30.0  # 전일比 ±30% 초과 시 경고


# ── 데이터 로드 ───────────────────────────────────────────────────────────────

@st.cache_data(ttl=300)
def load_data():
    ch_files = glob.glob(os.path.join(DATA_DIR, "data/channel/*.csv"))
    af_files = glob.glob(os.path.join(DATA_DIR, "data/appsflyer/*.csv"))

    if not ch_files:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    ch = pd.concat([pd.read_csv(f) for f in ch_files], ignore_index=True)
    ch.columns = ch.columns.str.strip().str.lstrip("﻿")
    ch = ch.rename(columns={"일": "날짜"})
    ch["날짜"] = pd.to_datetime(ch["날짜"])

    if af_files:
        af = pd.concat([pd.read_csv(f) for f in af_files], ignore_index=True)
        af.columns = af.columns.str.strip().str.lstrip("﻿")
        af = af.rename(columns={"일": "날짜", "미디어소스": "af_source"})
        af["채널"] = af["af_source"].map(CHANNEL_MAPPING).fillna(af["af_source"])
        af["날짜"] = pd.to_datetime(af["날짜"])
        af = af.rename(columns={
            "클릭": "af_클릭", "회원가입": "af_회원가입",
            "구매": "af_구매", "구매매출": "af_구매매출",
        })
        joined = pd.merge(
            ch, af[["날짜", "채널", "캠페인", "그룹", "소재",
                     "af_클릭", "af_회원가입", "af_구매", "af_구매매출"]],
            on=["날짜", "채널", "캠페인", "그룹", "소재"],
            how="left",
        )
    else:
        joined = ch.copy()
        for c in ["af_클릭", "af_회원가입", "af_구매", "af_구매매출"]:
            joined[c] = float("nan")

    # 파생 지표 (ROAS = 비율, CLAUDE.md §5-1 형식)
    safe_비용 = joined["비용"].replace(0, float("nan"))
    safe_노출 = joined["노출"].replace(0, float("nan"))
    safe_클릭 = joined["클릭"].replace(0, float("nan"))
    safe_af회원 = joined["af_회원가입"].replace(0, float("nan"))

    joined["ROAS"] = (joined["af_구매매출"].fillna(joined["구매매출"]) / safe_비용).round(2)
    joined["CAC"]  = (joined["비용"] / safe_af회원).round(0)
    joined["CTR"]  = (joined["클릭"] / safe_노출 * 100).round(2)
    joined["CPC"]  = (joined["비용"] / safe_클릭).round(0)
    joined["CVR"]  = (joined["구매"] / safe_클릭 * 100).round(2)

    return ch, af if af_files else pd.DataFrame(), joined


# ── 헬퍼 ─────────────────────────────────────────────────────────────────────

def parse_creative(name: str) -> dict:
    """소재명 → {타입, 카테고리, 시즌, AB, 버전}"""
    p = str(name).split("_")
    타입 = p[0] if len(p) > 0 else ""
    카테고리 = p[1] if len(p) > 1 else ""
    시즌 = p[2] if len(p) > 2 else ""
    if len(p) >= 5 and p[3] in ("A", "B"):
        AB, 버전 = p[3], p[4]
    elif len(p) >= 4:
        AB, 버전 = "", p[3]
    else:
        AB = 버전 = ""
    return {"타입": 타입, "카테고리": 카테고리, "시즌": 시즌, "AB": AB, "버전": 버전}


def roas_status(roas) -> str:
    if pd.isna(roas):
        return "—"
    if roas >= ROAS_GREEN:
        return "🟢"
    if roas >= ROAS_YELLOW:
        return "🟡"
    return "🔴"


def fmt_dod(v) -> str:
    if pd.isna(v):
        return "—"
    sign = "▲" if v > 0 else "▼"
    flag = " ⚠️" if abs(v) > DOD_THRESHOLD else ""
    return f"{sign}{abs(v):.1f}%{flag}"


def agg_channel(d: pd.DataFrame) -> pd.DataFrame:
    if d.empty:
        return pd.DataFrame()
    g = d.groupby("채널", as_index=False).agg(
        비용=("비용", "sum"),
        노출=("노출", "sum"),
        클릭=("클릭", "sum"),
        구매=("구매", "sum"),
        구매매출=("구매매출", "sum"),
        af_구매매출=("af_구매매출", "sum"),
        af_회원가입=("af_회원가입", "sum"),
    )
    safe = g["비용"].replace(0, float("nan"))
    g["ROAS"] = (g["af_구매매출"].fillna(g["구매매출"]) / safe).round(2)
    g["CTR"]  = (g["클릭"] / g["노출"].replace(0, float("nan")) * 100).round(2)
    g["CPC"]  = (g["비용"] / g["클릭"].replace(0, float("nan"))).round(0)
    g["CAC"]  = (g["비용"] / g["af_회원가입"].replace(0, float("nan"))).round(0)
    return g


# ── 데이터 로드 ───────────────────────────────────────────────────────────────

ch_raw, af_raw, df = load_data()

if df.empty:
    st.error("데이터 없음 — `data/channel/*.csv` 파일을 추가해주세요.")
    st.stop()

# ── 사이드바 ──────────────────────────────────────────────────────────────────

st.sidebar.title("필터")
if st.sidebar.button("🔄 데이터 새로고침"):
    st.cache_data.clear()
    st.rerun()

date_min = df["날짜"].min().date()
date_max = df["날짜"].max().date()
date_range = st.sidebar.date_input("날짜 범위", [date_min, date_max],
                                    min_value=date_min, max_value=date_max)
start, end = (date_range[0], date_range[1]) if len(date_range) == 2 else (date_min, date_max)

channels  = sorted(df["채널"].dropna().unique())
sel_ch    = st.sidebar.multiselect("채널", channels, default=channels)
campaigns = sorted(df["캠페인"].dropna().unique())
sel_cmp   = st.sidebar.multiselect("캠페인", campaigns, default=campaigns)

fdf = df[
    (df["날짜"].dt.date >= start) &
    (df["날짜"].dt.date <= end) &
    (df["채널"].isin(sel_ch)) &
    (df["캠페인"].isin(sel_cmp))
].copy()

# ── 헤더 ─────────────────────────────────────────────────────────────────────

n_ch = len(glob.glob(os.path.join(DATA_DIR, "data/channel/*.csv")))
n_af = len(glob.glob(os.path.join(DATA_DIR, "data/appsflyer/*.csv")))

st.title("📊 마케팅 성과 대시보드")
st.caption(f"기간: {date_min} ~ {date_max}  |  채널 {n_ch}파일 / AF {n_af}파일")

tab1, tab2, tab3, tab4 = st.tabs(["🚨 이상 감지", "📊 채널 비교", "🎨 소재 분석", "🔗 어트리뷰션"])


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 1 — 이상 감지
# ═══════════════════════════════════════════════════════════════════════════════

with tab1:
    avail_dates = sorted(df["날짜"].dt.date.unique())

    c_date, c_toggle = st.columns([2, 3])
    with c_date:
        sel_date = st.date_input(
            "기준일 (기본: 가장 최근일)",
            value=avail_dates[-1],
            min_value=avail_dates[0],
            max_value=avail_dates[-1],
            key="anomaly_date",
        )
    with c_toggle:
        st.write("")
        excl_brand = st.toggle("브랜드KW 제외 (NVR_CMP_01)", value=True, key="excl_brand")

    today_df = df[df["날짜"].dt.date == sel_date].copy()
    prev_dates = [d for d in avail_dates if d < sel_date]
    prev_date = prev_dates[-1] if prev_dates else None
    prev_df = df[df["날짜"].dt.date == prev_date].copy() if prev_date else pd.DataFrame()

    if excl_brand:
        today_df = today_df[today_df["캠페인"] != BRAND_KW_CAMPAIGN]
        if not prev_df.empty:
            prev_df = prev_df[prev_df["캠페인"] != BRAND_KW_CAMPAIGN]

    today_agg = agg_channel(today_df)
    prev_agg  = agg_channel(prev_df)

    if not today_agg.empty and not prev_agg.empty:
        merged = today_agg.merge(prev_agg[["채널", "비용", "ROAS"]],
                                  on="채널", how="left", suffixes=("", "_prev"))
        merged["비용_dod"] = ((merged["비용"] - merged["비용_prev"]) / merged["비용_prev"].replace(0, float("nan")) * 100).round(1)
        merged["ROAS_dod"] = ((merged["ROAS"] - merged["ROAS_prev"]) / merged["ROAS_prev"].replace(0, float("nan")) * 100).round(1)
    else:
        merged = today_agg.copy()
        merged["비용_dod"] = float("nan")
        merged["ROAS_dod"] = float("nan")

    if merged.empty:
        st.info(f"{sel_date} 데이터가 없습니다.")
    else:
        merged["상태"] = merged["ROAS"].apply(roas_status)

        # ── 채널별 ROAS 카드 ──────────────────────────────────────────────
        metric_cols = st.columns(len(merged))
        for i, (_, row) in enumerate(merged.iterrows()):
            with metric_cols[i]:
                delta_val   = f"{row['ROAS_dod']:+.1f}%" if prev_date and pd.notna(row["ROAS_dod"]) else None
                delta_color = "normal" if delta_val else "off"
                st.metric(
                    label=f"{row['상태']}  {row['채널']}",
                    value=f"ROAS {row['ROAS']:.2f}",
                    delta=delta_val,
                    delta_color=delta_color,
                )
                st.caption(f"비용 ₩{row['비용']:,.0f}  ·  CTR {row['CTR']:.2f}%")

        if prev_date:
            st.caption(f"전일 대비: {prev_date} → {sel_date}")
        else:
            st.caption(f"{sel_date} 단독 — 비교할 전일 데이터 없음")

        st.divider()

        # ── 채널 비교 테이블 (전일比는 데이터 있을 때만) ─────────────────
        disp: dict = {
            "채널": merged["채널"],
            "비용": merged["비용"].apply(lambda x: f"₩{x:,.0f}"),
            "ROAS": merged["ROAS"].apply(lambda x: f"{x:.2f}" if pd.notna(x) else "—"),
            "CTR%": merged["CTR"].apply(lambda x: f"{x:.2f}%" if pd.notna(x) else "—"),
            "CPC":  merged["CPC"].apply(lambda x: f"₩{x:,.0f}" if pd.notna(x) else "—"),
            "상태": merged["상태"],
        }
        if prev_date:
            disp["비용 전일比"] = merged["비용_dod"].apply(fmt_dod)
            disp["ROAS 전일比"] = merged["ROAS_dod"].apply(fmt_dod)
            col_order = ["채널", "비용", "비용 전일比", "ROAS", "ROAS 전일比", "CTR%", "CPC", "상태"]
        else:
            col_order = ["채널", "비용", "ROAS", "CTR%", "CPC", "상태"]

        display = pd.DataFrame(disp)[col_order]
        st.dataframe(display, hide_index=True, use_container_width=True)
        legend = "🟢 ROAS ≥ 4.0  |  🟡 2.0 ~ 4.0  |  🔴 < 2.0"
        if prev_date:
            legend += "  |  ⚠️ 전일比 ±30% 초과"
        st.caption(legend)


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 2 — 채널 비교
# ═══════════════════════════════════════════════════════════════════════════════

with tab2:
    excl_nvr = st.toggle("자체매체(NVR) 외부 비교에서 분리", value=False, key="excl_nvr")

    external = fdf[fdf["채널"] != "네이버"].copy() if excl_nvr else fdf.copy()
    internal = fdf[fdf["채널"] == "네이버"].copy() if excl_nvr else pd.DataFrame()

    ext_kpi = agg_channel(external)

    if not ext_kpi.empty:
        label = "채널별 KPI (외부 매체)" if excl_nvr else "채널별 KPI"
        st.subheader(label)

        disp_kpi = ext_kpi.rename(columns={
            "af_구매매출": "AF 매출", "af_회원가입": "AF 가입",
            "CTR": "CTR%",
        })[["채널", "비용", "노출", "클릭", "CTR%", "CPC", "구매", "AF 매출", "ROAS", "CAC"]]
        st.dataframe(disp_kpi, hide_index=True, use_container_width=True)

        c1, c2 = st.columns(2)
        with c1:
            fig_pie = px.pie(ext_kpi, names="채널", values="비용", title="비용 비중")
            st.plotly_chart(fig_pie, width="stretch")
        with c2:
            fig_roas = px.bar(ext_kpi, x="채널", y="ROAS", color="채널", title="채널별 ROAS")
            fig_roas.add_hline(y=ROAS_GREEN,  line_dash="dash", line_color="#4ade80",
                               annotation_text="목표 4.0")
            fig_roas.add_hline(y=ROAS_YELLOW, line_dash="dash", line_color="#fbbf24",
                               annotation_text="관찰 2.0")
            st.plotly_chart(fig_roas, width="stretch")

        trend_metric = st.selectbox("트렌드 지표", ["비용", "ROAS"], key="trend")
        daily_ch = external.groupby(["날짜", "채널"], as_index=False).agg(
            비용=("비용", "sum"),
            af_구매매출=("af_구매매출", "sum"),
            구매매출=("구매매출", "sum"),
        )
        daily_ch["ROAS"] = (daily_ch["af_구매매출"].fillna(daily_ch["구매매출"]) /
                             daily_ch["비용"].replace(0, float("nan"))).round(2)
        fig_trend = px.line(daily_ch, x="날짜", y=trend_metric, color="채널",
                             title=f"일별 채널 {trend_metric}", markers=True)
        st.plotly_chart(fig_trend, width="stretch")

    if excl_nvr and not internal.empty:
        st.divider()
        st.subheader("🗂 자체매체 (네이버) — 별도")
        int_kpi = agg_channel(internal)
        if not int_kpi.empty:
            st.dataframe(
                int_kpi[["채널", "비용", "노출", "클릭", "CTR", "CPC", "구매", "ROAS"]],
                hide_index=True, use_container_width=True,
            )


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 3 — 소재 분석
# ═══════════════════════════════════════════════════════════════════════════════

with tab3:
    cr_df = fdf.copy()
    parsed = cr_df["소재"].apply(parse_creative).apply(pd.Series)
    cr_df = pd.concat([cr_df, parsed], axis=1)

    sub_ab, sub_attr = st.tabs(["🆎 A/B 판정", "📊 속성별 성과"])

    # ── 서브탭: A/B 판정 ──────────────────────────────────────────────────────
    with sub_ab:
        sel_cmp_ab = st.selectbox("캠페인", sorted(cr_df["캠페인"].unique()), key="ab_cmp")
        ab_df = cr_df[(cr_df["캠페인"] == sel_cmp_ab) & (cr_df["AB"].isin(["A", "B"]))].copy()

        if ab_df.empty:
            st.info("해당 캠페인에 A/B 소재가 없습니다.")
        else:
            KEY = ["타입", "카테고리", "시즌", "버전"]
            ab_agg = ab_df.groupby(KEY + ["AB"], as_index=False).agg(
                노출=("노출", "sum"),
                클릭=("클릭", "sum"),
                구매=("구매", "sum"),
                af_구매매출=("af_구매매출", "sum"),
                비용=("비용", "sum"),
            )
            ab_agg["CTR"]  = (ab_agg["클릭"] / ab_agg["노출"].replace(0, float("nan")) * 100).round(2)
            ab_agg["CVR"]  = (ab_agg["구매"] / ab_agg["클릭"].replace(0, float("nan")) * 100).round(2)
            ab_agg["ROAS"] = (ab_agg["af_구매매출"].fillna(0) /
                               ab_agg["비용"].replace(0, float("nan"))).round(2)
            ab_agg["소재명"] = (ab_agg["타입"] + "_" + ab_agg["카테고리"] + "_" +
                                ab_agg["시즌"] + "_" + ab_agg["AB"] + "_" + ab_agg["버전"])

            def judge(grp):
                grp = grp.copy()
                if len(grp) < 2:
                    grp["판정"] = "단독"
                    return grp
                if grp["노출"].min() < 100_000:
                    grp["판정"] = "샘플 부족"
                    return grp
                winner = grp["CTR"].idxmax()
                grp["판정"] = grp.index.map(lambda i: "✅ 승 (CTR)" if i == winner else "❌ 패")
                return grp

            judged = ab_agg.groupby(KEY, group_keys=False).apply(judge)

            disp_ab = judged[["소재명", "노출", "CTR", "CVR", "ROAS", "판정"]].copy()
            disp_ab["CTR"]  = disp_ab["CTR"].apply(lambda x: f"{x:.2f}%" if pd.notna(x) else "—")
            disp_ab["CVR"]  = disp_ab["CVR"].apply(lambda x: f"{x:.2f}%" if pd.notna(x) else "—")
            disp_ab["ROAS"] = disp_ab["ROAS"].apply(lambda x: f"{x:.2f}" if pd.notna(x) else "—")
            st.dataframe(disp_ab, hide_index=True, use_container_width=True)
            st.caption("판정 기준: 노출 10만 이상 도달 시 CTR 높은 쪽 승")

            # 교체 권고
            bad_agg = cr_df[cr_df["캠페인"] == sel_cmp_ab].groupby("소재", as_index=False).agg(
                비용=("비용", "sum"), af_구매매출=("af_구매매출", "sum"),
            )
            bad_agg["ROAS"] = (bad_agg["af_구매매출"].fillna(0) /
                                bad_agg["비용"].replace(0, float("nan"))).round(2)
            교체권고 = bad_agg[bad_agg["ROAS"] < ROAS_YELLOW]
            if not 교체권고.empty:
                st.warning(f"⚠️ 교체 권고 {len(교체권고)}건 — ROAS < {ROAS_YELLOW}")
                st.dataframe(교체권고[["소재", "비용", "ROAS"]], hide_index=True, use_container_width=True)

    # ── 서브탭: 속성별 성과 ───────────────────────────────────────────────────
    with sub_attr:
        type_agg = cr_df.groupby("타입", as_index=False).agg(
            비용=("비용", "sum"),
            af_구매매출=("af_구매매출", "sum"),
            구매매출=("구매매출", "sum"),
            클릭=("클릭", "sum"),
            노출=("노출", "sum"),
        ).dropna()
        type_agg["ROAS"] = (type_agg["af_구매매출"].fillna(type_agg["구매매출"]) /
                             type_agg["비용"].replace(0, float("nan"))).round(2)
        type_agg["CTR"]  = (type_agg["클릭"] / type_agg["노출"].replace(0, float("nan")) * 100).round(2)

        cat_agg = cr_df.groupby("카테고리", as_index=False).agg(
            클릭=("클릭", "sum"), 노출=("노출", "sum"),
            비용=("비용", "sum"), af_구매매출=("af_구매매출", "sum"),
            구매매출=("구매매출", "sum"),
        )
        cat_agg["CTR"]  = (cat_agg["클릭"] / cat_agg["노출"].replace(0, float("nan")) * 100).round(2)
        cat_agg["ROAS"] = (cat_agg["af_구매매출"].fillna(cat_agg["구매매출"]) /
                            cat_agg["비용"].replace(0, float("nan"))).round(2)

        c1, c2 = st.columns(2)
        with c1:
            fig_type = px.bar(type_agg, x="타입", y="ROAS", color="타입", title="소재 타입별 ROAS")
            fig_type.add_hline(y=ROAS_GREEN, line_dash="dash", line_color="#4ade80",
                                annotation_text="목표 4.0")
            st.plotly_chart(fig_type, width="stretch")
        with c2:
            fig_cat = px.bar(cat_agg, x="카테고리", y="CTR", color="카테고리",
                              title="카테고리별 CTR%")
            fig_cat.update_xaxes(tickangle=30)
            st.plotly_chart(fig_cat, width="stretch")

        # 히트맵: 타입 × 카테고리 → ROAS
        hm_df = cr_df.groupby(["타입", "카테고리"], as_index=False).agg(
            비용=("비용", "sum"),
            af_구매매출=("af_구매매출", "sum"),
            구매매출=("구매매출", "sum"),
        )
        hm_df["ROAS"] = (hm_df["af_구매매출"].fillna(hm_df["구매매출"]) /
                          hm_df["비용"].replace(0, float("nan"))).round(2)
        pivot = hm_df.pivot(index="타입", columns="카테고리", values="ROAS")
        fig_hm = go.Figure(go.Heatmap(
            z=pivot.values,
            x=pivot.columns.tolist(),
            y=pivot.index.tolist(),
            colorscale="RdYlGn",
            zmid=ROAS_GREEN,
            text=[[f"{v:.2f}" if pd.notna(v) else "" for v in row] for row in pivot.values],
            texttemplate="%{text}",
            colorbar=dict(title="ROAS"),
        ))
        fig_hm.update_layout(title="타입 × 카테고리 ROAS 히트맵", xaxis_tickangle=30)
        st.plotly_chart(fig_hm, width="stretch")


# ═══════════════════════════════════════════════════════════════════════════════
# TAB 4 — 어트리뷰션
# ═══════════════════════════════════════════════════════════════════════════════

with tab4:
    attr = fdf.groupby("채널", as_index=False).agg(
        ch_클릭=("클릭", "sum"),
        ch_가입=("회원가입", "sum"),
        ch_구매=("구매", "sum"),
        ch_매출=("구매매출", "sum"),
        af_클릭=("af_클릭", "sum"),
        af_가입=("af_회원가입", "sum"),
        af_구매=("af_구매", "sum"),
        af_매출=("af_구매매출", "sum"),
    )

    safe_ch_가입 = attr["ch_가입"].replace(0, float("nan"))
    safe_ch_구매 = attr["ch_구매"].replace(0, float("nan"))
    attr["가입 갭%"]   = ((attr["ch_가입"] - attr["af_가입"]) / safe_ch_가입 * 100).round(1)
    attr["구매 갭%"]   = ((attr["ch_구매"] - attr["af_구매"]) / safe_ch_구매 * 100).round(1)
    attr["커버리지%"]  = (attr["af_가입"] / safe_ch_가입 * 100).round(1)

    st.subheader("채널 보고 vs AppsFlyer 비교")
    disp_attr = attr[["채널", "ch_클릭", "af_클릭",
                        "ch_가입", "af_가입", "가입 갭%",
                        "ch_구매", "af_구매", "구매 갭%"]].copy()
    disp_attr.columns = ["채널", "채널 클릭", "AF 클릭",
                           "채널 가입", "AF 가입", "가입 갭%",
                           "채널 구매", "AF 구매", "구매 갭%"]
    st.dataframe(disp_attr, hide_index=True, use_container_width=True)

    st.divider()
    st.subheader("어트리뷰션 커버리지")
    st.caption("정상 범위 70~90%  |  이탈 시 원인 확인 필요")

    for _, row in attr.iterrows():
        cov = row["커버리지%"]
        if pd.isna(cov):
            continue
        col_label, col_bar = st.columns([1, 5])
        with col_label:
            st.write(row["채널"])
        with col_bar:
            st.progress(min(int(cov), 100) / 100, text=f"{cov:.1f}%")
            if cov < 70:
                st.caption(f"⚠️ 낮음 ({cov:.1f}%) — iOS SKAdN 갭 또는 트래킹 이슈 확인")
            elif cov > 90:
                st.caption(f"⚠️ 높음 ({cov:.1f}%) — Meta View-through 중복 집계 가능성")

    st.divider()
    st.subheader("갭 원인 체크리스트")
    for title, desc in {
        "iOS SKAdNetwork 제약 (iOS 14.5+)": "iOS 캠페인 MMP 갭 15~25%는 정상 범위 (CLAUDE.md §7-2)",
        "Meta View-through 어트리뷰션": "Meta 뷰 1일 윈도우 기본 ON → AF 수치 부풀려질 수 있음",
        "브랜드KW 오가닉 혼입": "NVR 브랜드KW는 오가닉에 가까워 어트리뷰션 갭 발생이 정상",
        "네이버 로그인 경유 전환": "네이버 로그인 연동 유입은 MMP 기여 일부 누락 — 자체 로그 보조 확인",
    }.items():
        with st.expander(title):
            st.caption(desc)
