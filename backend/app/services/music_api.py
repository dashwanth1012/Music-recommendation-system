from __future__ import annotations

import asyncio
import logging
import random
from typing import Any

import httpx

logger = logging.getLogger(__name__)
RETRYABLE_STATUS_CODES = {408, 425, 429, 500, 502, 503, 504}


class MusicAPIClient:
    def __init__(self) -> None:
        self.base_url = 'https://itunes.apple.com'
        self.timeout_sec = 20.0
        self.max_retries = 2

    async def search_tracks(
        self,
        term: str,
        limit: int = 40,
        country: str | None = None,
        ui_language: str | None = None,
    ) -> list[dict[str, Any]]:
        params = {
            'term': term,
            'media': 'music',
            'entity': 'song',
            'limit': limit,
        }
        if country:
            params['country'] = country.upper()
        if ui_language:
            params['lang'] = ui_language

        payload: dict[str, Any] = {'results': []}
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
                    response = await client.get(f'{self.base_url}/search', params=params)

                if response.status_code in RETRYABLE_STATUS_CODES and attempt < self.max_retries:
                    delay = (0.45 * (2**attempt)) + random.uniform(0.0, 0.25)
                    logger.warning(
                        'Music API transient status %s for term "%s" in market %s, retrying in %.2fs',
                        response.status_code,
                        term,
                        params.get('country', 'US'),
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue

                response.raise_for_status()
                payload = response.json()
                break
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                last_error = exc
                status_code = getattr(getattr(exc, 'response', None), 'status_code', None)
                retryable = (
                    isinstance(exc, (httpx.TimeoutException, httpx.TransportError))
                    or status_code in RETRYABLE_STATUS_CODES
                )
                if retryable and attempt < self.max_retries:
                    delay = (0.45 * (2**attempt)) + random.uniform(0.0, 0.25)
                    logger.warning(
                        'Music API request failed for term "%s" (attempt %s/%s), retrying in %.2fs: %s',
                        term,
                        attempt + 1,
                        self.max_retries + 1,
                        delay,
                        exc,
                    )
                    await asyncio.sleep(delay)
                    continue
                raise

        if last_error and not payload.get('results'):
            logger.warning(
                'Music API retries exhausted for term "%s" in market %s: %s',
                term,
                params.get('country', 'US'),
                last_error,
            )

        tracks: list[dict[str, Any]] = []
        for item in payload.get('results', []):
            track_id = str(item.get('trackId') or item.get('collectionId') or '')
            if not track_id:
                continue
            tracks.append(
                {
                    'track_id': track_id,
                    'track_name': item.get('trackName', ''),
                    'artist_name': item.get('artistName', ''),
                    'album_name': item.get('collectionName'),
                    'genre': item.get('primaryGenreName'),
                    'preview_url': item.get('previewUrl'),
                    'artwork_url': item.get('artworkUrl100'),
                    'track_url': item.get('trackViewUrl'),
                    'release_date': item.get('releaseDate'),
                    'source': 'itunes',
                    'market': (country or 'US').upper(),
                }
            )
        return tracks


music_api_client = MusicAPIClient()
