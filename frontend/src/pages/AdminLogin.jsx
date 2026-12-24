import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Logo from '../components/Logo'

export default function AdminLogin() {
  const navigate  = useNavigate()
  const [email, setEmail]       = useState('')
  const [password, setPassword] = useState('')
  const [error, setError]       = useState('')
  const [loading, setLoading]   = useState(false)

  const handleSubmit = async e => {
    e.preventDefault()
    setLoading(true); setError('')
    // Simple client-side demo auth — replace with real API call if needed
    await new Promise(r => setTimeout(r, 600))
    if (email === 'admin@vidvision.ai' && password === 'admin') {
      navigate('/')
    } else {
      setError('Invalid email or password.')
    }
    setLoading(false)
  }

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      {/* Top bar */}
      <header className="border-b border-slate-100 bg-white px-8 py-4 flex items-center justify-between">
        <Logo size={32}/>
        <div className="flex items-center gap-4 text-sm text-slate-500">
          <a href="#" className="hover:text-purple-700">Help & Support</a>
          <span>|</span>
          <a href="#" className="hover:text-purple-700">Privacy Policy</a>
        </div>
      </header>

      {/* Card */}
      <div className="flex-1 flex items-center justify-center p-6">
        <div className="bg-white rounded-3xl shadow-lg border border-slate-100 w-full max-w-md p-10">

          {/* Logo centred */}
          <div className="flex justify-center mb-6">
            <Logo size={56} textVisible={false}/>
          </div>
          <h1 className="text-2xl font-extrabold text-slate-800 text-center mb-1">Admin Sign In</h1>
          <p className="text-sm text-slate-400 text-center mb-8">
            Authorised administrators only — Identity Tracker Surveillance
          </p>

          {/* Demo credentials hint */}
          <div className="bg-purple-50 border border-purple-100 rounded-xl px-4 py-3 mb-6 text-xs text-purple-700 flex items-start gap-2">
            <span className="mt-0.5">ℹ</span>
            <span>Demo: <b>admin@vidvision.ai</b> / <b>admin</b></span>
          </div>

          {error && (
            <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl px-4 py-3 text-sm mb-4">{error}</div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider block mb-1.5">
                Email Address
              </label>
              <input
                type="email" required value={email} onChange={e => setEmail(e.target.value)}
                placeholder="admin@vidvision.ai"
                className="w-full border border-slate-200 rounded-xl px-4 py-3 text-sm focus:outline-none
                  focus:ring-2 focus:ring-purple-400 text-slate-700 bg-white"
              />
            </div>
            <div>
              <div className="flex justify-between mb-1.5">
                <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Password</label>
                <a href="#" className="text-xs text-purple-600 hover:underline">Forgot password?</a>
              </div>
              <input
                type="password" required value={password} onChange={e => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full border border-slate-200 rounded-xl px-4 py-3 text-sm focus:outline-none
                  focus:ring-2 focus:ring-purple-400 text-slate-700 bg-white"
              />
            </div>
            <div className="flex items-center gap-2">
              <input type="checkbox" id="remember" className="accent-purple-700 w-4 h-4"/>
              <label htmlFor="remember" className="text-sm text-slate-500">Keep me signed in on this device</label>
            </div>
            <button type="submit" disabled={loading}
              className="w-full bg-purple-700 hover:bg-purple-800 disabled:opacity-60 text-white font-semibold
                py-3 rounded-xl transition-colors text-sm">
              {loading ? 'Signing in…' : '🔐  Sign In to Dashboard'}
            </button>
          </form>
        </div>
      </div>

      <footer className="text-center py-4 text-xs text-slate-400 border-t border-slate-100">
        © 2026 Identity Tracker · Privacy Policy · User Agreement · Cookie Policy
      </footer>
    </div>
  )
}
