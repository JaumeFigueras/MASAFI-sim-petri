"""Tests for :mod:`masafi_sim_petri.analysis.coverability_graph`.

The coverability graph is the coverability tree expressed as a graph. Folding
is :class:`MarkingGraph`'s and is tested with it, so these tests cover what
this class adds: what it is made from, a coverability tree or a net it builds
the tree of, and what it refuses to be made from. Two checks come from
outside: Murata's net must give the graph he draws, and on a bounded net, where
no ω appears, the graph must be the reachability graph.

Last come the four queries about the net. The graph asks its tree, so they are
checked against the tree's answers, on every net, and against the tree's
refusals, on a truncated graph and on a wrong argument.
"""

import itertools
import types
from collections.abc import Callable

import pytest

import masafi_sim_petri.analysis
from masafi_sim_petri.analysis import (
    OMEGA,
    CoverabilityTree,
    MarkingGraph,
    MarkingTree,
    NodeLabel,
    Omega,
    ReachabilityGraph,
    ReachabilityTree,
)
from masafi_sim_petri.analysis.coverability_graph import CoverabilityGraph
from masafi_sim_petri.petri_net import PetriNet, Transition

type _Graph = MarkingGraph[tuple[int | Omega, ...]]
type _Query = Callable[[CoverabilityGraph | CoverabilityTree], object]

_QUERIES: dict[str, _Query] = {
    'is-bounded': lambda asked: asked.is_bounded(),
    'bounds': lambda asked: asked.bounds(),
    'is-coverable': lambda asked: asked.is_coverable((1, 0, 0)),
    'dead-transitions': lambda asked: asked.dead_transitions(),
}
"""The four queries about the net, each asked of a graph or of a tree.

``is_coverable`` is asked about ``(1, 0, 0)``, which fits a net of three
places, such as Murata's.
"""


def _assert_same_graph(graph: _Graph, expected: _Graph) -> None:
    """Assert that two graphs hold the same thing, in the same order.

    The initial marking, the markings, the edges, the markings under each
    label, whether the graph is complete, and its drawing.

    Parameters
    ----------
    graph : MarkingGraph
        The graph under test.
    expected : MarkingGraph
        The graph it must equal.
    """
    assert graph.initial_marking == expected.initial_marking
    assert graph.markings() == expected.markings()
    assert graph.edges() == expected.edges()
    assert graph.is_complete is expected.is_complete
    for label in NodeLabel:
        assert graph.markings_labelled(label) == expected.markings_labelled(
            label
        )
    assert str(graph) == str(expected)


def _markings_to_try(tree: CoverabilityTree) -> list[tuple[int, ...]]:
    """Return the markings to ask ``is_coverable`` about, for one net.

    In each place, every count from zero to one above the largest count the
    place shows in the tree, and also ten where it shows ω. Every
    combination of those counts is returned, so some markings are covered
    and some are not.

    Parameters
    ----------
    tree : CoverabilityTree
        A complete tree of the net.

    Returns
    -------
    list of tuple of int
        One count per place, in place order, in each marking.
    """
    counts_per_place = []
    for column in zip(*tree.markings(), strict=True):
        counts = [count for count in column if not isinstance(count, Omega)]
        place = list(range(max(counts, default=0) + 2))
        if len(counts) < len(column):
            place.append(10)
        counts_per_place.append(place)
    return list(itertools.product(*counts_per_place))


class TestFromATree:
    """Given a coverability tree, the graph is that tree folded."""

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_a_bounded_net_gives_its_tree_folded(
        self, bounded_net: PetriNet, max_levels: int | None
    ) -> None:
        """The same as :class:`MarkingGraph` of the same tree, at any limit."""
        tree = CoverabilityTree(bounded_net, max_levels=max_levels)

        _assert_same_graph(CoverabilityGraph(tree), MarkingGraph(tree))

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_a_net_that_needs_omega_gives_its_tree_folded(
        self, accelerating_net: PetriNet, max_levels: int | None
    ) -> None:
        """On every net whose tree needs ω, at any limit."""
        tree = CoverabilityTree(accelerating_net, max_levels=max_levels)

        _assert_same_graph(CoverabilityGraph(tree), MarkingGraph(tree))

    def test_it_is_a_marking_graph(self, choice_net: PetriNet) -> None:
        """Everything a marking graph offers, it offers."""
        graph = CoverabilityGraph(CoverabilityTree(choice_net))

        assert isinstance(graph, MarkingGraph)

    def test_its_repr_names_its_class(self, choice_net: PetriNet) -> None:
        """Not the base class it inherits the representation from."""
        graph = CoverabilityGraph(CoverabilityTree(choice_net))

        assert repr(graph) == (
            'CoverabilityGraph(markings=3, edges=3, is_complete=True)'
        )

    def test_the_tree_is_given_by_position(
        self, choice_net: PetriNet
    ) -> None:
        """The first parameter has no name a caller could use.

        It takes a tree or a net, so neither ``tree=`` nor ``net=`` would be
        right for both.
        """
        tree = CoverabilityTree(choice_net)

        with pytest.raises(TypeError):
            CoverabilityGraph(tree_or_net=tree)  # type: ignore[call-arg]


