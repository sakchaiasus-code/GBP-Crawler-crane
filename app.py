import streamlit as st
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="GBP Calculator - Crawler Crane", layout="wide", page_icon="🏗️")

st.title("🏗️ Ground Bearing Pressure (GBP) Calculator")
st.markdown("**Crawler Crane — Based on ASME B30.5 / EN 13000 Principles**")

# ─────────────────────────── SIDEBAR INPUTS ───────────────────────────
with st.sidebar:
    st.header("⚙️ Crane Specifications")

    crane_upper = st.number_input("Upper Works Weight (kN)", value=800.0, min_value=0.0, step=10.0)
    crane_carbody = st.number_input("Carbody Weight (kN)", value=400.0, min_value=0.0, step=10.0)

    st.subheader("Track Geometry")
    track_length = st.number_input("Track Length L (m)", value=6.0, min_value=0.1, step=0.1)
    track_width = st.number_input("Track Shoe Width b (m)", value=0.9, min_value=0.1, step=0.05)
    track_centers = st.number_input("Distance Between Track Centers (m)", value=4.5, min_value=0.1, step=0.1)

    st.subheader("⚖️ Counterweights")
    cw_rear = st.number_input("Rear Counterweight (kN)", value=300.0, min_value=0.0, step=10.0)
    cw_carbody = st.number_input("Carbody Counterweight (kN)", value=0.0, min_value=0.0, step=10.0)

    st.subheader("🏗️ Lift Data")
    boom_weight = st.number_input("Boom Weight (kN)", value=80.0, min_value=0.0, step=5.0)
    boom_length = st.number_input("Boom Length (m)", value=30.0, min_value=1.0, step=1.0)
    load_weight = st.number_input("Hook Load / Lift Weight (kN)", value=500.0, min_value=0.0, step=10.0)
    radius = st.number_input("Operating Radius (m)", value=12.0, min_value=0.1, step=0.5)
    swing_angle = st.slider("Boom Swing Angle (° from front)", 0, 360, 0, step=5)

    st.subheader("🧱 Ground Support — Steel Mat")
    use_mat = st.checkbox("Use Steel Mat", value=True)
    if use_mat:
        mat_length = st.number_input("Mat Length (m)", value=6.0, min_value=0.1, step=0.1)
        mat_width = st.number_input("Mat Width (m)", value=1.5, min_value=0.1, step=0.1)
        mat_thickness = st.number_input("Mat Thickness (m)", value=0.15, min_value=0.01, step=0.01)
        spread_ratio = st.selectbox("Load Spread Ratio", ["1:1 (45°)", "1:2", "1:3"], index=0)
    else:
        mat_length = track_length
        mat_width = track_width
        mat_thickness = 0.0
        spread_ratio = "1:1 (45°)"

    st.subheader("🌍 Soil Capacity")
    allowable_gbp = st.number_input("Allowable Ground Bearing Capacity (kN/m²)", value=100.0, min_value=1.0, step=5.0)

# ─────────────────────────── CALCULATION ENGINE ───────────────────────────

# Track contact area (single track)
track_area = track_length * track_width  # m²
total_track_area = 2 * track_area  # both tracks

# Spread ratio factor
spread_map = {"1:1 (45°)": 1.0, "1:2": 0.5, "1:3": 1/3}
k_spread = spread_map[spread_ratio]

# Effective mat area under one track
if use_mat:
    spread_each_side = k_spread * mat_thickness
    eff_mat_length = min(mat_length + 2 * spread_each_side, mat_length)  # mat already >= track
    eff_mat_width = min(mat_width + 2 * spread_each_side, mat_width)
    # Effective contact: use mat dimensions (mat is larger than track shoe)
    eff_length = min(mat_length, track_length + 2 * k_spread * mat_thickness)
    eff_width = min(mat_width, track_width + 2 * k_spread * mat_thickness)
    eff_area_per_track = eff_length * eff_width
else:
    eff_length = track_length
    eff_width = track_width
    eff_area_per_track = track_area

# ── Weights & CG (longitudinal axis = boom direction at 0°) ──
# Sign convention: forward (+), rear (-)
# CG measured from centerline of crane (midpoint of tracks longitudinally)

