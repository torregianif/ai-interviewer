const DEFAULT_API_URL = "http://localhost:8000";

export function apiBaseUrl(): string {
  return import.meta.env.VITE_API_URL ?? DEFAULT_API_URL;
}

export function resolveAudioUrl(audioUrl: string, baseUrl = apiBaseUrl()): string {
  return new URL(audioUrl, baseUrl).toString();
}
