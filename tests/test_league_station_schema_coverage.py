import unittest
from madden27_spider_web_engine import ATTRIBUTES, clean_col

class LeagueStationSchemaCoverageTests(unittest.TestCase):
    def test_visible_week12_table_headers_map_to_engine_schema(self):
        headers='OVR SPD ACC AGI AWR STR STA JMP TGH COD THP TAS TAM TAD TOR TUP PLA BSK CTH CIT SPC SRR MRR DRR REL CAR BCV TRK SFA SPM JKM BTK RBK PBK IMP LBK RBF RBP PBF PBP FMV PMV BSH TKL HTP PUR PRK MAN ZON PRS'.split()
        mapped={clean_col(h) for h in headers}
        mapped_attributes=mapped.intersection(set(ATTRIBUTES))
        self.assertIn('overall',mapped)
        self.assertIn('impact_blocking_rating',mapped_attributes)
        self.assertEqual(len(mapped_attributes),49)
        missing=set(ATTRIBUTES)-mapped_attributes
        self.assertEqual(missing,{'injury_rating','kick_return_rating','long_snap_rating','kick_power_rating','kick_accuracy_rating'})

if __name__=='__main__': unittest.main()

----------------------------------------------------------------------------------------------------
