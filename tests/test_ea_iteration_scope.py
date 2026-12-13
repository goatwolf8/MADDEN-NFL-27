import unittest
import pandas as pd
from madden27_spider_web_engine import normalize_ea_iteration_scope, normalize_frame, validate_ea_base_source_uri

class EAIterationScopeTests(unittest.TestCase):
    def test_base_query_overrides_marketing_label_but_preserves_it(self):
        source='https://www.ea.com/games/madden-nfl/ratings?iteration=1-base'
        frame=pd.DataFrame({'iteration':['Launch Ratings','Launch Ratings','']})
        result=normalize_ea_iteration_scope(frame,source)
        self.assertEqual(result['iteration'].tolist(),['base','base','base'])
        self.assertEqual(result['source_iteration_label'].tolist(),['Launch Ratings','Launch Ratings',''])

    def test_ea_base_reader_requires_explicit_base_query(self):
        validate_ea_base_source_uri('https://www.ea.com/games/madden-nfl/ratings?iteration=1-base')
        with self.assertRaisesRegex(ValueError, 'must explicitly include iteration=1-base'):
            validate_ea_base_source_uri('https://www.ea.com/games/madden-nfl/ratings')
        with self.assertRaisesRegex(ValueError, 'must explicitly include iteration=1-base'):
            validate_ea_base_source_uri('https://www.ea.com/games/madden-nfl/ratings?iteration=week-13')
        with self.assertRaisesRegex(ValueError, 'canonical HTTPS ratings URL'):
            validate_ea_base_source_uri('https://example.com/games/madden-nfl/ratings?iteration=1-base')
        with self.assertRaisesRegex(ValueError, 'canonical HTTPS ratings URL'):
            validate_ea_base_source_uri('http://www.ea.com/games/madden-nfl/ratings?iteration=1-base')

    def test_non_base_iteration_is_not_rewritten(self):
        frame=pd.DataFrame({'iteration':['Week 13','Launch Ratings']})
        result=normalize_ea_iteration_scope(frame,'https://www.ea.com/games/madden-nfl/ratings?iteration=week-13')
        self.assertEqual(result['iteration'].tolist(),['Week 13','Launch Ratings'])
        self.assertNotIn('source_iteration_label',result.columns)

    def test_raw_label_survives_standard_normalization(self):
        source='https://www.ea.com/games/madden-nfl/ratings?iteration=1-base'
        frame=pd.DataFrame({'player_id':[1],'first_name':['Test'],'last_name':['Player'],'position':['QB'],
                            'team_short':['BUF'],'iteration':['Launch Ratings']})
        result=normalize_frame(normalize_ea_iteration_scope(frame,source),'ea_base',source)
        self.assertEqual(result.loc[0,'iteration'],'base')
        self.assertEqual(result.loc[0,'source_iteration_label'],'Launch Ratings')

if __name__=='__main__': unittest.main()
