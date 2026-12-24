export default function StatCard({ label, value, sub, subColor = 'text-teal-600', icon: Icon, iconColor = 'text-purple-500' }) {
  return (
    <div className="card p-5 flex items-start justify-between">
      <div>
        <p className="text-xs text-slate-500 uppercase tracking-wider mb-1">{label}</p>
        <p className="text-3xl font-bold text-slate-800">{value ?? '—'}</p>
        {sub && <p className={`text-xs mt-1 font-medium ${subColor}`}>{sub}</p>}
      </div>
      {Icon && (
        <div className={`p-2 rounded-xl bg-purple-50 ${iconColor}`}>
          <Icon size={22}/>
        </div>
      )}
    </div>
  )
}
