import { useState } from 'react'
import { listFrames, frameImageUrl } from '../api/client'
import VideoSelector from '../components/VideoSelector'
import Spinner from '../components/Spinner'
import Alert from '../components/Alert'

export default function FramePreview() {
  const [videoId, setVideoId] = useState('')
  const [frames,  setFrames]  = useState(null)
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState('')
  const [sel,     setSel]     = useState(null)

  const load = async id => {
    if (!id) return
    setLoading(true); setError(''); setFrames(null); setSel(null)
    try { setFrames((await listFrames(id)).data) }
    catch(e) { setError(e.response?.data?.detail||'No frames yet. Run the pipeline first.') }
    finally { setLoading(false) }
  }

  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold text-white mb-1">Frame Preview</h1>
      <p className="text-gray-400 text-sm mb-6">Browse every extracted frame</p>
      <Alert type="error" message={error}/>
      <div className="mb-6 max-w-md"><VideoSelector value={videoId} onChange={id=>{setVideoId(id);load(id)}}/></div>

      {loading && <Spinner label="Loading frames…"/>}

      {frames && <>
        <div className="flex gap-6 text-sm text-gray-400 mb-4">
          <span><b className="text-white">{frames.frames_extracted}</b> frames</span>
          <span>mode: <b className="text-white">{frames.extraction_mode}</b></span>
        </div>

        {sel !== null && (
          <div className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center" onClick={()=>setSel(null)}>
            <div className="relative max-w-4xl w-full mx-4" onClick={e=>e.stopPropagation()}>
              <img src={frameImageUrl(videoId,sel)} alt="" className="rounded-xl w-full shadow-2xl"/>
              <p className="text-center text-sm text-gray-300 mt-2">Frame {frames.frames[sel]?.frame_number} · {frames.frames[sel]?.timestamp_hms}</p>
              <div className="flex justify-between mt-2">
                <button onClick={()=>setSel(Math.max(0,sel-1))} className="text-gray-300 hover:text-white px-4">‹ Prev</button>
                <button onClick={()=>setSel(null)} className="text-gray-500 hover:text-white px-4">✕ Close</button>
                <button onClick={()=>setSel(Math.min(frames.frames.length-1,sel+1))} className="text-gray-300 hover:text-white px-4">Next ›</button>
              </div>
            </div>
          </div>
        )}

        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-3">
          {frames.frames.map((f,i)=>(
            <div key={f.frame_id} onClick={()=>setSel(i)}
              className="cursor-pointer rounded-lg overflow-hidden border border-gray-800 hover:border-blue-500 transition-colors group">
              <img src={frameImageUrl(videoId,i)} alt={f.filename} className="w-full h-24 object-cover group-hover:brightness-110 transition"/>
              <div className="bg-gray-900 px-2 py-1">
                <p className="text-xs text-gray-300">#{f.frame_number}</p>
                <p className="text-xs text-gray-500">{f.timestamp_hms}</p>
              </div>
            </div>
          ))}
        </div>
      </>}
    </div>
  )
}
