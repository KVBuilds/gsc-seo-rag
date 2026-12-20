"""Week 1–style GSC dashboard helpers (charts + tables)."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

REQUIRED_SHEETS = (
    "Queries",
    "Pages",
    "Countries",
    "Devices",
    "Search appearance",
    "Dates",
    "Filters",
)


def load_workbook_from_bytes(file_bytes: bytes) -> dict[str, pd.DataFrame]:
    xl = pd.ExcelFile(BytesIO(file_bytes))
    return {name: pd.read_excel(xl, sheet_name=name) for name in xl.sheet_names}


def load_workbook_from_path(path: Path) -> dict[str, pd.DataFrame]:
    return load_workbook_from_bytes(path.read_bytes())


def validate_gsc_sheets(sheets: dict[str, pd.DataFrame]) -> list[str]:
    return [name for name in REQUIRED_SHEETS if name not in sheets]


def property_label_from_filename(filename: str) -> str:
    stem = Path(filename).stem
    if "-Performance-on-Search" in stem:
        return stem.split("-Performance-on-Search")[0]
    return stem


def format_pct(value: float) -> str:
    return f"{value * 100:.2f}%"


def format_int(value: float | int) -> str:
    return f"{int(value):,}"


def format_pos(value: float) -> str:
    return f"{value:.2f}"


def metric_row(clicks: float, impressions: float, ctr: float, position: float) -> None:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Clicks", format_int(clicks))
    c2.metric("Impressions", format_int(impressions))
    c3.metric("CTR", format_pct(ctr))
    c4.metric("Avg. Position", format_pos(position))


def empty_state(message: str = "No rows match the current filters.") -> None:
    st.info(message)


def filter_dates(df: pd.DataFrame, start, end) -> pd.DataFrame:
    out = df.copy()
    out["Date"] = pd.to_datetime(out["Date"])
    mask = (out["Date"] >= pd.Timestamp(start)) & (out["Date"] <= pd.Timestamp(end))
    return out.loc[mask].sort_values("Date")


def weighted_position(df: pd.DataFrame) -> float:
    if df.empty or df["Impressions"].sum() == 0:
        return 0.0
    return float((df["Position"] * df["Impressions"]).sum() / df["Impressions"].sum())


def search_filter(df: pd.DataFrame, column: str, query: str) -> pd.DataFrame:
    if not query.strip():
        return df
    return df[df[column].astype(str).str.contains(query.strip(), case=False, na=False)]


def bar_chart(df: pd.DataFrame, x: str, y: str, title: str, color: str | None = None):
    fig = px.bar(df, x=x, y=y, title=title, color=color, text_auto=True)
    fig.update_layout(margin=dict(l=10, r=10, t=40, b=10), height=420)
    return fig


def line_chart(df: pd.DataFrame, y_cols: list[str], title: str):
    melted = df.melt(
        id_vars=["Date"], value_vars=y_cols, var_name="Metric", value_name="Value"
    )
    fig = px.line(
        melted, x="Date", y="Value", color="Metric", title=title, markers=True
    )
    fig.update_layout(margin=dict(l=10, r=10, t=40, b=10), height=420)
    return fig


def render_dashboard(
    sheets: dict[str, pd.DataFrame],
    *,
    property_name: str,
    search_type: str,
    date_label: str,
    top_n: int,
    query_search: str,
    page_search: str,
    country_search: str,
    start_date,
    end_date,
) -> None:
    queries = sheets["Queries"].copy()
    pages = sheets["Pages"].copy()
    countries = sheets["Countries"].copy()
    devices = sheets["Devices"].copy()
    appearance = sheets["Search appearance"].copy()
    dates = sheets["Dates"].copy()

    st.caption(f"{property_name} · Search type: {search_type} · Export window: {date_label}")

    filtered_dates = filter_dates(dates, start_date, end_date)
    filtered_queries = search_filter(queries, "Top queries", query_search)
    filtered_pages = search_filter(pages, "Top pages", page_search)
    filtered_countries = search_filter(countries, "Country", country_search)

    (
        tab_overview,
        tab_queries,
        tab_pages,
        tab_geo,
        tab_devices,
        tab_appearance,
        tab_trends,
    ) = st.tabs(
        [
            "Overview",
            "Queries",
            "Pages",
            "Countries",
            "Devices",
            "Search Appearance",
            "Time Series",
        ]
    )

    with tab_overview:
        st.subheader("Filtered period totals")
        if filtered_dates.empty:
            empty_state()
        else:
            clicks = filtered_dates["Clicks"].sum()
            impressions = filtered_dates["Impressions"].sum()
            ctr = (clicks / impressions) if impressions else 0.0
            position = weighted_position(filtered_dates)
            metric_row(clicks, impressions, ctr, position)

            left, right = st.columns(2)
            with left:
                st.plotly_chart(
                    line_chart(
                        filtered_dates,
                        ["Clicks", "Impressions"],
                        "Clicks & impressions over time",
                    ),
                    use_container_width=True,
                )
            with right:
                st.plotly_chart(
                    line_chart(
                        filtered_dates,
                        ["CTR", "Position"],
                        "CTR & average position over time",
                    ),
                    use_container_width=True,
                )

            st.subheader("Snapshot highlights (full export tables)")
            h1, h2, h3 = st.columns(3)
            with h1:
                st.markdown("**Top queries by clicks**")
                st.dataframe(
                    queries.nlargest(5, "Clicks")[
                        ["Top queries", "Clicks", "CTR", "Position"]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            with h2:
                st.markdown("**Top pages by clicks**")
                st.dataframe(
                    pages.nlargest(5, "Clicks")[
                        ["Top pages", "Clicks", "CTR", "Position"]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            with h3:
                st.markdown("**Top countries by clicks**")
                st.dataframe(
                    countries.nlargest(5, "Clicks")[
                        ["Country", "Clicks", "CTR", "Position"]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )

            opportunity = queries[
                queries["Impressions"] >= queries["Impressions"].quantile(0.75)
            ].copy()
            opportunity = opportunity.sort_values("CTR").head(10)
            st.subheader("CTR opportunity candidates")
            st.caption("High-impression queries with relatively lower CTR in this export.")
            if opportunity.empty:
                empty_state("No opportunity rows available.")
            else:
                st.dataframe(
                    opportunity[
                        ["Top queries", "Clicks", "Impressions", "CTR", "Position"]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )

    with tab_queries:
        st.subheader("Query performance")
        if filtered_queries.empty:
            empty_state()
        else:
            metric_row(
                filtered_queries["Clicks"].sum(),
                filtered_queries["Impressions"].sum(),
                filtered_queries["Clicks"].sum() / filtered_queries["Impressions"].sum()
                if filtered_queries["Impressions"].sum()
                else 0.0,
                weighted_position(filtered_queries),
            )
            top = filtered_queries.nlargest(top_n, "Clicks")
            st.plotly_chart(
                bar_chart(top, "Top queries", "Clicks", f"Top {top_n} queries by clicks"),
                use_container_width=True,
            )
            st.dataframe(
                filtered_queries.sort_values("Clicks", ascending=False),
                use_container_width=True,
                hide_index=True,
            )

    with tab_pages:
        st.subheader("Page performance")
        if filtered_pages.empty:
            empty_state()
        else:
            metric_row(
                filtered_pages["Clicks"].sum(),
                filtered_pages["Impressions"].sum(),
                filtered_pages["Clicks"].sum() / filtered_pages["Impressions"].sum()
                if filtered_pages["Impressions"].sum()
                else 0.0,
                weighted_position(filtered_pages),
            )
            top = filtered_pages.nlargest(top_n, "Clicks")
            chart_df = top.copy()
            chart_df["Page"] = chart_df["Top pages"].str.replace(
                "https://www.antarestech.com", "", regex=False
            )
            st.plotly_chart(
                bar_chart(chart_df, "Page", "Clicks", f"Top {top_n} pages by clicks"),
                use_container_width=True,
            )
            st.dataframe(
                filtered_pages.sort_values("Clicks", ascending=False),
                use_container_width=True,
                hide_index=True,
            )

    with tab_geo:
        st.subheader("Country performance")
        if filtered_countries.empty:
            empty_state()
        else:
            metric_row(
                filtered_countries["Clicks"].sum(),
                filtered_countries["Impressions"].sum(),
                filtered_countries["Clicks"].sum()
                / filtered_countries["Impressions"].sum()
                if filtered_countries["Impressions"].sum()
                else 0.0,
                weighted_position(filtered_countries),
            )
            top = filtered_countries.nlargest(top_n, "Clicks")
            st.plotly_chart(
                bar_chart(top, "Country", "Clicks", f"Top {top_n} countries by clicks"),
                use_container_width=True,
            )
            st.dataframe(
                filtered_countries.sort_values("Clicks", ascending=False),
                use_container_width=True,
                hide_index=True,
            )

    with tab_devices:
        st.subheader("Device split")
        metric_row(
            devices["Clicks"].sum(),
            devices["Impressions"].sum(),
            devices["Clicks"].sum() / devices["Impressions"].sum()
            if devices["Impressions"].sum()
            else 0.0,
            weighted_position(devices),
        )
        left, right = st.columns(2)
        with left:
            st.plotly_chart(
                bar_chart(devices, "Device", "Clicks", "Clicks by device", color="Device"),
                use_container_width=True,
            )
        with right:
            st.plotly_chart(
                bar_chart(devices, "Device", "CTR", "CTR by device", color="Device"),
                use_container_width=True,
            )
        st.dataframe(devices, use_container_width=True, hide_index=True)

    with tab_appearance:
        st.subheader("Search appearance")
        metric_row(
            appearance["Clicks"].sum(),
            appearance["Impressions"].sum(),
            appearance["Clicks"].sum() / appearance["Impressions"].sum()
            if appearance["Impressions"].sum()
            else 0.0,
            weighted_position(appearance),
        )
        st.plotly_chart(
            bar_chart(
                appearance,
                "Search Appearance",
                "Clicks",
                "Clicks by search appearance",
                color="Search Appearance",
            ),
            use_container_width=True,
        )
        st.dataframe(appearance, use_container_width=True, hide_index=True)

    with tab_trends:
        st.subheader("Daily trend")
        if filtered_dates.empty:
            empty_state()
        else:
            metric_row(
                filtered_dates["Clicks"].sum(),
                filtered_dates["Impressions"].sum(),
                filtered_dates["Clicks"].sum() / filtered_dates["Impressions"].sum()
                if filtered_dates["Impressions"].sum()
                else 0.0,
                weighted_position(filtered_dates),
            )
            st.plotly_chart(
                line_chart(filtered_dates, ["Clicks"], "Daily clicks"),
                use_container_width=True,
            )
            st.plotly_chart(
                line_chart(filtered_dates, ["Impressions"], "Daily impressions"),
                use_container_width=True,
            )
            st.dataframe(
                filtered_dates.sort_values("Date", ascending=False),
                use_container_width=True,
                hide_index=True,
            )
