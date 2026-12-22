"use client";

import { Pause, Play } from "lucide-react";

import type { AudioPlayer } from "@/hooks/useAudioPlayer";
import { formatTime } from "@/lib/format";

export function Transport({ player, title }: { player: AudioPlayer; title?: string }) {
  return (
    <div className="flex items-center gap-4">
      <button
        onClick={player.toggle}
        aria-label={player.playing ? "Pause" : "Play"}
        className="flex h-11 w-11 items-center justify-center rounded-full bg-phosphor text-ink hover:bg-[#f7c97f]"
      >
        {player.playing ? <Pause size={18} fill="currentColor" /> : <Play size={18} fill="currentColor" className="translate-x-px" />}
      </button>
      <div className="min-w-0">
        {title && <p className="truncate text-porcelain">{title}</p>}
        <p className="tabular text-sm text-muted">
          {formatTime(player.time)} / {formatTime(player.duration)}
        </p>
      </div>
    </div>
  );
}
