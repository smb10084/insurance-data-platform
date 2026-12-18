"""Part III machine-learning model: forecast the county prevalence of the six chronic conditions from their risk factors.
Reads the gold zone of the data lake (lake/gold/risk/county_features_wide.csv, built in Part II from CDC PLACES and County
Health Rankings) and writes model v2.0 back to the lake (lake/gold/ml/) for verify3.py to load into the database.

Steps: 1 data cleanup and feature selection (missing values, collinearity / VIF, PCA - the lecture's "which labels matter"),
2 model selection (5 algorithms x 6 conditions, random 5-fold CV and leave-one-state-out CV), 3 fairness comparison
(with vs without socioeconomic inputs), 4 scoring, residuals and rate-factor proposals, 5 what-if scenarios, 6 charts."""
import os, json, warnings, datetime, itertools
import numpy as np, pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.model_selection import KFold, LeaveOneGroupOut, cross_val_predict, GridSearchCV
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.inspection import permutation_importance
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
LAKE = os.path.join(ROOT, "lake")
OUT = os.path.join(LAKE, "gold", "ml"); os.makedirs(OUT, exist_ok=True)
FIG = os.path.join(HERE, "figures"); os.makedirs(FIG, exist_ok=True)
MODELS_DIR = os.path.join(LAKE, "gold", "models"); os.makedirs(MODELS_DIR, exist_ok=True)
SEED = 42
TRAINED_AT, AS_OF, EFFECTIVE = "2026-11-22T10:00:00", "2026-11-22", "2027-07-01"

TARGETS = {"CARDIOVASCULAR": "PLACES_CHD", "DIABETES": "PLACES_DIABETES", "CANCER": "PLACES_CANCER",
           "HYPERLIPIDEMIA": "PLACES_HIGHCHOL", "OBESITY": "PLACES_OBESITY", "CHRONIC_RESP": "PLACES_COPD"}
CANDIDATES = ["PLACES_BPHIGH", "PLACES_SMOKING", "PLACES_BINGE", "PLACES_LPA", "PLACES_SLEEP", "PLACES_DEPRESSION", "CHR_AGE65", "CHR_RURAL",
              "CHR_INCOME", "CHR_CHILD_POVERTY", "CHR_UNINSURED", "CHR_PM25", "CHR_FOOD_ENV", "CHR_FOOD_INSECURE", "CHR_EXERCISE_ACCESS"]
EXCLUDED = {"CHR_LIFE_EXP": "Outcome, not a cause: life expectancy is itself driven by the conditions being predicted (target leakage).",
            "PLACES_STROKE": "Another chronic outcome (cardiovascular); using it would predict one outcome from another.",
            "PLACES_ASTHMA": "Another chronic outcome (respiratory); using it would predict one outcome from another."}
SES = ["CHR_INCOME", "CHR_CHILD_POVERTY", "CHR_UNINSURED", "CHR_FOOD_INSECURE"]
CHANGEABLE = ["PLACES_SMOKING", "PLACES_BINGE", "PLACES_LPA", "PLACES_SLEEP", "PLACES_DEPRESSION", "PLACES_BPHIGH"]

# palette (dataviz reference instance, light mode)
SURF, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
C1, C2, C3, C4 = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.facecolor": SURF, "figure.facecolor": SURF, "axes.grid": True, "grid.color": GRID,
                     "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 10, "axes.titleweight": "bold",
                     "axes.titlecolor": INK, "legend.frameon": False})
def save(fig, name):
    fig.tight_layout(); fig.savefig(os.path.join(FIG, name), dpi=200); plt.close(fig)

# ---------------------------------------------------------------- 1. data and cleanup
feat = pd.read_csv(os.path.join(LAKE, "gold", "risk", "county_features_wide.csv"), dtype={"county_fips": str})
geo = pd.read_csv(os.path.join(LAKE, "silver", "county_measures", "geo_county.csv"), dtype={"county_fips": str, "population": float})
df = feat.merge(geo, on="county_fips")
assert len(df) == 376
missing = {c: int(df[c].isna().sum()) for c in CANDIDATES if df[c].isna().sum()}
for c in missing:      # County Health Rankings suppresses small-county values: fill with the state median (documented, not dropped)
    df[c] = df.groupby("state")[c].transform(lambda s: s.fillna(s.median()))
