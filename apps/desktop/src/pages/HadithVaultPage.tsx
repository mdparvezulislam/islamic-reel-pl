import { useMemo, useState } from "react";
import {
  BookOpen,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Search,
  Sparkles,
  Wand2,
} from "lucide-react";
import { UI_COPY } from "../i18n/translations";
import { useStudioStore } from "../stores/studioStore";
import { ReferenceBadge } from "../components/ReferenceBadge";
import { Pill, StudioCard } from "../components/StudioUi";

export function HadithVaultPage() {
  const {
    hadiths,
    books,
    selectedHadithId,
    settings,
    isLiveVault,
    isBusyAction,
    setSelectedHadithId,
    extractNextPages,
    approveHadithLive,
    runOneClickReel,
  } = useStudioStore();
  const copy = UI_COPY[settings.locale];

  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [showPdfScan, setShowPdfScan] = useState(true);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return hadiths.filter((h) => {
      if (statusFilter !== "ALL" && h.verification_status !== statusFilter) return false;
      if (!q) return true;
      return (
        h.hadith_number.toLowerCase().includes(q) ||
        h.narrator_bn.toLowerCase().includes(q) ||
        h.chapter_bn.toLowerCase().includes(q) ||
        h.bangla_translation.toLowerCase().includes(q) ||
        h.grade_source.toLowerCase().includes(q)
      );
    });
  }, [hadiths, query, statusFilter]);

  const selected =
    hadiths.find((h) => h.id === selectedHadithId) ?? filtered[0] ?? hadiths[0];
  const primaryBook = books[0];

  return (
    <div className="space-y-4">
      {/* Compact Live Book Header Bar */}
      <StudioCard className="p-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="flex items-start sm:items-center gap-3 min-w-0">
            <span className="w-10 h-10 rounded-control bg-studio-verified-soft border border-studio-verified/30 flex items-center justify-center shrink-0">
              <BookOpen className="w-5 h-5 text-studio-verified" />
            </span>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm font-semibold font-bangla text-studio-text truncate">
                  {primaryBook?.title_bn ?? "Hadith Vault"}
                </h2>
                {isLiveVault && <Pill tone="verified">LIVE SQLITE</Pill>}
              </div>
              <p className="text-[11px] font-mono text-studio-subtle truncate">
                {primaryBook?.file_name} · {primaryBook?.pages} pages · {hadiths.length} extracted
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              disabled={isBusyAction}
              onClick={() =>
                void extractNextPages(primaryBook?.file_name ?? "168_riyadus_saleheen_1-4.pdf", undefined, 2)
              }
              className="inline-flex items-center justify-center gap-1.5 min-h-[38px] px-3.5 rounded-control text-xs font-semibold border border-studio-border bg-studio-elevated hover:border-studio-accent text-studio-text disabled:opacity-60 transition-colors"
            >
              {isBusyAction ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Sparkles className="w-3.5 h-3.5 text-studio-accent" />
              )}
              <span>Extract Next 2 Pages</span>
            </button>

            {selected && (
              <button
                type="button"
                disabled={isBusyAction}
                onClick={() => void runOneClickReel(selected.id)}
                className="inline-flex items-center justify-center gap-1.5 min-h-[38px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-60 transition-colors"
              >
                {isBusyAction ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Wand2 className="w-3.5 h-3.5" />
                )}
                <span>Generate Video</span>
              </button>
            )}
          </div>
        </div>
      </StudioCard>

      {/* Balanced Desktop-First Master/Detail Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        {/* Left Compact List */}
        <StudioCard className="lg:col-span-4 p-3 space-y-3">
          <div className="flex items-center gap-2">
            <div className="relative flex-1 min-w-0">
              <Search className="w-3.5 h-3.5 text-studio-subtle absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={copy.searchPlaceholder}
                className="w-full min-h-[36px] pl-8 pr-2.5 rounded-control text-xs bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>
            <select
              aria-label="Filter status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="min-h-[36px] px-2 rounded-control text-xs bg-studio-bg border border-studio-border text-studio-text shrink-0"
            >
              <option value="ALL">All</option>
              <option value="LOCKED">LOCKED</option>
              <option value="RAW">RAW</option>
            </select>
          </div>

          <div className="space-y-1.5 max-h-[640px] overflow-y-auto pr-0.5">
            {filtered.length === 0 ? (
              <p className="text-xs text-studio-muted p-4 text-center">No matching Hadiths.</p>
            ) : (
              filtered.map((item) => {
                const active = selected?.id === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setSelectedHadithId(item.id)}
                    className={`w-full p-3 rounded-control border text-left transition-colors space-y-1 ${
                      active
                        ? "bg-studio-accent-soft border-studio-accent/60"
                        : "bg-studio-elevated border-studio-border hover:border-studio-border-strong"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-studio-accent">
                        #{item.hadith_number} · p.{item.source_pdf_page}
                      </span>
                      <Pill tone={item.verification_status === "LOCKED" ? "verified" : "warning"}>
                        {item.verification_status === "LOCKED" ? (
                          <span className="inline-flex items-center gap-1">
                            <Lock className="w-2.5 h-2.5" />
                            LOCKED
                          </span>
                        ) : (
                          item.verification_status
                        )}
                      </Pill>
                    </div>
                    <p className="text-xs font-bangla text-studio-text line-clamp-2 leading-snug">
                      {item.bangla_translation}
                    </p>
                    <p className="text-[11px] font-bangla text-studio-muted truncate">
                      {item.grade} ({item.grade_source})
                    </p>
                  </button>
                );
              })
            )}
          </div>
        </StudioCard>

        {/* Right Spacious Reader + Side-by-Side PDF Proof */}
        {selected && (
          <StudioCard className="lg:col-span-8 p-4 sm:p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-studio-border">
              <ReferenceBadge
                bookNameBn={selected.book_name_bn}
                hadithNumber={selected.hadith_number}
                grade={selected.grade}
                gradeSource={selected.grade_source}
              />
              <div className="flex items-center gap-2">
                {selected.verification_status !== "LOCKED" && (
                  <button
                    type="button"
                    onClick={() => void approveHadithLive(selected.id)}
                    className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-semibold border border-studio-verified/40 bg-studio-verified-soft text-studio-verified hover:opacity-90"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    <span>Approve &amp; Lock</span>
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setShowPdfScan((v) => !v)}
                  className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-elevated text-studio-muted hover:text-studio-text"
                >
                  {showPdfScan ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                  <span>{showPdfScan ? "Hide PDF Scan" : "Show PDF Scan"}</span>
                </button>
              </div>
            </div>

            <div className={`grid grid-cols-1 gap-4 ${showPdfScan ? "xl:grid-cols-2" : ""}`}>
              {/* Structured Text Panel */}
              <div className="space-y-3 min-w-0">
                <div className="p-3.5 rounded-control bg-studio-elevated border border-studio-border">
                  <p className="text-[11px] font-mono uppercase tracking-wide text-studio-subtle mb-1">
                    Arabic Matn (Verbatim)
                  </p>
                  <p
                    dir="rtl"
                    lang="ar"
                    className="font-arabic text-lg leading-loose text-studio-text"
                  >
                    {selected.arabic_text}
                  </p>
                </div>

                <div className="p-3.5 rounded-control bg-studio-elevated border border-studio-border space-y-2">
                  <p className="text-[11px] font-mono uppercase tracking-wide text-studio-subtle">
                    Bangla Translation
                  </p>
                  <p lang="bn" className="font-bangla text-sm leading-relaxed text-studio-text">
                    {selected.bangla_translation}
                  </p>
                </div>

                <div className="grid grid-cols-2 gap-2 text-[11px] font-mono text-studio-muted p-3 rounded-control bg-studio-bg border border-studio-border">
                  <div className="truncate">Narrator: {selected.narrator_bn}</div>
                  <div className="truncate">
                    PDF p.{selected.source_pdf_page}
                    {selected.printed_page ? ` · Book p.${selected.printed_page}` : ""}
                  </div>
                  <div className="col-span-2 truncate text-studio-subtle">
                    SHA-256: {selected.sha256_hash}
                  </div>
                </div>
              </div>

              {/* Scanned Source PDF Page Proof */}
              {showPdfScan && (
                <div className="rounded-control border border-studio-border bg-white overflow-hidden flex flex-col">
                  <div className="px-3 py-1.5 bg-studio-elevated border-b border-studio-border text-[11px] font-mono text-studio-subtle flex items-center justify-between">
                    <span className="truncate">{selected.source_pdf_file}</span>
                    <span className="shrink-0">p.{selected.source_pdf_page}</span>
                  </div>
                  <img
                    src={`/api/pdf-page?file=${encodeURIComponent(selected.source_pdf_file)}&page=${selected.source_pdf_page}`}
                    alt={`Scanned PDF page ${selected.source_pdf_page}`}
                    className="w-full max-h-[540px] object-contain bg-white"
                  />
                </div>
              )}
            </div>
          </StudioCard>
        )}
      </div>
    </div>
  );
}
