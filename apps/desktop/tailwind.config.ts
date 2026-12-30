import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: ["class", '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        studio: {
          bg: "var(--studio-bg)",
          surface: "var(--studio-surface)",
          elevated: "var(--studio-surface-elevated)",
          border: "var(--studio-border)",
          "border-strong": "var(--studio-border-strong)",
          text: "var(--studio-text)",
          muted: "var(--studio-text-muted)",
          subtle: "var(--studio-text-subtle)",
          accent: "var(--studio-accent)",
          "accent-hover": "var(--studio-accent-hover)",
          "accent-soft": "var(--studio-accent-soft)",
          "accent-ink": "var(--studio-accent-ink)",
          rose: "var(--studio-sweet-rose)",
          "rose-soft": "var(--studio-sweet-rose-soft)",
          verified: "var(--status-verified)",
          "verified-soft": "var(--status-verified-soft)",
          warning: "var(--status-warning)",
          "warning-soft": "var(--status-warning-soft)",
          danger: "var(--status-danger)",
          "danger-soft": "var(--status-danger-soft)",
        },
      },
      fontFamily: {
        sans: ["Inter", "-apple-system", "SF Pro Text", "sans-serif"],
        bangla: ["Hind Siliguri", "sans-serif"],
        arabic: ["Amiri", "serif"],
        mono: ["JetBrains Mono", "SF Mono", "monospace"],
      },
      boxShadow: {
        "studio-card": "var(--studio-shadow-card)",
        "studio-pop": "var(--studio-shadow-pop)",
      },
      borderRadius: {
        card: "12px",
        control: "8px",
      },
    },
  },
  plugins: [],
} satisfies Config;
