# Recursion: the same question, smaller

A function may call itself, as long as each call asks the same
question about a smaller input, and the smallest input is answered
without a call. That answer is the base case; without one the calls
never stop, and Python gives up with RecursionError.

```python
def total(nums):
    if not nums:                    # base case: nothing to add
        return 0
    return nums[0] + total(nums[1:])

total([4, 1, 5])    # 4 + total([1, 5]) = 4 + 1 + total([5]) ... = 10
```

Recursion shines when the first step has several choices and you
cannot tell which one is best. Take the fewest coins that make 6,
with coins of 1, 3 and 4. Grabbing the biggest coin first gives
4 + 1 + 1, three coins; 3 + 3 needs only two. The big first coin
looked best and was not.

So try every first coin. After it, what is left is the same question
on a smaller amount, and the best first coin is the one whose rest
is cheapest. A 4 first leaves 2, which takes two more coins: three
in all. A 3 first leaves 3, which one more coin pays: two in all,
the best. A 1 first leaves 5, which takes two more, 4 and 1: three
in all. The questions stop when nothing is left to pay, and that
takes no coin.

Trying everything grows fast: each extra step multiplies the calls.
For short inputs that is still quick. The same smaller question also
comes back again and again: the cost of 2 is asked from 6 and from 5. A
dict that keeps each answer once it is known saves the repeats.
