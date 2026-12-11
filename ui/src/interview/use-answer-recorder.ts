import { useCallback, useEffect, useRef, useState } from "react";

export const MICROPHONE_ERROR = "Allow microphone access to record your answer.";
export const RECORDING_STOPPED = "The recording stopped. Try again.";

export function useAnswerRecorder() {
  const [error, setError] = useState<string | null>(null);
  const [recording, setRecording] = useState(false);
  const [clip, setClip] = useState<Blob | null>(null);
  const [stream, setStream] = useState<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const starting = useRef(false);
  const stopping = useRef(false);
  const alive = useRef(true);
  const take = useRef(0);
  const pendingStop = useRef<((clip: Blob | null) => void) | null>(null);

  const releaseStream = useCallback(() => {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    if (alive.current) setStream(null);
  }, []);

  const settleStop = useCallback((clip: Blob | null) => {
    const resolve = pendingStop.current;
    pendingStop.current = null;
    resolve?.(clip);
  }, []);

  const stop = useCallback(() => {
    const recorder = recorderRef.current;
    if (!recorder || recorder.state === "inactive") return Promise.resolve<Blob | null>(null);
    return new Promise<Blob | null>((resolve) => {
      pendingStop.current = resolve;
      stopping.current = true;
      try {
        recorder.stop();
        setRecording(false);
      } catch {
        stopping.current = false;
        releaseStream();
        recorderRef.current = null;
        settleStop(null);
        setClip(null);
        setRecording(false);
        setError(RECORDING_STOPPED);
      }
    });
  }, [releaseStream, settleStop]);

  const clear = useCallback(() => {
    take.current += 1;
    setClip(null);
    setError(null);
    setRecording(false);
  }, []);

  const enable = useCallback(async () => {
    if (starting.current) return false;
    starting.current = true;
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach((track) => track.stop());
      return alive.current;
    } catch {
      if (alive.current) setError(MICROPHONE_ERROR);
      return false;
    } finally {
      starting.current = false;
    }
  }, []);

  const start = useCallback(async () => {
    if (starting.current) return false;
    starting.current = true;
    stopping.current = false;
    const takeId = (take.current += 1);
    setError(null);
    setClip(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!alive.current) {
        stream.getTracks().forEach((track) => track.stop());
        return false;
      }
      streamRef.current = stream;
      const recorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      const fail = () => {
        stopping.current = false;
        releaseStream();
        recorderRef.current = null;
        settleStop(null);
        if (!alive.current || take.current !== takeId) return;
        setClip(null);
        setRecording(false);
        setError(RECORDING_STOPPED);
      };
      recorder.addEventListener("dataavailable", (event) => {
        if (event.data.size > 0) chunks.push(event.data);
      });
      recorder.addEventListener("error", fail);
      recorder.addEventListener("stop", () => {
        if (!stopping.current) {
          fail();
          return;
        }
        stopping.current = false;
        releaseStream();
        recorderRef.current = null;
        const clip = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
        const kept = alive.current && take.current === takeId && clip.size > 0;
        if (kept) {
          setClip(clip);
          setRecording(false);
          settleStop(clip);
          return;
        }
        if (alive.current && take.current === takeId) {
          setClip(null);
          setRecording(false);
          setError(RECORDING_STOPPED);
        }
        settleStop(null);
      });
      recorder.start();
      recorderRef.current = recorder;
      setStream(stream);
      setRecording(true);
      return true;
    } catch {
      releaseStream();
      if (alive.current) {
        setRecording(false);
        setError(MICROPHONE_ERROR);
      }
      return false;
    } finally {
      starting.current = false;
    }
  }, [releaseStream, settleStop]);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      const recorder = recorderRef.current;
      if (recorder && recorder.state !== "inactive") recorder.stop();
      releaseStream();
      recorderRef.current = null;
    };
  }, [releaseStream]);

  return { error, recording, clip, stream, enable, start, stop, clear };
}
