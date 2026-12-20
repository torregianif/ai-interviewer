import { useCallback, useEffect, useRef, useState } from "react";
import { AUDIO_FETCH_ERROR, fetchInterviewerAudio, prefetchInterviewerAudio } from "./fetch-interviewer-audio";
import type { SpeechStatus } from "./types";

interface UseInterviewerAudioArgs {
  audioUrl: string | undefined;
  enabled: boolean;
  prefetchUrl?: string;
}

export function useInterviewerAudio({ audioUrl, enabled, prefetchUrl }: UseInterviewerAudioArgs) {
  const [status, setStatus] = useState<SpeechStatus>("idle");
  const [wav, setWav] = useState<ArrayBuffer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const wavRef = useRef<ArrayBuffer | null>(null);

  useEffect(() => {
    prefetchInterviewerAudio(prefetchUrl);
  }, [prefetchUrl]);

  useEffect(() => {
    if (!enabled || !audioUrl) {
      setStatus("idle");
      setWav(null);
      wavRef.current = null;
      setError(null);
      return;
    }

    let cancelled = false;
    setStatus("loading");
    setError(null);
    setWav(null);
    wavRef.current = null;

    void fetchInterviewerAudio(audioUrl)
      .then((buffer) => {
        if (cancelled) return;
        wavRef.current = buffer;
        setWav(buffer);
      })
      .catch(() => {
        if (cancelled) return;
        setError(AUDIO_FETCH_ERROR);
        setStatus("error");
      });

    return () => {
      cancelled = true;
    };
  }, [attempt, audioUrl, enabled]);

  const markPlaying = useCallback(() => setStatus("playing"), []);
  const markEnded = useCallback(() => setStatus("ended"), []);
  const markBlocked = useCallback(() => setStatus("blocked"), []);
  const markError = useCallback((message = AUDIO_FETCH_ERROR) => {
    setError(message);
    setStatus("error");
  }, []);
  const retry = useCallback(() => setAttempt((value) => value + 1), []);

  return {
    status,
    wav,
    error,
    playId: attempt,
    markPlaying,
    markEnded,
    markBlocked,
    markError,
    retry,
  };
}
