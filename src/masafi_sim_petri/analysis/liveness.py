"""Liveness: how much a transition can still fire.

Peterson (1981, 4.1.4) and Murata (1989, II-C) grade a transition with the
same five levels, from *dead*, it can never fire, to *live*, it can always
fire again, whatever the net has done before. :class:`Liveness` names them.

On a bounded net they are decided from the strongly connected components of
the reachability graph, the largest groups of markings that all reach each
other. The search that finds them is here too, private to the package.
"""

from collections.abc import Iterator, Sequence
from enum import IntEnum

from masafi_sim_petri.analysis.marking_graph import MarkingGraphEdge
from masafi_sim_petri.analysis.omega import Omega


class Liveness(IntEnum):
    """How much a transition can fire, from dead to live.

    The levels are Murata's L0 to L4, and their values are his numbers. They
    speak of a transition t in a net with its initial marking M0:

    ``DEAD`` (L0)
        t can never fire: no firing sequence from M0 holds it.
    ``L1``
        t can fire at least once, in some firing sequence from M0.
    ``L2``
        For every integer n, some firing sequence from M0 fires t at least n
        times. The sequence may be a different one for each n.
    ``L3``
        Some infinite firing sequence from M0 fires t infinitely often.
    ``LIVE`` (L4)
        From every marking reachable from M0, some firing sequence fires t.
        Whatever the net has done, t can fire again.

    L0 and L4 go by the authors' words, *dead* and *live*. An author who
    defines a single level of liveness defines L4, and calls it *live*.

    From ``L1`` upward the levels nest: a live transition is also L3, an L3
    one is also L2, and an L2 one is also L1. ``DEAD`` is outside that chain,
    because it means *not even L1*. A transition is therefore graded by the
    highest level it holds, which Murata calls being *strictly* L1, L2 or L3.

    Notes
    -----
    On a bounded net ``L2`` and ``L3`` are the same. A sequence that fires t
    more times than the net has markings fires it twice from the same one,
    and what happened in between can be repeated for ever. The highest level
    is then never ``L2``. The member is here because it is one of the
    authors' five.

    The levels are integers, so they compare and sort, but each one prints as
    its name, both alone and with a format spec.

    Examples
    --------
    >>> from masafi_sim_petri.analysis import Liveness
    >>> Liveness.L3 > Liveness.L1
    True
    >>> print(Liveness.L3)
    L3
    >>> for level in Liveness:
    ...     print(f'{level:<5}{level.value}')
    DEAD 0
    L1   1
    L2   2
    L3   3
    LIVE 4
    """

    DEAD = 0
    L1 = 1
    L2 = 2
    L3 = 3
    LIVE = 4

    def __str__(self) -> str:
        """Return the level's name, where an :class:`int` gives its digits.

        Returns
        -------
        str
            ``'DEAD'``, ``'L1'``, ``'L2'``, ``'L3'`` or ``'LIVE'``.

        Examples
        --------
        >>> from masafi_sim_petri.analysis import Liveness
        >>> str(Liveness.LIVE)
        'LIVE'
        """
        return self.name

    def __format__(self, format_spec: str) -> str:
        """Format the level's name, so that a table of levels lines up.

        Without this method an :class:`~enum.IntEnum` formats its number,
        even when :meth:`__str__` gives the name.

        Parameters
        ----------
        format_spec : str
            A format spec for a string, such as ``'>4'``. One that only a
            number takes, such as ``'d'``, raises :exc:`ValueError`: format
            the level's ``value`` instead.

        Returns
        -------
        str
            The name, formatted.

        Examples
        --------
        >>> from masafi_sim_petri.analysis import Liveness
        >>> f'{Liveness.L3:>4}'
        '  L3'
        """
        return format(self.name, format_spec)


def _strongly_connected_components[M: tuple[int | Omega, ...]](
    markings: Sequence[M], edges: Sequence[MarkingGraphEdge[M]]
) -> tuple[tuple[M, ...], ...]:
    """Group the markings of a graph that all reach each other.

    This is Tarjan's algorithm (1972): one depth-first search, in which each
    marking gets a number when it is met and a *low* number, the smallest
    one it is known to lead back to. A marking that leads back to nothing
    before itself is the first one met of its component, and the rest of the
    component is what was met after it and has no component yet.

    The search keeps its path in a list instead of calling itself, so a graph
    may be deeper than Python's recursion limit.

    Parameters
    ----------
    markings : sequence of M
        Every marking of the graph, each one once.
    edges : sequence of MarkingGraphEdge
        Every edge between them.

    Returns
    -------
    tuple of tuple of M
        The components. Each marking is in exactly one, alone if no cycle
        goes through it. The markings of a component are in the order of
        ``markings``, and the components in the order of their first marking.

    Notes
    -----
    Tarjan finds the components from the end of the graph backwards, so they
    are put in order at the end.
    """
    successors: dict[M, list[M]] = {marking: [] for marking in markings}
    for edge in edges:
        successors[edge.source].append(edge.target)

    number: dict[M, int] = {}
    low: dict[M, int] = {}
    component_of: dict[M, int] = {}
    waiting: list[M] = []
    path: list[tuple[M, Iterator[M]]] = []

    def enter(marking: M) -> None:
        """Meet a marking: number it, and search on from it."""
        number[marking] = low[marking] = len(number)
        waiting.append(marking)
        path.append((marking, iter(successors[marking])))

    for start in markings:
        if start not in number:
            enter(start)
        while path:
            marking, targets = path[-1]
            for target in targets:
                if target not in number:
                    enter(target)
                    break
                if target not in component_of:
                    low[marking] = min(low[marking], number[target])
            else:
                path.pop()
                if path:
                    parent = path[-1][0]
                    low[parent] = min(low[parent], low[marking])
                if low[marking] == number[marking]:
                    member = None
                    while member != marking:
                        member = waiting.pop()
                        component_of[member] = number[marking]

    components: dict[int, list[M]] = {}
    for marking in markings:
        components.setdefault(component_of[marking], []).append(marking)
    return tuple(tuple(component) for component in components.values())
