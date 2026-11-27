import unittest
from models import Track
from recommendation import RecommendationService


class RecommendationTests(unittest.TestCase):
    def setUp(self):
        ratings = [(1, 0, 1), (2, 0, 0), (1, 1, 1), (0, 1, 2)]
        self.tracks = [Track(i, f'Song {i}', '', f'song{i}.mp3', True,
                             dict(zip(['calm', 'warm', 'bright'], [v / 2 for v in scores])))
                       for i, scores in enumerate(ratings, 1)]
        self.service = RecommendationService()

    def test_user_profiles_without_optional_context(self):
        expected = {'latte': 4, 'americano': 1, 'cold_brew': 2}
        for drink, track_id in expected.items():
            self.assertEqual(self.service.recommend(self.tracks, drink).track_id, track_id)

    def test_americano_tie_is_stable_when_input_order_changes(self):
        result = self.service.rank(list(reversed(self.tracks)), 'americano')
        self.assertEqual([track.track_id for track, score in result], [1, 2, 3, 4])
        self.assertEqual([score for track, score in result], [.5] * 4)

    def test_optional_ambience_changes_recommendation(self):
        self.assertEqual(self.service.recommend(self.tracks, 'americano', 'calm').track_id, 2)
        self.assertEqual(self.service.recommend(self.tracks, 'americano', 'bright').track_id, 4)
        self.assertEqual(self.service.recommend(self.tracks, 'americano', 'warm').track_id, 3)

    def test_weights_can_change_ranking(self):
        ambience_focused = RecommendationService(drink_weight=0, ambience_weight=1)
        self.assertEqual(ambience_focused.recommend(self.tracks, 'latte', 'calm').track_id, 2)
        self.assertEqual(RecommendationService().score(self.tracks[3], 'latte', 'calm'), .375)

    def test_approved_only_and_empty_library(self):
        self.tracks[1].is_approved = False
        self.assertNotEqual(self.service.recommend(self.tracks, 'cold_brew').track_id, 2)
        self.assertIsNone(self.service.recommend([], 'latte'))

    def test_invalid_inputs_and_weights(self):
        for weights in [(0, 0), (-1, 1), (float('nan'), 1), (float('inf'), 1)]:
            with self.assertRaises(ValueError):
                RecommendationService(*weights)
        with self.assertRaises(ValueError):
            self.service.recommend([], 'not-a-drink')
        with self.assertRaises(ValueError):
            self.service.recommend([], 'latte', 'not-an-ambience')

    def test_explanation_scores_weights_and_ties_match_ranking(self):
        track, explanation = self.service.select_with_explanation(self.tracks, 'americano')
        self.assertEqual(track.track_id, 1)
        self.assertEqual(explanation['tied_top_count'], 4)
        self.assertEqual(explanation['drink_weight'], 1)
        self.assertIn('4 tracks share', explanation['text'])
        track, explanation = self.service.select_with_explanation(self.tracks, 'latte', 'calm')
        self.assertEqual(explanation['score'], self.service.score(track, 'latte', 'calm'))
        self.assertEqual(explanation['drink_weight'], .5)
        self.assertEqual(explanation['ambience_weight'], .5)
        self.assertEqual(self.service.select_with_explanation([], 'latte'), (None, None))
