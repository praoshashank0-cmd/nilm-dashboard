import pandas as pd
import numpy as np
from sklearn.model_selection import GroupKFold

def windowed_features(df, window_size=10, include_voltage=False):
    """Create rolling window features.
    df must contain columns: ['run_id','voltage','current','power','pf','timestamp']
    Returns DataFrame with a row per window and a 'run_id' column for grouping.
    """
    rows = []
    for run_id, group in df.groupby('run_id'):
        # ensure sorted by timestamp
        group = group.sort_values('timestamp')
        # roll windows
        for i in range(len(group) - window_size + 1):
            window = group.iloc[i:i+window_size]
            feats = {
                'run_id': run_id,
                'mean_power': window['power'].mean(),
                'mean_current': window['current'].mean(),
                'mean_pf': window['pf'].mean(),
                'std_power': window['power'].std(ddof=0),
                'power_slope': np.polyfit(np.arange(window_size), window['power'], 1)[0],
            }
            if include_voltage:
                feats['mean_voltage'] = window['voltage'].mean()
            rows.append(feats)
    return pd.DataFrame(rows)

def get_groups(df_features):
    """Return array of groups (run_id) for GroupKFold."""
    return df_features['run_id'].values
