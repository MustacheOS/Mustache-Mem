"""Reader for the mustache-embed model. It needs only NumPy, and it uses the CPU only.
The model has one vector for each word or part of a word. The vector of a text is the mean of these vectors, at length 1.
The file keeps each number in 4 bits (two in each byte), with one scale for each word."""
from __future__ import annotations

import os
import unicodedata

import numpy as np

MAX_WORD = 60    # a longer word is ignored


def split(text: str) -> list[str]:
    """Lower-case words with no accents. Each punctuation mark and each CJK character is a word."""
    out, word = [], []
    for c in unicodedata.normalize("NFD", text):
        cat = unicodedata.category(c)
        if cat == "Mn" or c == "\ufffd" or (cat[0] == "C" and c not in "\t\n\r"):
            continue
        if c.isspace():
            part = None
        elif cat[0] == "P" or c in "$+<=>^`|~" or 0x3400 <= ord(c) <= 0x9FFF or 0xF900 <= ord(c) <= 0xFAFF or ord(c) >= 0x20000:
            part = c
        else:
            word.append(c)
            continue
        if word:
            out.append("".join(word).lower())
            word = []
        if part:
            out.append(part)
    if word:
        out.append("".join(word).lower())
    return out


class Embedder:
    def __init__(self, folder: str):
        with open(os.path.join(folder, "vocab.txt"), encoding="utf-8", newline="\n") as f:
            self.vocab = {w: i for i, w in enumerate(f.read().split("\n"))}
        with np.load(os.path.join(folder, "model.npz"), allow_pickle=False) as f:
            self.table, self.scale = f["table"], f["scale"]
        if len(self.vocab) != len(self.table):
            raise ValueError("the word list and the table do not agree")
        self.dim = self.table.shape[1] * 2

    def ids(self, text: str) -> list[int]:
        """The longest known part first, from left to right. A word with an unknown part is ignored."""
        out = []
        for w in split(text):
            if len(w) > MAX_WORD:
                continue
            a, got = 0, []
            while a < len(w):
                for b in range(len(w), a, -1):
                    i = self.vocab.get(w[a:b] if a == 0 else "##" + w[a:b])
                    if i is not None:
                        break
                else:
                    got = []
                    break
                got.append(i)
                a = b
            out += got
        return out

    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), np.float32)
        for i, t in enumerate(texts):
            ids = self.ids(t)
            if ids:
                b = self.table[ids]
                v = np.empty((len(ids), self.dim), np.float32)
                v[:, ::2], v[:, 1::2] = b & 15, b >> 4
                out[i] = ((v - 8) * self.scale[ids]).mean(0)
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-8)
