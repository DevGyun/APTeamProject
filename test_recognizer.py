"""기타 없이 인식 성능을 확인하는 테스트.

기타 줄 소리를 흉내 내는 합성음(Karplus-Strong)으로 각 코드를 만들어
그룹별로 정답을 맞히는지 본다.   실행: python test_recognizer.py
"""

import numpy as np

from chord_data import chord_midi_notes, load_chords, load_groups, make_template
from recognizer import SAMPLE_RATE, chroma_from_audio, recognize

CAPTURE_SEC = 0.6


def pluck(freq, seconds, rng):
    """Karplus-Strong: 잡음을 짧은 지연선에 넣고 반복해서 평균내면 줄 튕긴 소리가 된다."""
    n = int(seconds * SAMPLE_RATE)
    period = int(round(SAMPLE_RATE / freq))
    buf = rng.uniform(-1, 1, period)
    out = np.zeros(n)
    for i in range(n):
        out[i] = buf[i % period]
        buf[i % period] = 0.996 * 0.5 * (buf[i % period] + buf[(i + 1) % period])
    return out


def strum(frets, rng, detune_cents=0.0):
    sound = np.zeros(int(1.0 * SAMPLE_RATE))
    for k, note in enumerate(chord_midi_notes(frets)):
        freq = 440.0 * 2 ** ((note - 69 + detune_cents / 100) / 12)
        start = int(k * 0.012 * SAMPLE_RATE)  # 아래 줄부터 12ms 간격으로 긁기
        tone = pluck(freq, 1.0, rng) * rng.uniform(0.6, 1.0)
        sound[start:] += tone[: len(sound) - start]
    sound += rng.normal(0, 0.02, len(sound))  # 주변 잡음
    skip = int(0.08 * SAMPLE_RATE)
    return sound[skip: skip + int(CAPTURE_SEC * SAMPLE_RATE)]


def main():
    chords = load_chords()
    templates = {name: make_template(frets) for name, frets in chords.items()}
    rng = np.random.default_rng(0)

    total = 0
    correct = 0
    for group in load_groups():
        group_templates = {c: templates[c] for c in group["chords"]}
        misses = []
        for chord in group["chords"]:
            for detune in (-15, 0, 15):
                audio = strum(chords[chord], rng, detune)
                guess, score = recognize(chroma_from_audio(audio), group_templates)
                total += 1
                if guess == chord:
                    correct += 1
                else:
                    misses.append(f"{chord}->{guess}({score:.2f})")
        print(f"{group['name']:<10} 틀림: {', '.join(misses) if misses else '없음'}")
    print(f"\n전체 {total}번 중 {correct}번 정답 ({correct / total:.0%})")


if __name__ == "__main__":
    main()
