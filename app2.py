import math
import streamlit as st
import plotly.graph_objects as go

# ---------------------------------------------------------
# 1. PAGE CONFIG & DARK CONTROL-ROOM THEME
# ---------------------------------------------------------
st.set_page_config(page_title="Smart EV DLM Circuit Twin", layout="wide")

st.markdown(
    '<style>'
    '.stApp { background-color: #090D16; color: #F1F5F9; }'
    '.panel-card { background: linear-gradient(145deg, #111827, #1E293B); border: 1px solid #334155; border-radius: 12px; padding: 14px; text-align: center; }'
    '.panel-card-danger { background: linear-gradient(145deg, #2D0F14, #1E293B); border: 2px solid #EF4444; border-radius: 12px; padding: 14px; text-align: center; box-shadow: 0 0 20px rgba(239,68,68,0.3); }'
    '.gun-card { background: #0F172A; border: 1px solid #1E293B; border-radius: 12px; padding: 12px; text-align: center; margin-bottom: 8px; }'
    '.gun-card-active { background: #0B2920; border: 1px solid #10B981; border-radius: 12px; padding: 12px; text-align: center; margin-bottom: 8px; }'
    '.gun-card-throttled { background: #291D0A; border: 1px solid #F59E0B; border-radius: 12px; padding: 12px; text-align: center; margin-bottom: 8px; }'
    '.gun-card-danger { background: #2D0F14; border: 1px solid #EF4444; border-radius: 12px; padding: 12px; text-align: center; margin-bottom: 8px; }'
    '.shield-card { background: #111827; border-left: 4px solid #10B981; border-radius: 8px; padding: 12px 14px; margin-bottom: 10px; }'
    '.shield-card-tripped { background: #2D0F14; border-left: 4px solid #EF4444; border-radius: 8px; padding: 12px 14px; margin-bottom: 10px; }'
    '.precaution-box { background: #0F172A; border: 1px solid #334155; border-radius: 8px; padding: 12px 14px; margin-bottom: 8px; font-size: 13px; }'
    '.badge-ok { background:#064E3B; color:#34D399; padding:3px 10px; border-radius:999px; font-size:12px; font-weight:700; display:inline-block; }'
    '.badge-warn { background:#78350F; color:#FBBF24; padding:3px 10px; border-radius:999px; font-size:12px; font-weight:700; display:inline-block; }'
    '.badge-err { background:#7F1D1D; color:#F87171; padding:3px 10px; border-radius:999px; font-size:12px; font-weight:700; display:inline-block; }'
    '.badge-off { background:#1E293B; color:#94A3B8; padding:3px 10px; border-radius:999px; font-size:12px; font-weight:600; display:inline-block; }'
    '</style>',
    unsafe_allow_html=True
)

# ---------------------------------------------------------
# 2. SESSION STATE INITIALIZATION
# ---------------------------------------------------------
if "guns" not in st.session_state:
    st.session_state.guns = [True, True, True]  # 3 CCS2 EV Guns
if "fault_mode" not in st.session_state:
    st.session_state.fault_mode = "Normal"  # Normal, Short Circuit, Overheat

# ---------------------------------------------------------
# 3. HEADER & MASTER CONTROLS
# ---------------------------------------------------------
h1, h2 = st.columns([3, 1.2])
with h1:
    st.markdown("## ⚡ Smart EV Charging Station & Dynamic Load Management")
    st.caption("415V / 50Hz 3-Phase Digital Twin • ESP32 + ACS712 Current Sensing • PWM Duty-Cycle Control")
with h2:
    st.write("")
    dlm_enabled = st.toggle("🟢 ESP32 DLM Controller Active", value=True)

# Fault Simulation Bar (To Demonstrate Protection & Harm)
f_col1, f_col2, f_col3, f_col4 = st.columns([1.4, 1, 1, 1])
with f_col1:
    st.markdown("**🧪 Live Protection & Fault Stress Tests:**")
with f_col2:
    if st.button("✅ Normal Operation", use_container_width=True):
        st.session_state.fault_mode = "Normal"
        st.rerun()
