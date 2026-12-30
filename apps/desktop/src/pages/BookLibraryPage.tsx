import React, { useRef, useState } from "react";
import { BookOpen, FileText, UploadCloud } from "lucide-react";
import type { PdfMode } from "../data/demoData";
import { useStudioStore } from "../stores/studioStore";
import { DemoBanner, Pill, SectionTitle, StudioCard } from "../components/StudioUi";
import { UI_COPY } from "../i18n/translations";

const PDF_MODE_LABELS: Record<PdfMode, { label: string; tone: "verified" | "warning" | "rose" }> = {
  text_unicode: { label: "text_unicode", tone: "verified" },
  scanned: { label: "scanned", tone: "warning" },
  mixed_bijoy: { label: "mixed_bijoy", tone: "rose" },
};

export function BookLibraryPage() {
  const { books, settings, addBook } = useStudioStore();
  const copy = UI_COPY[settings.locale];
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [titleEn, setTitleEn] = useState("");
  const [titleBn, setTitleBn] = useState("");
  const [edition, setEdition] = useState("1st Verified Local Copy");
  const [pages, setPages] = useState(320);
  const [pdfMode, setPdfMode] = useState<PdfMode>("text_unicode");
  const [selectedFileName, setSelectedFileName] = useState("sample_hadith_book.pdf");

  const handleFiles = (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const f = files[0];
    setSelectedFileName(f.name);
    if (!titleEn) {
      setTitleEn(f.name.replace(/\.pdf$/i, "").replace(/[_-]+/g, " "));
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const safeTitleEn = titleEn.trim() || selectedFileName.replace(/\.pdf$/i, "");
    addBook({
      id: `book-${Date.now()}`,
      slug: safeTitleEn.toLowerCase().replace(/[^a-z0-9]+/g, "-"),
      title_en: safeTitleEn,
      title_bn: titleBn.trim() || safeTitleEn,
      edition: edition.trim() || "Local Import",
      publisher: "User PDF Vault",
      pages: Math.max(1, Number(pages) || 1),
      pdf_mode: pdfMode,
      ocr_status: pdfMode === "text_unicode" ? "READY" : "NEEDS_OCR",
      imported_at: new Date().toISOString().slice(0, 10),
      file_name: selectedFileName,
      is_demo: true,
    });
    setTitleEn("");
    setTitleBn("");
  };

  return (
    <div className="space-y-5">
      <DemoBanner text={copy.demoBanner} />

      <div className="grid grid-cols-1 xl:grid-cols-5 gap-4">
        {/* Dropzone & Metadata Form */}
        <StudioCard className="xl:col-span-2 space-y-4">
          <SectionTitle
            title="Import Verified Hadith PDF"
            subtitle="Supports Unicode text, Scanned image PDFs (Tesseract ben+ara), and legacy Bijoy SutonnyMJ."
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
              handleFiles(e.dataTransfer.files);
            }}
            className={`p-5 rounded-card border-2 border-dashed transition-colors text-center space-y-2.5 ${
              dragging
                ? "border-studio-accent bg-studio-accent-soft"
                : "border-studio-border-strong bg-studio-elevated"
            }`}
          >
            <UploadCloud className="w-7 h-7 mx-auto text-studio-accent" />
            <div className="space-y-1">
              <p className="text-sm font-medium text-studio-text">
                Drop a Hadith PDF here
              </p>
              <p className="text-xs text-studio-muted font-mono truncate">
                Selected: {selectedFileName}
              </p>
            </div>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,application/pdf"
              aria-label="Select Hadith PDF file"
              className="sr-only"
              onChange={(e) => handleFiles(e.target.files)}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="inline-flex items-center justify-center min-h-[40px] px-4 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface text-studio-text hover:border-studio-accent transition-colors"
            >
              Browse Local PDF
            </button>
          </div>

          <form onSubmit={handleSubmit} className="space-y-3">
            <div className="space-y-1">
              <label htmlFor="book-title-en" className="block text-xs font-medium text-studio-muted">
                Book Title (English)
              </label>
              <input
                id="book-title-en"
                type="text"
                value={titleEn}
                onChange={(e) => setTitleEn(e.target.value)}
                placeholder="e.g. Sahih al-Bukhari Vol 1"
                className="w-full min-h-[40px] px-3 rounded-control text-sm bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="book-title-bn" className="block text-xs font-medium text-studio-muted">
                Book Name (Bangla)
              </label>
              <input
                id="book-title-bn"
                type="text"
                value={titleBn}
                onChange={(e) => setTitleBn(e.target.value)}
                placeholder="যেমন: সহীহ বুখারী (১ম খণ্ড)"
                className="w-full min-h-[40px] px-3 rounded-control text-sm font-bangla bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="space-y-1">
                <label htmlFor="book-mode" className="block text-xs font-medium text-studio-muted">
                  PDF Extraction Mode
                </label>
                <select
                  id="book-mode"
                  value={pdfMode}
                  onChange={(e) => setPdfMode(e.target.value as PdfMode)}
                  className="w-full min-h-[40px] px-3 rounded-control text-sm bg-studio-bg border border-studio-border text-studio-text"
                >
                  <option value="text_unicode">text_unicode</option>
                  <option value="scanned">scanned (OCR)</option>
                  <option value="mixed_bijoy">mixed_bijoy (SutonnyMJ)</option>
                </select>
              </div>
              <div className="space-y-1">
                <label htmlFor="book-pages" className="block text-xs font-medium text-studio-muted">
                  Page Count
                </label>
                <input
                  id="book-pages"
                  type="number"
                  min={1}
                  value={pages}
                  onChange={(e) => setPages(Number(e.target.value))}
                  className="w-full min-h-[40px] px-3 rounded-control text-sm font-mono bg-studio-bg border border-studio-border text-studio-text"
                />
              </div>
            </div>

            <div className="space-y-1">
              <label htmlFor="book-edition" className="block text-xs font-medium text-studio-muted">
                Edition / Publisher
              </label>
              <input
                id="book-edition"
                type="text"
                value={edition}
                onChange={(e) => setEdition(e.target.value)}
                className="w-full min-h-[40px] px-3 rounded-control text-sm bg-studio-bg border border-studio-border text-studio-text"
              />
            </div>

            <button
              type="submit"
              className="w-full min-h-[44px] rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover transition-colors"
            >
              {copy.importPdf}
            </button>
          </form>
        </StudioCard>

        {/* Book List */}
        <StudioCard className="xl:col-span-3 space-y-4">
          <SectionTitle
            title={`Protected Vault Library (${books.length})`}
            subtitle="Tier-3 protected PDFs — never auto-deleted by Storage Janitor."
          />

          <div className="space-y-3">
            {books.map((book) => {
              const modeInfo = PDF_MODE_LABELS[book.pdf_mode];
              return (
                <article
                  key={book.id}
                  className="p-4 rounded-card border border-studio-border bg-studio-elevated flex flex-col sm:flex-row sm:items-start justify-between gap-3"
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <span
                      aria-hidden="true"
                      className="w-10 h-10 rounded-control bg-studio-accent-soft border border-studio-border flex items-center justify-center shrink-0 text-studio-accent"
                    >
                      <BookOpen className="w-4 h-4" />
                    </span>
                    <div className="min-w-0 space-y-1">
                      <h3 className="text-sm font-semibold text-studio-text truncate">
                        {book.title_en}
                      </h3>
                      <p className="text-xs font-bangla text-studio-muted truncate">
                        {book.title_bn}
                      </p>
                      <div className="flex flex-wrap items-center gap-2 pt-0.5 text-[11px] font-mono text-studio-subtle">
                        <span className="inline-flex items-center gap-1">
                          <FileText className="w-3 h-3" />
                          {book.file_name}
                        </span>
                        <span>·</span>
                        <span className="tabular-nums">{book.pages} pages</span>
                        <span>·</span>
                        <span>{book.edition}</span>
                      </div>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                    <Pill tone={modeInfo.tone}>
                      <span className="font-mono">{modeInfo.label}</span>
                    </Pill>
                    <Pill tone={book.ocr_status === "READY" ? "verified" : "warning"}>
                      {book.ocr_status}
                    </Pill>
                  </div>
                </article>
              );
            })}
          </div>
        </StudioCard>
      </div>
    </div>
  );
}
