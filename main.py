import os
import sys

_TABLE = bytes.maketrans(b".#SE", b"1011")


def solve_batch(data):
    tokens = data.split()
    if not tokens:
        return ""
    table = _TABLE
    to_int = int
    t_count = to_int(tokens[0])
    idx = 1
    answers = []
    append = answers.append
    for _ in range(t_count):
        rows = to_int(tokens[idx])
        cols = to_int(tokens[idx + 1])
        idx += 2
        stride = cols + 2
        open_mask = 0
        start_bit = 0
        goal_bit = 0
        shift = stride + 1
        grid_rows = tokens[idx:idx + rows]
        idx += rows
        for row in grid_rows:
            open_mask |= to_int(row.translate(table), 2) << shift
            if not start_bit:
                s_col = row.find(b"S")
                if s_col >= 0:
                    start_bit = 1 << (shift + (cols - 1 - s_col))
            if not goal_bit:
                e_col = row.find(b"E")
                if e_col >= 0:
                    goal_bit = 1 << (shift + (cols - 1 - e_col))
            shift += stride
        append(str(_distance(open_mask, start_bit, goal_bit, stride)))
    return "\n".join(answers) + "\n"


def _distance(open_mask, start_bit, goal_bit, stride):
    if start_bit == goal_bit:
        return 0
    avail_f = open_mask ^ start_bit
    avail_b = open_mask ^ goal_bit
    front_f = start_bit
    front_b = goal_bit
    count_f = 1
    count_b = 1
    layers_f = [start_bit]
    layers_b = [goal_bit]
    append_f = layers_f.append
    append_b = layers_b.append
    bit_count = int.bit_count
    depth_f = 0
    depth_b = 0
    while front_f and front_b:
        if count_f <= count_b:
            new_front = (
                (front_f << 1)
                | (front_f >> 1)
                | (front_f << stride)
                | (front_f >> stride)
            ) & avail_f
            depth_f += 1
            if new_front & front_b:
                meeting = new_front ^ (new_front & avail_b)
                last = layers_b[-1]
                if meeting & last == meeting:
                    return depth_f + depth_b
                for k, layer in enumerate(layers_b):
                    if meeting & layer:
                        return depth_f + k
            if not new_front:
                return -1
            avail_f ^= new_front
            front_f = new_front
            count_f = bit_count(new_front)
            append_f(new_front)
        else:
            new_front = (
                (front_b << 1)
                | (front_b >> 1)
                | (front_b << stride)
                | (front_b >> stride)
            ) & avail_b
            depth_b += 1
            if new_front & front_f:
                meeting = new_front ^ (new_front & avail_f)
                last = layers_f[-1]
                if meeting & last == meeting:
                    return depth_b + depth_f
                for k, layer in enumerate(layers_f):
                    if meeting & layer:
                        return depth_b + k
            if not new_front:
                return -1
            avail_b ^= new_front
            front_b = new_front
            count_b = bit_count(new_front)
            append_b(new_front)
    return -1


def main():
    names = []
    try:
        names = os.listdir("/input")
    except OSError:
        names = []
    in_name = None
    for name in names:
        if name.endswith(".in"):
            in_name = name
            break
    if in_name is None and names:
        in_name = names[0]
    if in_name is not None:
        with open("/input/" + in_name, "rb") as fh:
            data = fh.read()
        result = solve_batch(data)
        stem = in_name[:-3] if in_name.endswith(".in") else in_name
        try:
            out = open("/output/" + stem + ".out", "w")
        except OSError:
            os.makedirs("/output", exist_ok=True)
            out = open("/output/" + stem + ".out", "w")
        with out:
            out.write(result)
    else:
        data = sys.stdin.buffer.read()
        sys.stdout.write(solve_batch(data))


if __name__ == "__main__":
    main()
