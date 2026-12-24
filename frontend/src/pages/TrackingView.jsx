import { useState } from 'react'
import { getTracking, annotatedTrackingUrl, annotatedVideoUrl } from '../api/client'
import VideoSelector from '../components/VideoSelector'
import StatCard      from '../components/StatCard'
import Spinner       from '../components/Spinner'
import Alert         from '../components/Alert'
import PageHeader    from '../components/PageHeader'
import { Crosshair, Users, Layers, Clock, Download } from 'lucide-react'

export default function TrackingView() {
  const [videoId, setVideoId] = useState('')
  const [data,    setData]    = useState(null)
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState('')
  const [idx,     setIdx]     = useState(0)
  const [tab,     setTab]     = useState('frames')

  const load = async id => {
    if (!id) return
    setLoading(true); setError(''); setData(null); setIdx(0)
    try { setData((await getTracking(id)).data) }
    catch (e) { setError(e.response?.data?.detail || 'No tracking results. Run the pipeline first.') }
    finally { setLoading(false) }
  }

  const frame = data?.frame_results?.[idx]

  return (
    <div className="p-8">
      <PageHeader title="Person Tracking" subtitle="ByteTrack persistent IDs across frames"/>
      <Alert type="error" message={error}/>

      <div className="mb-6 max-w-md">
        <VideoSelector value={videoId} onChange={id => { setVideoId(id); load(id) }}/>
      </div>

      {loading && <Spinner label="Running ByteTrack…"/>}

      {data && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <StatCard label="Frames Processed"  value={data.total_frames_processed}      icon={Crosshair} sub="frames"/>
            <StatCard label="Unique Persons"    value={data.total_unique_tracks}         icon={Users}     subColor="text-teal-600"   sub="tracked"/>
            <StatCard label="Max Concurrent"    value={data.max_concurrent_tracks}       icon={Layers}    subColor="text-orange-500" sub="at once"/>
            <StatCard label="Avg Track Duration"value={`${data.avg_track_duration_seconds}s`} icon={Clock} subColor="text-slate-500" sub="per person"/>
          </div>

          {/* Tabs */}
          <div className="flex gap-2 mb-5">
            {[
              { key:'frames', label:'Frame Viewer'    },
              { key:'tracks', label:'Track List'      },
              { key:'video',  label:'Annotated Video' },
            ].map(t => (
              <button key={t.key} onClick={() => setTab(t.key)}
                className={`px-5 py-2 rounded-xl text-sm font-semibold transition-colors
                  ${tab === t.key ? 'bg-purple-700 text-white' : 'bg-white border border-slate-200 text-slate-600 hover:border-purple-300'}`}>
                {t.label}
              </button>
            ))}
          </div>

          {tab === 'frames' && (
            <div className="card p-6">
              <div className="flex items-center gap-4 mb-5">
                <span className="text-sm text-slate-500 font-medium">Frame</span>
                <input type="range" min={0} max={data.frame_results.length - 1} value={idx}
                  onChange={e => setIdx(+e.target.value)} className="flex-1 accent-purple-600"/>
                <span className="text-sm font-semibold text-slate-700 w-24 text-right">
                  {idx + 1} / {data.frame_results.length}
                </span>
              </div>
              {frame && (
                <div className="flex gap-6">
                  <div className="shrink-0">
                    <img src={annotatedTrackingUrl(videoId, idx)} alt="tracked"
                      className="rounded-xl border border-slate-100 max-h-72 object-contain shadow-sm"/>
                    <p className="text-xs text-slate-400 mt-2 text-center">
                      Frame #{frame.frame_number} · {frame.timestamp_hms}
                    </p>
                  </div>
                  <div className="flex-1 overflow-y-auto max-h-72 space-y-2">
                    <p className="text-sm font-bold text-slate-700 mb-3">
                      {frame.active_tracks} active track{frame.active_tracks !== 1 ? 's' : ''}
                    </p>
                    {frame.tracked_persons.map(tp => (
                      <div key={tp.detection_id} className="bg-slate-50 rounded-xl p-3 border border-slate-100">
                        <div className="flex items-center justify-between mb-1">
                          <span className="font-bold text-purple-700 text-sm">ID: {tp.track_id}</span>
                          <span className="text-xs text-slate-500">{(tp.confidence * 100).toFixed(1)}%</span>
                        </div>
                        <div className="flex gap-2">
                          {tp.is_new_track && (
                            <span className="text-xs bg-teal-100 text-teal-700 px-2 py-0.5 rounded-lg font-medium">● NEW</span>
                          )}
                          {tp.is_lost && (
                            <span className="text-xs bg-yellow-100 text-yellow-700 px-2 py-0.5 rounded-lg font-medium">↩ RE-ACQUIRED</span>
                          )}
                        </div>
                      </div>
                    ))}
                    {frame.tracked_persons.length === 0 && (
                      <p className="text-slate-400 text-sm">No active tracks in this frame.</p>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {tab === 'tracks' && (
            <div className="card overflow-hidden">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 border-b border-slate-100">
                  <tr className="text-xs text-slate-400 uppercase tracking-wider">
                    {['Track ID','First Frame','Last Frame','Duration','Visible Frames','Status'].map(h => (
                      <th key={h} className="px-5 py-4 text-left font-medium">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.person_tracks.map(t => (
                    <tr key={t.track_id} className="border-b border-slate-50 hover:bg-slate-50/60 transition-colors">
                      <td className="px-5 py-3.5 text-purple-700 font-bold">#{t.track_id}</td>
                      <td className="px-5 py-3.5 text-slate-500">{t.first_frame_number}</td>
                      <td className="px-5 py-3.5 text-slate-500">{t.last_frame_number}</td>
                      <td className="px-5 py-3.5 text-slate-600 font-medium">{t.duration_seconds.toFixed(2)}s</td>
                      <td className="px-5 py-3.5 text-slate-500">{t.total_frames_visible}</td>
                      <td className="px-5 py-3.5">
                        <span className={`px-2.5 py-1 rounded-lg text-xs font-semibold
                          ${t.status === 'exited' ? 'bg-red-100 text-red-600' :
                            t.status === 'active'  ? 'bg-teal-100 text-teal-700' :
                                                     'bg-yellow-100 text-yellow-700'}`}>
                          {t.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {tab === 'video' && (
            <div className="card p-6">
              <p className="text-sm text-slate-500 mb-4">
                Annotated MP4 with colour-coded bounding boxes and track IDs burned onto every frame.
              </p>
              <video controls className="w-full rounded-xl max-h-[480px] mb-4 border border-slate-100"
                src={annotatedVideoUrl(videoId)} key={videoId}>
                Your browser does not support the video tag.
              </video>
              <a href={annotatedVideoUrl(videoId)} download
                className="btn-primary inline-flex items-center gap-2">
                <Download size={15}/> Download Annotated Video
              </a>
            </div>
          )}
        </>
      )}

      {!data && !loading && videoId && (
        <div className="card p-10 text-center text-slate-400 text-sm">
          Run the pipeline on this video first via <strong className="text-slate-600">Video Processing</strong>.
        </div>
      )}
    </div>
  )
}
