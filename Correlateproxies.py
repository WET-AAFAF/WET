import numpy as np
import pandas as pd
from scipy.optimize import nnls
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
import statsmodels.api as sm

# Assume df has 30 rows: 'Y', plus columns like 'V1_T0', 'V1_T1', ..., 'V5_T4'
# Note: If a variable negatively affects Y, multiply its columns by -1 first.
# 1. Configuration

FILES = ['eC dF.csv','IE dF.csv']
TARGET_COL = 'Y'
VARIABLES = ['Drains', 'Urban', 'Storm', 'Rural', 'Recreation']
LAGS = ['T0', 'T1', 'T2', 'T3', 'T4']

# 2. Two-stage NNLS + Regression Function

def fit_two_stage(X_df, y_vec):
    stage1_weights = {}
    composite_features = np.zeros((len(y_vec), len(VARIABLES)))
    
    # Stage 1: Non-negative weights for T0..T4 per variable
    for idx, var in enumerate(VARIABLES):
        cols = [f"{var}_{lag}" for lag in LAGS]
        X_var = X_df[cols].values

        # Add intercept so baseline offset doesn't distort day weights
        X_with_const = np.column_stack([np.ones(len(y_vec)), X_var])
        
        # Allow intercept to be any sign by centering y and X first
        X_centered = X_var - X_var.mean(axis=0)
        y_centered = y_vec - y_vec.mean()
        
        weights, _ = nnls(X_centered, y_centered)
        if weights.sum() > 0:
            weights = weights / weights.sum()  # Normalize to sum to 1
        else:
            weights = np.ones(len(LAGS)) / len(LAGS)       # Fallback to equal average
            
        stage1_weights[var] = weights
        composite_features[:, idx] = X_var @ weights
        
    # Stage 2: Regress Y on the 5 composite variables
    stage2_model = LinearRegression().fit(composite_features, y_vec)
    return stage1_weights, composite_features, stage2_model

# 3. Run Analysis
for File_name in FILES:
    print("=" * 65)
    print(f"ANALYSIS FOR: {filename}")
    print("=" * 65)
    
    df = pd.read_csv(filename)
    
    # drop rows with missing values
    if df.isna().any().any():
        print(f"Note: Dropping {df.isna().any(axis=1).sum())} incomplete rows.")
        df = df.dropna().reset_index(drop=True)

    y = df[TARGET_COL].values

# 1. Fit on full dataset for interpretation
weights, C_full, final_model = fit_two_stage(df, y)

print("--- Stage 1 Normalized Day Weights (T0 to T-4) ---")
for var, w in weights.items():
    print(f"{var}: {np.round(w, 3)}")

print("\n--- Stage 2 OLS Summary ---")
X_sm = sm.add_constant(pd.DataFrame(C_full, columns=VARIABLES))
print(sm.OLS(y, X_sm).fit().summary())

# 2. Leave-One-Out Cross-Validation (Unbiased Performance)
oof_preds = np.zeros(len(y))
for i in range(len(y)):
    train_idx = [j for j in range(len(y)) if j != i]
    w_cv, _, mod_cv = fit_two_stage(df.iloc[train_idx], y[train_idx])
    
    # Build test row composite features using training weights
    c_test = np.array([
        df.iloc[i][[f"{var}_{lag}" for lag in lags]].values @ w_cv[var]
        for var in VARIABLES
    ]).reshape(1, -1)
    oof_preds[i] = mod_cv.predict(c_test)[0]

corr = np.corrcoef(y, oof_preds)[0, 1]
print(f"\nOut-of-Sample Correlation (r): {corr:.3f} (R² = {r2_score(y, oof_preds):.3f})")
