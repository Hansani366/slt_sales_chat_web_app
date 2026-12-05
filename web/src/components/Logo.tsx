// The SLTMOBITEL Enterprise logo (public/slt-logo.png) with the app name next to it.
export default function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2">
      <img
        src="/slt-logo.png"
        alt="SLTMOBITEL Enterprise"
        width={231}
        height={107}
        className={`w-auto shrink-0 ${compact ? "h-8" : "h-11"}`}
      />
      <div className="leading-tight">
        <div className={`font-bold text-brand ${compact ? "text-sm" : "text-base"}`}>Sales Chat</div>
        {!compact && <div className="text-xs text-muted">Business product assistant</div>}
      </div>
    </div>
  );
}
