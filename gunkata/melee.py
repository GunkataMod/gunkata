"""Give close-range targets a readable approach and a sustained strike window."""
from math import atan2, cos, sin

from .blocking import DEPTH, SPEED


SEQUENCE = "GunkataCloseQuarters"
WINDUP = 2.10
STEP = .31
CONTACT_DEPTH = .34
CONTACT_BEFORE = .20
CONTACT_AFTER = .24


def close_sequence(name, lead, start_x, contact_x, *, before=CONTACT_BEFORE, after=CONTACT_AFTER):
    """A guard closes from a wing, then moves with the player for the strike."""
    depth = DEPTH["Near"]
    yaw = atan2(-start_x, -depth)

    def position(elapsed):
        dx = contact_x - start_x
        dz = SPEED * elapsed + CONTACT_DEPTH - depth
        x = cos(yaw) * dx - sin(yaw) * dz
        z = sin(yaw) * dx + cos(yaw) * dz
        return f"{x:.7f},0,{z:.7f}"

    def action(kind, at, duration, start, end, **details):
        return {"enemyAction": f"EnemyAction{kind}", "properties": {
            "Duration": f"{duration:.6f}", "SequenceStartTime": f"{at:.6f}",
            "LocalStartingPoint": start, "LocalEndingPoint": end,
            "LocalStartingRotation": "0,0,0,1", "LocalEndingRotation": "0,0,0,1",
            **details,
        }}

    def move(at, duration, start, end):
        return action("Move", at, duration, start, end, destinationPoint=end, destionationRotation="",
                      speed="1", facing="Forward", isOverrideAnimationSpeed="False",
                      animationSpeedOverride="0")

    window_start = lead - before
    window_end = lead + after
    first, last = position(window_start), position(window_end)
    return {"name": name, "playerActionLerp": 0, "enemySequence": [
        move(0, window_start, "0,0,0", first),
        move(window_start, before + after, first, last),
        action("Wait", window_end, 1.8, last, last, waitTime="1.8"),
    ]}


def _close_sequence():
    return close_sequence(SEQUENCE, WINDUP, 0, 0)
