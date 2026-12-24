import { useEffect, useState } from 'react'
import { listVideos } from '../api/client'

export default function VideoSelector({ value, onChange, className = '' }) {
  const [videos, setVideos] = useState([])
  useEffect(() => { listVideos().then(r => setVideos(r.data)).catch(() => {}) }, [])
  return (
    <select
      value={value || ''}
      onChange={e => onChange(e.target.value)}
      className={`w-full border border-slate-200 bg-white text-slate-700 rounded-xl px-4 py-2.5 text-sm
        focus:outline-none focus:ring-2 focus:ring-purple-400 shadow-sm ${className}`}
    >
      <option value="">— select a video —</option>
      {videos.map(v => (
        <option key={v.video_id} value={v.video_id}>
          {v.original_filename}  ({v.fps} fps · {v.width}×{v.height} · {v.duration_seconds?.toFixed(1)}s)
        </option>
      ))}
    </select>
  )
}
