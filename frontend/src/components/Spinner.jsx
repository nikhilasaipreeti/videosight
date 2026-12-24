export default function Spinner({ label = 'Processing…' }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-16 text-slate-400">
      <div className="w-10 h-10 border-4 border-purple-500 border-t-transparent rounded-full animate-spin"/>
      <span className="text-sm">{label}</span>
    </div>
  )
}
