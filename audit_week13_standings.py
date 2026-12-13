import json
from pathlib import Path
B=Path(__file__).resolve().parent
r=json.loads((B/"madden27_nfl_records_2026_through_week13.json").read_text())["records"]
assert len(r)==32 and len({x["team_short"] for x in r})==32
for x in r:
 n=x["wins"]+x["losses"]+x["ties"]; assert n in (12,13)
 assert round((x["wins"]+.5*x["ties"])/n,3)==x["win_pct"]
 assert x["points_for"]-x["points_against"]==x["point_differential"]
for c in ("AFC","NFC"):
 g=[x for x in r if x["conference"]==c]; assert len(g)==16 and sorted(x["conference_rank"] for x in g)==list(range(1,17))
 for d in ("East","North","South","West"):
  q=[x for x in g if x["division"]==d]; assert len(q)==4 and sorted(x["division_rank"] for x in q)==[1,2,3,4]
assert sum(x["wins"] for x in r)==sum(x["losses"] for x in r) and sum(x["ties"] for x in r)==2
b={x["team_short"]:x for x in r}
assert (b["MIN"]["wins"],b["MIN"]["losses"],b["MIN"]["conference_rank"])==(9,3,5)
assert (b["NE"]["wins"],b["NE"]["losses"],b["NE"]["conference_rank"])==(7,5,7) and b["CLE"]["conference_rank"]==8
assert b["MIN"]["last_completed_game"]["week"]==14 and b["NE"]["last_completed_game"]["week"]==14
print("PASS: 32 teams; 8 divisions; two complete conference rank sets; W-L-T/PCT/PF-PA; Week 13 cutoff; Week 14 latest-game separation.")

----------------------------------------------------------------------------------------------------