# Rear CW offset: typically sits ~2 m behind crane center (simplified)
cw_rear_offset = -boom_length * 0.05  # rough rear offset

# Boom CG: at half boom length projected
boom_angle_rad = np.radians(swing_angle)
boom_horizontal_cg = (boom_length / 2) * np.cos(boom_angle_rad)
load_offset_x = radius * np.cos(boom_angle_rad)  # longitudinal
load_offset_y = radius * np.sin(boom_angle_rad)  # lateral

total_weight = crane_upper + crane_carbody + cw_rear + cw_carbody + boom_weight + load_weight

# Longitudinal moment about crane center (front positive)
M_long = (
    boom_weight * boom_horizontal_cg
    + load_weight * load_offset_x
    + cw_rear * cw_rear_offset
)

# Lateral moment about crane longitudinal axis (right positive)
M_lat = (
    boom_weight * (boom_length / 2) * np.sin(boom_angle_rad)
    + load_weight * load_offset_y
)

# Eccentricity
e_long = M_long / total_weight  # longitudinal eccentricity
e_lat = M_lat / total_weight    # lateral eccentricity

# ── Pressure on combined track footprint ──
# Combined footprint rectangle
fp_length = track_length
fp_width = track_centers + track_width  # outer edge to outer edge

A_combined = fp_length * fp_width

# Longitudinal pressure (along track length)
e_L = abs(e_long)
L = fp_length

if e_L <= L / 6:
    # Trapezoidal distribution
    P_avg = total_weight / A_combined
    P_max_long = P_avg * (1 + 6 * e_L / L)
    P_min_long = P_avg * (1 - 6 * e_L / L)
    dist_type = "Trapezoidal"
else:
    # Triangular distribution (partial contact)
    # Contact length: a = 3*(L/2 - e_L)
    a = 3 * (L / 2 - e_L)
    a = max(a, 0.01)
    P_max_long = 2 * total_weight / (fp_width * a)
    P_min_long = 0.0
    dist_type = "Triangular (partial contact)"

# Lateral distribution between tracks
B = fp_width
e_B = abs(e_lat)
if e_B <= B / 6:
    P_left_factor = 1 - 6 * e_B / B
    P_right_factor = 1 + 6 * e_B / B
else:
    # One track lifts
    a_lat = 3 * (B / 2 - e_B)
    a_lat = max(a_lat, 0.01)
    P_right_factor = 2.0
    P_left_factor = 0.0

# Determine loaded / unloaded side based on swing
if load_offset_y >= 0:  # load to the right
    P_track_near = P_max_long * P_right_factor / 2
    P_track_far = P_max_long * P_left_factor / 2
else:
    P_track_near = P_max_long * P_left_factor / 2
    P_track_far = P_max_long * P_right_factor / 2

# Per-track pressure (on track shoe area)
P_on_track_near = total_weight * P_right_factor / (2 * track_area) if e_B <= B / 6 else total_weight * P_right_factor / (2 * track_area)
P_on_track_far = total_weight * P_left_factor / (2 * track_area) if e_B <= B / 6 else 0.0

# Correct: use eccentricity-adjusted track loads
W_near = total_weight * (0.5 + e_B / B) if e_B <= B / 6 else total_weight * min(1.0, 3 * (B / 2 - e_B) / B * 2)
W_far = total_weight - W_near

# Per-track GBP with longitudinal eccentricity
def track_pressure(W_track, e_l, L_t, A_t):
    P_avg_t = W_track / A_t
    if e_l <= L_t / 6:
        Pmax = P_avg_t * (1 + 6 * e_l / L_t)
        Pmin = P_avg_t * (1 - 6 * e_l / L_t)
        return Pmax, Pmin, "Trapezoidal"
    else:
        a = max(3 * (L_t / 2 - e_l), 0.01)
        Pmax = 2 * W_track / (track_width * a)
        Pmin = 0.0
        return Pmax, Pmin, "Triangular"

P_near_max, P_near_min, dist_near = track_pressure(W_near, e_L, track_length, track_area)
P_far_max, P_far_min, dist_far = track_pressure(W_far, e_L, track_length, track_area)

