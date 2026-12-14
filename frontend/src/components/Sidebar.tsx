import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  Video,
  FileText,
  ClipboardList,
  Sparkles,
  BrainCircuit,
  Settings,
  ShieldCheck,
} from 'lucide-react'

import logo from '../assets/logo-meet.png'

const navigation = [
  { name: 'Overview', path: '/', icon: LayoutDashboard },
  { name: 'Meetings', path: '/meetings', icon: Video },
  { name: 'Transcripts', path: '/transcripts', icon: FileText },
  { name: 'Reports', path: '/reports', icon: ClipboardList },
  { name: 'AI Assistant', path: '/assistant', icon: Sparkles },
  { name: 'Models', path: '/models', icon: BrainCircuit },
  { name: 'Settings', path: '/settings', icon: Settings },
]

export default function Sidebar() {
  return (
    <aside className="sidebar">

      <div className="sidebar-brand">
        <img src={logo} alt="Meetlate logo" />

        <div>
          <h1>Meetlate</h1>
          <span>Local AI Translator</span>
        </div>
      </div>

      <div className="sidebar-section-label">
        WORKSPACE
      </div>

      <nav className="sidebar-navigation">
        {navigation.map(({ name, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === '/'}
            className={({ isActive }) =>
              `nav-item ${isActive ? 'active' : ''}`
            }
          >
            <Icon size={19} strokeWidth={1.8} />
            <span>{name}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar-footer">
        <div className="privacy-info">
          <ShieldCheck size={18} />

          <div>
            <strong>Local processing</strong>
            <span>Privacy by design</span>
          </div>
        </div>

        <span className="app-version">
          Meetlate v0.1.0
        </span>
      </div>

    </aside>
  )
}