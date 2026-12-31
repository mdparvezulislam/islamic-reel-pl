import { useEffect, useState } from "react";
import { CheckCircle2, KeyRound, Loader2, Plus, RefreshCw, Trash2 } from "lucide-react";
import { apiUrl } from "../lib/apiBase";
import { useStudioStore } from "../stores/studioStore";
import { Pill, SectionTitle, StudioCard } from "./StudioUi";

interface KeyRow {
  index: number;
  hint: string;
  primary: boolean;
  status?: string;
  tts_status?: string;
  note?: string;
}

export function GeminiKeyPoolCard() {
  const { setNotice, hydrateFromVault } = useStudioStore();
  const [keys, setKeys] = useState<KeyRow[]>([]);
  const [newKey, setNewKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [testing, setTesting] = useState(false);

  const loadKeys = async () => {
    try {
      const res = await fetch(apiUrl("/api/gemini/keys"), { cache: "no-store" });
      if (res.ok) {
        const j = await res.json();
        setKeys(j.keys || []);
      }
    } catch {
      // ignore offline
    }
  };

  useEffect(() => {
    void loadKeys();
  }, []);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newKey.trim()) return;
    setBusy(true);
    try {
      const res = await fetch(apiUrl("/api/gemini/keys/add"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ key: newKey.trim() }),
      });
      const j = await res.json();
      if (j.ok) {
        setKeys(j.keys || []);
        setNewKey("");
        setNotice(`Added Gemini API key! Pool now has ${j.count} key(s) with automatic 429 rotation.`, "success");
        await hydrateFromVault(true);
      } else {
        setNotice(j.error || "Failed to add key.", "error");
      }
    } finally {
      setBusy(false);
    }
  };

  const handleRemove = async (index: number) => {
    setBusy(true);
    try {
      const res = await fetch(apiUrl("/api/gemini/keys/remove"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ index }),
      });
      const j = await res.json();
      if (j.ok) {
        setKeys(j.keys || []);
        setNotice(`Removed key #${index + 1}. (${j.count} remaining)`, "info");
        await hydrateFromVault(true);
      }
    } finally {
      setBusy(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    try {
      const res = await fetch(apiUrl("/api/gemini/keys/test"), { method: "POST" });
      const j = await res.json();
      if (j.ok && Array.isArray(j.results)) {
        setKeys(j.results);
        const ready = j.results.filter((r: KeyRow) => r.status === "ok").length;
        setNotice(`Tested ${j.results.length} key(s): ${ready} ready for Gemini Charon TTS now.`, ready > 0 ? "success" : "info");
      }
    } finally {
      setTesting(false);
    }
  };

  return (
    <StudioCard className="space-y-4">
      <SectionTitle
        title={`Gemini API Key Pool (${keys.length} active · Auto-Rotate on 429)`}
        subtitle="Add multiple Google AI Studio keys (write-only in .env.local). When one hits quota limit, TTS & scripts automatically switch to the next key with zero interruption."
        action={
          <button
            type="button"
            disabled={testing || keys.length === 0}
            onClick={() => void handleTest()}
            className="inline-flex items-center gap-1.5 min-h-[34px] px-3 rounded-control text-xs font-medium border border-studio-border-strong bg-studio-surface hover:bg-studio-elevated disabled:opacity-50"
          >
            {testing ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5 text-studio-accent" />}
            <span>Test All Keys</span>
          </button>
        }
      />

      <form onSubmit={(e) => void handleAdd(e)} className="flex flex-wrap gap-2">
        <input
          type="password"
          value={newKey}
          onChange={(e) => setNewKey(e.target.value)}
          placeholder="Paste another GEMINI_API_KEY (AIza… — write-only, never shown back)"
          aria-label="Add Gemini API key"
          className="flex-1 min-w-[220px] min-h-[38px] px-3 rounded-control text-xs font-mono bg-studio-bg border border-studio-border text-studio-text"
        />
        <button
          type="submit"
          disabled={busy || !newKey.trim()}
          className="inline-flex items-center gap-1.5 min-h-[38px] px-4 rounded-control text-xs font-semibold bg-studio-accent text-studio-accent-ink hover:bg-studio-accent-hover disabled:opacity-50"
        >
          <Plus className="w-3.5 h-3.5" />
          <span>Add Key to Pool</span>
        </button>
      </form>

      {keys.length > 0 && (
        <ul className="divide-y divide-studio-border border border-studio-border rounded-control bg-studio-elevated">
          {keys.map((k) => (
            <li key={`${k.index}-${k.hint}`} className="px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
              <div className="flex items-center gap-2 min-w-0">
                <KeyRound className="w-3.5 h-3.5 text-studio-accent shrink-0" />
                <span className="font-mono font-semibold text-studio-text">#{k.index + 1} · {k.hint}</span>
                {k.primary && <Pill tone="accent">Primary</Pill>}
                {k.tts_status === "ready" && (
                  <Pill tone="verified">
                    <CheckCircle2 className="w-3 h-3" />
                    <span>Charon Ready</span>
                  </Pill>
                )}
                {k.tts_status === "quota_429" && <Pill tone="warning">429 Cooldown</Pill>}
                {k.tts_status === "invalid_key" && <Pill tone="danger">Invalid</Pill>}
              </div>
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleRemove(k.index)}
                aria-label={`Remove Gemini key ${k.index + 1}`}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-control text-studio-danger hover:bg-studio-danger-soft text-[11px] font-medium"
              >
                <Trash2 className="w-3 h-3" />
                <span>Remove</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </StudioCard>
  );
}
