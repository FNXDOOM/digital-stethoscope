export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen flex bg-[#080D17]">
      {/* Left — product identity */}
      <div className="hidden lg:flex lg:w-1/2 flex-col justify-between p-12 border-r border-[#243247] bg-gradient-to-br from-[#080D17] to-[#0C1220]">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#22D3EE]/20 border border-[#22D3EE]/30">
            <svg viewBox="0 0 24 24" className="h-5 w-5 text-[#22D3EE] fill-none stroke-current stroke-2">
              <path d="M2 12h2M20 12h2M12 2v2M12 20v2" strokeLinecap="round"/>
              <path d="M6 12a6 6 0 1 0 12 0 6 6 0 0 0-12 0" strokeLinecap="round"/>
              <path d="M9 12c0-1.5 1-2.5 3-3" strokeLinecap="round"/>
            </svg>
          </div>
          <span className="text-lg font-semibold text-white">Digital Stethoscope</span>
        </div>
        <div className="space-y-6">
          <div>
            <p className="text-xs uppercase tracking-widest text-[#22D3EE] font-semibold mb-3">
              Acoustic Infrastructure Intelligence
            </p>
            <h1 className="text-4xl font-bold text-white leading-tight">
              Listen deeper.<br />Detect earlier.<br />Protect infrastructure.
            </h1>
          </div>
          <p className="text-sm text-[#94A3B8] max-w-sm leading-relaxed">
            Advanced acoustic signal analysis for water pipeline leak detection.
            Real-time monitoring, AI-powered classification, and reproducible research workflows.
          </p>
          <div className="grid grid-cols-3 gap-4 pt-4">
            {[
              { label: "Sensor Modalities", value: "4" },
              { label: "Signal Pipeline", value: "Full" },
              { label: "Research-Grade", value: "Yes" },
            ].map(({ label, value }) => (
              <div key={label} className="rounded-lg border border-[#243247] bg-[#101827] p-3 text-center">
                <p className="font-mono text-lg font-semibold text-[#22D3EE]">{value}</p>
                <p className="text-[10px] text-[#64748B] mt-0.5">{label}</p>
              </div>
            ))}
          </div>
        </div>
        <p className="text-xs text-[#64748B]">Digital Stethoscope 2.0 — Research Platform</p>
      </div>
      {/* Right — form */}
      <div className="flex flex-1 items-center justify-center p-8">{children}</div>
    </div>
  );
}