class TestFromANet:
    """Given a net, the graph builds its coverability tree, then folds it.

    ``CoverabilityGraph(net, ...)`` is ``CoverabilityGraph(CoverabilityTree(
    net, ...))``: the argument goes to the tree unchanged, and so do its
    errors.
    """

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_a_bounded_net_gives_the_graph_of_its_tree(
        self, bounded_net: PetriNet, max_levels: int | None
    ) -> None:
        """The tree built with the same ``max_levels``, at any limit."""
        graph = CoverabilityGraph(bounded_net, max_levels=max_levels)
        through_the_tree = CoverabilityGraph(
            CoverabilityTree(bounded_net, max_levels=max_levels)
        )

        _assert_same_graph(graph, through_the_tree)

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_a_net_that_needs_omega_gives_the_graph_of_its_tree(
        self, accelerating_net: PetriNet, max_levels: int | None
    ) -> None:
        """On every net whose tree needs ω, at any limit."""
        graph = CoverabilityGraph(accelerating_net, max_levels=max_levels)
        through_the_tree = CoverabilityGraph(
            CoverabilityTree(accelerating_net, max_levels=max_levels)
        )

        _assert_same_graph(graph, through_the_tree)

    def test_an_unbounded_net_gives_a_finite_graph(
        self, unbounded_net: PetriNet
    ) -> None:
        """No limit is needed, and nothing is refused.

        ``buffer`` grows at every firing, so the tree turns it into ω, and
        the edge back onto ``(1, ω)`` closes the graph. A reachability graph
        of the same net raises ``UnboundedNetError`` instead.
        """
        graph = CoverabilityGraph(unbounded_net)

        assert graph.markings() == ((1, 0), (1, OMEGA))
        assert [(edge.source, edge.target) for edge in graph.edges()] == [
            ((1, 0), (1, OMEGA)),
            ((1, OMEGA), (1, OMEGA)),
        ]
        assert graph.is_complete is True

    def test_it_starts_from_the_initial_marking(
        self, choice_net: PetriNet
    ) -> None:
        """Not from the marking a net that has fired is in now."""
        choice_net.fire(choice_net.transition('t1'))

        graph = CoverabilityGraph(choice_net)

        assert choice_net.marking == (0, 1, 0)
        assert graph.initial_marking == (1, 0, 0)
        assert graph.markings() == ((1, 0, 0), (0, 1, 0), (0, 0, 1))

    def test_the_net_is_left_as_it_was(self, choice_net: PetriNet) -> None:
        """Building the graph does not fire the net."""
        choice_net.fire(choice_net.transition('t1'))

        CoverabilityGraph(choice_net)

        assert choice_net.marking == (0, 1, 0)


class TestTheTreesErrors:
    """What the tree refuses, the graph built from a net refuses the same."""

    def test_no_level_at_all(self, choice_net: PetriNet) -> None:
        """``max_levels=0``: a ``ValueError``, with the tree's message."""
        with pytest.raises(ValueError) as from_graph:
            CoverabilityGraph(choice_net, max_levels=0)
        with pytest.raises(ValueError) as from_tree:
            CoverabilityTree(choice_net, max_levels=0)

        assert type(from_graph.value) is ValueError
        assert str(from_graph.value) == str(from_tree.value)

    def test_refuse_unbounded_is_not_an_argument(
        self, choice_net: PetriNet
    ) -> None:
        """A ``TypeError``, as from the tree.

        Acceleration makes every coverability tree finite, so there is no
        unbounded net to refuse, and the coverability tree has no such
        parameter to pass it to.
        """
        with pytest.raises(TypeError):
            CoverabilityGraph(
                choice_net, refuse_unbounded=True  # type: ignore[call-arg]
            )
        with pytest.raises(TypeError):
            CoverabilityTree(
                choice_net, refuse_unbounded=True  # type: ignore[call-arg]
            )


