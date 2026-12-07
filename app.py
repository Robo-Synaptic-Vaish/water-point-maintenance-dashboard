"""Streamlit dashboard: dynamic filtering for ranked list, Folium map, and crew visit routes."""
import folium
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

STATUS_META = [
    ("non functional", "Non-functional", "#ff0000"),
    ("functional needs repair", "Needs repair", "#ffa500"),
    ("functional", "Functional", "#008000"),
]

LEGEND_HTML = """
<div style="
    position: fixed; bottom: 20px; right: 20px; z-index: 9999;
    background: #ffffff; padding: 10px 16px; border: 2px solid #888888;
    font: 14px sans-serif; line-height: 1.8; border-radius: 4px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.25);">
  <h4 style="margin: 0 0 6px; font-size: 16px;">Water Point Status</h4>
  <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#ff0000;margin-right:8px;"></span>Non-functional<br>
  <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#ffa500;margin-right:8px;"></span>Needs repair<br>
  <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#008000;margin-right:8px;"></span>Functional<br>
  <span style="display:inline-block;width:24px;height:0;border-top:3px solid #2020ff;margin-right:8px;vertical-align:middle;"></span>Crew route
</div>
"""


@st.cache_data
def load_data():
    """Load ranked predictions and crew route, joining risk_tier onto route stops by id."""
    ranked = pd.read_csv("outputs/ranked_maintenance_list.csv")
    routes = pd.read_csv("outputs/crew_route_list.csv")
    if "risk_tier" not in routes.columns:
        tier_lookup = ranked[["id", "risk_tier"]].drop_duplicates(subset=["id"])
        routes = routes.merge(tier_lookup, on="id", how="left")
    return ranked, routes


def valid_gps(df: pd.DataFrame) -> pd.DataFrame:
    """Return rows with valid, non-placeholder GPS coordinates."""
    mask = (
        df["latitude"].notna()
        & df["longitude"].notna()
        & ~((df["longitude"] == 0) & (df["latitude"].abs() < 0.001))
    )
    return df.loc[mask]


