import { memo, useEffect, useRef, useState } from "react";
import type { PlayResult, TalkingHeadPlayer } from "../talking-head-player";

interface TalkingHeadAvatarProps {
  wav: ArrayBuffer | null;
  playId: number;
  playToken: number;
  onReady: () => void;
  onFailed: () => void;
  onPlaying: () => void;
  onEnded: () => void;
  onBlocked: () => void;
  onPlayError: () => void;
}

export const TalkingHeadAvatar = memo(function TalkingHeadAvatar({
  wav,
  playId,
  playToken,
  onReady,
  onFailed,
  onPlaying,
  onEnded,
  onBlocked,
  onPlayError,
}: TalkingHeadAvatarProps) {
  const nodeRef = useRef<HTMLDivElement | null>(null);
  const playerRef = useRef<TalkingHeadPlayer | null>(null);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
  const callbacks = useRef({ onReady, onFailed, onPlaying, onEnded, onBlocked, onPlayError });
  callbacks.current = { onReady, onFailed, onPlaying, onEnded, onBlocked, onPlayError };

  useEffect(() => {
    const node = nodeRef.current;
    if (!node) return;
    let cancelled = false;
    let player: TalkingHeadPlayer | null = null;

    void import("../talking-head-player")
      .then(async ({ TalkingHeadPlayer }) => {
        if (cancelled) return;
        player = new TalkingHeadPlayer();
        playerRef.current = player;
        await player.mount(node);
      })
      .then(() => {
        if (cancelled) return;
        setReady(true);
        callbacks.current.onReady();
      })
      .catch(() => {
        if (cancelled) return;
        setFailed(true);
        callbacks.current.onFailed();
      });

    return () => {
      cancelled = true;
      player?.dispose();
      playerRef.current = null;
    };
  }, []);

  useEffect(() => {
    if (!wav || playToken === 0) return;
    let cancelled = false;

    const finish = (result: PlayResult) => {
      if (cancelled) return;
      if (result === "blocked") {
        callbacks.current.onBlocked();
        return;
      }
      callbacks.current.onEnded();
    };

    const run = async () => {
      if (!failed && (!ready || !playerRef.current)) return;
      callbacks.current.onPlaying();
      try {
        if (failed) {
          const { playFallbackAudio } = await import("../talking-head-player");
          finish(await playFallbackAudio(wav));
          return;
        }
        const player = playerRef.current;
        if (!player) return;
        finish(await player.play(wav));
      } catch {
        if (!cancelled) callbacks.current.onPlayError();
      }
    };

    void run();
    return () => {
      cancelled = true;
    };
  }, [failed, playId, playToken, ready, wav]);

  if (failed) {
    return <FallbackPortrait />;
  }

  return <div ref={nodeRef} className="h-72 w-full max-w-md sm:h-80" aria-hidden="true" />;
});

function FallbackPortrait() {
  return (
    <svg viewBox="0 0 280 320" className="h-72 max-h-[46vh] w-auto sm:h-80" aria-hidden="true">
      <ellipse cx="140" cy="292" rx="78" ry="14" fill="#e6dfd4" />
      <path d="M48 320c8-78 34-118 92-118s84 40 92 118" fill="#1e3a5f" />
      <circle cx="140" cy="132" r="58" fill="#e0b894" />
      <path
        d="M86 118c8-42 34-62 54-62s46 20 54 62c-10-18-28-28-54-28s-44 10-54 28z"
        fill="#292524"
      />
      <circle cx="118" cy="136" r="4.5" fill="#1c1917" />
      <circle cx="162" cy="136" r="4.5" fill="#1c1917" />
    </svg>
  );
}
