# Synthetic fixtures only -- never production data.
import sys, unittest
sys.path.insert(0, ".")
from madden27_reconstruction_adapter import *
S=dict(source="league_station", snapshot="week_15_2026_12_24")
class T(unittest.TestCase):
 def test_csv_alias_and_missing_null(self):
  r=ingest_csv_text("name,position,team,spd,ovr,inj\nA B,QB,BUF,90,96,\n",**S)[0]
  self.assertEqual(r["attributes"]["speed_rating"],90.0)
  self.assertIsNone(r["attributes"]["injury_rating"]); self.assertEqual(r["season"],2026)
 def test_json_and_explicit_snapshot_required(self):
  r=ingest_json_text('[{"name":"C D","position":"WR","team":"Kansas City","overall_rating":99}]',**S)[0]
  self.assertEqual(r["team"],"KC")
  with self.assertRaises(ValueError): ingest_json_text("[]",source="ea",snapshot="")
  with self.assertRaises(ValueError): ingest_csv_text("name\nX\n",season=2027,**S)
 def test_unknown_team_not_free_agent(self):
  for team in ("","ZZZ",None):
   r=normalize_record({"name":"E F","position":"CB","team":team},**S)
   self.assertIsNone(r["team"]); self.assertEqual(r["team_status"],"UNKNOWN")
  r=normalize_record({"name":"E F","position":"CB","team":"Free Agent"},**S)
  self.assertEqual(r["team_status"],"FREE_AGENT_SOURCE_STATED")
 def test_partial_radar_invalid(self):
  r=normalize_record({"name":"G H","position":"HB","team":"GB","speed_rating":95},**S)
  p=radar_profile(r); self.assertFalse(p["speed"]["complete"]); self.assertIsNone(p["speed"]["value"])
 def test_duplicates_conflicts_32_teams(self):
  rows=[{"name":f"P{i}","position":"QB","team":t,"player_id":i,"overall_rating":80}
        for i,t in enumerate(TEAMS)]
  recs=[normalize_record(x,**S) for x in rows]+[normalize_record(rows[0],**S)]
  v=validate(recs); self.assertEqual(v["teams_present"],32); self.assertEqual(len(v["duplicates"]),1)
  ea=normalize_record({**rows[0],"overall_rating":81},source="ea",snapshot="1-base")
  c=conflicts(recs+[ea]); self.assertTrue(c and "overall_rating" in c[0]["differences"])
 def test_team_ovr_gate(self):
  self.assertFalse(team_ovr_ready([90]*10)["ready"]); self.assertTrue(team_ovr_ready([90]*11)["ready"])
if __name__=="__main__": unittest.main()
