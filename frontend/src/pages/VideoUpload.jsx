import { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { uploadVideo } from '../api/client'
import PageHeader from '../components/PageHeader'
import Alert     from '../components/Alert'
import { UploadCloud, CheckCircle, ArrowRight } from 'lucide-react'

export default function VideoUpload() {
  const navigate = useNavigate()
  const [file,     setFile]     = useState(null)
  const [progress, setProgress] = useState(0)
  const [result,   setResult]   = useState(null)
  const [error,    setError]    = useState('')
  const [loading,  setLoading]  = useState(false)
  const ref = useRef()

  const submit = async () => {
    if (!file) return
    setLoading(true); setError(''); setResult(null); setProgress(0)
    try {
      const fd = new FormData(); fd.append('file', file)
      const r = await uploadVideo(fd, setProgress)
      setResult(r.data)
    } catch (e) { setError(e.response?.data?.detail || 'Upload failed.') }
    finally { setLoading(false) }
  }

  return (
    <div className="p-8 max-w-2xl">
      <PageHeader title="Video Upload" subtitle="MP4, AVI, MOV or MKV — up to 2 GB"/>
      <Alert type="error" message={error}/>

      {/* Drop zone */}
      <div
        onDrop={e => { e.preventDefault(); setFile(e.dataTransfer.files[0]) }}
        onDragOver={e => e.preventDefault()}
        onClick={() => ref.current.click()}
        className="border-2 border-dashed border-slate-200 hover:border-purple-400 rounded-2xl
          p-14 text-center cursor-pointer transition-colors mb-5 bg-white"
      >
        <UploadCloud size={44} className="mx-auto text-purple-300 mb-3"/>
        {file ? (
          <p className="text-purple-700 font-semibold">{file.name}  ({(file.size/1024/1024).toFixed(1)} MB)</p>
        ) : (
          <>
            <p className="text-slate-600 font-medium">Drag & drop a video here</p>
            <p className="text-slate-400 text-sm mt-1">or <span className="text-purple-600">click to browse</span></p>
          </>
        )}
        <input ref={ref} type="file" accept="video/*" className="hidden" onChange={e => setFile(e.target.files[0])}/>
      </div>

      {/* Progress */}
      {loading && (
        <div className="mb-5">
          <div className="flex justify-between text-xs text-slate-500 mb-1.5">
            <span>Uploading…</span><span>{progress}%</span>
          </div>
          <div className="w-full bg-slate-100 rounded-full h-2">
            <div className="bg-purple-600 h-2 rounded-full transition-all" style={{ width: `${progress}%` }}/>
          </div>
        </div>
      )}

      <button onClick={submit} disabled={!file || loading}
        className="btn-primary w-full disabled:opacity-40">
        {loading ? `Uploading… ${progress}%` : 'Upload Video'}
      </button>

      {/* Success card */}
      {result && (
        <div className="mt-6 card p-6">
          <div className="flex items-center gap-2 mb-4">
            <CheckCircle size={20} className="text-teal-500"/>
            <p className="text-teal-700 font-semibold">Uploaded successfully</p>
          </div>
          <div className="grid grid-cols-2 gap-3 text-sm mb-5">
            {[
              ['Video ID',    result.video_id],
              ['FPS',         result.fps],
              ['Resolution',  `${result.width}×${result.height}`],
              ['Duration',    `${result.duration_seconds?.toFixed(2)}s`],
              ['Total frames',result.total_frames?.toLocaleString()],
              ['File size',   `${(result.file_size_bytes/1024/1024).toFixed(2)} MB`],
            ].map(([k, v]) => (
              <div key={k} className="bg-slate-50 rounded-xl p-3">
                <p className="text-xs text-slate-400 mb-0.5">{k}</p>
                <p className="font-semibold text-slate-700 text-sm truncate">{v}</p>
              </div>
            ))}
          </div>
          <button onClick={() => navigate('/process')}
            className="btn-primary w-full flex items-center justify-center gap-2">
            Run Pipeline <ArrowRight size={15}/>
          </button>
        </div>
      )}
    </div>
  )
}
