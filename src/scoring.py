"""Questionnaire scoring for the symptom and descriptive scales."""

GAD7 = [
    "Anxiety",
    "worry",
    "worry_too_much",
    "nervous",
    "impatient",
    "enrage",
    "feel_frightened",
]
PHQ9 = [
    "No_interest",
    "depressed",
    "DFA",
    "tired",
    "bad_taste",
    "loser",
    "memory_decay",
    "Irritability",
    "idioctonia",
]
MMSE_ORIENTATION = [
    "year",
    "month",
    "day",
    "what_day",
    "season",
    "place",
    "floor",
    "street",
    "county",
    "province",
]
MMSE_REGISTRATION = ["apple", "table", "train"]
MMSE_ATTENTION = ["num93", "num86", "num79", "num72", "num65"]
MMSE_RECALL = ["apple2", "table2", "train2"]
MMSE_LANGUAGE = [
    "pen",
    "watch",
    "Chinese_guardian_lions",
    "right_hand",
    "conduplication",
    "ground",
    "close_eye",
    "sentence_repeat",
    "draw",
]
MMSE = (
    MMSE_ORIENTATION + MMSE_REGISTRATION + MMSE_ATTENTION + MMSE_RECALL + MMSE_LANGUAGE
)
SLEEP_DISTURBANCES = [
    "festless_sleep",
    "toilet",
    "poor_breathe",
    "snore",
    "cold",
    "hot",
    "nightmare",
    "pain",
    "other_factor",
]
SLEEP = [
    "go_bed_time_hours",
    "go_bed_time_minutes",
    "Sleep_interval",
    "get_up_time_hours",
    "get_up_time_minutes",
    "actual_sleep_hours",
    "actual_sleep_minutes",
    "DFA_sleeping",
    *SLEEP_DISTURBANCES,
    "sleep_quailty",
    "drug",
    "drowsiness",
    "aneuria",
]


def code(row, name, valid):
    value = row[name].strip()
    return int(value) if value in valid else None


def symptom_score(row, fields):
    answers = [code(row, name, {"1", "2", "3", "4"}) for name in fields]
    return (
        sum(value - 1 for value in answers)
        if all(value is not None for value in answers)
        else None
    )


def mmse_score(row):
    answers = [code(row, name, {"1", "2", "3"}) for name in MMSE]
    if any(value is None for value in answers):
        return None
    return sum(value == 1 for value in answers)


def number(row, name):
    try:
        return float(row[name])
    except (ValueError, TypeError):
        return None


def psqi(row):
    parts = {name: None for name in "ABCDEFG"}
    notes = []
    q = code(row, "sleep_quailty", {"1", "2", "3", "4"})
    if q is not None:
        parts["A"] = q - 1

    interval = code(row, "Sleep_interval", {"1", "2", "3", "4"})
    difficulty = code(row, "DFA_sleeping", {"1", "2", "3", "4"})
    if interval is not None and difficulty is not None:
        combined = interval + difficulty - 2
        parts["B"] = (
            0 if combined == 0 else 1 if combined <= 2 else 2 if combined <= 4 else 3
        )

    hours = number(row, "actual_sleep_hours")
    minutes = number(row, "actual_sleep_minutes")
    actual = None
    if (
        hours is not None
        and minutes is not None
        and 0 <= hours <= 24
        and 0 <= minutes < 60
    ):
        actual = hours + minutes / 60
        parts["C"] = 0 if actual > 7 else 1 if actual >= 6 else 2 if actual >= 5 else 3
    else:
        notes.append("invalid_actual_sleep_time")

    bed_h = number(row, "go_bed_time_hours")
    bed_m = number(row, "go_bed_time_minutes")
    wake_h = number(row, "get_up_time_hours")
    wake_m = number(row, "get_up_time_minutes")
    time_in_bed = None
    efficiency = None
    if all(value is not None for value in [bed_h, bed_m, wake_h, wake_m]):
        if (
            all(value.is_integer() for value in [bed_h, bed_m, wake_h, wake_m])
            and 0 <= bed_h <= 24
            and 0 <= wake_h < 24
            and 0 <= bed_m < 60
            and 0 <= wake_m < 60
        ):
            # 8-12 is interpreted as 20:00-24:00; 0-7 is after midnight.
            bed_clock = (
                bed_h
                + (12 if 8 <= bed_h <= 12 else 24 if bed_h < 8 else 0)
                + bed_m / 60
            )
            if bed_clock == 24 and bed_h == 24:
                bed_clock = 24 + bed_m / 60
            wake_clock = wake_h + 24 + wake_m / 60
            time_in_bed = wake_clock - bed_clock
            if (
                actual is not None
                and 0 < time_in_bed <= 16
                and 0 <= actual <= time_in_bed
            ):
                efficiency = 100 * actual / time_in_bed
                parts["D"] = (
                    0
                    if efficiency >= 85
                    else 1
                    if efficiency >= 75
                    else 2
                    if efficiency >= 65
                    else 3
                )
            else:
                notes.append("invalid_sleep_efficiency")
        else:
            notes.append("invalid_bed_or_wake_time")
    else:
        notes.append("missing_bed_or_wake_time")

    disturbance_codes = [
        code(row, name, {"1", "2", "3", "4"}) for name in SLEEP_DISTURBANCES
    ]
    if all(value is not None for value in disturbance_codes):
        disturbance_sum = sum(value - 1 for value in disturbance_codes)
        parts["E"] = (
            0
            if disturbance_sum == 0
            else 1
            if disturbance_sum <= 9
            else 2
            if disturbance_sum <= 18
            else 3
        )

    medicine = code(row, "drug", {"1", "2", "3", "4"})
    if medicine is not None:
        parts["F"] = medicine - 1
    daytime = [
        code(row, name, {"1", "2", "3", "4"}) for name in ["drowsiness", "aneuria"]
    ]
    if all(value is not None for value in daytime):
        daytime_sum = sum(value - 1 for value in daytime)
        parts["G"] = (
            0
            if daytime_sum == 0
            else 1
            if daytime_sum <= 2
            else 2
            if daytime_sum <= 4
            else 3
        )

    total = (
        sum(parts.values())
        if all(value is not None for value in parts.values())
        else None
    )
    return parts, total, actual, time_in_bed, efficiency, ";".join(notes)
