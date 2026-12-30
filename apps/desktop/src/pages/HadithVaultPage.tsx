import React, { useMemo, useState } from "react";
import { ArrowUpRight, FileSearch, Search } from "lucide-react";
import { UI_COPY } from "../i18n/translations";
import { useStudioStore } from "../stores/studioStore";
import { VirtualizedList } from "../components/VirtualizedList";
import { ReferenceBadge } from "../components/ReferenceBadge";
import { DemoBanner, Pill, SectionTitle, StudioCard } from "../components/StudioUi";

export function HadithVaultPage() {
  const { hadiths, selectedHadithId, settings, setSelectedHadithId, setActiveRoute } =
    useStudioStore();
  const copy = UI_COPY[settings.locale];

  const [query, setQuery] = useState("");
  const [bookFilter, setBookFilter] = useState("ALL");
  const [gradeFilter, setGradeFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");

  const bookOptions = useMemo(
    () => Array.from(new Set(hadiths.map((h) => h.book_name_bn))),
    [hadiths]
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return hadiths.filter((h) => {
      if (bookFilter !== "ALL" && h.book_name_bn !== bookFilter) return false;
      if (gradeFilter !== "ALL" && h.grade !== gradeFilter) return false;
      if (statusFilter !== "ALL" && h.verification_status !== statusFilter) return false;
      if (!q) return true;
      return (
        h.hadith_number.toLowerCase().includes(q) ||
        h.narrator_bn.toLowerCase().includes(q) ||
        h.chapter_bn.toLowerCase().includes(q) ||
        h.arabic_text.includes(q) ||
        h.bangla_translation.toLowerCase().includes(q) ||
        h.grade_source.toLowerCase().includes(q)
      );
    });
  }, [hadiths, query, bookFilter, gradeFilter, statusFilter]);

  const selected =
    hadiths.find((h) => h.id === selectedHadithId) ?? filtered[0] ?? hadiths[0];

  return (
    <div className="space-y-4">
      <DemoBanner text="DEMO PREVIEW — Import real PDF to replace. Records below are structural UI placeholders proving virtualized vault search and mandatory grade (grade_source) attribution." />

      {/* Search & Filters */}
      <StudioCard className="space-y-3">
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
          <div className="relative sm:col-span-2 xl:col-span-1">
            <label htmlFor="vault-search" className="sr-only">
              Search Hadith Vault
            </label>
            <Search className="w-4 h-4 text-studio-subtle absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              id="vault-search"
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={copy.searchPlaceholder}
              className="w-full min-h-[40px] pl-9 pr-3 rounded-control text-sm bg-studio-bg border border-studio-border text-studio-text"
            />
          </div>

          <div>
            <label htmlFor="vault-book" className="sr-only">
              Filter by book
            </label>
            <select
              id="vault-book"
              value={bookFilter}
              onChange={(e) => setBookFilter(e.target.value)}
              className="w-full min-h-[40px] px-3 rounded-control text-sm font-bangla bg-studio-bg border border-studio-border text-studio-text"
            >
              <option value="ALL">{copy.allBooks}</option>
              {bookOptions.map((b) => (
                <option key={b} value={b}>
                  {b}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="vault-grade" className="sr-only">
              Filter by grade
            </label>
            <select
              id="vault-grade"
              value={gradeFilter}
              onChange={(e) => setGradeFilter(e.target.value)}
              className="w-full min-h-[40px] px-3 rounded-control text-sm font-bangla bg-studio-bg border border-studio-border text-studio-text"
            >
              <option value="ALL">{copy.allGrades}</option>
              <option value="সহীহ">সহীহ</option>
              <option value="মুত্তাফাকুন আলাইহি">মুত্তাফাকুন আলাইহি</option>
              <option value="হাসান">হাসান</option>
              <option value="যঈফ">যঈফ</option>
            </select>
          </div>

          <div>
            <label htmlFor="vault-status" className="sr-only">
              Filter by status
            </label>
            <select
              id="vault-status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="w-full min-h-[40px] px-3 rounded-control text-sm bg-studio-bg border border-studio-border text-studio-text"
            >
              <option value="ALL">{copy.allStatuses}</option>
              <option value="LOCKED">LOCKED</option>
              <option value="VERIFIED">VERIFIED</option>
              <option value="RAW">RAW</option>
            </select>
          </div>
        </div>
      </StudioCard>

      {/* Virtualized Table + Source PDF Preview Drawer */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
        <StudioCard className="xl:col-span-7 space-y-3">
          <SectionTitle
            title={`Virtualized Hadith Vault (${filtered.length} rows)`}
            subtitle="Windowed scroll container (max-h 480px) keeping memory flat on M1 8GB."
          />

          <VirtualizedList
            items={filtered}
            rowHeight={76}
            height={480}
            ariaLabel="Hadith Vault Records"
            getKey={(item) => item.id}
            renderRow={(item) => {
              const active = selected?.id === item.id;
              return (
                <button
                  type="button"
                  onClick={() => setSelectedHadithId(item.id)}
                  className={`w-full h-full px-3.5 py-2.5 flex items-center justify-between gap-3 border-b border-studio-border text-left transition-colors ${
                    active
                      ? "bg-studio-accent-soft"
                      : "hover:bg-studio-elevated"
                  }`}
                >
                  <div className="min-w-0 space-y-0.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-studio-accent">
                        {item.hadith_number}
                      </span>
                      <span className="text-xs font-bangla text-studio-text truncate">
                        {item.chapter_bn}
                      </span>
                    </div>
                    <p className="text-[11px] font-bangla text-studio-muted truncate">
                      {item.grade} ({item.grade_source}) · p.{item.source_pdf_page}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <Pill
                      tone={
                        item.verification_status === "LOCKED"
                          ? "verified"
                          : item.verification_status === "VERIFIED"
                            ? "accent"
                            : "warning"
                      }
                    >
                      {item.verification_status}
                    </Pill>
                  </div>
                </button>
              );
            }}
          />
        </StudioCard>

        {/* Source PDF Page Preview Drawer */}
        <StudioCard className="xl:col-span-5 space-y-4">
          <SectionTitle
            title="Source PDF Traceability Drawer"
            subtitle="Mandatory authenticity link with grade (grade_source)."
            action={
              <Pill tone="rose">
                <FileSearch className="w-3 h-3" />
                <span>p.{selected.source_pdf_page}</span>
              </Pill>
            }
          />

          <div className="p-4 rounded-card border border-studio-border bg-studio-elevated space-y-3">
            <ReferenceBadge
              bookNameBn={selected.book_name_bn}
              hadithNumber={selected.hadith_number}
              grade={selected.grade}
              gradeSource={selected.grade_source}
            />

            <p
              dir="rtl"
              lang="ar"
              className="font-arabic text-lg leading-loose text-studio-text bg-studio-surface p-3.5 rounded-control border border-studio-border"
            >
              {selected.arabic_text}
            </p>

            <p
              lang="bn"
              className="font-bangla text-sm leading-relaxed text-studio-text"
            >
              {selected.bangla_translation}
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px] font-mono text-studio-subtle pt-1 border-t border-studio-border">
              <div className="truncate">File: {selected.source_pdf_file}</div>
              <div className="truncate">Page: {selected.source_pdf_page}</div>
              <div className="truncate sm:col-span-2">SHA-256: {selected.sha256_hash}</div>
              <div className="truncate sm:col-span-2">
                Status: {selected.verification_status}
                {selected.duplicate_of_id ? ` · Duplicate warning: ${selected.duplicate_of_id}` : ""}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setActiveRoute("script_review")}
              className="flex-1 inline-flex items-center justify-center gap-1.5 min-h-[42px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover transition-colors"
            >
              <span>Open in Script Studio</span>
              <ArrowUpRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </StudioCard>
      </div>
    </div>
  );
}
