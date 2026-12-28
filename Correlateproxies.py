from itertools import combinations
import numpy as np
import pandas as pd
from scipy.optimize import nnls
import statsmodels.api as sm
from contextlib import redirect_stdout

# ==========================================
# 1. CONFIGURATION
# ==========================================
FILES = ['eC dF.csv','IE dF.csv']
TARGET_COL = 'Y'
VARIABLES = ['Drains', 'Urban', 'Storm', 'Rural', 'Recreation']
LAGS = ['T0', 'T1', 'T2', 'T3', 'T4']
OUTPUT_FILE = 'analysis_results.txt'

# ==========================================
# 2. STAGE 1: FIT NON-NEGATIVE DAY WEIGHTS # ==========================================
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

# ==========================================
# 3. EVALUATE SUBSET VIA LOOCV
# ==========================================
def fit_stage2_positive(C_matrix, y_vec):
    """Fits Y = intercept + C @ beta with strict constraint beta >= 0."""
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
    
    # First check on full dataset if all variables in this subset get positive weights (> 0)
    _, C_full = get_stage1_composites(df, y, subset_vars)
    _, beta_full = fit_stage2_positive(C_full, y)
    if np.any(beta_full <= 1e-9):
        # At least one variable was zeroed out -> skip redundant subset
        return np.nan, -np.inf, beta_full
    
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
    return corr, r2_cv, beta_full

# ==========================================
# 4. RUN ANALYSIS FOR EACH CSV FILE
# ==========================================
with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
    with redirect_stdout(f):
        for file_name in FILES:
            print("=" * 70)
            print(f"ANALYSIS FOR: {file_name}")
            print("=" * 70)
    
            df = pd.read_csv(file_name)
            if df.isna().any().any():
                df = df.dropna().reset_index(drop=True)
        
            y = df[TARGET_COL].values
    
            # Show Stage 1 weights across all 5 variables first
            all_weights, _ = get_stage1_composites(df, y, VARIABLES)
            print("--- Stage 1 Normalized Day Weights (T0 to T4) ---")
            for var, w in all_weights.items():
                print(f"{var}: {np.round(w, 3)}")
            print()
    
            # Test all 31 possible subsets of the 5 variables via LOOCV
            subset_results = []
            for k in range(1, len(VARIABLES) + 1):
                for combo in combinations(VARIABLES, k):
                    subset_list = list(combo)
                    corr, r2_cv, beta_full = evaluate_subset_loocv(df, y, subset_list)
                    
                    # Only keep subsets where EVERY included parameter has a strictly positive slope
                    if np.isfinite(r2_cv):
                        dropped = [v for v in VARIABLES if v not in subset_list]
                        subset_results.append({
                            'Included': ', '.join(subset_list),
                            'Dropped': ', '.join(dropped) if dropped else 'None (All 5)',
                            'Stage2_Coefs': np.round(beta_full, 4).tolist(),
                            'LOOCV_r': corr,
                            'LOOCV_R2': r2_cv,
                            'vars': subset_list
                        })
                    
            results_df = pd.DataFrame(subset_results).sort_values(by='LOOCV_R2', ascending=False)
            
            print("--- Valid Positive-Only Combinations (Ranked by Out-of-Sample R²) ---")
            print(results_df[['Included', 'Dropped', 'Stage2_Coefs', 'LOOCV_r', 'LOOCV_R2']].to_string(index=False))
            
            # Print final non-negative equation for the winning subset
            for i in range (0,11):
                best_vars = results_df.iloc[i]['vars']
                _, C_best = get_stage1_composites(df, y, best_vars)
                best_int, best_beta = fit_stage2_positive(C_best, y)
            
                y_pred_in = best_int + (C_best @ best_beta)
                r2_in = 1.0 - np.sum((y - y_pred_in)**2) / np.sum((y - y.mean())**2)
            
                print(f"\n--- Winning Positive-Constrained Equation: {', '.join(best_vars)} ---")
                print(f"Out-of-Sample LOOCV r: {results_df.iloc[0]['LOOCV_r']:.4f} | LOOCV R²: {results_df.iloc[0]['LOOCV_R2']:.4f}")
                print(f"Intercept (const): {best_int:.4f}")
                for v, b in zip(best_vars, best_beta):
                    print(f"  {v}: +{b:.4f}")
                
                print(f"\n--- Full OLS Summary for Best Subset: {', '.join(best_vars)} ---")
                X_sm = sm.add_constant(pd.DataFrame(C_best, columns=best_vars))
                print(sm.OLS(y, X_sm).fit().summary())
                print("\n")

print(f"Done! Full results including the OLS table written to '{OUTPUT_FILE}'.")

