// Phone notification mockup. A depiction of a device, so it is allowed its own
// rounded shape; nothing else in the product is.
export default function Phone({ warning, className = '' }) {
  if (!warning) return null
  const p = warning.phone
  const t = new Date(warning.issued_at)
  return (
    <figure className={`mx-auto w-[270px] ${className}`} aria-label="Simulated phone notification">
      <div className="rounded-[30px] border-[6px] border-[#2b3b3c] bg-[#0b1415] p-2.5 shadow-none">
        <div className="flex justify-between px-2 pb-6 pt-1 text-[11px] text-soft">
          <span className="num">{t.toLocaleTimeString('en-GB', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' })}</span>
          <span>Simulated network</span>
        </div>
        <div className="num px-2 text-center text-[44px] font-semibold leading-none text-ink/90">
          {t.toLocaleTimeString('en-GB', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' })}
        </div>
        <div className="mb-5 mt-1 text-center text-xs text-soft">{t.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'long' })}</div>
        <div className="arrive rounded-2xl border border-emergency/70 bg-[#3a0710] p-3 text-[12.5px] leading-snug text-white">
          <div className="font-cond text-[14px] font-bold">{p.title}</div>
          <div className="mt-0.5 font-semibold">{p.place}</div>
          {p.body.map((b) => <p key={b} className="mt-1.5">{b}</p>)}
          <p className="mt-2 border-t border-white/20 pt-1.5 text-[11px] font-semibold text-watch">{p.footer}</p>
        </div>
        <div className="mx-auto mt-10 h-1 w-24 rounded-full bg-soft/40" />
      </div>
      <figcaption className="mt-2 text-center text-[11px] text-mute">Simulated public warning. No message was sent to any phone.</figcaption>
    </figure>
  )
}
