from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import random
import re
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Any

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.config import get_settings

os.environ.setdefault('TRANSFORMERS_NO_TF', '1')
os.environ.setdefault('USE_TF', '0')
os.environ.setdefault('USE_FLAX', '0')
os.environ.setdefault('TF_CPP_MIN_LOG_LEVEL', '2')

logger = logging.getLogger(__name__)

RETRYABLE_STATUS_CODES = {408, 425, 429, 500, 502, 503, 504}
QUOTE_MIN_WORDS = 8
QUOTE_MAX_WORDS = 24
SUPPORTED_LANGUAGES = {'en', 'hi', 'te'}
LANGUAGE_LABELS = {
    'en': 'English',
    'hi': 'Hindi',
    'te': 'Telugu',
}


class InsightService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._local_generator = None
        self._local_generator_error: str | None = None
        self._lock = Lock()
        self._openai_max_retries = 3

    @staticmethod
    def _normalize_language(raw: str | None) -> str:
        value = str(raw or 'en').lower().strip()
        if value in SUPPORTED_LANGUAGES:
            return value
        return 'en'

    def _language_name(self, language: str) -> str:
        return LANGUAGE_LABELS.get(language, 'English')

    def _emotion_summary(self, history: list[dict[str, Any]]) -> dict[str, Any]:
        counts: dict[str, int] = {}
        confidence_sum: dict[str, float] = {}
        for row in history:
            emotion = str(row.get('emotion', 'neutral'))
            counts[emotion] = counts.get(emotion, 0) + 1
            confidence_sum[emotion] = confidence_sum.get(emotion, 0.0) + float(row.get('confidence', 0.0))

        total = sum(counts.values())
        dominant = max(counts, key=counts.get) if counts else 'neutral'
        averaged = {
            emotion: (confidence_sum[emotion] / count if count else 0.0)
            for emotion, count in counts.items()
        }
        return {
            'total_samples': total,
            'dominant_emotion': dominant,
            'counts': counts,
            'avg_confidence': averaged,
        }

    async def _load_local_generator(self):
        with self._lock:
            if self._local_generator is not None:
                return self._local_generator

            if self._local_generator_error is not None:
                raise RuntimeError(self._local_generator_error)

            try:
                from transformers import pipeline

                self._local_generator = pipeline(
                    'text2text-generation',
                    model=self.settings.local_llm_model,
                    tokenizer=self.settings.local_llm_model,
                    framework='pt',
                    device=-1,
                )
            except Exception as exc:
                self._local_generator_error = f'Local model unavailable: {exc}'
                raise RuntimeError(self._local_generator_error) from exc
        return self._local_generator

    def _prompt(self, summary: dict[str, Any], recent_tracks: list[dict[str, Any]], language: str) -> str:
        normalized_tracks: list[dict[str, Any]] = []
        for row in recent_tracks[:15]:
            normalized: dict[str, Any] = {}
            for key, value in row.items():
                if isinstance(value, (str, int, float, bool)) or value is None:
                    normalized[key] = value
                elif isinstance(value, datetime):
                    normalized[key] = value.isoformat()
                else:
                    normalized[key] = str(value)
            normalized_tracks.append(normalized)

        return (
            'You are an emotional intelligence assistant for music therapy. '
            'Generate a concise, practical analysis with 4 sections: '
            '1) Emotional trend analysis, 2) Psychological insight, '
            '3) Mental wellness suggestions, 4) Personalized music advice. '
            f'Emotion summary: {json.dumps(summary)}. '
            f'Recent listening sample: {json.dumps(normalized_tracks)}. '
            'Focus on behavioral patterns and non-clinical supportive guidance. '
            f'Write the complete response in {self._language_name(language)}.'
        )

    def _quote_prompt(self, context: dict[str, Any], language: str) -> str:
        mood = context['mood']
        confidence = context['confidence']
        volatility = context['volatility']
        secondary = context['secondary_mood']
        sample_count = context['sample_count']
        top_genres = ', '.join(context.get('top_genres', [])) or 'mixed genres'
        completion_rate = context.get('completion_rate', 0.0)

        tone = 'steady and reassuring' if volatility < 0.35 else 'adaptive and grounding'
        return (
            'You write original one-line motivational quotes for a music emotion dashboard. '
            f'Primary mood: {mood}. Secondary mood: {secondary}. '
            f'Confidence: {confidence:.2f}. Volatility: {volatility:.2f}. '
            f'Recent sample size: {sample_count}. Top genres: {top_genres}. '
            f'Completion rate: {completion_rate:.1f}%. '
            f'Tone: {tone}. '
            'Constraints: exactly one sentence, 10-20 words, mention music metaphorically, '
            'no hashtags, no lists, no therapy disclaimers, no role-play text. '
            f'Write only in {self._language_name(language)}.'
        )

    async def _generate_with_openai(
        self,
        prompt: str,
        *,
        temperature: float = 0.7,
        max_output_tokens: int = 550,
    ) -> str:
        headers = {
            'Authorization': f'Bearer {self.settings.openai_api_key}',
            'Content-Type': 'application/json',
        }
        payload = {
            'model': self.settings.openai_model,
            'input': prompt,
            'temperature': temperature,
            'max_output_tokens': max_output_tokens,
        }

        last_error: Exception | None = None
        for attempt in range(self._openai_max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=45.0) as client:
                    response = await client.post('https://api.openai.com/v1/responses', headers=headers, json=payload)

                if response.status_code in RETRYABLE_STATUS_CODES and attempt < self._openai_max_retries:
                    delay = (0.6 * (2**attempt)) + random.uniform(0.0, 0.35)
                    await asyncio.sleep(delay)
                    continue

                response.raise_for_status()
                body = response.json()

                text = body.get('output_text')
                if isinstance(text, str) and text.strip():
                    return text.strip()

                output = body.get('output', [])
                chunks: list[str] = []
                for block in output:
                    for content in block.get('content', []):
                        if content.get('type') == 'output_text':
                            chunks.append(content.get('text', ''))
                return '\n'.join(chunks).strip()
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                last_error = exc
                status_code = getattr(getattr(exc, 'response', None), 'status_code', None)
                retryable = (
                    isinstance(exc, (httpx.TimeoutException, httpx.TransportError))
                    or status_code in RETRYABLE_STATUS_CODES
                )
                if retryable and attempt < self._openai_max_retries:
                    delay = (0.6 * (2**attempt)) + random.uniform(0.0, 0.35)
                    await asyncio.sleep(delay)
                    continue
                raise

        if last_error:
            raise RuntimeError(f'OpenAI request failed after retries: {last_error}') from last_error
        return ''

    async def _generate_with_local_model(
        self,
        prompt: str,
        *,
        max_new_tokens: int = 240,
        temperature: float = 0.75,
        do_sample: bool = True,
    ) -> str:
        generator = await self._load_local_generator()

        def run_generation() -> str:
            try:
                kwargs: dict[str, Any] = {
                    'max_new_tokens': max_new_tokens,
                    'truncation': True,
                    'do_sample': do_sample,
                }
                if do_sample:
                    kwargs['top_p'] = 0.92
                    kwargs['temperature'] = temperature

                outputs = generator(prompt, **kwargs)
                return outputs[0]['generated_text'].strip()
            except Exception:
                short_prompt = prompt[:1200]
                outputs = generator(
                    short_prompt,
                    max_new_tokens=max(100, min(max_new_tokens, 180)),
                    truncation=True,
                    do_sample=False,
                )
                return outputs[0]['generated_text'].strip()

        return await asyncio.to_thread(run_generation)

    @staticmethod
    def _sanitize_quote(text: str) -> str:
        cleaned = ' '.join(text.replace('\n', ' ').split()).strip()
        cleaned = cleaned.strip('"').strip("'").strip('`').strip()
        cleaned = re.sub(r'^(quote|mood quote)\s*[:\-]\s*', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'^(one line|single sentence)\s*[:\-]\s*', '', cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r'^\d+\.\s*', '', cleaned)
        cleaned = re.sub(r'^[-*]\s*', '', cleaned)
        words = cleaned.split()
        if len(words) > QUOTE_MAX_WORDS:
            cleaned = ' '.join(words[:QUOTE_MAX_WORDS]).strip()
        if len(cleaned) > 220:
            cleaned = cleaned[:220].rsplit(' ', 1)[0].strip()
        if cleaned and cleaned[-1] not in {'.', '!', '?'}:
            cleaned = f'{cleaned}.'
        return cleaned

    def _quote_quality_score(self, quote: str, context: dict[str, Any]) -> int:
        if not quote:
            return -100

        score = 0
        lower = quote.lower()
        words = [word.strip('.,!?;:') for word in quote.split() if word.strip()]
        word_count = len(words)

        if QUOTE_MIN_WORDS <= word_count <= QUOTE_MAX_WORDS:
            score += 4
        elif 6 <= word_count <= 28:
            score += 1
        else:
            score -= 4

        forbidden_markers = [
            'as an ai',
            'i cannot',
            "i can't",
            'disclaimer',
            'quote:',
            'role:',
            'assistant:',
            'therapy',
        ]
        if any(marker in lower for marker in forbidden_markers):
            score -= 8

        music_markers = ['music', 'rhythm', 'beat', 'melody', 'song', 'chorus']
        if any(marker in lower for marker in music_markers):
            score += 3

        action_markers = ['move', 'build', 'carry', 'rise', 'breathe', 'flow', 'focus', 'turn', 'shape']
        if any(marker in lower for marker in action_markers):
            score += 2

        mood = str(context.get('mood', '')).lower().strip()
        secondary = str(context.get('secondary_mood', '')).lower().strip()
        if mood and mood in lower:
            score += 1
        if secondary and secondary in lower:
            score += 1

        unique_ratio = len(set(word.lower() for word in words)) / max(1, word_count)
        if unique_ratio >= 0.7:
            score += 1
        else:
            score -= 2

        if len(quote) > 160:
            score -= 2
        return score

    def _best_quote_candidate(
        self,
        candidates: list[tuple[str, str]],
        context: dict[str, Any],
        language: str,
    ) -> tuple[str, str]:
        deduped: list[tuple[str, str]] = []
        seen: set[str] = set()
        for quote, model in candidates:
            key = quote.lower().strip()
            if key and key not in seen:
                deduped.append((quote, model))
                seen.add(key)

        if not deduped:
            fallback = self._generate_quote_with_rules(context, language=language)
            return fallback, 'rules-quote-v2'

        ranked = sorted(
            deduped,
            key=lambda item: self._quote_quality_score(item[0], context),
            reverse=True,
        )
        return ranked[0]

    @staticmethod
    def _percentage(count: int, total: int) -> float:
        if total <= 0:
            return 0.0
        return (count / total) * 100.0

    def _generate_with_rules(
        self,
        summary: dict[str, Any],
        recent_tracks: list[dict[str, Any]],
        language: str,
    ) -> str:
        counts = summary.get('counts', {})
        total_samples = int(summary.get('total_samples', 0) or 0)
        dominant_emotion = str(summary.get('dominant_emotion', 'neutral'))

        sorted_emotions = sorted(counts.items(), key=lambda item: item[1], reverse=True)
        top_emotion_lines = []
        for emotion, count in sorted_emotions[:3]:
            share = self._percentage(int(count), total_samples)
            if language == 'hi':
                top_emotion_lines.append(f'- {emotion}: {count} नमूने ({share:.1f}%)')
            elif language == 'te':
                top_emotion_lines.append(f'- {emotion}: {count} నమూనాలు ({share:.1f}%)')
            else:
                top_emotion_lines.append(f'- {emotion}: {count} samples ({share:.1f}%)')
        if not top_emotion_lines:
            if language == 'hi':
                top_emotion_lines.append('- अभी भावना नमूने उपलब्ध नहीं हैं। अधिक कैमरा फ्रेम कैप्चर करें।')
            elif language == 'te':
                top_emotion_lines.append('- ఇంకా భావోద్వేగ నమూనాలు లేవు. మరిన్ని కెమెరా ఫ్రేమ్‌లు క్యాప్చర్ చేయండి.')
            else:
                top_emotion_lines.append('- No emotion samples yet. Capture more camera frames for stronger insights.')

        genre_counter: Counter[str] = Counter()
        completed_count = 0
        for track in recent_tracks:
            genre = track.get('genre')
            if genre:
                genre_counter[str(genre)] += 1
            if bool(track.get('completed')):
                completed_count += 1

        if language == 'hi':
            top_genres = [f'- {genre}: {count} सुनाइयाँ' for genre, count in genre_counter.most_common(3)]
        elif language == 'te':
            top_genres = [f'- {genre}: {count} వినికిడులు' for genre, count in genre_counter.most_common(3)]
        else:
            top_genres = [f'- {genre}: {count} listens' for genre, count in genre_counter.most_common(3)]
        if not top_genres:
            if language == 'hi':
                top_genres = ['- अभी स्थिर जेनर पैटर्न नहीं मिला।']
            elif language == 'te':
                top_genres = ['- ఇంకా స్థిరమైన శైలి నమూనా కనిపించలేదు.']
            else:
                top_genres = ['- No consistent genre pattern yet.']

        total_listens = len(recent_tracks)
        completion_rate = self._percentage(completed_count, total_listens)
        confidence_map = summary.get('avg_confidence', {})
        dominant_confidence = float(confidence_map.get(dominant_emotion, 0.0))

        if language == 'hi':
            return (
                '1) भावनात्मक रुझान विश्लेषण\n'
                f'- हाल के इतिहास में प्रमुख भावना: {dominant_emotion}।\n'
                f'- प्रमुख भावना का औसत कॉन्फिडेंस: {dominant_confidence:.2f}।\n'
                + '\n'.join(top_emotion_lines)
                + '\n\n'
                + '2) मनोवैज्ञानिक अंतर्दृष्टि\n'
                + '- आपकी हाल की भावनात्मक प्रोफ़ाइल पैटर्न विश्लेषण के लिए पर्याप्त स्थिर दिखती है।\n'
                + '- रोज़ समान समय पर चेक-इन करने से वास्तविक बदलाव और शोर को अलग करना आसान होता है।\n\n'
                + '3) मानसिक कल्याण सुझाव\n'
                + '- कम ऊर्जा वाले मूड में छोटी वॉक, पानी और हल्की प्लेलिस्ट जोड़ें।\n'
                + '- ऊँची ऊर्जा वाले चरणों में छोटे शांत ब्रेक रखें ताकि थकान कम हो।\n'
                + '- यह सहायक मार्गदर्शन है, चिकित्सा निदान नहीं।\n\n'
                + '4) व्यक्तिगत संगीत सलाह\n'
                + f'- हाल की पूर्णता दर: {completion_rate:.1f}% ({total_listens} प्ले)।\n'
                + '\n'.join(top_genres)
                + '\n- बार-बार आने वाली प्रत्येक भावना के लिए अलग प्लेलिस्ट बनाएं और उसे साप्ताहिक रोटेट करें।'
            )

        if language == 'te':
            return (
                '1) భావోద్వేగ ధోరణి విశ్లేషణ\n'
                f'- ఇటీవలి చరిత్రలో ప్రధాన భావోద్వేగం: {dominant_emotion}.\n'
                f'- ఆ భావోద్వేగానికి సగటు నమ్మకం: {dominant_confidence:.2f}.\n'
                + '\n'.join(top_emotion_lines)
                + '\n\n'
                + '2) మానసిక అవగాహన\n'
                + '- మీ తాజా భావోద్వేగ నమూనా విశ్లేషణకు సరిపడా స్థిరంగా కనిపిస్తోంది.\n'
                + '- ప్రతి రోజు ఒకే సమయానికి చెక్-ఇన్ చేస్తే నిజమైన మార్పులు స్పష్టంగా తెలుస్తాయి.\n\n'
                + '3) మానసిక ఆరోగ్య సూచనలు\n'
                + '- తక్కువ శక్తి ఉన్నప్పుడు చిన్న నడక, నీరు, ప్రశాంత ప్లేలిస్ట్ ఉపయోగించండి.\n'
                + '- అధిక శక్తి దశల్లో చిన్న విశ్రాంతి విరామాలు పెట్టండి.\n'
                + '- ఇది సహాయక సూచన మాత్రమే, వైద్య నిర్ధారణ కాదు.\n\n'
                + '4) వ్యక్తిగత సంగీత సూచనలు\n'
                + f'- ఇటీవలి పూర్తి వినికిడి రేటు: {completion_rate:.1f}% ({total_listens} ప్లేలు).\n'
                + '\n'.join(top_genres)
                + '\n- తరచుగా వచ్చే ప్రతి భావోద్వేగానికి వేర్వేరు ప్లేలిస్టులు తయారు చేసి వారానికి ఒకసారి మార్చండి.'
            )

        return (
            '1) Emotional trend analysis\n'
            f'- Dominant emotion in recent history: {dominant_emotion}.\n'
            f'- Average confidence for dominant emotion: {dominant_confidence:.2f}.\n'
            + '\n'.join(top_emotion_lines)
            + '\n\n'
            + '2) Psychological insight\n'
            + '- Your recent emotional profile appears stable enough for pattern tracking.\n'
            + '- Use repeated check-ins at similar times each day to separate mood changes from noise.\n\n'
            + '3) Mental wellness suggestions\n'
            + '- Pair lower-energy moods with short walks, hydration, and lower-stimulus playlists.\n'
            + '- When high-energy emotions dominate, add short calming breaks to avoid emotional fatigue.\n'
            + '- This is supportive guidance, not a clinical diagnosis.\n\n'
            + '4) Personalized music advice\n'
            + f'- Recent completion rate: {completion_rate:.1f}% across {total_listens} listens.\n'
            + '\n'.join(top_genres)
            + '\n- Build one playlist per frequent emotion and rotate weekly based on skip/completion behavior.'
        )

    def _build_quote_context(self, history: list[dict[str, Any]], recent_tracks: list[dict[str, Any]]) -> dict[str, Any]:
        if not history:
            return {
                'mood': 'neutral',
                'secondary_mood': 'balanced',
                'confidence': 0.5,
                'volatility': 0.0,
                'sample_count': 0,
                'top_genres': [],
                'completion_rate': 0.0,
            }

        recent = history[-90:]
        counts: Counter[str] = Counter()
        confidence_map: defaultdict[str, list[float]] = defaultdict(list)
        transitions = 0
        previous_emotion: str | None = None

        for row in recent:
            emotion = str(row.get('emotion', 'neutral'))
            counts[emotion] += 1
            confidence_map[emotion].append(float(row.get('confidence', 0.0)))
            if previous_emotion is not None and previous_emotion != emotion:
                transitions += 1
            previous_emotion = emotion

        dominant = counts.most_common(1)[0][0]
        secondary = counts.most_common(2)[1][0] if len(counts) > 1 else 'balanced'
        dominant_confidences = confidence_map.get(dominant, [0.5])
        confidence = sum(dominant_confidences) / max(1, len(dominant_confidences))
        volatility = transitions / max(1, len(recent) - 1)

        genre_counter: Counter[str] = Counter()
        completed = 0
        for row in recent_tracks:
            genre = row.get('genre')
            if genre:
                genre_counter[str(genre)] += 1
            if bool(row.get('completed')):
                completed += 1

        total_tracks = len(recent_tracks)
        completion_rate = self._percentage(completed, total_tracks)

        return {
            'mood': dominant,
            'secondary_mood': secondary,
            'confidence': confidence,
            'volatility': volatility,
            'sample_count': len(recent),
            'top_genres': [genre for genre, _ in genre_counter.most_common(2)],
            'completion_rate': completion_rate,
        }

    def _generate_quote_with_rules(self, context: dict[str, Any], language: str) -> str:
        mood = str(context['mood'])
        secondary = str(context['secondary_mood'])
        confidence = float(context['confidence'])
        volatility = float(context['volatility'])
        top_genres = context.get('top_genres', [])
        top_genre = top_genres[0] if top_genres else 'your favorite'

        if language == 'hi':
            opening_pool: dict[str, list[str]] = {
                'happy': ['खुशी को बहने दो', 'यह उजाला बनाए रखो', 'तुम्हारी ऊर्जा सच्ची है'],
                'sad': ['धीमे दिन भी आगे बढ़ते हैं', 'शांत दिल भी ठीक होते हैं', 'नरम पल भी मायने रखते हैं'],
                'neutral': ['संतुलन ही प्रगति है', 'स्थिर कदम ताकत बनते हैं', 'शांत ध्यान गति देता है'],
                'angry': ['तुम्हारी आग दिशा पा सकती है', 'मजबूत ऊर्जा आकार ले सकती है', 'सही दिशा में शक्ति ही प्रगति है'],
                'fear': ['हिम्मत छोटी सांसों से शुरू होती है', 'तुम जितना सोचते हो उससे अधिक सुरक्षित हो', 'स्थिर सांस तुम्हें संभालती है'],
                'surprise': ['नए मोड़ नए रास्ते खोलते हैं', 'अचानक बदलाव भी ताकत बन सकता है', 'परिवर्तन तुम्हारी लय बन सकता है'],
                'disgust': ['रीसेट भी एक ताकत है', 'बेहतर ऊर्जा के लिए जगह बनाओ', 'नई शुरुआत एक निर्णय से होती है'],
            }
            middle_pool = [
                f'जब {top_genre} की धुन तुम्हारी चाल से मिलती है',
                'जब तुम ऐसे गीत चुनते हो जो मन को स्थिर करें',
                'जब सांस और लय साथ चलती है',
                'जब हर ट्रैक अगले कदम को सहारा देता है',
            ]
            ending_pool = [
                'इरादे के साथ आगे बढ़ते रहो।',
                'अगली बीट तुम्हें आगे ले जाए।',
                'एक-एक गीत से गति बनाओ।',
                'हर कोरस में खुद तक लौटो।',
            ]
            adaptive_pool = [
                f'{mood} को {secondary} के साथ मिलाकर संतुलन रखो',
                f'{secondary} धुन से {mood} की तीव्रता नरम करो',
                f'{mood} चरण में {secondary} गीत संतुलन देते हैं',
            ]
            confidence_pool = [
                'जो महसूस हो रहा है उस पर भरोसा रखो',
                'इस मूड को जगह दो, पर इसमें अटको मत',
                'इस पल को अगले कदम की दिशा बनने दो',
            ]
        elif language == 'te':
            opening_pool = {
                'happy': ['ఈ ఆనందాన్ని కొనసాగించు', 'ఈ వెలుతురును నిలబెట్టు', 'నీ శక్తి నిజమైనది'],
                'sad': ['నెమ్మదైన రోజులు కూడా ముందుకు నెడతాయి', 'నిశ్శబ్ద హృదయం కూడా మానుతుంది', 'మృదువైన క్షణాలు కూడా ముఖ్యం'],
                'neutral': ['సమతుల్యతే పురోగతి', 'స్థిరమైన అడుగులు బలాన్ని ఇస్తాయి', 'శాంతమైన దృష్టి వేగాన్ని పెంచుతుంది'],
                'angry': ['నీ అగ్ని దిశను పొందగలదు', 'బలమైన శక్తి ఆకారాన్ని పొందగలదు', 'దిశలో పెట్టిన శక్తి పురోగతిగా మారుతుంది'],
                'fear': ['ధైర్యం చిన్న శ్వాసతో మొదలవుతుంది', 'ఈ క్షణం అనిపించినదాని కంటే నువ్వు సురక్షితమే', 'స్థిరమైన శ్వాస నిన్ను నిలబెడుతుంది'],
                'surprise': ['కొత్త మలుపులు కొత్త మార్గాలు తెరుస్తాయి', 'అనుకోని మార్పు కూడా ఇంధనం అవుతుంది', 'మార్పే నీ లయ కావచ్చు'],
                'disgust': ['రిసెట్ కూడా ఒక బలమే', 'మంచి శక్తికి స్థలం కల్పించు', 'కొత్త ప్రారంభం ఒక నిర్ణయంతో మొదలవుతుంది'],
            }
            middle_pool = [
                f'{top_genre} లయ నీ అడుగులకు సరిపడినప్పుడు',
                'మనసును నిలబెట్టే పాటలను ఎంచుకున్నప్పుడు',
                'శ్వాస మరియు లయ కలిసినప్పుడు',
                'ప్రతి ట్రాక్ నీ తదుపరి అడుగుకు తోడైనప్పుడు',
            ]
            ending_pool = [
                'ఉద్దేశ్యంతో ముందుకు సాగు.',
                'తదుపరి బీట్ నిన్ను ముందుకు తీసుకెళ్తుంది.',
                'ఒక్కో పాటతో వేగాన్ని నిర్మించు.',
                'ప్రతి కోరస్‌లో నిన్ను నువ్వు తిరిగి కనుగొను.',
            ]
            adaptive_pool = [
                f'{mood} ను {secondary} తో కలిపి స్థిరంగా ఉండు',
                f'{secondary} స్వరాలతో {mood} తేటతనాన్ని మృదువుగా చేయు',
                f'{mood} దశలో {secondary} ట్రాక్‌లు సమతుల్యత ఇస్తాయి',
            ]
            confidence_pool = [
                'ఇప్పుడు నువ్వు అనుభవిస్తున్న దానిపై నమ్మకం ఉంచు',
                'ఈ మూడ్‌కు స్థలం ఇవ్వు, కానీ అందులోనే ఆగిపోకు',
                'ఈ క్షణం నీ తదుపరి అడుగుకు దిశ ఇవ్వనివ్వు',
            ]
        else:
            opening_pool = {
                'happy': ['Joy grows stronger', 'Carry this brightness', 'Your energy is real'],
                'sad': ['Soft moments still move you forward', 'Even quiet hearts keep healing', 'Gentle days still count'],
                'neutral': ['Balance is progress', 'Steady steps build strength', 'Calm focus creates momentum'],
                'angry': ['Your fire can be focused', 'Strong energy can be shaped', 'Power becomes progress when directed'],
                'fear': ['Courage starts in small breaths', 'You are safer than this moment feels', 'Grounding begins with one steady breath'],
                'surprise': ['New turns can open doors', 'Unexpected moments can become fuel', 'Change can become your rhythm'],
                'disgust': ['Reset is a form of strength', 'You can clear space for better energy', 'Fresh starts begin with one decision'],
            }
            middle_pool = [
                f'when {top_genre} rhythms match your pace',
                'when you choose songs that steady your thoughts',
                'when rhythm and breath move together',
                'when each track supports your next step',
            ]
            ending_pool = [
                'keep moving with intention.',
                'let the next beat carry you.',
                'build momentum one song at a time.',
                'return to yourself with every chorus.',
            ]
            adaptive_pool = [
                f'Blend {mood} with {secondary} tones to stay grounded',
                f'Let {secondary} melodies soften the edges of {mood}',
                f'Use {secondary} tracks to balance this {mood} phase',
            ]
            confidence_pool = [
                'Trust what you feel right now',
                'Make room for this mood without staying stuck',
                'Let this moment guide your next step',
            ]

        signature = f'{mood}:{secondary}:{confidence:.2f}:{volatility:.2f}:{top_genre}'
        seed_value = int(hashlib.sha256(signature.encode('utf-8')).hexdigest(), 16)

        def choose(options: list[str], offset: int) -> str:
            return options[(seed_value + offset) % len(options)]

        opening_options = opening_pool.get(mood, opening_pool['neutral'])
        opening = choose(opening_options, 0)
        middle = choose(middle_pool, 1)
        ending = choose(ending_pool, 2)
        adaptive = choose(adaptive_pool, 3) if volatility >= 0.35 else choose(confidence_pool, 4)

        raw_quote = f'{opening} {middle}; {adaptive}, and {ending}'
        return self._sanitize_quote(raw_quote)

    async def generate_mood_quote(self, db: AsyncIOMotorDatabase, user_id: str) -> dict[str, Any]:
        user_doc = await db.users.find_one({'_id': user_id}, {'language': 1})
        language = self._normalize_language((user_doc or {}).get('language'))
        history = await db.emotion_history.find({'user_id': user_id}).sort('timestamp', 1).to_list(length=1000)
        recent_tracks = await db.listening_history.find({'user_id': user_id}).sort('played_at', -1).to_list(length=80)
        context = self._build_quote_context(history, recent_tracks)
        now = datetime.now(UTC)

        latest_quote = await db.user_mood_quotes.find_one({'user_id': user_id}, sort=[('generated_at', -1)])
        if latest_quote:
            generated_at = latest_quote.get('generated_at')
            if isinstance(generated_at, datetime):
                if generated_at.tzinfo is None:
                    generated_at = generated_at.replace(tzinfo=UTC)
                if (
                    (now - generated_at) <= timedelta(minutes=20)
                    and latest_quote.get('mood') == context['mood']
                    and self._normalize_language(latest_quote.get('language')) == language
                ):
                    return {
                        'generated_at': generated_at,
                        'model': str(latest_quote.get('model', 'cache')),
                        'mood': str(latest_quote.get('mood', context['mood'])),
                        'quote': str(latest_quote.get('quote', '')),
                    }

        prompt = self._quote_prompt(context, language=language)
        candidates: list[tuple[str, str]] = []

        if self.settings.openai_api_key:
            for temperature, max_tokens in ((0.88, 72), (0.95, 90)):
                try:
                    generated = await self._generate_with_openai(
                        prompt,
                        temperature=temperature,
                        max_output_tokens=max_tokens,
                    )
                    sanitized = self._sanitize_quote(generated)
                    if sanitized:
                        candidates.append((sanitized, self.settings.openai_model))
                except Exception as exc:
                    logger.warning('OpenAI mood quote generation attempt failed: %s', exc)

        if not candidates:
            for do_sample in (True, False):
                try:
                    generated = await self._generate_with_local_model(
                        prompt,
                        max_new_tokens=90,
                        temperature=0.82,
                        do_sample=do_sample,
                    )
                    sanitized = self._sanitize_quote(generated)
                    if sanitized:
                        candidates.append((sanitized, self.settings.local_llm_model))
                except Exception as exc:
                    logger.warning('Local mood quote generation attempt failed: %s', exc)

        candidates.append((self._generate_quote_with_rules(context, language=language), 'rules-quote-v2'))
        quote_text, model_name = self._best_quote_candidate(candidates, context, language=language)

        doc = {
            'user_id': user_id,
            'mood': context['mood'],
            'language': language,
            'context': context,
            'quote': quote_text,
            'model': model_name,
            'generated_at': now,
        }
        await db.user_mood_quotes.insert_one(doc)

        return {
            'generated_at': doc['generated_at'],
            'model': doc['model'],
            'mood': doc['mood'],
            'quote': doc['quote'],
        }

    async def generate_user_insight(self, db: AsyncIOMotorDatabase, user_id: str) -> dict[str, Any]:
        user_doc = await db.users.find_one({'_id': user_id}, {'language': 1})
        language = self._normalize_language((user_doc or {}).get('language'))
        history = await db.emotion_history.find({'user_id': user_id}).sort('timestamp', 1).to_list(length=5000)
        listening = await db.listening_history.find({'user_id': user_id}).sort('played_at', -1).to_list(length=120)

        summary = self._emotion_summary(history)
        prompt = self._prompt(summary, listening, language=language)

        model_name = 'rules-v1'
        insight_text = ''
        if self.settings.openai_api_key:
            try:
                insight_text = await self._generate_with_openai(prompt, temperature=0.7, max_output_tokens=550)
                model_name = self.settings.openai_model
            except Exception as exc:
                logger.warning('OpenAI insight generation failed; falling back to local model: %s', exc)

        if not insight_text:
            try:
                insight_text = await self._generate_with_local_model(
                    prompt,
                    max_new_tokens=240,
                    temperature=0.75,
                    do_sample=True,
                )
                model_name = self.settings.local_llm_model
            except Exception as exc:
                logger.warning('Local insight generation failed; using deterministic fallback: %s', exc)
                insight_text = self._generate_with_rules(summary, listening, language=language)
                model_name = 'rules-v1'

        if not insight_text.strip():
            insight_text = self._generate_with_rules(summary, listening, language=language)
            model_name = 'rules-v1'

        doc = {
            'user_id': user_id,
            'language': language,
            'summary': summary,
            'insight': insight_text,
            'model': model_name,
            'generated_at': datetime.now(UTC),
        }
        await db.user_insights.insert_one(doc)

        return {
            'generated_at': doc['generated_at'],
            'model': doc['model'],
            'insight': doc['insight'],
        }


insight_service = InsightService()