P_max_track = max(P_near_max, P_far_max)

# Mat-reduced GBP
if use_mat:
    spread_per_side = k_spread * mat_thickness
    eff_L_mat = track_length + 2 * spread_per_side
    eff_W_mat = track_width + 2 * spread_per_side
    # Cap to mat dimensions
    eff_L_mat = min(eff_L_mat, mat_length)
    eff_W_mat = min(eff_W_mat, mat_width)
    eff_area_mat = eff_L_mat * eff_W_mat

    P_near_max_mat = P_near_max * track_area / eff_area_mat
    P_near_min_mat = P_near_min * track_area / eff_area_mat
    P_far_max_mat = P_far_max * track_area / eff_area_mat
    P_far_min_mat = P_far_min * track_area / eff_area_mat
    P_max_final = max(P_near_max_mat, P_far_max_mat)
    area_label = f"Mat Effective Area ({eff_L_mat:.2f}×{eff_W_mat:.2f} m)"
else:
    P_near_max_mat = P_near_max
    P_near_min_mat = P_near_min
    P_far_max_mat = P_far_max
    P_far_min_mat = P_far_min
    P_max_final = P_max_track
    area_label = f"Track Shoe Area ({track_length:.2f}×{track_width:.2f} m)"

# Unit conversions
P_max_kNm2 = P_max_final
P_max_tm2 = P_max_final / 9.81
P_max_psi = P_max_final * 0.14504

safety_ratio = allowable_gbp / P_max_final if P_max_final > 0 else 999

# ─────────────────────────── LAYOUT: RESULTS ───────────────────────────
col1, col2, col3 = st.columns(3)

with col1:
    st.metric("P_max (kN/m²)", f"{P_max_kNm2:.1f}")
    st.metric("P_max (T/m²)", f"{P_max_tm2:.2f}")
    st.metric("P_max (psi)", f"{P_max_psi:.1f}")

with col2:
    st.metric("Total Crane Weight (kN)", f"{total_weight:.1f}")
    st.metric("Long. Eccentricity e_L (m)", f"{e_L:.3f}")
    st.metric("Lat. Eccentricity e_B (m)", f"{e_B:.3f}")

with col3:
    st.metric("Allowable GBP (kN/m²)", f"{allowable_gbp:.1f}")
    st.metric("Safety Factor", f"{safety_ratio:.2f}")
    if P_max_final <= allowable_gbp:
        st.success("✅ SAFE — Within Allowable Bearing Capacity")
    else:
        st.error("❌ OVERSTRESSED — Exceeds Allowable Bearing Capacity")

st.divider()

# Distribution type note
st.info(f"**Pressure Distribution:** Near-side track → *{dist_near}* | Far-side track → *{dist_far}*  |  {area_label}")

# ─────────────────────────── PLOTS ───────────────────────────
tab1, tab2, tab3 = st.tabs(["📐 Top-Down View", "📊 Pressure Profile", "🌡️ Pressure Heatmap"])

