import { Clapperboard, Lock, Film } from "lucide-react";
import { useStudioStore } from "../stores/studioStore";
import { ReferenceBadge } from "../components/ReferenceBadge";
import { Pill, SectionTitle, StudioCard } from "../components/StudioUi";

// Exact acoustic 6 beats synced 1:1 with mastered pure-Bangla narration.wav (48.48s, ZERO English prompt)
const REAL_HADITH11_BEATS = [
  { id: "b0", role: "hook", start: 0.0, end: 7.73, icon: "Animated Book", scene: "Mosque Arch & Rehal", text: "আপনি কি জানেন? কেবল একটি ভালো কাজের নিয়ত করলেই আপনার আমলনামায় সওয়াব লেখা হয়!", color: "#B07B27" },
  { id: "b1", role: "narrator", start: 7.73, end: 15.15, icon: "Animated Book", scene: "Mosque Arch & Rehal", text: "রিয়াদুস সালেহীনের ১১ নম্বর হাদিসে হযরত আবদুল্লাহ ইবনে আব্বাস (রা.) বর্ণনা করেন—", color: "#228562" },
  { id: "b2", role: "declaration", start: 15.15, end: 21.25, icon: "Animated Quill", scene: "Parchment Scroll & Lantern", text: "আল্লাহ তাআলা সৎ কাজ ও পাপ কাজের সীমা সুস্পষ্টভাবে লিখে রেখেছেন।", color: "#A55663" },
  { id: "b3", role: "good_intent", start: 21.25, end: 30.10, icon: "Animated Scale (1×)", scene: "Antique Brass Scale", text: "যে ব্যক্তি কোনো নেক কাজের সংকল্প করে অথচ তা করতে পারে না, আল্লাহ তার জন্য একটি পূর্ণাঙ্গ নেকী লিখে দেন।", color: "#8F6520" },
  { id: "b4", role: "good_done", start: 30.10, end: 38.70, icon: "Animated Scale (10×–700×+)", scene: "Antique Brass Scale", text: "আর যদি সে কাজটি সম্পন্ন করে, তবে তার জন্য ১০ গুণ থেকে ৭০০ গুণ, এমনকি তার চেয়েও বেশি সওয়াব লেখা হয়!", color: "#1E7858" },
  { id: "b5", role: "closing", start: 38.70, end: 48.48, icon: "Animated Crescent", scene: "Golden Sunrise Oasis", text: "তাই আজ থেকেই প্রতিটি মুহূর্তে ভালো কাজের নিয়ত করুন। সূত্র: রিয়াদুস সালেহীন, হাদিস নম্বর ১১, বুখারী ও মুসলিম।", color: "#2A241E" },
];

const TOTAL_DUR = 48.48;

export function TimelineSubtitlesPage() {
  const { hadiths, selectedHadithId } = useStudioStore();
  const activeHadith = hadiths.find((h) => h.id === "rs-১১") ?? hadiths.find((h) => h.id === selectedHadithId) ?? hadiths[0];

  return (
    <div className="space-y-5">
      {/* Real 48.5s Visual Beat Timeline */}
      <StudioCard className="space-y-4">
        <SectionTitle
          title="Real Cinema Beat Timeline — Hadith #11"
          subtitle="Synced 1:1 with the mastered pure-Bangla 48.5s 24fps live VFX film (hadith11_cinema/video_9x16.mp4)."
          action={
            <Pill tone="accent">
              <Clapperboard className="w-3.5 h-3.5" />
              <span>{TOTAL_DUR.toFixed(1)}s Total · 24 fps</span>
            </Pill>
          }
        />

        <div className="flex w-full h-14 rounded-control overflow-hidden border border-studio-border bg-studio-elevated">
          {REAL_HADITH11_BEATS.map((beat) => {
            const wPct = ((beat.end - beat.start) / TOTAL_DUR) * 100;
            return (
              <div
                key={beat.id}
                style={{ width: `${wPct}%`, backgroundColor: beat.color }}
                className="px-2 py-1.5 flex flex-col justify-center text-white border-r border-white/25 last:border-r-0 min-w-0"
              >
                <span className="text-[10px] font-mono uppercase tracking-wide truncate opacity-95">
                  {beat.role}
                </span>
                <span className="text-[11px] font-mono tabular-nums font-semibold">
                  {(beat.end - beat.start).toFixed(1)}s
                </span>
              </div>
            );
          })}
        </div>

        <div className="flex items-center justify-between text-[11px] font-mono text-studio-subtle tabular-nums">
          <span>0.0s</span>
          <span>15.2s</span>
          <span>21.3s (1×)</span>
          <span>30.1s (10×–700×+)</span>
          <span>48.5s</span>
        </div>
      </StudioCard>

      {/* Locked On-Screen Reference Badge (SQLite real row) */}
      {activeHadith && (
        <StudioCard className="space-y-3">
          <SectionTitle
            title="Locked On-Screen Reference Badge"
            subtitle="Injected directly from SQLite — always shows grade (grade_source)."
            action={
              <Pill tone="verified">
                <Lock className="w-3 h-3" />
                <span>{activeHadith.verification_status}</span>
              </Pill>
            }
          />
          <div className="p-5 rounded-card border border-studio-border bg-studio-elevated flex flex-col items-center gap-3">
            <ReferenceBadge
              bookNameBn={activeHadith.book_name_bn}
              hadithNumber={activeHadith.hadith_number}
              grade={activeHadith.grade}
              gradeSource={activeHadith.grade_source}
            />
          </div>
        </StudioCard>
      )}

      {/* Real Beat List synced to Film */}
      <StudioCard className="space-y-3">
        <SectionTitle
          title="Synchronized Beat Cards & 3D SVG Icons"
          subtitle="Every beat matches a photorealistic scene plate, custom 3D metallic gold SVG icon, and narration segment."
        />
        <div className="space-y-2.5">
          {REAL_HADITH11_BEATS.map((beat) => (
            <div
              key={beat.id}
              className="p-3.5 rounded-control border border-studio-border bg-studio-elevated flex flex-col sm:flex-row sm:items-center justify-between gap-2"
            >
              <div className="space-y-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-[11px] font-semibold text-studio-accent tabular-nums">
                    {beat.start.toFixed(1)}s → {beat.end.toFixed(1)}s
                  </span>
                  <Pill tone="accent">{beat.icon}</Pill>
                  <Pill tone="neutral">
                    <Film className="w-3 h-3" />
                    <span>{beat.scene}</span>
                  </Pill>
                </div>
                <p className="font-bangla text-sm text-studio-text">{beat.text}</p>
              </div>
            </div>
          ))}
        </div>
      </StudioCard>
    </div>
  );
}
