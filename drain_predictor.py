import streamlit as st
import pandas as pd
import plotly.graph_objects as go

# Page setup
st.set_page_config(page_title="Universal Drain Overflow Predictor", layout="wide")
st.title("🌧️ Universal Urban Drain Network & Early-Warning App")
st.markdown("Configure **any number of drains**, their dimensions, and network connections to predict overflow times and simulate interventions.")

# --- 1. GLOBAL WEATHER & BYPASS SETTINGS ---
st.sidebar.header("1. Rainfall & Catchment Settings")
R = st.sidebar.slider("Rainfall Intensity R (mm/hour)", min_value=5, max_value=250, value=80, step=5)
C = st.sidebar.slider("Surface Runoff Coefficient (C)", min_value=0.1, max_value=1.0, value=0.75, step=0.05)

st.sidebar.header("2. Bypass Gate Intervention (Eq. 7)")
use_bypass = st.sidebar.checkbox("Enable Auto Bypass Gate at 90% (Red Alert)", value=True)
Q_bypass = st.sidebar.slider("Bypass Gate Discharge Rate (m³/min)", 1.0, 30.0, 8.0, 0.5)

# --- 2. UNIVERSAL DRAIN NETWORK EDITOR ---
st.subheader("1️⃣ Configure Drain Network (Add, Edit, or Delete Rows)")
st.caption("Tip: Set 'Feeds Into' to another drain's exact name to couple them together, or 'River / Exit' if it drains out of town.")

default_data = pd.DataFrame([
    {"Drain Name": "Colony A", "Feeds Into": "Main Market C", "Length (m)": 100.0, "Width (m)": 1.0, "Depth (m)": 1.0, "Catchment Area (m²)": 5000.0, "Clean Outflow (m³/min)": 4.0, "Initial Water (m³)": 10.0, "Blockage (%)": 20.0},
    {"Drain Name": "Colony B", "Feeds Into": "Main Market C", "Length (m)": 120.0, "Width (m)": 1.0, "Depth (m)": 1.2, "Catchment Area (m²)": 6500.0, "Clean Outflow (m³/min)": 5.0, "Initial Water (m³)": 15.0, "Blockage (%)": 35.0},
    {"Drain Name": "Main Market C", "Feeds Into": "River / Exit", "Length (m)": 200.0, "Width (m)": 2.0, "Depth (m)": 1.5, "Catchment Area (m²)": 8000.0, "Clean Outflow (m³/min)": 12.0, "Initial Water (m³)": 40.0, "Blockage (%)": 25.0},
])

df = st.data_editor(default_data, num_rows="dynamic", use_container_width=True)

# --- 3. UNIVERSAL EQUATIONS 1 TO 6 ENGINE ---
results = {}
for _, row in df.iterrows():
    name = str(row["Drain Name"]).strip()
    if not name or name == "None":
        continue
    V_max = float(row["Length (m)"]) * float(row["Width (m)"]) * float(row["Depth (m)"])
    Q_out = float(row["Clean Outflow (m³/min)"]) * (1.0 - (float(row["Blockage (%)"]) / 100.0))
    local_in = float(row["Catchment Area (m²)"]) * (R / 60000.0) * C
    
    results[name] = {
        "Feeds Into": str(row["Feeds Into"]).strip(),
        "V_max": max(0.1, V_max),
        "V0": float(row["Initial Water (m³)"]),
        "Q_clean": float(row["Clean Outflow (m³/min)"]),
        "Q_out": Q_out,
        "Q_in": local_in,
        "blockage": float(row["Blockage (%)"]),

  }

# Network Coupling (Eq. 4: Multi-level upstream-to-downstream propagation)
# Run multiple passes so chains like A -> B -> C -> D calculate properly
for _ in range(len(results)):
    temp_in = {name: (df.loc[df["Drain Name"].str.strip() == name, "Catchment Area (m²)"].values[0] * (R / 60000.0) * C) for name in results}
    for name, data in results.items():
        target = data["Feeds Into"]
        if target in temp_in:
            temp_in[target] += data["Q_out"]
    for name in results:
        results[name]["Q_in"] = temp_in[name]

