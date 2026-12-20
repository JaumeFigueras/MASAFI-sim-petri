"""The coverability graph of a Petri net."""

from masafi_sim_petri.analysis.coverability_tree import CoverabilityTree
from masafi_sim_petri.analysis.marking_graph import MarkingGraph
from masafi_sim_petri.analysis.omega import Omega
from masafi_sim_petri.petri_net.petri_net import PetriNet
from masafi_sim_petri.petri_net.transition import Transition


class CoverabilityGraph(MarkingGraph[tuple[int | Omega, ...]]):
    """The coverability tree of a net, expressed as a graph.

    Each marking the tree holds appears once, and each firing in the tree is
    an edge. The edge into an old node of the tree points back at the
    marking already in the graph, which closes the cycles the tree only
    marks as old. The folding is :class:`~.MarkingGraph`'s; this class says
    which tree it folds.

    It folds a coverability tree already built, or builds one from a net
    first: ``CoverabilityGraph(net, max_levels=3)`` is
    ``CoverabilityGraph(CoverabilityTree(net, max_levels=3))``. The argument
    then goes to the tree unchanged, and so do its errors. Either way the
    graph starts from the net's initial marking, and the net is never fired.

    A count may be :data:`~masafi_sim_petri.analysis.omega.OMEGA`, so the
    graph is a ``MarkingGraph[tuple[int | Omega, ...]]``, as the tree is a
    ``MarkingTree[tuple[int | Omega, ...]]``. Acceleration makes every
    coverability tree finite, so every net has a coverability graph, bounded
    or not, and there is nothing for a ``refuse_unbounded`` argument to
    refuse. On a bounded net no ω appears, and the graph is the
    :class:`~.ReachabilityGraph`, marking for marking and edge for edge.

    A complete graph answers four questions about the net:
    :meth:`is_bounded`, :meth:`bounds`, :meth:`is_coverable` and
    :meth:`dead_transitions`. The graph asks the tree it was built from, so
    each answer is the tree's, from the tree's one implementation. A graph
    cut short by ``max_levels`` answers none of them and raises the tree's
    :exc:`ValueError` instead.

    An edge into a marking holding ω may stand for more than one firing, as
    the notes of :class:`~.MarkingGraphEdge` explain. And a marking holding
    ω stands for many markings at once, so a dead marking can hide under
    one that is not dead: that is why this graph has no ``deadlocks()``,
    which only :class:`~.ReachabilityGraph` offers.

    Parameters
    ----------
    tree_or_net : CoverabilityTree or PetriNet
        The tree to fold, or the net to build it from. It is given by
        position only, since neither ``tree`` nor ``net`` would name both.
    max_levels : int, optional
        With a net, passed to
        :class:`~masafi_sim_petri.analysis.coverability_tree.CoverabilityTree`:
        the greatest number of levels to build, the root counting as one.
        With a tree, it keeps its default. Default ``None``, meaning no
        limit.

    Raises
    ------
    TypeError
        If ``tree_or_net`` is neither a
        :class:`~masafi_sim_petri.analysis.coverability_tree.CoverabilityTree`
        nor a :class:`~masafi_sim_petri.petri_net.petri_net.PetriNet`. A
        reachability tree is refused, although its markings would fit:
        folded, it is the reachability graph, which
        :class:`~.ReachabilityGraph` builds.
    ValueError
        With a tree, if ``max_levels`` is given a value other than its
        default: it says how to build a tree, and this one is built already.
        With a net, as the tree raises it: if ``max_levels`` is less than
        one.

    Examples
    --------
    A producer that adds a token to ``buffer`` at every firing, from the
    net. The tree turns ``buffer`` into ω, and the graph closes on it:

    >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
    >>> from masafi_sim_petri.analysis import (
    ...     CoverabilityGraph,
    ...     CoverabilityTree,
    ... )
    >>> net = PetriNet()
    >>> running = net.add_place(Place('running', initial_marking=1))
    >>> buffer = net.add_place(Place('buffer'))
    >>> produce = net.add_transition(Transition('produce'))
    >>> _ = net.add_arc(Arc(running, produce))
    >>> _ = net.add_arc(Arc(produce, running))
    >>> _ = net.add_arc(Arc(produce, buffer))
    >>> graph = CoverabilityGraph(net)
    >>> print(graph)
    (1, 0)
        produce -> (1, ω)
    (1, ω)
        produce -> (1, ω)
    >>> graph
    CoverabilityGraph(markings=2, edges=2, is_complete=True)

    From a tree already built, for instance to show both, the same graph:

    >>> tree = CoverabilityTree(net)
    >>> print(tree)
    (1, 0)
    └── produce -> (1, ω)
        └── produce -> (1, ω) [old]
    >>> str(CoverabilityGraph(tree)) == str(graph)
    True
    """

    _tree: CoverabilityTree

    def __init__(
        self,
        tree_or_net: CoverabilityTree | PetriNet,
        /,
        max_levels: int | None = None,
    ) -> None:
        if isinstance(tree_or_net, PetriNet):
            tree = CoverabilityTree(tree_or_net, max_levels)
        elif isinstance(tree_or_net, CoverabilityTree):
            if max_levels is not None:
                raise ValueError(
                    'max_levels builds a tree, and this tree is built already'
                )
            tree = tree_or_net
        else:
            raise TypeError(
                'A coverability graph is built from a coverability tree or '
                f'a net, got {type(tree_or_net).__name__}'
            )
        super().__init__(tree)

    def is_bounded(self) -> bool:
        """Test whether some bound holds every place of the net.

        The graph asks the coverability tree it was built from, so this is
        the tree's :meth:`~.CoverabilityTree.is_bounded`: the net is
        unbounded exactly when ω appears.

        Returns
        -------
        bool
            ``True`` if no marking holds ω.

        Raises
        ------
        ValueError
            If the graph was cut short by ``max_levels``, even when ω already
            shows: a truncated graph answers no query.

        Examples
        --------
        ``produce`` keeps its token and adds one to ``buffer``:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import CoverabilityGraph
        >>> net = PetriNet()
        >>> running = net.add_place(Place('running', initial_marking=1))
        >>> buffer = net.add_place(Place('buffer'))
        >>> produce = net.add_transition(Transition('produce'))
        >>> _ = net.add_arc(Arc(running, produce))
        >>> _ = net.add_arc(Arc(produce, running))
        >>> _ = net.add_arc(Arc(produce, buffer))
        >>> CoverabilityGraph(net).is_bounded()
        False

        Cut at one level, the graph is the initial marking alone, which
        holds no ω, so it does not answer:

        >>> CoverabilityGraph(net, max_levels=1).is_bounded()
        Traceback (most recent call last):
            ...
        ValueError: A truncated tree answers no query; drop max_levels
        """
        return self._tree.is_bounded()

    def bounds(self) -> tuple[int | Omega, ...]:
        """Return the bound of each place, in place order.

        The graph asks the coverability tree it was built from, so this is
        the tree's :meth:`~.CoverabilityTree.bounds`: ω for a place that
        grows without limit, and the largest count it shows for any other.

        Returns
        -------
        tuple of int or Omega
            One entry per place, in the order of
            :attr:`PetriNet.marking <.PetriNet.marking>`.

        Raises
        ------
        ValueError
            If the graph was cut short by ``max_levels``.

        Examples
        --------
        ``produce`` keeps its token and adds one to ``buffer``:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import CoverabilityGraph
        >>> net = PetriNet()
        >>> running = net.add_place(Place('running', initial_marking=1))
        >>> buffer = net.add_place(Place('buffer'))
        >>> produce = net.add_transition(Transition('produce'))
        >>> _ = net.add_arc(Arc(running, produce))
        >>> _ = net.add_arc(Arc(produce, running))
        >>> _ = net.add_arc(Arc(produce, buffer))
        >>> CoverabilityGraph(net).bounds()
        (1, ω)
        """
        return self._tree.bounds()

    def is_coverable(self, marking: tuple[int, ...]) -> bool:
        """Test whether the net can reach at least the given counts.

        The graph asks the coverability tree it was built from, so this is
        the tree's :meth:`~.CoverabilityTree.is_coverable`: ``True`` exactly
        when some marking of the graph covers ``marking``, ω covering any
        count. A reachable marking hidden under ω, which the graph does not
        show, is still covered, so it is reported coverable.

        Parameters
        ----------
        marking : tuple of int
            One count per place, in the order of
            :attr:`PetriNet.marking <.PetriNet.marking>`.

        Returns
        -------
        bool
            ``True`` if some reachable marking covers ``marking``.

        Raises
        ------
        ValueError
            If ``marking`` does not have one count per place, if a count is
            negative, or if the graph was cut short by ``max_levels``. The
            argument is checked first.
        TypeError
            If a count is not an integer, ω included.

        Examples
        --------
        ``produce`` keeps its token and adds one to ``buffer``, so
        ``buffer`` can hold as many tokens as wanted, and ``running`` never
        holds more than one:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import CoverabilityGraph
        >>> net = PetriNet()
        >>> running = net.add_place(Place('running', initial_marking=1))
        >>> buffer = net.add_place(Place('buffer'))
        >>> produce = net.add_transition(Transition('produce'))
        >>> _ = net.add_arc(Arc(running, produce))
        >>> _ = net.add_arc(Arc(produce, running))
        >>> _ = net.add_arc(Arc(produce, buffer))
        >>> graph = CoverabilityGraph(net)
        >>> graph.is_coverable((1, 1000))
        True
        >>> graph.is_coverable((2, 0))
        False
        """
        return self._tree.is_coverable(marking)

    def dead_transitions(self) -> tuple[Transition, ...]:
        """Return the transitions that no reachable marking enables.

        The graph asks the coverability tree it was built from, so this is
        the tree's :meth:`~.CoverabilityTree.dead_transitions`: the
        transitions that label no edge. Unlike a deadlock, a dead transition
        is never hidden by ω.

        Returns
        -------
        tuple of Transition
            The dead transitions of the net, in natural name order, so that
            ``t2`` comes before ``t10``. Empty when every transition fires
            somewhere. Only the transitions the net had when the tree was
            built are considered.

        Raises
        ------
        ValueError
            If the graph was cut short by ``max_levels``. A transition that
            fires only beyond the cut would be reported dead.

        Examples
        --------
        ``t2`` takes two tokens from ``p2``, which only ever holds one:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import CoverabilityGraph
        >>> net = PetriNet()
        >>> p1 = net.add_place(Place('p1', initial_marking=1))
        >>> p2 = net.add_place(Place('p2'))
        >>> t1 = net.add_transition(Transition('t1'))
        >>> t2 = net.add_transition(Transition('t2'))
        >>> _ = net.add_arc(Arc(p1, t1))
        >>> _ = net.add_arc(Arc(t1, p2))
        >>> _ = net.add_arc(Arc(p2, t2, weight=2))
        >>> _ = net.add_arc(Arc(t2, p1))
        >>> CoverabilityGraph(net).dead_transitions()
        (Transition(name='t2'),)
        """
        return self._tree.dead_transitions()
