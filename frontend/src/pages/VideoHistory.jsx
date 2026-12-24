import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { listVideos } from '../api/client'
import PageHeader from '../components/PageHeader'
import Spinner    from '../components/Spinner'
import { Play, Trash2, ArrowRight } from 'lucide-react'

export default function VideoHistory() {
  const navigate = useNavigate()
  const [videos,  setVideos]  = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    listVideos().then(r => setVideos(r.data)).catch(() => {}).finally(() => setLoading(false))
  }, [])

  return (
    <div className="p-8">
      <PageHeader
        title="Video History"
        subtitle="All uploaded and processed videos"
        action={
          <button onClick={() => navigate('/upload')} className="btn-primary flex items-center gap-2">
            <Play size={14}/>Upload New
          </button>
        }
      />

      {loading && <Spinner label="Loading videos…"/>}

      {!loading && videos.length === 0 && (
        <div className="card p-16 text-center">
          <p className="text-slate-400 mb-4">No videos uploaded yet.</p>
          <button onClick={() => navigate('/upload')} className="btn-primary">Upload your first video</button>
        </div>
      )}

      {!loading && videos.length > 0 && (
        <div className="card overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b border-slate-100">
              <tr className="text-xs text-slate-400 uppercase tracking-wider">
                {['Video File','FPS','Resolution','Duration','Frames','Source','Action'].map(h => (
                  <th key={h} className="px-6 py-4 text-left font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {videos.map(v => (
                <tr key={v.video_id} className="border-b border-slate-50 hover:bg-slate-50/60 transition-colors">
                  <td className="px-6 py-4 font-medium text-slate-700 max-w-[220px] truncate">{v.original_filename}</td>
                  <td className="px-6 py-4 text-slate-500">{v.fps}</td>
                  <td className="px-6 py-4 text-slate-500">{v.width}×{v.height}</td>
                  <td className="px-6 py-4 text-slate-500">{v.duration_seconds?.toFixed(1)}s</td>
                  <td className="px-6 py-4 text-slate-500">{v.total_frames?.toLocaleString()}</td>
                  <td className="px-6 py-4">
                    <span className={`px-2.5 py-1 rounded-lg text-xs font-semibold
                      ${v.source === 'youtube' ? 'bg-red-100 text-red-600' : 'bg-teal-100 text-teal-700'}`}>
                      {v.source === 'youtube' ? 'YouTube' : 'Local Upload'}
                    </span>
                  </td>
                  <td className="px-6 py-4">
                    <button onClick={() => navigate('/process')}
                      className="flex items-center gap-1.5 text-xs text-purple-600 hover:text-purple-800 font-semibold transition-colors">
                      Process <ArrowRight size={12}/>
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
