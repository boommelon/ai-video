"""Re-evaluate the archived Layer 2 tree blend on the local Bilibili snapshots."""
import os
for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[var] = "1"
import json
import sqlite3
from collections import Counter
from pathlib import Path
import warnings
import numpy as np
import lightgbm as lgb
import sklearn
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import GroupKFold
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
RADAR = HERE.parents[3] / 'video-ops/radar'
OLD = HERE.parents[1] / 'group_knowledge_20261218/line1_weights_results.json'
old = json.loads(OLD.read_text())['layer2_pruned_craft']
names = list(old['feature_labels'])
warnings.filterwarnings('ignore', message='X does not have valid feature names')
records = json.loads((RADAR/'quant/dataset.json').read_text())
meta = json.loads((RADAR/'quant/metadata.json').read_text())
v4 = json.loads((RADAR/'deep_mine_v4/v4_features.json').read_text())
records = [r for r in records if r['platform']=='bilibili' and r['complete'] and r['id'] in v4]
assert len(records) == len({r['id'] for r in records}) and all(r['author'] for r in records)
with sqlite3.connect((RADAR/'radar.db').as_uri()+'?mode=ro', uri=True) as conn:
    panel = {i:(t,json.loads(m)) for i,t,m in conn.execute(
        "SELECT item_id, captured_at, metrics_json FROM panel WHERE platform='bilibili' ORDER BY captured_at")}
conn.close()

def features(r):
    x = r['X'] | v4[r['id']]
    x['N_clean_canvas'] = x['C_ed_negative_space_ratio'] * x['V_dead_still_ratio']
    x['N_aligned_calm'] = x['C_audio_align'] * x['V_dead_still_ratio']
    x['N_punch_x_pitch'] = x['B_vo_phrase_f0_std_st'] / max(x['B_vo_clause_median_chars'],1)
    return [x.get(k) for k in names]

def target_row(r, target):
    if target=='self':
        return r['Y']['self'], r['observed']
    ts, metric = panel.get(r['id'],(None,{}))
    num = metric.get(dict(coin='coins',fav='favorites',cmt='comments')[target])
    if num is None or metric.get('views',0)<100:
        return np.nan,np.nan
    return np.log1p(1000*max(num,0)/metric['views']),ts

def tree_blend(x, y, train, test, f):
    med = np.nanmedian(x[train],axis=0)
    xf = np.where(np.isfinite(x), x, np.nan_to_num(med))
    common = dict(random_state=42+f,n_jobs=1)
    a = lgb.LGBMRegressor(n_estimators=90,learning_rate=.045,max_depth=3,num_leaves=7,
        min_child_samples=max(10,int(len(train)*.04)),subsample=.8,colsample_bytree=.8,
        reg_alpha=1.,reg_lambda=2.,verbose=-1,**common)
    b = RandomForestRegressor(n_estimators=160,max_depth=4,min_samples_leaf=max(6,int(len(train)*.03)),
        max_features="sqrt",**common)
    return sum(m.fit(xf[train],y[train]).predict(xf[test]) for m in (a,b))*.5

def evaluate(x,y,groups,age,legacy=False,shuffle_seed=None,track=None):
    # Predict residuals over an age-only linear model, with every test author held out.
    cov = np.column_stack([np.ones(len(y)),np.log1p(np.maximum(.5,age))])
    if track is not None:
        # Assign unseen labels zero effect via ridge shrinkage on category offsets only.
        labels = np.unique(track)
        cov = np.column_stack([cov, np.asarray(track)[:,None] == labels])
    split = GroupKFold(5,shuffle=shuffle_seed is not None,random_state=shuffle_seed)
    reference,pred = np.empty(len(y)),np.empty(len(y))
    positive = 0
    for f,(tr,te) in enumerate(split.split(x,y,groups)):
        assert not set(groups[tr]) & set(groups[te])
        fit = np.arange(len(y)) if legacy else tr
        design,response = cov[fit],y[fit]
        if track is not None:
            penalty = np.eye(cov.shape[1])[2:]
            design = np.vstack([design,penalty])
            response = np.r_[response,np.zeros(len(penalty))]
        residual = y - cov @ np.linalg.lstsq(design,response,rcond=None)[0]
        pred[te] = tree_blend(x,residual,tr,te,f)
        reference[te] = residual[te]
        positive += int(np.sum((pred[te]-residual[te])**2)<np.sum(residual[te]**2))
    err = ((pred-reference)**2).sum()
    result = dict(rho=round(float(spearmanr(reference,pred).statistic),4),
        residual_r2=round(float(1-err/((reference-reference.mean())**2).sum()),4),
        mse_reduction_vs_age=round(float(1-err/(reference**2).sum()),4),folds_beating_age=positive)
    if track is not None:
        result['mse_reduction_vs_age_track'] = result.pop('mse_reduction_vs_age')
        result['folds_beating_age_track'] = result.pop('folds_beating_age')
    return result

X = np.array([features(r) for r in records],float)
# Six picture descriptors + two temporal editing descriptors from the original set.
visual = [k.startswith(('V_', 'C_ed_')) for k in names]
report = dict(versions=dict(sklearn=sklearn.__version__,lightgbm=lgb.__version__,numpy=np.__version__),
    n=len(records), visual_features=[k for k,v in zip(names,visual) if v],targets={})
for key in ('coin','self','fav','cmt'):
    y,ts = np.array([target_row(r,key) for r in records],float).T
    ok = np.isfinite(y)
    rows = [r for r,k in zip(records,ok) if k]
    groups = np.array([r['author'] for r in rows])
    tags = [meta.get('bilibili:'+r['id'],meta.get(r['id']))['track'] for r in rows]
    pub = np.array([r['time'] for r in rows])
    obs = np.array([r['observed'] for r in rows])
    old_age,age = (obs-pub)/3600,(ts[ok]-pub)/3600
    y,x = y[ok],X[ok]
    ref = old['targets']['craft_'+key+'_adj']
    out = dict(n=len(y),authors=len(set(groups)),authors_with_multiple=sum(n>1 for n in Counter(groups).values()),
        tracks=Counter(tags),mismatched_times=int((obs!=ts[ok]).sum()),
        median_abs_time_delta_h=round(float(np.median(abs(age-old_age))),3))
    out['legacy'] = evaluate(x,y,groups,old_age,legacy=True)
    assert len(y)==ref['n'] and out['legacy']['rho']==ref['models']['tree_blend']['spearman_rho']
    assert out['legacy']['residual_r2']==ref['models']['tree_blend']['r2']
    out['fold_only'] = evaluate(x,y,groups,old_age)
    out['matched'] = evaluate(x,y,groups,age) if key!='self' else out['fold_only']
    out['visual_only'] = evaluate(x[:,visual],y,groups,age)
    out['track_check'] = evaluate(x,y,groups,age,track=tags)
    if key in ('self','coin'):
        out['group_shuffle_checks'] = {str(s):evaluate(x,y,groups,age,shuffle_seed=s) for s in [1,2,3]}
    if key=='self':
        out['raw_median_max'] = [float(np.median(y)),float(y.max())]
        out['log1p_sensitivity'] = evaluate(x,np.log1p(y),groups,age)
    report['targets'][key] = out
    print(key,out['track_check'],flush=True)
(HERE/'results.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
