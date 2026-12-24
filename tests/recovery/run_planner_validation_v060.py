"""Planner redefinition validation (v0.6.0) runner. UNTRACKED.

Frozen design/bars: tests/recovery/RESULTS.md v0.6.0 section,
pushed alone (cfc0ffb) before code (ec048f4) and before any run.
Seed bases pilot 21710101 study 21710501; per (j,m) chains as frozen.
Regimes 0-5 v0.5.0 definitions, 6 hierarchical, 7 perturbation.
Stopping: inverse regimes sequential m until 125 rec or 625 reps;
hierarchical 800 reps extend until 250 rec or 1200; near_edge 500;
perturbation 300. Resumable JSONL per regime in notes-internal/runs/.
--smoke: discarded seeds, /tmp logs, not counted.
"""
from __future__ import annotations
import argparse, json, math, sys, time
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src")); sys.path.insert(0, str(HERE))
from run_planner_validation import _gating_read
from spreadgate import plan_stage2, plan_study
RUNS = HERE.parents[1] / "notes-internal" / "runs"
BOUNDS = (0.80, 1.25)
PILOT_BASE, STUDY_BASE = 21710101, 21710501
REGIMES = [
 dict(name="balanced", tau_real=1.0, sig_real=1.0, tau_sim=0.90, sig_sim=1.0, pilot_n=200, pilot_R=5, mixed=False, true_ratio=0.90, kind="inverse"),
 dict(name="high_seed_share", tau_real=1.0, sig_real=2.0, tau_sim=1.10, sig_sim=2.0, pilot_n=200, pilot_R=4, mixed=False, true_ratio=1.10, kind="inverse"),
 dict(name="mixed_r", tau_real=1.0, sig_real=1.0, tau_sim=0.90, sig_sim=1.0, pilot_n=200, pilot_R=None, mixed=True, true_ratio=0.90, kind="inverse"),
 dict(name="near_edge", tau_real=1.0, sig_real=1.0, tau_sim=1.22, sig_sim=1.0, pilot_n=200, pilot_R=5, mixed=False, true_ratio=1.22, kind="fixed500"),
 dict(name="opposite_side", tau_real=1.0, sig_real=1.0, tau_sim=0.85, sig_sim=1.0, pilot_n=120, pilot_R=None, mixed=True, true_ratio=0.85, kind="inverse"),
 dict(name="pilot_error", tau_real=1.0, sig_real=1.5, tau_sim=1.15, sig_sim=1.5, pilot_n=100, pilot_R=5, mixed=False, true_ratio=1.15, kind="inverse"),
 dict(name="hierarchical", tau_real=1.0, sig_real=1.0, tau_sim=None, sig_sim=1.0, pilot_n=200, pilot_R=5, mixed=False, true_ratio=None, kind="hier"),
 dict(name="perturbation", tau_real=1.0, sig_real=1.0, tau_sim=0.90, sig_sim=1.0, pilot_n=100, pilot_R=5, mixed=False, true_ratio=0.90, kind="fixed300"),
]
def _side(rng,n,R,tau,sig,source,offset=0):
    a=rng.normal(0,tau,n); vals=a[:,None]+rng.normal(0,sig,(n,R))
    return pd.DataFrame({"unit_id":np.repeat(np.arange(offset,offset+n),R),"source":source,"replicate":np.tile(np.arange(R),n),"value":vals.ravel()})
def _df(rng,pop,n,R,offset=0):
    return pd.concat([_side(rng,n,R,pop["tau_real"],pop["sig_real"],"real",offset),
                      _side(rng,n,R,pop["tau_sim"],pop["sig_sim"],"sim",offset)],ignore_index=True)
