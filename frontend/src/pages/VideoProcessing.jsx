import { useState } from 'react'
import { extractFrames, runDetection, runTracking, extractEvents, buildAnnotatedVideo, runFaces } from '../api/client'
import VideoSelector from '../components/VideoSelector'
import Alert        from '../components/Alert'
import PageHeader   from '../components/PageHeader'
import { CheckCircle, XCircle, Loader, Circle } from 'lucide-react'

const STEPS = [
  { key:'frames',    label:'Extract Frames',               desc:'OpenCV VideoCapture — configurable interval' },
  { key:'detection', label:'YOLO Person Detection',        desc:'YOLOv8n — class 0 (person) only' },
  { key:'tracking',  label:'ByteTrack Person Tracking',    desc:'Persistent IDs across consecutive frames' },
  { key:'faces',     label:'Face Detection & Recognition', desc:'Haar cascade + LBPH recognizer' },
  { key:'events',    label:'Extract Events',               desc:'Entry, exit, tracking start/end, multi-person' },
  { key:'video',     label:'Build Annotated Video',        desc:'Burn bounding boxes + IDs onto MP4' },
]

const StepIcon = ({ s }) => {
  if (s === 'done')    return <CheckCircle size={18} className="text-teal-500"/>
  if (s === 'error')   return <XCircle     size={18} className="text-red-500"/>
  if (s === 'running') return <Loader      size={18} className="text-purple-500 animate-spin"/>
  return <Circle size={18} className="text-slate-300"/>
}

