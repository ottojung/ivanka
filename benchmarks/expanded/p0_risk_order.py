"""Prioritize missing P0 measurements, never change gate or assembler inputs.

Use historical qualified-version scores solely as predictions and exact
current observations solely as observations. Finite-r moments are scheduling
heuristics, not a substitute for the strict all-r certification.
"""
import argparse
import json
import math
from pathlib import Path

from benchmarks.weighted_alignment import ROSTER, WEIGHTED
from .p1_full464_controller import sha256

SCHEMA = "ivanka.p0.risk-order.v1"
POWERS = (0, 1, 2, 4, 8, 16, 32, 64)
ALIASES = {f"R{i:03d}" for i in range(1,199)}


def values(rows):
    out = {}
    for row in rows:
        ident = row["id"]
        if ident in out or ident not in ALIASES:
            raise ValueError("invalid physical alias roster")
        scores = row[WEIGHTED]
        if (set(scores)-set(ROSTER) or any(type(x) not in (int,float)
                or not math.isfinite(x) or not 0 <= x <= 1 for x in scores.values())):
            raise ValueError("invalid weighted scores")
        out[ident] = {r:scores["ivanka"]-scores[r] for r in ROSTER
                      if r!="ivanka" and r in scores and "ivanka" in scores}
    return out


def term(delta, scale, power):
    if delta == 0:
        return 0.0
    return math.copysign((abs(delta)/scale)**power, delta)


def rank(historical_rows, current_rows, missing):
    historical, current = values(historical_rows), values(current_rows)
    missing = set(missing)
    if set(historical)!=ALIASES or missing != ALIASES-set(current):
        raise ValueError("historical/current/missing roster differs")
    rows = {i:{"alias":i,"risk":0.0,"information":0.0,"reason":None,
              "historical_pairs":len(historical[i])} for i in missing}
    margins = []
    for rival in ROSTER:
        if rival=="ivanka":
            continue
        observed = [v[rival] for v in current.values() if rival in v]
        predicted = {i:historical[i][rival] for i in missing if rival in historical[i]}
        if not predicted:
            continue
        scale = max([abs(x) for x in [*observed,*predicted.values()]]+[1e-15])
        for r in POWERS:
            observed_sum = math.fsum(term(x,scale,r) for x in observed)
            terms = {i:term(x,scale,r) for i,x in predicted.items()}
            projected = observed_sum+math.fsum(terms.values())
            # A predicted loss matters more when the projected signed sum is
            # small/nonpositive. Large positive contributions are also useful
            # information, especially at the high-r tail.
            denom = 1+max(0.0,projected)
            margins.append({"rival":rival,"r":r,"scale":scale,
                            "observed_pairs":len(observed),"predicted_pairs":len(predicted),
                            "observed_sum":observed_sum,"projected_sum":projected})
            for i,t in terms.items():
                row = rows[i]
                risk = max(0.0,-t)/denom
                if risk > row["risk"]:
                    row.update(risk=risk,reason={"rival":rival,"r":r,
                        "historical_difference":predicted[i],"projected_sum":projected})
                row["information"] = max(row["information"],abs(t)/denom)
    return sorted(rows.values(),key=lambda x:(-x["risk"],-x["information"],
                    -x["historical_pairs"],x["alias"])),margins


def read(path,pin):
    if path.is_symlink() or sha256(path)!=pin:
        raise ValueError("scheduling source digest differs")
    return json.loads(path.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("historical","current","out"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("historical-sha256","current-sha256"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    h=read(a.historical,a.historical_sha256)
    c=read(a.current,a.current_sha256)
    rows,margins=rank(h["per_case"]["real"],c["per_case_weighted_alignment"],c["missing"])
    result={"schema":SCHEMA,"historical_sha256":a.historical_sha256,
            "current_sha256":a.current_sha256,"candidate_image":c["candidate_image"],
            "candidate_source_commit":c["candidate_source_commit"],
            "ordered_cases":["physical-canary-"+r["alias"] for r in rows],
            "rows":rows,"moment_predictions":margins,
            "qualification_claim":False}
    with a.out.open("x") as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write("\n")
    print("RISK_ORDER",len(rows),[(r["alias"],r["reason"]) for r in rows[:12]])


if __name__=="__main__":
    main()
