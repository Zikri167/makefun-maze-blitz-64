import os
import sys

_BITS_TBL = bytes.maketrans(b"#\n.SE", b"00111")

_WALK_IN = 3
_WALK_OUT = 8
_BIT = (1, 2, 4, 8, 16, 32, 64, 128)
_COMMIT = 12
_SEG_CACHE = {}


def _segments(width, total):
    """Strided segments of 1, 2, 4, ... bits spaced width apart.

    Segment i holds bits 0, width, ..., (2**i - 1) * width; a column
    run chunk is one segment shifted into place. Cached per grid
    shape, since a batch may repeat shapes.
    """
    key = (width, total)
    segs = _SEG_CACHE.get(key)
    if segs is None:
        segs = [1]
        c = 1
        rows = total // width
        while c < rows:
            segs.append(segs[-1] | (segs[-1] << (c * width)))
            c <<= 1
        _SEG_CACHE[key] = segs
    return segs


def _run_jump(abits, seen_other, pos, step, width, pad, pnbytes):
    """Finish a long horizontal corridor run with bigint arithmetic.

    pos is the padded position of the current cell and step is +1 or -1.
    The run may claim cells ahead while each cell stepped from has no
    claimable vertical neighbour. Returns None when no cell can be
    claimed this way, else (runlen, contact_at): runlen cells claimed
    (abits updated in place) and contact_at the 1-based offset of the
    first claimed cell the other side already holds, or None.
    """
    avail = int.from_bytes(abits, "little") >> pad
    p = pos - pad
    vert = (avail << width) | (avail >> width)
    if step == 1:
        ahead = avail >> (p + 1)
        runlen = ((ahead + 1) ^ ahead).bit_length() - 1
        side = vert >> p
        if side:
            limit = (side & -side).bit_length() - 1
            if limit < runlen:
                runlen = limit
        if runlen <= 0:
            return None
        mask = ((1 << runlen) - 1) << (p + 1)
    else:
        below = avail & ((1 << p) - 1)
        zeros = ((1 << p) - 1) ^ below
        runlen = p - zeros.bit_length()
        side = vert & ((1 << (p + 1)) - 1)
        if side:
            limit = p - (side.bit_length() - 1)
            if limit < runlen:
                runlen = limit
        if runlen <= 0:
            return None
        mask = ((1 << runlen) - 1) << (p - runlen)
    contact = mask & seen_other
    if contact:
        if step == 1:
            at = (contact & -contact).bit_length() - 1 - p
        else:
            at = p - (contact.bit_length() - 1)
        return runlen, at
    avail ^= mask
    abits[:] = (avail << pad).to_bytes(pnbytes, "little")
    return runlen, None


def _run_jump_v(abits, seen_other, pos, step, width, pad, pnbytes, total):
    """Vertical counterpart of _run_jump for steps of +-width.

    Column bits are strided, so the run length is found by binary
    lifting: strided segments of 1, 2, 4, ... cells ahead are tested
    against a combined bad mask (wall or already claimed, or a
    claimable side neighbour at the cell stepped from) and accepted
    greedily from the largest segment down.
    """
    avail = int.from_bytes(abits, "little") >> pad
    p = pos - pad
    side = (avail << 1) | (avail >> 1)
    segs = _segments(width, total)
    runlen = 0
    mask = 0
    if step > 0:
        bad = ~avail | (side << step)
        base = p + step
        for i in range(len(segs) - 1, -1, -1):
            chunk = segs[i] << (base + runlen * step)
            if not chunk & bad:
                mask |= chunk
                runlen += 1 << i
    else:
        bad = ~avail | (side >> -step)
        maxrun = p // width
        for i in range(len(segs) - 1, -1, -1):
            size = 1 << i
            if runlen + size > maxrun:
                continue
            chunk = segs[i] << (p - (runlen + size) * width)
            if not chunk & bad:
                mask |= chunk
                runlen += size
    if runlen <= 0:
        return None
    contact = mask & seen_other
    if contact:
        if step > 0:
            at = ((contact & -contact).bit_length() - 1 - p) // width
        else:
            at = (p - (contact.bit_length() - 1)) // width
        return runlen, at
    avail ^= mask
    abits[:] = (avail << pad).to_bytes(pnbytes, "little")
    return runlen, None


