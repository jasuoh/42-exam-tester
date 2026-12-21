# Sorting by hand

Bubble sort walks the list comparing neighbours and swaps every pair
that is in the wrong order. After one pass the largest value has
bubbled to the end; after n - 1 passes the list is sorted.

```
[5, 1, 4, 2]
pass 1:  [1, 5, 4, 2]  [1, 4, 5, 2]  [1, 4, 2, 5]
pass 2:  1, 4 ok       [1, 2, 4, 5]
pass 3:  no swap
```

```python
nums = [5, 1, 4, 2]
for end in range(len(nums) - 1, 0, -1):
    for k in range(end):
        if nums[k] > nums[k + 1]:
            nums[k], nums[k + 1] = nums[k + 1], nums[k]
```

Insertion sort grows a sorted part on the left. It takes the next
value and moves it left past every value greater than it.

```
[5 | 1, 4, 2]
[1, 5 | 4, 2]       1 moved past 5
[1, 4, 5 | 2]       4 moved past 5
[1, 2, 4, 5 |]      2 moved past 5 and 4
```

Both are stable while the comparison is a strict `>`, and both take
about `n * n` steps: plenty fast for exam-sized lists.
