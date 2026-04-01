import { FormEvent, useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import toast from 'react-hot-toast'

import { useLanguage } from '../context/LanguageContext'
import { api } from '../services/api'

interface FeedbackItem {
  track_id: string
  track_name?: string
  artist_name?: string
  rating: number
  emotion?: string
  comment?: string
  updated_at: string
}

export function FeedbackPage() {
  const { locale, t, translateEmotion } = useLanguage()
  const [items, setItems] = useState<FeedbackItem[]>([])
  const [loading, setLoading] = useState(true)

  const [trackId, setTrackId] = useState('')
  const [rating, setRating] = useState(4)
  const [emotion, setEmotion] = useState('')
  const [comment, setComment] = useState('')

  const fetchFeedback = async () => {
    setLoading(true)
    try {
      const response = await api.get<FeedbackItem[]>('/feedback/mine?limit=200')
      setItems(response.data)
    } catch {
      toast.error(t('could_not_load_feedback_history_toast'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchFeedback()
  }, [])

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    try {
      await api.post('/feedback/submit', {
        track_id: trackId,
        rating,
        emotion: emotion || undefined,
        comment: comment || undefined,
      })
      toast.success(t('feedback_submitted_toast'))
      setTrackId('')
      setEmotion('')
      setComment('')
      fetchFeedback()
    } catch {
      toast.error(t('failed_submit_feedback_toast'))
    }
  }

  return (
    <div className="space-y-6">
      <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="card">
        <h2 className="section-title">{t('feedback_loop_title')}</h2>
        <p className="section-subtitle mt-1">{t('feedback_loop_subtitle')}</p>

        <form onSubmit={onSubmit} className="mt-4 grid gap-3 md:grid-cols-2">
          <input
            placeholder={t('track_id_placeholder')}
            value={trackId}
            onChange={(e) => setTrackId(e.target.value)}
            required
            className="rounded-xl border border-slate-700 bg-slate-950/70 px-3 py-2 text-sm outline-none focus:border-cyan-300"
          />

          <select
            value={rating}
            onChange={(e) => setRating(Number(e.target.value))}
            className="rounded-xl border border-slate-700 bg-slate-950/70 px-3 py-2 text-sm outline-none focus:border-cyan-300"
          >
            {[1, 2, 3, 4, 5].map((value) => (
              <option key={value} value={value}>
                {t('rating_value', { value })}
              </option>
            ))}
          </select>

          <input
            placeholder={t('emotion_optional_placeholder')}
            value={emotion}
            onChange={(e) => setEmotion(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950/70 px-3 py-2 text-sm outline-none focus:border-cyan-300"
          />

          <input
            placeholder={t('comment_optional_placeholder')}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-950/70 px-3 py-2 text-sm outline-none focus:border-cyan-300"
          />

          <button className="md:col-span-2 rounded-xl bg-cyan-400 px-4 py-2 text-sm font-semibold text-slate-900 hover:bg-cyan-300">
            {t('submit_feedback')}
          </button>
        </form>
      </motion.div>

      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.08 }} className="card">
        <h3 className="font-heading text-lg text-cyan-100">{t('recent_ratings_title')}</h3>

        {loading ? <p className="mt-3 text-sm text-slate-300">{t('loading_feedback_history')}</p> : null}
        {!loading && items.length === 0 ? <p className="mt-3 text-sm text-slate-400">{t('no_feedback_submitted')}</p> : null}

        {!loading && items.length > 0 ? (
          <div className="mt-4 overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead>
                <tr className="text-left text-cyan-200">
                  <th className="pb-2 pr-3">{t('table_track')}</th>
                  <th className="pb-2 pr-3">{t('table_artist')}</th>
                  <th className="pb-2 pr-3">{t('table_rating')}</th>
                  <th className="pb-2 pr-3">{t('table_emotion')}</th>
                  <th className="pb-2 pr-3">{t('table_updated')}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={`${item.track_id}-${item.updated_at}`} className="border-t border-slate-800 text-slate-200">
                    <td className="py-2 pr-3">{item.track_name ?? item.track_id}</td>
                    <td className="py-2 pr-3">{item.artist_name ?? t('not_available')}</td>
                    <td className="py-2 pr-3">{item.rating}</td>
                    <td className="py-2 pr-3">{item.emotion ? translateEmotion(item.emotion) : '-'}</td>
                    <td className="py-2 pr-3">{new Date(item.updated_at).toLocaleString(locale)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </motion.div>
    </div>
  )
}
