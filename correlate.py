"""Fit the proxy weights from the calibration matrices built by proxybuild.py.

    python correlate.py --dir calibration/2025          # reads eC_dF.csv and IE_dF.csv there
    python correlate.py --ec my_eC.csv --ie my_IE.csv --out results.txt

The algorithm is the one in Correlateproxies.py, unchanged:
  stage 1  for each variable, non-negative day weights (T0..T4, summing to 1) that best
           predict Y from that variable alone;
  stage 2  non-negative coefficients on the five weighted "composite" variables;
  ranking  every subset of the variables is scored by leave-one-out cross-validation, and
           only subsets in which EVERY variable keeps a positive coefficient are listed.

What changed: it is importable (nothing runs on import), the stats printed under each ranked
equation are that equation's own (the old script printed the best subset's numbers for all of
them), a short list never crashes, statsmodels is optional, and - new - each equation is also
printed in the form used by config.py:

    Y = 5.0583
      + 20.5458 * (0.402*Drains_T0 + 0.372*Drains_T1 + ...)

with T0 the measurement day and T4 four days earlier (the labels of the calibration files), and
as the Equation(...) code to paste into config.py. The intercept IS used now: the model reads
concentrations straight from the equations.
"""
from __future__ import annotations

import argparse
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import nnls

import config as cfg

VARIABLES = list(cfg.CALIBRATION_VARIABLES)
LAGS = [f"T{i}" for i in range(cfg.CALIBRATION_LAGS)]
TARGET_COL = "Y"


# --------------------------------------------------------------------------
# Stage 1 and 2 (unchanged from Correlateproxies.py)
# --------------------------------------------------------------------------
def get_stage1_composites(X_df, y_vec, var_list):
    stage1_weights = {}
    composite_features = np.zeros((len(y_vec), len(var_list)))
    for idx, var in enumerate(var_list):
        X_var = X_df[[f"{var}_{lag}" for lag in LAGS]].values
        weights, _ = nnls(X_var - X_var.mean(axis=0), y_vec - y_vec.mean())
        weights = weights / weights.sum() if weights.sum() > 0 else np.ones(len(LAGS)) / len(LAGS)
        stage1_weights[var] = weights
        composite_features[:, idx] = X_var @ weights
    return stage1_weights, composite_features


def fit_stage2_positive(C_matrix, y_vec):
    """Y = intercept + C @ beta with beta >= 0."""
    c_mean, y_mean = C_matrix.mean(axis=0), y_vec.mean()
    beta, _ = nnls(C_matrix - c_mean, y_vec - y_mean)
    return y_mean - (c_mean @ beta), beta


def evaluate_subset_loocv(df, y, subset_vars):
    n = len(y)
    oof_preds = np.zeros(n)
    _, C_full = get_stage1_composites(df, y, subset_vars)
    _, beta_full = fit_stage2_positive(C_full, y)
    if np.any(beta_full <= 1e-9):          # a variable was zeroed out: skip the redundant subset
        return np.nan, -np.inf, beta_full
    for i in range(n):
        train = [j for j in range(n) if j != i]
        w_cv, C_train = get_stage1_composites(df.iloc[train], y[train], subset_vars)
        intercept_cv, beta_cv = fit_stage2_positive(C_train, y[train])
        c_test = np.array([df.iloc[i][[f"{v}_{lag}" for lag in LAGS]].values @ w_cv[v] for v in subset_vars])
        oof_preds[i] = intercept_cv + c_test @ beta_cv
    corr = np.corrcoef(y, oof_preds)[0, 1]
    r2_cv = 1.0 - np.sum((y - oof_preds) ** 2) / np.sum((y - np.mean(y)) ** 2)
    return corr, r2_cv, beta_full


# --------------------------------------------------------------------------
# Analysis and reporting
# --------------------------------------------------------------------------
def rank_subsets(df, y) -> pd.DataFrame:
    rows = []
    for k in range(1, len(VARIABLES) + 1):
        for combo in combinations(VARIABLES, k):
            subset = list(combo)
            corr, r2_cv, beta_full = evaluate_subset_loocv(df, y, subset)
            if np.isfinite(r2_cv):
                rows.append({"Included": ", ".join(subset),
                             "Dropped": ", ".join(v for v in VARIABLES if v not in subset) or "None (All 5)",
                             "Stage2_Coefs": np.round(beta_full, 4).tolist(),
                             "LOOCV_r": corr, "LOOCV_R2": r2_cv, "vars": subset})
    columns = ["Included", "Dropped", "Stage2_Coefs", "LOOCV_r", "LOOCV_R2", "vars"]
    return pd.DataFrame(rows, columns=columns).sort_values(by="LOOCV_R2", ascending=False).reset_index(drop=True)


def equation_terms(variables, beta, stage1, min_weight: float = 0.0005):
    """[(variable, coefficient, {lag: weight})]. Weights (stage 1) sum to 1; the coefficient is
    the stage-2 beta. Lags with a weight below min_weight are left out."""
    return [(var, float(b), {lag: float(w) for lag, w in enumerate(stage1[var]) if w >= min_weight})
            for var, b in zip(variables, beta)]


