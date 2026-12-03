// The real SLT logo is not used. A grey box with the word "Logo" stands in for it.
export default function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2">
      <div
        aria-hidden
        className={`flex items-center justify-center rounded-lg bg-gray-200 font-semibold text-gray-500 ${
          compact ? "h-8 w-12 text-[10px]" : "h-10 w-14 text-xs"
        }`}
      >
        Logo
      </div>
      <div className="leading-tight">
        <div className={`font-bold text-brand ${compact ? "text-sm" : "text-base"}`}>SLT Sales Chat</div>
        {!compact && <div className="text-xs text-muted">Business product assistant</div>}
      </div>
    </div>
  );
}
