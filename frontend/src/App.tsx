import {
  HashRouter,
  Routes,
  Route,
  Navigate,
} from 'react-router-dom'

import AppLayout from './layouts/AppLayout'

import Dashboard from './pages/dashboard/Dashboard'
import Meetings from './pages/meetings/Meetings'
import Transcripts from './pages/transcripts/Transcripts'
import Settings from './pages/settings/Settings'

interface PageProps {
  title: string
  description: string
}

function Page({ title, description }: PageProps) {
  return (
    <div className="page-header">
      <h2>{title}</h2>
      <p>{description}</p>
    </div>
  )
}

export default function App() {
  return (
    <HashRouter>
      <Routes>

        <Route element={<AppLayout />}>

          <Route
            index
            element={<Dashboard />}
          />

          <Route
            path="meetings"
            element={<Meetings />}
          />

          <Route
            path="transcripts"
            element={<Transcripts />}
          />

          <Route
            path="reports"
            element={
              <Page
                title="Reports"
                description="View your AI-generated meeting reports."
              />
            }
          />

          <Route
            path="assistant"
            element={
              <Page
                title="AI Assistant"
                description="Chat with your meeting history."
              />
            }
          />

          <Route
            path="models"
            element={
              <Page
                title="Models"
                description="Manage your local AI models."
              />
            }
          />

          <Route
            path="settings"
            element={<Settings />}
          />

          <Route
            path="*"
            element={<Navigate to="/" replace />}
          />

        </Route>

      </Routes>
    </HashRouter>
  )
}