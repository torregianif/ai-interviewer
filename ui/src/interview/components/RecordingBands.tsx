import { useEffect, useRef } from "react";

const BAND_COUNT = 12;
const MIN_LEVEL = 0.12;

interface RecordingBandsProps {
  stream: MediaStream;
}

export function RecordingBands({ stream }: RecordingBandsProps) {
  const bars = useRef<Array<HTMLSpanElement | null>>([]);

  useEffect(() => {
    const AudioCtx = window.AudioContext;
    if (!AudioCtx) return;

    const context = new AudioCtx();
    let source: MediaStreamAudioSourceNode;
    try {
      source = context.createMediaStreamSource(stream);
    } catch {
      void context.close();
      return;
    }

    const analyser = context.createAnalyser();
    analyser.fftSize = 64;
    analyser.smoothingTimeConstant = 0.8;
    source.connect(analyser);
    const bins = new Uint8Array(analyser.frequencyBinCount);
    const step = Math.max(1, Math.floor(bins.length / BAND_COUNT));
    let frame = 0;

    let cancelled = false;

    const paint = () => {
      if (cancelled) return;
      analyser.getByteFrequencyData(bins);
      bars.current.forEach((bar, index) => {
        if (!bar) return;
        const level = MIN_LEVEL + ((bins[index * step] ?? 0) / 255) * (1 - MIN_LEVEL);
        bar.style.transform = `scaleY(${level})`;
      });
      frame = requestAnimationFrame(paint);
    };

    void context
      .resume()
      .then(() => {
        if (!cancelled) paint();
      })
      .catch(() => undefined);

    return () => {
      cancelled = true;
      cancelAnimationFrame(frame);
      source.disconnect();
      void context.close();
    };
  }, [stream]);

  return (
    <div role="img" aria-label="Microphone level" className="flex h-8 w-44 items-center justify-center gap-1">
      {Array.from({ length: BAND_COUNT }, (_, index) => (
        <span
          key={index}
          ref={(node) => {
            bars.current[index] = node;
          }}
          aria-hidden="true"
          className="h-full w-1 origin-center rounded-full bg-danger"
          style={{ transform: `scaleY(${MIN_LEVEL})` }}
        />
      ))}
    </div>
  );
}