with f_col3:
    if st.button("⚡ Test Short-Circuit Trip", use_container_width=True):
        st.session_state.fault_mode = "Short Circuit"
        st.rerun()
with f_col4:
    if st.button("🌡️ Test Thermal Overheat", use_container_width=True):
        st.session_state.fault_mode = "Overheat"
        st.rerun()

st.markdown("---")

# ---------------------------------------------------------
# 4. ELECTRICAL INPUTS (415V GRID, BUILDING, 3 CCS2 GUNS)
# ---------------------------------------------------------
col_grid, col_bldg, col_guns = st.columns([1.1, 1.1, 1.8])

with col_grid:
    feeder_limit_a = st.slider("415V Feeder Limit (Amps)", 60, 150, 100)
with col_bldg:
    bldg_load_a = st.slider("Building Base Load (Amps)", 5, 80, 22)

# 3-Phase Power Conversion: P(kW) = sqrt(3) * 415V * I(A) / 1000  (~0.7188 kW per Amp)
KW_PER_AMP = (math.sqrt(3) * 415.0) / 1000.0
GUN_MAX_KW = 30.0
GUN_MAX_A = GUN_MAX_KW / KW_PER_AMP  # ~41.7 A per 30 kW gun

feeder_limit_kw = feeder_limit_a * KW_PER_AMP
bldg_load_kw = bldg_load_a * KW_PER_AMP
active_guns = sum(st.session_state.guns)

# Core ESP32 DLM Algorithm
fault = st.session_state.fault_mode
available_a = max(0.0, feeder_limit_a - bldg_load_a)

if fault == "Short Circuit":
    # Instant Auto Relay Switch cuts EV power in <50ms
    per_gun_a = 0.0
    per_gun_kw = 0.0
    pwm_duty = 0
elif active_guns == 0:
    per_gun_a = 0.0
    per_gun_kw = 0.0
    pwm_duty = 0
elif dlm_enabled:
    # Thermal sensor derates by 40% if Overheat test is active
    thermal_factor = 0.6 if fault == "Overheat" else 1.0
    allocated_a = min(GUN_MAX_A * thermal_factor, available_a / active_guns)
    per_gun_a = allocated_a
    per_gun_kw = per_gun_a * KW_PER_AMP
    pwm_duty = int(round((per_gun_kw / GUN_MAX_KW) * 100))
else:
    # Uncontrolled: every connected gun pulls full 30 kW (~41.7A)
    per_gun_a = GUN_MAX_A
    per_gun_kw = GUN_MAX_KW
    pwm_duty = 100

total_ev_a = per_gun_a * active_guns
total_ev_kw = per_gun_kw * active_guns
total_feeder_a = bldg_load_a + total_ev_a
total_feeder_kw = bldg_load_kw + total_ev_kw

is_overload = (total_feeder_a > feeder_limit_a) and (fault != "Short Circuit")
is_harmed = is_overload or (fault in ["Short Circuit", "Overheat"])

# Render Grid Transformer Card
with col_grid:
    tx_cls = "panel-card-danger" if is_overload else "panel-card"
    tx_badge = (
        f'<span class="badge-err">OVERLOAD: {total_feeder_a:.1f}A / {feeder_limit_a}A</span>'
        if is_overload
        else f'<span class="badge-ok">SAFE: {total_feeder_a:.1f}A / {feeder_limit_a}A</span>'
    )
    tx_svg = (
        f'<svg width="95" height="75" viewBox="0 0 120 95">'
        f'<rect x="25" y="25" width="70" height="55" rx="6" fill="#1E293B" stroke="{"#EF4444" if is_overload else "#38BDF8"}" stroke-width="3"/>'
        f'<line x1="40" y1="32" x2="40" y2="73" stroke="#475569" stroke-width="3"/>'
        f'<line x1="60" y1="32" x2="60" y2="73" stroke="#475569" stroke-width="3"/>'
        f'<line x1="80" y1="32" x2="80" y2="73" stroke="#475569" stroke-width="3"/>'
        f'<rect x="38" y="8" width="8" height="17" fill="#94A3B8"/><rect x="56" y="8" width="8" height="17" fill="#94A3B8"/><rect x="74" y="8" width="8" height="17" fill="#94A3B8"/>'
        f'<polygon points="62,38 52,53 60,53 56,68 68,51 60,51" fill="{"#EF4444" if is_overload else "#38BDF8"}"/>'
        f'</svg>'
    )
    st.markdown(
        f'<div class="{tx_cls}">'
        f'<div style="font-weight:700; font-size:14px;">🔌 415V 3-Phase Feeder</div>'
        f'{tx_svg}'
        f'<div style="font-size:20px; font-weight:800;">{feeder_limit_a} A ({feeder_limit_kw:.1f} kW)</div>'
        f'{tx_badge}'
        f'</div>',
        unsafe_allow_html=True
    )