class TestArgumentsThatBuildATree:
    """``max_levels`` says how to build a tree.

    Given a tree that is already built, it cannot be honoured, so a value
    that would change the tree is refused rather than ignored.
    """

    def test_a_limit_is_refused_with_a_tree(
        self, choice_net: PetriNet
    ) -> None:
        """A ``ValueError``: the tree has been built already."""
        tree = CoverabilityTree(choice_net)

        with pytest.raises(ValueError):
            CoverabilityGraph(tree, max_levels=3)

    def test_its_default_asks_for_nothing(self, choice_net: PetriNet) -> None:
        """Written out, the default is the same call as leaving it out."""
        tree = CoverabilityTree(choice_net)
        graph = CoverabilityGraph(tree, max_levels=None)

        assert graph.edges() == CoverabilityGraph(tree).edges()


class TestWhatItIsNotMadeFrom:
    """Anything but a coverability tree is refused with a ``TypeError``.

    A net is the exception, and is tested on its own.
    """

    def test_a_reachability_tree(self, choice_net: PetriNet) -> None:
        """Its markings would fit, but it is the wrong kind of tree.

        The graph asks its tree the coverability tree's queries, which a
        reachability tree does not have.
        """
        tree = ReachabilityTree(choice_net)

        with pytest.raises(TypeError):
            CoverabilityGraph(tree)  # type: ignore[arg-type]

    def test_a_tree_of_no_kind(self, choice_net: PetriNet) -> None:
        """A bare :class:`MarkingTree` does not say how it was built."""
        tree = MarkingTree(CoverabilityTree(choice_net).nodes(), True)

        with pytest.raises(TypeError):
            CoverabilityGraph(tree)  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        'argument', [None, 'tree', 3], ids=['none', 'a-string', 'a-number']
    )
    def test_something_else(self, argument: object) -> None:
        """Nothing to fold and nothing to build a tree from."""
        with pytest.raises(TypeError):
            CoverabilityGraph(argument)  # type: ignore[arg-type]


class TestMurata:
    """The net of Murata (1989), Fig. 16."""

    def test_the_graph_is_his_figure_18b(self, murata_net: PetriNet) -> None:
        """His coverability graph, Fig. 18(b), printed.

        Fig. 18(a), the tree, holds ``(1, ω, 0)`` and ``(0, ω, 1)`` twice
        each, the second time as old. In the graph each appears once, and
        the two old nodes have become the self-loops by ``t3`` and ``t2``.
        ``t0`` labels no edge: it never fires.
        """
        graph = CoverabilityGraph(murata_net)

        assert str(graph) == (
            '(1, 0, 0)\n'
            '    t1 -> (0, 0, 1)\n'
            '    t3 -> (1, ω, 0)\n'
            '(0, 0, 1) [deadlock]\n'
            '(1, ω, 0)\n'
            '    t1 -> (0, ω, 1)\n'
            '    t3 -> (1, ω, 0)\n'
            '(0, ω, 1)\n'
            '    t2 -> (0, ω, 1)'
        )


class TestABoundedNet:
    """On a bounded net no ω appears, and the graph is the reachability one.

    The two trees agree node for node on a bounded net, so their graphs
    must agree marking for marking and edge for edge, in the same order.
    """

    def test_it_is_the_reachability_graph(
        self, bounded_net: PetriNet
    ) -> None:
        """On every bounded net."""
        _assert_same_graph(
            CoverabilityGraph(bounded_net), ReachabilityGraph(bounded_net)
        )


class TestNoDeadlocks:
    """A coverability graph has no ``deadlocks()``."""

    def test_a_dead_marking_can_hide_under_omega(
        self, hidden_deadlock_net: PetriNet
    ) -> None:
        """So only the reachability graph offers the query.

        ``t1, t1, t2`` reaches ``(0, 0, 1)``, where nothing is enabled, but
        the graph shows it as ``(0, ω, 1)``, from which ``t3`` fires. No
        marking of the graph is dead, and ``deadlocks()`` would answer
        ``()`` for a net that dies.
        """
        graph = CoverabilityGraph(hidden_deadlock_net)

        assert graph.markings_labelled(NodeLabel.DEADLOCK) == ()
        assert not hasattr(CoverabilityGraph, 'deadlocks')


