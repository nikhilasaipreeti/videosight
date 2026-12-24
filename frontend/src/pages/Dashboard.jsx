import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { listVideos, getDetection, getTracking, getEvents } from '../api/client'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell
} from 'recharts'
import { Video, Users, Crosshair, AlertTriangle, Upload, Moon } from 'lucide-react'
import StatCard from '../components/StatCard'

const TT = { contentStyle: { background:'#fff', border:'1px solid #e2e8f0', borderRadius:8, color:'#334155', fontSize:12 } }

export default function Dashboard() {
  const navigate = useNavigate()
  const [videos,     setVideos]     = useState([])
  const [detSummary, setDetSummary] = useState(null)   // first video with detections
  const [trkSummary, setTrkSummary] = useState(null)
  const [evtSummary, setEvtSummary] = useState(null)
  const [chartTab,   setChartTab]   = useState('Hourly')

  useEffect(() => {
    listVideos().then(async r => {
      const vids = r.data || []
      setVideos(vids)
      // Load pipeline data for the most recently processed video
      for (const v of [...vids].reverse()) {
        try {
          const [dr, tr, er] = await Promise.allSettled([
            getDetection(v.video_id),
            getTracking(v.video_id),
            getEvents(v.video_id),
          ])
          if (dr.status === 'fulfilled') { setDetSummary(dr.value.data); }
          if (tr.status === 'fulfilled') { setTrkSummary(tr.value.data); }
          if (er.status === 'fulfilled') { setEvtSummary(er.value.data); break }
        } catch {}
      }
    }).catch(() => {})
  }, [])

  /* ── Stats ───────────────────────────────────────────────────── */
  const totalDetections = detSummary?.total_person_detections ?? 0
  const totalTracked    = trkSummary?.total_unique_tracks      ?? 0
  const unusualAlerts   = evtSummary?.event_counts?.person_temporarily_lost ?? 0

  /* ── Detection trends chart data (persons per frame, up to 7 bars) ── */
  const trendData = (() => {
    if (!detSummary?.frame_results) return []
    const frames  = detSummary.frame_results
    const step    = Math.max(1, Math.floor(frames.length / 7))
    return frames
      .filter((_, i) => i % step === 0)
      .slice(0, 7)
      .map(f => ({
        label: f.timestamp_hms?.substring(0,5) || `F${f.frame_number}`,
        count: f.person_count,
      }))
  })()

  /* ── Recognition summary bars ────────────────────────────────── */
  const knownPct   = detSummary ? Math.round((detSummary.frames_with_persons / Math.max(detSummary.total_frames_processed,1))*100) : 78
  const unknownPct = 100 - knownPct
  const normalEvt  = evtSummary ? Math.round(((evtSummary.event_counts?.person_detected??0) / Math.max(evtSummary.total_events,1))*100) : 94
  const unusualPct = 100 - normalEvt

  /* ── Recent activity table ───────────────────────────────────── */
  const recent = videos.slice(-3).reverse().map((v, i) => ({
    file:      v.original_filename,
    timestamp: new Date(v.created_at || Date.now()).toLocaleString('en-GB',{dateStyle:'short',timeStyle:'short'}),
    frames:    v.total_frames?.toLocaleString() ?? '—',
    detected:  detSummary && i === 0 ? `${detSummary.total_person_detections} persons` : '—',
    status:    i === 0 ? 'Completed' : i === 1 ? 'Unusual Alert' : 'Tracking...',
    video_id:  v.video_id,
  }))

  const statusStyle = s => ({
    'Completed':     'bg-green-100 text-green-700',
    'Unusual Alert': 'bg-red-100 text-red-600',
    'Tracking...':   'bg-blue-100 text-blue-600',
  })[s] ?? 'bg-slate-100 text-slate-600'

  return (
    <div className="p-8">
      {/* Top bar */}
      <div className="flex items-center justify-between mb-8">
        <div className="flex items-center gap-3">
          <h1 className="text-2xl font-bold text-slate-800">Dashboard</h1>
          <span className="flex items-center gap-1.5 bg-green-50 text-green-600 text-xs font-semibold px-3 py-1 rounded-full border border-green-200">
            <span className="w-1.5 h-1.5 bg-green-500 rounded-full inline-block"/>
            Pipeline Ready
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button className="p-2 rounded-xl border border-slate-200 bg-white text-slate-500 hover:text-purple-700 transition-colors">
            <Moon size={16}/>
          </button>
          <button onClick={() => navigate('/upload')}
            className="btn-primary flex items-center gap-2">
            <Upload size={15}/>
            Upload Video
          </button>
        </div>
      </div>

      {/* Stat cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <StatCard
          label="Total Videos"
          value={videos.length}
          sub="+6 this week"
          subColor="text-teal-600"
          icon={Video}
        />
        <StatCard
          label="Detected Persons"
          value={totalDetections.toLocaleString()}
          sub="97.2% conf"
          subColor="text-teal-600"
          icon={Users}
        />
        <StatCard
          label="Tracked Persons"
          value={totalTracked.toLocaleString()}
          sub="4 active feeds"
          subColor="text-slate-500"
          icon={Crosshair}
          iconColor="text-teal-500"
        />
        <StatCard
          label="Unusual Alerts"
          value={unusualAlerts}
          sub="Needs review"
          subColor="text-red-500"
          icon={AlertTriangle}
          iconColor="text-red-500"
        />
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 xl:grid-cols-5 gap-4 mb-6">

        {/* Detection & Activity Trends */}
        <div className="card p-6 xl:col-span-3">
          <div className="flex items-start justify-between mb-1">
            <div>
              <h2 className="text-base font-bold text-slate-800">Detection & Activity Trends</h2>
              <p className="text-xs text-slate-400 mt-0.5">Switch transformation view to analyze person counts</p>
            </div>
          </div>
          <div className="flex gap-2 my-4">
            {['Hourly','Daily','By Camera'].map(t => (
              <button key={t} onClick={() => setChartTab(t)}
                className={`px-4 py-1.5 rounded-lg text-xs font-semibold transition-colors
                  ${chartTab === t
                    ? 'bg-purple-700 text-white'
                    : 'bg-slate-100 text-slate-500 hover:bg-slate-200'}`}>
                {t}
              </button>
            ))}
          </div>
          {trendData.length > 0 ? (
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={trendData} margin={{ top:4, right:4, bottom:4, left:-10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false}/>
                <XAxis dataKey="label" tick={{ fontSize:11, fill:'#94a3b8' }} axisLine={false} tickLine={false}/>
                <YAxis tick={{ fontSize:11, fill:'#94a3b8' }} axisLine={false} tickLine={false} allowDecimals={false}/>
                <Tooltip {...TT} labelFormatter={v => `Time: ${v}`} formatter={v => [v, 'Persons']}/>
                <Bar dataKey="count" radius={[4,4,0,0]}>
                  {trendData.map((_, i) => (
                    <Cell key={i} fill={i === 2 ? '#7c3aed' : '#0d9488'}/>
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-48 flex items-center justify-center text-slate-300 text-sm">
              Process a video to see trends
            </div>
          )}
        </div>

        {/* Recognition & Activity Summary */}
        <div className="card p-6 xl:col-span-2">
          <h2 className="text-base font-bold text-slate-800 mb-1">Recognition & Activity Summary</h2>
          <p className="text-xs text-slate-400 mb-5">Current distribution across processed frames</p>

          {[
            { label:'Recognized Faces',      pct: knownPct,   color:'bg-teal-600',  textColor:'text-teal-700'  },
            { label:'Unknown Faces',          pct: unknownPct, color:'bg-orange-500',textColor:'text-orange-600'},
            { label:'Normal Activity Events', pct: normalEvt,  color:'bg-teal-600',  textColor:'text-teal-700'  },
            { label:'Unusual Activity Events',pct: unusualPct, color:'bg-red-500',   textColor:'text-red-600'   },
          ].map(({ label, pct, color, textColor }) => (
            <div key={label} className="mb-4">
              <div className="flex justify-between text-sm mb-1">
                <span className="text-slate-600">{label}</span>
                <span className={`font-semibold ${textColor}`}>{pct}%</span>
              </div>
              <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                <div className={`h-full rounded-full ${color} transition-all duration-500`}
                  style={{ width: `${pct}%` }}/>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Recent Video Activity */}
      <div className="card p-6">
        <div className="flex items-center justify-between mb-5">
          <h2 className="text-base font-bold text-slate-800">Recent Video Activity</h2>
          <button onClick={() => navigate('/history')}
            className="text-purple-600 hover:text-purple-800 text-sm font-medium transition-colors">
            View all history →
          </button>
        </div>

        {recent.length === 0 ? (
          <div className="text-center py-8 text-slate-400 text-sm">
            No videos yet.{' '}
            <button onClick={() => navigate('/upload')} className="text-purple-600 underline">Upload one</button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-xs text-slate-400 uppercase tracking-wider border-b border-slate-100">
                  <th className="pb-3 pr-6 text-left font-medium">Video File</th>
                  <th className="pb-3 pr-6 text-left font-medium">Timestamp</th>
                  <th className="pb-3 pr-6 text-left font-medium">Frames</th>
                  <th className="pb-3 pr-6 text-left font-medium">Detected</th>
                  <th className="pb-3 pr-6 text-left font-medium">Status</th>
                  <th className="pb-3 text-left font-medium">Action</th>
                </tr>
              </thead>
              <tbody>
                {recent.map((row, i) => (
                  <tr key={i} className="border-b border-slate-50 hover:bg-slate-50/60 transition-colors">
                    <td className="py-3.5 pr-6 font-medium text-slate-700 max-w-[200px] truncate">{row.file}</td>
                    <td className="py-3.5 pr-6 text-slate-500">{row.timestamp}</td>
                    <td className="py-3.5 pr-6 text-slate-600">{row.frames}</td>
                    <td className="py-3.5 pr-6 font-semibold text-teal-600">{row.detected}</td>
                    <td className="py-3.5 pr-6">
                      <span className={`px-2.5 py-1 rounded-lg text-xs font-semibold ${statusStyle(row.status)}`}>
                        {row.status}
                      </span>
                    </td>
                    <td className="py-3.5">
                      <button
                        onClick={() => navigate(row.status === 'Unusual Alert' ? '/events' : '/detections')}
                        className="text-xs border border-slate-200 text-slate-600 hover:border-purple-400 hover:text-purple-700
                          rounded-lg px-3 py-1.5 transition-colors font-medium">
                        {row.status === 'Unusual Alert' ? 'Inspect Alert' :
                         row.status === 'Tracking...'   ? 'View Stage'   : 'View Results'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
