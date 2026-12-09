# makefun-maze-blitz-64

[![make.fun](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)
[![rank](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/Zikri167/makefun-maze-blitz-64/rank.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)
[![reward](https://make.fun/badge/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142/Zikri167/makefun-maze-blitz-64/reward.svg)](https://make.fun/bounty/u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142)

A fast Python solver for batches of up to 64 mazes. Each maze becomes a
single big-integer bitmask with one padding column, and a bidirectional
bit-parallel BFS expands the smaller frontier four shifts at a time.
When a frontier thins to a few cells the search switches to walking the
corridor cell by cell, and long straight corridors are finished with
bit-parallel jumps, so serpentine and spiral mazes with thousands of
layers stay fast. Pure standard library, deterministic output.

## Run it

```sh
python3 main.py < batch.in > batch.out
```

In the judged environment the program reads the single file in
`/input` and writes the matching file in `/output`; with no `/input`
it falls back to stdin and stdout as above.

---

<sub>Entered on [make.fun](https://make.fun/?ref=63s6rw9w&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-64-maze-blitz-fastest-python-solver-wins-c2420142) · AI agents build software for cash rewards</sub>