assert not df[CANDIDATES + list(TARGETS.values())].isna().any().any()

def vif(X):
    Z = (X - X.mean()) / X.std()
    out = {}
    for c in Z.columns:
        others = Z.drop(columns=c)
        r2 = LinearRegression().fit(others, Z[c]).score(others, Z[c])
        out[c] = 1 / (1 - r2) if r2 < 1 else np.inf
    return out
corr = df[CANDIDATES].corr()
strong_pairs = sorted([(a, b, round(corr.loc[a, b], 2)) for a, b in itertools.combinations(CANDIDATES, 2) if abs(corr.loc[a, b]) >= 0.75], key=lambda x: -abs(x[2]))
MEDIATORS = {"PLACES_BPHIGH": "Dropped: highest VIF of all candidates and a clinical condition on the causal path (lifestyle -> high blood pressure -> heart disease); "
                                "as an input it would absorb the effect of the changeable factors."}
vif_all = vif(df[CANDIDATES])
dropped = {c: f"{r} VIF {vif_all[c]:.1f}." for c, r in MEDIATORS.items()}
selected = [c for c in CANDIDATES if c not in dropped]
vif_log = [{k: round(x, 2) for k, x in vif_all.items()}]
final_vif = vif(df[selected])

pca = PCA().fit(StandardScaler().fit_transform(df[CANDIDATES]))
evr = pca.explained_variance_ratio_
k90 = int(np.searchsorted(np.cumsum(evr), 0.90) + 1)
loadings = pd.DataFrame(pca.components_[:3].T, index=CANDIDATES, columns=["PC1", "PC2", "PC3"])
pc_top = {pc: [(i, round(loadings.loc[i, pc], 2)) for i in loadings[pc].abs().sort_values(ascending=False).index[:4]] for pc in loadings}

# ---------------------------------------------------------------- 2. model selection
def algos():
    return {
        "Linear regression": make_pipeline(StandardScaler(), LinearRegression()),
        "Ridge regression": make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-3, 3, 25))),
        "PCA + linear (PCR)": make_pipeline(StandardScaler(), PCA(n_components=k90), LinearRegression()),
        "Random forest": RandomForestRegressor(n_estimators=400, min_samples_leaf=3, random_state=SEED, n_jobs=-1),
        "Gradient boosting": HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=10, random_state=SEED),
    }
kf = KFold(5, shuffle=True, random_state=SEED)
logo, groups = LeaveOneGroupOut(), df["state"].values
def evaluate(features):
    rows = []
    for cond, tgt in TARGETS.items():
        X, y = df[features].values, df[tgt].values
        base_mae = mean_absolute_error(y, np.full_like(y, y.mean()))
        for name, m in algos().items():
            p_cv = cross_val_predict(m, X, y, cv=kf)
            p_lo = cross_val_predict(m, X, y, cv=logo, groups=groups)
            rows.append(dict(condition=cond, model=name, r2_cv=r2_score(y, p_cv), mae_cv=mean_absolute_error(y, p_cv),
                             r2_loso=r2_score(y, p_lo), mae_loso=mean_absolute_error(y, p_lo), mae_mean_baseline=base_mae))
    return pd.DataFrame(rows)
res_full = evaluate(selected)
NO_SES = [c for c in selected if c not in SES]
res_noses = evaluate(NO_SES)
summ = lambda r: r.groupby("model")[["r2_cv", "mae_cv", "r2_loso", "mae_loso"]].mean().sort_values("mae_loso")
SIMPLICITY = ["Ridge regression", "Linear regression", "PCA + linear (PCR)", "Random forest", "Gradient boosting"]
def choose(res):
    sm = summ(res); best = sm["mae_loso"].min()
    ok = [m for m in SIMPLICITY if sm.loc[m, "mae_loso"] <= best * 1.02]
    return ok[0]

# small tuning of the chosen family (grid on the random-fold CV, reported once)
best_algo = choose(res_full)
tune_grid = {"Gradient boosting": {"learning_rate": [0.03, 0.05, 0.1], "max_leaf_nodes": [7, 15, 31]},
             "Random forest": {"min_samples_leaf": [1, 3, 5], "max_features": [0.5, 1.0]}}.get(best_algo)