# Render College / Building Card
with col_bldg:
    lit_windows = int(round((bldg_load_a / 80.0) * 9))
    win_svg = ""
    c_idx = 0
    for r in range(3):
        for c in range(3):
            c_idx += 1
            col_w = "#FACC15" if c_idx <= lit_windows else "#334155"
            win_svg += f'<rect x="{35 + c*19}" y="{20 + r*16}" width="12" height="10" rx="1.5" fill="{col_w}"/>'
    bldg_svg = (
        f'<svg width="95" height="75" viewBox="0 0 120 95">'
        f'<rect x="25" y="10" width="70" height="72" rx="4" fill="#1E293B" stroke="#60A5FA" stroke-width="2.5"/>'
        f'{win_svg}'
        f'</svg>'
    )
    st.markdown(
        f'<div class="panel-card">'
        f'<div style="font-weight:700; font-size:14px;">🏫 College / Building Load</div>'
        f'{bldg_svg}'
        f'<div style="font-size:20px; font-weight:800;">{bldg_load_a} A ({bldg_load_kw:.1f} kW)</div>'
        f'<span class="badge-off">EV Headroom: {available_a:.1f} A</span>'
        f'</div>',
        unsafe_allow_html=True
    )

# Render 3 Interactive CCS2 EV Guns
with col_guns:
    st.markdown("**🚘 CCS2 Fast-Charging Ports (Click to Dock / Undock EVs)**")
    g_cols = st.columns(3)
    for i in range(3):
        docked = st.session_state.guns[i]
        with g_cols[i]:
            if not docked:
                g_cls, g_col, g_badge = "gun-card", "#475569", '<span class="badge-off">Standby</span>'
            elif fault == "Short Circuit":
                g_cls, g_col, g_badge = "gun-card-danger", "#EF4444", '<span class="badge-err">Relay Tripped</span>'
            elif is_overload:
                g_cls, g_col, g_badge = "gun-card-danger", "#EF4444", '<span class="badge-err">Overcurrent!</span>'
            elif per_gun_kw < GUN_MAX_KW:
                g_cls, g_col, g_badge = "gun-card-throttled", "#F59E0B", f'<span class="badge-warn">PWM {pwm_duty}%</span>'
            else:
                g_cls, g_col, g_badge = "gun-card-active", "#10B981", '<span class="badge-ok">Fast 30 kW</span>'

            car_svg = (
                '<svg width="85" height="48" viewBox="0 0 110 60"><rect x="10" y="10" width="90" height="40" rx="6" fill="none" stroke="#334155" stroke-width="2" stroke-dasharray="4,4"/><text x="55" y="34" fill="#64748B" font-size="11" text-anchor="middle">NO CAR</text></svg>'
                if not docked else
                f'<svg width="85" height="48" viewBox="0 0 110 60"><path d="M 5 30 L 18 30" stroke="{g_col}" stroke-width="3"/><path d="M 18 34 L 24 18 Q 28 12 38 12 L 68 12 Q 78 12 83 19 L 94 25 L 98 34 L 98 42 L 18 42 Z" fill="{g_col}"/><circle cx="34" cy="43" r="7" fill="#0F172A" stroke="#CBD5E1" stroke-width="2"/><circle cx="80" cy="43" r="7" fill="#0F172A" stroke="#CBD5E1" stroke-width="2"/></svg>'
            )
            st.markdown(
                f'<div class="{g_cls}">'
                f'<div style="font-size:12px; font-weight:700; color:#94A3B8;">CCS2 GUN #{i+1}</div>'
                f'{car_svg}'
                f'<div style="font-size:16px; font-weight:800;">{per_gun_kw:.1f} kW ({per_gun_a:.1f}A)</div>'
                f'<div style="margin-top:4px;">{g_badge}</div>'
                f'</div>',
                unsafe_allow_html=True
            )
            if st.button("Undock" if docked else "+ Dock EV", key=f"gun_btn_{i}", use_container_width=True):
                st.session_state.guns[i] = not st.session_state.guns[i]
                st.rerun()

