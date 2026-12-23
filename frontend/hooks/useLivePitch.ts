"use client";

import { useCallback, useLayoutEffect, useRef, useState } from "react";

import { audioContext } from "@/lib/synth";
import { PROCESSOR, toFrame, workletSource, type LiveFrame } from "@/lib/yin";

/** Seconds of frames kept for the trace. */
export const HISTORY_S = 12;

export type LivePitch = {
  state: "off" | "starting" | "on";
  error: string | null;
  /** Frames of the last HISTORY_S seconds, oldest first; read it while drawing (it changes without a render). */
  frames: React.RefObject<LiveFrame[]>;
  /** Context time of the newest frame. */
  now: React.RefObject<number>;
  start: () => Promise<void>;
  stop: () => void;
};

// One module per AudioContext: addModule twice on the same context registers the processor twice.
const loaded = new WeakMap<BaseAudioContext, Promise<void>>();
function loadModule(ctx: AudioContext): Promise<void> {
  let p = loaded.get(ctx);
  if (!p) {
    const url = URL.createObjectURL(new Blob([workletSource()], { type: "text/javascript" }));
    p = ctx.audioWorklet.addModule(url).finally(() => URL.revokeObjectURL(url));
    loaded.set(ctx, p);
  }
  return p;
}

/** Pitch and level from the microphone, measured in the browser by an AudioWorklet (nothing is uploaded). */
export function useLivePitch(): LivePitch {
  const [state, setState] = useState<LivePitch["state"]>("off");
  const [error, setError] = useState<string | null>(null);
  const frames = useRef<LiveFrame[]>([]);
  const now = useRef(0);
  const teardown = useRef<() => void>(() => {});

  const stop = useCallback(() => {
    teardown.current();
    teardown.current = () => {};
    setState("off");
  }, []);

  const start = useCallback(async () => {
    setError(null);
    if (typeof AudioWorkletNode === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      setError("This browser can't analyse the microphone live: it needs AudioWorklet and microphone access.");
      return;
    }
    setState("starting");
    let stream: MediaStream;
    try {
      // The raw signal: echo cancellation and noise suppression bend pitch and level.
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
      });
    } catch {
      setState("off");
      setError("Microphone access was blocked. Allow it in the browser's site settings.");
      return;
    }
    try {
      const ctx = audioContext();
      await loadModule(ctx);
      const source = ctx.createMediaStreamSource(stream);
      const node = new AudioWorkletNode(ctx, PROCESSOR, { numberOfInputs: 1, numberOfOutputs: 1, channelCount: 1, channelCountMode: "explicit" });
      // Through a muted gain to the output, so the browser keeps the node running; nothing is heard.
      const mute = ctx.createGain();
      mute.gain.value = 0;
      source.connect(node).connect(mute).connect(ctx.destination);
      frames.current = [];
      node.port.onmessage = (e: MessageEvent<{ t: number; hz: number; clarity: number; db: number }>) => {
        const f = toFrame(e.data);
        const list = frames.current;
        list.push(f);
        now.current = f.t;
        let drop = 0;
        while (drop < list.length && list[drop].t < f.t - HISTORY_S) drop++;
        if (drop) list.splice(0, drop);
      };
      teardown.current = () => {
        node.port.onmessage = null;
        source.disconnect();
        node.disconnect();
        mute.disconnect();
        stream.getTracks().forEach((t) => t.stop());
      };
      setState("on");
    } catch (e) {
      stream.getTracks().forEach((t) => t.stop());
      setState("off");
      setError(`Live analysis could not start: ${e instanceof Error ? e.message : String(e)}`);
    }
  }, []);

  // Leaving the page (or hiding it: pages stay mounted while hidden) releases the microphone.
  useLayoutEffect(() => stop, [stop]);

  return { state, error, frames, now, start, stop };
}
