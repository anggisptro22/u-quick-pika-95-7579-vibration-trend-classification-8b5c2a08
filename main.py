#!/usr/bin/env python3
"""Vibration Trend Classification and Onset Estimation.

Reads a UTF-8 JSON line from MAKEFUN_INPUT_DIR/<id>.in, writes the answer
JSON line to MAKEFUN_OUTPUT_DIR/<id>.out. Pure Python 3.13 stdlib.
"""
import json
import os
import math
import statistics as st


def median(xs):
    return st.median(xs) if xs else 0.0


def percentile(sorted_xs, q):
    if not sorted_xs:
        return 0.0
    n = len(sorted_xs)
    if n == 1:
        return sorted_xs[0]
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return sorted_xs[lo] * (1 - frac) + sorted_xs[hi] * frac


def rolling_median(xs, w=5):
    out = []
    half = w // 2
    n = len(xs)
    for i in range(n):
        lo = max(0, i - half)
        hi = min(n, i + half + 1)
        out.append(median(xs[lo:hi]))
    return out


def lin_slope(ts, vs):
    n = len(ts)
    if n < 3:
        return 0.0
    t0 = ts[0]
    tt = [t - t0 for t in ts]
    mt = sum(tt) / n
    mv = sum(vs) / n
    num = sum((t - mt) * (v - mv) for t, v in zip(tt, vs))
    den = sum((t - mt) ** 2 for t in tt)
    return num / den if den else 0.0


def find_active_threshold(vs):
    """Cut floor (inactive) readings from active ones via the largest
    multiplicative (log) gap below the median; else a small fraction of p75."""
    s = sorted(vs)
    n = len(s)
    p50 = percentile(s, 0.5)
    p75 = percentile(s, 0.75)
    best = None  # (loggap, lo, hi)
    for i in range(n - 1):
        a, b = s[i], s[i + 1]
        if a <= 0 or a >= p50:
            continue
        if b <= a:
            continue
        g = math.log10(b / a)
        if best is None or g > best[0]:
            best = (g, a, b)
    if best and best[0] >= 0.15:
        thr = math.sqrt(best[1] * best[2])
        return thr
    return 0.05 * p75


def remove_glitches(T, V, base_noise):
    """Drop isolated single-reading spikes far above their time-neighbours."""
    keep = []
    n = len(V)
    for i in range(n):
        v = V[i]
        prev_v = V[i - 1] if i > 0 else None
        next_v = V[i + 1] if i < n - 1 else None
        neigh = [x for x in (prev_v, next_v) if x is not None]
        if neigh and max(neigh) * 3 < v and v > 4 * base_noise + 2 * median(neigh):
            continue
        keep.append(i)
    return [T[i] for i in keep], [V[i] for i in keep]