# ---------------------------------------------------------
# 5. LIVE CIRCUIT SCHEMATIC & CURRENT FLOW + HARM DIAGNOSTICS
# ---------------------------------------------------------
st.markdown("### 🔬 Live Power Circuit Schematic & Current Flow Diagnostics")

# Determine colors & animation speed based on state
line_color = "#EF4444" if is_harmed else ("#F59E0B" if (active_guns > 0 and pwm_duty < 100) else "#10B981")
flow_dur = "0.5s" if is_overload else ("1.2s" if active_guns > 0 and fault != "Short Circuit" else "0s")

tx_box_stroke = "#EF4444" if is_overload else "#38BDF8"
rect_box_stroke = "#EF4444" if (is_overload or fault == "Overheat") else "#10B981"
relay_box_stroke = "#EF4444" if fault == "Short Circuit" else "#F59E0B"

circuit_svg = (
    f'<div style="background:#0F172A; border:1px solid #334155; border-radius:12px; padding:12px; overflow-x:auto;">'
    f'<svg width="100%" height="250" viewBox="0 0 960 250">'
    f'<defs>'
    f'<style>'
    f'@keyframes dashFlow {{ to {{ stroke-dashoffset: -24; }} }}'
    f'.current-line {{ stroke-dasharray: 8, 4; animation: dashFlow {flow_dur} linear infinite; }}'
    f'</style>'
    f'</defs>'
    # Stage 1: 415V Grid & ACS712
    f'<rect x="15" y="45" width="150" height="85" rx="8" fill="#1E293B" stroke="{tx_box_stroke}" stroke-width="2.5"/>'
    f'<text x="90" y="72" fill="#F8FAFC" font-size="13" font-weight="bold" text-anchor="middle">1. 415V 3-Ph Grid</text>'
    f'<text x="90" y="92" fill="#94A3B8" font-size="11" text-anchor="middle">ACS712 Sensor: {total_feeder_a:.1f}A</text>'
    f'<text x="90" y="112" fill="{tx_box_stroke}" font-size="11" font-weight="bold" text-anchor="middle">{"⚠️ THERMAL STRESS" if is_overload else "Breaker Closed"}</text>'
    # Wire 1 -> 2
    f'<line x1="165" y1="87" x2="225" y2="87" stroke="{line_color}" stroke-width="4" class="current-line"/>'
    # Stage 2: High-Voltage Isolation Transformer
    f'<rect x="225" y="45" width="160" height="85" rx="8" fill="#1E293B" stroke="{tx_box_stroke}" stroke-width="2.5"/>'
    f'<text x="305" y="72" fill="#F8FAFC" font-size="13" font-weight="bold" text-anchor="middle">2. Isolation Tx</text>'
    f'<text x="305" y="92" fill="#94A3B8" font-size="11" text-anchor="middle">Galvanic Shock Shield</text>'
    f'<text x="305" y="112" fill="{tx_box_stroke}" font-size="11" font-weight="bold" text-anchor="middle">{"🔥 CORE OVERLOAD" if is_overload else "415V AC Isolated"}</text>'
    # Wire 2 -> 3
    f'<line x1="385" y1="87" x2="445" y2="87" stroke="{line_color}" stroke-width="4" class="current-line"/>'
    # Stage 3: AC-to-DC Rectifier & DC-DC Converter
    f'<rect x="445" y="45" width="175" height="85" rx="8" fill="#1E293B" stroke="{rect_box_stroke}" stroke-width="2.5"/>'
    f'<text x="532" y="72" fill="#F8FAFC" font-size="13" font-weight="bold" text-anchor="middle">3. Rectifier + DC-DC</text>'
    f'<text x="532" y="92" fill="#94A3B8" font-size="11" text-anchor="middle">AC→DC • PWM Duty: {pwm_duty}%</text>'
    f'<text x="532" y="112" fill="{rect_box_stroke}" font-size="11" font-weight="bold" text-anchor="middle">{"🌡️ IGBT OVERHEAT" if (fault=="Overheat" or is_overload) else "Clean DC Output"}</text>'
    # Wire 3 -> 4 (Relay & CCS2)
    f'<line x1="620" y1="87" x2="680" y2="87" stroke="{line_color}" stroke-width="4" class="current-line"/>'
    # Stage 4: Fast Auto Relay & CCS2 Output
    f'<rect x="680" y="45" width="165" height="85" rx="8" fill="#1E293B" stroke="{relay_box_stroke}" stroke-width="2.5"/>'
    f'<text x="762" y="72" fill="#F8FAFC" font-size="13" font-weight="bold" text-anchor="middle">4. Auto Relay & CCS2</text>'
    f'<text x="762" y="92" fill="#94A3B8" font-size="11" text-anchor="middle">Active Guns: {active_guns} ({total_ev_kw:.1f} kW)</text>'
    f'<text x="762" y="112" fill="{relay_box_stroke}" font-size="11" font-weight="bold" text-anchor="middle">{"🛑 TRIPPED (<50ms)" if fault=="Short Circuit" else "Pilot Handshake OK"}</text>'
    # Bottom ESP32 Microcontroller Control Loop
    f'<rect x="225" y="165" width="490" height="65" rx="8" fill="#0B1324" stroke="#F59E0B" stroke-width="2"/>'
    f'<text x="470" y="190" fill="#FBBF24" font-size="13" font-weight="bold" text-anchor="middle">🧠 ESP32 Microcontroller Core (Optocoupler Isolated • <50ms Response)</text>'
    f'<text x="470" y="212" fill="#CBD5E1" font-size="11" text-anchor="middle">Reads ACS712 Current → Adjusts PWM Duty Cycle ({pwm_duty}%) → Commands Fast Relay Switches</text>'
    # Feedback dashed lines to ESP32
    f'<path d="M 90 130 L 90 198 L 225 198" fill="none" stroke="#38BDF8" stroke-width="2" stroke-dasharray="4,4"/>'
    f'<path d="M 532 165 L 532 130" fill="none" stroke="#F59E0B" stroke-width="2" stroke-dasharray="4,4"/>'
    f'<path d="M 715 198 L 762 198 L 762 130" fill="none" stroke="#EF4444" stroke-width="2" stroke-dasharray="4,4"/>'
    f'</svg>'
    f'</div>'
)
st.markdown(circuit_svg, unsafe_allow_html=True)

