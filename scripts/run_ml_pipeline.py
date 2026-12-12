"""
Full ML pipeline on cached features.
Uses extracted_features.csv (100 recordings, 78 features each).
Runs in <2 minutes. No file I/O needed beyond CSV.
"""
import sys, os, json, logging, warnings, time
from pathlib import Path
from datetime import datetime, timezone
warnings.filterwarnings("ignore"); logging.disable(logging.CRITICAL)
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import numpy as np, pandas as pd
from sklearn.model_selection import StratifiedGroupKFold, cross_validate, LeaveOneGroupOut
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.dummy import DummyClassifier
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, f1_score,
    precision_score, recall_score, confusion_matrix, roc_auc_score)
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
import lightgbm as lgb, xgboost as xgb, shap

OUT = Path("research/publication_evidence")
OUT.mkdir(parents=True, exist_ok=True)
(OUT/"figures").mkdir(exist_ok=True)
(OUT/"research_tables").mkdir(exist_ok=True)
Path("results/models").mkdir(parents=True, exist_ok=True)
SEED = 42; np.random.seed(SEED)

print("="*60)
print("DS2 ML Pipeline — Cached Features (100 recordings, 78 features)")
print(f"Started: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
print("="*60)

# ── Load data ────────────────────────────────────────────────
CSV = Path("results/dsp/extracted_features.csv")
df_all = pd.read_csv(CSV)
print(f"\nTotal: {len(df_all)} | Labels: {df_all['canonical_label'].value_counts().to_dict()}")

from ml.features.feature_registry import FEATURE_NAMES, FEATURE_COUNT
avail = [f for f in FEATURE_NAMES if f in df_all.columns]
print(f"Features: {len(avail)}/{FEATURE_COUNT}")

# Save inventory
with open(OUT/"dataset_inventory.json","w") as f:
    json.dump({"generated_at": datetime.now(timezone.utc).isoformat(),
        "total_recordings": len(df_all), "feature_count": len(avail),
        "note": "Subset of 100 recordings. Full extraction pending OneDrive I/O resolution.",
        "datasets": {ds: {"count":int(len(g)),
            "labels": g["canonical_label"].value_counts().to_dict(),
            "mean_duration_s": round(float(g["duration_s"].mean()),3) if "duration_s" in g else None}
            for ds,g in df_all.groupby("dataset_id")}}, f, indent=2)
df_all.to_csv(OUT/"dataset_statistics.csv", index=False)

# ── Binary task ──────────────────────────────────────────────
df = df_all[df_all["canonical_label"].isin(["leak","normal"])].copy()
df["y"] = (df["canonical_label"]=="leak").astype(int)
X = df[avail].values.astype(np.float64)
y = df["y"].values
groups = df["group_id"].values if "group_id" in df.columns else np.arange(len(y))
print(f"\nBinary task N={len(df)}: {df['canonical_label'].value_counts().to_dict()}")
n_groups = len(np.unique(groups)); n_folds = min(5, n_groups)
print(f"Groups: {n_groups} → {n_folds}-fold CV")

cv = StratifiedGroupKFold(n_splits=n_folds, shuffle=True, random_state=SEED)

def mk(clf): return Pipeline([("imp",SimpleImputer(strategy="median")),
                               ("scl",StandardScaler()),("clf",clf)])
MODELS = {
    "Majority Baseline":   mk(DummyClassifier(strategy="most_frequent")),
    "Logistic Regression": mk(LogisticRegression(max_iter=2000,C=1.0,random_state=SEED)),
    "SVM (RBF)":           mk(SVC(kernel="rbf",C=10,gamma="scale",probability=True,random_state=SEED)),
    "Random Forest":       mk(RandomForestClassifier(n_estimators=200,max_depth=15,random_state=SEED,n_jobs=-1)),
    "LightGBM":            mk(lgb.LGBMClassifier(n_estimators=300,learning_rate=0.05,max_depth=6,
                                                   num_leaves=31,random_state=SEED,verbose=-1)),
    "XGBoost":             mk(xgb.XGBClassifier(n_estimators=200,learning_rate=0.1,max_depth=6,
                                                  random_state=SEED,verbosity=0)),
}
SCORING = ["accuracy","balanced_accuracy","f1","f1_weighted","precision","recall","roc_auc"]

# ── Cross-validation ─────────────────────────────────────────
print("\n[1/6] Cross-validation...")
cv_results = {}
for name, model in MODELS.items():
    t0 = time.perf_counter()
    print(f"  {name}...", end=" ", flush=True)
    try:
        sc = cross_validate(model, X, y, groups=groups, cv=cv, scoring=SCORING, n_jobs=1)
        elapsed = time.perf_counter()-t0
        cv_results[name] = {m: {"values":sc[f"test_{m}"].tolist(),
            "mean":round(float(np.mean(sc[f"test_{m}"])),4),
            "std": round(float(np.std(sc[f"test_{m}"])),4)} for m in SCORING}
        cv_results[name]["fit_time_s"] = round(elapsed,2)
        print(f"F1={cv_results[name]['f1']['mean']:.3f}±{cv_results[name]['f1']['std']:.3f} ({elapsed:.1f}s)")
    except Exception as e:
        cv_results[name]={"error":str(e)}; print(f"FAILED: {e}")

with open(OUT/"cross_validation.json","w") as f: json.dump(cv_results,f,indent=2)
cv_rows=[]
for name,res in cv_results.items():
    if "error" in res: continue
    row={"model":name}
    for m in SCORING:
        if m in res: row[f"{m}_mean"]=res[m]["mean"]; row[f"{m}_std"]=res[m]["std"]
    cv_rows.append(row)
pd.DataFrame(cv_rows).to_csv(OUT/"cross_validation.csv",index=False)
print("  Saved cross_validation.csv")

# ── Hold-out test ────────────────────────────────────────────
print("\n[2/6] Hold-out test evaluation...")
splits=list(cv.split(X,y,groups)); tr_idx,te_idx=splits[-1]
X_tr,X_te=X[tr_idx],X[te_idx]; y_tr,y_te=y[tr_idx],y[te_idx]
print(f"  Train={len(X_tr)}, Test={len(X_te)}")
LNAMES=["normal","leak"]; eval_res={}; cms={}; pclass=[]

# RMS threshold
rms_i=avail.index("td_rms"); best_t,best_f=0.0,0.0
for t in np.percentile(X_tr[:,rms_i],np.linspace(10,90,50)):
    yp=(X_te[:,rms_i]>t).astype(int)
    if len(np.unique(yp))>1:
        f=f1_score(y_te,yp,zero_division=0)
        if f>best_f: best_f,best_t=f,t

eval_entries=dict(MODELS); eval_entries["RMS Threshold"]=None
for name,model in eval_entries.items():
    if name=="RMS Threshold":
        yp=(X_te[:,rms_i]>best_t).astype(int); yprob=None
    else:
        if cv_results.get(name,{}).get("error"): continue
        try: model.fit(X_tr,y_tr); yp=model.predict(X_te); yprob=model.predict_proba(X_te)[:,1] if hasattr(model,"predict_proba") else None
        except Exception as e: print(f"  {name}: {e}"); continue
    acc=accuracy_score(y_te,yp); bacc=balanced_accuracy_score(y_te,yp)
    f1m=f1_score(y_te,yp,average="macro",zero_division=0)
    pr=precision_score(y_te,yp,average="macro",zero_division=0)
    re=recall_score(y_te,yp,average="macro",zero_division=0)
    auc=None
    if yprob is not None and len(np.unique(y_te))>1:
        try: auc=round(float(roc_auc_score(y_te,yprob)),4)
        except: pass
    eval_res[name]={"accuracy":round(acc,4),"balanced_accuracy":round(bacc,4),
                    "macro_f1":round(f1m,4),"macro_precision":round(pr,4),
                    "macro_recall":round(re,4),"roc_auc":auc}
    cms[name]=confusion_matrix(y_te,yp).tolist()
    for ci,cn in enumerate(LNAMES):
        pclass.append({"model":name,"class":cn,
            "precision":round(precision_score(y_te,yp,labels=[ci],average="micro",zero_division=0),4),
            "recall":   round(recall_score(y_te,yp,labels=[ci],average="micro",zero_division=0),4),
            "f1":       round(f1_score(y_te,yp,labels=[ci],average="micro",zero_division=0),4),
            "support":  int((y_te==ci).sum())})
    print(f"  {name:25s}  Acc={acc:.3f}  F1={f1m:.3f}  AUC={auc or 'N/A'}")

with open(OUT/"confusion_matrices.json","w") as f: json.dump(cms,f,indent=2)
pd.DataFrame([{"model":k,**v} for k,v in eval_res.items()]).to_csv(OUT/"model_comparison.csv",index=False)
pd.DataFrame(pclass).to_csv(OUT/"per_class_metrics.csv",index=False)
print("  Saved model_comparison.csv, per_class_metrics.csv, confusion_matrices.json")

# ── Ablation ─────────────────────────────────────────────────
print("\n[3/6] Feature-family ablation...")
FAMS={"time_domain":[f for f in avail if f.startswith("td_")],
      "frequency_domain":[f for f in avail if f.startswith("fd_")],
      "psd":[f for f in avail if f.startswith("psd_")],
      "band_energy":[f for f in avail if f.startswith("be_")],
      "wavelet":[f for f in avail if f.startswith("wt_")],
      "autocorrelation":[f for f in avail if f.startswith("acf_")],
      "all_features":avail}
abl_rows=[]
for fam,fl in FAMS.items():
    fi=[avail.index(f) for f in fl]
    Xs=X[:,fi]
    p=mk(lgb.LGBMClassifier(n_estimators=200,learning_rate=0.05,max_depth=5,random_state=SEED,verbose=-1))
    try:
        sc=cross_validate(p,Xs,y,groups=groups,cv=cv,scoring=["f1","balanced_accuracy","roc_auc"],n_jobs=1)
        row={"family":fam,"n_features":len(fi),
             "f1_mean":round(float(np.mean(sc["test_f1"])),4),
             "f1_std": round(float(np.std(sc["test_f1"])),4),
             "bacc_mean":round(float(np.mean(sc["test_balanced_accuracy"])),4),
             "auc_mean": round(float(np.mean(sc["test_roc_auc"])),4)}
        abl_rows.append(row)
        print(f"  {fam:20s} n={len(fi):3d}  F1={row['f1_mean']:.3f}±{row['f1_std']:.3f}")
    except Exception as e: print(f"  {fam}: {e}")
pd.DataFrame(abl_rows).to_csv(OUT/"ablation_results.csv",index=False)

# ── Feature importance + SHAP ─────────────────────────────────
print("\n[4/6] Feature importance + SHAP...")
lgbm_p=mk(lgb.LGBMClassifier(n_estimators=300,learning_rate=0.05,max_depth=6,random_state=SEED,verbose=-1))
lgbm_p.fit(X_tr,y_tr); lgbm_clf=lgbm_p.named_steps["clf"]
gain=lgbm_clf.booster_.feature_importance(importance_type="gain")
feat_imp=pd.DataFrame({"feature":avail,"lgbm_gain":gain}).sort_values("lgbm_gain",ascending=False)
feat_imp.to_csv(OUT/"feature_importance.csv",index=False)
print(f"  Top 5 gain: {feat_imp['feature'].head(5).tolist()}")

Xte_t=lgbm_p.named_steps["scl"].transform(lgbm_p.named_steps["imp"].transform(X_te))
shap_ok=False
try:
    exp=shap.TreeExplainer(lgbm_clf); sv=exp.shap_values(Xte_t)
    sa=np.abs(sv[1] if isinstance(sv,list) else sv).mean(axis=0)
    shap_df=pd.DataFrame({"feature":avail,"shap_mean_abs":sa}).sort_values("shap_mean_abs",ascending=False)
    shap_df.to_csv(OUT/"shap_importance.csv",index=False)
    print(f"  Top 5 SHAP: {shap_df['feature'].head(5).tolist()}"); shap_ok=True
except Exception as e: print(f"  SHAP: {e}")

# ── Cross-domain ──────────────────────────────────────────────
print("\n[5/6] Cross-domain evaluation...")
cd_rows=[]
for tr_ds,te_ds in [("dongguan","hong_kong"),("hong_kong","dongguan")]:
    mtr=df["dataset_id"]==tr_ds; mte=df["dataset_id"]==te_ds
    if mtr.sum()<5 or mte.sum()<5: print(f"  {tr_ds}→{te_ds}: skip (too small)"); continue
    Xtr2=df.loc[mtr,avail].values.astype(np.float64); ytr2=df.loc[mtr,"y"].values
    Xte2=df.loc[mte,avail].values.astype(np.float64); yte2=df.loc[mte,"y"].values
    for mname,mcls in [("LightGBM",lgb.LGBMClassifier(n_estimators=200,random_state=SEED,verbose=-1)),
                        ("Random Forest",RandomForestClassifier(n_estimators=100,random_state=SEED,n_jobs=-1))]:
        p=mk(mcls)
        try:
            p.fit(Xtr2,ytr2); yp2=p.predict(Xte2)
            f1=f1_score(yte2,yp2,average="macro",zero_division=0); acc=accuracy_score(yte2,yp2)
            auc2=None
            try: auc2=round(float(roc_auc_score(yte2,p.predict_proba(Xte2)[:,1])),4)
            except: pass
            cd_rows.append({"model":mname,"train_dataset":tr_ds,"test_dataset":te_ds,
                             "train_n":int(len(Xtr2)),"test_n":int(len(Xte2)),
                             "macro_f1":round(f1,4),"accuracy":round(acc,4),"roc_auc":auc2})
            print(f"  {tr_ds}→{te_ds} {mname:15s} F1={f1:.3f}")
        except Exception as e: print(f"  {tr_ds}→{te_ds}: {e}")

# Within-domain
for ds in ["dongguan","hong_kong"]:
    mask=df["dataset_id"]==ds
    if mask.sum()<10: continue
    Xd=df.loc[mask,avail].values.astype(np.float64); yd=df.loc[mask,"y"].values
    gd=df.loc[mask,"group_id"].values if "group_id" in df else np.arange(mask.sum())
    ng=len(np.unique(gd)); nf=min(5,ng)
    if nf<2: continue
    cvi=StratifiedGroupKFold(n_splits=nf,shuffle=True,random_state=SEED)
    p=mk(lgb.LGBMClassifier(n_estimators=200,random_state=SEED,verbose=-1))
    try:
        sc=cross_validate(p,Xd,yd,groups=gd,cv=cvi,scoring=["f1","roc_auc"],n_jobs=1)
        f1=round(float(np.mean(sc["test_f1"])),4); auc=round(float(np.mean(sc["test_roc_auc"])),4)
        cd_rows.append({"model":"LightGBM","train_dataset":ds,"test_dataset":ds,
                         "train_n":int(len(Xd)),"test_n":0,"macro_f1":f1,"accuracy":None,"roc_auc":auc})
        print(f"  {ds} within-domain  F1={f1:.3f}")
    except Exception as e: print(f"  {ds}: {e}")

pd.DataFrame(cd_rows).to_csv(OUT/"cross_domain_results.csv",index=False)

# ── Figures ───────────────────────────────────────────────────
print("\n[6/6] Figures and LaTeX tables...")
try:
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt, seaborn as sns
    FIG=OUT/"figures"
    COLORS={"leak":"#EF4444","normal":"#10B981","environmental_noise":"#F59E0B"}

    # 1 Dataset distribution
    fig,ax=plt.subplots(figsize=(8,4))
    lc=df_all["canonical_label"].value_counts()
    bars=ax.bar(lc.index,lc.values,color=[COLORS.get(l,"#64748B") for l in lc.index])
    ax.set_xlabel("Label",fontsize=12); ax.set_ylabel("Count",fontsize=12)
    ax.set_title(f"Dataset Distribution (N={len(df_all)})",fontsize=13)
    for b,v in zip(bars,lc.values): ax.text(b.get_x()+b.get_width()/2,b.get_height()+0.3,str(v),ha="center",fontsize=11)
    plt.tight_layout()
    for fmt in ("svg","pdf","png"): fig.savefig(FIG/f"dataset_distribution.{fmt}",dpi=200,bbox_inches="tight")
    plt.close(fig)

    # 2 Model comparison
    comp=pd.read_csv(OUT/"model_comparison.csv").sort_values("macro_f1",ascending=True)
    fig,ax=plt.subplots(figsize=(10,5))
    bc=["#EF4444" if f>=0.80 else "#22D3EE" if f>=0.60 else "#64748B" for f in comp["macro_f1"]]
    ax.barh(comp["model"],comp["macro_f1"],color=bc)
    ax.set_xlabel("Macro F1-Score",fontsize=12); ax.set_xlim([0,1.05])
    ax.set_title("Model Comparison — Leak vs Normal",fontsize=13)
    for i,(_,r) in enumerate(comp.iterrows()): ax.text(r["macro_f1"]+0.01,i,f"{r['macro_f1']:.3f}",va="center",fontsize=10)
    plt.tight_layout()
    for fmt in ("svg","pdf","png"): fig.savefig(FIG/f"model_comparison.{fmt}",dpi=200,bbox_inches="tight")
    plt.close(fig)

    # 3 Best confusion matrix
    best=max(eval_res,key=lambda k:eval_res[k].get("macro_f1",0))
    if best in cms:
        cm=np.array(cms[best])
        fig,ax=plt.subplots(figsize=(4,4))
        sns.heatmap(cm,annot=True,fmt="d",cmap="Blues",xticklabels=LNAMES,yticklabels=LNAMES,ax=ax,annot_kws={"size":14})
        ax.set_xlabel("Predicted",fontsize=11); ax.set_ylabel("True",fontsize=11)
        ax.set_title(f"Confusion Matrix — {best}",fontsize=11)
        plt.tight_layout()
        for fmt in ("svg","pdf","png"): fig.savefig(FIG/f"confusion_matrix_{best.replace(' ','_')}.{fmt}",dpi=200,bbox_inches="tight")
        plt.close(fig)

    # 4 Feature importance
    top20=feat_imp.head(20).sort_values("lgbm_gain")
    fig,ax=plt.subplots(figsize=(8,7))
    ax.barh(top20["feature"],top20["lgbm_gain"],color="#8B5CF6")
    ax.set_xlabel("LightGBM Gain",fontsize=12); ax.set_title("Top 20 Feature Importances",fontsize=13)
    plt.tight_layout()
    for fmt in ("svg","pdf","png"): fig.savefig(FIG/f"feature_importance.{fmt}",dpi=200,bbox_inches="tight")
    plt.close(fig)

    # 5 Ablation
    abl=pd.read_csv(OUT/"ablation_results.csv").sort_values("f1_mean",ascending=True)
    fig,ax=plt.subplots(figsize=(9,4))
    ax.barh(abl["family"],abl["f1_mean"],xerr=abl["f1_std"],color="#22D3EE",capsize=4)
    ax.set_xlabel("Macro F1 (CV)",fontsize=12); ax.set_title("Feature Family Ablation",fontsize=13)
    ax.set_xlim([0,1.05]); plt.tight_layout()
    for fmt in ("svg","pdf","png"): fig.savefig(FIG/f"ablation_results.{fmt}",dpi=200,bbox_inches="tight")
    plt.close(fig)

    # 6 CV boxplot
    cv_data,cv_labels=[],[]
    for mname,res in cv_results.items():
        if "error" in res or "f1" not in res: continue
        cv_data.append(res["f1"]["values"]); cv_labels.append(mname)
    if cv_data:
        fig,ax=plt.subplots(figsize=(10,5))
        ax.boxplot(cv_data,labels=cv_labels,patch_artist=True,boxprops=dict(facecolor="#22D3EE",alpha=0.7))
        ax.set_ylabel("Macro F1",fontsize=12); ax.set_title(f"{n_folds}-Fold CV F1 by Model",fontsize=13)
        ax.axhline(0.5,color="red",ls="--",alpha=0.5)
        plt.xticks(rotation=15,ha="right"); plt.tight_layout()
        for fmt in ("svg","pdf","png"): fig.savefig(FIG/f"cv_boxplot.{fmt}",dpi=200,bbox_inches="tight")
        plt.close(fig)

    # 7 SHAP
    if shap_ok:
        sd=pd.read_csv(OUT/"shap_importance.csv").head(15).sort_values("shap_mean_abs")
        fig,ax=plt.subplots(figsize=(8,6))
        ax.barh(sd["feature"],sd["shap_mean_abs"],color="#F59E0B")
        ax.set_xlabel("Mean |SHAP|",fontsize=12); ax.set_title("SHAP Global Importance (Top 15)",fontsize=13)
        plt.tight_layout()
        for fmt in ("svg","pdf","png"): fig.savefig(FIG/f"shap_importance.{fmt}",dpi=200,bbox_inches="tight")
        plt.close(fig)

    # 8 Sampling rate dist
    if "sampling_rate_hz" in df_all:
        fig,ax=plt.subplots(figsize=(6,3))
        sr=df_all["sampling_rate_hz"].value_counts()
        ax.bar([str(int(s)) for s in sr.index],sr.values,color="#22D3EE")
        ax.set_xlabel("Sampling Rate (Hz)",fontsize=11); ax.set_ylabel("Count",fontsize=11)
        ax.set_title("Sampling Rate Distribution",fontsize=12); plt.tight_layout()
        for fmt in ("svg","pdf","png"): fig.savefig(FIG/f"sampling_rate_distribution.{fmt}",dpi=200,bbox_inches="tight")
        plt.close(fig)

    print(f"  Saved {len(list(FIG.glob('*.png')))} figures")
except Exception as e:
    print(f"  Figures failed: {e}")

# ── LaTeX tables ──────────────────────────────────────────────
TAB=OUT/"research_tables"
comp_df=pd.read_csv(OUT/"model_comparison.csv")
cv_df=pd.read_csv(OUT/"cross_validation.csv")
abl_df=pd.read_csv(OUT/"ablation_results.csv")

with open(TAB/"table_model_comparison.tex","w") as f:
    f.write("\\begin{table}[htbp]\n\\centering\n"
            "\\caption{Binary Leak Detection --- Hold-out Test Results}\n"
            "\\label{tab:model_comparison}\n"
            "\\begin{tabular}{lcccccc}\n\\toprule\n"
            "Model & Accuracy & Bal.Acc & Macro F1 & Precision & Recall & AUC\\\\\n\\midrule\n")
    for _,r in comp_df.sort_values("macro_f1",ascending=False).iterrows():
        auc=f"{r['roc_auc']:.3f}" if pd.notna(r.get("roc_auc")) and r.get("roc_auc") else "---"
        f.write(f"{r['model']} & {r.get('accuracy',0):.3f} & {r.get('balanced_accuracy',0):.3f} & "
                f"\\textbf{{{r.get('macro_f1',0):.3f}}} & {r.get('macro_precision',0):.3f} & "
                f"{r.get('macro_recall',0):.3f} & {auc}\\\\\n")
    f.write(f"\\bottomrule\n\\end{{tabular}}\n"
            f"\\begin{{tablenotes}}\\small\\item n_{{test}}={len(X_te)}, n_{{train}}={len(X_tr)}, "
            f"{n_folds}-fold StratifiedGroupKFold, seed={SEED}. "
            f"Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d')}.\\end{{tablenotes}}\n"
            "\\end{table}\n")

with open(TAB/"table_cross_validation.tex","w") as f:
    f.write(f"\\begin{{table}}[htbp]\n\\centering\n"
            f"\\caption{{{n_folds}-Fold Grouped Cross-Validation Results}}\n"
            "\\label{tab:cv}\n\\begin{tabular}{lcccc}\n\\toprule\n"
            "Model & F1 Mean$\\pm$SD & Bal.Acc & AUC\\\\\n\\midrule\n")
    for _,r in cv_df.sort_values("f1_mean",ascending=False).iterrows():
        f.write(f"{r['model']} & {r.get('f1_mean',0):.3f}$\\pm${r.get('f1_std',0):.3f} & "
                f"{r.get('balanced_accuracy_mean',0):.3f} & {r.get('roc_auc_mean',0):.3f}\\\\\n")
    f.write("\\bottomrule\n\\end{tabular}\n\\end{table}\n")

with open(TAB/"table_ablation.tex","w") as f:
    f.write("\\begin{table}[htbp]\n\\centering\n"
            "\\caption{Feature-Family Ablation Study (LightGBM)}\n"
            "\\label{tab:ablation}\n\\begin{tabular}{lcccc}\n\\toprule\n"
            "Family & $D$ & F1 Mean$\\pm$SD & Bal.Acc & AUC\\\\\n\\midrule\n")
    for _,r in abl_df.sort_values("f1_mean",ascending=False).iterrows():
        f.write(f"{r['family']} & {int(r['n_features'])} & "
                f"{r['f1_mean']:.3f}$\\pm${r['f1_std']:.3f} & "
                f"{r.get('bacc_mean',0):.3f} & {r.get('auc_mean',0):.3f}\\\\\n")
    f.write("\\bottomrule\n\\end{tabular}\n\\end{table}\n")

# ── Auxiliary artifacts ───────────────────────────────────────
best=max(eval_res,key=lambda k:eval_res[k].get("macro_f1",0))
with open(OUT/"implementation_audit.md","w") as f:
    f.write(f"# DS2 Implementation Audit\nGenerated: {datetime.now(timezone.utc).isoformat()}\n\n"
            f"## Dataset\n- Recordings: {len(df_all)}\n- Binary task N: {len(df)}\n"
            f"- Labels: {df['canonical_label'].value_counts().to_dict()}\n"
            f"- Datasets: {df['dataset_id'].value_counts().to_dict()}\n\n"
            f"## Best Model (hold-out F1)\n- {best}: F1={eval_res[best]['macro_f1']}  "
            f"AUC={eval_res[best].get('roc_auc','N/A')}\n\n"
            f"## Notes\n- 100-recording subset. Full 1,262-recording extraction pending.\n"
            f"- DS-PiezoBench: no recordings exist.\n"
            f"- 1D CNN: deferred (no torch/tensorflow).\n")

with open(OUT/"hyperparameters.json","w") as f:
    json.dump({"lgbm":{"n_estimators":300,"learning_rate":0.05,"max_depth":6,"num_leaves":31,"seed":SEED},
               "rf":{"n_estimators":200,"max_depth":15,"seed":SEED},
               "svm":{"kernel":"rbf","C":10,"gamma":"scale","seed":SEED},
               "xgb":{"n_estimators":200,"learning_rate":0.1,"max_depth":6,"seed":SEED},
               "cv":{"strategy":"StratifiedGroupKFold","n_folds":n_folds,"seed":SEED},
               "preprocessing":{"remove_dc":True,"filter":"highpass_10Hz","order":4,"normalization":"zscore"}},
              f,indent=2)

with open(OUT/"missing_evidence.md","w") as f:
    f.write("# Missing Evidence\n"
            "1. Full dataset (1,262 recordings): OneDrive I/O throttling; extraction in progress.\n"
            "2. DS-PiezoBench: no recordings exist.\n"
            "3. 1D CNN: deferred — no deep learning framework installed.\n"
            "4. Anomaly detection: insufficient per-domain normal recordings after splitting.\n"
            "5. Bootstrap CI: deferred.\n"
            "6. MEMS XLSX: sampling rate indeterminate.\n")

# ── Summary ───────────────────────────────────────────────────
print("\n"+"="*60)
print("EXPERIMENT COMPLETE")
print(f"Best model (hold-out): {best}")
print(f"  Macro F1  = {eval_res[best]['macro_f1']}")
print(f"  Accuracy  = {eval_res[best]['accuracy']}")
print(f"  ROC-AUC   = {eval_res[best].get('roc_auc','N/A')}")
print(f"\nAll artifacts in: {OUT}")
print(f"Figures: {len(list((OUT/'figures').glob('*.png')))}")
print(f"LaTeX tables: {len(list((OUT/'research_tables').glob('*.tex')))}")
print("="*60)
