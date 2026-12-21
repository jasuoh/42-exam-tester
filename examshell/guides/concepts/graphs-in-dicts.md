# Graphs in a dict

A dict of lists can hold a graph: each key is a node, its list the
nodes it points to. Here a course points to the courses it needs:

```python
needs = {
    "algebra": ["arithmetic"],
    "calculus": ["algebra", "geometry"],
    "arithmetic": [],
    "geometry": ["arithmetic"],
}
```

Every arrow has a direction. "calculus needs algebra" is not "algebra
needs calculus": read the dict the way it is written. Asking it the
other way round, who needs algebra, means looking through every list.

A name can appear in a list without being a key. Such a node has no
entry of its own, and `in` on a dict looks at the keys only:

```
"algebra" in needs          True
"latin" in {"a": ["latin"]} False    only a value, not a key
```

Arrows can lead in a circle: a needs b, b needs a, or a node that
needs itself. In a circle there is no first one: every member waits
for another member. A walk that follows the arrows and remembers
nothing goes round that circle forever, so a walk keeps a set of the
nodes it has already seen.

```
walk from "x" in {"x": ["y"], "y": ["z"], "z": ["x"]}
x -> y -> z -> x       x is seen already: a circle
```
