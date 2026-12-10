import { useEffect, useRef, useState } from "react";

export const READ_BEAT_SECONDS = 3;

export function useAnswerTimer(seconds: number, active: boolean, onElapsed: () => void) {
  const [remaining, setRemaining] = useState(seconds);
  const [duration, setDuration] = useState(seconds);
  const onElapsedRef = useRef(onElapsed);

  if (duration !== seconds) {
    setDuration(seconds);
    setRemaining(seconds);
  }

  useEffect(() => {
    onElapsedRef.current = onElapsed;
  }, [onElapsed]);

  useEffect(() => {
    if (!active) {
      setRemaining(seconds);
      return;
    }

    setRemaining(seconds);
    if (seconds <= 0) {
      onElapsedRef.current();
      return;
    }

    let left = seconds;
    const id = window.setInterval(() => {
      left -= 1;
      setRemaining(left);
      if (left > 0) return;
      window.clearInterval(id);
      onElapsedRef.current();
    }, 1000);

    return () => window.clearInterval(id);
  }, [active, seconds]);

  return remaining;
}
