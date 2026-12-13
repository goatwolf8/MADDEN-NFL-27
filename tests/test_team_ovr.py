import importlib.util, sys, pandas as pd, math
from pathlib import Path
p=Path(__file__).resolve().parent.parent/'madden27_spider_web_engine.py'
spec=importlib.util.spec_from_file_location('madden_engine_v6',p)
mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
units=mod.TEAM_OVR_STARTER_SLOTS
rows=[]
def dataset(value=100, missing=None, out_of_range=False):
    rows=[]
    for abbr,_ in mod.NFL_TEAMS:
        for unit,slots in units.items():
            if missing==(abbr,unit): continue
            for i in range(slots):
                rating=value
                if out_of_range and abbr=='ARI' and unit=='QB' and i==0: rating=101
                rows.append({'team_short':abbr,'position_group':unit,'overall':rating,'is_free_agent':0})
    return pd.DataFrame(rows)
# Boundary test: 32 teams, all 11 units, all ratings 100 => Team OVR 100.
r=mod.calculate_team_overalls(dataset(100))
assert len(r['teams'])==32
assert r['raw_weight_sum']==102
assert abs(r['normalized_weight_sum']-100)<1e-6
assert all(t['team_overall']==100 for t in r['teams'])
assert all(0<=t['team_overall']<=100 for t in r['teams'])
assert all(abs(sum(t['unit_contributions'].values())-100)<1e-5 for t in r['teams'])
# Lower boundary.
r0=mod.calculate_team_overalls(dataset(0))
assert all(t['team_overall']==0 for t in r0['teams'])
# Midpoint boundary and contribution reconciliation.
r50=mod.calculate_team_overalls(dataset(50))
assert all(t['team_overall']==50 for t in r50['teams'])
for t in r50['teams']:
    assert abs(sum(t['unit_contributions'].values())-50)<1e-5
# Missing unit blocks only that team's Team OVR; no zero substitution or reweighting.
rm=mod.calculate_team_overalls(dataset(75,('ARI','OL')))
ari=next(t for t in rm['teams'] if t['team_short']=='ARI')
assert ari['team_overall'] is None and ari['team_overall_status']=='PARTIAL_UNITS'
assert ari['unit_contributions']['OL'] is None
assert all(t['team_overall']==75 for t in rm['teams'] if t['team_short']!='ARI')
# Source rating 101 is excluded from valid unit input, so incomplete rather than >100.
ri=mod.calculate_team_overalls(dataset(80,out_of_range=True))
ari=next(t for t in ri['teams'] if t['team_short']=='ARI')
assert ari['team_overall'] is None and ari['team_overall_status']=='PARTIAL_UNITS'
print('PASS: 32-team 100 boundary; 0 boundary; 50 midpoint; exact contribution reconciliation; missing-unit block; out-of-range source rating blocked.')
# Non-uniform input: compare against independent raw weighted-average calculation.
vals={u:float(i*7+13) for i,u in enumerate(units)}
rows=[]
for abbr,_ in mod.NFL_TEAMS:
    for unit,slots in units.items():
        for i in range(slots):
            rows.append({'team_short':abbr,'position_group':unit,'overall':vals[unit],'is_free_agent':0})
rn=mod.calculate_team_overalls(pd.DataFrame(rows))
expected_exact=sum(vals[u]*mod.TEAM_OVR_WEIGHTS_RAW[u] for u in units)/102
expected=round(expected_exact,2)
assert all(t['team_overall']==expected for t in rn['teams'])
for t in rn['teams']:
    assert abs(sum(t['unit_contributions'].values())-expected_exact)<1e-5
print('PASS: non-uniform weighted calculation matches independent raw-weight formula.')

----------------------------------------------------------------------------------------------------