# Harm & Component Damage Alert Box
if fault == "Short Circuit":
    st.error("🛑 **FAULT DETECTED (SHORT CIRCUIT):** High surge current detected on CCS2 output! **Safety Shield #2 (Instant Auto Relay Switch)** opened the circuit in <50 ms, protecting the Rectifier IGBTs and 415V Feeder Breaker from permanent burn-out.")
elif fault == "Overheat":
    st.warning("🌡️ **THERMAL WARNING (IGBT / RECTIFIER OVERHEAT):** Converter temperature exceeded safe threshold! **Safety Shield #3 (Temperature Overheat Sensor)** automatically derated PWM duty cycle to 60% so charging continues safely without damaging semiconductor switches.")
elif is_overload:
    st.error(f"🔥 **CIRCUIT HARM ALERT (DLM IS OFF):** Total feeder draw is **{total_feeder_a:.1f} A** against a **{feeder_limit_a} A** limit! **Harmed Components:** (1) **415V Feeder Breaker** faces imminent thermal trip, (2) **Isolation Transformer windings** suffer $I^2R$ overheating and voltage sag, and (3) **Rectifier diodes** experience excessive current stress. Turn **ESP32 DLM ON** to eliminate harm.")
else:
    st.success(f"✅ **ALL CIRCUIT STAGES HEALTHY:** Total current (**{total_feeder_a:.1f} A**) is within the **{feeder_limit_a} A** feeder limit. Zero thermal stress on transformer windings or rectifier stages.")

