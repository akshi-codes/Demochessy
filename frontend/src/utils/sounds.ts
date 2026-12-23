const MUTE_STORAGE_KEY = 'worldboard_muted';

class SoundEngine {
  private ctx: AudioContext | null = null;
  private muted: boolean = false;

  constructor() {
    try {
      this.muted = localStorage.getItem(MUTE_STORAGE_KEY) === 'true';
    } catch {
      this.muted = false;
    }
  }

  public isMuted(): boolean {
    return this.muted;
  }

  public setMuted(value: boolean): void {
    this.muted = value;
    try {
      localStorage.setItem(MUTE_STORAGE_KEY, value ? 'true' : 'false');
    } catch {
      // Ignore storage access errors in restricted webviews.
    }
  }

  public toggleMute(): boolean {
    this.setMuted(!this.muted);
    return this.muted;
  }

  private getContext(): AudioContext | null {
    if (this.muted) return null;
    if (typeof window === 'undefined') return null;
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtx) return null;
      this.ctx = new AudioCtx();
    }
    if (this.ctx.state === 'suspended') {
      void this.ctx.resume().catch(() => undefined);
    }
    return this.ctx;
  }

  private playTone(
    freq: number,
    endFreq: number,
    durationSec: number,
    type: OscillatorType,
    gainPeak: number,
    delaySec = 0,
  ): void {
    const ctx = this.getContext();
    if (!ctx) return;
    const now = ctx.currentTime + delaySec;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    if (endFreq !== freq) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(20, endFreq), now + durationSec);
    }
    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.exponentialRampToValueAtTime(gainPeak, now + 0.01);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + durationSec);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + durationSec + 0.02);
  }

  public playVoteClick(): void {
    this.playTone(540, 680, 0.055, 'triangle', 0.06);
  }

  public playMove(): void {
    this.playTone(210, 120, 0.08, 'triangle', 0.14);
    this.playTone(420, 260, 0.04, 'sine', 0.05);
  }

  public playCapture(): void {
    this.playTone(170, 70, 0.12, 'sawtooth', 0.11);
    this.playTone(320, 150, 0.06, 'triangle', 0.08);
  }

  public playCheck(): void {
    this.playTone(620, 660, 0.11, 'triangle', 0.11);
    this.playTone(880, 920, 0.14, 'sine', 0.1, 0.07);
  }

  public playBlunder(): void {
    this.playTone(280, 110, 0.28, 'sawtooth', 0.1);
    this.playTone(195, 78, 0.34, 'triangle', 0.12, 0.08);
  }

  public playTick(urgent: boolean): void {
    this.playTone(urgent ? 980 : 760, urgent ? 880 : 720, 0.04, 'sine', urgent ? 0.06 : 0.03);
  }

  public playCrownTransfer(): void {
    this.playTone(523.25, 523.25, 0.16, 'triangle', 0.1, 0);
    this.playTone(659.25, 659.25, 0.16, 'triangle', 0.1, 0.11);
    this.playTone(783.99, 783.99, 0.28, 'triangle', 0.12, 0.22);
  }

  public playGameOver(): void {
    this.playTone(440, 440, 0.18, 'triangle', 0.1, 0);
    this.playTone(554.37, 554.37, 0.18, 'triangle', 0.1, 0.12);
    this.playTone(659.25, 659.25, 0.3, 'triangle', 0.12, 0.24);
  }
}

export const soundEngine = new SoundEngine();