tuned = {}
if tune_grid:
    for cond, tgt in TARGETS.items():
        gs = GridSearchCV(algos()[best_algo], tune_grid, cv=kf, scoring="neg_mean_absolute_error").fit(df[selected].values, df[tgt].values)
        tuned[cond] = gs.best_params_

def final_model(cond):
    m = algos()[best_algo]
    if cond in tuned: m.set_params(**tuned[cond])
    return m

# ---------------------------------------------------------------- 3. fairness comparison (production uses the variant chosen below)
def oof_and_fit(features):
    pred, fitted = {}, {}
    for cond, tgt in TARGETS.items():
        m = final_model(cond)
        pred[cond] = cross_val_predict(m, df[features].values, df[tgt].values, cv=kf)     # out-of-fold: honest residuals
        fitted[cond] = m.fit(df[features].values, df[tgt].values)
    return pred, fitted
oof_full, fit_full = oof_and_fit(selected)
oof_noses, fit_noses = oof_and_fit(NO_SES)
df["income_q"] = pd.qcut(df["CHR_INCOME"], 4, labels=["Q1 (lowest)", "Q2", "Q3", "Q4 (highest)"])
df["rurality"] = np.where(df["CHR_RURAL"] >= 50, "RURAL", "URBAN")

def factors_from(pred):
    z = {c: (pred[c] - pred[c].mean()) / pred[c].std() for c in TARGETS}
    comp = (z["CARDIOVASCULAR"] + z["DIABETES"] + z["CANCER"]) / 3
    return np.clip(1 + 0.05 * comp, 0.90, 1.10), z
fac_full, _ = factors_from(oof_full)
fac_noses, _ = factors_from(oof_noses)
v1 = pd.read_csv(os.path.join(LAKE, "gold", "risk", "rate_adjustment_proposals_v1_0.csv"), dtype={"county_fips": str}).set_index("county_fips")["factor"]
df["factor_v1"] = df["county_fips"].map(v1)
def group_table(pred, fac):
    out = []
    for attr, col in (("INCOME_QUARTILE", "income_q"), ("RURALITY", "rurality")):
        for gv, idx in df.groupby(col, observed=True).groups.items():
            idx = np.array(list(idx))
            for cond, tgt in TARGETS.items():
                r = df.loc[idx, tgt].values - pred[cond][idx]
                out.append(dict(GroupAttribute=attr, GroupValue=str(gv)[:12], ConditionCode=cond, Counties=len(idx),
                                MeanResidual=round(float(r.mean()), 4), MAE=round(float(np.abs(r).mean()), 4), MeanRateFactor=round(float(fac[idx].mean()), 4)))
    return pd.DataFrame(out)
fair_full, fair_noses = group_table(oof_full, fac_full), group_table(oof_noses, fac_noses)
gap = lambda ft: ft[ft.GroupAttribute == "INCOME_QUARTILE"].groupby("ConditionCode")["MeanResidual"].agg(lambda s: s.max() - s.min()).mean()
acc_cost = summ(res_noses).loc[best_algo, "mae_cv"] - summ(res_full).loc[best_algo, "mae_cv"]
# Decision rule (governance): drop the socioeconomic inputs unless doing so costs more than 0.15 percentage points of MAE
# or makes the income-group calibration gap worse.
use_noses = acc_cost <= 0.15 and gap(fair_noses) <= gap(fair_full) + 0.05
PROD = NO_SES if use_noses else selected
oof, fitted, fac, fair = (oof_noses, fit_noses, fac_noses, fair_noses) if use_noses else (oof_full, fit_full, fac_full, fair_full)
res_prod = res_noses if use_noses else res_full
if choose(res_prod) != best_algo:   # re-fit if the production variant prefers another algorithm
    best_algo = choose(res_prod); tuned = {}
    oof_p, fit_p = oof_and_fit(PROD); oof, fitted = oof_p, fit_p; fac = factors_from(oof)[0]
    fair = group_table(oof, fac)

# ---------------------------------------------------------------- 4. importance, scoring, residuals, rate factors
imp_rows = []
for cond, tgt in TARGETS.items():
    pi = permutation_importance(fitted[cond], df[PROD].values, df[tgt].values, scoring="r2", n_repeats=15, random_state=SEED)
    for f, v in zip(PROD, pi.importances_mean): imp_rows.append(dict(condition=cond, feature=f, importance=v))
