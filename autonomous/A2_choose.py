"""A2 - pick ONE job. Rules only. Her feelings are real numbers, never made up:

  curious   how many things she found that don't match, and hasn't asked you about
  bored     she never does the same kind of job twice in a row, if there's another one
  energy    how many jobs she has left today
"""
from datetime import datetime

from jobs import JOBS

A_DAY = 8


def energy(state, now, most=A_DAY):
    return max(0, most - sum(1 for x in state.get("done", []) if x["time"][:10] == f"{now:%Y-%m-%d}"))


def choose(world, most=A_DAY):
    """(job, what it found, why), or (None, None, why)"""
    now, done = world.now(), world.state.get("done", [])
    if not energy(world.state, now, most):
        return None, None, "she did all her jobs for today"
    last = done[-1]["job"] if done else ""
    when = {x["job"]: x["time"] for x in done}
    found = {}
    for job in JOBS:
        if job.EVERY and job.NAME in when and (now - datetime.strptime(when[job.NAME], "%Y-%m-%d %H:%M")).total_seconds() < job.EVERY * 3600:
            continue
        got = job.look(world)
        if got:
            found[job] = got
    if not found:
        return None, None, "there's nothing new to do right now"
    others = [j for j in found if j.NAME != last] or list(found)
    job = min(others, key=lambda j: (when.get(j.NAME, ""), JOBS.index(j)))       # the one she hasn't done for the longest time
    feeling = f"curious: {len(found[job])} things that don't match" if job.NAME == "curious" else \
        f"bored of {last}" if last and last != job.NAME else "in the mood for this one"
    return job, found[job], feeling
