from contextlib import redirect_stdout
from itertools import combinations
import numpy as np
import pandas as pd
from scipy.optimize import nnls
import statsmodels.api as sm

# ==========================================
# 1. CONFIGURATION (Update filenames if needed)
# ==========================================
DATASETS = {
    'Pooled_eC_2025_2026': {
        'file_25': 'eC dF.csv',
        'drop_25': (),
        'file_26': 'eC dF 26.csv',
        'drop_26': (3, 5, 10, 18, 19, 28)
    },
    'Pooled_IE_2025_2026': {
        'file_25': 'IE dF.csv',
        'drop_25': (16, 19),
        'file_26': 'IE dF 26.csv',
        'drop_26': (5, 10, 19, 28)
    }
}

OUTPUT_FILE = 'pooled_25_26_results.txt'
TARGET_COL = 'Y'
VARIABLES = ['Drains', 'Urban', 'Storm', 'Rural', 'Recreation']
LAGS = ['T0', 'T1', 'T2', 'T3', 'T4']

# ==========================================
# 2. STAGE 1 & STAGE 2 FUNCTIONS
# ==========================================
def get_stage1_composites(X_df, y_vec, var_list):
    stage1_weights = {}
    composite_features = np.zeros((len(y_vec), len(var_list)))
    
    for idx, var in enumerate(var_list):
        cols = [f"{var}_{lag}" for lag in LAGS]
        X_var = X_df[cols].values
        
        X_centered = X_var - X_var.mean(axis=0)
        y_centered = y_vec - y_vec.mean()
        
        weights, _ = nnls(X_centered, y_centered)
        if weights.sum() > 0:
            weights = weights / weights.sum()
        else:
            weights = np.ones(len(LAGS)) / len(LAGS)
            
        stage1_weights[var] = weights
        composite_features[:, idx] = X_var @ weights
        
    return stage1_weights, composite_features

def fit_stage2_positive(C_matrix, y_vec):
    c_mean = C_matrix.mean(axis=0)
    y_mean = y_vec.mean()
    C_centered = C_matrix - c_mean
    y_centered = y_vec - y_mean
    
    beta, _ = nnls(C_centered, y_centered)
    intercept = y_mean - (c_mean @ beta)
    return intercept, beta

def evaluate_subset_loocv(df, y, subset_vars):
    n = len(y)
    oof_preds = np.zeros(n)
    
    _, C_full = get_stage1_composites(df, y, subset_vars)
    _, beta_full = fit_stage2_positive(C_full, y)
    if np.any(beta_full <= 1e-9):
        return np.nan, -np.inf, beta_full, oof_preds
    
    for i in range(n):
        train_idx = [j for j in range(n) if j != i]
        w_cv, C_train = get_stage1_composites(df.iloc[train_idx], y[train_idx], subset_vars)
        intercept_cv, beta_cv = fit_stage2_positive(C_train, y[train_idx])
        
        c_test = np.array([
            df.iloc[i][[f"{var}_{lag}" for lag in LAGS]].values @ w_cv[var]
            for var in subset_vars
        ])
        oof_preds[i] = intercept_cv + (c_test @ beta_cv)
        
    corr = np.corrcoef(y, oof_preds)[0, 1]
    ss_res = np.sum((y - oof_preds) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)
    r2_cv = 1.0 - (ss_res / ss_tot)
    return corr, r2_cv, beta_full, oof_preds

# ==========================================
# 3. LOAD, POOL & ANALYZE 2025 + 2026 DATA
# ==========================================
with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
    with redirect_stdout(f):
        for label, cfg in DATASETS.items():
            print("=" * 75)
            print(f"POOLED MULTI-YEAR ANALYSIS: {label}")
            print("=" * 75)
            
            df25 = pd.read_csv(cfg['file_25']).dropna().reset_index(drop=True)
            if cfg['drop_25']:
                df25 = df25.drop(index=list(cfg['drop_25'])).reset_index(drop=True)
                
            df26 = pd.read_csv(cfg['file_26']).dropna().reset_index(drop=True)
            if cfg['drop_26']:
                df26 = df26.drop(index=list(cfg['drop_26'])).reset_index(drop=True)
                
            df = pd.concat([df25, df26], ignore_index=True)
            y = df[TARGET_COL].values
            print(f"Total Pooled Clean Observations: N = {len(df)} (2025: {len(df25)}, 2026: {len(df26)})\n")
            
            all_weights, _ = get_stage1_composites(df, y, VARIABLES)
            print("--- Pooled Stage 1 Normalized Day Weights (T0 to T4) ---")
            for var, w in all_weights.items():
                print(f"{var}: {np.round(w, 3)}")
            print()
            
            subset_results = []
            for k in range(1, len(VARIABLES) + 1):
                for combo in combinations(VARIABLES, k):
                    subset_list = list(combo)
                    corr, r2_cv, beta_full, oof_preds = evaluate_subset_loocv(df, y, subset_list)
                    if np.isfinite(r2_cv):
                        dropped = [v for v in VARIABLES if v not in subset_list]
                        subset_results.append({
                            'Included': ', '.join(subset_list),
                            'Dropped': ', '.join(dropped) if dropped else 'None (All 5)',
                            'Stage2_Coefs': np.round(beta_full, 4).tolist(),
                            'LOOCV_r': corr,
                            'LOOCV_R2': r2_cv,
                            'vars': subset_list,
                            'oof_preds': oof_preds
                        })
                        
            results_df = pd.DataFrame(subset_results).sort_values(by='LOOCV_r', ascending=False).reset_index(drop=True)
            print("--- Valid Positive-Only Combinations (Ranked by Out-of-Sample Correlation r) ---")
            print(results_df[['Included', 'Dropped', 'Stage2_Coefs', 'LOOCV_r', 'LOOCV_R2']].to_string(index=False))
            print("\n")
            
            for rank_idx, row in results_df.head(5).iterrows():
                sub_vars = row['vars']
                _, C_sub = get_stage1_composites(df, y, sub_vars)
                sub_int, sub_beta = fit_stage2_positive(C_sub, y)
                
                print("-" * 75)
                print(f"RANK #{rank_idx + 1} POOLED SOLUTION: {', '.join(sub_vars)}")
                print("-" * 75)
                print(f"Out-of-Sample LOOCV r: {row['LOOCV_r']:.4f} | LOOCV R²: {row['LOOCV_R2']:.4f}")
                print(f"Intercept (const): {sub_int:.4f}")
                for v, b in zip(sub_vars, sub_beta):
                    print(f"  {v}: +{b:.4f}")
                print()
                X_sm = sm.add_constant(pd.DataFrame(C_sub, columns=sub_vars))
                print(sm.OLS(y, X_sm).fit().summary())
                print("\n")

print(f"Done! Pooled 2025+2026 results written to '{OUTPUT_FILE}'.")
