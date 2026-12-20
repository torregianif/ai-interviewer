declare module "@met4citizen/talkinghead" {
  export class TalkingHead {
    audioCtx: AudioContext;
    audioSpeechGainNode: GainNode;
    audioReverbNode: AudioNode;
    isSpeaking: boolean;
    isAudioPlaying: boolean;
    opt: { update: ((dt: number) => void) | null };
    mtAvatar: Record<string, { newvalue: number; needsUpdate: boolean } | undefined>;
    constructor(node: HTMLElement, opt?: Record<string, unknown>);
    showAvatar(avatar: Record<string, unknown>): Promise<void>;
    speakAudio(audio: { audio: AudioBuffer }, opt?: { isRaw?: boolean }): void;
    stopSpeaking(): void;
    stop(): void;
  }
}

declare module "@met4citizen/headaudio/modules/headaudio.mjs" {
  export class HeadAudio extends AudioWorkletNode {
    onvalue: ((key: string, value: number) => void) | null;
    constructor(audioCtx: AudioContext, options?: Record<string, unknown>);
    loadModel(url: string): Promise<void>;
    update(dt: number): void;
    start(): void;
    stop(): void;
  }
}
