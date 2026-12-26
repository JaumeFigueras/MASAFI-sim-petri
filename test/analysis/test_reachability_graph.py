"""Tests for :mod:`masafi_sim_petri.analysis.reachability_graph`.

The reachability graph is the reachability tree expressed as a graph. Folding
is :class:`MarkingGraph`'s and is tested with it, so these tests cover what
this class adds: what it is made from, a reachability tree or a net it builds
the tree of, and what it refuses to be made from. A graph built by firing the
net itself checks the whole construction from the outside. Last come the
queries it adds: :meth:`ReachabilityGraph.deadlocks`,
:meth:`ReachabilityGraph.bottom_components` and
:meth:`ReachabilityGraph.is_deadlock_free`.
"""

import sys
import types
from collections import deque
from collections.abc import Callable

import pytest

import masafi_sim_petri.analysis
from masafi_sim_petri.analysis import (
    CoverabilityTree,
    MarkingGraph,
    MarkingGraphEdge,
    MarkingTree,
    NodeLabel,
    ReachabilityTree,
    UnboundedNetError,
)
from masafi_sim_petri.analysis.reachability_graph import ReachabilityGraph
from masafi_sim_petri.petri_net import Arc, PetriNet, Place, Transition


def _two_dead_ends_net() -> PetriNet:
    """Return a net that can die in two different markings.

    ``t1`` moves the token of ``p1`` to ``p2`` and ``t2`` moves it to
    ``p3``. Nothing takes from ``p2`` or ``p3``, so both are dead ends.

    Returns
    -------
    PetriNet
        A net with three places, two transitions and four arcs.
    """
    net = PetriNet()
    p1 = net.add_place(Place('p1', initial_marking=1))
    p2 = net.add_place(Place('p2'))
    p3 = net.add_place(Place('p3'))
    t1 = net.add_transition(Transition('t1'))
    t2 = net.add_transition(Transition('t2'))
    net.add_arc(Arc(p1, t1))
    net.add_arc(Arc(t1, p2))
    net.add_arc(Arc(p1, t2))
    net.add_arc(Arc(t2, p3))
    return net


def _chain_net() -> PetriNet:
    """Return a net that dies after two firings.

    ``t1`` moves the token from ``p1`` to ``p2``, then ``t2`` from ``p2`` to
    ``p3``, where nothing is enabled. The deadlock ``(0, 0, 1)`` is on the
    third level.

    Returns
    -------
    PetriNet
        A net with three places, two transitions and four arcs.
    """
    net = PetriNet()
    p1 = net.add_place(Place('p1', initial_marking=1))
    p2 = net.add_place(Place('p2'))
    p3 = net.add_place(Place('p3'))
    t1 = net.add_transition(Transition('t1'))
    t2 = net.add_transition(Transition('t2'))
    net.add_arc(Arc(p1, t1))
    net.add_arc(Arc(t1, p2))
    net.add_arc(Arc(p2, t2))
    net.add_arc(Arc(t2, p3))
    return net


def _fire_everything(
    net: PetriNet,
) -> tuple[set[tuple[int, ...]], set[MarkingGraphEdge[tuple[int, ...]]]]:
    """Build the reachability graph by firing the net itself.

    Breadth first from the initial marking: the net is set to each marking
    found, and each enabled transition is fired from it. Nothing of the
    library's analysis is used, only :meth:`PetriNet.fire`, so the result is
    an independent answer. The net's marking is put back at the end.

    Parameters
    ----------
    net : PetriNet
        A bounded net, so that the search ends.

    Returns
    -------
    set of tuple of int
        Every reachable marking.
    set of MarkingGraphEdge
        Every firing between two of them.
    """
    saved = net.marking
    start = net.initial_marking
    markings = {start}
    edges: set[MarkingGraphEdge[tuple[int, ...]]] = set()
    pending = deque([start])
    while pending:
        source = pending.popleft()
        net.marking = source
        for transition in net.enabled_transitions():
            net.marking = source
            net.fire(transition)
            target = net.marking
            edges.add(MarkingGraphEdge(source, transition, target))
            if target not in markings:
                markings.add(target)
                pending.append(target)
    net.marking = saved
    return markings, edges


