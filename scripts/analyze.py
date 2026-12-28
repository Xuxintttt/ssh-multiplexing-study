"""Offline replication. Python 3.10+, standard library only."""
from __future__ import annotations
from pathlib import Path
from collections import Counter
from fractions import Fraction as F
from itertools import product
from hashlib import sha256
from io import StringIO
import argparse
import csv
import json
import math

ROOT = Path(__file__).resolve().parents[1]
FILES = {"pairs.csv":"a2fa5eaece21a443f9104dae333c497dc7a3b1561ae4d2da8c3442ccaa67a4b8",
         "windows.csv":"16380b9ea0bab41bc91b1c6f5e8a2288ea95ce0f6c1429ad70722f228621536d"}
ROUNDS = ("P1", "I1", "P2")
ORDER = ("before", "during", "transition", "after")
P = ("P1", "P2")


def read(name):
    raw = (ROOT / "data" / name).read_bytes().replace(b"\r\n",b"\n")
    if sha256(raw).hexdigest() != FILES[name]:
        raise ValueError("Input checksum mismatch: " + name)
    return list(csv.DictReader(StringIO(raw.decode("ascii"))))


def load():
    windows = {r["round"]:r for r in read("windows.csv")}
    assert tuple(windows)==ROUNDS
    rows=[]
    for row in read("pairs.csv"):
        r={k:v if k=="round" else int(v) for k,v in row.items()}
        w=windows[r["round"]]
        a,b=int(w["body_start_us"]),int(w["body_end_us"])
        assert 0<=a<b and int(w["body_bytes"])==48_738_432
        assert w["load_path"]==("S" if r["round"] in P else "I")
        starts=[r[k+"_start_us"] for k in ("s","i")]
        stops=[r[k+"_end_us"] for k in ("s","i")]
        assert abs(starts[0]-starts[1])<=250_000
        assert max(starts)<min(stops)
        assert all(r[k+"_rc"] in (0,28) and r[k+"_total_us"]>0 for k in ("s","i"))
        l,h=min(starts),max(stops)
        r["phase"]=("before" if h<=a else "after" if l>=b else
                    "during" if l>=a and h<=b else "transition")
        r["start_rule"]="before" if l<a else "during" if l<b else "after"
        rows.append(r)
    assert len(rows)==len({(r["round"],r["pair"]) for r in rows})==64
    assert Counter(r["round"] for r in rows)==dict(P1=21,I1=23,P2=20)
    return rows


def metrics(rows):
    n=len(rows)
    s,i=[sum(r[t+"_total_us"] for r in rows) for t in ("s","i")]
    fs,fi=[sum(r[t+"_rc"]!=0 for r in rows) for t in ("s","i")]
    return {"n":n,"s_sum_us":s,"i_sum_us":i,"s_fail":fs,"i_fail":fi,
            "s_mean_s":F(s,n*10**6),"i_mean_s":F(i,n*10**6),
            "delta_s":F(s-i,n*10**6),"delta_fail":F(fs-fi,n)}


def delta(stats,kappa=0):
    return stats["delta_s"] + kappa*stats["delta_fail"]


def crossing(stats):
    if not stats["delta_fail"]:
        return "all" if stats["delta_s"]==0 else None
    k=-stats["delta_s"]/stats["delta_fail"]
    return k if k>=0 else None


def hol(residuals,m):
    """Expected maximum of residuals independently selected with probability 1/m."""
    if m<1 or int(m)!=m or any(x<0 for x in residuals):
        raise ValueError("infeasible")
    u=F(m-1,m)
    return sum((F(x)*u**k/m for k,x in enumerate(sorted(residuals,reverse=True))),F(0))


def balanced_collision(n,m):
    assert 1<=m<=n and n>=2
    q,r=divmod(n,m)
    return F(m*q*(q-1)+2*r*q,n*(n-1))


