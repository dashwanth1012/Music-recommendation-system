import { useEffect, useMemo, useState } from 'react'
import { motion } from 'framer-motion'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { useLanguage } from '../context/LanguageContext'
import { api } from '../services/api'
import type { AnalyticsResponse } from '../types'

const colors = ['#22d3ee', '#fb7185', '#a78bfa', '#facc15', '#34d399', '#60a5fa', '#f97316']

export function AnalyticsPage() {
  const { t, translateEmotion } = useLanguage()
  const [data, setData] = useState<AnalyticsResponse | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const load = async () => {
      setLoading(true)
      try {
        const response = await api.get<AnalyticsResponse>('/analytics/overview?days=60')
        setData(response.data)
      } catch {
        setData(null)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  const weeklySeries = useMemo(() => {
    if (!data) return []
    const grouped: Record<string, number> = {}
    data.weekly_mood_graph.forEach((row) => {
      grouped[row.week] = (grouped[row.week] ?? 0) + row.count
    })
    return Object.entries(grouped).map(([week, count]) => ({ week, count }))
  }, [data])

  const localizedEmotionMix = useMemo(() => {
    if (!data) return []
    return data.emotion_trends.map((row) => ({
      ...row,
      emotion_localized: translateEmotion(row.emotion),
    }))
  }, [data, translateEmotion])

  if (loading) {
    return <div className="card animate-pulse text-sm text-cyan-100">{t('loading_analytics')}</div>
  }

  if (!data) {
    return <div className="card text-rose-200">{t('analytics_unavailable')}</div>
  }

  return (
    <div className="space-y-6">
      <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} className="card">
        <h2 className="section-title">{t('emotion_trends_title')}</h2>
        <p className="section-subtitle mt-1">{t('emotion_trends_subtitle')}</p>

        <div className="mt-4 h-72">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={weeklySeries}>
              <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,.25)" />
              <XAxis dataKey="week" stroke="#cbd5e1" />
              <YAxis stroke="#cbd5e1" />
              <Tooltip formatter={(value: number) => [value, t('tracks_played_label')]} />
              <Line type="monotone" dataKey="count" stroke="#22d3ee" strokeWidth={3} dot={{ r: 3 }} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </motion.div>

      <div className="grid gap-6 lg:grid-cols-2">
        <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.08 }} className="card">
          <h3 className="font-heading text-lg text-cyan-100">{t('dominant_emotion_mix')}</h3>
          <div className="mt-3 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={localizedEmotionMix} dataKey="count" nameKey="emotion_localized" outerRadius={110} innerRadius={55}>
                  {localizedEmotionMix.map((entry, index) => (
                    <Cell key={entry.emotion} fill={colors[index % colors.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(value: number) => [value, t('tracks_played_label')]} />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </motion.div>

        <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.14 }} className="card">
          <h3 className="font-heading text-lg text-cyan-100">{t('rating_distribution')}</h3>
          <div className="mt-3 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.rating_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,.25)" />
                <XAxis dataKey="rating" stroke="#cbd5e1" />
                <YAxis stroke="#cbd5e1" />
                <Tooltip formatter={(value: number) => [value, t('table_rating')]} />
                <Bar dataKey="count" radius={[10, 10, 0, 0]} fill="#f472b6" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </motion.div>
      </div>
    </div>
  )
}