def _reachable_from_each(
    net: PetriNet,
) -> dict[tuple[int, ...], frozenset[tuple[int, ...]]]:
    """Find what each reachable marking reaches, by firing the net itself.

    A plain search from every marking in turn, over the edges
    :func:`_fire_everything` finds. It is slow and has no cleverness to get
    wrong, which is what an independent answer needs.

    Parameters
    ----------
    net : PetriNet
        A bounded net.

    Returns
    -------
    dict of tuple of int to frozenset of tuple of int
        For each reachable marking, every marking reachable from it, itself
        included.
    """
    markings, edges = _fire_everything(net)
    successors: dict[tuple[int, ...], set[tuple[int, ...]]] = {
        marking: set() for marking in markings
    }
    for edge in edges:
        successors[edge.source].add(edge.target)
    reachable = {}
    for start in markings:
        seen = {start}
        pending = [start]
        while pending:
            for target in successors[pending.pop()] - seen:
                seen.add(target)
                pending.append(target)
        reachable[start] = frozenset(seen)
    return reachable


class TestFromATree:
    """Given a reachability tree, the graph is that tree folded."""

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_it_is_the_marking_graph_of_the_tree(
        self, bounded_net: PetriNet, max_levels: int | None
    ) -> None:
        """The same markings, edges, labels and drawing, at any limit."""
        tree = ReachabilityTree(bounded_net, max_levels=max_levels)
        graph = ReachabilityGraph(tree)
        folded = MarkingGraph(tree)

        assert graph.initial_marking == folded.initial_marking
        assert graph.markings() == folded.markings()
        assert graph.edges() == folded.edges()
        assert graph.is_complete is folded.is_complete
        for label in NodeLabel:
            assert graph.markings_labelled(label) == folded.markings_labelled(
                label
            )
        assert str(graph) == str(folded)

    def test_a_tree_of_an_unbounded_net_cut_short_is_accepted(
        self, unbounded_net: PetriNet
    ) -> None:
        """Built with ``refuse_unbounded=False`` and a level limit.

        ``buffer`` grows by one at each level, and the third level is cut.
        """
        tree = ReachabilityTree(
            unbounded_net, refuse_unbounded=False, max_levels=3
        )
        graph = ReachabilityGraph(tree)

        assert graph.markings() == ((1, 0), (1, 1), (1, 2))
        assert graph.truncated_markings() == ((1, 2),)
        assert graph.is_complete is False

    def test_it_is_a_marking_graph(self, choice_net: PetriNet) -> None:
        """Everything a marking graph offers, it offers."""
        graph = ReachabilityGraph(ReachabilityTree(choice_net))

        assert isinstance(graph, MarkingGraph)

    def test_its_repr_names_its_class(self, choice_net: PetriNet) -> None:
        """Not the base class it inherits the representation from."""
        graph = ReachabilityGraph(ReachabilityTree(choice_net))

        assert repr(graph) == (
            'ReachabilityGraph(markings=3, edges=3, is_complete=True)'
        )

    def test_the_tree_is_given_by_position(
        self, choice_net: PetriNet
    ) -> None:
        """The first parameter has no name a caller could use.

        It takes a tree or a net, so neither ``tree=`` nor ``net=`` would be
        right for both.
        """
        tree = ReachabilityTree(choice_net)

        with pytest.raises(TypeError):
            ReachabilityGraph(tree_or_net=tree)  # type: ignore[call-arg]


class TestFromANet:
    """Given a net, the graph builds its reachability tree, then folds it.

    ``ReachabilityGraph(net, ...)`` is ``ReachabilityGraph(ReachabilityTree(
    net, ...))``: the arguments go to the tree unchanged, and so do its
    errors.
    """

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_it_is_the_graph_of_the_tree_built_with_the_same_arguments(
        self, bounded_net: PetriNet, max_levels: int | None
    ) -> None:
        """The same markings, edges, labels and drawing, at any limit."""
        graph = ReachabilityGraph(bounded_net, max_levels=max_levels)
        through_the_tree = ReachabilityGraph(
            ReachabilityTree(bounded_net, max_levels=max_levels)
        )

        assert graph.initial_marking == through_the_tree.initial_marking
        assert graph.markings() == through_the_tree.markings()
        assert graph.edges() == through_the_tree.edges()
        assert graph.is_complete is through_the_tree.is_complete
        for label in NodeLabel:
            assert graph.markings_labelled(
                label
            ) == through_the_tree.markings_labelled(label)
        assert str(graph) == str(through_the_tree)

    def test_an_unbounded_net_can_be_cut_short(
        self, unbounded_net: PetriNet
    ) -> None:
        """``refuse_unbounded=False`` with a level limit, as for the tree."""
        graph = ReachabilityGraph(
            unbounded_net, refuse_unbounded=False, max_levels=3
        )

        assert graph.markings() == ((1, 0), (1, 1), (1, 2))
        assert graph.truncated_markings() == ((1, 2),)

    def test_it_starts_from_the_initial_marking(
        self, choice_net: PetriNet
    ) -> None:
        """Not from the marking a net that has fired is in now."""
        choice_net.fire(choice_net.transition('t1'))

        graph = ReachabilityGraph(choice_net)

        assert choice_net.marking == (0, 1, 0)
        assert graph.initial_marking == (1, 0, 0)
        assert graph.markings() == ((1, 0, 0), (0, 1, 0), (0, 0, 1))

    def test_the_net_is_left_as_it_was(self, choice_net: PetriNet) -> None:
        """Building the graph does not fire the net."""
        choice_net.fire(choice_net.transition('t1'))

        ReachabilityGraph(choice_net)

        assert choice_net.marking == (0, 1, 0)


