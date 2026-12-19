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

    Each marking keeps the label of the one node the tree expanded it at.
    A dead marking and a marking the level limit cut off both have no
    outgoing edge, and only the label tells them apart, so a drawing can
    show them differently. No marking is old: every old node has become an
    edge.

    This class holds what every marking graph holds and asks nothing about
    the net. A graph built from a tree cut short by ``max_levels`` is not
    complete, and its cut-off markings are the ones
    :meth:`truncated_markings` returns.

    The graph keeps the tree it was built from, privately. A subclass that
    answers a question about the net asks its tree, so the answer, and the
    refusal of a truncated tree, are the tree's own.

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
    >>> print(graph)
    (1, 0)
        t1 -> (0, 1)
    (0, 1)
        t2 -> (1, 0)
    >>> graph.initial_marking
    (1, 0)
    >>> graph.markings()
    ((1, 0), (0, 1))
    >>> source, transition, target = graph.edges()[-1]
    >>> source, transition.name, target
    ((0, 1), 't2', (1, 0))
    >>> len(tree), len(graph)
    (3, 2)

    A choice: ``t1`` moves the token to ``p2``, from where ``t3`` brings it
    back, and ``t2`` moves it to ``p3``, where nothing is enabled. Cut at two
    levels, neither ``(0, 1, 0)`` nor ``(0, 0, 1)`` has an outgoing edge,
    and the labels say why:

    >>> from masafi_sim_petri.analysis import NodeLabel
    >>> net = PetriNet()
    >>> p1 = net.add_place(Place('p1', initial_marking=1))
    >>> p2 = net.add_place(Place('p2'))
    >>> p3 = net.add_place(Place('p3'))
    >>> t1, t2, t3 = [
    ...     net.add_transition(Transition(f't{i}')) for i in (1, 2, 3)
    ... ]
    >>> for arc in (Arc(p1, t1), Arc(t1, p2), Arc(p1, t2), Arc(t2, p3),
    ...             Arc(p2, t3), Arc(t3, p1)):
    ...     _ = net.add_arc(arc)
    >>> graph = MarkingGraph(ReachabilityTree(net, max_levels=2))
    >>> print(graph)
    (1, 0, 0)
        t1 -> (0, 1, 0)
        t2 -> (0, 0, 1)
    (0, 1, 0) [truncated]
    (0, 0, 1) [deadlock]
    >>> graph.is_complete
    False
    >>> graph.truncated_markings()
    ((0, 1, 0),)
    >>> graph.markings_labelled(NodeLabel.DEADLOCK)
    ((0, 0, 1),)
    """

    def __init__(self, tree: MarkingTree[M]) -> None:
        if not isinstance(tree, MarkingTree):
            raise TypeError(
                'A marking graph is built from a marking tree, got '
                f'{type(tree).__name__}'
            )
        labels: dict[M, NodeLabel] = {}
        edges: list[MarkingGraphEdge[M]] = []
        for node in tree.nodes():
            if node.label is not NodeLabel.OLD:
                labels[node.marking] = node.label
            parent = node.parent
            transition = node.incoming_transition
            if parent is None or transition is None:
                continue  # the root, the one node no firing reached
            edges.append(
                MarkingGraphEdge(parent.marking, transition, node.marking)
            )
        self._tree: MarkingTree[M] = tree
        self._initial_marking: M = tree.root.marking
        self._labels: dict[M, NodeLabel] = labels
        self._markings: tuple[M, ...] = tuple(labels)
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
        left unexpanded, which :meth:`truncated_markings` returns, then have
        no outgoing edges, as dead markings have none, and markings beyond
        them are missing.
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

    def markings_labelled(self, label: NodeLabel) -> tuple[M, ...]:
        """Return the markings whose node carried a given label.

        Each marking has the label of the one node the tree expanded it at:

        - ``INTERNAL``: expanded, so its outgoing edges are all its firings;
        - ``DEADLOCK``: it enables no transition;
        - ``TRUNCATED``: it enables some, but the level limit left it
          unexpanded, so it has no outgoing edge either;
        - ``OLD``: no marking, since every old node has become an edge.

        The answer is read off the graph as it is, so it is given on a
        graph that is not complete too.

        Parameters
        ----------
        label : NodeLabel
            The label to select.

        Returns
        -------
        tuple of M
            The matching markings, in the order of :meth:`markings`.
        """
        return tuple(
            marking for marking, held in self._labels.items() if held is label
        )

    def truncated_markings(self) -> tuple[M, ...]:
        """Return the markings the level limit left unexpanded.

        Returns
        -------
        tuple of M
            The markings labelled ``TRUNCATED``, in the order of
            :meth:`markings`. Empty when :attr:`is_complete` is ``True``.
        """
        return self.markings_labelled(NodeLabel.TRUNCATED)

    def __len__(self) -> int:
        """Return the number of markings.

        Returns
        -------
        int
            Each marking counted once, unlike the length of a tree, which
            counts every node.
        """
        return len(self._markings)

    def __str__(self) -> str:
        """Return the graph drawn as text.

        Each marking is a line of its own, in the order of
        :meth:`markings`, followed by its label unless it was expanded.
        Under it, each of its outgoing edges is a line holding the
        transition's name and the target, indented by four spaces.

        Returns
        -------
        str
            The drawing, without a trailing newline.
        """
        outgoing: dict[M, list[MarkingGraphEdge[M]]] = {
            marking: [] for marking in self._markings
        }
        for edge in self._edges:
            outgoing[edge.source].append(edge)
        lines: list[str] = []
        for marking in self._markings:
            label = self._labels[marking]
            if label is NodeLabel.INTERNAL:
                lines.append(str(marking))
            else:
                lines.append(f'{marking} [{label}]')
            lines.extend(
                f'    {edge.transition.name} -> {edge.target}'
                for edge in outgoing[marking]
            )
        return '\n'.join(lines)

    def __repr__(self) -> str:
        """Return an unambiguous representation of the graph.

        Returns
        -------
        str
            The class of the graph, the number of markings and of edges, and
            whether it is complete.
        """
        return (
            f'{type(self).__name__}(markings={len(self._markings)}, '
            f'edges={len(self._edges)}, is_complete={self._is_complete!r})'
        )
