import re

class SentenceBuffer:
    _boundary = re.compile(
        r"""[.!?]+["'”’)\]]*\s+(?=\S)"""
    )

    _abbreviations = {
        "dr", "mr", "mrs", "ms", "prof",
        "doc", "doç", "örn", "vb", "vs",
        "etc", "sr", "jr"
    }

    def __init__(self):
        self._buffer = ""

    def feed(self, chunk: str) -> list[str]:
        self._buffer += chunk
        sentences = []
        start = 0

        for match in self._boundary.finditer(
            self._buffer
        ):
            next_char = self._buffer[match.end()]
            if not next_char.isupper():
                continue

            prefix = self._buffer[
                start:match.start()
            ]

            if match.group().startswith("."):
                word_match = re.search(
                    r"([^\W\d_]+)$",
                    prefix
                )

                if word_match:
                    word = word_match.group(1).lower()

                    if (
                        word in self._abbreviations
                        or len(word) == 1
                    ):
                        continue

            sentence = self._buffer[
                start:match.end()
            ].strip()
            if sentence:
                sentences.append(sentence)
            start = match.end()
        self._buffer = self._buffer[start:]

        return sentences

    def flush(self) -> list[str]:
        remaining = self._buffer.strip()
        self._buffer = ""
        return [remaining] if remaining else []

    def reset(self) -> None:
        self._buffer = ""