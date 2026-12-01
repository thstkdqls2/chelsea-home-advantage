"""Tests for the project calculations; run python -m unittest -v."""
import tempfile
import unittest
from pathlib import Path
import numpy as np
import pandas as pd
from main import (DEFAULT_CSV, COLS, load_matches, points_for, build_chelsea_matches,
                  summarize, home_advantage, season_bootstrap)


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.league = load_matches(DEFAULT_CSV)
        cls.chelsea = build_chelsea_matches(cls.league)
        cls.draws = cls.chelsea[cls.chelsea.draw_type.isin(['0-0', 'Scoring draw'])]

    def test_points(self):
        self.assertEqual([points_for(2,1), points_for(1,1), points_for(0,1)], [3,1,0])

    def test_original_data_counts(self):
        self.assertEqual(len(self.league), 6080)
        self.assertEqual(self.league.season.nunique(), 16)
        self.assertTrue(self.league.groupby('season').size().eq(380).all())
        self.assertEqual(len(self.chelsea), 608)
        self.assertEqual(len(self.draws), 250)
        self.assertEqual(summarize(self.draws).matches.tolist(), [88,81,45,36])

    def test_main_comparison(self):
        table = summarize(self.draws)
        self.assertEqual(table.total_points.tolist(), [150,106,81,61])
        expected = 150/88 - 106/81 - (81/45 - 61/36)
        self.assertAlmostEqual(home_advantage(table)[2], expected)
        sample = self.chelsea[(self.chelsea.date == pd.Timestamp('2023-11-06')) & (self.chelsea.opponent == 'Tottenham')]
        self.assertEqual(len(sample), 1)
        self.assertEqual((sample.iloc[0].venue, sample.iloc[0].points, sample.iloc[0].draw_type), ('Away',3,'Scoring draw'))

    def test_prior_strength_no_leak_and_reset(self):
        rows = []
        # Five earlier matches: 3+3+1+1+0 = 8 points, 1.6 PPG.
        for day, (gf,ga) in enumerate([(2,0),(1,0),(0,0),(1,1),(0,1)],1):
            rows.append(['A',pd.Timestamp(2020,1,day),'Opp',f'Team{day}',0,0,gf,ga])
        rows += [['A',pd.Timestamp(2020,1,6),'Chelsea','Opp',0,0,1,0],
                 ['B',pd.Timestamp(2021,1,1),'Opp','Chelsea',0,0,0,2]]
        df = pd.DataFrame(rows, columns=COLS)
        data = build_chelsea_matches(df)
        first, second = data.iloc[0], data.iloc[1]
        self.assertEqual(first.opponent_prior_games,5)
        self.assertEqual(first.opponent_prior_points,8)
        self.assertAlmostEqual(first.opponent_prior_ppg,1.6)
        self.assertEqual(first.strength,'Strong')
        self.assertEqual(second.strength,'Insufficient history')
        self.assertEqual(second.opponent_prior_games,0)
        self.assertTrue(np.isnan(second.opponent_prior_ppg))
        self.assertEqual(second.points,3)

    def test_strength_groups(self):
        self.assertEqual(int(self.draws.strength.eq('Insufficient history').sum()),30)
        strong = summarize(self.draws[self.draws.strength.eq('Strong')])
        weak = summarize(self.draws[self.draws.strength.eq('Weak')])
        self.assertEqual(strong.matches.tolist(),[28,22,19,15])
        self.assertEqual(weak.matches.tolist(),[48,49,22,17])
        self.assertAlmostEqual(home_advantage(strong)[2], (42/28-20/22)-(29/19-19/15))
        self.assertAlmostEqual(home_advantage(weak)[2], (85/48-68/49)-(42/22-35/17))

    def test_bootstrap_reproducibility(self):
        seasons = sorted(self.league.season.unique())
        a, low, high, invalid = season_bootstrap(self.draws,seasons,2000,42)
        b, _, _, _ = season_bootstrap(self.draws,seasons,2000,42)
        np.testing.assert_array_equal(a,b)
        self.assertEqual(invalid,0)
        self.assertEqual(len(a),2000)
        self.assertAlmostEqual(low,-.323,places=3)
        self.assertAlmostEqual(high,.885,places=3)

    def test_reject_invalid_input(self):
        df = self.league.head(1).copy()
        df.loc[df.index[0],'ft_home'] = -1
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'bad.csv'
            df.to_csv(p,index=False)
            with self.assertRaises(ValueError):
                load_matches(p)


if __name__ == '__main__':
    unittest.main()
