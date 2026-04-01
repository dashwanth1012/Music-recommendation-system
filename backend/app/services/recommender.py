from __future__ import annotations

import asyncio
import math
import re
from collections import Counter, defaultdict
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd
from motor.motor_asyncio import AsyncIOMotorDatabase
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.services.music_api import music_api_client

LANGUAGE_PROFILES: dict[str, dict[str, Any]] = {
    'en': {
        'label': 'english',
        'market': 'US',
        'keywords': ['english', 'global', 'international', 'pop', 'rock'],
        'seed_terms': ['english chart songs', 'global english hits', 'international pop songs'],
    },
    'hi': {
        'label': 'hindi',
        'market': 'IN',
        'keywords': ['hindi', 'bollywood', 'desi', 'hindustani'],
        'seed_terms': ['hindi songs', 'bollywood hits', 'hindi trending songs'],
    },
    'te': {
        'label': 'telugu',
        'market': 'IN',
        'keywords': ['telugu', 'tollywood'],
        'seed_terms': ['telugu songs', 'tollywood hits', 'telugu trending songs'],
    },
}

LANGUAGE_SCRIPT_PATTERNS: dict[str, re.Pattern[str]] = {
    'hi': re.compile(r'[\u0900-\u097F]'),
    'te': re.compile(r'[\u0C00-\u0C7F]'),
}

UI_LANGUAGE_MAP = {
    'en': 'en_us',
    'hi': 'hi_in',
    'te': 'te_in',
}