class TestIsBounded:
    """Whether the net is bounded: the tree's answer."""

    def test_a_bounded_net(self, bounded_net: PetriNet) -> None:
        """``True``, as from the tree: no ω appears."""
        graph = CoverabilityGraph(bounded_net)

        assert graph.is_bounded() is True
        assert graph.is_bounded() is CoverabilityTree(bounded_net).is_bounded()

    def test_a_net_that_needs_omega(self, accelerating_net: PetriNet) -> None:
        """``False``, as from the tree: some place grows without limit."""
        graph = CoverabilityGraph(accelerating_net)
        tree = CoverabilityTree(accelerating_net)

        assert graph.is_bounded() is False
        assert graph.is_bounded() is tree.is_bounded()


class TestBounds:
    """The bound of each place: the tree's answer."""

    def test_on_every_bounded_net(self, bounded_net: PetriNet) -> None:
        """The largest count of each place, as from the tree."""
        graph = CoverabilityGraph(bounded_net)

        assert graph.bounds() == CoverabilityTree(bounded_net).bounds()

    def test_on_every_net_that_needs_omega(
        self, accelerating_net: PetriNet
    ) -> None:
        """ω for a place that grows without limit, as from the tree."""
        graph = CoverabilityGraph(accelerating_net)

        assert graph.bounds() == CoverabilityTree(accelerating_net).bounds()

    def test_murata(self, murata_net: PetriNet) -> None:
        """``p2`` is pumped by ``t3``; ``p1`` and ``p3`` hold one at most."""
        assert CoverabilityGraph(murata_net).bounds() == (1, OMEGA, 1)


class TestIsCoverable:
    """Whether the net can reach at least the given counts: the tree's answer.

    Each net is asked about every combination of counts from zero to one
    above the largest count of each place, and ten for a place that shows ω.
    """

    def test_on_every_bounded_net(self, bounded_net: PetriNet) -> None:
        """The same answer as the tree, marking by marking."""
        graph = CoverabilityGraph(bounded_net)
        tree = CoverabilityTree(bounded_net)

        for marking in _markings_to_try(tree):
            assert graph.is_coverable(marking) is tree.is_coverable(
                marking
            ), marking

    def test_on_every_net_that_needs_omega(
        self, accelerating_net: PetriNet
    ) -> None:
        """The same answer as the tree, marking by marking."""
        graph = CoverabilityGraph(accelerating_net)
        tree = CoverabilityTree(accelerating_net)

        for marking in _markings_to_try(tree):
            assert graph.is_coverable(marking) is tree.is_coverable(
                marking
            ), marking

    def test_murata(self, murata_net: PetriNet) -> None:
        """``(0, ω, 1)`` covers ``(0, 5, 1)``; ``p1`` and ``p3`` never meet."""
        graph = CoverabilityGraph(murata_net)

        assert graph.is_coverable((0, 5, 1)) is True
        assert graph.is_coverable((1, 0, 1)) is False

    def test_a_deadlock_hidden_under_omega_is_coverable(
        self, hidden_deadlock_net: PetriNet
    ) -> None:
        """The graph does not show ``(0, 0, 1)``, but it covers it.

        ``t1, t1, t2`` reaches ``(0, 0, 1)``, which is not a marking of the
        graph; ``(0, ω, 1)`` covers it. Coverability is what ω keeps.
        """
        graph = CoverabilityGraph(hidden_deadlock_net)

        assert (0, 0, 1) not in graph.markings()
        assert graph.is_coverable((0, 0, 1)) is True

    @pytest.mark.parametrize(
        'marking',
        [(1, 0), (-1, 0, 0), (1, OMEGA, 0), (1.0, 0, 0)],
        ids=['wrong-length', 'negative', 'omega', 'not-an-int'],
    )
    def test_the_argument_is_checked_as_the_tree_does(
        self, murata_net: PetriNet, marking: tuple[object, ...]
    ) -> None:
        """The same error as from the tree, of the same type and message."""
        graph = CoverabilityGraph(murata_net)
        tree = CoverabilityTree(murata_net)

        with pytest.raises((TypeError, ValueError)) as from_graph:
            graph.is_coverable(marking)  # type: ignore[arg-type]
        with pytest.raises((TypeError, ValueError)) as from_tree:
            tree.is_coverable(marking)  # type: ignore[arg-type]
        assert type(from_graph.value) is type(from_tree.value)
        assert str(from_graph.value) == str(from_tree.value)

    def test_the_argument_is_checked_before_the_cut(
        self, murata_net: PetriNet
    ) -> None:
        """A wrong argument is reported first, even on a truncated graph.

        The tree checks the marking before it checks that it is complete, so
        a marking of the wrong length is reported as such.
        """
        tree = CoverabilityTree(murata_net, max_levels=2)

        with pytest.raises(ValueError) as from_graph:
            CoverabilityGraph(tree).is_coverable((1, 0))
        with pytest.raises(ValueError) as from_tree:
            tree.is_coverable((1, 0))
        assert str(from_graph.value) == str(from_tree.value)
        assert 'places' in str(from_graph.value)


