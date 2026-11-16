import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from "react";
import { fmt } from "../lib/format";
import { Icon } from "./Icon";

export interface PlayerHandle {
  seek: (t: number, play?: boolean) => void;
  toggle: () => void;
}
interface Props {
  src: string;
  onTime: (t: number) => void;
  onMeta?: (m: { width: number; height: number; duration: number }) => void;
}

/** The finished video with the design's own control bar (play, time, scrubber). */
export const VideoPlayer = forwardRef<PlayerHandle, Props>(function VideoPlayer({ src, onTime, onMeta }, ref) {
  const v = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const [t, setT] = useState(0);
  const [dur, setDur] = useState(0);
  const [land, setLand] = useState(false);

  useImperativeHandle(ref, () => ({
    seek: (time, play) => {
      const el = v.current; if (!el) return;
      el.currentTime = Math.max(0, time);
      if (play) void el.play();
    },
    toggle: () => { const el = v.current; if (!el) return; if (el.paused) void el.play(); else el.pause(); },
  }));

  useEffect(() => {
    const el = v.current; if (!el) return;
    const tick = () => { setT(el.currentTime); onTime(el.currentTime); };
    el.addEventListener("timeupdate", tick); el.addEventListener("seeked", tick);
    return () => { el.removeEventListener("timeupdate", tick); el.removeEventListener("seeked", tick); };
  }, [onTime]);

  return (
    <div className={`plr${land ? " land" : ""}`} style={{ background: "#0F1115" }}>
      <video
        ref={v} src={src} preload="metadata" playsInline aria-label="Finished video"
        style={{ position: "absolute", inset: 0, width: "100%", height: "calc(100% - 48px)", objectFit: "contain" }}
        onLoadedMetadata={(e) => {
          const el = e.currentTarget;
          setDur(el.duration); setLand(el.videoWidth > el.videoHeight);
          onMeta?.({ width: el.videoWidth, height: el.videoHeight, duration: el.duration });
        }}
        onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onClick={() => v.current && (v.current.paused ? void v.current.play() : v.current.pause())}
      />
      <div className="plr-bar">
        <button className="pb" type="button" aria-label={playing ? "Pause" : "Play"} title={`${playing ? "Pause" : "Play"} (Space)`}
          onClick={() => v.current && (v.current.paused ? void v.current.play() : v.current.pause())}>
          <Icon name={playing ? "pause" : "play"} />
        </button>
        <span className="mono">{fmt(t)} / {fmt(dur)}</span>
        <div className="scr" role="slider" tabIndex={0} aria-label="Seek" aria-valuemin={0} aria-valuemax={Math.round(dur)} aria-valuenow={Math.round(t)}
          style={{ cursor: "pointer", height: 6 }}
          onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); if (v.current && dur) v.current.currentTime = ((e.clientX - r.left) / r.width) * dur; }}>
          <i style={{ width: `${dur ? (t / dur) * 100 : 0}%` }} />
        </div>
      </div>
    </div>
  );
});
