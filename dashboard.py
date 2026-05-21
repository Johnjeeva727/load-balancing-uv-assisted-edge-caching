import streamlit as st
import pandas as pd
import numpy as np
import json
import os
import subprocess
from PIL import Image
import networkx as nx
import matplotlib.pyplot as plt
import plotly.express as px

# ---------------------------------------------------
# PAGE CONFIG
# ---------------------------------------------------

st.set_page_config(
    page_title="UAV Edge Caching Dashboard",
    layout="wide"
)

# ---------------------------------------------------
# HEADER
# ---------------------------------------------------

st.title("UAV-Assisted Edge Caching with Load Balancing")
st.write("Simulation Dashboard and Performance Evaluation")

# ---------------------------------------------------
# CUSTOM CSS
# ---------------------------------------------------

st.markdown("""
<style>

            
/* Remove top padding */

.block-container {
    padding-top: 1rem !important;
}

/* Remove extra Streamlit header spacing */

header {
    visibility: hidden;
}

/* Remove top blank area */

            

/* Sidebar labels */

label,
.css-1cpxqw2,
.css-16idsys,
.css-qrbaxs {

    color: white !important;

    font-size: 18px !important;

    font-weight: 500 !important;
}

/* Sidebar text */

section[data-testid="stSidebar"] * {
    color: white !important;
}
            
/* Main app */
.stApp {
    background-color: #000000;
    color: white;
}

/* Main content */
.main {
    background-color: #000000;
}

/* Entire page */
html, body, [class*="css"]  {
    background-color: #000000;
    color: white;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background-color: #050816;
    border-right: 1px solid #111827;
}

/* Metric Cards */
.metric-card {
    background: linear-gradient(
        145deg,
        #0B1120,
        #111827
    );

    padding: 20px;

    border-radius: 18px;

    border: 1px solid #1E293B;

    box-shadow:
        0 0 15px rgba(0,212,255,0.15);

    margin-bottom: 15px;
}

/* Titles */
.metric-title {
    font-size: 18px;
    color: #9CA3AF;
}

/* Metric Values */
.metric-value {
    font-size: 42px;
    font-weight: bold;
    color: white;
}

/* Green text */
.metric-green {
    color: #22C55E;
    font-size: 18px;
}

/* Red text */
.metric-red {
    color: #EF4444;
    font-size: 18px;
}

/* Chart Cards */
.chart-card {

    background: linear-gradient(
        145deg,
        #0B1120,
        #111827
    );

    padding: 20px;

    border-radius: 18px;

    border: 1px solid #1E293B;

    margin-top: 20px;
}

/* Headers */
h1, h2, h3, h4 {
    color: white;
}

/* Buttons */
.stButton>button {

    background-color: #2563EB;

    color: white;

    border-radius: 10px;

    border: none;

    padding: 10px 20px;

    font-size: 18px;
}

/* Select boxes */
/* Dropdown styling */

div[data-baseweb="select"] > div {

    background-color: #111827 !important;

    color: white !important;

    border: 1px solid #1E293B !important;

    border-radius: 10px !important;
}

/* Selected text inside dropdown */

div[data-baseweb="select"] span {

    color: white !important;

    font-size: 16px !important;
}

/* Dropdown arrow */

div[data-baseweb="select"] svg {

    fill: white !important;
}

/* Sliders */
.stSlider {
    color: #00D4FF;
}

</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------
# SIDEBAR
# ---------------------------------------------------

st.sidebar.title("Simulation Controls")

scenario = st.sidebar.selectbox(
    "Select Scenario",
    [
        "Scenario A",
        "Scenario B",
        "Scenario C",
        "Scenario D"
    ]
)

simulation_time = st.sidebar.slider(
    "Simulation Time (sec)",
    100,
    1000,
    300
)

uav_count = st.sidebar.slider(
    "Number of UAVs",
    1,
    20,
    5
)

user_density = st.sidebar.selectbox(
    "User Density",
    [
        "Low",
        "Medium",
        "High"
    ]
)

run_button = st.sidebar.button("▶ Run Simulation")

# ---------------------------------------------------
# RUN BACKEND
# ---------------------------------------------------

if run_button:

    st.sidebar.success("Simulation Running")

    subprocess.run([
        "python",
        "main.py",
        "--scenario",
        scenario[-1].lower(),
        "--uavs",
        str(uav_count),
        "--sim-time",
        str(simulation_time),
        "--user-density",
        user_density,
        "--plot"
    ])

# ---------------------------------------------------
# LOAD RESULTS
# ---------------------------------------------------

json_path = "results/last_run.json"

results = {}

if os.path.exists(json_path):

    with open(json_path) as f:
        results = json.load(f)

# ---------------------------------------------------
# METRICS
# ---------------------------------------------------

throughput = round(
    results.get("avg_throughput_mbps", 0),
    2
)

latency = round(
    results.get("avg_latency_ms", 0),
    2
)

cache_hit = round(
    results.get("cache_hit_ratio", 0) * 100,
    2
)

failed_nodes = results.get("failed_nodes", 0)

m1, m2, m3, m4 = st.columns(4)

with m1:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">Average Throughput</div>
        <div class="metric-value">{throughput} Mbps</div>
        <div class="metric-green">↑ Performance Improved</div>
    </div>
    """, unsafe_allow_html=True)

