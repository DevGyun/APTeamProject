"""코드 사전(chords.json)과 코드 그룹(groups.json)을 읽고 쓰는 모듈."""

import json
import os

import numpy as np

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
CHORDS_FILE = os.path.join(DATA_DIR, "chords.json")
GROUPS_FILE = os.path.join(DATA_DIR, "groups.json")

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# 표준 튜닝 개방현의 MIDI 번호 (6번 줄 E2 ~ 1번 줄 E4)
OPEN_STRINGS = [40, 45, 50, 55, 59, 64]

# 템플릿에 넣을 배음 개수. 기타 한 음은 기본음 말고도 2배, 3배 ... 주파수가 같이 울린다.
HARMONICS = 6


def load_chords():
    """코드 이름 -> 줄별 프렛 번호 리스트 (6번 줄부터, -1은 치지 않는 줄)."""
    with open(CHORDS_FILE, encoding="utf-8") as f:
        return json.load(f)


def chord_midi_notes(frets):
    """운지에서 실제로 울리는 음들의 MIDI 번호."""
    notes = []
    for string, fret in enumerate(frets):
        if fret >= 0:
            notes.append(OPEN_STRINGS[string] + fret)
    return notes


def chord_tone_names(frets):
    """구성음 이름 (중복 제거, 낮은 줄부터 나온 순서)."""
    names = []
    for note in chord_midi_notes(frets):
        name = NOTE_NAMES[note % 12]
        if name not in names:
            names.append(name)
    return names


def make_template(frets):
    """이 코드를 쳤을 때 마이크에 들릴 12음 세기 패턴(크로마)을 계산한다.

    각 줄의 기본음과 배음(2배, 3배 ... 주파수)을 12개 음 칸에 더한다.
    높은 배음일수록 소리가 작으므로 1/h 만큼만 더한다.
    """
    template = np.zeros(12)
    for note in chord_midi_notes(frets):
        for h in range(1, HARMONICS + 1):
            harmonic_note = note + 12 * np.log2(h)
            pitch_class = int(round(harmonic_note)) % 12
            template[pitch_class] += 1.0 / h
    return template / np.linalg.norm(template)


def load_groups():
    with open(GROUPS_FILE, encoding="utf-8") as f:
        return json.load(f)


def save_groups(groups):
    with open(GROUPS_FILE, "w", encoding="utf-8") as f:
        json.dump(groups, f, ensure_ascii=False, indent=2)