def solve(t, v):
    pts = sorted(zip(t, v))
    T = [p[0] for p in pts]
    V = [p[1] for p in pts]

    if len(T) < 4:
        return "insufficient_data", None

    thr = find_active_threshold(V)
    act_full = [(tt, vv) for tt, vv in zip(T, V) if vv > thr]

    # Rule A / B (on full active timestamps, glitches kept)
    if len(act_full) < 15:
        return "insufficient_data", None
    span_full = act_full[-1][0] - act_full[0][0]
    if span_full < 14:
        return "insufficient_data", None

    aT = [p[0] for p in act_full]
    aV = [p[1] for p in act_full]
    n = len(aV)

    gT, gV = remove_glitches(aT, aV, 0.0)
    S = rolling_median(gV, 5)
    m = len(gV)

    # robust noise scale from residuals against the rolling median
    res = sorted(abs(v - s) for v, s in zip(gV, S))
    sigma = max(median(res) * 1.4826, 1e-9)

    q1 = max(5, m // 4)
    B0 = percentile(sorted(S[:q1]), 0.25)
    B1 = median(S[-q1:])
    M = max(S)
    tol = max(0.15 * max(abs(B0), abs(B1)), 4 * sigma)

    def onset_persistent(thresh):
        """First smoothed time where S crosses thresh and stays above
        B0 + 0.8*sigma afterwards (a lasting departure)."""
        floor_keep = B0 + 0.8 * sigma
        for i in range(m):
            if S[i] > thresh:
                if all(s >= floor_keep for s in S[i:]):
                    return gT[i]
        return None

    def onset_elev(thresh):
        for i in range(m):
            if S[i] > thresh:
                return gT[i]
        return None

    if M <= B0 + tol:
        return "no_change", None

    elevated = B0 + 2.5 * sigma

    if abs(B1 - B0) <= tol:
        # level returns: either a spike or transient noise
        # count readings clearly elevated
        cnt = sum(1 for x in gV if x > elevated)
        if cnt >= 3 and M > B0 + 4 * sigma:
            # Rule C: clear upward departure only at the very end -> insufficient
            last_t = gT[-1]
            first_elev = None
            for i in range(m):
                if S[i] > elevated:
                    first_elev = gT[i]
                    break
            pre = [tt for tt in gT if tt < first_elev]
            if pre:
                mid = (pre[-1] + first_elev) / 2.0
                tail_n = sum(1 for x in gV if x > elevated)
                if last_t - mid < 7 and 2 <= tail_n <= 5:
                    return "insufficient_data", None
            # confirmation: need >=7 post-onset actives spanning >=14 days
            on = onset_elev(B0 + 0.3 * (M - B0))
            if on is None:
                return "no_change", None
            post = [tt for tt, vv in zip(gT, gV) if tt >= on]
            if len(post) < 7 or (post[-1] - post[0]) < 14:
                return "insufficient_data", None
            pre = [tt for tt, vv in zip(gT, gV) if tt < on]
            if len(pre) < 6 or (pre[-1] - pre[0]) < 10:
                return "insufficient_data", None
            return "spike_recovery", on
        return "no_change", None

    # A lasting upward change of baseline: onset = first sustained departure
    # of the wide-window baseline from the pre-change level.
    S9 = rolling_median(gV, 9)
    q30 = max(5, int(m * 0.3))
    pre_S9 = S9[:q30]
    mu = sum(pre_S9) / len(pre_S9)
    var = sum((x - mu) ** 2 for x in pre_S9) / max(1, len(pre_S9) - 1)
    sig_w = var ** 0.5
    if sig_w <= 0:
        sig_w = sigma
    thresh = B0 + max(3 * sig_w, 0.05 * (M - B0))
    floor_keep = B0 + 1.5 * sig_w
    on = None
    # suffix-min so the persistence check is O(m)
    suff_min = [0.0] * m
    run = float("inf")
    for i in range(m - 1, -1, -1):
        run = min(run, S9[i])
        suff_min[i] = run
    for i in range(m):
        if S9[i] > thresh and suff_min[i] >= floor_keep:
            on = gT[i]
            break
    if on is None:
        on = onset_elev(B0 + 0.3 * (M - B0))
    if on is None:
        return "insufficient_data", None

    # confirmation checks
    pre = [tt for tt in gT if tt < on]
    post = [tt for tt in gT if tt >= on]
    if len(post) < 6 or (post[-1] - post[0]) < 7:
        return "insufficient_data", None
    if len(pre) < 6 or (pre[-1] - pre[0]) < 10:
        return "insufficient_data", None
    if len(post) < 7 or (post[-1] - post[0]) < 14:
        return "insufficient_data", None

    # sustained rise vs step: is it still climbing at the end?
    # slope over the change segment vs slope over the final 20%
    seg_t = [tt for tt in gT if tt >= on]
    seg_v = [vv for tt, vv in zip(gT, gV) if tt >= on]
    s1 = lin_slope(seg_t, seg_v)
    k = max(4, int(len(seg_t) * 0.2))
    s2 = lin_slope(seg_t[-k:], seg_v[-k:])
    # is the tail still climbing in level terms (readings, not clock time)?
    lo_i = int(len(seg_v) * 0.70)
    hi_i = max(lo_i + 1, int(len(seg_v) * 0.85))
    tail_lo = median(sorted(seg_v[lo_i:hi_i]))
    j = max(2, int(len(seg_v) * 0.1))
    tail_hi = median(sorted(seg_v[-j:]))
    still_rising = (tail_hi - tail_lo) > max(2 * sigma, 0.2 * (B1 - B0))
    if s2 > 0 and still_rising:
        return "sustained_rise", on
    return "step_stable", on


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    for fn in os.listdir(in_dir):
        if not fn.endswith(".in"):
            continue
        with open(os.path.join(in_dir, fn), encoding="utf-8") as f:
            data = json.loads(f.readline())
        label, onset = solve(data["timestamps"], data["values"])
        out = {"label": label, "onset_time": onset}
        if isinstance(onset, float):
            out["onset_time"] = round(onset, 4)
        stem = fn[:-3]
        with open(os.path.join(out_dir, stem + ".out"), "w", encoding="utf-8") as f:
            f.write(json.dumps(out) + "\n")


if __name__ == "__main__":
    main()
