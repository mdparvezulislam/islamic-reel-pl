import {
  ArrowRight,
  BookOpen,
  CalendarCheck2,
  CheckCircle2,
  Clapperboard,
  Database,
  FileText,
  Film,
  FolderOpen,
  Loader2,
  Mic,
  Wand2,
} from "lucide-react";
import { useStudioStore, type StudioRoute } from "../stores/studioStore";
import { BookIndexBar } from "../components/BookIndexBar";
import { PosterVideo } from "../components/PosterVideo";
import { DemoBanner, EmptyState, Pill, SectionTitle, StudioCard, formatBytes } from "../components/StudioUi";
import { UI_COPY } from "../i18n/translations";

export function DashboardPage() {
  const {
    books,
    hadiths,
    vaultExports,
    approvals,
    embeddingsCount,
    pipelineJobs,
    envStatus,
    settings,
    isLiveVault,
    isBusyAction,
    selectedHadithId,
    setActiveRoute,
    runOneClickReel,
    openVaultPath,
  } = useStudioStore();

  const copy = UI_COPY[settings.locale];
  const lockedCount = hadiths.filter((h) => h.verification_status === "LOCKED").length;
  const rawCount = hadiths.length - lockedCount;
  const latestExport = vaultExports[0];
  const targetHadith =
    hadiths.find((h) => h.id === selectedHadithId) ??
    hadiths.find((h) => h.verification_status === "LOCKED") ??
    hadiths[0];

  const stages: Array<{
    route: StudioRoute;
    label: string;
    metric: string;
    done: boolean;
    icon: typeof BookOpen;
  }> = [
    { route: "books", label: "Book PDFs", metric: `${books.length} file${books.length === 1 ? "" : "s"}`, done: books.length > 0, icon: BookOpen },
    { route: "vault", label: "Hadith Vault", metric: `${lockedCount}/${hadiths.length} locked`, done: lockedCount > 0, icon: Database },
    { route: "planner", label: "Dedupe Scan", metric: `${embeddingsCount} vectors`, done: embeddingsCount > 0, icon: CalendarCheck2 },
    { route: "script_review", label: "Script", metric: `${approvals.length} approved`, done: approvals.length > 0, icon: FileText },
    { route: "voice", label: "Voice", metric: envStatus?.gemini_configured ? "Gemini Ready" : "Check key", done: Boolean(envStatus?.gemini_configured), icon: Mic },
    { route: "queue", label: "Exports", metric: `${vaultExports.length} MP4`, done: vaultExports.length > 0, icon: Film },
  ];

  const connections = [
    { label: "Gemini TTS & Vision", ok: Boolean(envStatus?.gemini_configured), status: envStatus?.gemini_configured ? "Ready" : "Missing key" },
    { label: "Facebook Graph Token", ok: Boolean(envStatus?.facebook_token_set), status: envStatus?.facebook_token_set ? "Set" : "Missing" },
    { label: "Facebook Page ID", ok: Boolean(envStatus?.facebook_page_id_set), status: envStatus?.facebook_page_id_set ? "Set" : "Add in .env" },
    {
      label: "YouTube OAuth",
      ok: Boolean(envStatus?.youtube_refresh_set),
      status: envStatus?.youtube_refresh_set ? "Ready" : envStatus?.youtube_secrets_ready ? "Needs token" : "Missing",
    },
    { label: "Publish Safety Mode", ok: true, status: (envStatus?.publish_mode ?? "draft").toUpperCase() },
  ];

  return (
    <div className="space-y-5">
      {!isLiveVault && <DemoBanner text={copy.demoBanner} />}

      {/* Unified Type-Led Metric Ledger Strip (flat hairline dividers, zero icon circles) */}
      <section aria-label="Vault Metrics" className="studio-ledger">
        <div className="grid grid-cols-2 lg:grid-cols-4 divide-y lg:divide-y-0 lg:divide-x divide-studio-border">
          <div className="p-4 sm:p-5 flex flex-col gap-1 border-r border-studio-border lg:border-r-0">
            <span className="text-xs text-studio-muted">Books in Vault</span>
            <span className="text-[28px] leading-tight font-semibold tabular-nums text-studio-text">
              {books.length}
            </span>
            <span className="text-[11px] text-studio-subtle truncate">
              {books[0] ? `${books[0].pages} pages indexed` : "No PDF yet"}
            </span>
          </div>

          <div className="p-4 sm:p-5 flex flex-col gap-1">
            <span className="text-xs text-studio-muted">Extracted Hadiths</span>
            <span className="text-[28px] leading-tight font-semibold tabular-nums text-studio-text">
              {hadiths.length}
            </span>
            <span className="text-[11px] text-studio-subtle">
              {lockedCount} locked · {rawCount} pending review
            </span>
          </div>

          <div className="p-4 sm:p-5 flex flex-col gap-1 border-r border-studio-border lg:border-r-0">
            <span className="text-xs text-studio-muted">Rendered Reels</span>
            <span className="text-[28px] leading-tight font-semibold tabular-nums text-studio-text">
              {vaultExports.length}
            </span>
            <span className="text-[11px] text-studio-subtle">
              {latestExport?.duration_sec ? `Latest ${latestExport.duration_sec}s · 9:16` : "No render yet"}
            </span>
          </div>

          <div className="p-4 sm:p-5 flex flex-col gap-1 justify-between">
            <span className="text-xs text-studio-muted">Quick Render</span>
            {targetHadith ? (
              <button
                type="button"
                disabled={isBusyAction}
                onClick={() => void runOneClickReel(targetHadith.id)}
                className="inline-flex items-center justify-center gap-1.5 min-h-[38px] px-3 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-60 transition-colors"
              >
                {isBusyAction ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Wand2 className="w-3.5 h-3.5" />}
                <span className="truncate">Render #{targetHadith.hadith_number}</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={() => setActiveRoute("books")}
                className="inline-flex items-center justify-center gap-1.5 min-h-[38px] px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-elevated text-studio-text"
              >
                Import First PDF
              </button>
            )}
            <span className="text-[11px] text-studio-subtle truncate">
              {targetHadith ? `${targetHadith.grade} (${targetHadith.grade_source})` : "Add a Hadith first"}
            </span>
          </div>
        </div>
      </section>

      {/* Live Serial PDF Scan Progress Bar */}
      <BookIndexBar compact />

      {/* Interactive 6-Stage Pipeline Stepper */}
      <StudioCard className="space-y-3">
        <SectionTitle
          title="Production Pipeline"
          subtitle="Jump straight into any stage. Every output stays cached by content hash."
        />
        <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-2">
          {stages.map((st) => {
            const Icon = st.icon;
            return (
            <button
              key={st.route}
              type="button"
              onClick={() => setActiveRoute(st.route)}
              className="group w-full flex flex-col items-stretch p-3 rounded-control bg-studio-elevated border border-transparent hover:border-studio-border-strong text-left transition-colors gap-1.5"
            >
              <div className="flex items-center justify-between gap-1 w-full">
                <Icon className="w-4 h-4 text-studio-accent shrink-0" />
                <span
                  aria-hidden="true"
                  className={`w-2 h-2 rounded-full shrink-0 ${
                    st.done ? "bg-studio-verified" : "bg-studio-border-strong"
                  }`}
                />
              </div>
              <p className="text-xs font-semibold text-studio-text truncate">{st.label}</p>
              <p className="text-[11px] font-mono text-studio-subtle tabular-nums truncate">
                {st.metric}
              </p>
            </button>
            );
          })}
        </div>
      </StudioCard>

      {/* Balanced 2-Column Main Content Row */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left: Latest Export + QA Proof */}
        <StudioCard className="lg:col-span-7 space-y-4">
          <SectionTitle
            title="Latest Rendered Film"
            subtitle={
              latestExport
                ? `${latestExport.job_id} · ${formatBytes(latestExport.mp4_bytes)}${
                    latestExport.duration_sec ? ` · ${latestExport.duration_sec}s` : ""
                  }`
                : "No rendered MP4 in Vault yet"
            }
            action={
              latestExport ? (
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setActiveRoute("timeline")}
                    className="inline-flex items-center gap-1 min-h-[32px] px-2.5 rounded-control text-[11px] font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
                  >
                    <Clapperboard className="w-3 h-3" />
                    <span>Timeline</span>
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      latestExport.rel_path && void openVaultPath(latestExport.rel_path)
                    }
                    className="inline-flex items-center gap-1 min-h-[32px] px-2.5 rounded-control text-[11px] font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
                  >
                    <FolderOpen className="w-3 h-3" />
                    <span>Finder</span>
                  </button>
                </div>
              ) : undefined
            }
          />

          {latestExport ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div className="aspect-[9/16] max-h-[420px] mx-auto w-full rounded-control overflow-hidden bg-black border border-studio-border">
                <PosterVideo
                  src={latestExport.mp4_url}
                  poster={latestExport.poster_url}
                  label={`Play ${latestExport.job_id}`}
                />
              </div>
              <div className="flex flex-col justify-between gap-3">
                {latestExport.qa_thumb_url && (
                  <div className="aspect-[9/16] max-h-[368px] mx-auto w-full rounded-control overflow-hidden bg-black border border-studio-border">
                    <img
                      src={latestExport.qa_thumb_url}
                      alt={`16-frame QA contact sheet for ${latestExport.job_id}`}
                      className="w-full h-full object-contain"
                    />
                  </div>
                )}
                <button
                  type="button"
                  onClick={() => setActiveRoute("queue")}
                  className="w-full inline-flex items-center justify-center gap-1.5 min-h-[38px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-elevated hover:border-studio-border-strong text-studio-text"
                >
                  <span>Open Exports &amp; Publish</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          ) : (
            <EmptyState
              icon={<Film className="w-5 h-5" />}
              title="No rendered film yet"
              description="Lock a Hadith from your Vault and press Render to create your first 1080×1920 VideoToolbox Reel."
              action={
                <button
                  type="button"
                  onClick={() => setActiveRoute("vault")}
                  className="min-h-[38px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink"
                >
                  Open Hadith Vault
                </button>
              }
            />
          )}
        </StudioCard>

        {/* Right: Connections + Recent Activity */}
        <div className="lg:col-span-5 space-y-5">
          <StudioCard className="space-y-3">
            <SectionTitle
              title="Environment & API Health"
              subtitle="Read safely from .env.local (zero secrets sent to browser)."
              action={
                <button
                  type="button"
                  onClick={() => setActiveRoute("settings")}
                  className="text-xs font-medium text-studio-accent hover:underline"
                >
                  Configure
                </button>
              }
            />
            <ul className="divide-y divide-studio-border text-xs">
              {connections.map((c) => (
                <li key={c.label} className="flex items-center justify-between gap-2 py-2.5">
                  <span className="text-studio-text">{c.label}</span>
                  <Pill tone={c.ok ? (c.status === "DRAFT" ? "accent" : "verified") : "warning"}>
                    {c.ok && c.status !== "DRAFT" && <CheckCircle2 className="w-3 h-3" />}
                    <span>{c.status}</span>
                  </Pill>
                </li>
              ))}
            </ul>
          </StudioCard>

          <StudioCard className="space-y-3">
            <SectionTitle
              title="Recent Pipeline Runs"
              subtitle={pipelineJobs.length ? `${pipelineJobs.length} recorded stage(s)` : "No runs recorded yet"}
            />
            {pipelineJobs.length === 0 ? (
              <p className="text-xs text-studio-muted py-2">
                New renders and OCR extractions log their content-addressed checkpoint here.
              </p>
            ) : (
              <ul className="divide-y divide-studio-border text-xs">
                {pipelineJobs.slice(0, 5).map((j) => (
                  <li key={`${j.job_id}-${j.stage}`} className="py-2 flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-mono text-[11px] font-medium text-studio-text truncate">
                        {j.job_id} · {j.stage}
                      </p>
                      <p className="text-[11px] text-studio-subtle truncate">{j.hadith_id}</p>
                    </div>
                    <Pill tone={j.status === "COMPLETED" ? "verified" : j.status === "FAILED" ? "danger" : "neutral"}>
                      {j.status}
                    </Pill>
                  </li>
                ))}
              </ul>
            )}
          </StudioCard>
        </div>
      </div>
    </div>
  );
}
