import axios from 'axios'
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')
const api = axios.create({ baseURL: `${API_BASE_URL}/` })
const apiUrl = (path) => `${API_BASE_URL}${path}`

// Videos
export const uploadVideo       = (fd, onProg)  => api.post('videos/upload', fd, { onUploadProgress: e => onProg?.(e.total ? Math.round(e.loaded*100/e.total) : 0) })
export const listVideos        = ()            => api.get('/videos/')
export const getVideo          = id            => api.get(`/videos/${id}`)
export const extractFrames     = (id,mode,n,frameCount,framesPerSecond) =>
  api.post(`/videos/${id}/extract`, null, {
    params:{
      mode,
      every_n:n,
      frame_count:frameCount,
      frames_per_second:framesPerSecond,
    },
  })
export const listFrames        = id            => api.get(`/videos/${id}/frames`)
export const frameImageUrl     = (id,idx)      => apiUrl(`/videos/${id}/frames/${idx}/image`)
export const buildAnnotatedVideo = id          => api.post(`/videos/${id}/annotated-video`)
export const annotatedVideoUrl = id            => apiUrl(`/videos/${id}/annotated-video`)

// Detection
export const runDetection          = (id,conf) => api.post(`/detections/${id}/run`, null, {params:{confidence:conf}})
export const getDetection          = id        => api.get(`/detections/${id}`)
export const annotatedDetectionUrl = (id,idx)  => apiUrl(`/detections/${id}/frames/${idx}/annotated`)

// Tracking
export const runTracking           = (id,conf) => api.post(`/tracking/${id}/run`, null, {params:{confidence:conf}})
export const getTracking           = id        => api.get(`/tracking/${id}`)
export const annotatedTrackingUrl  = (id,idx)  => apiUrl(`/tracking/${id}/frames/${idx}/annotated`)

// Events
export const extractEvents = id        => api.post(`/events/${id}/extract`)
export const getEvents     = id        => api.get(`/events/${id}`)
export const listEvents    = (id,type) => api.get(`/events/${id}/list`, {params: type ? {event_type:type} : {}})

// Face
export const runFaces              = id         => api.post(`/faces/${id}/run`)
export const getFaces              = id         => api.get(`/faces/${id}`)
export const listEnrolled          = ()         => api.get('/faces/enrolled')
export const enrollPerson          = fd         => api.post('/faces/enroll', fd)
export const annotatedFaceUrl      = (id,idx)   => apiUrl(`/faces/${id}/frames/${idx}/annotated`)
