import { HeadAudio } from "@met4citizen/headaudio/modules/headaudio.mjs";
import { TalkingHead } from "@met4citizen/talkinghead";

const AVATAR_URL = "/avatars/avatarsdk.glb";
const WORKLET_URL = "/headaudio/headworklet.min.mjs";
const MODEL_URL = "/headaudio/model-en-mixed.bin";
const LIPSYNC_DELAY_SECONDS = 0.1;
const PLAYBACK_START_TIMEOUT_MS = 2000;
const PLAYBACK_POLL_MS = 40;

export type PlayResult = "ended" | "blocked";

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => {
    window.setTimeout(resolve, ms);
  });
}

function prefersReducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export class TalkingHeadPlayer {
  private head: TalkingHead | null = null;
  private audio: HeadAudio | null = null;
  private delay: DelayNode | null = null;

  async mount(node: HTMLElement): Promise<void> {
    const reduced = prefersReducedMotion();
    const head = new TalkingHead(node, {
      cameraView: "upper",
      cameraRotateEnable: false,
      lipsyncLang: "en",
      avatarMood: "neutral",
      avatarIdleEyeContact: 0.6,
      avatarSpeakingEyeContact: 0.8,
      avatarIdleHeadMove: reduced ? 0 : 0.35,
      avatarSpeakingHeadMove: reduced ? 0.05 : 0.4,
      modelMovementFactor: reduced ? 0 : 0.6,
    });
    this.head = head;

    await head.audioCtx.audioWorklet.addModule(WORKLET_URL);
    const audio = new HeadAudio(head.audioCtx, {
      visemeMinMs: 120,
      parameterData: { vadGateActiveDb: -40, vadGateInactiveDb: -60 },
    });
    await audio.loadModel(MODEL_URL);
    audio.onvalue = (key, value) => {
      const target = head.mtAvatar[key];
      if (!target) return;
      Object.assign(target, { newvalue: value, needsUpdate: true });
    };
    head.audioSpeechGainNode.connect(audio);
    const delay = new DelayNode(head.audioCtx, { delayTime: LIPSYNC_DELAY_SECONDS });
    head.audioSpeechGainNode.disconnect(head.audioReverbNode);
    head.audioSpeechGainNode.connect(delay);
    delay.connect(head.audioReverbNode);
    head.opt.update = (dt) => audio.update(dt);
    audio.start();
    this.audio = audio;
    this.delay = delay;

    await head.showAvatar({
      url: AVATAR_URL,
      body: "M",
      lipsyncLang: "en",
      avatarMood: "neutral",
      retarget: {
        Neck: { z: -0.01, rx: -0.15 },
        Neck1: { z: -0.01, rx: -0.15 },
        Neck2: { z: -0.01, rx: -0.15 },
        LeftShoulder: { rz: -0.3 },
        RightShoulder: { rz: 0.3 },
        scaleToEyesLevel: 1.0,
        origin: { y: -0.1 },
      },
      baseline: {
        headRotateX: -0.04,
        eyeBlinkLeft: 0.05,
        eyeBlinkRight: 0.05,
      },
    });
  }

  async resume(): Promise<boolean> {
    const context = this.head?.audioCtx;
    if (!context) return false;
    if (context.state === "suspended" || context.state === "interrupted") {
      try {
        await context.resume();
      } catch {
        return false;
      }
    }
    return context.state === "running";
  }

  async play(wav: ArrayBuffer): Promise<PlayResult> {
    const head = this.head;
    if (!head) throw new Error("Avatar is not ready.");
    const running = await this.resume();
    if (!running) return "blocked";

    const buffer = await head.audioCtx.decodeAudioData(wav.slice(0));
    head.stopSpeaking();
    head.speakAudio({ audio: buffer }, { isRaw: true });

    const startedAt = Date.now();
    while (!head.isSpeaking && !head.isAudioPlaying) {
      if (head.audioCtx.state !== "running") return "blocked";
      if (Date.now() - startedAt > PLAYBACK_START_TIMEOUT_MS) {
        throw new Error("Could not play the interviewer's voice.");
      }
      await wait(PLAYBACK_POLL_MS);
    }

    while (head.isSpeaking || head.isAudioPlaying) {
      await wait(PLAYBACK_POLL_MS);
    }
    return "ended";
  }

  dispose(): void {
    this.audio?.stop();
    this.head?.stopSpeaking();
    this.head?.stop();
    this.delay?.disconnect();
    this.head = null;
    this.audio = null;
    this.delay = null;
  }
}

export async function playFallbackAudio(wav: ArrayBuffer): Promise<PlayResult> {
  const context = new AudioContext();
  try {
    if (context.state === "suspended") await context.resume();
    if (context.state !== "running") return "blocked";
    const buffer = await context.decodeAudioData(wav.slice(0));
    await new Promise<void>((resolve, reject) => {
      const source = context.createBufferSource();
      source.buffer = buffer;
      source.connect(context.destination);
      source.onended = () => resolve();
      try {
        source.start();
      } catch (error) {
        reject(error);
      }
    });
    return "ended";
  } finally {
    await context.close();
  }
}
