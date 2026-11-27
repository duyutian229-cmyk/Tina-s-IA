"""Weighted metadata recommendation using Tina's drink profiles and track ratings."""
import math

# User-defined associations, confirmed on 27 November 2026; not objective facts.
DRINK_PROFILES = {
    'latte': ('warm', 'bright'),
    'americano': ('calm', 'bright'),
    'cold_brew': ('calm',),
}


class RecommendationService:
    def __init__(self, drink_weight=0.5, ambience_weight=0.5):
        if any(not math.isfinite(w) or w < 0 for w in (drink_weight, ambience_weight)):
            raise ValueError('Weights must be finite and non-negative.')
        if drink_weight + ambience_weight == 0:
            raise ValueError('At least one weight must be positive.')
        self.drink_weight = drink_weight
        self.ambience_weight = ambience_weight

    def score(self, track, drink, ambience=None):
        if drink not in DRINK_PROFILES:
            raise ValueError('Please select a drink from the menu.')
        if ambience is not None and ambience not in {'calm', 'warm', 'bright'}:
            raise ValueError('Invalid ambience.')
        tags = DRINK_PROFILES[drink]
        drink_score = sum(track.tags.get(tag, 0) for tag in tags) / len(tags)
        if ambience is None:
            return drink_score
        total = self.drink_weight + self.ambience_weight
        return (self.drink_weight * drink_score
                + self.ambience_weight * track.tags.get(ambience, 0)) / total

    def rank(self, tracks, drink, ambience=None):
        # Validate even when the library is empty.
        if drink not in DRINK_PROFILES:
            raise ValueError('Please select a drink from the menu.')
        if ambience is not None and ambience not in {'calm', 'warm', 'bright'}:
            raise ValueError('Invalid ambience.')
        ranked = [(track, self.score(track, drink, ambience))
                  for track in tracks if track.is_approved]
        return sorted(ranked, key=lambda result: (-round(result[1], 12), result[0].track_id))

    def recommend(self, tracks, drink, ambience=None):
        ranked = self.rank(tracks, drink, ambience)
        return ranked[0][0] if ranked else None

    def select_with_explanation(self, tracks, drink, ambience=None):
        """Return a decision snapshot; later metadata edits must not rewrite its reason."""
        ranked = self.rank(tracks, drink, ambience)
        if not ranked:
            return None, None
        track, score = ranked[0]
        tags = DRINK_PROFILES[drink]
        values = {tag: track.tags.get(tag, 0) for tag in tags}
        drink_score = sum(values.values()) / len(values)
        weight = self.drink_weight / (self.drink_weight + self.ambience_weight) if ambience else 1
        tied = sum(round(value, 12) == round(score, 12) for _, value in ranked)
        label = {'latte': 'Latte', 'americano': 'Americano', 'cold_brew': 'Cold Brew'}[drink]
        text = f'{label} is matched using {" and ".join(tags)} ratings.'
        if ambience:
            text += f' Your {ambience} preference is also included.'
        text += f' This track has the highest score among {len(ranked)} available approved tracks.'
        if tied > 1:
            text += f' {tied} tracks share the top score; the lowest track ID breaks the tie.'
        return track, {
            'rule': 'weighted-tags-v1', 'text': text, 'score': score,
            'drink_tags': values, 'drink_score': drink_score, 'drink_weight': weight,
            'ambience': ambience, 'ambience_score': track.tags.get(ambience, 0) if ambience else None,
            'ambience_weight': 1 - weight, 'candidate_count': len(ranked), 'tied_top_count': tied,
        }
