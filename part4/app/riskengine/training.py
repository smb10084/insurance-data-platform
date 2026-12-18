"""Re-training of the approved county chronic-prevalence model (refactored from Part III src/ml/train3.py).

Model-risk policy: re-training refits the APPROVED specification (same inputs, same algorithm family, same factor
formula) on new data. Changing the specification (new inputs or a new algorithm) is a model change that needs the
full Part III selection study and a Model Risk Committee review, so it is not automated.
"""
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import KFold, LeaveOneGroupOut, cross_val_predict
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.inspection import permutation_importance

SEED = 42
TARGETS = {"CARDIOVASCULAR": "PLACES_CHD", "DIABETES": "PLACES_DIABETES", "CANCER": "PLACES_CANCER",
           "HYPERLIPIDEMIA": "PLACES_HIGHCHOL", "OBESITY": "PLACES_OBESITY", "CHRONIC_RESP": "PLACES_COPD"}
PRICED = ("CARDIOVASCULAR", "DIABETES", "CANCER")      # conditions the hospital / critical-illness factor is built on
FACTOR_SLOPE, FACTOR_MIN, FACTOR_MAX = 0.05, 0.90, 1.10


def make_model():
    return make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-3, 3, 25)))


def fill_missing(df, features):
    """County Health Rankings suppresses small-county values: fill with the state median (documented, not dropped)."""
    df = df.copy()
    filled = {}
    for c in features:
        n = int(df[c].isna().sum())
        if n:
            df[c] = df.groupby("state")[c].transform(lambda s: s.fillna(s.median()))
            filled[c] = n
    return df, filled


def factors_from(pred, slope=FACTOR_SLOPE, lo=FACTOR_MIN, hi=FACTOR_MAX):
    z = {c: (pred[c] - pred[c].mean()) / pred[c].std() for c in pred}
    comp = sum(z[c] for c in PRICED) / len(PRICED)
    return np.clip(1 + slope * comp, lo, hi), z


def fairness_table(df, pred, fac):
    df = df.copy()
    df["income_q"] = pd.qcut(df["CHR_INCOME"], 4, labels=["Q1 (lowest)", "Q2", "Q3", "Q4 (highest)"])
    df["rurality"] = np.where(df["CHR_RURAL"] >= 50, "RURAL", "URBAN")
    out = []
    for attr, col in (("INCOME_QUARTILE", "income_q"), ("RURALITY", "rurality")):
        for gv, idx in df.groupby(col, observed=True).groups.items():
            idx = np.array([df.index.get_loc(i) for i in idx])
            for cond, tgt in TARGETS.items():
                r = df[tgt].values[idx] - pred[cond][idx]
                out.append(dict(GroupAttribute=attr, GroupValue=str(gv)[:12], ConditionCode=cond, Counties=len(idx),
                                MeanResidual=round(float(r.mean()), 4), MAE=round(float(np.abs(r).mean()), 4),
                                MeanRateFactor=round(float(fac[idx].mean()), 4)))
    return pd.DataFrame(out)


def calibration_gap(ft):
    """Mean over conditions of (max - min) mean residual across income quartiles, in percentage points."""
    t = ft[ft.GroupAttribute == "INCOME_QUARTILE"]
    return float(t.groupby("ConditionCode")["MeanResidual"].agg(lambda s: s.max() - s.min()).mean())


def train(df, features, importance_repeats=10):
    """Fit one ridge model per condition. Returns predictions, fitted models, metrics, fairness and rate factors."""
    df = df.reset_index(drop=True)
    df, filled = fill_missing(df, features)
    X, groups = df[features].values, df["state"].values
    kf, logo = KFold(5, shuffle=True, random_state=SEED), LeaveOneGroupOut()
    oof, fitted, per_cond = {}, {}, []
    for cond, tgt in TARGETS.items():
        y = df[tgt].values
        p_cv = cross_val_predict(make_model(), X, y, cv=kf)
        p_lo = cross_val_predict(make_model(), X, y, cv=logo, groups=groups)
        oof[cond] = p_cv
        fitted[cond] = make_model().fit(X, y)
        per_cond.append(dict(condition=cond, r2_cv=r2_score(y, p_cv), mae_cv=mean_absolute_error(y, p_cv),
                             r2_loso=r2_score(y, p_lo), mae_loso=mean_absolute_error(y, p_lo)))
    pc = pd.DataFrame(per_cond)
    fac, z = factors_from(oof)
    fair = fairness_table(df, oof, fac)
    imp = {}
    for cond, tgt in TARGETS.items():
        pi = permutation_importance(fitted[cond], X, df[tgt].values, scoring="r2", n_repeats=importance_repeats, random_state=SEED)
        for f, v in zip(features, pi.importances_mean):
            imp.setdefault(f, []).append(v)
    importance = {f: float(np.mean(v)) for f, v in imp.items()}
    metrics = dict(counties=len(df), conditions=len(TARGETS), cv="5-fold random and leave-one-state-out",
                   r2_cv=round(float(pc.r2_cv.mean()), 3), mae_cv=round(float(pc.mae_cv.mean()), 3),
                   r2_loso=round(float(pc.r2_loso.mean()), 3), mae_loso=round(float(pc.mae_loso.mean()), 3),
                   calibration_gap_income=round(calibration_gap(fair), 4), filled_missing=filled,
                   socioeconomic_inputs=any(f in features for f in ("CHR_INCOME", "CHR_CHILD_POVERTY", "CHR_UNINSURED", "CHR_FOOD_INSECURE")),
                   protected_attributes_used=False, rate_factor_bounds=[FACTOR_MIN, FACTOR_MAX],
                   per_condition=pc.round(4).to_dict("records"))
    return dict(df=df, features=features, oof=oof, z=z, fitted=fitted, factors=fac, fairness=fair, metrics=metrics, importance=importance)


def drivers(result, top=None):
    """Linear decomposition of each county's factor into input contributions.

    For the priced conditions c, pred_c = b_c + sum_j w_cj (x_j - mu_j) / s_j, and the factor is
    1 + 0.05 * mean_c((pred_c - mean pred_c) / sd_c). Because the scaler is fitted on the same counties,
    mean pred_c = b_c, so each input j contributes 0.05 * mean_c(w_cj (x_j - mu_j) / s_j / sd_c).
    Rows: county_fips, measure_code, contribution (factor units), county_value, peer_mean, rank.
    """
    df, feats = result["df"], result["features"]
    X = df[feats].values
    contrib = np.zeros_like(X, dtype=float)
    for cond in PRICED:
        pipe = result["fitted"][cond]
        sc, rg = pipe.named_steps["standardscaler"], pipe.named_steps["ridgecv"]
        sd = result["oof"][cond].std()
        contrib += rg.coef_ * (X - sc.mean_) / sc.scale_ / sd
    contrib *= FACTOR_SLOPE / len(PRICED)
    means = X.mean(axis=0)
    rows = []
    for i, fips in enumerate(df["county_fips"]):
        order = np.argsort(-np.abs(contrib[i]))
        for rank, j in enumerate(order[:top] if top else order, start=1):
            rows.append((fips, feats[j], round(float(contrib[i, j]), 5), round(float(X[i, j]), 4), round(float(means[j]), 4), rank))
    return pd.DataFrame(rows, columns=["county_fips", "measure_code", "contribution", "county_value", "peer_mean", "rank"])
