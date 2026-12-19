"""Graphs whose nodes are markings.

A marking graph is a marking tree expressed as a graph. The tree repeats a
marking once for every firing sequence that reaches it; the graph shows it
once. Every old node of the tree is united with the node where its marking
first appeared, and the tree edge into the old node becomes a graph edge back
to that marking, which is what closes the cycles.

A graph's nodes are the markings themselves, so the one structure a graph
adds to what a tree holds is the edge, :class:`MarkingGraphEdge`. Like the
trees, it is generic over the type of a marking: plain markings,
``tuple[int, ...]``, in a reachability graph, and markings in which a count
may be :data:`~masafi_sim_petri.analysis.omega.OMEGA` in a coverability graph.
"""

from typing import NamedTuple

from masafi_sim_petri.analysis.omega import Omega
from masafi_sim_petri.petri_net.transition import Transition


class MarkingGraphEdge[M: tuple[int | Omega, ...]](NamedTuple):
    """One firing: from a marking, by a transition, to a marking.

    An edge is a named tuple, so it can be read by field, by position or
    unpacked into three names, and it equals the plain triple
    ``(source, transition, target)``. It cannot be changed, and equal edges
    hash alike, so the edges of two graphs can be compared as sets.

    Two transitions with the same effect from the same marking give two
    edges, which differ only by their transition. A transition that leaves
    the marking as it was gives an edge whose source is its target, a
    self-loop.

    The type parameter ``M`` is the type of the markings, bounded by
    ``tuple[int | Omega, ...]`` as for
    :class:`~masafi_sim_petri.analysis.marking_tree.MarkingTree`.

    Parameters
    ----------
    source : M
        The marking the transition fires from.
    transition : Transition
        The transition that fires: the net's own object, not a copy and not
        its name.
    target : M
        The marking the firing reaches.

    Notes
    -----
    In a coverability graph, an edge into a marking holding ω may stand for
    more than one firing. ``(1, 0) -> (1, ω)`` by a transition that adds a
    token to the second place means that transition fired as often as
    wanted, as the coverability tree's path to that node does.

    Examples
    --------
    >>> from masafi_sim_petri import Transition
    >>> from masafi_sim_petri.analysis import MarkingGraphEdge
    >>> t1 = Transition('t1')
    >>> edge = MarkingGraphEdge((1, 0), t1, (0, 1))
    >>> edge.target
    (0, 1)
    >>> source, transition, target = edge
    >>> transition is t1
    True
    """

    source: M
    transition: Transition
    target: M
