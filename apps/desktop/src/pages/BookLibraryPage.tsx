import React, { useRef, useState } from "react";
import {
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Eye,
  FileText,
  Loader2,
  Sparkles,
  UploadCloud,
  X,
} from "lucide-react";
import type { PdfMode } from "../data/demoData";
import { useStudioStore } from "../stores/studioStore";
import { apiUrl } from "../lib/apiBase";
import { EmptyState, Pill, SectionTitle, StudioCard } from "../components/StudioUi";

const PDF_MODE_LABELS: Record<PdfMode, { label: string; tone: "verified" | "warning" | "rose" }> = {
  text_unicode: { label: "Unicode Text", tone: "verified" },
  scanned: { label: "Scanned OCR", tone: "warning" },
  mixed_bijoy: { label: "Bijoy Legacy", tone: "rose" },
};

export function BookLibraryPage() {
  const {
    books,
    indexProgress,
    isBusyAction,
    isLiveVault,
    importPdfFile,
    extractNextPages,
    startBookIndexer,
    pauseBookIndexer,
    setActiveRoute,
  } = useStudioStore();
  const [batchSize, setBatchSize] = useState(25);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [titleEn, setTitleEn] = useState("");
  const [titleBn, setTitleBn] = useState("");
  const [edition, setEdition] = useState("1st Local Verified Copy");
  const [pdfMode, setPdfMode] = useState<PdfMode>("scanned");
  const [previewBook, setPreviewBook] = useState<{ file: string; pages: number; title: string } | null>(null);
  const [previewPage, setPreviewPage] = useState(1);

  const pickFile = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const f = files[0];
    setSelectedFile(f);
    if (!titleEn) setTitleEn(f.name.replace(/\.pdf$/i, "").replace(/[_-]+/g, " "));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) return;
    const ok = await importPdfFile(selectedFile, {
      titleEn: titleEn.trim() || selectedFile.name.replace(/\.pdf$/i, ""),
      titleBn: titleBn.trim() || titleEn.trim() || selectedFile.name,
      edition: edition.trim() || "Local Copy",
      mode: pdfMode,
    });
    if (ok) {
      setSelectedFile(null);
      setTitleEn("");
      setTitleBn("");
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        {/* Real Binary PDF Upload Form */}
        <StudioCard className="xl:col-span-5 space-y-4">
          <SectionTitle
            title="Import Verified Hadith PDF"
            subtitle="Copies the real PDF into vault/books_pdf/ and registers page count in SQLite (max 120 MB)."
          />

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              pickFile(e.dataTransfer.files);
            }}
            className={`p-5 rounded-card border-2 border-dashed text-center space-y-2 transition-colors ${
              dragging
                ? "border-studio-accent bg-studio-accent-soft"
                : "border-studio-border-strong bg-studio-elevated"
            }`}
          >
            <UploadCloud className="w-6 h-6 mx-auto text-studio-accent" />
            <p className="text-xs font-medium text-studio-text">
              {selectedFile ? selectedFile.name : "Drop a Hadith PDF here"}
            </p>
            <p className="text-[11px] font-mono text-studio-subtle">
              {selectedFile
                ? `${(selectedFile.size / (1024 * 1024)).toFixed(2)} MB ready to upload`
                : "Accepts .pdf (Unicode, Scanned, or Bijoy SutonnyMJ)"}
            </p>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,application/pdf"
              aria-label="Choose Hadith PDF"
              className="sr-only"
              onChange={(e) => pickFile(e.target.files)}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="inline-flex items-center justify-center min-h-[36px] px-3.5 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface text-studio-text hover:border-studio-accent"
            >
              Browse Local PDF
            </button>
          </div>

          <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3">
            <div className="space-y-1">
              <label htmlFor="book-title-en" className="block text-xs font-medium text-studio-muted">
                Title (English)
              </label>
              <input
                id="book-title-en"
                type="text"
                value={titleEn}
                onChange={(e) => setTitleEn(e.target.value)}
                placeholder="e.g. Sahih al-Bukhari Vol 1"
                className="w-full min-h-[38px] px-3 rounded-control text-sm bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="book-title-bn" className="block text-xs font-medium text-studio-muted">
                Title (Bangla)
              </label>
              <input
                id="book-title-bn"
                type="text"
                value={titleBn}
                onChange={(e) => setTitleBn(e.target.value)}
                placeholder="যেমন: সহীহ বুখারী (১ম খণ্ড)"
                className="w-full min-h-[38px] px-3 rounded-control text-sm font-bangla bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1">
                <label htmlFor="book-mode" className="block text-xs font-medium text-studio-muted">
                  Extraction Mode
                </label>
                <select
                  id="book-mode"
                  value={pdfMode}
                  onChange={(e) => setPdfMode(e.target.value as PdfMode)}
                  className="w-full min-h-[38px] px-2.5 rounded-control text-xs bg-studio-bg border border-studio-border text-studio-text"
                >
                  <option value="scanned">Scanned (Vision / Tesseract)</option>
                  <option value="text_unicode">Unicode Text</option>
                  <option value="mixed_bijoy">Mixed Bijoy (SutonnyMJ)</option>
                </select>
              </div>
              <div className="space-y-1">
                <label htmlFor="book-edition" className="block text-xs font-medium text-studio-muted">
                  Edition Label
                </label>
                <input
                  id="book-edition"
                  type="text"
                  value={edition}
                  onChange={(e) => setEdition(e.target.value)}
                  className="w-full min-h-[38px] px-3 rounded-control text-xs bg-studio-bg border border-studio-border text-studio-text"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={!selectedFile || isBusyAction || !isLiveVault}
              className="w-full inline-flex items-center justify-center gap-2 min-h-[42px] rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-50 transition-colors"
            >
              {isBusyAction ? <Loader2 className="w-4 h-4 animate-spin" /> : <UploadCloud className="w-4 h-4" />}
              <span>{selectedFile ? "Upload & Register PDF" : "Select a PDF file first"}</span>
            </button>
          </form>
        </StudioCard>

        {/* Protected Vault Library */}
        <StudioCard className="xl:col-span-7 space-y-4">
          <SectionTitle
            title={`Protected Vault Library (${books.length})`}
            subtitle="Tier-3 protected PDFs — never auto-deleted by Storage Janitor."
          />

          {books.length === 0 ? (
            <EmptyState
              icon={<BookOpen className="w-5 h-5" />}
              title="No PDF books registered"
              description="Upload a verified Bangla/Arabic Hadith PDF on the left to begin page-by-page extraction."
            />
          ) : (
            <div className="divide-y divide-studio-border">
              {books.map((book) => {
                const modeInfo = PDF_MODE_LABELS[book.pdf_mode] ?? PDF_MODE_LABELS.scanned;
                const prog = indexProgress.find((p) => p.pdf_file === book.file_name);
                const isRunning = prog?.status === "RUNNING";
                return (
                  <article
                    key={book.id}
                    className="py-4 first:pt-1 last:pb-1 space-y-3"
                  >
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="text-sm font-semibold font-bangla text-studio-text truncate">
                            {book.title_bn}
                          </h3>
                          <Pill tone={modeInfo.tone}>{modeInfo.label}</Pill>
                          {prog && (
                            <Pill
                              tone={
                                prog.status === "COMPLETED"
                                  ? "verified"
                                  : isRunning
                                    ? "accent"
                                    : "warning"
                              }
                            >
                              {prog.status}
                            </Pill>
                          )}
                        </div>
                        <p className="text-xs text-studio-muted truncate">{book.title_en}</p>
                        <p className="text-[11px] font-mono text-studio-subtle flex flex-wrap items-center gap-1.5">
                          <FileText className="w-3 h-3 shrink-0" />
                          <span className="truncate">{book.file_name}</span>
                          <span>·</span>
                          <span className="tabular-nums">{book.pages} pages</span>
                          <span>·</span>
                          <span>{book.edition}</span>
                        </p>
                      </div>

                      <div className="flex flex-wrap items-center gap-2 shrink-0">
                        <button
                          type="button"
                          onClick={() => {
                            setPreviewBook({ file: book.file_name, pages: book.pages || 100, title: book.title_bn });
                            setPreviewPage(1);
                          }}
                          className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-medium border border-studio-border bg-studio-surface hover:bg-studio-elevated text-studio-text"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          <span>Browse</span>
                        </button>
                        <select
                          aria-label="Pages per serial batch"
                          value={batchSize}
                          onChange={(e) => setBatchSize(Number(e.target.value))}
                          className="min-h-[34px] px-2 rounded-control text-xs font-mono bg-studio-bg border border-studio-border"
                        >
                          <option value={10}>10p batch</option>
                          <option value={25}>25p batch</option>
                          <option value={50}>50p batch</option>
                          <option value={100}>100p batch</option>
                          <option value={0}>All remaining</option>
                        </select>
                        {isRunning ? (
                          <button
                            type="button"
                            onClick={() => void pauseBookIndexer(book.file_name)}
                            className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-semibold bg-studio-warning-soft text-studio-warning"
                          >
                            <Loader2 className="w-3.5 h-3.5 animate-spin" />
                            <span>Pause</span>
                          </button>
                        ) : (
                          <button
                            type="button"
                            disabled={!isLiveVault}
                            onClick={() => void startBookIndexer(book.file_name, undefined, batchSize)}
                            className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-50"
                          >
                            <Sparkles className="w-3.5 h-3.5" />
                            <span>{prog && prog.last_completed_page > 0 ? "Resume Serial Scan" : "Start Serial Scan"}</span>
                          </button>
                        )}
                      </div>
                    </div>

                    {/* Serial Background Progress Bar */}
                    {prog && (
                      <div className="p-3 rounded-control bg-studio-elevated space-y-1.5 text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-mono text-[11px] text-studio-text tabular-nums">
                            Page {prog.last_completed_page}/{prog.total_pages} ({prog.pct}%) · {prog.hadiths_found} Hadiths · {prog.pages_skipped} skipped
                          </span>
                          <button
                            type="button"
                            onClick={() => setActiveRoute("vault")}
                            className="text-[11px] font-medium text-studio-accent hover:underline"
                          >
                            View in Vault →
                          </button>
                        </div>
                        <div className="h-1.5 w-full rounded-full bg-studio-surface overflow-hidden">
                          <div
                            className="h-full rounded-full bg-studio-accent transition-all duration-300"
                            style={{ width: `${Math.max(2, prog.pct)}%` }}
                          />
                        </div>
                        {prog.last_message && (
                          <p className="text-[11px] text-studio-muted truncate">{prog.last_message}</p>
                        )}
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          )}
        </StudioCard>
      </div>

      {/* Inline PDF Page Browser Modal */}
      {previewBook && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={`PDF Preview ${previewBook.title}`}
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          style={{ backgroundColor: "var(--studio-backdrop)" }}
        >
          <div className="w-full max-w-3xl max-h-[90vh] flex flex-col rounded-card border border-studio-border bg-studio-surface shadow-studio-pop overflow-hidden">
            <div className="flex items-center justify-between gap-3 px-4 py-3 border-b border-studio-border">
              <div className="min-w-0">
                <p className="text-sm font-semibold font-bangla text-studio-text truncate">
                  {previewBook.title}
                </p>
                <p className="text-[11px] font-mono text-studio-subtle truncate">
                  {previewBook.file} · Page {previewPage} / {previewBook.pages}
                </p>
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  type="button"
                  disabled={previewPage <= 1}
                  aria-label="Previous page"
                  onClick={() => setPreviewPage((p) => Math.max(1, p - 1))}
                  className="min-w-[34px] min-h-[34px] flex items-center justify-center rounded-control border border-studio-border bg-studio-elevated disabled:opacity-40"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <input
                  type="number"
                  aria-label="Jump to PDF page"
                  min={1}
                  max={previewBook.pages}
                  value={previewPage}
                  onChange={(e) =>
                    setPreviewPage(Math.max(1, Math.min(previewBook.pages, Number(e.target.value) || 1)))
                  }
                  className="w-16 min-h-[34px] px-2 text-center font-mono text-xs rounded-control border border-studio-border bg-studio-bg"
                />
                <button
                  type="button"
                  disabled={previewPage >= previewBook.pages}
                  aria-label="Next page"
                  onClick={() => setPreviewPage((p) => Math.min(previewBook.pages, p + 1))}
                  className="min-w-[34px] min-h-[34px] flex items-center justify-center rounded-control border border-studio-border bg-studio-elevated disabled:opacity-40"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  disabled={isBusyAction}
                  onClick={() => {
                    void extractNextPages(previewBook.file, previewPage, 1);
                    setPreviewBook(null);
                  }}
                  className="min-h-[34px] px-3 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink disabled:opacity-50"
                >
                  Extract This Page
                </button>
                <button
                  type="button"
                  aria-label="Close preview"
                  onClick={() => setPreviewBook(null)}
                  className="min-w-[34px] min-h-[34px] flex items-center justify-center rounded-control hover:bg-studio-elevated text-studio-muted"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>
            <div className="flex-1 overflow-auto p-4 bg-studio-elevated flex justify-center">
              <img
                src={apiUrl(`/api/pdf-page?file=${encodeURIComponent(previewBook.file)}&page=${previewPage}`)}
                alt={`PDF page ${previewPage}`}
                className="max-w-full h-auto rounded border border-studio-border bg-white"
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