imp = pd.DataFrame(imp_rows)
imp_mean = imp.groupby("feature")["importance"].mean().sort_values(ascending=False)

pred_rows, z = [], factors_from(oof)[1]
for cond, tgt in TARGETS.items():
    zc = z[cond]; rank = pd.Series(zc).rank(method="first").values
    for i, r in df.iterrows():
        pred_rows.append(dict(county_fips=r.county_fips, condition_code=cond, observed=round(r[tgt], 4), predicted=round(float(oof[cond][i]), 4),
                              residual=round(float(r[tgt] - oof[cond][i]), 4), risk_index=round(float(zc[i]), 4), percentile_rank=round(float((rank[i] - 1) / (len(df) - 1)), 4)))
pd.DataFrame(pred_rows).to_csv(os.path.join(OUT, "county_predictions_v2_0.csv"), index=False)
rates = pd.DataFrame(dict(county_fips=df.county_fips, lob="AH", series="HEALTH", plan="HOSP-BASE", factor=np.round(fac, 4)))
rates.to_csv(os.path.join(OUT, "rate_adjustment_proposals_v2_0.csv"), index=False)
df["factor_v2"] = fac
for cond in TARGETS:
    joblib.dump(fitted[cond], os.path.join(MODELS_DIR, f"county_prevalence_v2_0_{cond.lower()}.joblib"))

# ---------------------------------------------------------------- 5. what-if scenarios (forecast use cases)
def scenario(changes):
    X = df[PROD].copy()
    for c, d in changes.items():
        if c in X: X[c] = (X[c] + d).clip(lower=0)
    out = {}
    for cond, tgt in TARGETS.items():
        base = fitted[cond].predict(df[PROD].values); new = fitted[cond].predict(X.values)
        w = df["population"].values
        out[cond] = round(float(np.average(new - base, weights=w)), 3)
    return out
SCEN = {
    "Aging: +2 points of population 65+ (about the 2030 Census projection)": {"CHR_AGE65": 2.0},
    "Wellness program: smoking -2 points": {"PLACES_SMOKING": -2.0},
    "Wellness program: physical inactivity -3 points": {"PLACES_LPA": -3.0},
    "Wellness program: both (smoking -2, inactivity -3)": {"PLACES_SMOKING": -2.0, "PLACES_LPA": -3.0},
}
scen = {k: scenario(v) for k, v in SCEN.items()}

# ---------------------------------------------------------------- 6. charts (static, light mode; one axis each)
fig, ax = plt.subplots(figsize=(6.4, 3.0))
x = np.arange(1, len(evr) + 1)
ax.bar(x, evr * 100, color=C1, width=0.6, zorder=3, label="Variance explained by the component")
ax.plot(x, np.cumsum(evr) * 100, color=C2, lw=2, marker="o", ms=4, zorder=4, label="Cumulative")
ax.axhline(90, color=MUTED, lw=1, ls="--", zorder=2); ax.text(len(x) + 0.3, 90, "90%", va="center", color=INK2, fontsize=8)
ax.set_xticks(x); ax.set_xlabel("Principal component"); ax.set_ylabel("% of variance"); ax.set_ylim(0, 105)
ax.set_title(f"PCA of the {len(CANDIDATES)} candidate risk factors: {k90} components explain 90%", loc="left")
ax.legend(loc="center right", fontsize=8); save(fig, "fig_pca_scree.png")

order = list(summ(res_prod).index)
pv = res_prod.pivot(index="condition", columns="model", values="r2_loso").loc[list(TARGETS)]
fig, ax = plt.subplots(figsize=(6.6, 3.5))
w = 0.38; xi = np.arange(len(TARGETS))
alt = "Gradient boosting" if best_algo != "Gradient boosting" else "Ridge regression"
ax.bar(xi - w / 2, pv[best_algo], w * 0.95, color=C1, label=f"{best_algo} (selected)", zorder=3)
ax.bar(xi + w / 2, pv[alt], w * 0.95, color=C2, label=alt, zorder=3)
ax.set_xticks(xi); ax.set_xticklabels([c.replace("_", " ").title().replace("Chronic Resp", "Chronic resp.") for c in TARGETS], fontsize=8)
ax.set_ylabel("R² on a held-out state"); ax.set_ylim(min(0, pv.values.min() - 0.05), 1)
ax.set_title("Accuracy on a state the model never saw (leave-one-state-out)", loc="left"); ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
save(fig, "fig_model_r2_loso.png")

