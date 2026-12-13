(() => {
  const frameBytes = 1024;
  const maxWavBytes = 4 * 1024 * 1024;

  function encode(buffer) {
    const bytes = new Uint8Array(buffer);
    let raw = "";
    for (let index = 0; index < bytes.length; index += 8192) {
      raw += String.fromCharCode(...bytes.subarray(index, index + 8192));
    }
    return btoa(raw);
  }

  function decode(encoded, maxBytes) {
    if (typeof encoded !== "string" || encoded.length > Math.ceil(maxBytes / 3) * 4) return null;
    try {
      const raw = atob(encoded);
      if (raw.length > maxBytes) return null;
      return Uint8Array.from(raw, (char) => char.charCodeAt(0)).buffer;
    } catch {
      return null;
    }
  }

  function isWav(buffer) {
    if (!(buffer instanceof ArrayBuffer) || buffer.byteLength < 44 || buffer.byteLength > maxWavBytes) {
      return false;
    }
    const header = new DataView(buffer);
    return header.getUint32(0) === 0x52494646 && header.getUint32(8) === 0x57415645;
  }

  globalThis.MeetlateAudioPayload = Object.freeze({ frameBytes, maxWavBytes, encode, decode, isWav });
})();
