import type { ReactElement } from 'react'
import { Navigate } from 'react-router-dom'

import { useAuth } from '../context/AuthContext'
import { useLanguage } from '../context/LanguageContext'

export function ProtectedRoute({ children }: { children: ReactElement }) {
  const { user, loading } = useAuth()
  const { t } = useLanguage()

  if (loading) {
    return (
      <div className="grid min-h-screen place-items-center bg-slate-950 text-white">
        <div className="animate-pulse rounded-xl border border-cyan-400/30 bg-slate-900/70 px-6 py-4 text-sm">
          {t('authenticating_session')}
        </div>
      </div>
    )
  }

  if (!user) {
    return <Navigate to="/login" replace />
  }

  return children
}
