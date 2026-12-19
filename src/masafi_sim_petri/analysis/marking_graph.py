"""Graphs whose nodes are markings.

A marking graph is a marking tree expressed as a graph. The tree repeats a
marking once for every firing sequence that reaches it; the graph shows it
once. Every old node of the tree is united with the node where its marking
first appeared, and the tree edge into the old node becomes a graph edge back
to that marking, which is what closes the cycles.

A graph's nodes are the markings themselves, so the one structure a graph
adds to what a tree holds is the edge, :class:`MarkingGraphEdge`.
:class:`MarkingGraph` folds a finished tree into its markings and edges, in
one pass and without changing the tree.

Both classes are generic over the type of a marking, like the trees: plain
markings, ``tuple[int, ...]``, in a reachability graph, and markings in which
a count may be :data:`~masafi_sim_petri.analysis.omega.OMEGA` in a
coverability graph.
"""

from typing import NamedTuple

from masafi_sim_petri.analysis.marking_tree import MarkingTree, NodeLabel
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


class MarkingGraph[M: tuple[int | Omega, ...]]:
    """A marking tree expressed as a graph: each marking once.

    The tree shows a marking once for every firing sequence that reaches it,
    and marks every occurrence after the first as old. The graph keeps one
    node per marking and turns every firing into an edge. It is built from a
    finished tree in one pass over its nodes, in the order the tree created
    them:

    - every node that is not old gives a marking, so the markings come in
      the order the tree found them, the initial marking first;
    - every node but the root gives the edge from its parent's marking to
      its own. The edge into an old node now points back at a marking
      already in the graph, which is what closes the cycles.

    Nothing is lost and nothing is recomputed. Old is decided against the
    whole tree, so every marking is expanded once, and its outgoing edges
    are the children of that one node. The graph has one edge fewer than
    the tree has nodes, and keeps parallel edges and self-loops.

    This class holds what every marking graph holds and asks nothing about
    the net. A graph built from a tree cut short by ``max_levels`` is not
    complete: the markings left unexpanded have no outgoing edges.

    The type parameter ``M`` is the type of the markings, as for
    :class:`~masafi_sim_petri.analysis.marking_tree.MarkingTree`.

    Parameters
    ----------
    tree : MarkingTree of M
        The tree to express as a graph. It is read and never changed.

    Raises
    ------
    TypeError
        If ``tree`` is not a
        :class:`~masafi_sim_petri.analysis.marking_tree.MarkingTree`.

    Examples
    --------
    A token going round a cycle. The tree holds ``(1, 0)`` twice, and the
    graph once, with the edge ``t2`` back to it:

    >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
    >>> from masafi_sim_petri.analysis import MarkingGraph, ReachabilityTree
    >>> net = PetriNet()
    >>> idle = net.add_place(Place('idle', initial_marking=1))
    >>> busy = net.add_place(Place('busy'))
    >>> t1 = net.add_transition(Transition('t1'))
    >>> t2 = net.add_transition(Transition('t2'))
    >>> _ = net.add_arc(Arc(idle, t1))
    >>> _ = net.add_arc(Arc(t1, busy))
    >>> _ = net.add_arc(Arc(busy, t2))
    >>> _ = net.add_arc(Arc(t2, idle))
    >>> tree = ReachabilityTree(net)
    >>> print(tree)
    (1, 0)
    └── t1 -> (0, 1)
        └── t2 -> (1, 0) [old]
    >>> graph = MarkingGraph(tree)
    >>> graph.initial_marking
    (1, 0)
    >>> graph.markings()
    ((1, 0), (0, 1))
    >>> for source, transition, target in graph.edges():
    ...     print(source, transition.name, target)
    (1, 0) t1 (0, 1)
    (0, 1) t2 (1, 0)
    >>> len(tree), len(graph)
    (3, 2)

    Cut at one level, the tree is the root alone, left unexpanded:

    >>> MarkingGraph(ReachabilityTree(net, max_levels=1)).is_complete
    False
    """

    def __init__(self, tree: MarkingTree[M]) -> None:
        if not isinstance(tree, MarkingTree):
            raise TypeError(
                'A marking graph is built from a marking tree, got '
                f'{type(tree).__name__}'
            )
        nodes = tree.nodes()
        edges: list[MarkingGraphEdge[M]] = []
        for node in nodes:
            parent = node.parent
            transition = node.incoming_transition
            if parent is None or transition is None:
                continue  # the root, the one node no firing reached
            edges.append(
                MarkingGraphEdge(parent.marking, transition, node.marking)
            )
        self._initial_marking: M = tree.root.marking
        self._markings: tuple[M, ...] = tuple(
            node.marking for node in nodes if node.label is not NodeLabel.OLD
        )
        self._edges: tuple[MarkingGraphEdge[M], ...] = tuple(edges)
        self._is_complete: bool = tree.is_complete

    @property
    def initial_marking(self) -> M:
        """M: The marking the net starts from, the root of the tree."""
        return self._initial_marking

    @property
    def is_complete(self) -> bool:
        """bool: Whether the graph shows every marking the tree would.

        ``False`` when the tree was cut short by ``max_levels``. The markings
        left unexpanded then have no outgoing edges, as dead markings have
        none, and markings beyond them are missing.
        """
        return self._is_complete

    def markings(self) -> tuple[M, ...]:
        """Return every marking, once each, in the order the tree found them.

        Returns
        -------
        tuple of M
            The initial marking first. A marking the tree holds at several
            nodes appears once.
        """
        return self._markings

    def edges(self) -> tuple[MarkingGraphEdge[M], ...]:
        """Return every edge, one per firing the tree drew.

        Returns
        -------
        tuple of MarkingGraphEdge of M
            In the order the tree created their targets: breadth first, and
            from one marking in natural name order of the transitions, so
            that the edges leaving a marking come together. Parallel edges
            and self-loops are kept.
        """
        return self._edges

    def __len__(self) -> int:
        """Return the number of markings.

        Returns
        -------
        int
            Each marking counted once, unlike the length of a tree, which
            counts every node.
        """
        return len(self._markings)
