# Sets: in both, in either, left over

A set holds each value at most once, and answers "is it in here?" in
one step. Building one from a list drops the copies; the order and
the counts are gone with them.

```
set(["tea", "tea", "milk"])     {'tea', 'milk'}     once each
"milk" in {"tea", "milk"}       True
```

Three operators compare two sets and give a new set:

```
a = {"tea", "milk", "jam"}
b = {"jam", "bread", "tea"}
a & b      {'tea', 'jam'}                    in both
a | b      {'tea', 'milk', 'jam', 'bread'}   in either
a - b      {'milk'}                          in a, not in b
```

The printed order of a set is not a promise: Python may show the same
values in another order, and for strings it can change from one run
to the next. When the order matters, sorted() gives a new list, in
ascending order, and leaves the set alone.

```
sorted({30, 4, 12})       [4, 12, 30]
```

The empty set is written set(); `{}` is an empty dict. Nothing is in
both an empty set and any other, so `&` with an empty set is always
empty, and `|` with it changes nothing:

```
set() & {"tea"}        set()
set() | {"tea"}        {'tea'}
set([])                set()      an empty list gives an empty set
bool(set())            False
```

`&=`, `|=` and `-=` change the set on the left in place, like `+=`
on a number.
