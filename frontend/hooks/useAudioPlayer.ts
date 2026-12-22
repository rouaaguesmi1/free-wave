"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

import { audioContext } from "@/lib/synth";

export type AudioPlayer = {
  playing: boolean;
  time: number;
  duration: number;
  toggle: () => void;
  pause: () => void;
  seek: (t: number) => void;
  /** Lazily routes the element through an AnalyserNode (for live visuals). */
  analyser: () => AnalyserNode | null;
};

/** Owns one <audio> element for `src`, with a requestAnimationFrame clock for smooth playheads. */
export function useAudioPlayer(src: string | null): AudioPlayer {
  const ref = useRef<HTMLAudioElement | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const [playing, setPlaying] = useState(false);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [loadedSrc, setLoadedSrc] = useState(src);

  // A new source starts from zero (adjusting state during render, not in an effect).
  if (loadedSrc !== src) {
    setLoadedSrc(src);
    setTime(0);
    setPlaying(false);
    setDuration(0);
  }

  useEffect(() => {
    if (!src) return;
    const audio = new Audio();
    audio.crossOrigin = "anonymous"; // needed to analyse audio served by the API origin
    audio.preload = "auto";
    audio.src = src;
    ref.current = audio;
    analyserRef.current = null;
    const onMeta = () => setDuration(audio.duration);
    const onPlay = () => setPlaying(true);
    const onPause = () => setPlaying(false);
    audio.addEventListener("loadedmetadata", onMeta);
    audio.addEventListener("play", onPlay);
    audio.addEventListener("pause", onPause);
    audio.addEventListener("ended", onPause);
    return () => {
      audio.pause();
      audio.removeAttribute("src");
      audio.load();
      audio.removeEventListener("loadedmetadata", onMeta);
      audio.removeEventListener("play", onPlay);
      audio.removeEventListener("pause", onPause);
      audio.removeEventListener("ended", onPause);
      ref.current = null;
    };
  }, [src]);

  // Pages stay mounted (hidden) after navigation; stop sound when this one is hidden.
  useLayoutEffect(() => {
    return () => ref.current?.pause();
  }, []);

  useEffect(() => {
    if (!playing) return;
    let raf = 0;
    const tick = () => {
      if (ref.current) setTime(ref.current.currentTime);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing]);

  const toggle = useCallback(() => {
    const a = ref.current;
    if (!a) return;
    if (a.paused) {
      if (analyserRef.current) void audioContext().resume();
      void a.play();
    } else a.pause();
  }, []);

  const pause = useCallback(() => ref.current?.pause(), []);

  const seek = useCallback((t: number) => {
    const a = ref.current;
    if (!a) return;
    a.currentTime = Math.max(0, Math.min(t, a.duration || t));
    setTime(a.currentTime);
  }, []);

  const analyser = useCallback(() => {
    const a = ref.current;
    if (!a) return null;
    if (!analyserRef.current) {
      const ctx = audioContext();
      const source = ctx.createMediaElementSource(a);
      const node = ctx.createAnalyser();
      node.fftSize = 2048;
      node.smoothingTimeConstant = 0.75;
      source.connect(node);
      node.connect(ctx.destination);
      analyserRef.current = node;
    }
    return analyserRef.current;
  }, []);

  return { playing, time, duration, toggle, pause, seek, analyser };
}
