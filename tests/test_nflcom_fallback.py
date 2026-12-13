import unittest
from datetime import date
import madden27_nfl_records_refresh as records

class NFLComFallbackTests(unittest.TestCase):
    def test_fallback_covers_32_and_uses_latest_final_game(self):
        pairs=[('Bills','Dolphins'),('Patriots','Jets'),('Ravens','Bengals'),('Browns','Steelers'),
          ('Texans','Colts'),('Jaguars','Titans'),('Broncos','Chiefs'),('Raiders','Chargers'),
          ('Cowboys','Giants'),('Eagles','Commanders'),('Bears','Lions'),('Packers','Vikings'),
          ('Falcons','Panthers'),('Saints','Buccaneers'),('49ers','Seahawks'),('Rams','Cardinals')]
        week13=' '.join(f'<a>{h} {20+i}, {a} {10+i}, FINAL, Sunday, December 6th</a>' for i,(h,a) in enumerate(pairs))
        week14='<a>Vikings 10, Patriots 9, FINAL, Thursday, December 10th</a>'
        rows=records.parse_nflcom_scores_pages(2026,{13:week13,14:week14},date(2026,12,11))
        self.assertEqual(len(rows),32)
        self.assertEqual(rows['MIN']['week'],14)
        self.assertEqual((rows['MIN']['team_score'],rows['MIN']['opponent_score']),(10,9))
        self.assertEqual(rows['NE']['result'],'L')
        self.assertTrue(all(r['status']=='FINAL' for r in rows.values()))

    def test_scheduled_game_without_final_is_ignored(self):
        rows=records.parse_nflcom_scores_pages(2026,{14:'<a>Buccaneers at Ravens, Sunday, December 13th, 1:00 PM</a>'},date(2026,12,11))
        self.assertEqual(rows,{})

if __name__=='__main__': unittest.main()

----------------------------------------------------------------------------------------------------
