"""녹음된 소리에서 12음 세기(크로마)를 구하고, 가장 비슷한 코드를 찾는 모듈."""

import numpy as np

SAMPLE_RATE = 22050

# 분석할 주파수 범위. 기타 최저음 E2가 약 82Hz.
MIN_FREQ = 70
MAX_FREQ = 3000


def chroma_from_audio(samples, sample_rate=SAMPLE_RATE):
    """소리 조각 -> 12칸짜리 크로마 벡터 (도, 도#, 레 ... 시 순서).

    1. FFT로 주파수별 세기를 구한다.
    2. 각 주파수가 어떤 음(도~시)에 해당하는지 계산해 그 칸에 세기를 더한다.
    """
    samples = np.asarray(samples, dtype=float)
    window = np.hanning(len(samples))

    # 0을 덧붙여 FFT 길이를 늘리면 낮은 음끼리도 구분할 만큼 주파수 칸이 촘촘해진다.
    n_fft = 1 << int(np.ceil(np.log2(len(samples) * 4)))
    spectrum = np.abs(np.fft.rfft(samples * window, n=n_fft))
    freqs = np.fft.rfftfreq(n_fft, 1.0 / sample_rate)

    use = (freqs >= MIN_FREQ) & (freqs <= MAX_FREQ)
    midi = 69 + 12 * np.log2(freqs[use] / 440.0)
    pitch_class = np.round(midi).astype(int) % 12

    chroma = np.bincount(pitch_class, weights=spectrum[use] ** 2, minlength=12)
    chroma = np.sqrt(chroma)
    norm = np.linalg.norm(chroma)
    if norm == 0:
        return chroma
    return chroma / norm


def recognize(chroma, templates):
    """templates(코드 이름 -> 템플릿) 중 가장 비슷한 코드와 일치도(0~1)를 돌려준다.

    두 벡터가 모두 길이 1이므로 내적이 곧 코사인 유사도다.
    """
    best_name = None
    best_score = -1.0
    for name, template in templates.items():
        score = float(np.dot(chroma, template))
        if score > best_score:
            best_name = name
            best_score = score
    return best_name, best_score
