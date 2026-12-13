import unittest
import pandas as pd
from madden27_spider_web_engine import normalize_frame

class ThirdPartyMaddenCSVAdapterTests(unittest.TestCase):
    def test_mirror_headers_and_nickname_team_codes_map_to_canonical_fields(self):
        source='https://github.com/zachxwalton/madden-ratings-breakdown/blob/main/scraper/output/madden27_ratings.csv'
        frame=pd.DataFrame([{
            'player_id':21586,'first_name':'Ja\'Marr','last_name':'Chase','full_name':'Ja\'Marr Chase',
            'position':'WR','team_name':'Cincinnati Bengals','team_short':'Bengals','iteration':'Launch Ratings',
            'block_shed_rating':37,'carry_rating':71,'catch_rating':98,'cit_rating':94,
            'impact_block_rating':46,'jump_rating':98,'kick_acc_rating':17,'kick_ret_rating':60,
            'play_rec_rating':17,'route_run_deep_rating':99,'route_run_med_rating':98,
            'route_run_short_rating':97,'tough_rating':88
        }])
        result=normalize_frame(frame,'madden_ratings',source)
        row=result.iloc[0]
        self.assertEqual(row['team_short'],'CIN')
        self.assertEqual(row['position_group'],'WR')
        self.assertEqual(row['iteration'],'Launch Ratings')
        expected={
            'block_shedding_rating':37,'carrying_rating':71,'catching_rating':98,
            'catch_in_traffic_rating':94,'impact_blocking_rating':46,'jumping_rating':98,
            'kick_accuracy_rating':17,'kick_return_rating':60,'play_recognition_rating':17,
            'deep_route_running_rating':99,'med_route_running_rating':98,
            'short_route_running_rating':97,'toughness_rating':88
        }
        for field,value in expected.items(): self.assertEqual(row[field],value,field)

if __name__=='__main__': unittest.main()

----------------------------------------------------------------------------------------------------