# Calculate Alert & Overflow Times (Eq. 6)
for name, r in results.items():
    net_rate = r["Q_in"] - r["Q_out"]
    if net_rate <= 0:
        r["t_yellow"], r["t_red"], r["t_flood"] = None, None, None
    else:
        r["t_yellow"] = round(max(0.0, (0.75 * r["V_max"] - r["V0"]) / net_rate), 1)
        r["t_red"] = round(max(0.0, (0.90 * r["V_max"] - r["V0"]) / net_rate), 1)
        r["t_flood"] = round(max(0.0, (r["V_max"] - r["V0"]) / net_rate), 1)

# --- 4. DISPLAY PREDICTIONS & PRIORITY RANKING ---
st.subheader("2️⃣ Predicted Alert & Overflow Timings (Without Bypass)")

if len(results) == 0:
    st.warning("Please add at least one drain in the table above.")
    st.stop()

# Priority Ranking Banner
flooding_drains = {name: r["t_flood"] for name, r in results.items() if r["t_flood"] is not None}
if flooding_drains:
    sorted_priority = sorted(flooding_drains.items(), key=lambda x: x[1])
    priority_text = " ➡️ ".join([f"**{idx+1}. {name}** ({t} min)" for idx, (name, t) in enumerate(sorted_priority)])
    st.error(f"🚨 **Municipal Dispatch Priority (Most Urgent First):** {priority_text}")
else:
    st.success("✅ **All Drains Safe:** Current drainage network can handle this rainfall intensity.")

cols = st.columns(len(results))
for idx, (name, r) in enumerate(results.items()):
            with cols[idx]:
            st.markdown(f"### {name}")
            st.caption(f"Flows into: **{r['Feeds Into']}**")
            st.write(f"**Inflow ($Q_{{in}}$):** {r['Q_in']:.2f} m³/m | **Outflow ($Q_{{out}}$):** {r['Q_out']:.2f} m³/m")
            
            # Get blockage % for tailored action advice
                    b_pct = r["blockage"]

            
            if r["t_flood"] is None:
                st.success("✅ Safe (No Overflow)")
                if b_pct >= 30:
                    st.info(f"🧹 **Preventive Action:** Schedule routine desilting ({int(b_pct)}% blocked).")
                else:
                    st.caption("🛡️ **Action:** Normal monitoring only.")
            else:
                st.warning(f"🟡 Yellow Alert (75%): **{r['t_yellow']} min**")
                st.error(f"🔴 Red Alert (90%): **{r['t_red']} min**")
                st.metric("🚨 Critical Overflow (100%)", f"{r['t_flood']} mins")
                
                # Dynamic Action Recommendation based on urgency & blockage
                if r["t_flood"] <= 20:
                    st.error(f"⚡ **IMMEDIATE ACTION:** Open Bypass Gate at {r['t_red']}m & divert market traffic!")
                elif b_pct >= 25:
                    st.warning(f"🚜 **NEAR-FUTURE ACTION:** Dispatch crew before {r['t_yellow']}m to clear {int(b_pct)}% plastic blockage.")
                else:
                    st.info(f"🚪 **STANDBY ACTION:** Alert operator to ready Bypass Gate by {r['t_red']}m.")


# --- 5. ANIMATED 2D DRAIN WATER LEVEL SIMULATION (EQUATIONS 5 & 7) ---
st.subheader("3️⃣ Animated Water Level Simulation (With Bypass Gate Intervention)")

sim_minutes = 60
time_steps = list(range(0, sim_minutes + 1, 2))
drain_names = list(results.keys())
fill_pct = {name: [] for name in drain_names}
V_curr = {name: results[name]["V0"] for name in drain_names}
gate_status = {name: False for name in drain_names}

