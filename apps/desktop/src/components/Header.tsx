import { useEffect, useRef, useState } from "react";
import {
  Globe,
  Keyboard,
  Menu,
  Moon,
  RefreshCw,
  Sun,
} from "lucide-react";
import { NAV_LABELS, UI_COPY } from "../i18n/translations";
import { useStudioStore } from "../stores/studioStore";

export function Header() {
  const {
    activeRoute,
    theme,
    settings,
    isLiveVault,
    isHydrating,
    setMobileNavOpen,
    toggleTheme,
    toggleLocale,
    hydrateFromVault,
  } = useStudioStore();
  const [showShortcuts, setShowShortcuts] = useState(false);
  const popRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!showShortcuts) return;
    const onDoc = (e: MouseEvent) => {
      if (popRef.current && !popRef.current.contains(e.target as Node)) {
        setShowShortcuts(false);
      }
    };
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setShowShortcuts(false);
    };
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onEsc);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      document.removeEventListener("keydown", onEsc);
    };
  }, [showShortcuts]);

  const copy = UI_COPY[settings.locale];
  const pageTitle = NAV_LABELS[settings.locale][activeRoute];

  return (
    <header className="sticky top-0 z-20 flex items-center justify-between gap-2 px-3 sm:px-5 lg:px-7 h-[56px] border-b border-studio-border bg-studio-surface">
      <div className="flex items-center gap-2.5 min-w-0">
        <button
          type="button"
          aria-label={copy.openMenu}
          onClick={() => setMobileNavOpen(true)}
          className="lg:hidden min-w-[40px] min-h-[40px] flex items-center justify-center rounded-control border border-studio-border bg-studio-elevated text-studio-text"
        >
          <Menu className="w-4 h-4" />
        </button>
        <h1
          className={`text-[15px] sm:text-base font-semibold tracking-[-0.02em] text-studio-text truncate ${
            settings.locale === "bn" ? "font-bangla" : ""
          }`}
        >
          {pageTitle}
        </h1>
        <span
          className={`hidden md:inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[11px] font-medium ${
            isLiveVault
              ? "bg-studio-verified-soft text-studio-verified"
              : "bg-studio-warning-soft text-studio-warning"
          }`}
        >
          <span
            aria-hidden="true"
            className={`w-1.5 h-1.5 rounded-full ${
              isLiveVault ? "bg-studio-verified" : "bg-studio-warning"
            }`}
          />
          {isLiveVault ? "SQLite Live" : "Static Preview"}
        </span>
      </div>

      <div className="flex items-center gap-1.5 shrink-0">
        <button
          type="button"
          aria-label="Refresh vault data"
          onClick={() => void hydrateFromVault()}
          disabled={isHydrating}
          className="min-w-[34px] min-h-[34px] flex items-center justify-center rounded-control border border-studio-border bg-studio-surface text-studio-muted hover:text-studio-text hover:bg-studio-elevated transition-colors disabled:opacity-50"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isHydrating ? "animate-spin" : ""}`} />
        </button>

        <div className="relative hidden sm:block" ref={popRef}>
          <button
            type="button"
            aria-label={copy.shortcutsTitle}
            aria-expanded={showShortcuts}
            onClick={() => setShowShortcuts((v) => !v)}
            className="min-w-[34px] min-h-[34px] flex items-center justify-center rounded-control border border-studio-border bg-studio-surface text-studio-muted hover:text-studio-text hover:bg-studio-elevated transition-colors"
          >
            <Keyboard className="w-3.5 h-3.5" />
          </button>
          {showShortcuts && (
            <div
              role="dialog"
              aria-label={copy.shortcutsTitle}
              className="absolute right-0 mt-2 w-60 p-3.5 rounded-card border border-studio-border bg-studio-surface shadow-studio-pop z-30 space-y-2 text-xs"
            >
              <p className="font-semibold text-studio-text">{copy.shortcutsTitle}</p>
              <ul className="space-y-1.5 text-studio-muted">
                {[
                  ["Play / Pause preview", "Space"],
                  ["Undo script edit", "⌘/Ctrl+Z"],
                  ["Redo script edit", "⌘/Ctrl+⇧+Z"],
                  ["Save snapshot", "⌘/Ctrl+S"],
                ].map(([label, key]) => (
                  <li key={label} className="flex items-center justify-between gap-2">
                    <span>{label}</span>
                    <kbd className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-studio-elevated border border-studio-border text-studio-text">
                      {key}
                    </kbd>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={toggleLocale}
          aria-label={copy.switchLang}
          className="inline-flex items-center gap-1.5 min-h-[34px] px-2.5 rounded-control border border-studio-border bg-studio-surface text-studio-text hover:bg-studio-elevated text-xs font-medium transition-colors"
        >
          <Globe className="w-3.5 h-3.5 text-studio-accent shrink-0" />
          <span className="font-mono text-[11px] uppercase">{settings.locale}</span>
        </button>

        <button
          type="button"
          onClick={toggleTheme}
          aria-label={theme === "light" ? copy.switchToDark : copy.switchToLight}
          className="inline-flex items-center gap-1.5 min-h-[34px] px-2.5 rounded-control border border-studio-border bg-studio-surface text-studio-text hover:bg-studio-elevated text-xs font-medium transition-colors"
        >
          {theme === "light" ? (
            <>
              <Sun className="w-3.5 h-3.5 text-studio-accent shrink-0" />
              <span className="hidden sm:inline">{copy.themeLight}</span>
            </>
          ) : (
            <>
              <Moon className="w-3.5 h-3.5 text-studio-accent shrink-0" />
              <span className="hidden sm:inline">{copy.themeDark}</span>
            </>
          )}
        </button>
      </div>
    </header>
  );
}