# ── TAB 1: Top-Down View ──────────────────────────────────────────────
with tab1:
    fig_top = go.Figure()

    # Track rectangles
    track_x_left = -track_centers / 2 - track_width / 2
    track_x_right = track_centers / 2 - track_width / 2

    for x_pos, label, color in [
        (track_x_left, "Left Track", "steelblue"),
        (track_x_right, "Right Track", "darkorange"),
    ]:
        fig_top.add_shape(
            type="rect",
            x0=x_pos, y0=-track_length / 2,
            x1=x_pos + track_width, y1=track_length / 2,
            fillcolor=color, opacity=0.4, line=dict(color=color, width=2),
        )
        fig_top.add_annotation(
            x=x_pos + track_width / 2, y=track_length / 2 + 0.3,
            text=label, showarrow=False, font=dict(size=11),
        )

    # Mat outlines
    if use_mat:
        for x_pos in [track_x_left, track_x_right]:
            mx = x_pos + track_width / 2 - mat_width / 2
            fig_top.add_shape(
                type="rect",
                x0=mx, y0=-mat_length / 2,
                x1=mx + mat_width, y1=mat_length / 2,
                line=dict(color="green", width=2, dash="dash"),
                fillcolor="rgba(0,200,0,0.05)",
            )

    # Crane body (circle)
    fig_top.add_shape(
        type="circle", x0=-0.8, y0=-0.8, x1=0.8, y1=0.8,
        fillcolor="lightgray", line=dict(color="black", width=2),
    )

    # Boom line
    boom_end_x = radius * np.sin(boom_angle_rad)
    boom_end_y = radius * np.cos(boom_angle_rad)
    fig_top.add_trace(go.Scatter(
        x=[0, boom_end_x], y=[0, boom_end_y],
        mode="lines+markers",
        line=dict(color="red", width=3),
        marker=dict(size=[6, 12], color=["red", "darkred"]),
        name=f"Boom (R={radius}m, {swing_angle}°)",
    ))

    # CG marker
    cg_x = e_lat
    cg_y = e_long
    fig_top.add_trace(go.Scatter(
        x=[cg_x], y=[cg_y],
        mode="markers+text",
        marker=dict(symbol="x", size=14, color="purple", line=dict(width=3)),
        text=["CG"], textposition="top right",
        name="Resultant CG",
    ))

    fig_top.update_layout(
        title="Top-Down View — Crane & Track Layout",
        xaxis_title="Lateral (m)", yaxis_title="Longitudinal (m)",
        xaxis=dict(scaleanchor="y", zeroline=True),
        yaxis=dict(zeroline=True),
        height=520, showlegend=True,
    )
    st.plotly_chart(fig_top, use_container_width=True)

# ── TAB 2: Pressure Profile Along Track ──────────────────────────────
with tab2:
    x_track = np.linspace(0, track_length, 100)

    def pressure_profile(Pmax, Pmin, dist_type, L):
        if dist_type == "Trapezoidal":
            return Pmin + (Pmax - Pmin) * x_track / L
        else:
            # Triangular partial contact
            a = 3 * (L / 2 - e_L)
            a = max(a, 0.01)
            x_start = L - a
            profile = np.where(
                x_track >= x_start,
                Pmax * (x_track - x_start) / a,
                0.0,
            )
            return profile

    p_near = pressure_profile(P_near_max_mat, P_near_min_mat, dist_near, track_length)
    p_far = pressure_profile(P_far_max_mat, P_far_min_mat, dist_far, track_length)

    fig_prof = go.Figure()
    fig_prof.add_trace(go.Scatter(
        x=x_track, y=p_near,
        fill="tozeroy", mode="lines",
        line=dict(color="darkorange", width=2),
        fillcolor="rgba(255,165,0,0.3)",
        name="Near-side Track (Loaded)",
    ))
    fig_prof.add_trace(go.Scatter(
        x=x_track, y=p_far,
        fill="tozeroy", mode="lines",
        line=dict(color="steelblue", width=2),
        fillcolor="rgba(70,130,180,0.3)",
        name="Far-side Track",
    ))
    fig_prof.add_hline(
        y=allowable_gbp,
        line=dict(color="red", width=2, dash="dash"),
        annotation_text=f"Allowable GBP = {allowable_gbp} kN/m²",
        annotation_position="top left",
    )
    fig_prof.update_layout(
        title="Pressure Distribution Along Track Length",
        xaxis_title="Position Along Track (m)",
        yaxis_title="Ground Bearing Pressure (kN/m²)",
        height=420, legend=dict(orientation="h"),
    )
    st.plotly_chart(fig_prof, use_container_width=True)

    # Tabular summary
    st.markdown("#### Per-Track Summary")
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("**Near-side (Loaded) Track**")
        st.markdown(f"- P_max = **{P_near_max_mat:.1f} kN/m²**")
        st.markdown(f"- P_min = **{P_near_min_mat:.1f} kN/m²**")
        st.markdown(f"- Distribution: *{dist_near}*")
    with col_b:
        st.markdown("**Far-side Track**")
        st.markdown(f"- P_max = **{P_far_max_mat:.1f} kN/m²**")
        st.markdown(f"- P_min = **{P_far_min_mat:.1f} kN/m²**")
        st.markdown(f"- Distribution: *{dist_far}*")