class TestTheTreesErrors:
    """What the tree refuses, the graph built from a net refuses the same."""

    def _errors(
        self, net: PetriNet, **arguments: object
    ) -> tuple[BaseException, BaseException]:
        """Return the error from the graph and the error from the tree.

        Parameters
        ----------
        net : PetriNet
            The net to build both from.
        **arguments
            ``refuse_unbounded`` and ``max_levels``, for both.

        Returns
        -------
        tuple of BaseException
            What building the graph raised, then what building the tree
            raised.
        """
        with pytest.raises(Exception) as from_graph:
            ReachabilityGraph(net, **arguments)  # type: ignore[arg-type]
        with pytest.raises(Exception) as from_tree:
            ReachabilityTree(net, **arguments)  # type: ignore[arg-type]
        return from_graph.value, from_tree.value

    def test_an_unbounded_net(self, unbounded_net: PetriNet) -> None:
        """It has no finite reachability graph: ``UnboundedNetError``."""
        from_graph, from_tree = self._errors(unbounded_net)

        assert isinstance(from_graph, UnboundedNetError)
        assert str(from_graph) == str(from_tree)

    def test_no_level_at_all(self, choice_net: PetriNet) -> None:
        """``max_levels=0``: a ``ValueError``."""
        from_graph, from_tree = self._errors(choice_net, max_levels=0)

        assert type(from_graph) is ValueError
        assert str(from_graph) == str(from_tree)

    def test_unbounded_allowed_without_a_limit(
        self, choice_net: PetriNet
    ) -> None:
        """``refuse_unbounded=False`` alone could build for ever."""
        from_graph, from_tree = self._errors(
            choice_net, refuse_unbounded=False
        )

        assert type(from_graph) is ValueError
        assert str(from_graph) == str(from_tree)


class TestItIsTheNetsGraph:
    """An independent check: the graph found by firing the net itself."""

    def test_the_same_markings_and_edges_as_firing_the_net(
        self, bounded_net: PetriNet
    ) -> None:
        """As sets, on every bounded net, and none of them twice."""
        markings, edges = _fire_everything(bounded_net)

        graph = ReachabilityGraph(bounded_net)

        assert set(graph.markings()) == markings
        assert set(graph.edges()) == edges
        assert len(graph.markings()) == len(markings)
        assert len(graph.edges()) == len(edges)


class TestArgumentsThatBuildATree:
    """``max_levels`` and ``refuse_unbounded`` say how to build a tree.

    Given a tree that is already built, they cannot be honoured, so a value
    that would change the tree is refused rather than ignored.
    """

    @pytest.mark.parametrize(
        'arguments',
        [
            {'max_levels': 3},
            {'refuse_unbounded': False},
            {'refuse_unbounded': False, 'max_levels': 3},
        ],
        ids=['max-levels', 'refuse-unbounded', 'both'],
    )
    def test_they_are_refused_with_a_tree(
        self, choice_net: PetriNet, arguments: dict[str, object]
    ) -> None:
        """A ``ValueError``: the tree has been built already."""
        tree = ReachabilityTree(choice_net)

        with pytest.raises(ValueError):
            ReachabilityGraph(tree, **arguments)  # type: ignore[arg-type]

    def test_their_defaults_ask_for_nothing(
        self, choice_net: PetriNet
    ) -> None:
        """Written out, the defaults are the same call as leaving them out."""
        tree = ReachabilityTree(choice_net)
        graph = ReachabilityGraph(tree, refuse_unbounded=True, max_levels=None)

        assert graph.edges() == ReachabilityGraph(tree).edges()


