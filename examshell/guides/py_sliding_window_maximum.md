concepts: sliding-window

## How many windows?
? [1, 2, 3, 4, 5] with k = 2: how many windows are there, and where
? does the last one start?
predict: [1, 2, 3][2:4] = [3]
Four: [1, 2], [2, 3], [3, 4] and [4, 5]. The last one starts at index
3, so that its last item is the last of the list. A list of n values
has n - k + 1 windows, and the result has one maximum per window.

A slice that runs past the end does not complain: it comes back
shorter. Loop one start too far and you get a short window and one
maximum too many, not an error.
see: sliding-window

## The biggest of a window
? You keep the biggest value seen so far and start it at 0. What do
? you get for the windows of [-5, -2, -9] with k = 2?
[0, 0], but the answer is [-2, -2]: 0 is in neither window, and it
beats every negative value. A starting value has to come from the
window itself, its first item for example. max() of a window has no
such problem.

```
[4, 4, 4, 4], k = 2      [4, 4, 4]       ties are fine, one per window
[7], k = 1               [7]             one window, the whole list
```

## When there is no window
? What should k = 4 give on [1, 2, 3]? And what does a slice do with
? a k of -1?
predict: [1, 2, 3][0:0 + -1] = [1, 2]
No window fits when k is larger than the list: the answer is []. The
subject wants [] for an empty list and for a k of 0 or less, too.

Those cases do not always fail loudly. A negative slice end counts
from the back, so a k of -1 gives a first window of the wrong size,
[1, 2], then an empty one, and max() of that raises ValueError.
A k of 0 gives windows of nothing, and max() of nothing raises
ValueError. When k is larger than the list, n - k + 1 is 0 or less
and a loop over it never runs: [] by luck, not by a check.

Checking every invalid input before the loop is clearer than relying
on that. How you test them and walk the windows is yours.

## hints
[empty list]
1: It fails on an empty list. Whatever k is, the answer is [].
2: No values, no window; check code that reads nums[0] or max() of nothing.
[zero]
1: It fails with k = 0. The answer is [], not windows of nothing.
2: A window of size 0 has no maximum; check k before the loop.
[negative number]
1: It fails with a negative k. The answer is [], not an error or a guess.
2: A negative slice end counts from the back; check k <= 0 before slicing.
[single element]
1: It fails on [7] with k = 1. One window: the answer is [7].
2: n - k + 1 is 1 here; check the loop's range and the window's first item.
[default]
1: Too few maxima, too many, wrong ones? Try k = 4 on [1, 2, 3], and [-5, -2].
2: n - k + 1 windows, none when k is larger; a maximum may be negative.