# ── TAB 3: Heatmap ───────────────────────────────────────────────────
with tab3:
    n_long = 40
    n_lat = 20
    x_pos = np.linspace(0, track_length, n_long)

    def track_heat(Pmax, Pmin, dist, L):
        if dist == "Trapezoidal":
            return Pmin + (Pmax - Pmin) * x_pos / L
        else:
            a = max(3 * (L / 2 - e_L), 0.01)
            x_start = L - a
            return np.where(x_pos >= x_start, Pmax * (x_pos - x_start) / a, 0.0)

    heat_near = track_heat(P_near_max_mat, P_near_min_mat, dist_near, track_length)
    heat_far = track_heat(P_far_max_mat, P_far_min_mat, dist_far, track_length)

    # Build 2D grid: rows = lateral (track width), cols = longitudinal
    heat_near_2d = np.tile(heat_near, (n_lat, 1))
    heat_far_2d = np.tile(heat_far, (n_lat, 1))

    y_near = np.linspace(
        track_centers / 2 - track_width / 2,
        track_centers / 2 + track_width / 2,
        n_lat,
    )
    y_far = np.linspace(
        -track_centers / 2 - track_width / 2,
        -track_centers / 2 + track_width / 2,
        n_lat,
    )

    p_global_max = max(P_near_max_mat, P_far_max_mat, allowable_gbp)

    fig_heat = go.Figure()
    fig_heat.add_trace(go.Heatmap(
        z=heat_near_2d,
        x=x_pos,
        y=y_near,
        colorscale="RdYlGn_r",
        zmin=0, zmax=p_global_max,
        colorbar=dict(title="kN/m²", x=1.02),
        name="Near Track",
        showscale=True,
    ))
    fig_heat.add_trace(go.Heatmap(
        z=heat_far_2d,
        x=x_pos,
        y=y_far,
        colorscale="RdYlGn_r",
        zmin=0, zmax=p_global_max,
        showscale=False,
        name="Far Track",
    ))

    # Allowable threshold annotation
    fig_heat.add_annotation(
        text=f"⚠️ Allowable GBP = {allowable_gbp} kN/m²  |  P_max = {P_max_final:.1f} kN/m²",
        xref="paper", yref="paper", x=0.01, y=1.05,
        showarrow=False, font=dict(size=12),
    )

    fig_heat.update_layout(
        title="Ground Bearing Pressure Heatmap (Top View — Both Tracks)",
        xaxis_title="Along Track Length (m)",
        yaxis_title="Lateral Position (m)",
        height=460,
        yaxis=dict(scaleanchor="x"),
    )
    st.plotly_chart(fig_heat, use_container_width=True)

# ─────────────────────────── DETAILED REPORT ───────────────────────────
with st.expander("📋 Detailed Calculation Report"):
    st.markdown(f"""
| Parameter | Value |
|---|---|
| Total Weight | {total_weight:.2f} kN |
| Track Length (L) | {track_length:.2f} m |
| Track Width (b) | {track_width:.2f} m |
| Track Centers | {track_centers:.2f} m |
| Track Shoe Area (each) | {track_area:.3f} m² |
| Longitudinal Eccentricity (e_L) | {e_L:.3f} m |
| Lateral Eccentricity (e_B) | {e_B:.3f} m |
| L/6 Threshold | {track_length/6:.3f} m |
| Near-side Track Load | {W_near:.1f} kN |
| Far-side Track Load | {W_far:.1f} kN |
| Near-side P_max (on track) | {P_near_max:.1f} kN/m² |
| Far-side P_max (on track) | {P_far_max:.1f} kN/m² |
| Effective Area (after mat spread) | {eff_area_per_track:.3f} m² |
| **P_max (on soil)** | **{P_max_final:.1f} kN/m²** |
| **P_max (T/m²)** | **{P_max_tm2:.2f} T/m²** |
| **P_max (psi)** | **{P_max_psi:.1f} psi** |
| Allowable GBP | {allowable_gbp:.1f} kN/m² |
| Safety Factor | {safety_ratio:.2f} |
| Status | {"✅ SAFE" if P_max_final <= allowable_gbp else "❌ OVERSTRESSED"} |
    """)
