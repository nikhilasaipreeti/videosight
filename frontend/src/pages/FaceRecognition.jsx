import { useState, useRef, useEffect } from 'react'
import { getFaces, annotatedFaceUrl, listEnrolled, enrollPerson } from '../api/client'
import VideoSelector from '../components/VideoSelector'
import StatCard      from '../components/StatCard'
import Spinner       from '../components/Spinner'
import Alert         from '../components/Alert'
import PageHeader    from '../components/PageHeader'
import { ScanFace, UserPlus, CheckCircle, Users } from 'lucide-react'

export default function FaceRecognition() {
  const [videoId,     setVideoId]     = useState('')
  const [data,        setData]        = useState(null)
  const [loading,     setLoading]     = useState(false)
  const [error,       setError]       = useState('')
  const [idx,         setIdx]         = useState(0)
  const [tab,         setTab]         = useState('viewer')
  const [enrolled,    setEnrolled]    = useState([])
  const [enrollName,  setEnrollName]  = useState('')
  const [enrollFile,  setEnrollFile]  = useState(null)
  const [enrollMsg,   setEnrollMsg]   = useState('')
  const [enrollErr,   setEnrollErr]   = useState('')
  const [enrolling,   setEnrolling]   = useState(false)
  const photoRef = useRef()

  const loadEnrolled = () => listEnrolled().then(r => setEnrolled(r.data)).catch(() => {})
  useEffect(() => { loadEnrolled() }, [])

  const load = async id => {
    if (!id) return
    setLoading(true); setError(''); setData(null); setIdx(0)
    try { setData((await getFaces(id)).data) }
    catch (e) { setError(e.response?.data?.detail || 'No face results. Run the pipeline first.') }
    finally { setLoading(false) }
  }

  const handleEnroll = async () => {
    if (!enrollName.trim() || !enrollFile) { setEnrollErr('Name and photo are required.'); return }
    setEnrolling(true); setEnrollErr(''); setEnrollMsg('')
    try {
      const fd = new FormData(); fd.append('name', enrollName); fd.append('photo', enrollFile)
      await enrollPerson(fd)
      setEnrollMsg(`${enrollName} enrolled successfully.`)
      setEnrollName(''); setEnrollFile(null)
      loadEnrolled()
    } catch (e) { setEnrollErr(e.response?.data?.detail || 'Enrollment failed.') }
    finally { setEnrolling(false) }
  }

  const frame = data?.frame_results?.[idx]

  const labelColor = label => {
    if (!label) return 'text-slate-400'
    if (label.startsWith('Known'))  return 'text-teal-600'
    if (label === 'Unknown')        return 'text-red-500'
    return 'text-slate-400'
  }
  const labelBg = label => {
    if (!label) return 'bg-slate-100 text-slate-500'
    if (label.startsWith('Known'))  return 'bg-teal-100 text-teal-700'
    if (label === 'Unknown')        return 'bg-red-100 text-red-600'
    return 'bg-slate-100 text-slate-500'
  }

  return (
    <div className="p-8">
      <PageHeader title="Face Recognition" subtitle="Detect faces · identify registered persons · label Known / Unknown"/>

      {/* Info banner */}
      <div className="bg-purple-50 border border-purple-100 rounded-2xl p-5 mb-6 grid grid-cols-1 md:grid-cols-3 gap-3 text-sm">
        {[
          { title:'Person Detection', text:'YOLO draws a bounding box around the whole person body.' },
          { title:'Face Detection',   text:'Haar cascade finds the face region within the frame.' },
          { title:'Face Recognition', text:'LBPH compares the face to enrolled references and labels it Known, Unknown, or Unavailable.' },
        ].map(c => (
          <div key={c.title} className="flex gap-2">
            <span className="text-purple-500 mt-0.5">●</span>
            <div>
              <span className="font-semibold text-slate-700">{c.title}: </span>
              <span className="text-slate-500">{c.text}</span>
            </div>
          </div>
        ))}
      </div>

      <Alert type="error" message={error}/>

      {/* Tabs */}
      <div className="flex gap-2 mb-6">
        {[
          { key:'viewer', label:'Face Viewer',  icon: ScanFace  },
          { key:'enroll', label:'Enroll Person', icon: UserPlus  },
        ].map(t => (
          <button key={t.key} onClick={() => setTab(t.key)}
            className={`flex items-center gap-2 px-5 py-2 rounded-xl text-sm font-semibold transition-colors
              ${tab === t.key ? 'bg-purple-700 text-white' : 'bg-white border border-slate-200 text-slate-600 hover:border-purple-300'}`}>
            <t.icon size={15}/>{t.label}
          </button>
        ))}
      </div>

      {/* ── FACE VIEWER ──────────────────────────────────────────── */}
      {tab === 'viewer' && (
        <>
          <div className="mb-6 max-w-md">
            <VideoSelector value={videoId} onChange={id => { setVideoId(id); load(id) }}/>
          </div>
          {loading && <Spinner label="Running face detection…"/>}

          {data && (
            <>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                <StatCard label="Frames Processed"  value={data.total_frames_processed} icon={ScanFace}/>
                <StatCard label="Faces Detected"    value={data.total_faces_detected}   icon={Users} subColor="text-purple-600"/>
                <StatCard label="Known Faces"       value={data.known_faces}            subColor="text-teal-600"  sub="recognised"/>
                <StatCard label="Unknown Faces"     value={data.unknown_faces}          subColor="text-red-500"   sub="unregistered"/>
              </div>

              {enrolled.length > 0 && (
                <div className="flex gap-2 flex-wrap mb-5">
                  <span className="text-xs text-slate-400 self-center">Enrolled:</span>
                  {enrolled.map(e => (
                    <span key={e.person_id}
                      className="bg-teal-100 text-teal-700 text-xs px-3 py-1 rounded-full font-medium border border-teal-200">
                      {e.name}
                    </span>
                  ))}
                </div>
              )}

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
                      <img src={annotatedFaceUrl(videoId, idx)} alt="faces"
                        className="rounded-xl border border-slate-100 max-h-72 object-contain shadow-sm"/>
                      <p className="text-xs text-slate-400 mt-2 text-center">
                        Frame #{frame.frame_number} · {frame.timestamp_hms}
                      </p>
                    </div>
                    <div className="flex-1 overflow-y-auto max-h-72 space-y-2">
                      <p className="text-sm font-bold text-slate-700 mb-3">
                        {frame.face_count} face{frame.face_count !== 1 ? 's' : ''} detected
                      </p>
                      {frame.faces.length === 0
                        ? <p className="text-slate-400 text-sm">No faces in this frame.</p>
                        : frame.faces.map(f => (
                          <div key={f.face_id} className="bg-slate-50 rounded-xl p-3 border border-slate-100">
                            <div className="flex items-center justify-between mb-1">
                              <span className={`font-bold text-sm px-2.5 py-0.5 rounded-lg ${labelBg(f.label)}`}>
                                {f.label}
                              </span>
                              <span className="text-xs text-slate-400">{(f.confidence * 100).toFixed(1)}%</span>
                            </div>
                            <p className="text-xs text-slate-400 font-mono">
                              {f.location.w}×{f.location.h}px @ ({f.location.x},{f.location.y})
                            </p>
                          </div>
                        ))
                      }
                    </div>
                  </div>
                )}
              </div>
            </>
          )}
        </>
      )}

      {/* ── ENROLL ───────────────────────────────────────────────── */}
      {tab === 'enroll' && (
        <div className="max-w-lg">
          <div className="card p-6 mb-5">
            <h2 className="text-base font-bold text-slate-700 mb-4">Register a New Person</h2>
            <Alert type="error"   message={enrollErr}/>
            <Alert type="success" message={enrollMsg}/>
            <div className="space-y-4">
              <div>
                <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider block mb-1.5">Full Name</label>
                <input value={enrollName} onChange={e => setEnrollName(e.target.value)}
                  placeholder="e.g. Alice Johnson"
                  className="w-full border border-slate-200 rounded-xl px-4 py-3 text-sm focus:outline-none
                    focus:ring-2 focus:ring-purple-400 text-slate-700 bg-white"/>
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider block mb-1.5">Photo</label>
                <div onClick={() => photoRef.current.click()}
                  className="border-2 border-dashed border-slate-200 hover:border-purple-400 rounded-xl p-6
                    text-center cursor-pointer transition-colors">
                  {enrollFile
                    ? <p className="text-purple-700 font-medium text-sm">{enrollFile.name}</p>
                    : <p className="text-slate-400 text-sm">Click to select a clear face photo</p>}
                  <input ref={photoRef} type="file" accept="image/*" className="hidden"
                    onChange={e => setEnrollFile(e.target.files[0])}/>
                </div>
              </div>
              <button onClick={handleEnroll} disabled={enrolling}
                className="btn-primary w-full disabled:opacity-40">
                {enrolling ? 'Enrolling…' : 'Enroll Person'}
              </button>
            </div>
          </div>

          {enrolled.length > 0 && (
            <div className="card p-5">
              <h3 className="text-sm font-bold text-slate-700 mb-3">
                Enrolled Persons ({enrolled.length})
              </h3>
              <div className="space-y-2">
                {enrolled.map(e => (
                  <div key={e.person_id}
                    className="flex items-center gap-3 bg-slate-50 rounded-xl px-4 py-3 border border-slate-100">
                    <div className="w-9 h-9 rounded-full bg-purple-700 text-white flex items-center justify-center
                      text-sm font-bold shrink-0">
                      {e.name[0]?.toUpperCase()}
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-semibold text-slate-700 truncate">{e.name}</p>
                      <p className="text-xs text-slate-400 truncate">{e.person_id}</p>
                    </div>
                    <CheckCircle size={16} className="text-teal-500 shrink-0"/>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
