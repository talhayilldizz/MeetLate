import {
  HashRouter,
  Routes,
  Route,
  Navigate,
} from "react-router-dom";

import AppLayout from "./layouts/AppLayout";

import Dashboard from "./pages/dashboard/Dashboard";
import Meetings from "./pages/meetings/Meetings";
import Transcripts from "./pages/transcripts/Transcripts";
import Reports from "./pages/reports/Reports";
import Settings from "./pages/settings/Settings";


export default function App() {

  return (

    <HashRouter>

      <Routes>

        <Route path="/" element={<AppLayout />}>

          {/* Dashboard */}
          <Route
            index
            element={<Dashboard />}
          />

          {/* Meetings */}
          <Route
            path="meetings"
            element={<Meetings />}
          />

          {/* Transcripts */}
          <Route
            path="transcripts"
            element={<Transcripts />}
          />

          {/* Reports */}
          <Route
            path="reports"
            element={<Reports />}
          />

          {/* AI Assistant */}
          <Route
            path="assistant"
            element={
              <div>
                <h1>AI Assistant</h1>
                <p>Coming soon.</p>
              </div>
            }
          />

          {/* Model Management */}
          <Route
            path="models"
            element={
              <div>
                <h1>Models</h1>
                <p>Coming soon.</p>
              </div>
            }
          />

          {/* Settings */}
          <Route
            path="settings"
            element={<Settings />}
          />

          {/* Invalid routes */}
          <Route
            path="*"
            element={<Navigate to="/" replace />}
          />

        </Route>

      </Routes>

    </HashRouter>

  );

}