import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import toast from 'react-hot-toast'

import { useLanguage } from '../context/LanguageContext'
import { api } from '../services/api'
import type { Recommendation } from '../types'

export function RecommendationsPage() {
  const { t } = useLanguage()
  const [recommendations, setRecommendations] = useState<Recommendation[]>([])
  const [loading, setLoading] = useState(false)
  const [ratingByTrack, setRatingByTrack] = useState<Record<string, number>>({})

  const loadRecommendations = async () => {
    setLoading(true)
    try {
      const response = await api.post<Recommendation[]>('/recommendations/generate', { limit: 20 })
      setRecommendations(response.data)
    } catch {
      toast.error(t('failed_fetch_recommendations_toast'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadRecommendations()
  }, [])

  const submitRating = async (track: Recommendation) => {
    const rating = ratingByTrack[track.track_id]
    if (!rating) {
      toast.error(t('choose_rating_first_toast'))
      return
    }

    try {
      await api.post('/feedback/submit', {
        track_id: track.track_id,
        rating,
      })
      toast.success(t('feedback_saved_toast'))
    } catch {
      toast.error(t('could_not_save_feedback_toast'))
    }
  }

  const logListening = async (track: Recommendation, completed = false) => {
    try {
      await api.post('/recommendations/listen', {
        track_id: track.track_id,
        track_name: track.track_name,
        artist_name: track.artist_name,
        genre: track.genre,
        duration_sec: 30,
        completed,
      })
    } catch {
      // telemetry failure should not block playback
    }
  }

  return (
    <div className="space-y-6">
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} className="card">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="section-title">{t('adaptive_music_recommendations')}</h2>
            <p className="section-subtitle mt-1">{t('recommendations_subtitle_language_only')}</p>
          </div>
          <button
            onClick={loadRecommendations}
            disabled={loading}
            className="rounded-xl bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-cyan-300 disabled:opacity-70"
          >
            {loading ? t('refreshing') : t('refresh_list')}
          </button>
        </div>
      </motion.div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {recommendations.map((track, index) => (
          <motion.article
            key={track.track_id}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.02 }}
            className="card"
          >
            {track.artwork_url ? (
              <img src={track.artwork_url} alt={track.track_name} className="h-44 w-full rounded-xl object-cover" />
            ) : null}
            <h3 className="mt-3 font-heading text-lg text-cyan-100">{track.track_name}</h3>
            <p className="text-sm text-slate-300">{track.artist_name}</p>
            <p className="text-xs text-slate-400">{track.genre ?? t('unknown_genre')}</p>

            {track.preview_url ? (
              <audio
                controls
                className="mt-3 w-full"
                onPlay={() => logListening(track, false)}
                onEnded={() => logListening(track, true)}
              >
                <source src={track.preview_url} type="audio/mp4" />
              </audio>
            ) : (
              <p className="mt-3 text-xs text-amber-300">{t('preview_unavailable_song')}</p>
            )}

            <p className="mt-2 text-xs text-cyan-300">{t('ranking_score', { value: (track.score * 100).toFixed(1) })}</p>

            <div className="mt-3 flex items-center gap-2">
              {[1, 2, 3, 4, 5].map((value) => (
                <button
                  key={value}
                  onClick={() => setRatingByTrack((prev) => ({ ...prev, [track.track_id]: value }))}
                  className={`rounded-md px-2 py-1 text-xs ${
                    ratingByTrack[track.track_id] === value
                      ? 'bg-amber-300 text-slate-900'
                      : 'bg-slate-800 text-slate-200 hover:bg-slate-700'
                  }`}
                >
                  {value}
                </button>
              ))}
              <button
                onClick={() => submitRating(track)}
                className="ml-auto rounded-lg border border-cyan-300/40 px-3 py-1 text-xs text-cyan-100 hover:bg-cyan-500/15"
              >
                {t('save_rating')}
              </button>
            </div>
          </motion.article>
        ))}
        {recommendations.length === 0 ? <p className="text-sm text-slate-400">{t('no_recommendations_yet')}</p> : null}
      </div>
    </div>
  )
}
