from collections.abc import Iterable

import numpy as np

_KNOWN_DIMS = {
    "BAAI/bge-small-en-v1.5": 384,
    "intfloat/e5-small-v2": 384,
}


class Embedder:
    def __init__(self, model_name: str, batch_size: int = 64):
        self.model_name = model_name
        self.batch_size = batch_size
        self._model = None
        self.dim = _KNOWN_DIMS.get(model_name, 384)

    def _load(self):
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(model_name=self.model_name)
        return self._model

    def embed(self, texts: Iterable[str]) -> list[np.ndarray]:
        m = self._load()
        return [
            np.asarray(v, dtype="float32") for v in m.embed(list(texts), batch_size=self.batch_size)
        ]