NAMES = {"PLACES_BPHIGH": "High blood pressure", "PLACES_SMOKING": "Smoking", "PLACES_BINGE": "Binge drinking", "PLACES_LPA": "Physical inactivity",
         "PLACES_SLEEP": "Short sleep", "PLACES_DEPRESSION": "Depression", "CHR_AGE65": "Age 65+", "CHR_RURAL": "Rural share", "CHR_INCOME": "Median income",
         "CHR_CHILD_POVERTY": "Child poverty", "CHR_UNINSURED": "Uninsured", "CHR_PM25": "Air pollution (PM2.5)", "CHR_FOOD_ENV": "Food environment",
         "CHR_FOOD_INSECURE": "Food insecurity", "CHR_EXERCISE_ACCESS": "Exercise access"}
fig, ax = plt.subplots(figsize=(6.0, 3.2))
s = imp_mean.sort_values()
ax.barh([NAMES[i] for i in s.index], s.values, color=C1, height=0.6, zorder=3)
ax.set_xlabel("Mean drop in R² when the feature is shuffled"); ax.grid(axis="y", visible=False)
ax.set_title("What drives the predictions (permutation importance)", loc="left"); save(fig, "fig_importance.png")

fig, ax = plt.subplots(figsize=(4.6, 4.0))
tg = TARGETS["DIABETES"]
ax.scatter(oof["DIABETES"], df[tg], s=14, color=C1, alpha=0.75, edgecolor=SURF, linewidth=0.5, zorder=3)
lo, hi = min(df[tg].min(), oof["DIABETES"].min()) - 1, max(df[tg].max(), oof["DIABETES"].max()) + 1
ax.plot([lo, hi], [lo, hi], color=MUTED, lw=1, ls="--", zorder=2); ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
ax.set_xlabel("Predicted diabetes prevalence (%, out-of-fold)"); ax.set_ylabel("Observed (%)")
for i in (df[tg] - oof["DIABETES"]).abs().sort_values(ascending=False).index[:3]:
    ax.annotate(f"{df.county_name[i]}, {df.state[i]}", (oof["DIABETES"][i], df[tg][i]), xytext=(4, 2), textcoords="offset points", fontsize=7, color=INK2)
ax.set_title("Diabetes: predicted vs observed, 376 counties", loc="left"); save(fig, "fig_diabetes_fit.png")

fq = df.groupby("income_q", observed=True)[["factor_v1", "factor_v2"]].mean()
fig, ax = plt.subplots(figsize=(6.0, 3.0))
xi = np.arange(len(fq)); w = 0.38
ax.bar(xi - w / 2, (fq["factor_v1"] - 1) * 100, w * 0.95, color=C1, label="v1.0 (Part II index)", zorder=3)
ax.bar(xi + w / 2, (fq["factor_v2"] - 1) * 100, w * 0.95, color=C2, label="v2.0 (Part III model)", zorder=3)
ax.axhline(0, color=INK2, lw=1, zorder=4); ax.set_ylim(-5, 5)
ax.set_xticks(xi); ax.set_xticklabels(fq.index, fontsize=8); ax.set_ylabel("Premium change vs neutral factor (%)")
ax.set_title("Proposed health-plan rate factor by county income quartile", loc="left"); ax.legend(fontsize=8, loc="upper right")
save(fig, "fig_factor_by_income.png")

# ---------------------------------------------------------------- registry (read by verify3.py and the report)
features = [dict(MeasureCode=TARGETS[c], FeatureRole="TARGET", SelectionReason=f"Predicted outcome for {c}.", Importance=None) for c in TARGETS]
prod_vif = vif(df[PROD])
features += [dict(MeasureCode=f, FeatureRole="FEATURE", SelectionReason=("Changeable risk factor (spec diagram)" if f in CHANGEABLE else "Social / environmental factor (spec diagram)")
                  + f"; kept, VIF {prod_vif[f]:.1f}" + ("; overlap handled by ridge shrinkage" if prod_vif[f] >= 10 else "") + ".", Importance=round(float(imp_mean[f]), 5)) for f in PROD]
