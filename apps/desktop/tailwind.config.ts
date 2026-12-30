import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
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
          verified: "var(--status-verified)",
          warning: "var(--status-warning)",
          danger: "var(--status-danger)",
        },
      },
      fontFamily: {
        sans: ["Inter", "-apple-system", "SF Pro Text", "sans-serif"],
        bangla: ["Hind Siliguri", "sans-serif"],
        arabic: ["Amiri", "serif"],
        mono: ["JetBrains Mono", "SF Mono", "monospace"],
      },
    },
  },
  plugins: [],
} satisfies Config;