def filter_data(
    ranked: pd.DataFrame,
    routes: pd.DataFrame,
    regions: list[str],
    tiers: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Filter ranked list and crew route by selected regions and risk tiers."""
    if not tiers:
        return ranked.iloc[0:0].copy(), routes.iloc[0:0].copy()

    f = ranked[ranked["risk_tier"].isin(tiers)]
    r = routes[routes["risk_tier"].isin(tiers)]
    if regions:
        f = f[f["region"].isin(regions)]
        r = r[r["region"].isin(regions)]
    return f.copy(), r.sort_values("visit_order").copy()


def build_filtered_map(filtered_ranked: pd.DataFrame, filtered_routes: pd.DataFrame) -> folium.Map:
    """Build a dynamic Folium map from filtered water points and filtered crew route stops."""
    pts = valid_gps(filtered_ranked)
    rt = valid_gps(filtered_routes)

    center = [float(pts["latitude"].mean()), float(pts["longitude"].mean())]
    m = folium.Map(location=center, zoom_start=7, tiles=None, prefer_canvas=True, control_scale=True)

    folium.TileLayer(
        tiles="https://tile.openstreetmap.de/{z}/{x}/{y}.png",
        attr="&copy; OpenStreetMap contributors",
        name="OpenStreetMap",
        overlay=False,
        control=True,
    ).add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        attr="Esri, HERE, Garmin, OpenStreetMap contributors",
        name="Esri Street Map",
        overlay=False,
        control=True,
    ).add_to(m)

    for status_key, label, color in STATUS_META:
        sub = pts[pts["predicted_status"] == status_key]
        fg = folium.FeatureGroup(name=f"{label} ({len(sub):,})")
        for row in sub.itertuples(index=False):
            wpt = str(row.wpt_name)[:25]
            tip = (
                f"#{int(row.priority_rank)} | {wpt} | {row.region}/{row.lga} | "
                f"{row.waterpoint_type} | predicted: {label} | risk {row.maintenance_risk_score:.2f}"
            )
            pop = (
                f"<b>Priority Rank:</b> #{int(row.priority_rank)}<br>"
                f"<b>Water Point ID:</b> {int(row.id)}<br>"
                f"<b>Location:</b> {row.region} / {row.lga} / {row.ward}<br>"
                f"<b>Type:</b> {row.waterpoint_type}<br>"
                f"<b>Predicted Status:</b> {label}<br>"
                f"<b>Risk Score:</b> {row.maintenance_risk_score:.3f} ({row.risk_tier})"
            )
            folium.CircleMarker(
                location=[float(row.latitude), float(row.longitude)],
                radius=4,
                color=color,
                weight=1,
                fill=True,
                fill_color=color,
                fill_opacity=0.7,
                tooltip=tip,
                popup=folium.Popup(pop, max_width=280),
            ).add_to(fg)
        fg.add_to(m)

    if not rt.empty:
        rg = folium.FeatureGroup(name=f"Crew route ({len(rt):,} stops)")
        coords = [[float(row.latitude), float(row.longitude)] for row in rt.itertuples(index=False)]
        if len(coords) >= 2:
            folium.PolyLine(
                locations=coords,
                color="#2020ff",
                weight=3,
                opacity=0.85,
                tooltip=f"Suggested crew visit route ({len(rt)} stops, straight-line)",
            ).add_to(rg)
        for row in rt.itertuples(index=False):
            folium.CircleMarker(
                location=[float(row.latitude), float(row.longitude)],
                radius=7,
                color="#ff0000",
                weight=2,
                fill=True,
                fill_color="#ff0000",
                fill_opacity=0.9,
                tooltip=f"Visit {int(row.visit_order)} | rank #{int(row.maintenance_rank)} | {row.region} / {row.ward}",
                popup=folium.Popup(
                    f"<b>Visit Order:</b> {int(row.visit_order)}<br>"
                    f"<b>Priority Rank:</b> #{int(row.maintenance_rank)}<br>"
                    f"<b>Water Point ID:</b> {int(row.id)}<br>"
                    f"<b>Location:</b> {row.region} / {row.lga} / {row.ward}<br>"
                    f"<b>Risk Score:</b> {row.maintenance_risk_score:.3f}",
                    max_width=260,
                ),
            ).add_to(rg)
        rg.add_to(m)

    if len(pts) > 1:
        m.fit_bounds([
            [float(pts["latitude"].min()), float(pts["longitude"].min())],
            [float(pts["latitude"].max()), float(pts["longitude"].max())],
        ])

    folium.LayerControl(collapsed=False).add_to(m)
    m.get_root().html.add_child(folium.Element(LEGEND_HTML))
    return m


def main():
    st.set_page_config(page_title="Water Point Maintenance Planner", layout="wide")
    st.title("Rural Water Point Failure Prediction - Maintenance Planner")

    ranked, routes = load_data()

    with st.sidebar:
        st.header("Filters")
        regions = st.multiselect("Region", sorted(ranked["region"].dropna().unique()))
        tiers = st.multiselect("Risk tier", ["High", "Medium", "Low"], default=["High"])
        top_n = st.slider("Show top N", 10, 1000, 100, 10)

    f, r = filter_data(ranked, routes, regions, tiers)
    tab1, tab2, tab3 = st.tabs(["Ranked maintenance list", "Interactive map", "Crew visit routes"])

    with tab1:
        if f.empty:
            st.info("No water points match the selected Region and Risk tier filters.")
        else:
            st.caption(f"{len(f):,} water points match; showing the {min(top_n, len(f)):,} highest-risk.")
            st.dataframe(f.head(top_n), use_container_width=True, hide_index=True)
            st.download_button(
                "Download ranked list (CSV)",
                f.head(top_n).to_csv(index=False),
                "ranked_list.csv",
                mime="text/csv",
            )

    with tab2:
        f_map = valid_gps(f)
        if f.empty or f_map.empty:
            st.info("No water points with valid GPS coordinates match the selected Region and Risk tier filters.")
        else:
            st.caption(
                f"{len(f):,} water points match ({len(f_map):,} with valid GPS coordinates displayed on map); "
                f"{len(valid_gps(r)):,} crew route stops match."
            )
            fmap = build_filtered_map(f, r)
            components.html(fmap.get_root().render(), height=650, scrolling=False)

    with tab3:
        if r.empty:
            st.info(
                "No crew route stops match the selected Region and Risk tier filters. "
                "(The pre-planned 100-stop crew route covers High-risk points in Lindi, Morogoro, Mtwara, and Singida.)"
            )
        else:
            total_km = r["distance_from_previous_km"].sum()
            st.caption(
                f"Filtered crew route: {len(r):,} of {len(routes):,} stops, {total_km:,.1f} km "
                "(straight-line Haversine distance, not road-network distance; nearest neighbour)."
            )
            st.dataframe(r, use_container_width=True, hide_index=True)
            st.download_button(
                "Download crew route (CSV)",
                r.to_csv(index=False),
                "crew_route.csv",
                mime="text/csv",
            )


if __name__ == "__main__":
    main()