# ---------------------------------------------------------
# 6. POWER CHART & SAFETY SHIELDS / PRECAUTIONS SECTION
# ---------------------------------------------------------
st.markdown("---")
left_chart, right_safety = st.columns([1.15, 1.35])

with left_chart:
    st.markdown("### 📊 Real-Time Feeder Current Split")
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Building Load", x=["Feeder"], y=[bldg_load_a], marker_color="#3B82F6"))
    fig.add_trace(go.Bar(name="EV Charging (3 Guns)", x=["Feeder"], y=[total_ev_a], marker_color="#EF4444" if is_overload else "#10B981"))
    fig.add_hline(y=feeder_limit_a, line_dash="dash", line_color="#EF4444", line_width=3, annotation_text=f"Feeder Limit ({feeder_limit_a}A)")
    fig.update_layout(
        barmode="stack",
        height=370,
        template="plotly_dark",
        paper_bgcolor="#111827",
        plot_bgcolor="#111827",
        margin=dict(l=20, r=20, t=30, b=20),
        yaxis=dict(range=[0, max(160, total_feeder_a + 20)], title="Current (Amps)")
    )
    st.plotly_chart(fig, use_container_width=True)

with right_safety:
    st.markdown("### 🛡️ 3 Safety Shields & Electrical Precautions")

    s1_cls = "shield-card-tripped" if is_overload else "shield-card"
    s2_cls = "shield-card-tripped" if fault == "Short Circuit" else "shield-card"
    s3_cls = "shield-card-tripped" if fault == "Overheat" else "shield-card"

    st.markdown(
        f'<div class="{s1_cls}">'
        f'<strong>1. High-Voltage Isolation Transformer</strong> — <span style="color:#34D399;">ACTIVE</span><br>'
        f'<span style="font-size:13px; color:#CBD5E1;">Galvanically isolates the 415V AC utility grid from the vehicle chassis so drivers never experience electric shock.</span>'
        f'</div>'
        f'<div class="{s2_cls}">'
        f'<strong>2. Instant Auto Relay Switch (&lt;50 ms Trip)</strong> — <span style="color:{"#F87171" if fault=="Short Circuit" else "#34D399"};">{"TRIPPED & PROTECTED" if fault=="Short Circuit" else "ARMED"}</span><br>'
        f'<span style="font-size:13px; color:#CBD5E1;">Cuts high-voltage DC power in milliseconds if ACS712 sensors detect a short-circuit or ground fault.</span>'
        f'</div>'
        f'<div class="{s3_cls}">'
        f'<strong>3. Temperature Overheat Sensor (Thermal Derating)</strong> — <span style="color:{"#FBBF24" if fault=="Overheat" else "#34D399"};">{"DERATING ACTIVE" if fault=="Overheat" else "MONITORING"}</span><br>'
        f'<span style="font-size:13px; color:#CBD5E1;">Automatically reduces PWM charging current if rectifier or cable temperatures rise during peak afternoon heat.</span>'
        f'</div>',
        unsafe_allow_html=True
    )

    st.markdown("**⚠️ Mandatory Operational Precautions:**")
    st.markdown(
        '<div class="precaution-box">'
        '• <strong>CCS2 Control Pilot Handshake:</strong> High-power DC pins remain dead (0V) until the top signal pins verify earthing and vehicle readiness to prevent arc sparks.<br>'
        '• <strong>Optocoupler MCU Isolation:</strong> Low-voltage ESP32 logic pins are optically isolated from 415V AC sensors and relay coils.<br>'
        '• <strong>Periodic Earthing & Insulation Check:</strong> Verify earth pit resistance (&lt;2 Ω) and inspect CCS2 connector seals before energizing.'
        '</div>',
        unsafe_allow_html=True
    )