import { useState } from 'react'
import {
  BarChart, Bar, LineChart, Line, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend
} from 'recharts'
import { getDetection, getTracking, getEvents, getFaces } from '../api/client'
import VideoSelector from '../components/VideoSelector'
import StatCard      from '../components/StatCard'
import Spinner       from '../components/Spinner'
import PageHeader    from '../components/PageHeader'
import { BarChart2, Users, Crosshair, Activity } from 'lucide-react'

const COLORS  = ['#0d9488','#7c3aed','#f59e0b','#ef4444','#06b6d4','#ec4899','#84cc16']
const TT      = { contentStyle:{ background:'#fff', border:'1px solid #e2e8f0', borderRadius:8, color:'#334155', fontSize:12 } }

export default function Analytics() {
  const [videoId, setVideoId] = useState('')
  const [det,  setDet]  = useState(null)
  const [trk,  setTrk]  = useState(null)
  const [evt,  setEvt]  = useState(null)
  const [face, setFace] = useState(null)
  const [loading, setLoading] = useState(false)
  const [status,  setStatus]  = useState({})

  const load = async id => {
    if (!id) return
    setLoading(true); setDet(null); setTrk(null); setEvt(null); setFace(null); setStatus({})
    const [dr, tr, er, fr] = await Promise.allSettled([getDetection(id), getTracking(id), getEvents(id), getFaces(id)])
    const s = {}
    if (dr.status === 'fulfilled') { setDet(dr.value.data);  s.det  = true }
    if (tr.status === 'fulfilled') { setTrk(tr.value.data);  s.trk  = true }
    if (er.status === 'fulfilled') { setEvt(er.value.data);  s.evt  = true }
    if (fr.status === 'fulfilled') { setFace(fr.value.data); s.face = true }
    setStatus(s); setLoading(false)
  }

  /* ── Chart data ───────────────────────────────────────────────── */
  const personsPerFrame = det?.frame_results?.map(f => ({ frame: f.frame_number, persons: f.person_count })) ?? []
  const tracksPerFrame  = trk?.frame_results?.map(f => ({ frame: f.frame_number, tracks:  f.active_tracks })) ?? []

  const eventPie = evt
    ? Object.entries(evt.event_counts)
        .filter(([, v]) => v > 0)
        .map(([n, v], i) => ({ name: n.replace(/_/g, ' '), value: v, fill: COLORS[i % COLORS.length] }))
    : []

  const facePie = face
    ? [
        { name:'Known',       value: face.known_faces,                                             fill:'#0d9488' },
        { name:'Unknown',     value: face.unknown_faces,                                            fill:'#ef4444' },
        { name:'Unavailable', value: face.total_faces_detected - face.known_faces - face.unknown_faces, fill:'#94a3b8' },
      ].filter(x => x.value > 0)
    : []

  const nothingLoaded = !det && !trk && !evt && !face

  return (
    <div className="p-8">
      <PageHeader title="Analytics" subtitle="Visual breakdown of detection, tracking, face recognition and events"/>

      <div className="mb-6 max-w-md">
        <VideoSelector value={videoId} onChange={id => { setVideoId(id); load(id) }}/>
      </div>

      {loading && <Spinner label="Loading analytics…"/>}

      {/* Pipeline status pills */}
      {videoId && !loading && (
        <div className="flex flex-wrap gap-2 mb-6">
          {[
            { key:'det', label:'Detection' }, { key:'trk', label:'Tracking' },
            { key:'evt', label:'Events'    }, { key:'face', label:'Faces'   },
          ].map(({ key, label }) => (
            <span key={key}
              className={`px-3 py-1 rounded-xl text-xs font-semibold border transition-colors
                ${status[key]
                  ? 'bg-teal-50 text-teal-700 border-teal-200'
                  : 'bg-slate-100 text-slate-400 border-slate-200'}`}>
              {status[key] ? '✓' : '○'} {label}
            </span>
          ))}
          {nothingLoaded && (
            <span className="text-sm text-yellow-600 self-center ml-2">
              ⚠ Run the pipeline on this video first.
            </span>
          )}
        </div>
      )}

      {/* Summary stat cards */}
      {(det || trk || evt) && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
          <StatCard label="Persons Detected"  value={det?.total_person_detections ?? '—'} icon={Users}      subColor="text-teal-600"/>
          <StatCard label="Unique Tracks"     value={trk?.total_unique_tracks     ?? '—'} icon={Crosshair}  subColor="text-purple-600"/>
          <StatCard label="Total Events"      value={evt?.total_events            ?? '—'} icon={Activity}   subColor="text-orange-500"/>
          <StatCard label="Faces Detected"    value={face?.total_faces_detected   ?? '—'} icon={BarChart2}  subColor="text-blue-500"/>
        </div>
      )}

      {/* Charts grid */}
      {(personsPerFrame.length > 0 || tracksPerFrame.length > 0 || eventPie.length > 0) && (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">

          {personsPerFrame.length > 0 && (
            <div className="card p-5">
              <h3 className="text-sm font-bold text-slate-700 mb-0.5">Persons Detected per Frame</h3>
              <p className="text-xs text-slate-400 mb-4">YOLO detections (person class)</p>
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={personsPerFrame} margin={{ top:4, right:4, bottom:4, left:-10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false}/>
                  <XAxis dataKey="frame" stroke="#94a3b8" tick={{ fontSize:9 }} axisLine={false} tickLine={false} interval="preserveStartEnd"/>
                  <YAxis stroke="#94a3b8" tick={{ fontSize:10 }} axisLine={false} tickLine={false} allowDecimals={false} width={28}/>
                  <Tooltip {...TT} labelFormatter={v => `Frame ${v}`}/>
                  <Bar dataKey="persons" fill="#0d9488" radius={[4,4,0,0]} name="Persons"/>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {tracksPerFrame.length > 0 && (
            <div className="card p-5">
              <h3 className="text-sm font-bold text-slate-700 mb-0.5">Active Tracks per Frame</h3>
              <p className="text-xs text-slate-400 mb-4">ByteTrack persistent IDs</p>
              <ResponsiveContainer width="100%" height={220}>
                <LineChart data={tracksPerFrame} margin={{ top:4, right:4, bottom:4, left:-10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false}/>
                  <XAxis dataKey="frame" stroke="#94a3b8" tick={{ fontSize:9 }} axisLine={false} tickLine={false} interval="preserveStartEnd"/>
                  <YAxis stroke="#94a3b8" tick={{ fontSize:10 }} axisLine={false} tickLine={false} allowDecimals={false} width={28}/>
                  <Tooltip {...TT} labelFormatter={v => `Frame ${v}`}/>
                  <Line type="monotone" dataKey="tracks" stroke="#7c3aed" strokeWidth={2.5} dot={false} name="Tracks"/>
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}

          {eventPie.length > 0 && (
            <div className="card p-5">
              <h3 className="text-sm font-bold text-slate-700 mb-0.5">Event Type Distribution</h3>
              <p className="text-xs text-slate-400 mb-4">{evt.total_events} events total</p>
              <ResponsiveContainer width="100%" height={220}>
                <PieChart>
                  <Pie data={eventPie} dataKey="value" nameKey="name"
                    cx="50%" cy="50%" outerRadius={80} label={false}>
                    {eventPie.map((e, i) => <Cell key={i} fill={e.fill}/>)}
                  </Pie>
                  <Tooltip {...TT}/>
                  <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize:11 }}/>
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}

          {facePie.length > 0 && (
            <div className="card p-5">
              <h3 className="text-sm font-bold text-slate-700 mb-0.5">Face Recognition Results</h3>
              <p className="text-xs text-slate-400 mb-4">{face.total_faces_detected} faces · {face.total_frames_processed} frames</p>
              <ResponsiveContainer width="100%" height={220}>
                <PieChart>
                  <Pie data={facePie} dataKey="value" nameKey="name"
                    cx="50%" cy="50%" outerRadius={80} label={false}>
                    {facePie.map((e, i) => <Cell key={i} fill={e.fill}/>)}
                  </Pie>
                  <Tooltip {...TT}/>
                  <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize:11 }}/>
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Track summary table */}
          {trk?.person_tracks?.length > 0 && (
            <div className="card overflow-hidden xl:col-span-2">
              <div className="px-6 py-4 border-b border-slate-100">
                <h3 className="text-sm font-bold text-slate-700">Person Track Summary</h3>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50">
                    <tr className="text-xs text-slate-400 uppercase tracking-wider">
                      {['Track ID','First Frame','Last Frame','Duration','Frames Visible','Status'].map(h => (
                        <th key={h} className="px-6 py-3 text-left font-medium">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {trk.person_tracks.map(t => (
                      <tr key={t.track_id} className="border-b border-slate-50 hover:bg-slate-50/60 transition-colors">
                        <td className="px-6 py-3 text-purple-700 font-bold">#{t.track_id}</td>
                        <td className="px-6 py-3 text-slate-500">{t.first_frame_number}</td>
                        <td className="px-6 py-3 text-slate-500">{t.last_frame_number}</td>
                        <td className="px-6 py-3 text-slate-600 font-medium">{t.duration_seconds.toFixed(2)}s</td>
                        <td className="px-6 py-3 text-slate-500">{t.total_frames_visible}</td>
                        <td className="px-6 py-3">
                          <span className={`px-2.5 py-1 rounded-lg text-xs font-semibold
                            ${t.status==='exited' ? 'bg-red-100 text-red-600' :
                              t.status==='active'  ? 'bg-teal-100 text-teal-700' :
                                                     'bg-yellow-100 text-yellow-700'}`}>
                            {t.status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {videoId && !loading && nothingLoaded && (
        <div className="card p-12 text-center">
          <p className="text-slate-400 text-sm mb-2">No pipeline results found for this video.</p>
          <p className="text-slate-400 text-xs">Go to <strong className="text-slate-600">Video Processing</strong> and run the full pipeline.</p>
        </div>
      )}
    </div>
  )
}
