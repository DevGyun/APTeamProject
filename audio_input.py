"""마이크를 계속 듣다가 기타를 '친 순간'을 찾아 그 뒤 소리를 잘라 넘겨주는 모듈.

소리 처리는 sounddevice가 따로 돌리는 스레드(콜백)에서 일어나고,
결과는 queue에 넣어 두면 화면(tkinter) 쪽에서 꺼내 쓴다.
"""

import queue
import time
from collections import deque

import numpy as np
import sounddevice as sd

from recognizer import SAMPLE_RATE

BLOCK_SIZE = 512             # 한 번에 받는 샘플 수 (약 23ms)
SKIP_SEC = 0.08              # 친 직후 '딱' 하는 잡음 구간은 건너뛴다
CAPTURE_SEC = 0.6            # 분석에 쓸 길이
RISE_RATIO = 2.5             # 직전 평균보다 이만큼 커지면 새로 친 것으로 본다
HISTORY_BLOCKS = 8           # 직전 평균을 낼 블록 수 (약 0.19초)


class MicListener:
    def __init__(self):
        self.results = queue.Queue()   # (친 시각, 소리 조각)
        self.level = 0.0               # 현재 소리 크기 (화면 막대용)
        self.min_level = 0.02          # 이보다 작은 소리는 무시 (감도)
        self.accepting = False         # 지금 판정을 받을지 (코드가 화면에 떠 있을 때만 True)
        self._history = deque(maxlen=HISTORY_BLOCKS)
        self._capture = None           # 모으는 중인 소리 블록들
        self._capture_time = 0.0
        self._skip_left = 0
        self._stream = None

    def start(self):
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, blocksize=BLOCK_SIZE,
            dtype="float32", callback=self._callback)
        self._stream.start()

    def stop(self):
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

    def clear(self):
        """이전에 쌓인 결과를 버린다 (새 코드가 화면에 뜰 때 호출)."""
        while not self.results.empty():
            self.results.get_nowait()

    def _callback(self, indata, frames, time_info, status):
        block = indata[:, 0].copy()
        rms = float(np.sqrt(np.mean(block ** 2)))
        self.level = rms

        if self._capture is not None:
            self._collect(block)
        elif self.accepting and self._is_onset(rms):
            self._capture = []
            self._capture_time = time.perf_counter()
            self._skip_left = int(SKIP_SEC * SAMPLE_RATE)

        self._history.append(rms)

    def _is_onset(self, rms):
        if rms < self.min_level or len(self._history) < HISTORY_BLOCKS:
            return False
        recent = sum(self._history) / len(self._history)
        return rms > recent * RISE_RATIO

    def _collect(self, block):
        if self._skip_left > 0:
            cut = min(self._skip_left, len(block))
            self._skip_left -= cut
            block = block[cut:]
        self._capture.append(block)

        collected = sum(len(b) for b in self._capture)
        if collected >= CAPTURE_SEC * SAMPLE_RATE:
            samples = np.concatenate(self._capture)[: int(CAPTURE_SEC * SAMPLE_RATE)]
            self.results.put((self._capture_time, samples))
            self._capture = None
