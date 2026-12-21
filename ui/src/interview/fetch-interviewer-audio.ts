import { resolveAudioUrl } from "./resolve-audio-url";

const cache = new Map<string, Promise<ArrayBuffer>>();

export const AUDIO_FETCH_ERROR = "Could not load the interviewer's voice. Try again.";

export function fetchInterviewerAudio(audioUrl: string): Promise<ArrayBuffer> {
  const resolved = resolveAudioUrl(audioUrl);
  const cached = cache.get(resolved);
  if (cached) return cached;

  const pending = fetch(resolved)
    .then(async (response) => {
      if (!response.ok) throw new Error(AUDIO_FETCH_ERROR);
      return response.arrayBuffer();
    })
    .catch((error: unknown) => {
      cache.delete(resolved);
      throw error instanceof Error ? error : new Error(AUDIO_FETCH_ERROR);
    });

  cache.set(resolved, pending);
  return pending;
}

export function prefetchInterviewerAudio(audioUrl: string | undefined): void {
  if (!audioUrl) return;
  void fetchInterviewerAudio(audioUrl).catch(() => undefined);
}

export function clearInterviewerAudioCache(): void {
  cache.clear();
}
