# Stable sorting

A sort is stable when items that compare equal keep the order they had
in the input. It matters when items tie on the rule you sort by but
are still different, like two people of the same age.

```
input:           ("Ana", 30), ("Bo", 25), ("Cy", 30)
stable:          ("Bo", 25), ("Ana", 30), ("Cy", 30)
not stable:      ("Bo", 25), ("Cy", 30), ("Ana", 30)
```

Both results are sorted by age; only the stable one is predictable.

In a sort you write yourself, stability comes down to one comparison:
does an item move past a neighbour that is greater, or also past one
that is equal?

```
move while the neighbour is  >  the item     stable
move while the neighbour is  >= the item     not stable
```

Bubble sort and insertion sort with a strict `>` are stable. Selection
sort swaps the smallest item to the front, and that swap can throw
another item over its equals:

```
by number:            (2, "a"), (2, "b"), (1, "c")
swap (1, "c") front:  (1, "c"), (2, "b"), (2, "a")
```

Now "b" comes before "a", although both are 2.

A stable sort can also sort by several rules in passes, the least
important rule first and the most important last: each pass keeps the
order of the one before among its ties. With an unstable sort that
trick fails.
