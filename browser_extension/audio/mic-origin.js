(() => {
  const trackOutputs = new WeakMap();
  const trackInputs = new WeakMap();
  const trackParents = new WeakMap();
  const capturedMicrophones = new WeakSet();
  const capturesByDevice = new Map();
  const displayTracks = new Set();
  const inputs = new WeakMap();
  const outputs = new WeakMap();

  const media = globalThis.navigator?.mediaDevices;
  function rememberDisplay(stream) {
    for (const track of stream.getTracks()) displayTracks.add(track);
  }
  const getUserMedia = media?.getUserMedia;
  if (getUserMedia) {
    media.getUserMedia = function (constraints) {
      const result = getUserMedia.call(this, constraints);
      if (constraints?.audio?.mandatory?.chromeMediaSource || constraints?.video?.mandatory?.chromeMediaSource) {
        void result.then(rememberDisplay).catch(() => {});
      } else if (constraints?.audio) {
        void result.then((stream) => {
          for (const track of stream.getAudioTracks()) {
            capturedMicrophones.add(track);
            const { deviceId } = track.getSettings();
            if (!deviceId) continue;
            const captures = capturesByDevice.get(deviceId) ?? new Set();
            for (const previous of captures) {
              if (previous.readyState !== "live") captures.delete(previous);
            }
            captures.add(track);
            capturesByDevice.set(deviceId, captures);
          }
        }).catch(() => {});
      }
      return result;
    };
  }
  const getDisplayMedia = media?.getDisplayMedia;
  if (getDisplayMedia) {
    media.getDisplayMedia = function (...args) {
      const result = getDisplayMedia.apply(this, args);
      void result.then(rememberDisplay).catch(() => {});
      return result;
    };
  }

  globalThis.MeetlateIsSharingDisplay = () => {
    for (const track of displayTracks) {
      if (track.readyState !== "live") displayTracks.delete(track);
    }
    return displayTracks.size > 0;
  };

  globalThis.MeetlateActiveMicrophone = () => {
    const devices = [];
    for (const captures of capturesByDevice.values()) {
      const tracks = [...captures].filter((track) => track.readyState === "live" && track.enabled && !track.muted);
      if (tracks.length) devices.push(tracks.at(-1));
    }
    return devices.length === 1 ? devices[0] : undefined;
  };

  const context = AudioContext.prototype;
  const createSource = context.createMediaStreamSource;
  context.createMediaStreamSource = function (stream) {
    const node = createSource.call(this, stream);
    trackInputs.set(node, stream.getAudioTracks());
    return node;
  };

  const createTrackSource = context.createMediaStreamTrackSource;
  if (createTrackSource) {
    context.createMediaStreamTrackSource = function (track) {
      const node = createTrackSource.call(this, track);
      trackInputs.set(node, [track]);
      return node;
    };
  }

  const createDestination = context.createMediaStreamDestination;
  function rememberDestination(node) {
    for (const track of node.stream.getAudioTracks()) trackOutputs.set(track, node);
  }
  context.createMediaStreamDestination = function () {
    const node = createDestination.call(this);
    rememberDestination(node);
    return node;
  };

  function observeConstructor(name, remember) {
    if (!globalThis[name]) return;
    globalThis[name] = new Proxy(globalThis[name], {
      construct(Original, args, NewTarget) {
        const node = Reflect.construct(Original, args, NewTarget);
        remember(node, args[1]);
        return node;
      },
    });
  }
  observeConstructor("MediaStreamAudioSourceNode", (node, options) => {
    trackInputs.set(node, options.mediaStream.getAudioTracks());
  });
  observeConstructor("MediaStreamTrackAudioSourceNode", (node, options) => {
    trackInputs.set(node, [options.mediaStreamTrack]);
  });
  observeConstructor("MediaStreamAudioDestinationNode", rememberDestination);

  const nativeClone = MediaStreamTrack.prototype.clone;
  MediaStreamTrack.prototype.clone = function () {
    const clone = nativeClone.call(this);
    if (this.kind === "audio") trackParents.set(clone, this);
    return clone;
  };

  if (globalThis.MediaStream) {
    const nativeStreamClone = MediaStream.prototype.clone;
    MediaStream.prototype.clone = function () {
      const clone = nativeStreamClone.call(this);
      const originals = this.getAudioTracks();
      if (originals.length === 1) trackParents.set(clone.getAudioTracks()[0], originals[0]);
      return clone;
    };
  }

  const nativeConnect = AudioNode.prototype.connect;
  const nativeDisconnect = AudioNode.prototype.disconnect;
  AudioNode.prototype.connect = function (...args) {
    const result = nativeConnect.apply(this, args);
    const [destination] = args;
    if (destination instanceof AudioNode) {
      if (!outputs.has(this)) outputs.set(this, new Set());
      if (!inputs.has(destination)) inputs.set(destination, new Set());
      outputs.get(this).add(destination);
      inputs.get(destination).add(this);
    }
    return result;
  };
  AudioNode.prototype.disconnect = function (...args) {
    const result = nativeDisconnect.apply(this, args);
    const [destination] = args;
    // An indexed disconnect can leave other channels connected to the same node.
    if (args.length && !(args.length === 1 && destination instanceof AudioNode)) return result;
    for (const node of outputs.get(this) ?? []) {
      if (!(destination instanceof AudioNode) || node === destination) {
        inputs.get(node)?.delete(this);
        outputs.get(this).delete(node);
      }
    }
    return result;
  };

  // Trust a processed track only when every upstream source is a known microphone.
  globalThis.MeetlateMicrophoneSources = (track, isPhysical) => {
    const result = new Set();
    const visiting = new Set();
    const verified = new Set();
    function visitTrack(candidate) {
      if (candidate?.kind !== "audio" || candidate.readyState !== "live") return false;
      if (capturedMicrophones.has(candidate) || isPhysical(candidate)) {
        result.add(candidate);
        return true;
      }
      const parent = trackParents.get(candidate);
      if (parent) return visitTrack(parent);
      const output = trackOutputs.get(candidate);
      if (output) return visit(output);
      const captures = capturesByDevice.get(candidate.getSettings().deviceId);
      const live = [...(captures ?? [])].filter(({ readyState }) => readyState === "live");
      if (live.length !== 1) return false;
      result.add(live[0]);
      return true;
    }
    function visit(node) {
      if (verified.has(node)) return true;
      if (!node || visiting.has(node)) return false;
      visiting.add(node);
      const tracks = trackInputs.get(node);
      const upstream = inputs.get(node);
      const valid = tracks ? tracks.length > 0 && tracks.every(visitTrack) :
        Boolean(upstream?.size && [...upstream].every(visit));
      visiting.delete(node);
      if (valid) verified.add(node);
      return valid;
    }
    return visitTrack(track) ? [...result] : [];
  };
})();
