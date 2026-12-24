import { useState } from 'react'
import { getDetection, annotatedDetectionUrl } from '../api/client'
import VideoSelector from '../components/VideoSelector'
import StatCard      from '../components/StatCard'
import Spinner       from '../components/Spinner'
import Alert         from '../components/Alert'
import PageHeader    from '../components/PageHeader'
import { Eye, Users, Maximize, TrendingUp } from 'lucide-react'

export default function DetectionResults() {
  const [videoId, setVideoId] = useState('')
  const [data,    setData]    = useState(null)
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState('')
  const [idx,     setIdx]     = useState(0)

  const load = async id => {
    if (!id) return
    setLoading(true); setError(''); setData(null)
    try { setData((await getDetection(id)).data) }
    catch (e) { setError(e.response?.data?.detail || 'No detection results. Run the pipeline first.') }
    finally { setLoading(false) }
  }

  const frame = data?.frame_results?.[idx]

  return (
    <div className="p-8">
      <PageHeader title="Person Detection" subtitle="YOLO bounding boxes — person class only"/>
      <Alert type="error" message={error}/>

      <div className="mb-6 max-w-md">
        <VideoSelector value={videoId} onChange={id => { setVideoId(id); setIdx(0); load(id) }}/>
      </div>

      {loading && <Spinner label="Running YOLO detection…"/>}

      {data && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <StatCard label="Frames Processed"     value={data.total_frames_processed}  icon={Eye}       subColor="text-purple-600" sub="frames"/>
            <StatCard label="Total Detections"     value={data.total_person_detections} icon={Users}     subColor="text-teal-600"   sub="persons"/>
            <StatCard label="Max in One Frame"     value={data.max_persons_in_frame}    icon={Maximize}  subColor="text-orange-500" sub="concurrent"/>
            <StatCard label="Average per Frame"    value={data.avg_persons_per_frame}   icon={TrendingUp} subColor="text-slate-500" sub="avg"/>
          </div>

          <div className="card p-6">
            {/* Frame slider */}
            <div className="flex items-center gap-4 mb-5">
              <span className="text-sm text-slate-500 font-medium">Frame</span>
              <input type="range" min={0} max={data.frame_results.length - 1} value={idx}
                onChange={e => setIdx(+e.target.value)}
                className="flex-1 accent-purple-600"/>
              <span className="text-sm font-semibold text-slate-700 w-24 text-right">
                {idx + 1} / {data.frame_results.length}
              </span>
            </div>

            {frame && (
              <div className="flex gap-6">
                <div className="shrink-0">
                  <img
                    src={annotatedDetectionUrl(videoId, idx)} alt="detection"
                    className="rounded-xl border border-slate-100 max-h-72 object-contain shadow-sm"
                  />
                  <p className="text-xs text-slate-400 mt-2 text-center">
                    Frame #{frame.frame_number} · {frame.timestamp_hms}
                  </p>
                </div>
                <div className="flex-1 overflow-y-auto max-h-72 space-y-2">
                  <p className="text-sm font-bold text-slate-700 mb-3">
                    {frame.person_count} person{frame.person_count !== 1 ? 's' : ''} detected
                  </p>
                  {frame.detections.map((d, i) => (
                    <div key={d.detection_id} className="bg-slate-50 rounded-xl p-3 border border-slate-100">
                      <div className="flex justify-between mb-1">
                        <span className="text-teal-600 font-semibold text-sm">Person {i + 1}</span>
                        <span className="text-xs font-bold text-purple-700 bg-purple-50 px-2 py-0.5 rounded-lg">
                          {(d.confidence * 100).toFixed(1)}% conf
                        </span>
                      </div>
                      <p className="text-xs text-slate-400 font-mono">
                        [{d.bounding_box.x1.toFixed(0)}, {d.bounding_box.y1.toFixed(0)}] →
                        [{d.bounding_box.x2.toFixed(0)}, {d.bounding_box.y2.toFixed(0)}]
                      </p>
                    </div>
                  ))}
                  {frame.detections.length === 0 && (
                    <p className="text-slate-400 text-sm">No persons in this frame.</p>
                  )}
                </div>
              </div>
            )}
          </div>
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
