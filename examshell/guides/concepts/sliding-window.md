# Sliding windows

A window is a run of k neighbouring items. It starts at the front
and moves one step at a time until its last item is the last of the
sequence. A sequence of n items has n - k + 1 windows of size k.

```
temps = [12, 15, 11, 14, 18]      n = 5, k = 3: 3 windows
start 0    [12, 15, 11]
start 1        [15, 11, 14]
start 2            [11, 14, 18]   start 3 would run past the end
```

A slice takes one window: temps[start:start + k]. A slice that runs
past the end does not fail, it just comes back shorter. A loop that
goes too far gives short windows, not an error, so count the windows
before you trust them.

```
[12, 15, 11][1:4]       [15, 11]      only two items left
[12, 15, 11][3:6]       []
```

Some window values can be slid instead of computed again. A sum is
one: one item enters on the right, one leaves on the left.

```python
temps = [12, 15, 11, 14, 18]
k = 3
s = sum(temps[:k])                     # 38, the first window
sums = [s]
for i in range(k, len(temps)):
    s += temps[i] - temps[i - k]       # enters, leaves
    sums.append(s)
# sums == [38, 40, 43]
```

A smallest or a largest value cannot be slid that way: when the value
that leaves was the largest, nothing tells you which is the largest
now. Looking at the whole window again costs k steps per window, and
that is fine for short lists. For long ones there are tricks that keep
only the items that could still become the largest.
