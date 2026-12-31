import { useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Edit3,
  Eye,
  EyeOff,
  FileText,
  Loader2,
  Lock,
  Save,
  Search,
  Sparkles,
  Trash2,
  Wand2,
  X,
} from "lucide-react";
import { UI_COPY } from "../i18n/translations";
import { useStudioStore } from "../stores/studioStore";
import { apiUrl } from "../lib/apiBase";
import { BookIndexBar } from "../components/BookIndexBar";
import { ReferenceBadge } from "../components/ReferenceBadge";
import { EmptyState, Pill, StudioCard } from "../components/StudioUi";

export function HadithVaultPage() {
  const {
    hadiths,
    books,
    vaultExports,
    publishAttempts,
    selectedHadithId,
    settings,
    isLiveVault,
    isBusyAction,
    setSelectedHadithId,
    extractNextPages,
    approveHadithLive,
    updateHadithRecord,
    deleteHadithRecord,
    runOneClickReel,
    setActiveRoute,
  } = useStudioStore();
  const copy = UI_COPY[settings.locale];

  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("FRESH");
  const [vaultLimit, setVaultLimit] = useState(60);

  // Instant lookup sets: Published & Generated Hadiths automatically sink to the bottom!
  const { publishedIds, generatedIds } = useMemo(() => {
    const pubJobs = new Set(
      publishAttempts.filter((p) => p.status === "CONFIRMED").map((p) => p.job_id)
    );
    const genJobs = new Set(vaultExports.map((e) => e.job_id));
    const toHid = (jid: string) => (jid === "hadith11_cinema" ? "rs-১১" : jid.replace(/^job_/, ""));
    const pub = new Set<string>();
    const gen = new Set<string>();
    pubJobs.forEach((j) => pub.add(toHid(j)));
    genJobs.forEach((j) => gen.add(toHid(j)));
    vaultExports.forEach((e) => {
      if (e.hadith_id) gen.add(e.hadith_id);
    });
    return { publishedIds: pub, generatedIds: gen };
  }, [vaultExports, publishAttempts]);

  // Derive a clean, short Bangla title per Hadith (never alters verbatim DB text!)
  const getShortTitle = (h: (typeof hadiths)[number]): string => {
    const ch = (h.chapter_bn || "").trim();
    if (ch && ch !== h.book_name_bn && !ch.includes("রিয়াদুস সালেহীন") && ch.length <= 54) {
      return ch;
    }
    const raw = (h.bangla_translation || "").trim();
    const afterColon = raw.includes("বলেছেন") ? raw.split(/বলেছেন\s*[:：,—-]?\s*/)[1] || raw : raw;
    const stripped = afterColon
      .replace(/^\s*[০-৯0-9]+\s*[।.\-)]\s*/, "")
      .replace(/^.*?(?:বর্ণনা করেন|বলেন|ইরশাদ করেছেন|শুনেছি যে)\s*[:：,—-]?\s*/, "")
      .trim();
    const clean = (stripped || raw).replace(/\s+/g, " ");
    return clean.length > 48 ? `${clean.slice(0, 48).trim()}…` : clean;
  };

  // Live duplicate detector: exact SHA / normalized text prefix / repeated bare number
  const duplicateIds = useMemo(() => {
    const byFingerprint = new Map<string, string[]>();
    const byNum = new Map<string, string[]>();
    for (const h of hadiths) {
      const fp = (h.bangla_translation || "")
        .replace(/[\s০-৯0-9।.,;:'"()[\]{}\-—]/g, "")
        .slice(0, 72);
      if (fp.length >= 24) {
        const arr = byFingerprint.get(fp) || [];
        arr.push(h.id);
        byFingerprint.set(fp, arr);
      }
      const numKey = (h.hadith_number || "").replace(/\s*\(পৃ\..*?\)/g, "").trim();
      if (numKey) {
        const narr = byNum.get(numKey) || [];
        narr.push(h.id);
        byNum.set(numKey, narr);
      }
    }
    const dupSet = new Set<string>();
    for (const arr of byFingerprint.values()) {
      if (arr.length > 1) arr.forEach((id) => dupSet.add(id));
    }
    for (const arr of byNum.values()) {
      if (arr.length > 1) arr.forEach((id) => dupSet.add(id));
    }
    return dupSet;
  }, [hadiths]);

  const toSortKey = (num: string, fallbackPage: number): number => {
    const bn = "০১২৩৪৫৬৭৮৯";
    const ascii = (num || "")
      .replace(/\s*\(পৃ\..*?\)/g, "")
      .split("")
      .map((c) => {
        const idx = bn.indexOf(c);
        return idx >= 0 ? String(idx) : c;
      })
      .join("")
      .replace(/[^0-9]/g, "");
    const n = Number(ascii);
    return Number.isFinite(n) && n > 0 ? n : 10000 + (fallbackPage || 0);
  };
  const [showPdfScan, setShowPdfScan] = useState(true);
  const [scanPageOffset, setScanPageOffset] = useState(0);
  const [extractPageInput, setExtractPageInput] = useState("");
  const [editing, setEditing] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const [draftBn, setDraftBn] = useState("");
  const [draftAr, setDraftAr] = useState("");
  const [draftNarrator, setDraftNarrator] = useState("");
  const [draftGrade, setDraftGrade] = useState("সহীহ");
  const [draftGradeSource, setDraftGradeSource] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return hadiths
      .filter((h) => {
        const isDone = publishedIds.has(h.id) || generatedIds.has(h.id);
        if (statusFilter === "FRESH") {
          if (isDone) return false;
        } else if (statusFilter === "DONE") {
          if (!isDone) return false;
        } else if (statusFilter === "DUPLICATES") {
          if (!duplicateIds.has(h.id)) return false;
        } else if (statusFilter !== "ALL" && h.verification_status !== statusFilter) {
          return false;
        }
        if (!q) return true;
        return (
          h.hadith_number.toLowerCase().includes(q) ||
          h.narrator_bn.toLowerCase().includes(q) ||
          h.chapter_bn.toLowerCase().includes(q) ||
          h.bangla_translation.toLowerCase().includes(q) ||
          h.grade_source.toLowerCase().includes(q)
        );
      })
      .sort((a, b) => {
        // Always push already-generated & already-published Hadiths cleanly to the BOTTOM!
        const rank = (id: string) => (publishedIds.has(id) ? 2 : generatedIds.has(id) ? 1 : 0);
        const dr = rank(a.id) - rank(b.id);
        if (dr !== 0) return dr;
        return toSortKey(a.hadith_number, a.source_pdf_page) - toSortKey(b.hadith_number, b.source_pdf_page);
      });
  }, [hadiths, query, statusFilter, duplicateIds, publishedIds, generatedIds]);

  const selected =
    hadiths.find((h) => h.id === selectedHadithId) ?? filtered[0] ?? hadiths[0];
  const primaryBook = books[0];

  useEffect(() => {
    setScanPageOffset(0);
    setEditing(false);
    if (selected) {
      setDraftBn(selected.bangla_translation);
      setDraftAr(selected.arabic_text);
      setDraftNarrator(selected.narrator_bn);
      setDraftGrade(selected.grade);
      setDraftGradeSource(selected.grade_source);
    }
  }, [selected?.id]);

  const handleSaveEdit = async () => {
    if (!selected) return;
    const ok = await updateHadithRecord(selected.id, {
      bangla_translation: draftBn,
      arabic_text: draftAr,
      narrator_bn: draftNarrator,
      grade: draftGrade as typeof selected.grade,
      grade_source: draftGradeSource,
    });
    if (ok) setEditing(false);
  };

  const handleExtract = () => {
    const startNum = Number(extractPageInput);
    const startPage = Number.isFinite(startNum) && startNum > 0 ? startNum : undefined;
    void extractNextPages(primaryBook?.file_name ?? "168_riyadus_saleheen_1-4.pdf", startPage, 2);
  };

  const pdfPageToShow = selected ? Math.max(1, selected.source_pdf_page + scanPageOffset) : 1;

  return (
    <div className="space-y-4">
      {/* Live Serial PDF Scan Progress Bar (RUNNING / PAUSED / Resume / Pause) */}
      <BookIndexBar />

      {/* Compact Vault Action Bar */}
      <StudioCard className="p-3.5 sm:p-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold font-bangla text-studio-text truncate">
                {primaryBook?.title_bn ?? "Hadith Vault"}
              </h2>
              {isLiveVault && <Pill tone="verified">SQLite · {hadiths.length}</Pill>}
            </div>
            <p className="text-[11px] font-mono text-studio-subtle truncate">
              {primaryBook?.file_name ?? "No PDF imported"} · {primaryBook?.pages ?? 0} pages
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <input
              type="number"
              min={1}
              max={primaryBook?.pages || 999}
              placeholder="Auto page"
              aria-label="Start page for OCR extraction"
              value={extractPageInput}
              onChange={(e) => setExtractPageInput(e.target.value)}
              className="w-28 min-h-[36px] px-2.5 rounded-control text-xs font-mono bg-studio-bg border border-studio-border text-studio-text"
            />
            <button
              type="button"
              disabled={isBusyAction || !primaryBook}
              onClick={handleExtract}
              className="inline-flex items-center justify-center gap-1.5 min-h-[36px] px-3 rounded-control text-xs font-semibold border border-studio-border-strong bg-studio-elevated hover:border-studio-accent text-studio-text disabled:opacity-50"
            >
              {isBusyAction ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5 text-studio-accent" />}
              <span>Extract 2 Pages</span>
            </button>
            {selected && (
              <button
                type="button"
                disabled={isBusyAction}
                onClick={() => void runOneClickReel(selected.id)}
                className="inline-flex items-center justify-center gap-1.5 min-h-[36px] px-3.5 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-50"
              >
                <Wand2 className="w-3.5 h-3.5" />
                <span>Generate Reel</span>
              </button>
            )}
          </div>
        </div>
      </StudioCard>

      {/* Master-Detail Split */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        {/* Left List */}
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
              aria-label="Filter verification status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="min-h-[36px] px-2 rounded-control text-xs bg-studio-bg border border-studio-border text-studio-text shrink-0"
            >
              <option value="FRESH">Fresh Only ({hadiths.filter((h) => !publishedIds.has(h.id) && !generatedIds.has(h.id)).length})</option>
              <option value="ALL">All ({hadiths.length})</option>
              <option value="DONE">Done / Published ({hadiths.filter((h) => publishedIds.has(h.id) || generatedIds.has(h.id)).length})</option>
              <option value="LOCKED">Locked</option>
              <option value="VERIFIED">Verified</option>
              <option value="RAW">Raw</option>
              <option value="DUPLICATES">Duplicates ({duplicateIds.size})</option>
            </select>
          </div>

          <div className="studio-scroll space-y-1.5 max-h-[640px] overflow-y-auto pr-0.5">
            {filtered.length === 0 ? (
              <p className="text-xs text-studio-muted p-4 text-center">No matching Hadiths.</p>
            ) : (
              <>
                {filtered.slice(0, vaultLimit).map((item, idx) => {
                  const active = selected?.id === item.id;
                  const isDup = duplicateIds.has(item.id);
                  const shortTitle = getShortTitle(item);
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setSelectedHadithId(item.id)}
                      className={`w-full p-3 rounded-control border text-left transition-colors space-y-1 ${
                        active
                          ? "bg-studio-accent-soft border-studio-accent"
                          : "bg-studio-elevated border-transparent hover:border-studio-border-strong"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[11px] font-semibold text-studio-text truncate">
                          {String(idx + 1).padStart(2, "0")}. হাদিস #{item.hadith_number} · p.{item.source_pdf_page}
                        </span>
                        <div className="flex items-center gap-1 shrink-0">
                          {publishedIds.has(item.id) && <Pill tone="verified">PUBLISHED</Pill>}
                          {!publishedIds.has(item.id) && generatedIds.has(item.id) && <Pill tone="accent">READY</Pill>}
                          {isDup && <Pill tone="danger">Dup?</Pill>}
                          <Pill tone={item.verification_status === "LOCKED" ? "verified" : "warning"}>
                            {item.verification_status === "LOCKED" && <Lock className="w-2.5 h-2.5" />}
                            {item.verification_status}
                          </Pill>
                        </div>
                      </div>
                      <p className="text-xs font-semibold font-bangla text-studio-text line-clamp-1 leading-snug">
                        {shortTitle}
                      </p>
                      <p className="text-[11px] font-bangla text-studio-subtle truncate">
                        {item.grade} ({item.grade_source})
                      </p>
                    </button>
                  );
                })}
                {filtered.length > vaultLimit && (
                  <button
                    type="button"
                    onClick={() => setVaultLimit((n) => n + 80)}
                    className="w-full min-h-[34px] rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
                  >
                    Show more ({filtered.length - vaultLimit} remaining)
                  </button>
                )}
              </>
            )}
          </div>
        </StudioCard>

        {/* Right Reader + OCR Verification Editor + Side-by-Side PDF Proof */}
        {!selected ? (
          <StudioCard className="lg:col-span-8">
            <EmptyState
              icon={<FileText className="w-5 h-5" />}
              title="Vault is empty"
              description="Extract pages from a registered PDF in Book Library to start verifying Hadiths."
            />
          </StudioCard>
        ) : (
          <StudioCard className="lg:col-span-8 p-4 sm:p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-studio-border">
              <ReferenceBadge
                bookNameBn={selected.book_name_bn}
                hadithNumber={selected.hadith_number}
                grade={selected.grade}
                gradeSource={selected.grade_source}
              />

              <div className="flex flex-wrap items-center gap-1.5">
                {!editing ? (
                  <button
                    type="button"
                    onClick={() => setEditing(true)}
                    className="inline-flex items-center gap-1 min-h-[32px] px-2.5 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
                  >
                    <Edit3 className="w-3 h-3" />
                    <span>Edit OCR</span>
                  </button>
                ) : (
                  <>
                    <button
                      type="button"
                      onClick={() => void handleSaveEdit()}
                      className="inline-flex items-center gap-1 min-h-[32px] px-2.5 rounded-control text-xs font-semibold bg-studio-verified text-white"
                    >
                      <Save className="w-3 h-3" />
                      <span>Save</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditing(false)}
                      className="inline-flex items-center gap-1 min-h-[32px] px-2 rounded-control text-xs border border-studio-border text-studio-muted"
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </>
                )}

                {selected.verification_status !== "LOCKED" && (
                  <button
                    type="button"
                    onClick={() => void approveHadithLive(selected.id)}
                    className="inline-flex items-center gap-1 min-h-[32px] px-2.5 rounded-control text-xs font-semibold bg-studio-verified-soft text-studio-verified hover:opacity-90"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    <span>Lock</span>
                  </button>
                )}

                <button
                  type="button"
                  onClick={() => setActiveRoute("script_review")}
                  className="inline-flex items-center gap-1 min-h-[32px] px-2.5 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
                >
                  <FileText className="w-3 h-3" />
                  <span>Script</span>
                </button>

                <button
                  type="button"
                  onClick={() => setShowPdfScan((v) => !v)}
                  className="inline-flex items-center gap-1 min-h-[32px] px-2.5 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-muted"
                >
                  {showPdfScan ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                  <span className="hidden sm:inline">{showPdfScan ? "Hide Scan" : "Show Scan"}</span>
                </button>

                {confirmDeleteId === selected.id ? (
                  <div className="inline-flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => {
                        setConfirmDeleteId(null);
                        void deleteHadithRecord(selected.id);
                      }}
                      className="min-h-[32px] px-2.5 rounded-control text-xs font-semibold bg-studio-danger text-white"
                    >
                      Confirm
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteId(null)}
                      className="min-h-[32px] px-2 rounded-control text-xs border border-studio-border text-studio-muted"
                    >
                      Cancel
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    aria-label={`Delete Hadith ${selected.hadith_number}`}
                    onClick={() => setConfirmDeleteId(selected.id)}
                    className="inline-flex items-center justify-center min-w-[32px] min-h-[32px] rounded-control text-studio-muted hover:text-studio-danger hover:bg-studio-danger-soft"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            </div>

            <div className={`grid grid-cols-1 gap-4 items-start ${showPdfScan ? "xl:grid-cols-2" : ""}`}>
              {/* Verbatim Text / Editor */}
              <div className="space-y-3 min-w-0">
                {editing ? (
                  <div className="space-y-3">
                    <div className="space-y-1">
                      <label className="text-[11px] font-medium text-studio-muted">Arabic Matn</label>
                      <textarea
                        dir="rtl"
                        lang="ar"
                        rows={4}
                        value={draftAr}
                        onChange={(e) => setDraftAr(e.target.value)}
                        className="w-full p-3 rounded-control font-arabic text-base bg-studio-bg border border-studio-border text-studio-text"
                      />
                    </div>
                    <div className="space-y-1">
                      <label className="text-[11px] font-medium text-studio-muted">Bangla Translation</label>
                      <textarea
                        lang="bn"
                        rows={6}
                        value={draftBn}
                        onChange={(e) => setDraftBn(e.target.value)}
                        className="w-full p-3 rounded-control font-bangla text-sm bg-studio-bg border border-studio-border text-studio-text leading-relaxed"
                      />
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      <div className="space-y-1">
                        <label className="text-[11px] font-medium text-studio-muted">Narrator</label>
                        <input
                          type="text"
                          value={draftNarrator}
                          onChange={(e) => setDraftNarrator(e.target.value)}
                          className="w-full min-h-[36px] px-2.5 rounded-control text-xs font-bangla bg-studio-bg border border-studio-border"
                        />
                      </div>
                      <div className="space-y-1">
                        <label className="text-[11px] font-medium text-studio-muted">Grade</label>
                        <select
                          value={draftGrade}
                          onChange={(e) => setDraftGrade(e.target.value)}
                          className="w-full min-h-[36px] px-2.5 rounded-control text-xs font-bangla bg-studio-bg border border-studio-border"
                        >
                          <option value="সহীহ">সহীহ</option>
                          <option value="মুত্তাফাকুন আলাইহি">মুত্তাফাকুন আলাইহি</option>
                          <option value="হাসান">হাসান</option>
                          <option value="যঈফ">যঈফ</option>
                          <option value="অনির্ধারিত">অনির্ধারিত</option>
                        </select>
                      </div>
                    </div>
                    <div className="space-y-1">
                      <label className="text-[11px] font-medium text-studio-muted">
                        Grade Source (required — never bare grade)
                      </label>
                      <input
                        type="text"
                        value={draftGradeSource}
                        onChange={(e) => setDraftGradeSource(e.target.value)}
                        className="w-full min-h-[36px] px-2.5 rounded-control text-xs font-bangla bg-studio-bg border border-studio-border"
                      />
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="p-4 rounded-control bg-studio-elevated space-y-1.5">
                      <p className="text-[11px] text-studio-subtle">Arabic matn (verbatim)</p>
                      <p dir="rtl" lang="ar" className="font-arabic text-lg leading-loose text-studio-text text-right">
                        {selected.arabic_text}
                      </p>
                    </div>

                    <div className="p-4 rounded-control bg-studio-elevated space-y-1.5">
                      <p className="text-[11px] text-studio-subtle">Bangla translation</p>
                      <p lang="bn" className="font-bangla text-sm leading-relaxed text-studio-text">
                        {selected.bangla_translation}
                      </p>
                    </div>

                    <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-[11px] pt-1">
                      <div>
                        <dt className="text-studio-subtle">Narrator</dt>
                        <dd className="font-bangla text-studio-text truncate">{selected.narrator_bn}</dd>
                      </div>
                      <div>
                        <dt className="text-studio-subtle">Source page</dt>
                        <dd className="font-mono text-studio-text tabular-nums">
                          PDF p.{selected.source_pdf_page}
                          {selected.printed_page ? ` · Book p.${selected.printed_page}` : ""}
                        </dd>
                      </div>
                      <div className="col-span-2">
                        <dt className="text-studio-subtle">SHA-256</dt>
                        <dd className="font-mono text-studio-muted truncate">{selected.sha256_hash}</dd>
                      </div>
                    </dl>
                  </>
                )}
              </div>

              {/* Side-by-Side PDF Proof with Page Flipper */}
              {showPdfScan && (
                <div className="rounded-control border border-studio-border bg-studio-elevated overflow-hidden">
                  <div className="px-3 py-1.5 border-b border-studio-border text-[11px] font-mono text-studio-subtle flex items-center justify-between gap-2">
                    <span className="truncate">{selected.source_pdf_file}</span>
                    <div className="flex items-center gap-1 shrink-0">
                      <button
                        type="button"
                        aria-label="Previous scan page"
                        onClick={() => setScanPageOffset((o) => o - 1)}
                        className="p-1 rounded hover:bg-studio-surface"
                      >
                        <ChevronLeft className="w-3.5 h-3.5" />
                      </button>
                      <span className="tabular-nums text-studio-text font-semibold">
                        p.{pdfPageToShow}
                      </span>
                      <button
                        type="button"
                        aria-label="Next scan page"
                        onClick={() => setScanPageOffset((o) => o + 1)}
                        className="p-1 rounded hover:bg-studio-surface"
                      >
                        <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                  <img
                    src={apiUrl(`/api/pdf-page?file=${encodeURIComponent(selected.source_pdf_file)}&page=${pdfPageToShow}`)}
                    alt={`Scanned PDF page ${pdfPageToShow}`}
                    className="w-full max-h-[560px] object-contain bg-white"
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
