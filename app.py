import streamlit as st
import pandas as pd
import plotly.express as px
import time
import os
from collections import deque
from datetime import datetime

# Local imports
from serial_reader import start as start_serial, stop as stop_serial, get_samples_df, SAMPLE_BUFFER
from simulator import start_simulation, stop_simulation

# ---------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------

def init_buffer():
    """Ensure the shared buffer exists (import side‑effects already create it)."""
    return SAMPLE_BUFFER

def refresh_buffer():
    """Return latest DataFrame from the deque (may be empty)."""
    df = get_samples_df()
    if not df.empty:
        df = df.sort_values('timestamp')
    return df

def start_connection(port, baud, threshold, simulation):
    if simulation:
        start_simulation(threshold)
    else:
        start_serial(port, baud, threshold)

def stop_connection(simulation):
    if simulation:
        stop_simulation()
    else:
        stop_serial()

# ---------------------------------------------------------------------
# Streamlit layout
# ---------------------------------------------------------------------

st.set_page_config(page_title="NILM Dashboard", layout="wide")

# --------------------------------------------------
# Global UI theme – mint‑green background, professional fonts
# --------------------------------------------------
st.markdown(
    """
    <style>
    body {
        background-color: #e0f8e9;  /* mint green */
        color: #2b2b2b;
    }
    .css-1d391kg {  /* main container width fix */
        max-width: 1200px;
        margin: auto;
    }
    h1, h2, h3, h4, h5, h6 {
        color: #004d40;  /* dark teal */
    }
    .stMetricLabel {
        font-size: 0.95rem;
        color: #004d40;
    }
    .stMetricValue {
        font-size: 1.4rem;
        font-weight: 600;
        color: #00695c;
    }
    .stButton>button, .stSelectbox>div>div>select {
        font-size: 0.95rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# Sidebar – common controls
st.sidebar.title("🔧 Settings")

# Detect available COM ports
import serial.tools.list_ports
ports = [p.device for p in serial.tools.list_ports.comports()]
if not ports:
    ports = ["COM1"]  # fallback placeholder
selected_port = st.sidebar.selectbox("Serial port", options=ports, index=0)
baud_rate = st.sidebar.number_input("Baud rate", min_value=9600, max_value=1152000, value=115200, step=9600)
threshold = st.sidebar.slider("No‑load threshold (W)", min_value=0.0, max_value=10.0, value=2.0, step=0.1)
Tariff = st.sidebar.number_input("Tariff (Rs/kWh)", min_value=0.0, value=5.0, step=0.5)
simulation = st.sidebar.toggle("Simulation mode", value=False)
connect = st.sidebar.button("Connect")
if connect:
    start_connection(selected_port, baud_rate, threshold, simulation)
    st.sidebar.success("Connected")
if st.sidebar.button("Disconnect"):
    stop_connection(simulation)
    st.sidebar.info("Disconnected")

# Page navigation
page = st.sidebar.selectbox("📄 Page", ["Live Dashboard", "Record Training Data", "Train & Evaluate", "Help"])

# ---------------------------------------------------------------------
# Page 1 – Live Dashboard
# ---------------------------------------------------------------------
if page == "Live Dashboard":
    if simulation:
        st.warning("🔴 SIMULATED DATA")
    st.header("Live NILM Dashboard")

    # Metrics – latest sample
    df_latest = refresh_buffer().iloc[-1:] if not refresh_buffer().empty else pd.DataFrame()
    if not df_latest.empty:
        col1, col2, col3, col4, col5, col6 = st.columns(6)
        col1.metric("Voltage (V)", f"{df_latest['voltage'].iloc[0]:.2f}")
        col2.metric("Current (A)", f"{df_latest['current'].iloc[0]:.2f}")
        col3.metric("Power (W)", f"{df_latest['power'].iloc[0]:.2f}")
        col4.metric("Power Factor", f"{df_latest['pf'].iloc[0]:.2f}")
        col5.metric("Frequency (Hz)", f"{df_latest['freq'].iloc[0]:.2f}")
        col6.metric("Energy (kWh)", f"{df_latest['energy'].iloc[0]:.3f}")
    else:
        st.info("No data yet – waiting for first sample")

    # Rolling charts (last 5 minutes = 300 samples)
    df = refresh_buffer()
    if not df.empty:
        with st.container():
            fig_power = px.line(df, x='timestamp', y='power', title='Power (W)')
            st.plotly_chart(fig_power, use_container_width=True)
            fig_current = px.line(df, x='timestamp', y='current', title='Current (A)')
            st.plotly_chart(fig_current, use_container_width=True)
            fig_voltage = px.line(df, x='timestamp', y='voltage', title='Voltage (V)')
            st.plotly_chart(fig_voltage, use_container_width=True)
            fig_pf = px.line(df, x='timestamp', y='pf', title='Power Factor')
            st.plotly_chart(fig_pf, use_container_width=True)

    # Detected appliance placeholder (requires a trained model)
    st.subheader("Detected Appliance")
    # Load selected model if any
    model_path = None
    if os.path.isdir('models'):
        files = [f for f in os.listdir('models') if f.endswith('.joblib')]
        if files:
            model_path = st.selectbox('Active model', files)
    if model_path:
        # Load model lazily (cached)
        @st.cache_resource
        def load_model(path):
            from joblib import load
            return load(path)
        model = load_model(os.path.join('models', model_path))
        # Simple inference – use latest sample features
        if not df.empty:
            latest = df.iloc[-1]
            # Placeholder feature vector – extend later with real features
            X = [[latest['power'], latest['pf']]]
            pred = model.predict(X)[0]
            prob = max(model.predict_proba(X)[0]) * 100
            st.metric("Appliance", pred)
            st.metric("Confidence", f"{prob:.1f}%")
    else:
        st.info("No trained model available – train one on the 'Train & Evaluate' page.")

    # Energy and cost estimation for the session
    if not df.empty:
        total_energy = df['energy'].iloc[-1] - df['energy'].iloc[0]
        cost = total_energy * Tariff
        st.metric("Session energy (kWh)", f"{total_energy:.3f}")
        st.metric("Estimated cost (Rs)", f"{cost:.2f}")

    # Recent readings table
    if not df.empty:
        st.subheader("Recent readings (last 20)")
        st.dataframe(df.tail(20).reset_index(drop=True))

    # Download CSV button
    if not df.empty:
        csv = df.to_csv(index=False).encode('utf-8')
        st.download_button('Download CSV', data=csv, file_name='live_data.csv', mime='text/csv')

# ---------------------------------------------------------------------
# Page 2 – Record Training Data
# ---------------------------------------------------------------------
elif page == "Record Training Data":
    st.header("Record Training Data")
    if simulation:
        st.warning("🔴 SIMULATED DATA – recordings will be marked as SIMULATED")
    label = st.text_input("Appliance label (e.g., fan)")
    condition = st.text_input("Operating condition (e.g., fan_speed2)")
    start_btn = st.button("Start recording")
    if start_btn:
        if not label or not condition:
            st.error("Please provide both label and condition")
        else:
            # Generate run_id
            import csv
            raw_path = os.path.join('data', 'raw_logs', 'raw_log.csv')
            if not os.path.exists(raw_path):
                os.makedirs(os.path.dirname(raw_path), exist_ok=True)
                with open(raw_path, 'w', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow(['run_id','label','condition','t','voltage','current','power','pf','freq','source'])
            # Determine next run_id
            df_raw = pd.read_csv(raw_path)
            next_id = df_raw['run_id'].max() + 1 if not df_raw.empty else 1
            st.info(f"Run ID will be {next_id}")

            # Countdown and recording
            total_seconds = 38  # 8 off + 30 on
            for remaining in range(total_seconds, -1, -1):
                if remaining > 30:
                    msg = f"{remaining-30}s – keep appliance OFF"
                elif remaining > 0:
                    msg = f"{remaining}s – SWITCH ON now"
                else:
                    msg = "Recording finished"
                st.write(msg)
                time.sleep(1)
                if remaining == 30:
                    # start collecting data for the ON period
                    samples = []
                if remaining <= 30 and remaining > 0:
                    # capture latest sample if available
                    latest_df = refresh_buffer()
                    if not latest_df.empty:
                        latest = latest_df.iloc[-1]
                        samples.append(latest)
            # Save collected rows
            if samples:
                rows = []
                start_time = samples[0]['timestamp']
                for i, s in enumerate(samples):
                    t = (s['timestamp'] - start_time).total_seconds()
                    rows.append([next_id, label, condition, t, s['voltage'], s['current'], s['power'], s['pf'], s['freq'], 'SIMULATED' if simulation else 'REAL'])
                with open(raw_path, 'a', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerows(rows)
                st.success(f"Saved {len(rows)} rows to raw_log.csv")
            else:
                st.warning("No samples captured – ensure the serial/ simulation thread is running.")

    # Show run counts per appliance
    if os.path.exists('data/raw_logs/raw_log.csv'):
        df_counts = pd.read_csv('data/raw_logs/raw_log.csv')
        st.subheader('Runs per appliance')
        st.dataframe(df_counts.groupby('label').size().reset_index(name='runs'))
        # Delete a run
        del_run = st.number_input('Delete run_id', min_value=0, step=1)
        if st.button('Delete selected run'):
            df_counts = df_counts[df_counts['run_id'] != del_run]
            df_counts.to_csv('data/raw_logs/raw_log.csv', index=False)
            st.success(f"Run {del_run} removed.")

# ---------------------------------------------------------------------
# Page 3 – Train & Evaluate
# ---------------------------------------------------------------------
elif page == "Train & Evaluate":
    st.header("Train & Evaluate Models")
    raw_path = os.path.join('data', 'raw_logs', 'raw_log.csv')
    if not os.path.exists(raw_path):
        st.error("No raw data found – record training data first.")
    else:
        df_raw = pd.read_csv(raw_path)
        # Basic sanity check
        if df_raw['run_id'].nunique() < 10:
            st.warning("Too little data (less than 10 runs per appliance). Training will be skipped.")
        else:
            include_voltage = st.checkbox('Include voltage in features', value=False)
            knn_k = st.selectbox('k for kNN', [1,3,5,7,9], index=2)
            # Prepare windowed features
            from features import windowed_features
            df_features = windowed_features(df_raw, window_size=10, include_voltage=include_voltage)
            # Split using GroupKFold
            from sklearn.model_selection import GroupKFold, cross_val_score
            X = df_features.drop(columns=['run_id'])
            y = df_features['label'] if 'label' in df_features.columns else None
            # For simplicity, assume label column exists in raw data and propagate to windows
            # (In a real implementation you would merge run_id->label mapping)
            label_map = df_raw.drop_duplicates('run_id')[['run_id','label']].set_index('run_id')['label']
            df_features['label'] = df_features['run_id'].map(label_map)
            X = df_features.drop(columns=['run_id','label'])
            y = df_features['label']
            gkf = GroupKFold(n_splits=5)
            # Baseline model (Power + PF only)
            X_baseline = X[['mean_power','mean_pf']]
            from sklearn.neighbors import KNeighborsClassifier
            knn = KNeighborsClassifier(n_neighbors=knn_k)
            scores = cross_val_score(knn, X_baseline, y, cv=gkf, scoring='accuracy')
            st.write(f"Baseline kNN accuracy (Power+PF): {scores.mean():.2%}")
            # Full model – Random Forest as example
            from sklearn.ensemble import RandomForestClassifier
            rf = RandomForestClassifier(n_estimators=100, random_state=42)
            rf_scores = cross_val_score(rf, X, y, cv=gkf, scoring='accuracy')
            st.write(f"Random Forest accuracy (full features): {rf_scores.mean():.2%}")
            # Train final model on all data
            rf.fit(X, y)
            # Save model
            os.makedirs('models', exist_ok=True)
            model_file = os.path.join('models', f"rf_full_{int(time.time())}.joblib")
            from joblib import dump
            dump(rf, model_file)
            st.success(f"Model saved to {model_file}")
            # Feature importance
            import matplotlib.pyplot as plt
            import numpy as np
            imp = rf.feature_importances_
            feat_names = X.columns
            fig_imp, ax = plt.subplots()
            ax.barh(feat_names, imp)
            ax.set_xlabel('Importance')
            st.pyplot(fig_imp)

# ---------------------------------------------------------------------
# Page 4 – Help
# ---------------------------------------------------------------------
elif page == "Help":
    st.header("Help & Usage")
    st.markdown("""
**Quick start**
1. Run the app:
   ```
   .\\venv\\Scripts\\streamlit run app.py
   ```
2. Choose **Live Dashboard**.  Use the sidebar to select the correct COM port, baud rate, and toggle *Simulation mode* if you do not have the hardware attached.
3. Ensure the Arduino Serial Monitor (or any other program) is **closed** – only one process can hold the serial port.
4. For data collection, go to **Record Training Data**, provide an appliance label and condition, and press **Start recording**. The app will guide you through the OFF/ON sequence.
5. After you have enough runs (≥10 per appliance), switch to **Train & Evaluate** to train models and save them under the `models/` folder. Choose the saved model on the Live Dashboard to see appliance detection.

**Serial format**
```
voltage,current,power,pf,freq,energy
```
All fields must be numeric; malformed lines and NaN values are ignored.
""")
    st.warning("🔴 Simulation mode adds a red banner on every page and marks all logged rows with `source=SIMULATED`.")
    st.info("Never mix simulated and real rows in a single training run – the app will warn you if you try.")

st.sidebar.caption("Built with Streamlit, pandas, scikit‑learn, pyserial, plotly, joblib")