for t in time_steps:
    for name in drain_names:
        pct = min(100.0, (V_curr[name] / results[name]["V_max"]) * 100.0)
        fill_pct[name].append(pct)
        
        # Trigger Bypass Gate at 90% if enabled
        if use_bypass and pct >= 90.0:
            gate_status[name] = True
        elif pct < 70.0:
            gate_status[name] = False  # Close gate once water level is safe
            
        net_q = results[name]["Q_in"] - results[name]["Q_out"]
        if gate_status[name]:
            net_q -= Q_bypass  # Eq 7 Intervention
            
        V_curr[name] = max(0.0, V_curr[name] + net_q * 2)

fig = go.Figure(
    data=[
        go.Bar(
            x=drain_names,
            y=[fill_pct[name][0] for name in drain_names],
            marker_color=["#3498db"] * len(drain_names),
            text=[f"{fill_pct[name][0]:.1f}%" for name in drain_names],
            textposition="auto"
        )
    ],
    layout=go.Layout(
        yaxis=dict(range=[0, 105], title="Drain Capacity Filled (%)"),
        xaxis=dict(title="Configured Drain Channels"),
        shapes=[
            dict(type="line", x0=-0.5, x1=len(drain_names)-0.5, y0=75, y1=75, line=dict(color="gold", width=2, dash="dash")),
            dict(type="line", x0=-0.5, x1=len(drain_names)-0.5, y0=90, y1=90, line=dict(color="red", width=2, dash="dash")),
            dict(type="line", x0=-0.5, x1=len(drain_names)-0.5, y0=100, y1=100, line=dict(color="darkred", width=3))
        ],
        updatemenus=[dict(
            type="buttons",
            showactive=False,
            buttons=[dict(label="▶️ Play Rain Simulation",
                          method="animate",
                          args=[None, {"frame": {"duration": 250, "redraw": True}, "fromcurrent": True}])]
        )]
    ),
    frames=[
        go.Frame(
            data=[go.Bar(
                y=[fill_pct[name][i] for name in drain_names],
                marker_color=[
                    "red" if fill_pct[name][i] >= 90 else ("orange" if fill_pct[name][i] >= 75 else "#3498db")
                    for name in drain_names
                ],
                text=[f"{fill_pct[name][i]:.1f}%" for name in drain_names]
            )],
            name=f"t={time_steps[i]} min",
            layout=go.Layout(title_text=f"Elapsed Rain Time: {time_steps[i]} Minutes")
        )
        for i in range(len(time_steps))
    ]
)

st.plotly_chart(fig, use_container_width=True)

# --- 6. HIDDEN BLOCKAGE REVERSE-CALCULATOR (FROM NOTEBOOK PAGE 1) ---
st.divider()
st.subheader("4️⃣ Hidden Blockage Detector (Reverse Field Diagnosis)")
st.write("If a drain overflowed faster than expected during real rain, enter the observed time to calculate hidden garbage/silt blockage:")

c1, c2, c3 = st.columns(3)
sel_drain = c1.selectbox("Select Drain to Diagnose", drain_names)
obs_time = c2.number_input("Observed Actual Overflow Time (minutes)", min_value=1.0, max_value=300.0, value=20.0)

r_diag = results[sel_drain]
req_net = (r_diag["V_max"] - r_diag["V0"]) / obs_time
actual_q_out = r_diag["Q_in"] - req_net
est_blockage = (1.0 - (actual_q_out / max(0.01, r_diag["Q_clean"]))) * 100.0

with c3:
    if est_blockage <= 0:
        st.success("✅ **0% Blockage:** Drain is clear.")
    elif est_blockage >= 100:
        st.error("🚨 **100% Blockage:** Drain is completely choked!")
    else:
        st.warning(f"⚠️ Estimated Hidden Blockage: **{est_blockage:.1f}%**")
