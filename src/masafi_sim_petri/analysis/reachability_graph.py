"""The reachability graph of a Petri net."""

from masafi_sim_petri.analysis.marking_graph import MarkingGraph
from masafi_sim_petri.analysis.reachability_tree import ReachabilityTree


class ReachabilityGraph(MarkingGraph[tuple[int, ...]]):
    """The reachability tree of a net, expressed as a graph.

    Each marking the tree reaches appears once, and each firing in the tree
    is an edge. The edge into an old node of the tree points back at the
    marking already in the graph, which closes the cycles the tree only
    marks as old. The folding is :class:`MarkingGraph`'s; this class says
    which tree it folds.

    Every marking is one the net reaches, so none holds ω: the graph is a
    ``MarkingGraph[tuple[int, ...]]``, as the tree is a
    ``MarkingTree[tuple[int, ...]]``. When the graph is complete,
    :meth:`~MarkingGraph.markings` is the reachable set of the net.

    Parameters
    ----------
    tree_or_net : ReachabilityTree
        The tree to fold. It is given by position only.
    refuse_unbounded : bool, optional
        How a tree would be built. A tree given is built already, so this
        keeps its default, ``True``.
    max_levels : int, optional
        How a tree would be built. A tree given is built already, so this
        keeps its default, ``None``.

    Raises
    ------
    TypeError
        If ``tree_or_net`` is not a
        :class:`~masafi_sim_petri.analysis.reachability_tree.ReachabilityTree`.
        A coverability tree is refused, since its markings may hold ω.
    ValueError
        If ``refuse_unbounded`` or ``max_levels`` is given a value other
        than its default together with a tree: they say how to build a
        tree, and this one is built already.

    Examples
    --------
    A token going round a cycle:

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
    >>> graph = ReachabilityGraph(ReachabilityTree(net))
    >>> print(graph)
    (1, 0)
        t1 -> (0, 1)
    (0, 1)
        t2 -> (1, 0)
    >>> graph
    ReachabilityGraph(markings=2, edges=2, is_complete=True)
    """

    def __init__(
        self,
        tree_or_net: ReachabilityTree,
        /,
        refuse_unbounded: bool = True,
        max_levels: int | None = None,
    ) -> None:
        if not isinstance(tree_or_net, ReachabilityTree):
            raise TypeError(
                'A reachability graph is built from a reachability tree, '
                f'got {type(tree_or_net).__name__}'
            )
        if max_levels is not None or not refuse_unbounded:
            raise ValueError(
                'max_levels and refuse_unbounded build a tree, and this tree '
                'is built already'
            )
        super().__init__(tree_or_net)