class TestWhatItIsNotMadeFrom:
    """Anything but a reachability tree is refused with a ``TypeError``.

    A net is the exception, and is tested on its own.
    """

    def test_a_coverability_tree(self, choice_net: PetriNet) -> None:
        """Its markings may hold ω, which a reachability graph cannot."""
        tree = CoverabilityTree(choice_net)

        with pytest.raises(TypeError):
            ReachabilityGraph(tree)  # type: ignore[arg-type]

    def test_a_tree_of_no_kind(self, choice_net: PetriNet) -> None:
        """A bare :class:`MarkingTree` does not say how it was built."""
        tree = MarkingTree(ReachabilityTree(choice_net).nodes(), True)

        with pytest.raises(TypeError):
            ReachabilityGraph(tree)  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        'argument', [None, 'tree', 3], ids=['none', 'a-string', 'a-number']
    )
    def test_something_else(self, argument: object) -> None:
        """Nothing to fold and nothing to build a tree from."""
        with pytest.raises(TypeError):
            ReachabilityGraph(argument)  # type: ignore[arg-type]


class TestDeadlocks:
    """The markings that enable no transition.

    Only the reachability graph is asked: it shows every reachable marking,
    so a complete one shows every deadlock. The graph asks its tree, so the
    answer and the refusal are the tree's.
    """

    def test_the_choice_net_dies_in_one_marking(
        self, choice_net: PetriNet
    ) -> None:
        """``t2`` moves the token to ``p3``, where nothing is enabled."""
        assert ReachabilityGraph(choice_net).deadlocks() == ((0, 0, 1),)

    def test_a_cycle_never_dies(self, cycle_net: PetriNet) -> None:
        """No marking of the cycle is dead: the answer is empty."""
        assert ReachabilityGraph(cycle_net).deadlocks() == ()

    def test_a_net_that_cannot_fire_is_dead_from_the_start(
        self, dead_root_net: PetriNet
    ) -> None:
        """The initial marking is the deadlock."""
        assert ReachabilityGraph(dead_root_net).deadlocks() == ((1,),)

    def test_they_come_in_the_order_found(self) -> None:
        """``t1``'s dead end first, then ``t2``'s, as in the markings."""
        graph = ReachabilityGraph(_two_dead_ends_net())

        assert graph.deadlocks() == ((0, 1, 0), (0, 0, 1))

    def test_they_are_the_markings_of_the_trees_deadlocks(
        self, bounded_net: PetriNet
    ) -> None:
        """On every bounded net, markings rather than tree nodes."""
        tree = ReachabilityTree(bounded_net)

        assert ReachabilityGraph(tree).deadlocks() == tuple(
            node.marking for node in tree.deadlocks()
        )

    def test_a_limit_that_cuts_nothing_does_not_stop_the_answer(
        self, choice_net: PetriNet
    ) -> None:
        """Ten levels are more than the choice net needs: it is complete."""
        graph = ReachabilityGraph(choice_net, max_levels=10)

        assert graph.deadlocks() == ((0, 0, 1),)

    def test_a_truncated_graph_does_not_answer(
        self, choice_net: PetriNet
    ) -> None:
        """A ``ValueError`` with the tree's message.

        Cut at two levels, the choice net shows its dead end ``(0, 0, 1)``,
        but ``(0, 1, 0)`` was never expanded, and a deadlock could lie
        beyond it. The answer read off the cut graph might not be the net's.
        """
        tree = ReachabilityTree(choice_net, max_levels=2)

        with pytest.raises(ValueError) as from_graph:
            ReachabilityGraph(tree).deadlocks()
        with pytest.raises(ValueError) as from_tree:
            tree.deadlocks()
        assert str(from_graph.value) == str(from_tree.value)

    def test_a_deadlock_below_the_cut_is_not_reported_as_none(self) -> None:
        """The chain dies one level below a cut at two levels.

        The cut graph has no dead end at all, and ``()`` would read as a
        net that never dies.
        """
        graph = ReachabilityGraph(_chain_net(), max_levels=2)

        assert graph.markings_labelled(NodeLabel.DEADLOCK) == ()
        with pytest.raises(ValueError):
            graph.deadlocks()

    def test_the_dead_ends_found_stay_readable(
        self, choice_net: PetriNet
    ) -> None:
        """A truncated graph does not answer, but what it holds is read.

        The dead end it did find is the marking labelled ``DEADLOCK``.
        """
        graph = ReachabilityGraph(choice_net, max_levels=2)

        assert graph.markings_labelled(NodeLabel.DEADLOCK) == ((0, 0, 1),)

    def test_only_the_reachability_graph_has_them(self) -> None:
        """A marking graph of any tree has no such query.

        In a coverability graph a dead marking can hide under ω, so only
        the class that shows every reachable marking offers it.
        """
        assert not hasattr(MarkingGraph, 'deadlocks')


