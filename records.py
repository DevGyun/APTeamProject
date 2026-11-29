"""연습 기록을 CSV로 저장하고, 통계를 계산하는 모듈.

- chord_log.csv : 코드 한 번 칠 때마다 한 줄 (날짜, 그룹, 코드, 인식된 코드, 정답 여부, 걸린 시간)
- round_log.csv : 한 판이 끝날 때마다 한 줄 (날짜, 그룹, 출제 수, 정답 수, 정확도, 걸린 시간, 분당 코드 수)
"""

import csv
import os
from datetime import datetime

from chord_data import DATA_DIR

CHORD_LOG = os.path.join(DATA_DIR, "chord_log.csv")
ROUND_LOG = os.path.join(DATA_DIR, "round_log.csv")

CHORD_FIELDS = ["date", "group", "chord", "recognized", "correct", "seconds"]
ROUND_FIELDS = ["date", "group", "total", "correct", "accuracy", "seconds", "cpm"]


def _append(path, fields, rows):
    new_file = not os.path.exists(path)
    # utf-8-sig: 엑셀에서 열어도 한글이 깨지지 않는다
    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        if new_file:
            writer.writeheader()
        writer.writerows(rows)


def _read(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def summarize_round(results):
    """results: [{'chord', 'recognized', 'correct', 'seconds'}, ...] -> 한 판 요약."""
    total = len(results)
    correct = sum(1 for r in results if r["correct"])
    seconds = sum(r["seconds"] for r in results)
    accuracy = correct / total if total else 0.0
    cpm = correct / (seconds / 60) if seconds > 0 else 0.0
    return {"total": total, "correct": correct, "accuracy": accuracy,
            "seconds": seconds, "cpm": cpm}


def save_round(group_name, results, summary):
    date = datetime.now().strftime("%Y-%m-%d %H:%M")
    chord_rows = [{
        "date": date, "group": group_name, "chord": r["chord"],
        "recognized": r["recognized"], "correct": 1 if r["correct"] else 0,
        "seconds": f"{r['seconds']:.2f}",
    } for r in results]
    _append(CHORD_LOG, CHORD_FIELDS, chord_rows)
    _append(ROUND_LOG, ROUND_FIELDS, [{
        "date": date, "group": group_name, "total": summary["total"],
        "correct": summary["correct"], "accuracy": f"{summary['accuracy']:.3f}",
        "seconds": f"{summary['seconds']:.2f}", "cpm": f"{summary['cpm']:.2f}",
    }])


def best_cpm(group_name):
    """이 그룹에서 지금까지 가장 높았던 분당 코드 수 (기록이 없으면 None)."""
    values = [float(r["cpm"]) for r in _read(ROUND_LOG) if r["group"] == group_name]
    return max(values) if values else None


def chord_stats():
    """전체 기록을 코드별로 묶은 통계. 출제 많은 순으로 정렬."""
    stats = {}
    for r in _read(CHORD_LOG):
        s = stats.setdefault(r["chord"], {"chord": r["chord"], "count": 0,
                                         "wrong": 0, "total_sec": 0.0})
        s["count"] += 1
        if r["correct"] == "0":
            s["wrong"] += 1
        s["total_sec"] += float(r["seconds"])

    result = []
    for s in stats.values():
        s["wrong_rate"] = s["wrong"] / s["count"]
        s["avg_sec"] = s["total_sec"] / s["count"]
        result.append(s)
    result.sort(key=lambda s: s["count"], reverse=True)
    return result


def daily_cpm():
    """날짜별 평균 분당 코드 수 -> [(날짜, 평균), ...] 날짜 순."""
    by_day = {}
    for r in _read(ROUND_LOG):
        day = r["date"][:10]
        by_day.setdefault(day, []).append(float(r["cpm"]))
    return [(day, sum(v) / len(v)) for day, v in sorted(by_day.items())]


def round_count():
    return len(_read(ROUND_LOG))
