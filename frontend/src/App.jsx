import { Routes, Route, NavLink, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import {
  LayoutDashboard, Upload, Play, Grid, Eye,
  Crosshair, ScanFace, Activity, BarChart2,
  History, LogOut, ChevronLeft, ChevronRight
} from 'lucide-react'

import Logo             from './components/Logo'
import Dashboard        from './pages/Dashboard'
import VideoUpload      from './pages/VideoUpload'
import VideoProcessing  from './pages/VideoProcessing'
import FramePreview     from './pages/FramePreview'
import DetectionResults from './pages/DetectionResults'
import TrackingView     from './pages/TrackingView'
import FaceRecognition  from './pages/FaceRecognition'
import EventHistory     from './pages/EventHistory'
import Analytics        from './pages/Analytics'
import VideoHistory     from './pages/VideoHistory'
import AdminLogin       from './pages/AdminLogin'

const NAV = [
  { to: '/',           label: 'Dashboard',          icon: LayoutDashboard },
  { to: '/upload',     label: 'Video Upload',        icon: Upload          },
  { to: '/process',    label: 'Video Processing',    icon: Play            },
  { to: '/detections', label: 'Person Detection',    icon: Eye             },
  { to: '/tracking',   label: 'Person Tracking',     icon: Crosshair       },
  { to: '/faces',      label: 'Face Recognition',    icon: ScanFace        },
  { to: '/events',     label: 'Activity Monitoring', icon: Activity, badge: 3 },
  { to: '/analytics',  label: 'Analytics',           icon: BarChart2       },
  { to: '/history',    label: 'Video History',       icon: History         },
]

function Sidebar({ open, setOpen }) {
  const navigate = useNavigate()
  return (
    <aside className={`${open ? 'w-64' : 'w-16'} bg-white border-r border-slate-100 flex flex-col
      transition-all duration-200 shrink-0 shadow-sm relative`}>

      {/* Logo */}
      <div className="flex items-center justify-between px-4 py-5 border-b border-slate-100">
        {open ? (
          <div className="flex items-center gap-3">
            <Logo size={36} textVisible={false}/>
            <div>
              <p className="text-sm font-extrabold text-purple-800 leading-none tracking-wide">Identity Tracker</p>
              <p className="text-xs text-slate-400 mt-0.5">Surveillance AI</p>
            </div>
          </div>
        ) : (
          <Logo size={32} textVisible={false}/>
        )}
        <button onClick={() => setOpen(!open)}
          className="text-slate-400 hover:text-purple-700 transition-colors ml-auto">
          {open ? <ChevronLeft size={18}/> : <ChevronRight size={18}/>}
        </button>
      </div>

      {/* Nav links */}
      <nav className="flex-1 py-4 space-y-0.5 overflow-y-auto px-2">
        {NAV.map(({ to, label, icon: Icon, badge }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all relative
               ${isActive
                 ? 'nav-active shadow-sm'
                 : 'text-slate-600 hover:bg-purple-50 hover:text-purple-700'}`
            }
          >
            <Icon size={18} className="shrink-0"/>
            {open && <span className="flex-1">{label}</span>}
            {open && badge && (
              <span className="bg-red-500 text-white text-xs font-bold w-5 h-5 rounded-full flex items-center justify-center">
                {badge}
              </span>
            )}
            {!open && badge && (
              <span className="absolute top-1 right-1 bg-red-500 w-2 h-2 rounded-full"/>
            )}
          </NavLink>
        ))}
      </nav>

      {/* Admin footer */}
      <div className={`border-t border-slate-100 px-3 py-4 flex items-center ${open ? 'gap-3' : 'justify-center'}`}>
        <div className="w-8 h-8 rounded-full bg-purple-700 text-white flex items-center justify-center text-xs font-bold shrink-0">
          AD
        </div>
        {open && (
          <div className="flex-1 min-w-0">
            <p className="text-sm font-semibold text-slate-700 truncate">Admin</p>
            <p className="text-xs text-slate-400">System Lead</p>
          </div>
        )}
        {open && (
          <button onClick={() => navigate('/login')}
            className="text-slate-400 hover:text-red-500 transition-colors" title="Sign out">
            <LogOut size={16}/>
          </button>
        )}
      </div>
    </aside>
  )
}

export default function App() {
  const [open, setOpen] = useState(true)

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50">
      <Sidebar open={open} setOpen={setOpen}/>

      <div className="flex-1 flex flex-col overflow-hidden">
        <main className="flex-1 overflow-y-auto">
          <Routes>
            <Route path="/"           element={<Dashboard />}        />
            <Route path="/upload"     element={<VideoUpload />}      />
            <Route path="/process"    element={<VideoProcessing />}  />
            <Route path="/frames"     element={<FramePreview />}     />
            <Route path="/detections" element={<DetectionResults />} />
            <Route path="/tracking"   element={<TrackingView />}     />
            <Route path="/faces"      element={<FaceRecognition />}  />
            <Route path="/events"     element={<EventHistory />}     />
            <Route path="/analytics"  element={<Analytics />}        />
            <Route path="/history"    element={<VideoHistory />}     />
            <Route path="/login"      element={<AdminLogin />}       />
          </Routes>
        </main>
      </div>
    </div>
  )
}