def _walk(front, avail, free, seen_other, dist, dist_other, width, total, nbytes):
    """Advance one BFS side cell by cell while its frontier stays thin.

    Returns (answer, front, seen, dist, front_size). answer is an int when
    the maze is settled (a distance, or -1 when this side runs dry) and
    None when the frontier grew fat enough to hand back to bitset mode.
    Contact with the other side is tested at the moment a cell is claimed;
    because cells are claimed in nondecreasing distance order and the
    claiming cell's predecessor was never claimed by the other side, a
    contact cell sits exactly at the other side's current depth, so
    dist + dist_other is the exact shortest distance. A cell counts as
    claimable exactly while its bit stands in the packed avail bytes, so
    one bit test covers both "not a wall" and "not yet claimed".
    """
    # Shift every bit up by one row so neighbour probes at +-1 and
    # +-width always land inside the packed bytes; the padding bits
    # stay zero, so a probe that falls off the grid simply fails.
    pad = width
    pnbytes = (total + 2 * pad + 7) >> 3
    abits = bytearray((avail << pad).to_bytes(pnbytes, "little"))
    obits = (seen_other << pad).to_bytes(pnbytes, "little")
    bit = _BIT
    frontier = []
    rest = front
    while rest:
        low = rest & -rest
        frontier.append(low.bit_length() - 1 + pad)
        rest ^= low
    while frontier:
        if len(frontier) == 1:
            pos = frontier[0]
            back = -1
            while True:
                cnt = 0
                q1 = q2 = q3 = q4 = -1
                q = pos - width
                if q != back and abits[q >> 3] & bit[q & 7]:
                    q1 = q
                    cnt = 1
                q = pos + width
                if q != back and abits[q >> 3] & bit[q & 7]:
                    if cnt:
                        q2 = q
                        cnt = 2
                    else:
                        q1 = q
                        cnt = 1
                q = pos - 1
                if q != back and abits[q >> 3] & bit[q & 7]:
                    if cnt == 1:
                        q2 = q
                        cnt = 2
                    elif cnt == 2:
                        q3 = q
                        cnt = 3
                    else:
                        q1 = q
                        cnt = 1
                q = pos + 1
                if q != back and abits[q >> 3] & bit[q & 7]:
                    if cnt == 1:
                        q2 = q
                        cnt = 2
                    elif cnt == 2:
                        q3 = q
                        cnt = 3
                    elif cnt == 3:
                        q4 = q
                        cnt = 4
                    else:
                        q1 = q
                        cnt = 1
                if cnt == 1:
                    q = q1
                    step = q - pos
                    dist += 1
                    abits[q >> 3] ^= bit[q & 7]
                    if obits[q >> 3] & bit[q & 7]:
                        return dist + dist_other, front, 0, dist, 0
                    back = pos
                    pos = q
                    # Straight-run fast path: while neither side cell is
                    # claimable and the cell ahead is, the corridor step
                    # is forced, so take it without the full probe. A
                    # horizontal run that proves long is finished in one
                    # bit-parallel jump instead of step by step.
                    perp = width if step == 1 or step == -1 else 1
                    run_steps = 0
                    while True:
                        a = pos - perp
                        if abits[a >> 3] & bit[a & 7]:
                            break
                        a = pos + perp
                        if abits[a >> 3] & bit[a & 7]:
                            break
                        q = pos + step
                        qi = q >> 3
                        qb = bit[q & 7]
                        if not abits[qi] & qb:
                            break
                        dist += 1
                        abits[qi] ^= qb
                        if obits[qi] & qb:
                            return dist + dist_other, front, 0, dist, 0
                        pos = q
                        run_steps += 1
                        if run_steps == 12 and perp == width:
                            jump = _run_jump(abits, seen_other, pos, step,
                                             width, pad, pnbytes)
                            if jump is not None:
                                runlen, contact_at = jump
                                if contact_at is not None:
                                    return (dist + contact_at + dist_other,
                                            front, 0, dist, 0)
                                dist += runlen
                                pos += runlen * step
                            break
                        if run_steps == 12 and perp == 1:
                            jump = _run_jump_v(abits, seen_other, pos, step,
                                               width, pad, pnbytes, total)
                            if jump is not None:
                                runlen, contact_at = jump
                                if contact_at is not None:
                                    return (dist + contact_at + dist_other,
                                            front, 0, dist, 0)
                                dist += runlen
                                pos += runlen * step
                            break
                    back = pos - step
                elif cnt == 0:
                    return -1, front, 0, dist, 0
                else:
                    dist += 1
                    frontier = [q1, q2] if cnt == 2 else [q1, q2, q3, q4][:cnt]
                    for q in frontier:
                        abits[q >> 3] ^= bit[q & 7]
                        if obits[q >> 3] & bit[q & 7]:
                            return dist + dist_other, front, 0, dist, 0
                    break
        else:
            dist += 1
            grown = []
            for pos in frontier:
                q = pos - width
                qi = q >> 3
                qb = bit[q & 7]
                if abits[qi] & qb:
                    abits[qi] ^= qb
                    if obits[qi] & qb:
                        return dist + dist_other, front, 0, dist, 0
                    grown.append(q)
                q = pos + width
                qi = q >> 3
                qb = bit[q & 7]
                if abits[qi] & qb:
                    abits[qi] ^= qb
                    if obits[qi] & qb:
                        return dist + dist_other, front, 0, dist, 0
                    grown.append(q)
                q = pos - 1
                qi = q >> 3
                qb = bit[q & 7]
                if abits[qi] & qb:
                    abits[qi] ^= qb
                    if obits[qi] & qb:
                        return dist + dist_other, front, 0, dist, 0
                    grown.append(q)
                q = pos + 1
                qi = q >> 3
                qb = bit[q & 7]
                if abits[qi] & qb:
                    abits[qi] ^= qb
                    if obits[qi] & qb:
                        return dist + dist_other, front, 0, dist, 0
                    grown.append(q)
            frontier = grown
            if len(frontier) > _WALK_OUT:
                seen = free ^ (int.from_bytes(abits, "little") >> pad)
                fbits = bytearray(pnbytes)
                for q in frontier:
                    fbits[q >> 3] |= bit[q & 7]
                front = int.from_bytes(fbits, "little") >> pad
                return None, front, seen, dist, len(frontier)
    return -1, front, 0, dist, 0


