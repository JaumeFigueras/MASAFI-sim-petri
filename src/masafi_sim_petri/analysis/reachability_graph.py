"""The reachability graph of a Petri net."""

from functools import cached_property

from masafi_sim_petri.analysis.liveness import (
    Liveness,
    _strongly_connected_components,
)
from masafi_sim_petri.analysis.marking_graph import MarkingGraph
from masafi_sim_petri.analysis.reachability_tree import ReachabilityTree
from masafi_sim_petri.petri_net.petri_net import PetriNet
from masafi_sim_petri.petri_net.transition import Transition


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

    That is also why :meth:`deadlocks`, :meth:`is_deadlock_free`,
    :meth:`bottom_components`, :meth:`liveness` and :meth:`is_live` are asked
    here and on no other graph: a complete reachability graph shows every
    reachable marking and every firing between them, so it shows every
    deadlock, every group of markings the net can never leave, and what each
    transition can still do. A graph cut short by ``max_levels`` does not,
    and the queries raise :exc:`ValueError` instead.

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

    def is_deadlock_free(self) -> bool:
        """Return whether the net can always fire something.

        It can when no reachable marking is dead, that is, when
        :meth:`deadlocks` is empty.

        This says less than liveness. A net that never stops may still have
        a transition that never fires, or may be trapped in a cycle in which
        some transitions never fire again.

        Returns
        -------
        bool
            ``True`` if every reachable marking enables some transition. A
            net with no transitions gives ``False``: its initial marking is
            a deadlock.

        Raises
        ------
        ValueError
            If the graph was cut short by ``max_levels``, as
            :meth:`deadlocks` raises it, even when a dead end is already
            found.

        Examples
        --------
        A token that goes from ``p1`` to ``p2`` and back never stops:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import ReachabilityGraph
        >>> net = PetriNet()
        >>> p1 = net.add_place(Place('p1', initial_marking=1))
        >>> p2 = net.add_place(Place('p2'))
        >>> t1 = net.add_transition(Transition('t1'))
        >>> t2 = net.add_transition(Transition('t2'))
        >>> for arc in (Arc(p1, t1), Arc(t1, p2), Arc(p2, t2), Arc(t2, p1)):
        ...     _ = net.add_arc(arc)
        >>> ReachabilityGraph(net).is_deadlock_free()
        True

        With a ``t3`` that takes the token of ``p2`` away, it can stop:

        >>> t3 = net.add_transition(Transition('t3'))
        >>> _ = net.add_arc(Arc(p2, t3))
        >>> graph = ReachabilityGraph(net)
        >>> graph.is_deadlock_free()
        False
        >>> graph.deadlocks()
        ((0, 0),)
        """
        return not self.deadlocks()

    def bottom_components(self) -> tuple[tuple[tuple[int, ...], ...], ...]:
        """Return the groups of markings the net can never leave.

        Inside a group every marking reaches every other, and no firing leads
        out of it. Whatever the net does, it can always reach one of these
        groups, and once in a group it stays there for ever. A deadlock is a
        group of one marking, with nothing to fire.

        In the words of graph theory they are the *bottom* strongly connected
        components of the graph: those with no edge to another component.

        Returns
        -------
        tuple of tuple of tuple of int
            The groups, each a tuple of its markings. The markings of a group
            are in the order of :meth:`~.MarkingGraph.markings`, and the
            groups in the order of their first marking. There is always at
            least one.

        Raises
        ------
        ValueError
            If the graph was cut short by ``max_levels``. A marking left
            unexpanded shows no edge, so it would look like a group the net
            never leaves.

        Notes
        -----
        The components are found the first time they are needed, and kept.

        Examples
        --------
        ``t1`` moves the token to ``p2``, where it goes back and forth to
        ``p3`` for ever. ``t4`` moves it to ``p4``, where the net dies:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import ReachabilityGraph
        >>> net = PetriNet()
        >>> p1 = net.add_place(Place('p1', initial_marking=1))
        >>> p2 = net.add_place(Place('p2'))
        >>> p3 = net.add_place(Place('p3'))
        >>> p4 = net.add_place(Place('p4'))
        >>> for name, source, target in (
        ...     ('t1', p1, p2), ('t2', p2, p3), ('t3', p3, p2), ('t4', p1, p4)
        ... ):
        ...     transition = net.add_transition(Transition(name))
        ...     _ = net.add_arc(Arc(source, transition))
        ...     _ = net.add_arc(Arc(transition, target))
        >>> for component in ReachabilityGraph(net).bottom_components():
        ...     print(component)
        ((0, 1, 0, 0), (0, 0, 1, 0))
        ((0, 0, 0, 1),)
        """
        self._tree._require_complete()
        return self._bottom_components

    def liveness(self, transition: Transition) -> Liveness:
        """Return how much a transition can fire.

        The answer is the highest level the transition holds, among the five
        that :class:`~.Liveness` defines. A finite graph shows it by the
        edges the transition labels:

        * ``DEAD``: it labels none.
        * ``LIVE``: it labels one inside every group of
          :meth:`bottom_components`. The net always ends in one of those
          groups, and there it can always come back to that edge.
        * ``L3``: it is not live, but it labels one between two markings that
          reach each other, or from a marking to itself. The net can go
          through that edge for ever, but it can also leave it behind.
        * ``L1``: it labels some, and the net can go through each of them
          only once.

        ``L2`` is never the answer: in a finite graph, a transition that can
        fire as often as wished can also fire for ever.

        Parameters
        ----------
        transition : Transition
            A transition of the net the graph was built from: the net's own
            object, not its name.

        Returns
        -------
        Liveness
            ``DEAD``, ``L1``, ``L3`` or ``LIVE``.

        Raises
        ------
        TypeError
            If ``transition`` is not a
            :class:`~masafi_sim_petri.petri_net.transition.Transition`. Its
            name is not one.
        ValueError
            If the net had no such transition when the graph, or the tree it
            folds, was built. Or if the graph was cut short by
            ``max_levels``: what a transition can do beyond a marking left
            unexpanded is not known.

        Notes
        -----
        The levels of all the transitions are found together, the first time
        one is asked for, and kept.

        Examples
        --------
        ``t1`` and ``t2`` move a token from ``p1`` to ``p2`` and back, until
        ``t3`` takes it away. ``t4`` needs two tokens, and there is only one:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import ReachabilityGraph
        >>> net = PetriNet()
        >>> p1 = net.add_place(Place('p1', initial_marking=1))
        >>> p2 = net.add_place(Place('p2'))
        >>> t1, t2, t3, t4 = (
        ...     net.add_transition(Transition(f't{i}')) for i in range(1, 5)
        ... )
        >>> for arc in (
        ...     Arc(p1, t1), Arc(t1, p2), Arc(p2, t2), Arc(t2, p1),
        ...     Arc(p2, t3), Arc(p1, t4, weight=2),
        ... ):
        ...     _ = net.add_arc(arc)
        >>> graph = ReachabilityGraph(net)
        >>> for transition in net.transitions:
        ...     print(transition, graph.liveness(transition))
        t1 L3
        t2 L3
        t3 L1
        t4 DEAD
        """
        if not isinstance(transition, Transition):
            raise TypeError(
                'Liveness is asked of a Transition, got '
                f'{type(transition).__name__}'
            )
        if transition not in self._tree._transitions:
            raise ValueError(
                f'{transition.name!r} is not a transition of the net this '
                'graph was built from'
            )
        self._tree._require_complete()
        return self._levels[transition]

    def is_live(self) -> bool:
        """Return whether every transition can always fire again.

        A net is live when :meth:`liveness` is ``LIVE`` for each of its
        transitions: whatever the net has done, no part of it is lost. A live
        net never deadlocks, but a net that never deadlocks may not be live.

        Returns
        -------
        bool
            ``True`` if every transition of the net is live. One that is not,
            even one that never fires, is enough for ``False``.

        Raises
        ------
        ValueError
            If the net has no transitions. "Every transition is live" would
            then be true of a net that can do nothing, so the question is
            refused. Also if the graph was cut short by ``max_levels``.

        Examples
        --------
        A token that goes from ``p1`` to ``p2`` and back:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import ReachabilityGraph
        >>> net = PetriNet()
        >>> p1 = net.add_place(Place('p1', initial_marking=1))
        >>> p2 = net.add_place(Place('p2'))
        >>> t1 = net.add_transition(Transition('t1'))
        >>> t2 = net.add_transition(Transition('t2'))
        >>> for arc in (Arc(p1, t1), Arc(t1, p2), Arc(p2, t2), Arc(t2, p1)):
        ...     _ = net.add_arc(arc)
        >>> ReachabilityGraph(net).is_live()
        True

        With a ``t3`` that needs two tokens in ``p1``, the net still never
        stops, but ``t3`` never fires:

        >>> t3 = net.add_transition(Transition('t3'))
        >>> _ = net.add_arc(Arc(p1, t3, weight=2))
        >>> graph = ReachabilityGraph(net)
        >>> graph.is_deadlock_free()
        True
        >>> graph.is_live()
        False
        """
        if not self._tree._transitions:
            raise ValueError(
                'A net with no transitions has no liveness to decide'
            )
        self._tree._require_complete()
        return all(
            level is Liveness.LIVE for level in self._levels.values()
        )

    @cached_property
    def _components(self) -> tuple[tuple[tuple[int, ...], ...], ...]:
        """The strongly connected components, found once and kept."""
        return _strongly_connected_components(self.markings(), self.edges())

    @cached_property
    def _component_of(self) -> dict[tuple[int, ...], int]:
        """The component of each marking, as its position in the tuple."""
        return {
            marking: position
            for position, component in enumerate(self._components)
            for marking in component
        }

    @cached_property
    def _bottom_components(self) -> tuple[tuple[tuple[int, ...], ...], ...]:
        """The components that no edge leaves, found once and kept."""
        component_of = self._component_of
        left = {
            component_of[edge.source]
            for edge in self.edges()
            if component_of[edge.source] != component_of[edge.target]
        }
        return tuple(
            component
            for position, component in enumerate(self._components)
            if position not in left
        )

    @cached_property
    def _levels(self) -> dict[Transition, Liveness]:
        """The level of every transition, found in one pass and kept.

        An edge that leaves a marking of a bottom component stays in it, so
        for ``LIVE`` it is enough to see where the edges start.
        """
        component_of = self._component_of
        bottom = {
            component_of[component[0]]
            for component in self._bottom_components
        }
        starts: dict[Transition, set[int]] = {
            transition: set() for transition in self._tree._transitions
        }
        repeatable: set[Transition] = set()
        for source, transition, target in self.edges():
            starts[transition].add(component_of[source])
            if component_of[source] == component_of[target]:
                repeatable.add(transition)

        levels = {}
        for transition, components in starts.items():
            if not components:
                level = Liveness.DEAD
            elif bottom <= components:
                level = Liveness.LIVE
            elif transition in repeatable:
                level = Liveness.L3
            else:
                level = Liveness.L1
            levels[transition] = level
        return levels
