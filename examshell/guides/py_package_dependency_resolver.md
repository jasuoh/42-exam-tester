concepts: graphs-in-dicts

## What does "at the same moment" mean?
? In the subject's last example, "backend" comes before "web" in the
? alphabet. Why is "web" installed first?
At the start, "api" and "web" need nothing: both can be installed at
that moment, so they go out together, in alphabetical order. "backend"
and "frontend" only become possible once those are in: they belong to
the next moment. The alphabet sorts packages within one moment, never
across moments.

Here with a kitchen instead of packages:

```
{"toast": ["bread"], "bread": [], "jam": [],
 "tea": ["water"], "water": []}

moment 1   ready: bread, jam, water     out: bread, jam, water
moment 2   ready: tea, toast            out: tea, toast
result     bread, jam, water, tea, toast
```

Always taking the alphabetically first package that is ready gives
bread, jam, toast, water, tea: "toast" jumps ahead of "water", which
was ready a moment earlier. Valid, but not the order the subject asks
for.

## Which dependencies count?
? {"a": ["ghost"]}: "ghost" is not a key. Can "a" be installed? And
? what does "a" wait for in {"a": ["b", "b"], "b": []}?
predict: "ghost" in {"a": ["ghost"]} = False
"a" can be installed: a name that is not a key is ignored, so "a"
waits for nothing and the answer is ["a"]. `in` on a dict looks at
the keys only, never at the lists.

A name listed twice is still one dependency: "a" waits for "b" once,
and the answer is ["b", "a"]. If you count what a package waits for,
count each name once, or "a" waits forever for a second "b".
see: graphs-in-dicts

## When is there no order?
? {"x": ["y"], "y": ["x"]} has no valid order. How do you notice that
? without looking for the circle itself?
Packages in a circle never become ready: each waits for another one
in the circle. So the moments run out with packages left over. That
is the sign: fewer packages installed than you were given. The answer
is then [], not the part you managed. A package that needs itself is
a circle of one.

An empty dict has nothing to install: [] as well.

## Without TopologicalSorter
? The standard library has a sorter for exactly this. May you use it?
No: the tester rejects every call named TopologicalSorter, and the
exam allows no import anyway. The order is yours to build.

How you find what is ready at each moment, and how you notice that
nothing is left to do, is yours.

## hints
[default]
1: Wrong order, a cycle, an unknown name, a repeat? Try the web/api example.
2: Sort only within one moment; count deps once, keys only; leftovers mean [].