def equation_text(name: str, intercept: float, terms) -> list[str]:
    lines = [f"{name} = {intercept:.4f}"]
    for var, coef, lags in terms:
        inner = " + ".join(f"{w:.3f}*{var}_T{lag}" for lag, w in lags.items())
        lines.append(f"       + {coef:.4f} * ({inner})")
    return lines


def equation_code(name: str, intercept: float, terms) -> list[str]:
    """The same equation as config.py code (Equation / Term from config)."""
    lines = [f'Equation("{name}", {intercept:.4f}, (']
    for var, coef, lags in terms:
        parts = ", ".join(f"{lag}: {w:.4f}" for lag, w in lags.items())
        lines.append(f'    Term({coef:.4f}, {{"{var}": {{{parts}}}}}),')
    lines.append(")),")
    return lines


def _ols_summary(y, C, variables) -> str:
    try:
        import statsmodels.api as sm
    except ImportError:
        return "(statsmodels is not installed: OLS table skipped - pip install statsmodels)"
    return str(sm.OLS(y, sm.add_constant(pd.DataFrame(C, columns=variables))).fit().summary())


def analyse(name: str, df: pd.DataFrame, indicator, out, top: int = 10, ols: int = 1) -> None:
    """Write the full analysis of one calibration file to `out` (any file-like object)."""
    w = lambda text="": print(text, file=out)   # noqa: E731
    df = df.dropna().reset_index(drop=True) if df.isna().any().any() else df
    y = df[TARGET_COL].values.astype(float)

    w("=" * 70)
    w(f"ANALYSIS FOR: {name}   ({len(df)} rows)")
    w("=" * 70)
    all_weights, _ = get_stage1_composites(df, y, VARIABLES)
    w("--- Stage 1 Normalized Day Weights (T0 = measurement day .. T4 = four days earlier) ---")
    for var, weights in all_weights.items():
        w(f"{var}: {np.round(weights, 3)}")
    w()

    results = rank_subsets(df, y)
    w("--- Valid Positive-Only Combinations (Ranked by Out-of-Sample R²) ---")
    if results.empty:
        w("No subset has a strictly positive coefficient for every variable.")
        return
    w(results[["Included", "Dropped", "Stage2_Coefs", "LOOCV_r", "LOOCV_R2"]].to_string(index=False))
    w(f"\nNote: {len(results)} subsets were compared, so the best LOOCV R² is optimistic "
      f"(selection bias); with {len(df)} samples treat small differences between ranks as noise.")

    for rank in range(min(top, len(results))):
        row = results.iloc[rank]
        subset = row["vars"]
        stage1, C = get_stage1_composites(df, y, subset)
        intercept, beta = fit_stage2_positive(C, y)
        pred = intercept + C @ beta
        r2_in = 1.0 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2)

        w(f"\n--- Rank {rank + 1}: {', '.join(subset)} ---")
        w(f"Out-of-sample LOOCV r: {row['LOOCV_r']:.4f} | LOOCV R²: {row['LOOCV_R2']:.4f} | in-sample R²: {r2_in:.4f}")
        w(f"Intercept (const): {intercept:.4f}")
        for var, b in zip(subset, beta):
            w(f"  {var}: +{b:.4f}")
        terms = equation_terms(subset, beta, stage1)
        w("Equation (T0 = measurement day, T4 = four days earlier):")
        for line in equation_text("Y", intercept, terms):
            w("    " + line)
        w("As config.py code:")
        for line in equation_code("fit", intercept, terms):
            w("    " + line)
        if rank < ols:
            w(f"\n--- Full OLS Summary for rank {rank + 1} ---")
            w(_ols_summary(y, C, subset))
        w()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--dir", help="folder holding eC_dF.csv and IE_dF.csv (output goes there too)")
    parser.add_argument("--ec", help="E. coli calibration file")
    parser.add_argument("--ie", help="Enterococcus calibration file")
    parser.add_argument("--out", help="results file (default: analysis_results.txt next to the inputs)")
    parser.add_argument("--top", type=int, default=10, help="how many ranked equations to print in full")
    parser.add_argument("--ols", type=int, default=1, help="print the full OLS table for the top N (needs statsmodels)")
    args = parser.parse_args(argv)

    base = Path(args.dir) if args.dir else Path(".")
    jobs = [(Path(args.ec) if args.ec else base / "eC_dF.csv", cfg.ECOLI),
            (Path(args.ie) if args.ie else base / "IE_dF.csv", cfg.IE)]
    out_path = Path(args.out) if args.out else base / "analysis_results.txt"
    missing = [str(p) for p, _ in jobs if not p.exists()]
    if missing:
        print("file not found: " + ", ".join(missing), file=sys.stderr)
        return 1
    with open(out_path, "w", encoding="utf-8") as out:
        for path, indicator in jobs:
            analyse(path.name, pd.read_csv(path), indicator, out, args.top, args.ols)
    print(f"Done. Results written to {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