class TestDeadTransitions:
    """The transitions no reachable marking enables: the tree's answer."""

    def test_on_every_bounded_net(self, bounded_net: PetriNet) -> None:
        """The same transitions as from the tree, in the same order."""
        graph = CoverabilityGraph(bounded_net)
        tree = CoverabilityTree(bounded_net)

        assert graph.dead_transitions() == tree.dead_transitions()

    def test_on_every_net_that_needs_omega(
        self, accelerating_net: PetriNet
    ) -> None:
        """The same transitions as from the tree, in the same order."""
        graph = CoverabilityGraph(accelerating_net)
        tree = CoverabilityTree(accelerating_net)

        assert graph.dead_transitions() == tree.dead_transitions()

    def test_murata(self, murata_net: PetriNet) -> None:
        """Only ``t0``, the net's own object: ``p1`` and ``p3`` never meet."""
        (dead,) = CoverabilityGraph(murata_net).dead_transitions()

        assert dead is murata_net.transition('t0')

    def test_it_answers_for_the_net_it_was_built_from(
        self, choice_net: PetriNet
    ) -> None:
        """A transition added after the graph is not reported dead.

        ``t4`` has no input arc, so it can always fire, but the graph was
        built before it existed and has no edge for it.
        """
        graph = CoverabilityGraph(choice_net)
        choice_net.add_transition(Transition('t4'))

        assert graph.dead_transitions() == ()


class TestATruncatedGraphDoesNotAnswer:
    """None of the four queries is answered by a graph cut short.

    Cut at two levels, Murata's graph already shows ``(1, ω, 0)``, so
    ``is_bounded()`` could answer ``False``. It still refuses, as the tree
    does: a truncated graph answers no query about the net.
    """

    @pytest.mark.parametrize('query', _QUERIES.values(), ids=_QUERIES)
    def test_it_raises_the_trees_error(
        self, murata_net: PetriNet, query: _Query
    ) -> None:
        """A ``ValueError``, with the tree's own message."""
        tree = CoverabilityTree(murata_net, max_levels=2)
        graph = CoverabilityGraph(tree)

        assert (1, OMEGA, 0) in graph.markings()
        with pytest.raises(ValueError) as from_graph:
            query(graph)
        with pytest.raises(ValueError) as from_tree:
            query(tree)
        assert str(from_graph.value) == str(from_tree.value)


class TestTheTreeAnswers:
    """Each query has one implementation, the tree's.

    The graph does not compute the answer again from its markings: it asks
    the tree it keeps. Replacing the tree's method shows it.
    """

    @pytest.mark.parametrize(
        'name', ['is_bounded', 'bounds', 'is_coverable', 'dead_transitions']
    )
    def test_the_graph_returns_what_the_tree_returns(
        self, murata_net: PetriNet, monkeypatch: pytest.MonkeyPatch, name: str
    ) -> None:
        """Whatever the tree's method returns, with the same arguments."""
        def answer(tree: CoverabilityTree, *arguments: object) -> object:
            """Stand in for the tree's method: say who answered, to what."""
            return ('tree', arguments)

        graph = CoverabilityGraph(murata_net)
        monkeypatch.setattr(CoverabilityTree, name, answer)

        arguments = ((0, 5, 1),) if name == 'is_coverable' else ()
        assert getattr(graph, name)(*arguments) == ('tree', arguments)


class TestTheMarkingType:
    """What kind of marking a coverability graph holds."""

    def test_a_count_may_be_omega(self) -> None:
        """The type says so.

        The graph is a :class:`MarkingGraph` of ``tuple[int | Omega, ...]``,
        as the coverability tree is a :class:`MarkingTree` of it.
        """
        assert types.get_original_bases(CoverabilityGraph) == (
            MarkingGraph[tuple[int | Omega, ...]],
        )


def test_it_is_exported() -> None:
    """Consumers import it from :mod:`masafi_sim_petri.analysis`."""
    module = masafi_sim_petri.analysis.coverability_graph

    assert 'CoverabilityGraph' in masafi_sim_petri.analysis.__all__
    assert masafi_sim_petri.analysis.CoverabilityGraph is (
        module.CoverabilityGraph
    )
