import React, { useState } from "react";
import {
  Globe,
  Keyboard,
  Menu,
  Moon,
  ShieldCheck,
  Sun,
} from "lucide-react";
import { NAV_LABELS, UI_COPY } from "../i18n/translations";
import { useStudioStore } from "../stores/studioStore";

export function Header() {
  const {
    activeRoute,
    theme,
    settings,
    setMobileNavOpen,
    toggleTheme,
    toggleLocale,
  } = useStudioStore();
  const [showShortcuts, setShowShortcuts] = useState(false);

  const copy = UI_COPY[settings.locale];
  const pageTitle = NAV_LABELS[settings.locale][activeRoute];

  return (
    <header className="sticky top-0 z-20 flex items-center justify-between gap-2 px-3 sm:px-4 lg:px-6 py-2.5 sm:py-3 border-b border-studio-border bg-studio-surface/95 backdrop-blur-sm">
      <div className="flex items-center gap-2.5 min-w-0">
        <button
          type="button"
          aria-label={copy.openMenu}
          onClick={() => setMobileNavOpen(true)}
          className="lg:hidden min-w-[40px] min-h-[40px] flex items-center justify-center rounded-control border border-studio-border bg-studio-elevated text-studio-text hover:border-studio-border-strong"
        >
          <Menu className="w-4 h-4" />
        </button>
        <div className="min-w-0">
          <h1
            className={`text-sm sm:text-base font-semibold tracking-tight text-studio-text truncate ${
              settings.locale === "bn" ? "font-bangla" : ""
            }`}
          >
            {pageTitle}
          </h1>
        </div>
      </div>

      <div className="flex items-center gap-1.5 sm:gap-2 shrink-0 relative">
        <span className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium bg-studio-verified-soft text-studio-verified">
          <ShieldCheck className="w-3.5 h-3.5 shrink-0" />
          <span>{copy.phaseBadge}</span>
        </span>

        {/* Keyboard Shortcuts Reference */}
        <div className="relative hidden sm:block">
          <button
            type="button"
            aria-label={copy.shortcutsTitle}
            aria-expanded={showShortcuts}
            onClick={() => setShowShortcuts((v) => !v)}
            className="min-w-[36px] min-h-[36px] flex items-center justify-center rounded-control border border-studio-border bg-studio-elevated text-studio-muted hover:text-studio-text hover:border-studio-border-strong transition-colors"
          >
            <Keyboard className="w-4 h-4" />
          </button>
          {showShortcuts && (
            <div
              role="dialog"
              aria-label={copy.shortcutsTitle}
              className="absolute right-0 mt-2 w-64 p-3.5 rounded-card border border-studio-border bg-studio-surface shadow-studio-pop z-30 space-y-2 text-xs"
            >
              <p className="font-semibold text-studio-text">{copy.shortcutsTitle}</p>
              <ul className="space-y-1.5 text-studio-muted">
                <li className="flex items-center justify-between gap-2">
                  <span>Play / Pause preview</span>
                  <kbd className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-studio-elevated border border-studio-border text-studio-text">
                    Space
                  </kbd>
                </li>
                <li className="flex items-center justify-between gap-2">
                  <span>Undo last edit</span>
                  <kbd className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-studio-elevated border border-studio-border text-studio-text">
                    ⌘/Ctrl+Z
                  </kbd>
                </li>
                <li className="flex items-center justify-between gap-2">
                  <span>Redo edit</span>
                  <kbd className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-studio-elevated border border-studio-border text-studio-text">
                    ⌘/Ctrl+⇧+Z
                  </kbd>
                </li>
                <li className="flex items-center justify-between gap-2">
                  <span>Force save snapshot</span>
                  <kbd className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-studio-elevated border border-studio-border text-studio-text">
                    ⌘/Ctrl+S
                  </kbd>
                </li>
                <li className="flex items-center justify-between gap-2">
                  <span>Approve script</span>
                  <kbd className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-studio-elevated border border-studio-border text-studio-text">
                    ⌘/Ctrl+Enter
                  </kbd>
                </li>
              </ul>
            </div>
          )}
        </div>

        {/* en / bn UI Language Toggle */}
        <button
          type="button"
          onClick={toggleLocale}
          aria-label={copy.switchLang}
          className="inline-flex items-center gap-1.5 min-h-[36px] px-2.5 rounded-control border border-studio-border bg-studio-elevated text-studio-text hover:border-studio-border-strong text-xs font-medium transition-colors"
        >
          <Globe className="w-3.5 h-3.5 text-studio-accent shrink-0" />
          <span className="font-mono text-[11px] uppercase">
            {settings.locale === "en" ? "EN" : "BN"}
          </span>
        </button>

        {/* Sun / Moon Theme Toggle */}
        <button
          type="button"
          onClick={toggleTheme}
          aria-label={theme === "light" ? copy.switchToDark : copy.switchToLight}
          className="inline-flex items-center gap-1.5 min-h-[36px] px-2.5 rounded-control border border-studio-border bg-studio-accent-soft text-studio-accent hover:border-studio-border-strong text-xs font-medium transition-colors"
        >
          {theme === "light" ? (
            <>
              <Sun className="w-3.5 h-3.5 shrink-0" />
              <span className="hidden sm:inline">{copy.themeLight}</span>
            </>
          ) : (
            <>
              <Moon className="w-3.5 h-3.5 shrink-0" />
              <span className="hidden sm:inline">{copy.themeDark}</span>
            </>
          )}
        </button>
      </div>
    </header>
  );
}
