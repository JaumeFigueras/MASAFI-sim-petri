"""Tests for :mod:`masafi_sim_petri.analysis.reachability_graph`.

The reachability graph is the reachability tree expressed as a graph. Folding
is :class:`MarkingGraph`'s and is tested with it, so these tests cover what
this class adds: what it is made from, and what it refuses to be made from.
"""

import types

import pytest

import masafi_sim_petri.analysis
from masafi_sim_petri.analysis import (
    CoverabilityTree,
    MarkingGraph,
    MarkingTree,
    NodeLabel,
    ReachabilityTree,
)
from masafi_sim_petri.analysis.reachability_graph import ReachabilityGraph
from masafi_sim_petri.petri_net import PetriNet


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
