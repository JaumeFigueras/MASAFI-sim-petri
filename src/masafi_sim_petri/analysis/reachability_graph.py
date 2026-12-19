"""The reachability graph of a Petri net."""

from masafi_sim_petri.analysis.marking_graph import MarkingGraph
from masafi_sim_petri.analysis.reachability_tree import ReachabilityTree
from masafi_sim_petri.petri_net.petri_net import PetriNet


class ReachabilityGraph(MarkingGraph[tuple[int, ...]]):
    """The reachability tree of a net, expressed as a graph.

    Each marking the tree reaches appears once, and each firing in the tree
    is an edge. The edge into an old node of the tree points back at the
    marking already in the graph, which closes the cycles the tree only
    marks as old. The folding is :class:`~.MarkingGraph`'s; this class says
    which tree it folds.

    It folds a reachability tree already built, or builds one from a net
    first: ``ReachabilityGraph(net, max_levels=3)`` is
    ``ReachabilityGraph(ReachabilityTree(net, max_levels=3))``. The
    arguments then go to the tree unchanged, and so do its errors. Either
    way the graph starts from the net's initial marking, and the net is
    never fired.

    Every marking is one the net reaches, so none holds ω: the graph is a
    ``MarkingGraph[tuple[int, ...]]``, as the tree is a
    ``MarkingTree[tuple[int, ...]]``. When the graph is complete,
    :meth:`~.MarkingGraph.markings` is the reachable set of the net.

    That is also why :meth:`deadlocks` is asked here and on no other graph:
    a complete reachability graph shows every reachable marking, so it shows
    every deadlock. A graph cut short by ``max_levels`` does not, and the
    query raises :exc:`ValueError` instead.

    Parameters
    ----------
    tree_or_net : ReachabilityTree or PetriNet
        The tree to fold, or the net to build it from. It is given by
        position only, since neither ``tree`` nor ``net`` would name both.
    refuse_unbounded : bool, optional
        With a net, passed to
        :class:`~masafi_sim_petri.analysis.reachability_tree.ReachabilityTree`:
        whether to detect an unbounded net and raise instead of building a
        graph that could never be finished. With a tree, which is built
        already, it keeps its default. Default ``True``.
    max_levels : int, optional
        With a net, passed to the tree: the greatest number of levels to
        build, the root counting as one. With a tree, it keeps its default.
        Default ``None``, meaning no limit.

    Raises
    ------
    TypeError
        If ``tree_or_net`` is neither a
        :class:`~masafi_sim_petri.analysis.reachability_tree.ReachabilityTree`
        nor a :class:`~masafi_sim_petri.petri_net.petri_net.PetriNet`. A
        coverability tree is refused, since its markings may hold ω.
    ValueError
        With a tree, if ``refuse_unbounded`` or ``max_levels`` is given a
        value other than its default: they say how to build a tree, and this
        one is built already. With a net, as the tree raises it: if
        ``max_levels`` is less than one, or if ``refuse_unbounded`` is
        ``False`` and no ``max_levels`` is given.
    UnboundedNetError
        With a net, if ``refuse_unbounded`` is ``True`` and the net is found
        to be unbounded.

    Examples
    --------
    A token going round a cycle, from the net:

    >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
    >>> from masafi_sim_petri.analysis import (
    ...     ReachabilityGraph,
    ...     ReachabilityTree,
    ... )
    >>> net = PetriNet()
    >>> idle = net.add_place(Place('idle', initial_marking=1))
    >>> busy = net.add_place(Place('busy'))
    >>> t1 = net.add_transition(Transition('t1'))
    >>> t2 = net.add_transition(Transition('t2'))
    >>> _ = net.add_arc(Arc(idle, t1))
    >>> _ = net.add_arc(Arc(t1, busy))
    >>> _ = net.add_arc(Arc(busy, t2))
    >>> _ = net.add_arc(Arc(t2, idle))
    >>> graph = ReachabilityGraph(net)
    >>> print(graph)
    (1, 0)
        t1 -> (0, 1)
    (0, 1)
        t2 -> (1, 0)
    >>> graph
    ReachabilityGraph(markings=2, edges=2, is_complete=True)

    From a tree already built, for instance to show both, the same graph:

    >>> tree = ReachabilityTree(net)
    >>> print(tree)
    (1, 0)
    └── t1 -> (0, 1)
        └── t2 -> (1, 0) [old]
    >>> str(ReachabilityGraph(tree)) == str(graph)
    True
    """

    _tree: ReachabilityTree

    def __init__(
        self,
        tree_or_net: ReachabilityTree | PetriNet,
        /,
        refuse_unbounded: bool = True,
        max_levels: int | None = None,
    ) -> None:
        if isinstance(tree_or_net, PetriNet):
            tree = ReachabilityTree(tree_or_net, refuse_unbounded, max_levels)
        elif isinstance(tree_or_net, ReachabilityTree):
            if max_levels is not None or not refuse_unbounded:
                raise ValueError(
                    'max_levels and refuse_unbounded build a tree, and this '
                    'tree is built already'
                )
            tree = tree_or_net
        else:
            raise TypeError(
                'A reachability graph is built from a reachability tree or '
                f'a net, got {type(tree_or_net).__name__}'
            )
        super().__init__(tree)

    def deadlocks(self) -> tuple[tuple[int, ...], ...]:
        """Return the markings that enable no transition.

        The graph asks the reachability tree it was built from, so these are
        the markings of the tree's :meth:`~.ReachabilityTree.deadlocks`, and
        a truncated graph refuses as its tree does.

        Returns
        -------
        tuple of tuple of int
            The dead markings, in the order of :meth:`~.MarkingGraph.markings`.
            Empty when the net has no deadlock.

        Raises
        ------
        ValueError
            If the graph was cut short by ``max_levels``. A deadlock can lie
            beyond a marking left unexpanded, so ``()`` would not mean
            deadlock freedom, and a list of the dead ends found might not be
            the whole list. Those dead ends are still the markings
            :meth:`~.MarkingGraph.markings_labelled` returns for
            ``NodeLabel.DEADLOCK``.

        Examples
        --------
        ``t1`` and then ``t2`` move the token to ``p3``, where nothing is
        enabled:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import ReachabilityGraph
        >>> net = PetriNet()
        >>> p1 = net.add_place(Place('p1', initial_marking=1))
        >>> p2 = net.add_place(Place('p2'))
        >>> p3 = net.add_place(Place('p3'))
        >>> t1 = net.add_transition(Transition('t1'))
        >>> t2 = net.add_transition(Transition('t2'))
        >>> for arc in (Arc(p1, t1), Arc(t1, p2), Arc(p2, t2), Arc(t2, p3)):
        ...     _ = net.add_arc(arc)
        >>> ReachabilityGraph(net).deadlocks()
        ((0, 0, 1),)

        Cut at two levels, the graph stops before that marking and does not
        answer:

        >>> ReachabilityGraph(net, max_levels=2).deadlocks()
        Traceback (most recent call last):
            ...
        ValueError: A truncated tree answers no query; drop max_levels
        """
        return tuple(node.marking for node in self._tree.deadlocks())