def optimal(a,b,limit):
    if min(a,b)<0 or limit<1:
        raise ValueError("infeasible")
    if b==0:
        return [limit] if a else list(range(1,limit+1))
    x=F(a)/F(b)
    # Smallest integer m with m(m+1) >= x, truncated at limit.
    m=max(1,(math.isqrt(1+4*(x.numerator//x.denominator))-1)//2)
    if m*(m+1)<x:
        m+=1
    m=min(m,limit)
    return [m,m+1] if m<limit and m*(m+1)==x else [m]


def verify_theory():
    # Fix the tagged flow on connection 0 by symmetry. Enumerate every other choice.
    for delays in ([],[0],[3],[5,2],[2,4,2,1],[1,1,1,1]):
        for m in range(1,7):
            z=sum(max([r for r,y in zip(delays,ys) if y==0]+[0])
                  for ys in product(range(m),repeat=len(delays)))
            assert hol(delays,m)==F(z,m**len(delays))
            err=F(sum(delays),m)-hol(delays,m)
            assert 0<=err<=F(sum(min(r,s) for k,r in enumerate(delays) for s in delays[k+1:]),m*m)
    for n in range(2,30):
        for m in range(1,n+1):
            sizes=Counter(i%m for i in range(n))
            assert balanced_collision(n,m)==F(sum(k*(k-1) for k in sizes.values()),n*(n-1))
    for bound in (1,2,5,16):
        for a,b in product(range(65),range(9)):
            scores=[F(a,m)+b*m for m in range(1,bound+1)]
            assert optimal(a,b,bound)==[j+1 for j,v in enumerate(scores) if v==min(scores)]


def result():
    rows=load()
    def subset(names,phase=None,rule="phase"):
        return metrics([r for r in rows if r["round"] in names and (not phase or r[rule]==phase)])
    sets={"all":subset(ROUNDS)}
    for group in (("P1",),("I1",),("P2",),P,ROUNDS):
        label="+".join(group)
        for ph in ORDER:
            sets[label+"/"+ph]=subset(group,ph)
        sets[label+"/start-in"]=subset(group,"during","start_rule")
    p0,p1,i0,i1=[sets[k] for k in ("P1+P2/before","P1+P2/during","I1/before","I1/during")]
    assert (p1["n"],p1["s_fail"],p1["i_fail"])==(12,2,0)
    assert sets["all"]["s_sum_us"]==122606209 and sets["all"]["i_sum_us"]==151707235
    assert crossing(sets["all"])==F(14550513,10**6)
    leave={}
    for excluded in ROUNDS:
        s=subset(tuple(k for k in ROUNDS if k!=excluded))
        leave[excluded]=dict(s,kappa_star_s=crossing(s))
    qstar={str(k):-delta(p0,k)/(delta(p1,k)-delta(p0,k)) for k in (0,4,10)}
    a_ref=delta(p1)-delta(p0)-(delta(i1)-delta(i0))
    b_scenarios=[F(1,2),F(1,5),F(1,10),F(1,20),F(1,100)]
    example=[{"B":b,"m":optimal(a_ref,b,16)} for b in b_scenarios]
    overlap=[hol([1]*4,m)+F(2,25)*m for m in range(1,4)]
    assert overlap[1]>overlap[0]>overlap[2]
    return dict(groups=sets,kappa_star_s=crossing(sets["all"]),leave_one_round_out=leave,
                mixture_q_star=qstar,contrast_s=a_ref,scenario_model_only=example,
                four_equal_gaps_costs=overlap)


def encode(d):
    if isinstance(d,F):return round(float(d),9)
    raise TypeError(type(d))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true",help="write results/summary.json")
    args=parser.parse_args()
    verify_theory()
    d=result()
    payload=json.dumps(d,default=encode,indent=2,ensure_ascii=False)+"\n"
    dest=ROOT/"results/summary.json"
    if args.write:
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(payload.encode())
    elif not dest.is_file() or dest.read_text(encoding="utf8")!=payload:
        raise SystemExit("Mismatch with results/summary.json")
    print("64 paired probes and theory checks passed.")
    for label in ("all","P1+P2/before","P1+P2/during","P1+P2/start-in","I1/during"):
        print(label, json.dumps(d["groups"][label],default=encode))
    print("kappa* (s)",float(d["kappa_star_s"]))
    print("sensitivity contrast (s)",float(d["contrast_s"]))
    print("hypothetical scenarios (not measured pool sizes)",json.dumps(d["scenario_model_only"],default=encode))