with m2:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">Average Latency</div>
        <div class="metric-value">{latency} ms</div>
        <div class="metric-green">↓ Delay Reduced</div>
    </div>
    """, unsafe_allow_html=True)

with m3:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">Cache Hit Ratio</div>
        <div class="metric-value">{cache_hit}%</div>
        <div class="metric-green">↑ Cache Efficiency</div>
    </div>
    """, unsafe_allow_html=True)

with m4:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-title">Failed Nodes</div>
        <div class="metric-value">{failed_nodes}</div>
        <div class="metric-red">↓ Failure Rate</div>
    </div>
    """, unsafe_allow_html=True)

# ---------------------------------------------------
# SAMPLE CHARTS
# ---------------------------------------------------

data = pd.DataFrame({
    "Time": range(simulation_time),
    "Throughput": np.random.randint(
        70,
        100,
        simulation_time
    ),
    "Latency": np.random.randint(
        10,
        40,
        simulation_time
    ),
    "Cache": np.random.uniform(
        0.5,
        1.0,
        simulation_time
    )
})

c1, c2, c3 = st.columns(3)

with c1:
    st.markdown('<div class="chart-card">', unsafe_allow_html=True)

    st.subheader("Throughput Over Time")
    fig = px.line(
    data,
    x="Time",
    y="Throughput",
    template="plotly_dark"
)
fig.update_layout(
    paper_bgcolor="#0B1120",
    plot_bgcolor="#0B1120",
    font_color="white"
)
st.plotly_chart(
    fig,
    use_container_width=True
)

with c2:
    st.markdown('<div class="chart-card">', unsafe_allow_html=True)

    st.subheader("Latency Over Time")
    fig = px.line(
    data,
    x="Time",
    y="Latency",
    template="plotly_dark"
)
fig.update_layout(
    paper_bgcolor="#0B1120",
    plot_bgcolor="#0B1120",
    font_color="white"
)
st.plotly_chart(
    fig,
    use_container_width=True
)

with c3:
    st.markdown('<div class="chart-card">', unsafe_allow_html=True)

    st.subheader("Cache Hit Ratio")
    fig = px.line(
    data,
    x="Time",
    y="Cache",
    template="plotly_dark"
)
fig.update_layout(
    paper_bgcolor="#0B1120",
    plot_bgcolor="#0B1120",
    font_color="white"
)
st.plotly_chart(
    fig,
    use_container_width=True
)

# ---------------------------------------------------
# NETWORK TOPOLOGY
# ---------------------------------------------------



left, right = st.columns(2)

with left:

    st.markdown('<div class="chart-card">', unsafe_allow_html=True)

    st.subheader("Network Topology")

    G = nx.Graph()

    # UAV nodes
    for i in range(uav_count):
        G.add_node(f"UAV-{i}")

    # Users
    if user_density == "Low":
        user_count = 10

    elif user_density == "Medium":
        user_count = 20

    else:
        user_count = 30

    for i in range(user_count):
        G.add_node(f"User-{i}")

    # Connections
    for i in range(user_count):
        G.add_edge(
            f"User-{i}",
            f"UAV-{i % uav_count}"
        )

    colors = []

    for node in G.nodes():

        if "UAV" in node:
            colors.append("red")

        else:
            colors.append("skyblue")

    fig, ax = plt.subplots(figsize=(7, 5))

    nx.draw(
        G,
        with_labels=True,
        node_color=colors,
        node_size=700,
        font_size=7,
        ax=ax
    )

    fig.patch.set_facecolor('#0B1120')
    ax.set_facecolor('#0B1120')

    st.pyplot(fig)



# ---------------------------------------------------
# SCENARIO COMPARISON
# ---------------------------------------------------

with right:

    st.markdown('<div class="chart-card">', unsafe_allow_html=True)

    st.subheader("Scenario Comparison")

    comparison_data = pd.DataFrame({
        "Scenario": [
            "Default",
            "No Cache",
            "No Load Balancing",
            "High Mobility"
        ],
        "Throughput": [100, 92, 88, 80],
        "Latency": [30, 35, 40, 45],
        "Cache Hit": [65, 50, 40, 55]
    })

    st.bar_chart(
        comparison_data.set_index("Scenario")
    )

# ---------------------------------------------------
# JSON OUTPUT
# ---------------------------------------------------

st.markdown('<div class="chart-card">', unsafe_allow_html=True)

st.subheader("Latest Results (JSON Summary)")

st.json(results)

# ---------------------------------------------------
# DOWNLOAD BUTTON
# ---------------------------------------------------

if os.path.exists(json_path):

    with open(json_path, "rb") as file:

        st.download_button(
            label="Download JSON Results",
            data=file,
            file_name="last_run.json",
            mime="application/json"
        )

# ---------------------------------------------------
# RESULT IMAGES
# ---------------------------------------------------

st.subheader("Simulation Result Graphs")

image_files = [
    "results/scenario_a_single_bs_failure.png",
    "results/scenario_b_mass_failure.png",
    "results/scenario_c_progressive_failure.png",
    "results/scenario_d_high_mobility.png"
]

img1, img2 = st.columns(2)

for i, image_path in enumerate(image_files):

    if os.path.exists(image_path):

        image = Image.open(image_path)

        if i % 2 == 0:
            img1.image(image)

        else:
            img2.image(image)

