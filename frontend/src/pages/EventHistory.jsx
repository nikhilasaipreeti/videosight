import { useState } from 'react'
import { getEvents, listEvents } from '../api/client'
import VideoSelector from '../components/VideoSelector'
import StatCard      from '../components/StatCard'
import Spinner       from '../components/Spinner'
import PageHeader    from '../components/PageHeader'
import { Activity, LogIn, LogOut, Users, AlertCircle } from 'lucide-react'

const FILTERS = [
  { value:'',                        label:'All',              color:'bg-slate-100 text-slate-600'    },
  { value:'person_detected',         label:'Detected',         color:'bg-blue-100 text-blue-700'      },
  { value:'person_entered',          label:'Entered',          color:'bg-teal-100 text-teal-700'      },
  { value:'person_exited',           label:'Exited',           color:'bg-red-100 text-red-600'        },
  { value:'tracking_started',        label:'Track Start',      color:'bg-purple-100 text-purple-700'  },
  { value:'tracking_ended',          label:'Track End',        color:'bg-orange-100 text-orange-600'  },
  { value:'person_temporarily_lost', label:'Temporarily Lost', color:'bg-yellow-100 text-yellow-700'  },
  { value:'multiple_persons',        label:'Multi-Person',     color:'bg-indigo-100 text-indigo-700'  },
]

const EVT_STYLE = {
  person_detected:          'border-l-4 border-blue-400   bg-blue-50',
  person_entered:           'border-l-4 border-teal-400   bg-teal-50',
  person_exited:            'border-l-4 border-red-400    bg-red-50',
  tracking_started:         'border-l-4 border-purple-400 bg-purple-50',
  tracking_ended:           'border-l-4 border-orange-400 bg-orange-50',
  person_temporarily_lost:  'border-l-4 border-yellow-400 bg-yellow-50',
  multiple_persons:         'border-l-4 border-indigo-400 bg-indigo-50',
}

export default function EventHistory() {
  const [videoId, setVideoId] = useState('')
  const [summary, setSummary] = useState(null)
  const [events,  setEvents]  = useState([])
  const [filter,  setFilter]  = useState('')
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState('')

  const load = async (id, type = '') => {
    if (!id) return
    setLoading(true); setError(''); setSummary(null); setEvents([])
    try {
      const [sr, er] = await Promise.all([
        getEvents(id),
        listEvents(id, type || undefined),
      ])
      setSummary(sr.data)
      setEvents(er.data)
    } catch (e) {
      setError(e.response?.status === 404
        ? 'No events found. Run the pipeline first (Video Processing).'
        : e.response?.data?.detail || 'Failed to load events.')
    } finally { setLoading(false) }
  }

  const handleSelect = id => { setVideoId(id); setFilter(''); load(id, '') }
  const handleFilter = type => { setFilter(type); if (videoId) load(videoId, type) }

  return (
    <div className="p-8">
      <PageHeader title="Activity Monitoring" subtitle="Entry · exit · tracking start/end · multi-person events"/>

      <div className="mb-6 max-w-md">
        <VideoSelector value={videoId} onChange={handleSelect}/>
      </div>

      {loading && <Spinner label="Loading events…"/>}

      {error && !loading && (
        <div className="card p-10 text-center border-l-4 border-yellow-400 bg-yellow-50 mb-6">
          <p className="text-yellow-700 font-medium mb-1">{error}</p>
          <p className="text-slate-400 text-xs">Go to <strong>Video Processing</strong> → select this video → Run Full Pipeline</p>
        </div>
      )}

      {summary && !loading && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            <StatCard label="Total Events"    value={summary.total_events}                        icon={Activity}    subColor="text-purple-600"/>
            <StatCard label="Entries"         value={summary.event_counts?.person_entered   ?? 0} icon={LogIn}       subColor="text-teal-600"/>
            <StatCard label="Exits"           value={summary.event_counts?.person_exited    ?? 0} icon={LogOut}      subColor="text-red-500"/>
            <StatCard label="Multi-Person"    value={summary.event_counts?.multiple_persons ?? 0} icon={Users}       subColor="text-indigo-600"/>
          </div>

          {/* Filter bar */}
          <div className="flex flex-wrap gap-2 mb-5">
            {FILTERS.map(f => (
              <button key={f.value} onClick={() => handleFilter(f.value)}
                className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition-colors border
                  ${filter === f.value
                    ? 'bg-purple-700 text-white border-purple-700'
                    : `${f.color} border-transparent hover:border-current`}`}>
                {f.label}
                {f.value && summary.event_counts?.[f.value]
                  ? <span className="ml-1.5 opacity-70">({summary.event_counts[f.value]})</span>
                  : null}
              </button>
            ))}
          </div>

          {/* Events list */}
          <div className="space-y-2 max-h-[560px] overflow-y-auto pr-1">
            {events.length === 0 ? (
              <div className="card p-8 text-center text-slate-400 text-sm">No events match this filter.</div>
            ) : events.map(ev => (
              <div key={ev.event_id}
                className={`rounded-xl px-5 py-3.5 ${EVT_STYLE[ev.event_type] ?? 'border-l-4 border-slate-300 bg-slate-50'}`}>
                <div className="flex justify-between items-start gap-4">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-0.5">
                      <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                        {ev.event_type.replace(/_/g, ' ')}
                      </span>
                      {ev.track_id != null && (
                        <span className="text-xs bg-white/60 text-slate-500 px-2 py-0.5 rounded-lg border">
                          Track #{ev.track_id}
                        </span>
                      )}
                    </div>
                    <p className="text-sm text-slate-700">{ev.description}</p>
                  </div>
                  <div className="text-right text-xs text-slate-400 shrink-0">
                    <div className="font-mono font-semibold">{ev.timestamp_hms}</div>
                    <div>frame {ev.frame_number}</div>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <p className="text-xs text-slate-400 mt-3 text-right">
            Showing {events.length} of {summary.total_events} events
          </p>
        </>
      )}
    </div>
  )
}