class TestBottomComponents:
    """The groups of markings the net can never leave.

    Inside a group every marking reaches every other, and no firing leads
    out. Whatever the net does, it ends in one of them. A deadlock is the
    smallest: one marking, and nothing to fire.
    """

    def test_a_cycle_is_one_component(self, cycle_net: PetriNet) -> None:
        """The token goes round for ever, so both markings are in it."""
        assert ReachabilityGraph(cycle_net).bottom_components() == (
            ((1, 0), (0, 1)),
        )

    def test_a_choice_between_two_cycles_gives_both(
        self, two_cycles_net: PetriNet
    ) -> None:
        """The initial marking is left for good, so it is in neither."""
        assert ReachabilityGraph(two_cycles_net).bottom_components() == (
            ((0, 1, 0, 0, 0), (0, 0, 1, 0, 0)),
            ((0, 0, 0, 1, 0), (0, 0, 0, 0, 1)),
        )

    def test_each_deadlock_is_a_component_of_its_own(
        self, murata_fig15_net: PetriNet
    ) -> None:
        """Murata's Fig. 15 dies in three markings, in the order found.

        The order tells: a depth-first search meets the third one, five
        firings deep, before the second, which is four firings deep.
        """
        graph = ReachabilityGraph(murata_fig15_net)

        assert graph.bottom_components() == (
            ((0, 1, 0, 1, 0, 0),),
            ((0, 0, 1, 0, 1, 0),),
            ((0, 0, 0, 1, 0, 0),),
        )

    def test_a_live_net_may_leave_its_initial_marking_out(
        self, murata_fig17g_net: PetriNet
    ) -> None:
        """Murata's Fig. 17(g) enters a cycle of four markings and stays."""
        graph = ReachabilityGraph(murata_fig17g_net)

        assert graph.initial_marking == (1, 0, 1, 0, 0)
        assert graph.bottom_components() == (
            (
                (0, 1, 1, 0, 0),
                (1, 0, 0, 0, 1),
                (0, 1, 0, 0, 1),
                (0, 0, 1, 1, 0),
            ),
        )

    def test_a_component_lists_its_markings_in_the_graphs_order(
        self, make_net: Callable[..., PetriNet]
    ) -> None:
        """The order of ``markings()``, which is breadth first.

        From ``p1`` the token goes to ``p2`` or ``p3``, and from ``p2`` on
        to ``p4``. A depth-first search meets ``p4`` before ``p3``.
        """
        net = make_net(
            {'p1': 1, 'p2': 0, 'p3': 0, 'p4': 0},
            {
                't1': ({'p1': 1}, {'p2': 1}),
                't2': ({'p1': 1}, {'p3': 1}),
                't3': ({'p2': 1}, {'p4': 1}),
                't4': ({'p4': 1}, {'p1': 1}),
                't5': ({'p3': 1}, {'p1': 1}),
            },
        )

        assert ReachabilityGraph(net).bottom_components() == (
            ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)),
        )

    def test_a_net_with_no_transitions(self, dead_root_net: PetriNet) -> None:
        """Its initial marking is all there is, and it is never left."""
        graph = ReachabilityGraph(dead_root_net)

        assert graph.bottom_components() == (((1,),),)

    def test_a_net_with_no_places(
        self, make_net: Callable[..., PetriNet]
    ) -> None:
        """One empty marking, and a transition that fires for ever on it."""
        net = make_net({}, {'t1': ({}, {})})

        assert ReachabilityGraph(net).bottom_components() == (((),),)

    def test_they_are_what_the_definition_says(
        self, bounded_net: PetriNet
    ) -> None:
        """On every bounded net, against firing the net itself.

        What a marking reaches is a bottom component exactly when every
        marking in it reaches the same set: then nothing leads out, and any
        two of them reach each other. None is missing, repeated or extra.
        """
        reachable = _reachable_from_each(bounded_net)
        expected = {
            group
            for group in reachable.values()
            if all(reachable[marking] == group for marking in group)
        }

        components = ReachabilityGraph(bounded_net).bottom_components()

        assert {frozenset(component) for component in components} == expected
        assert len(components) == len(expected)
        for component in components:
            assert len(component) == len(set(component))

    def test_every_marking_reaches_one(self, bounded_net: PetriNet) -> None:
        """Whatever the net has done, it can still end in one of them."""
        components = ReachabilityGraph(bounded_net).bottom_components()

        for reached in _reachable_from_each(bounded_net).values():
            assert any(reached.issuperset(group) for group in components)

    def test_they_come_in_the_graphs_order(
        self, bounded_net: PetriNet
    ) -> None:
        """Each one's markings as in ``markings()``, and so are the groups.

        The groups go by their first marking.
        """
        graph = ReachabilityGraph(bounded_net)
        position = {m: i for i, m in enumerate(graph.markings())}

        found = [
            [position[marking] for marking in component]
            for component in graph.bottom_components()
        ]

        assert found == sorted(sorted(component) for component in found)

    def test_a_graph_deeper_than_the_recursion_limit(
        self, make_net: Callable[..., PetriNet]
    ) -> None:
        """A chain of markings, one more than Python lets a function nest.

        ``t1`` moves the tokens of ``p1`` to ``p2`` one at a time, until the
        net dies. A recursive search would raise :exc:`RecursionError`.
        """
        tokens = sys.getrecursionlimit()
        net = make_net(
            {'p1': tokens, 'p2': 0}, {'t1': ({'p1': 1}, {'p2': 1})}
        )

        graph = ReachabilityGraph(net)

        assert len(graph) == tokens + 1
        assert graph.bottom_components() == (((0, tokens),),)

    def test_from_a_tree_or_from_the_net(self, bounded_net: PetriNet) -> None:
        """The same answer, whichever the graph was built from."""
        from_tree = ReachabilityGraph(ReachabilityTree(bounded_net))
        from_net = ReachabilityGraph(bounded_net)

        assert from_tree.bottom_components() == from_net.bottom_components()

    def test_a_limit_that_cuts_nothing_does_not_stop_the_answer(
        self, choice_net: PetriNet
    ) -> None:
        """Ten levels are more than the choice net needs: it is complete."""
        graph = ReachabilityGraph(choice_net, max_levels=10)

        assert graph.bottom_components() == (((0, 0, 1),),)

    def test_a_truncated_graph_does_not_answer(
        self, choice_net: PetriNet
    ) -> None:
        """A ``ValueError`` with the tree's message.

        A marking left unexpanded has no edge out in the cut graph, so it
        would look like a group the net never leaves.
        """
        tree = ReachabilityTree(choice_net, max_levels=2)

        with pytest.raises(ValueError) as from_graph:
            ReachabilityGraph(tree).bottom_components()
        with pytest.raises(ValueError) as from_tree:
            tree.deadlocks()
        assert str(from_graph.value) == str(from_tree.value)


