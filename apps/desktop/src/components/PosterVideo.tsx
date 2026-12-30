import { useState } from "react";
import { Play } from "lucide-react";

interface PosterVideoProps {
  src: string;
  poster?: string | null;
  className?: string;
  label?: string;
}

/**
 * Click-to-play video facade: shows a razor-sharp poster frame with zero
 * Chromium buffering spinner or black letterbox until the user hits Play.
 */
export function PosterVideo({
  src,
  poster,
  className = "",
  label = "Play video",
}: PosterVideoProps) {
  const [playing, setPlaying] = useState(false);

  if (playing || !poster) {
    return (
      <video
        controls
        autoPlay={playing}
        preload={playing ? "auto" : "metadata"}
        poster={poster || undefined}
        src={src}
        className={`w-full h-full object-contain bg-black ${className}`}
      />
    );
  }

  return (
    <button
      type="button"
      onClick={() => setPlaying(true)}
      aria-label={label}
      className={`group relative w-full h-full block bg-black overflow-hidden ${className}`}
    >
      <img
        src={poster}
        alt={label}
        className="w-full h-full object-cover transition-transform duration-300 group-hover:scale-[1.02]"
      />
      <span
        aria-hidden="true"
        className="absolute inset-0 flex items-center justify-center bg-black/20 group-hover:bg-black/30 transition-colors"
      >
        <span className="w-12 h-12 rounded-full bg-black/75 border border-white/40 text-white flex items-center justify-center shadow-lg transition-transform duration-200 group-hover:scale-105">
          <Play className="w-5 h-5 fill-current ml-0.5" />
        </span>
      </span>
    </button>
  );
}