def _solve(block, rows, cols):
    width = cols + 1
    total = rows * width
    free = int(block.translate(_BITS_TBL), 2)
    start = total - 1 - block.find(b"S")
    goal = total - 1 - block.find(b"E")
    nbytes = (total + 7) >> 3

    fa = 1 << start
    fb = 1 << goal
    va = fa
    vb = fb
    aa = free ^ fa
    ab = free ^ fb
    da = 0
    db = 0
    fca = 1
    fcb = 1

    while True:
        if fca <= fcb:
            if fca <= _WALK_IN:
                ans, fa, va, da, fca = _walk(
                    fa, aa, free, vb, da, db, width, total, nbytes)
                if ans is not None:
                    return ans
                aa = free ^ va
                continue
            # Several layers per side choice: the frontier size is only
            # re-measured after the last one, saving bit_count work.
            for _ in range(_COMMIT):
                nf = ((fa << 1) | (fa >> 1) | (fa << width) | (fa >> width)) & aa
                if not nf:
                    return -1
                if nf & vb:
                    return da + 1 + db
                aa ^= nf
                va |= nf
                fa = nf
                da += 1
            fca = fa.bit_count()
        else:
            if fcb <= _WALK_IN:
                ans, fb, vb, db, fcb = _walk(
                    fb, ab, free, va, db, da, width, total, nbytes)
                if ans is not None:
                    return ans
                ab = free ^ vb
                continue
            for _ in range(_COMMIT):
                nf = ((fb << 1) | (fb >> 1) | (fb << width) | (fb >> width)) & ab
                if not nf:
                    return -1
                if nf & va:
                    return db + 1 + da
                ab ^= nf
                vb |= nf
                fb = nf
                db += 1
            fcb = fb.bit_count()


def solve_batch(data):
    nl = data.find(b"\n")
    count = int(data[:nl])
    pos = nl + 1
    out = []
    append = out.append
    for _ in range(count):
        nl = data.find(b"\n", pos)
        sp = data.find(b" ", pos, nl)
        rows = int(data[pos:sp])
        cols = int(data[sp + 1:nl])
        start = nl + 1
        blen = rows * (cols + 1)
        block = data[start:start + blen]
        if len(block) < blen:
            block += b"\n" * (blen - len(block))
        pos = start + blen
        append(str(_solve(block, rows, cols)))
    return "\n".join(out) + "\n"


def main():
    try:
        names = sorted(os.listdir("/input"))
    except OSError:
        names = []
    name = None
    for candidate in names:
        if candidate.endswith(".in"):
            name = candidate
            break
    if name is not None:
        with open("/input/" + name, "rb") as handle:
            data = handle.read()
        result = solve_batch(data)
        os.makedirs("/output", exist_ok=True)
        with open("/output/" + name[:-3] + ".out", "w") as handle:
            handle.write(result)
    else:
        data = sys.stdin.buffer.read()
        sys.stdout.write(solve_batch(data))


if __name__ == "__main__":
    main()