def _pilot(rng,pop):
    if pop["mixed"]:
        n=pop["pilot_n"]; frames=[]
        for source,tau,sig in (("real",pop["tau_real"],pop["sig_real"]),("sim",pop["tau_sim"],pop["sig_sim"])):
            frames.append(_side(rng,n//2,1,tau,sig,source)); frames.append(_side(rng,n//2,5,tau,sig,source,offset=n//2))
        return pd.concat(frames,ignore_index=True)
    return _df(rng,pop,pop["pilot_n"],pop["pilot_R"])
def _wrong(verdict,true_ratio):
    inside=BOUNDS[0]<=true_ratio<=BOUNDS[1]
    return bool((verdict=="refine" and inside) or (verdict=="accept" and not inside))
def run_rep(j,m,seed_offset=0):
    pop=dict(REGIMES[j])
    pc=np.random.SeedSequence(PILOT_BASE+seed_offset+100000*j+m).spawn(3)
    sc=np.random.SeedSequence(STUDY_BASE+seed_offset+100000*j+m).spawn(2)
    pilot_rng=np.random.default_rng(pc[0])
    plan_seed=int(pc[1].generate_state(1)[0]); replan_seed=int(pc[2].generate_state(1)[0])
    study_rng=np.random.default_rng(sc[0]); boot_seed=int(sc[1].generate_state(1)[0])
    theta=None; component=None
    if pop["kind"]=="hier":
        u=pilot_rng.uniform()
        if u<0.50: component="interior"; theta=float(pilot_rng.uniform(-0.15,0.15))
        elif u<0.80:
            component="near_edge"; sign=1.0 if pilot_rng.uniform()<0.5 else -1.0
            theta=float(sign*pilot_rng.uniform(0.17,math.log(1.25)))
        else:
            component="outside"; sign=1.0 if pilot_rng.uniform()<0.5 else -1.0
            theta=float(sign*pilot_rng.uniform(math.log(1.25),0.35))
        pop["tau_sim"]=math.exp(theta); pop["true_ratio"]=math.exp(theta)
    pilot=_pilot(pilot_rng,pop); t0=time.time()
    plan=plan_study(pilot,replicate_scope="seed_only",seed=plan_seed)
    plan_seconds=time.time()-t0; rec=plan["recommended_design"]; best=plan.get("best_design")
    record={"m":m,"regime":pop["name"],"true_ratio":pop["true_ratio"],"theta":theta,"component":component,
      "pilot_ratio":plan["pilot_ratio"],"pilot_log_ratio_se":plan["pilot_log_ratio_se"],
      "plan_status":plan["recommendation_status"],"plan_runtime_seconds":plan_seconds,
      "recommended":({"n_units":rec["n_units"],"R":rec["R"],"assurance":rec["assurance"],
        "assurance_mc_se":rec.get("assurance_mc_se"),"centre_decisive_probability":rec.get("centre_decisive_probability"),
        "wrong_verdict_probability":rec.get("wrong_verdict_probability"),"projected_width":rec["ci90_width_log"]} if rec else None),
      "best":({"n_units":best["n_units"],"R":best["R"],"assurance":best["assurance"]} if best else None),
      "assurance_curve":plan.get("assurance_curve"),"grid_ceiling":plan.get("grid_ceiling_analytic_analytic_averaged_assurance") or plan.get("grid_ceiling_analytic_averaged_assurance"),
      "decline":plan.get("decline"),"band_edge_warning":plan.get("band_edge_warning") is not None,
      "unconfirmed_pick":bool(plan.get("unconfirmed_pick")),"stage1_design":plan["stage1_design"],
      "onestage":None,"twostage":None}
    if rec is not None:
        df=_df(study_rng,pop,rec["n_units"],rec["R"]); verdict,width=_gating_read(df,boot_seed)
        record["onestage"]={"verdict":verdict,"width":width,"decisive":verdict in ("accept","refine"),"wrong":_wrong(verdict,pop["true_ratio"])}
    s1=plan["stage1_design"]
    if s1 is not None:
        stage1=_df(study_rng,pop,s1["n_units"],s1["R"])
        replan=plan_stage2(stage1,replicate_scope="seed_only",original_plan=plan,refit="full",seed=replan_seed)
        add=replan["stage2_additional_design"]; combined=stage1
        if add["additional_units_per_side"]>0:
            combined=pd.concat([stage1,_df(study_rng,pop,add["additional_units_per_side"],add["R"],offset=s1["n_units"])],ignore_index=True)
        verdict,width=_gating_read(combined,boot_seed)
        record["twostage"]={"replan_status":replan["recommendation_status"],"additional_units":add["additional_units_per_side"],
          "stage2_R":add["R"],"verdict":verdict,"width":width,"decisive":verdict in ("accept","refine"),"wrong":_wrong(verdict,pop["true_ratio"])}
    record["rep_runtime_seconds"]=time.time()-t0
    return record
def _done(log_path):
    rows={}
    if log_path.exists():
        for line in log_path.read_text().splitlines():
            if line.strip(): r=json.loads(line); rows[r["m"]]=r
    return rows
def _wave_end(pop,rows):
    """Stopping wave end per 2026-12-24 execution amendment.

    Counts only at wave boundaries; summary includes m below the
    returned end only. Returns None while no stopping wave is
    complete (every m in the interval present exactly once).
    """
    k=pop["kind"]
    if k=="inverse": ends,target=(250,500,625),125
    elif k=="hier": ends,target=(800,1000,1200),250
    elif k=="fixed500": ends,target=(500,),None
    elif k=="fixed300": ends,target=(300,),None
    else: return None
    for end in ends:
        if not all(m in rows for m in range(end)): return None
        if target is None or end==ends[-1]: return end
        rec=sum(1 for m in range(end) if rows[m]["recommended"])
        if rec>=target: return end
    return None
def _complete(pop,rows):
    return _wave_end(pop,rows) is not None
def run_shard(j,smoke=False,max_reps=None):
    pop=REGIMES[j]; runs=Path("/tmp/spreadgate_v060_smoke") if smoke else RUNS
    runs.mkdir(parents=True,exist_ok=True)
    log=runs/f"planner_v060_reg{j}_{pop['name']}.log"; rows=_done(log); done_this=0
    with open(log,"a") as fh:
        while not _complete(pop,rows):
            if max_reps is not None and done_this>=max_reps: break
            m=0
            while m in rows: m+=1
            rec=run_rep(j,m,seed_offset=900000000 if smoke else 0)
            fh.write(json.dumps(rec)+"\n"); fh.flush(); rows[m]=rec; done_this+=1
            print(f"{'SMOKE ' if smoke else ''}regime {j} {pop['name']} m={m} plan={rec['plan_status']} rec={rec['recommended'] is not None} t={rec['rep_runtime_seconds']:.0f}s",flush=True)
    print(f"shard {'complete' if _complete(pop,rows) else 'paused'}: regime {j} {pop['name']} reps={len(rows)} rec={sum(1 for r in rows.values() if r['recommended'])}")
def _stats(rows):
    n=len(rows); rec=[r for r in rows if r["recommended"]]
    out={"reps":n,"recommended":len(rec),"rec_rate":len(rec)/n if n else None}
    if rec:
        dec=[bool((r["twostage"] or {}).get("decisive")) for r in rec]
        wrong=[bool((r["twostage"] or {}).get("wrong")) for r in rec]
        out.update(realised_decisive=float(np.mean(dec)),wrong_rate=float(np.mean(wrong)),
          mean_predicted_assurance=float(np.mean([r["recommended"]["assurance"] for r in rec])))
        pairs=[((r["twostage"] or {}).get("width"),r["recommended"]["projected_width"]) for r in rec]
        pairs=[p for p in pairs if p[0] is not None]
        if pairs:
            mr=float(np.mean([a for a,_ in pairs])); mp=float(np.mean([b for _,b in pairs]))
            out.update(mean_realised_width=mr,mean_projected_width=mp,width_rel_diff=abs(mr-mp)/mp)
        out["joint_utility"]=float(np.mean([bool(r["recommended"] and (r["twostage"] or {}).get("decisive")
          and not (r["twostage"] or {}).get("wrong") and (r["twostage"] or {}).get("width") is not None
          and abs(r["twostage"]["width"]-r["recommended"]["projected_width"])/r["recommended"]["projected_width"]<=0.12) for r in rows])) if n else None
    out["warning_rate"]=float(np.mean([r.get("band_edge_warning",False) for r in rows])) if n else None
    out["unconfirmed_rate"]=float(np.mean([r.get("unconfirmed_pick",False) for r in rows])) if n else None
    return out
def summarize():
    cells={}; complete={}
    for j,pop in enumerate(REGIMES):
        by_m=_done(RUNS/f"planner_v060_reg{j}_{pop['name']}.log")
        end=_wave_end(pop,by_m)
        rows=[by_m[m] for m in sorted(by_m) if end is None or m<end]
        cells[pop["name"]]=_stats(rows); complete[pop["name"]]=end is not None
        cells[pop["name"]]["wave_end"]=end
    five=["balanced","high_seed_share","mixed_r","opposite_side","pilot_error"]
    interior=["balanced","high_seed_share","mixed_r"]
    pooled_rec=sum(cells[r]["recommended"] for r in five)
    # Equal-weight mean of per-regime rates (amendment 2026-12-24),
    # preserving the frozen equal-125 weighting under wave overshoot.
    pooled_dec=float(np.mean([cells[r].get("realised_decisive",0) for r in five])) if pooled_rec else None
    pooled_wrong=float(np.mean([cells[r].get("wrong_rate",0) for r in five])) if pooled_rec else None
    h=cells["hierarchical"]; ne=cells["near_edge"]
    bars={
     "hier_decisive_ge_070": h.get("realised_decisive",0)>=0.70 and h["recommended"]>=250,
     "hier_calibration_le_007": h["recommended"]>=250 and abs(h.get("realised_decisive",9)-h.get("mean_predicted_assurance",0))<=0.07,
     "hier_wrong_le_008": h.get("wrong_rate",9)<=0.08,
     "utility_interior_ge_020": all(cells[r]["rec_rate"]>=0.20 for r in interior),
     "pooled_decisive_ge_070": pooled_dec is not None and pooled_dec>=0.70,
     "per_regime_floor_ge_060": all(cells[r]["recommended"]>=50 and cells[r].get("realised_decisive",0)>=0.60 for r in five),
     "pooled_wrong_le_008": pooled_wrong is not None and pooled_wrong<=0.08,
     "no_regime_wrong_gt_012": all(cells[r].get("wrong_rate",9)<=0.12 for r in five),
     "width_le_012": all(cells[r].get("width_rel_diff",9)<=0.12 for r in five),
     "near_edge_decisive_ge_070": ne["recommended"]>=50 and ne.get("realised_decisive",0)>=0.70,
     "near_edge_wrong_le_008": ne.get("wrong_rate",9)<=0.08,
    }
    summary={"cells":cells,"complete":complete,"pooled_five":{"recommended":pooled_rec,"decisive":pooled_dec,"wrong":pooled_wrong},
      "bars":bars,"all_complete":all(complete.values()),"experimental_stays":not all(bars.values())}
    (HERE/"planner_validation_results_v060.json").write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2))