class HybridRecommender:
    def __init__(self) -> None:
        self.max_candidates = 220
        self.max_term_count = 16

    def _normalize_language(self, raw: str | None) -> str:
        normalized = str(raw or 'en').lower().strip()
        if normalized in LANGUAGE_PROFILES:
            return normalized
        return 'en'

    async def _get_user_context(self, db: AsyncIOMotorDatabase, user_id: str) -> dict[str, Any]:
        feedback = await db.feedback.find({'user_id': user_id}).to_list(length=500)
        listening = await db.listening_history.find({'user_id': user_id}).sort('played_at', -1).to_list(length=500)
        user = await db.users.find_one({'_id': user_id}, {'language': 1})
        return {
            'feedback': feedback,
            'listening': listening,
            'user_language': self._normalize_language((user or {}).get('language')),
        }

    def _derive_language_terms(self, user_context: dict[str, Any], language: str) -> list[str]:
        profile = LANGUAGE_PROFILES[language]
        label = profile['label']

        genre_counter: Counter[str] = Counter()
        artist_counter: Counter[str] = Counter()

        for row in user_context['feedback']:
            weight = float(row.get('rating', 3))
            genre = row.get('genre')
            artist = row.get('artist_name')
            if genre:
                genre_counter[str(genre)] += weight
            if artist:
                artist_counter[str(artist)] += weight

        for row in user_context['listening'][:220]:
            genre = row.get('genre')
            artist = row.get('artist_name')
            if genre:
                genre_counter[str(genre)] += 0.8
            if artist:
                artist_counter[str(artist)] += 0.7

        terms: list[str] = list(profile.get('seed_terms', []))
        for genre, _ in genre_counter.most_common(5):
            terms.append(f'{label} {genre} songs')
        for artist, _ in artist_counter.most_common(4):
            terms.append(f'{artist} {label} songs')

        for keyword in profile.get('keywords', []):
            terms.append(f'{keyword} top songs')
            terms.append(f'{keyword} new releases')

        terms.append(f'{label} latest songs')
        terms.append(f'{label} viral tracks')

        deduped: list[str] = []
        seen: set[str] = set()
        for term in terms:
            key = term.lower().strip()
            if key and key not in seen:
                deduped.append(term)
                seen.add(key)
            if len(deduped) >= self.max_term_count:
                break

        return deduped

    def _track_language_bucket(self, track: dict[str, Any]) -> str:
        title = str(track.get('track_name', '') or '')
        artist = str(track.get('artist_name', '') or '')
        genre = str(track.get('genre', '') or '')
        text = f'{title} {artist} {genre}'
        lowered = text.lower()

        for language, pattern in LANGUAGE_SCRIPT_PATTERNS.items():
            if pattern.search(text):
                return language

        for language, profile in LANGUAGE_PROFILES.items():
            keywords = profile.get('keywords', [])
            if any(keyword in lowered for keyword in keywords):
                return language

        return 'en'

    def _language_match_score(self, track: dict[str, Any], language: str) -> float:
        bucket = self._track_language_bucket(track)
        if bucket == language:
            return 1.0
        if language in {'hi', 'te'} and bucket == 'en':
            return 0.35
        if language == 'en' and bucket in {'hi', 'te'}:
            return 0.15
        return 0.25

    async def _fetch_candidates(self, terms: list[str], limit: int, language: str) -> list[dict[str, Any]]:
        if not terms:
            return []

        profile = LANGUAGE_PROFILES[language]
        market = str(profile.get('market', 'US'))
        ui_language = UI_LANGUAGE_MAP.get(language)
        query_terms = terms[: self.max_term_count]
        per_query_limit = max(14, min(60, math.ceil(self.max_candidates / max(1, len(query_terms)))))

        async def run_query(term: str) -> list[dict[str, Any]]:
            try:
                return await music_api_client.search_tracks(
                    term=term,
                    limit=per_query_limit,
                    country=market,
                    ui_language=ui_language,
                )
            except Exception:
                return []

        batches = await asyncio.gather(*(run_query(term) for term in query_terms))

        unique_tracks: dict[str, dict[str, Any]] = {}
        for tracks in batches:
            for track in tracks:
                track_id = str(track.get('track_id', '')).strip()
                if not track_id:
                    continue
                if track_id not in unique_tracks:
                    unique_tracks[track_id] = track

        all_rows = list(unique_tracks.values())
        if not all_rows:
            return []

        language_rows = [row for row in all_rows if self._track_language_bucket(row) == language]
        if len(language_rows) >= max(20, limit * 2):
            all_rows = language_rows
        elif language_rows:
            remaining = [row for row in all_rows if row not in language_rows]
            all_rows = language_rows + remaining

        np.random.shuffle(all_rows)
        return all_rows[: max(limit * 7, 90)]

    async def _collaborative_scores(
        self,
        db: AsyncIOMotorDatabase,
        user_id: str,
        candidate_track_ids: list[str],
    ) -> dict[str, float]:
        feedback_rows = await db.feedback.find({'track_id': {'$in': candidate_track_ids}}).to_list(length=3000)
        if not feedback_rows:
            return {track_id: 0.0 for track_id in candidate_track_ids}

        frame = pd.DataFrame(feedback_rows)
        if frame.empty or not {'user_id', 'track_id', 'rating'}.issubset(frame.columns):
            return {track_id: 0.0 for track_id in candidate_track_ids}

        matrix = frame.pivot_table(index='user_id', columns='track_id', values='rating', aggfunc='mean').fillna(0.0)
        if user_id not in matrix.index:
            return {track_id: 0.0 for track_id in candidate_track_ids}

        user_vec = matrix.loc[[user_id]].values
        similarities = cosine_similarity(user_vec, matrix.values)[0]

        weighted_track_scores: defaultdict[str, float] = defaultdict(float)
        weighted_sums: defaultdict[str, float] = defaultdict(float)

        for row_user_id, similarity in zip(matrix.index, similarities):
            if row_user_id == user_id or similarity <= 0:
                continue
            for track_id, rating in matrix.loc[row_user_id].items():
                if rating <= 0:
                    continue
                weighted_track_scores[track_id] += float(similarity * rating)
                weighted_sums[track_id] += float(similarity)

        scores: dict[str, float] = {}
        for track_id in candidate_track_ids:
            if weighted_sums[track_id] > 0:
                scores[track_id] = weighted_track_scores[track_id] / weighted_sums[track_id]
            else:
                scores[track_id] = 0.0
        return scores

    def _content_scores(self, candidates: list[dict[str, Any]], user_context: dict[str, Any]) -> dict[str, float]:
        docs = [
            f"{item.get('track_name', '')} {item.get('artist_name', '')} {item.get('genre', '')}"
            for item in candidates
        ]
        if not docs:
            return {}

        vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words=None, max_features=5000)
        try:
            matrix = vectorizer.fit_transform(docs)
        except ValueError:
            return {track['track_id']: 0.0 for track in candidates}

        liked_docs: list[str] = []
        for row in user_context['feedback']:
            if int(row.get('rating', 0)) >= 4:
                liked_docs.append(
                    f"{row.get('track_name', '')} {row.get('artist_name', '')} {row.get('genre', '')}"
                )

        if not liked_docs:
            for row in user_context['listening'][:20]:
                liked_docs.append(
                    f"{row.get('track_name', '')} {row.get('artist_name', '')} {row.get('genre', '')}"
                )

        if not liked_docs:
            liked_docs = docs[: min(10, len(docs))]

        profile_doc = ' '.join(liked_docs)
        profile_vec = vectorizer.transform([profile_doc])
        similarity = cosine_similarity(profile_vec, matrix)[0]
        return {track['track_id']: float(score) for track, score in zip(candidates, similarity)}

    def _listening_pattern_score(self, user_context: dict[str, Any], track: dict[str, Any]) -> float:
        listening = user_context['listening']
        if not listening:
            return 0.0

        genre = (track.get('genre') or '').lower()
        artist = (track.get('artist_name') or '').lower()

        score = 0.0
        for row in listening[:120]:
            historical_genre = str(row.get('genre', '')).lower()
            historical_artist = str(row.get('artist_name', '')).lower()
            if genre and historical_genre and genre == historical_genre:
                score += 1.0
            if artist and historical_artist and artist == historical_artist:
                score += 1.3
        return min(score / 32.0, 1.0)

    async def generate_recommendations(
        self,
        db: AsyncIOMotorDatabase,
        user_id: str,
        emotion: str,
        confidence: float,
        limit: int,
    ) -> list[dict[str, Any]]:
        user_context = await self._get_user_context(db, user_id)
        language = self._normalize_language(user_context.get('user_language'))
        terms = self._derive_language_terms(user_context, language)
        candidates = await self._fetch_candidates(terms=terms, limit=limit, language=language)

        if not candidates:
            fallback_terms = LANGUAGE_PROFILES[language].get('seed_terms', [])[:3]
            fallback_tracks = await self._fetch_candidates(
                terms=fallback_terms or [f"{LANGUAGE_PROFILES[language]['label']} songs"],
                limit=limit,
                language=language,
            )
            ranked_fallback = [
                {
                    **track,
                    'score': 0.12,
                    'reasons': ['recommendation_reason_language', 'recommendation_reason_fallback'],
                }
                for track in fallback_tracks[:limit]
            ]
            if ranked_fallback:
                await db.recommendations.insert_one(
                    {
                        'user_id': user_id,
                        'emotion': emotion,
                        'confidence': confidence,
                        'language': language,
                        'terms': terms + fallback_terms,
                        'tracks': ranked_fallback,
                        'generated_at': datetime.now(UTC),
                    }
                )
            return ranked_fallback

        candidate_ids = [str(item['track_id']) for item in candidates]
        collab_scores = await self._collaborative_scores(db, user_id, candidate_ids)
        content_scores = self._content_scores(candidates, user_context)

        ranked: list[dict[str, Any]] = []
        for track in candidates:
            track_id = str(track['track_id'])
            language_score = self._language_match_score(track, language)
            content_score = content_scores.get(track_id, 0.0)
            collab_score = collab_scores.get(track_id, 0.0) / 5.0
            pattern_score = self._listening_pattern_score(user_context, track)
            preview_score = 0.05 if track.get('preview_url') else 0.0

            final_score = (
                (0.45 * language_score)
                + (0.25 * content_score)
                + (0.20 * collab_score)
                + (0.10 * pattern_score)
                + preview_score
            )

            reasons = ['recommendation_reason_language']
            if content_score > 0.22:
                reasons.append('recommendation_reason_profile')
            if collab_score > 0.3:
                reasons.append('recommendation_reason_similar_users')
            if preview_score > 0:
                reasons.append('recommendation_reason_preview')

            ranked.append(
                {
                    **track,
                    'score': float(final_score),
                    'reasons': reasons[:3],
                }
            )

        ranked.sort(key=lambda row: row['score'], reverse=True)
        top_ranked = ranked[:limit]

        await db.recommendations.insert_one(
            {
                'user_id': user_id,
                'emotion': emotion,
                'confidence': confidence,
                'language': language,
                'terms': terms,
                'tracks': top_ranked,
                'generated_at': datetime.now(UTC),
            }
        )

        return top_ranked

    async def attach_feedback_metadata(self, db: AsyncIOMotorDatabase, user_id: str, payload: dict[str, Any]) -> None:
        track_id = payload['track_id']
        recommendation = await db.recommendations.find_one(
            {'user_id': user_id, 'tracks.track_id': track_id},
            sort=[('generated_at', -1)],
        )
        if recommendation is None:
            return

        matched_track = next(
            (track for track in recommendation.get('tracks', []) if track.get('track_id') == track_id),
            None,
        )
        if matched_track:
            payload['genre'] = matched_track.get('genre')
            payload['artist_name'] = matched_track.get('artist_name')
            payload['track_name'] = matched_track.get('track_name')

    async def latest_user_emotion(self, db: AsyncIOMotorDatabase, user_id: str) -> tuple[str, float]:
        doc = await db.emotion_history.find_one({'user_id': user_id}, sort=[('timestamp', -1)])
        if not doc:
            return 'neutral', 0.5
        return str(doc.get('emotion', 'neutral')), float(doc.get('confidence', 0.5))


hybrid_recommender = HybridRecommender()
