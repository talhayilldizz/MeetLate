(() => {
  function playingAudioTracks() {
    const tracks = new Set();
    for (const player of document.querySelectorAll("audio, video")) {
      if (player.paused || player.muted || player.volume === 0) continue;
      for (const track of player.srcObject?.getAudioTracks?.() ?? []) tracks.add(track);
    }
    return tracks;
  }

  function disconnectPlayer(input) {
    if (!input.player) return;
    input.player.pause();
    input.player.srcObject = null;
    input.player = undefined;
  }

  class RemoteInputs {
    inputs = new Map();

    update(receivers, route) {
      const seen = new Set(receivers.map((receiver) => receiver.track));
      const playing = playingAudioTracks();
      const now = performance.now();
      for (const [track, input] of this.inputs) {
        if (!seen.has(track)) {
          disconnectPlayer(input);
          this.inputs.delete(track);
        }
      }
      route.setInputTracks([...seen]);
      for (const receiver of receivers) {
        const { track } = receiver;
        if (!this.inputs.has(track)) {
          this.inputs.set(track, { receiver, since: now, sourcePeak: 0, rtpPeak: null, packets: null });
        }
        const input = this.inputs.get(track);
        input.sourcePeak = Math.max(input.sourcePeak, route.inputPeak(track));
        input.matched = playing.has(track);
        if (input.matched || track.muted || !track.enabled) {
          disconnectPlayer(input);
        } else if (!input.player && now - input.since >= 500 && input.sourcePeak < 1 / 32768) {
          // Chromium can leave WebAudio silent until an audio player renders
          // this receiver (issue 40094084).
          const player = new Audio();
          player.muted = true;
          player.volume = 0;
          player.srcObject = new MediaStream([track]);
          input.player = player;
          input.playerBlocked = false;
          void player.play().catch(() => {
            if (input.player === player) input.playerBlocked = true;
          });
        }
      }
    }

    async readRtp(input) {
      const stats = await input.receiver.getStats();
      for (const report of stats.values()) {
        if (report.type !== "inbound-rtp" || (report.kind ?? report.mediaType) !== "audio" ||
            (report.trackIdentifier && report.trackIdentifier !== input.receiver.track.id)) continue;
        input.packets = Number.isSafeInteger(report.packetsReceived) ? report.packetsReceived : null;
        let level = report.audioLevel;
        if (Number.isFinite(report.totalAudioEnergy) && Number.isFinite(report.totalSamplesDuration)) {
          const previous = input.previous;
          if (previous?.id === report.id) {
            const duration = report.totalSamplesDuration - previous.duration;
            const energy = report.totalAudioEnergy - previous.energy;
            if (duration > 0 && energy >= 0) level = Math.max(level || 0, Math.sqrt(energy / duration));
          }
          input.previous = { id: report.id, duration: report.totalSamplesDuration, energy: report.totalAudioEnergy };
        }
        if (Number.isFinite(level) && level >= 0) input.rtpPeak = Math.max(input.rtpPeak ?? 0, level);
      }
    }

    async snapshot() {
      await Promise.allSettled([...this.inputs.values()].map((input) => this.readRtp(input)));
      return [...this.inputs.values()].map((input) => ({
        matched: input.matched,
        player: !input.player ? "none" : input.playerBlocked ? "blocked" :
          input.player.paused ? "pending" : "playing",
        packets: input.packets,
        rtpPeak: input.rtpPeak === null ? null : Math.min(1, input.rtpPeak),
        sourcePeak: Math.min(1, input.sourcePeak),
      }));
    }

    close() {
      for (const input of this.inputs.values()) disconnectPlayer(input);
      this.inputs.clear();
    }
  }

  globalThis.MeetlateRemoteInputs = RemoteInputs;
})();