class TestIsDeadlockFree:
    """Whether the net can always fire something, whatever it has done.

    It says less than liveness: a net that never stops may still have
    transitions that never fire, or never fire again.
    """

    def test_a_cycle_never_stops(self, cycle_net: PetriNet) -> None:
        """One transition or the other is always enabled."""
        assert ReachabilityGraph(cycle_net).is_deadlock_free() is True

    def test_a_live_net_never_stops(
        self, murata_fig17g_net: PetriNet
    ) -> None:
        """In Murata's Fig. 17(g) every transition can always fire again."""
        graph = ReachabilityGraph(murata_fig17g_net)

        assert graph.is_deadlock_free() is True

    def test_a_dead_transition_is_not_a_deadlock(
        self, murata_fig17f_net: PetriNet
    ) -> None:
        """In Murata's Fig. 17(f) ``t1`` never fires, but the rest go on.

        Peterson also calls a transition that cannot fire a deadlock. Here
        the word is about markings, as in Murata.
        """
        graph = ReachabilityGraph(murata_fig17f_net)

        assert graph.is_deadlock_free() is True

    def test_a_net_trapped_in_a_cycle_never_stops(
        self, two_cycles_net: PetriNet
    ) -> None:
        """The other cycle is lost for good, yet this one goes on."""
        assert ReachabilityGraph(two_cycles_net).is_deadlock_free() is True

    def test_a_marking_that_fires_into_itself_is_not_a_deadlock(
        self, make_net: Callable[..., PetriNet]
    ) -> None:
        """A net with no places has one marking, and ``t1`` fires for ever.

        It is a bottom component of one marking, as a deadlock is, but
        something is enabled in it.
        """
        graph = ReachabilityGraph(make_net({}, {'t1': ({}, {})}))

        assert graph.is_deadlock_free() is True

    def test_a_dead_end_after_a_cycle(self, choice_net: PetriNet) -> None:
        """The choice net may go round for a while, but ``t2`` ends it."""
        assert ReachabilityGraph(choice_net).is_deadlock_free() is False

    def test_a_net_that_always_dies(self, murata_fig15_net: PetriNet) -> None:
        """Murata's Fig. 15 stops in one of three markings."""
        graph = ReachabilityGraph(murata_fig15_net)

        assert graph.is_deadlock_free() is False

    def test_two_processes_waiting_for_each_other(
        self, peterson_fig4_6_net: PetriNet
    ) -> None:
        """Peterson's Fig. 4.6: each holds what the other one needs.

        One marking in six is dead, and that is enough.
        """
        graph = ReachabilityGraph(peterson_fig4_6_net)

        assert graph.is_deadlock_free() is False

    def test_a_net_with_no_transitions(self, dead_root_net: PetriNet) -> None:
        """It has stopped before it starts."""
        assert ReachabilityGraph(dead_root_net).is_deadlock_free() is False

    def test_it_means_there_are_no_deadlocks(
        self, bounded_net: PetriNet
    ) -> None:
        """On every bounded net, it agrees with ``deadlocks()``."""
        graph = ReachabilityGraph(bounded_net)

        assert graph.is_deadlock_free() is (graph.deadlocks() == ())

    def test_it_is_what_firing_the_net_shows(
        self, bounded_net: PetriNet
    ) -> None:
        """On every bounded net, some firing leaves every marking."""
        markings, edges = _fire_everything(bounded_net)

        graph = ReachabilityGraph(bounded_net)

        assert graph.is_deadlock_free() is (
            {edge.source for edge in edges} == markings
        )

    def test_a_limit_that_cuts_nothing_does_not_stop_the_answer(
        self, cycle_net: PetriNet
    ) -> None:
        """Ten levels are more than the cycle needs: it is complete."""
        graph = ReachabilityGraph(cycle_net, max_levels=10)

        assert graph.is_deadlock_free() is True

    def test_a_truncated_graph_does_not_answer(
        self, choice_net: PetriNet
    ) -> None:
        """A ``ValueError`` with the tree's message.

        Cut at two levels, the choice net already shows its dead end, so
        ``False`` would be right. It is refused all the same: whether a
        graph answers depends only on whether it is complete.
        """
        tree = ReachabilityTree(choice_net, max_levels=2)

        with pytest.raises(ValueError) as from_graph:
            ReachabilityGraph(tree).is_deadlock_free()
        with pytest.raises(ValueError) as from_tree:
            tree.deadlocks()
        assert str(from_graph.value) == str(from_tree.value)

    def test_a_deadlock_below_the_cut_is_not_missed(self) -> None:
        """The chain dies one level below a cut at two levels.

        The cut graph shows no dead end, and ``True`` would be wrong.
        """
        graph = ReachabilityGraph(_chain_net(), max_levels=2)

        with pytest.raises(ValueError):
            graph.is_deadlock_free()


class TestTheMarkingType:
    """What kind of marking a reachability graph holds."""

    def test_a_reachability_graph_holds_plain_markings(self) -> None:
        """Every marking is one the net reaches, so none holds ω.

        The type says so: the graph is a :class:`MarkingGraph` of
        ``tuple[int, ...]``, as the reachability tree is a
        :class:`MarkingTree` of it.
        """
        assert types.get_original_bases(ReachabilityGraph) == (
            MarkingGraph[tuple[int, ...]],
        )


def test_it_is_exported() -> None:
    """Consumers import it from :mod:`masafi_sim_petri.analysis`."""
    module = masafi_sim_petri.analysis.reachability_graph

    assert 'ReachabilityGraph' in masafi_sim_petri.analysis.__all__
    assert masafi_sim_petri.analysis.ReachabilityGraph is (
        module.ReachabilityGraph
    )
