import streamlit as st
import pandas as pd
import plotly.express as px
from supabase_client import fetch_table

# Pengaturan halaman
st.set_page_config(
    page_title="Earthquake Monitoring",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 Earthquake Monitoring Dashboard")
st.caption("USGS → PySpark → Supabase → Streamlit")

# Mengambil data dari Supabase
@st.cache_data(ttl=60)
def load_data():
    return pd.DataFrame(
        fetch_table("earthquakes_clean")
    )

try:
    df = load_data()

    if df.empty:
        st.warning("Belum ada data gempa.")
        st.stop()

    # Persiapan data
    df["event_datetime"] = pd.to_datetime(
        df["event_datetime"], utc=True, errors="coerce"
    )

    df["magnitude"] = pd.to_numeric(
        df["magnitude"], errors="coerce"
    )

    df["depth_km"] = pd.to_numeric(
        df["depth_km"], errors="coerce"
    )

    st.sidebar.header("Filter Data Gempa")

    # Filter tanggal
    dates = df["event_datetime"].dropna()

    if not dates.empty:
        start_date = st.sidebar.date_input(
            "Tanggal mulai",
            value=dates.min().date()
        )
        end_date = st.sidebar.date_input(
            "Tanggal akhir",
            value=dates.max().date()
        )

        if start_date <= end_date:
            df = df[
                (df["event_datetime"].dt.date >= start_date) &
                (df["event_datetime"].dt.date <= end_date)
            ]
        else:
            st.sidebar.error("Tanggal mulai harus sebelum tanggal akhir.")

    # Filter wilayah
    regions = sorted(
        df["country_region"].dropna().unique().tolist()
    )

    selected_regions = st.sidebar.multiselect(
        "Negara/Wilayah",
        regions,
        default=regions
    )

    df = df[df["country_region"].isin(selected_regions)]

    # Filter magnitude
    if df["magnitude"].notna().any():
        min_mag = float(df["magnitude"].min())
        max_mag = float(df["magnitude"].max())

        if min_mag == max_mag:
            selected_mag = (min_mag, max_mag)
            st.sidebar.caption(f"Magnitude: {min_mag}")
        else:
            selected_mag = st.sidebar.slider(
                "Rentang Magnitude",
                min_mag,
                max_mag,
                (min_mag, max_mag)
            )

        df = df[
            df["magnitude"].between(
                selected_mag[0], selected_mag[1]
            )
        ]

    # Filter kategori magnitude
    categories = sorted(
        df["magnitude_category"].dropna().unique().tolist()
    )

    selected_categories = st.sidebar.multiselect(
        "Kategori Magnitude",
        categories,
        default=categories
    )

    df = df[
        df["magnitude_category"].isin(selected_categories)
    ]

    # Filter kedalaman
    depths = sorted(
        df["depth_category"].dropna().unique().tolist()
    )

    selected_depths = st.sidebar.multiselect(
        "Kategori Kedalaman",
        depths,
        default=depths
    )

    df = df[
        df["depth_category"].isin(selected_depths)
    ]

    # Filter tsunami
    tsunami_options = sorted(
        df["tsunami"].dropna().unique().tolist()
    )

    selected_tsunami = st.sidebar.multiselect(
        "Tsunami",
        tsunami_options,
        default=tsunami_options
    )

    df = df[df["tsunami"].isin(selected_tsunami)]

    # Filter alert
    alerts = sorted(
        df["alert"].dropna().unique().tolist()
    )

    selected_alerts = st.sidebar.multiselect(
        "Alert",
        alerts,
        default=alerts
    )

    include_null = st.sidebar.checkbox(
        "Termasuk alert kosong (NULL)",
        value=True
    )

    alert_mask = df["alert"].isin(selected_alerts)

    if include_null:
        alert_mask = alert_mask | df["alert"].isna()

    df = df[alert_mask]

    # Filter event type
    event_types = sorted(
        df["event_type"].dropna().unique().tolist()
    )

    selected_types = st.sidebar.multiselect(
        "Jenis Kejadian",
        event_types,
        default=event_types
    )

    df = df[df["event_type"].isin(selected_types)]

    # KPI
    st.subheader("Ringkasan Gempa")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Hasil Filter", f"{len(df):,}")
    c2.metric("Total Database", f"{len(load_data()):,}")

    avg_mag = df["magnitude"].mean()
    avg_depth = df["depth_km"].mean()

    c3.metric(
        "Rata-rata Magnitude",
        f"{avg_mag:.2f}" if pd.notna(avg_mag) else "-"
    )

    c4.metric(
        "Rata-rata Kedalaman",
        f"{avg_depth:.2f} km" if pd.notna(avg_depth) else "-"
    )

    if df.empty:
        st.warning("Tidak ada data sesuai filter.")
        st.stop()

    # Grafik tren gempa
    st.subheader("Tren Kejadian Gempa")

    daily = (
        df.dropna(subset=["event_datetime"])
        .assign(
            tanggal=lambda x: x["event_datetime"].dt.date
        )
        .groupby("tanggal")
        .size()
        .reset_index(name="total_event")
    )

    fig = px.line(
        daily,
        x="tanggal",
        y="total_event",
        markers=True,
        title="Jumlah Gempa per Hari"
    )

    st.plotly_chart(fig, use_container_width=True)

    # Grafik distribusi
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Distribusi Magnitude")
        fig = px.histogram(
            df.dropna(subset=["magnitude"]),
            x="magnitude",
            title="Distribusi Kekuatan Gempa"
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Distribusi Kedalaman")
        fig = px.histogram(
            df.dropna(subset=["depth_km"]),
            x="depth_km",
            title="Distribusi Kedalaman Gempa"
        )
        st.plotly_chart(fig, use_container_width=True)

    # Wilayah terdampak
    st.subheader("Wilayah dengan Gempa Terbanyak")

    location = (
        df.dropna(subset=["country_region"])
        .groupby("country_region")
        .size()
        .reset_index(name="total_event")
        .sort_values("total_event", ascending=False)
        .head(10)
    )

    fig = px.bar(
        location,
        x="country_region",
        y="total_event",
        title="10 Wilayah dengan Gempa Terbanyak"
    )

    st.plotly_chart(fig, use_container_width=True)

    # Peta episentrum
    st.subheader("Peta Episentrum Gempa")

    map_df = df.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    map_df["latitude"] = pd.to_numeric(
        map_df["latitude"], errors="coerce"
    )
    map_df["longitude"] = pd.to_numeric(
        map_df["longitude"], errors="coerce"
    )

    map_df = map_df.dropna(
        subset=["latitude", "longitude"]
    )

    map_df = map_df[
        map_df["latitude"].between(-90, 90) &
        map_df["longitude"].between(-180, 180)
    ]

    if not map_df.empty:
        fig = px.scatter_geo(
            map_df,
            lat="latitude",
            lon="longitude",
            color="magnitude",
            hover_name="place",
            hover_data=["depth_km", "event_type"],
            title="Lokasi Episentrum Gempa"
        )
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Tidak ada koordinat valid untuk ditampilkan.")

    # Data explorer
    st.subheader("Data Explorer")

    keyword = st.text_input(
        "Cari lokasi gempa"
    )

    if keyword:
        table = df[
            df["place"].astype(str).str.contains(
                keyword, case=False, na=False
            )
        ]
    else:
        table = df

    columns = [
        "event_datetime",
        "place",
        "magnitude",
        "depth_km",
        "event_type",
        "alert"
    ]

    st.dataframe(
        table[columns],
        use_container_width=True,
        hide_index=True
    )

except Exception as exc:
    st.error("Dashboard belum berhasil mengambil data.")
    st.code(str(exc))
    st.info(
        "Periksa koneksi Supabase dan konfigurasi Secrets."
    )
