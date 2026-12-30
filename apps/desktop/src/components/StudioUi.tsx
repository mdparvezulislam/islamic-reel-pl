import React from "react";

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 MB";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export function formatMs(ms: number): string {
  const totalSec = Math.max(0, ms) / 1000;
  const mins = Math.floor(totalSec / 60);
  const secs = Math.floor(totalSec % 60);
  const tenths = Math.floor((totalSec * 10) % 10);
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}.${tenths}`;
}

export function formatSec(sec: number): string {
  return formatMs(sec * 1000);
}

export type PillTone = "neutral" | "accent" | "verified" | "warning" | "danger" | "rose";

const PILL_STYLES: Record<PillTone, string> = {
  neutral: "bg-studio-elevated text-studio-muted border-studio-border",
  accent: "bg-studio-accent-soft text-studio-accent border-transparent",
  verified: "bg-studio-verified-soft text-studio-verified border-transparent",
  warning: "bg-studio-warning-soft text-studio-warning border-transparent",
  danger: "bg-studio-danger-soft text-studio-danger border-transparent",
  rose: "bg-studio-rose-soft text-studio-rose border-transparent",
};

export function Pill({
  tone = "neutral",
  className = "",
  children,
}: {
  tone?: PillTone;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium border whitespace-nowrap ${PILL_STYLES[tone]} ${className}`}
    >
      {children}
    </span>
  );
}

export function StudioCard({
  className = "",
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return <section className={`studio-card p-4 sm:p-5 ${className}`}>{children}</section>;
}

export function SectionTitle({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <h2 className="text-[15px] font-semibold tracking-[-0.015em] text-studio-text">
          {title}
        </h2>
        {subtitle && (
          <p className="text-xs text-studio-muted mt-0.5 leading-relaxed max-w-[68ch]">
            {subtitle}
          </p>
        )}
      </div>
      {action && <div className="shrink-0 flex flex-wrap items-center gap-2">{action}</div>}
    </div>
  );
}

export function DemoBanner({ text }: { text: string }) {
  return (
    <div
      role="note"
      className="flex items-start gap-2.5 px-3.5 py-2.5 rounded-control border border-studio-border bg-studio-rose-soft text-studio-rose text-xs leading-relaxed"
    >
      <span className="font-mono font-semibold shrink-0 uppercase text-[10px] px-1.5 py-0.5 rounded bg-studio-surface text-studio-rose">
        OFFLINE
      </span>
      <span className="min-w-0">{text}</span>
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="py-10 px-4 text-center flex flex-col items-center justify-center gap-2.5">
      <span className="w-10 h-10 rounded-full bg-studio-elevated text-studio-muted flex items-center justify-center">
        {icon}
      </span>
      <p className="text-sm font-semibold text-studio-text">{title}</p>
      <p className="text-xs text-studio-muted max-w-sm leading-relaxed">{description}</p>
      {action && <div className="pt-1.5">{action}</div>}
    </div>
  );
}