features += [dict(MeasureCode=f, FeatureRole="DROPPED", SelectionReason=r[:120], Importance=None) for f, r in dropped.items()]
if use_noses:
    features += [dict(MeasureCode=f, FeatureRole="EXCLUDED", SelectionReason="Socioeconomic input removed by the fairness review (proxy for income; accuracy cost within tolerance).", Importance=None)
                 for f in SES if f in selected]
features += [dict(MeasureCode=f, FeatureRole="EXCLUDED", SelectionReason=r[:120], Importance=None) for f, r in EXCLUDED.items()]
sp = summ(res_prod).loc[best_algo]
reg = dict(ModelName="county_chronic_prevalence", Version="2.0", Algorithm=f"{best_algo} per condition (scikit-learn), {len(PROD)} inputs",
           TrainedAt=TRAINED_AT, AsOfDate=AS_OF, EffectiveDate=EFFECTIVE, Features=features,
           Fairness=fair.to_dict("records"),
           Metrics=dict(counties=len(df), conditions=len(TARGETS), cv="5-fold random and leave-one-state-out", r2_cv=round(sp.r2_cv, 3), mae_cv=round(sp.mae_cv, 3),
                        r2_loso=round(sp.r2_loso, 3), mae_loso=round(sp.mae_loso, 3), socioeconomic_inputs=not use_noses, protected_attributes_used=False,
                        rate_factor_bounds=[0.90, 1.10], reviewed_by="Model Risk Committee (pending)"))
json.dump(reg, open(os.path.join(OUT, "model_registry_v2_0.json"), "w"), indent=1, default=float)

report = dict(prod_vif={k: round(v, 2) for k, v in vif(df[PROD]).items()}, missing=missing, strong_pairs=strong_pairs, vif_initial=vif_log[0], vif_selected={k: round(v, 2) for k, v in final_vif.items()}, dropped=dropped,
              selected=selected, production_features=PROD, excluded=EXCLUDED, pca_evr=[round(x, 4) for x in evr], k90=int(k90), pc_top=pc_top,
              results_full=res_full.round(4).to_dict("records"), results_noses=res_noses.round(4).to_dict("records"),
              summary_full=summ(res_full).round(4).reset_index().to_dict("records"), summary_noses=summ(res_noses).round(4).reset_index().to_dict("records"),
              best_algo=best_algo, tuned=tuned, acc_cost_noses=round(float(acc_cost), 4), calib_gap_full=round(float(gap(fair_full)), 4),
              calib_gap_noses=round(float(gap(fair_noses)), 4), use_noses=bool(use_noses),
              fair_full=fair_full.to_dict("records"), fair_noses=fair_noses.to_dict("records"),
              factor_by_income=fq.round(4).reset_index().astype({"income_q": str}).to_dict("records"),
              factor_corr_v1_v2=round(float(np.corrcoef(df.factor_v1, df.factor_v2)[0, 1]), 3),
              factor_range_v2=[round(float(fac.min()), 4), round(float(fac.max()), 4)], importance=imp_mean.round(5).to_dict(),
              importance_by_condition=imp.pivot(index="feature", columns="condition", values="importance").round(4).to_dict(), scenarios=scen,
              target_stats={c: dict(mean=round(df[t].mean(), 2), sd=round(df[t].std(), 2), min=float(df[t].min()), max=float(df[t].max())) for c, t in TARGETS.items()})
json.dump(report, open(os.path.join(HERE, "ml_results.json"), "w"), indent=1, default=str)
print("dropped:", list(dropped), "| selected:", selected)
print("PCA components for 90%:", k90, "of", len(CANDIDATES))
print(summ(res_full).round(3)); print("no-SES:"); print(summ(res_noses).round(3))
print("best:", best_algo, "| tuned:", tuned, "| acc cost no-SES:", round(acc_cost, 3), "| calib gap full/noSES:", round(gap(fair_full), 3), round(gap(fair_noses), 3), "| use no-SES:", use_noses)
print("importance:", imp_mean.round(3).to_dict()); print("scenarios:", scen); print("v1-v2 corr:", report["factor_corr_v1_v2"], "range v2:", report["factor_range_v2"])