def run_block(j,m_start,m_end,out_path):
    """Run m in [m_start, m_end) for regime j, JSONL to out_path.

    Execution-amendment block mode (2026-12-24): deterministic per
    (regime, m); used by parallel wave jobs. Resumable within the
    block file: m values already present are skipped.
    """
    pop=REGIMES[j]; out=Path(out_path); out.parent.mkdir(parents=True,exist_ok=True)
    rows=_done(out)
    with open(out,"a") as fh:
        for m in range(m_start,m_end):
            if m in rows: continue
            rec=run_rep(j,m)
            fh.write(json.dumps(rec)+"\n"); fh.flush(); rows[m]=rec
            print(f"regime {j} {pop['name']} m={m} rec={rec['recommended'] is not None} t={rec['rep_runtime_seconds']:.0f}s",flush=True)
    print(f"block done: regime {j} {pop['name']} m=[{m_start},{m_end}) reps={len(rows)}")
def main():
    ap=argparse.ArgumentParser(); ap.add_argument("--regime",type=int,default=None)
    ap.add_argument("--summarize",action="store_true"); ap.add_argument("--smoke",action="store_true")
    ap.add_argument("--max-reps",type=int,default=None)
    ap.add_argument("--m-start",type=int,default=None); ap.add_argument("--m-end",type=int,default=None)
    ap.add_argument("--out",default=None); a=ap.parse_args()
    if a.summarize: summarize()
    elif a.regime is not None and a.m_start is not None and a.m_end is not None and a.out:
        run_block(a.regime,a.m_start,a.m_end,a.out)
    elif a.regime is not None: run_shard(a.regime,smoke=a.smoke,max_reps=a.max_reps)
if __name__=="__main__": main()