export default function VideoProcessing() {
  const [videoId, setVideoId] = useState('')
  const [mode,    setMode]    = useState('every_second')
  const [everyN,  setEveryN]  = useState(5)
  const [framesPerSecond, setFramesPerSecond] = useState(1)
  const [conf,    setConf]    = useState(0.25)
  const [status,  setStatus]  = useState({})
  const [msgs,    setMsgs]    = useState({})
  const [error,   setError]   = useState('')
  const [running, setRunning] = useState(false)

  const mark = (k, s, m = '') => {
    setStatus(p => ({ ...p, [k]: s }))
    setMsgs(p => ({ ...p, [k]: m }))
  }
  const run = async (k, fn) => {
    mark(k, 'running')
    try { const r = await fn(); mark(k, 'done', r.data?.message || 'Done'); return r.data }
    catch (e) { mark(k, 'error', e.response?.data?.detail || 'Failed'); throw e }
  }
  const extractSelectedFrames = async () => {
    const frameResult = await run(
      'frames',
      () => extractFrames(
        videoId,
        mode,
        mode === 'every_n_frames' ? undefined : undefined,
        mode === 'every_n_frames' ? everyN : undefined,
        mode === 'frames_per_second' ? framesPerSecond : undefined,
      ),
    )
    mark('frames', 'done', `${frameResult.frames_extracted} frames extracted (${frameResult.extraction_mode}).`)
  }
  const runFramesOnly = async () => {
    if (!videoId) { setError('Select a video first.'); return }
    setError(''); setStatus({}); setMsgs({}); setRunning(true)
    try { await extractSelectedFrames() }
    catch (e) { setError(e.response?.data?.detail || 'Frame extraction failed.') }
    finally { setRunning(false) }
  }
  const runAll = async () => {
    if (!videoId) { setError('Select a video first.'); return }
    setError(''); setStatus({}); setMsgs({}); setRunning(true)
    try {
      await extractSelectedFrames()
      await run('detection', () => runDetection(videoId, conf))
      await run('tracking',  () => runTracking(videoId, conf))
      await run('faces',     () => runFaces(videoId))
      await run('events',    () => extractEvents(videoId))
      await run('video',     () => buildAnnotatedVideo(videoId))
    } catch {}
    setRunning(false)
  }

  const done  = Object.values(status).filter(s => s === 'done').length
  const total = STEPS.length

  return (
    <div className="p-8 max-w-3xl">
      <PageHeader title="Video Processing" subtitle="Run the full AI detection + tracking + face recognition pipeline"/>
      <Alert type="error" message={error}/>

      {/* Config card */}
      <div className="card p-6 mb-6">
        <h2 className="text-sm font-bold text-slate-600 uppercase tracking-wider mb-4">Configuration</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-5">
          <div className="md:col-span-1">
            <label className="text-xs text-slate-500 block mb-1.5 font-medium">Video</label>
            <VideoSelector value={videoId} onChange={setVideoId}/>
          </div>
          <div>
            <label className="text-xs text-slate-500 block mb-1.5 font-medium">Frame extraction mode</label>
            <select value={mode} onChange={e => setMode(e.target.value)}
              className="w-full border border-slate-200 bg-white text-slate-700 rounded-xl px-3 py-2.5 text-sm
                focus:outline-none focus:ring-2 focus:ring-purple-400">
              <option value="every_frame">Every frame</option>
              <option value="every_second">Every second (1 FPS)</option>
              <option value="frames_per_second">Custom FPS</option>
              <option value="every_n_frames">Exactly N frames</option>
            </select>
          </div>
          {mode === 'every_n_frames' && (
            <div>
              <label className="text-xs text-slate-500 block mb-1.5 font-medium">Number of frames</label>
              <input type="number" min="1" step="1" value={everyN}
                onChange={e => setEveryN(Math.max(1, Number.parseInt(e.target.value, 10) || 1))}
                className="w-full border border-slate-200 bg-white text-slate-700 rounded-xl px-3 py-2.5 text-sm
                  focus:outline-none focus:ring-2 focus:ring-purple-400"/>
            </div>
          )}
          {mode === 'frames_per_second' && (
            <div>
              <label className="text-xs text-slate-500 block mb-1.5 font-medium">Frames per second</label>
              <input type="number" min="1" step="1" value={framesPerSecond}
                onChange={e => setFramesPerSecond(Math.max(1, Number.parseInt(e.target.value, 10) || 1))}
                className="w-full border border-slate-200 bg-white text-slate-700 rounded-xl px-3 py-2.5 text-sm
                  focus:outline-none focus:ring-2 focus:ring-purple-400"/>
            </div>
          )}
          <div>
            <label className="text-xs text-slate-500 block mb-1.5 font-medium">Confidence threshold</label>
            <input type="number" min="0.01" max="1" step="0.05" value={conf}
              onChange={e => setConf(parseFloat(e.target.value))}
              className="w-full border border-slate-200 bg-white text-slate-700 rounded-xl px-3 py-2.5 text-sm
                focus:outline-none focus:ring-2 focus:ring-purple-400"/>
          </div>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <button onClick={runAll} disabled={running || !videoId}
            className="btn-primary w-full disabled:opacity-40 flex items-center justify-center gap-2 py-3">
            {running
              ? <><Loader size={16} className="animate-spin"/> Processing…</>
              : '▶  Run Full Pipeline'}
          </button>
          <button onClick={runFramesOnly} disabled={running || !videoId}
            className="w-full border border-purple-200 text-purple-700 rounded-xl font-semibold
              hover:bg-purple-50 disabled:opacity-40 py-3">
            Extract Frames Only
          </button>
        </div>
      </div>

      {/* Progress */}
      {done > 0 && (
        <div className="mb-5">
          <div className="flex justify-between text-xs text-slate-500 mb-1.5">
            <span>Progress</span><span>{done}/{total} steps</span>
          </div>
          <div className="w-full bg-slate-100 rounded-full h-2">
            <div className="bg-purple-600 h-2 rounded-full transition-all"
              style={{ width: `${(done/total)*100}%` }}/>
          </div>
        </div>
      )}

      {/* Steps */}
      <div className="card p-6">
        <h2 className="text-sm font-bold text-slate-600 uppercase tracking-wider mb-4">Pipeline Steps</h2>
        <div className="space-y-3">
          {STEPS.map((s, i) => {
            const st = status[s.key] || 'idle'
            return (
              <div key={s.key}
                className={`flex items-start gap-4 p-4 rounded-xl border transition-all
                  ${st === 'done'    ? 'bg-teal-50 border-teal-100'    :
                    st === 'error'   ? 'bg-red-50 border-red-100'      :
                    st === 'running' ? 'bg-purple-50 border-purple-100' :
                                       'bg-slate-50 border-slate-100'}`}>
                <div className="mt-0.5"><StepIcon s={st}/></div>
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-slate-400 font-mono">0{i+1}</span>
                    <span className="text-sm font-semibold text-slate-700">{s.label}</span>
                  </div>
                  <p className="text-xs text-slate-400 mt-0.5">{s.desc}</p>
                  {msgs[s.key] && (
                    <p className={`text-xs mt-1 font-medium ${st==='error'?'text-red-600':'text-teal-600'}`}>
                      {msgs[s.key]}
                    </p>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
