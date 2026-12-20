"""Tests for :mod:`masafi_sim_petri.analysis.marking_graph`.

A marking graph is a tree expressed as a graph: every old node of the tree is
united with the node where its marking first appeared, and what was the edge
into it now points back at that marking. These tests start with the edge,
the one thing a graph holds that a tree does not, and then fold trees: the
graphs of small nets written out by hand, and on every bounded net the rule
itself, node by node. Then come the labels, which tell a marking the net
cannot leave from one the tree stopped at, and last the graph as text.
"""

import typing

import pytest

import masafi_sim_petri.analysis
from masafi_sim_petri.analysis import (
    OMEGA,
    CoverabilityTree,
    NodeLabel,
    Omega,
    ReachabilityTree,
)
from masafi_sim_petri.analysis.marking_graph import (
    MarkingGraph,
    MarkingGraphEdge,
)
from masafi_sim_petri.petri_net import Arc, PetriNet, Place, Transition

type TreeClass = type[ReachabilityTree] | type[CoverabilityTree]


@pytest.fixture
def t1() -> Transition:
    """Return a transition to label an edge.

    Returns
    -------
    Transition
        A transition named ``t1``, in no net: an edge only refers to it.
    """
    return Transition('t1')


@pytest.fixture(
    params=[ReachabilityTree, CoverabilityTree],
    ids=['reachability', 'coverability'],
)
def tree_class(request: pytest.FixtureRequest) -> TreeClass:
    """Return each kind of tree in turn.

    The folding is the same for both, and on a bounded net the two trees
    agree node for node, so a bounded net must give the same graph from
    either.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Carries the tree class.

    Returns
    -------
    type
        :class:`ReachabilityTree` or :class:`CoverabilityTree`.
    """
    return request.param


def _self_loop_net() -> PetriNet:
    """Return a net whose only transition gives back what it takes.

    ``t1`` takes the token of ``p1`` and puts it back, so it fires for ever
    without changing the marking.

    Returns
    -------
    PetriNet
        A net with one place, one transition and two arcs.
    """
    net = PetriNet()
    p1 = net.add_place(Place('p1', initial_marking=1))
    t1 = net.add_transition(Transition('t1'))
    net.add_arc(Arc(p1, t1))
    net.add_arc(Arc(t1, p1))
    return net


def _no_places_net() -> PetriNet:
    """Return a net with one transition and no places.

    With no input place, ``t1`` is always enabled, and with no place at all
    every marking is the empty tuple.

    Returns
    -------
    PetriNet
        A net with one transition and nothing else.
    """
    net = PetriNet()
    net.add_transition(Transition('t1'))
    return net


def _natural_order_net() -> PetriNet:
    """Return a net whose transitions were added out of order.

    ``t11``, ``t2``, ``t10`` and ``t1`` are added in that order. Each moves
    the token of ``p`` to a place of its own, named after it, so every
    firing reaches a different marking.

    Returns
    -------
    PetriNet
        A net with five places, ``p`` first, and four transitions.
    """
    net = PetriNet()
    start = net.add_place(Place('p', initial_marking=1))
    for number in (11, 2, 10, 1):
        place = net.add_place(Place(f'p{number}'))
        transition = net.add_transition(Transition(f't{number}'))
        net.add_arc(Arc(start, transition))
        net.add_arc(Arc(transition, place))
    return net


def _edge(
    net: PetriNet,
    source: tuple[int | Omega, ...],
    name: str,
    target: tuple[int | Omega, ...],
) -> MarkingGraphEdge:
    """Return the edge by which a transition of a net joins two markings.

    Parameters
    ----------
    net : PetriNet
        The net that owns the transition.
    source : tuple of int or Omega
        The marking the transition fires from.
    name : str
        The name of the transition.
    target : tuple of int or Omega
        The marking the firing reaches.

    Returns
    -------
    MarkingGraphEdge
        The edge, holding the net's own transition object.
    """
    return MarkingGraphEdge(source, net.transition(name), target)


class TestTheEdge:
    """An edge is one firing: from a marking, by a transition, to a marking."""

    def test_the_fields_are_read_by_name(self, t1: Transition) -> None:
        """``source``, ``transition`` and ``target``."""
        edge = MarkingGraphEdge((1, 0), t1, (0, 1))

        assert edge.source == (1, 0)
        assert edge.transition is t1
        assert edge.target == (0, 1)

    def test_the_fields_are_read_by_position(self, t1: Transition) -> None:
        """Source, transition, target: the order a firing is read in."""
        edge = MarkingGraphEdge((1, 0), t1, (0, 1))

        assert len(edge) == 3
        assert edge[0] == (1, 0)
        assert edge[1] is t1
        assert edge[2] == (0, 1)

    def test_it_unpacks_into_three_names(self, t1: Transition) -> None:
        """So that ``for source, transition, target in ...`` reads well."""
        source, transition, target = MarkingGraphEdge((1, 0), t1, (0, 1))

        assert source == (1, 0)
        assert transition is t1
        assert target == (0, 1)

    def test_it_equals_the_plain_triple(self, t1: Transition) -> None:
        """A named tuple is still a tuple, so code for triples works."""
        assert MarkingGraphEdge((1, 0), t1, (0, 1)) == ((1, 0), t1, (0, 1))

    def test_equal_edges_hash_alike(self, t1: Transition) -> None:
        """Edges can be put in a set, to compare two graphs as sets."""
        first = MarkingGraphEdge((1, 0), t1, (0, 1))
        second = MarkingGraphEdge((1, 0), t1, (0, 1))

        assert first == second
        assert len({first, second}) == 1

    def test_parallel_edges_differ_by_their_transition(
        self, t1: Transition
    ) -> None:
        """Two transitions between the same two markings are two edges."""
        t2 = Transition('t2')

        assert MarkingGraphEdge((1, 0), t1, (0, 1)) != MarkingGraphEdge(
            (1, 0), t2, (0, 1)
        )

    def test_it_cannot_be_changed(self, t1: Transition) -> None:
        """An edge is part of a finished result."""
        edge = MarkingGraphEdge((1, 0), t1, (0, 1))

        with pytest.raises(AttributeError):
            edge.source = (0, 0)  # type: ignore[misc]

    def test_the_repr_names_the_fields(self, t1: Transition) -> None:
        """Including a marking with ω, as a coverability graph has."""
        edge = MarkingGraphEdge((1, 0), t1, (1, OMEGA))

        assert repr(edge) == (
            "MarkingGraphEdge(source=(1, 0), "
            "transition=Transition(name='t1'), target=(1, ω))"
        )


class TestHandWrittenGraphs:
    """Small nets whose graph is written out in full.

    Each net is built into both kinds of tree, and both must fold into the
    graph written here.
    """

    def test_a_cycle_closes_on_its_initial_marking(
        self, cycle_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """The old node's edge points back at the root's marking."""
        graph = MarkingGraph(tree_class(cycle_net))

        assert graph.markings() == ((1, 0), (0, 1))
        assert graph.edges() == (
            _edge(cycle_net, (1, 0), 't1', (0, 1)),
            _edge(cycle_net, (0, 1), 't2', (1, 0)),
        )

    def test_a_choice_gives_two_edges_from_one_marking(
        self, choice_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """The edges come in the order the tree created their targets."""
        graph = MarkingGraph(tree_class(choice_net))

        assert graph.markings() == ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        assert graph.edges() == (
            _edge(choice_net, (1, 0, 0), 't1', (0, 1, 0)),
            _edge(choice_net, (1, 0, 0), 't2', (0, 0, 1)),
            _edge(choice_net, (0, 1, 0), 't3', (1, 0, 0)),
        )

    def test_a_marking_reached_on_two_branches_appears_once(
        self, old_across_branches_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """``(0, 1, 0)`` comes by ``t1``, and by ``t2`` then ``t3``.

        One marking, with an edge into it from each branch.
        """
        net = old_across_branches_net
        graph = MarkingGraph(tree_class(net))

        assert graph.markings() == ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        assert graph.edges() == (
            _edge(net, (1, 0, 0), 't1', (0, 1, 0)),
            _edge(net, (1, 0, 0), 't2', (0, 0, 1)),
            _edge(net, (0, 0, 1), 't3', (0, 1, 0)),
        )

    def test_two_transitions_with_one_effect_give_parallel_edges(
        self, old_beats_deadlock_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """``t1`` and ``t2`` both empty ``p1``: two edges, not one."""
        net = old_beats_deadlock_net
        graph = MarkingGraph(tree_class(net))

        assert graph.markings() == ((1,), (0,))
        assert graph.edges() == (
            _edge(net, (1,), 't1', (0,)),
            _edge(net, (1,), 't2', (0,)),
        )

    def test_a_transition_that_changes_nothing_is_a_self_loop(
        self, tree_class: TreeClass
    ) -> None:
        """The edge's source is its target."""
        net = _self_loop_net()
        graph = MarkingGraph(tree_class(net))

        assert graph.markings() == ((1,),)
        assert graph.edges() == (_edge(net, (1,), 't1', (1,)),)

    def test_a_net_that_cannot_fire_has_one_marking_and_no_edge(
        self, dead_root_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """The initial marking alone."""
        graph = MarkingGraph(tree_class(dead_root_net))

        assert graph.markings() == ((1,),)
        assert graph.edges() == ()

    def test_a_net_without_places_has_the_empty_marking(
        self, tree_class: TreeClass
    ) -> None:
        """Its one transition is always enabled and loops on ``()``."""
        net = _no_places_net()
        graph = MarkingGraph(tree_class(net))

        assert graph.markings() == ((),)
        assert graph.edges() == (_edge(net, (), 't1', ()),)

    def test_an_edge_holds_the_nets_own_transition(
        self, cycle_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """Not a copy and not a name, so the caller finds it in the net."""
        graph = MarkingGraph(tree_class(cycle_net))
        first, second = graph.edges()

        assert first.transition is cycle_net.transition('t1')
        assert second.transition is cycle_net.transition('t2')

    def test_the_edges_leaving_a_marking_come_in_natural_name_order(
        self, tree_class: TreeClass
    ) -> None:
        """``t2`` before ``t10``, as in the tree, not as added to the net.

        The markings they reach come in the same order. Plain alphabetical
        order would put ``t10`` right after ``t1``.
        """
        net = _natural_order_net()
        graph = MarkingGraph(tree_class(net))

        assert [edge.transition.name for edge in graph.edges()] == [
            't1',
            't2',
            't10',
            't11',
        ]
        assert graph.markings() == (
            (1, 0, 0, 0, 0),
            (0, 0, 0, 0, 1),
            (0, 0, 1, 0, 0),
            (0, 0, 0, 1, 0),
            (0, 1, 0, 0, 0),
        )


class TestOmega:
    """A coverability tree folds into a graph whose markings may hold ω."""

    def test_a_pumped_place_loops_on_omega(
        self, unbounded_net: PetriNet
    ) -> None:
        """``produce`` fills ``buffer`` for ever.

        The tree ends on an old ``(1, ω)``, so the graph loops there.
        """
        graph = MarkingGraph(CoverabilityTree(unbounded_net))

        assert graph.markings() == ((1, 0), (1, OMEGA))
        assert graph.edges() == (
            _edge(unbounded_net, (1, 0), 'produce', (1, OMEGA)),
            _edge(unbounded_net, (1, OMEGA), 'produce', (1, OMEGA)),
        )


class TestItIsTheFoldedTree:
    """On every bounded net and at every level limit, the tree folded.

    The rule, node by node in the order the tree created them: a node that
    is not old gives a marking, and every node but the root gives an edge
    from its parent's marking to its own.
    """

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_the_markings_are_the_nodes_that_are_not_old(
        self,
        bounded_net: PetriNet,
        tree_class: TreeClass,
        max_levels: int | None,
    ) -> None:
        """In the order the tree created them."""
        tree = tree_class(bounded_net, max_levels=max_levels)
        graph = MarkingGraph(tree)

        assert graph.markings() == tuple(
            node.marking
            for node in tree.nodes()
            if node.label is not NodeLabel.OLD
        )

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_every_node_but_the_root_gives_an_edge(
        self,
        bounded_net: PetriNet,
        tree_class: TreeClass,
        max_levels: int | None,
    ) -> None:
        """So a graph has one edge fewer than its tree has nodes."""
        tree = tree_class(bounded_net, max_levels=max_levels)
        graph = MarkingGraph(tree)

        assert graph.edges() == tuple(
            MarkingGraphEdge(
                node.parent.marking, node.incoming_transition, node.marking
            )
            for node in tree.nodes()[1:]
        )
        assert len(graph.edges()) == len(tree) - 1

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_it_is_complete_when_its_tree_is(
        self,
        bounded_net: PetriNet,
        tree_class: TreeClass,
        max_levels: int | None,
    ) -> None:
        """A tree cut short by the level limit gives a graph cut short."""
        tree = tree_class(bounded_net, max_levels=max_levels)

        assert MarkingGraph(tree).is_complete is tree.is_complete

    def test_the_initial_marking_is_the_roots(
        self, bounded_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """And it is the first marking."""
        tree = tree_class(bounded_net)
        graph = MarkingGraph(tree)

        assert graph.initial_marking == tree.root.marking
        assert graph.markings()[0] == graph.initial_marking


class TestWhatAGraphHolds:
    """The members of a graph, and what building one does not do."""

    def test_its_length_counts_markings_not_tree_nodes(
        self, cycle_net: PetriNet
    ) -> None:
        """The cycle's tree holds ``(1, 0)`` twice, its graph once."""
        tree = ReachabilityTree(cycle_net)
        graph = MarkingGraph(tree)

        assert len(tree) == 3
        assert len(graph) == 2

    def test_a_truncated_tree_gives_an_incomplete_graph(
        self, choice_net: PetriNet
    ) -> None:
        """Cut at two levels, ``(0, 1, 0)`` is never expanded.

        So its edge ``t3`` back to ``(1, 0, 0)`` is missing.
        """
        graph = MarkingGraph(ReachabilityTree(choice_net, max_levels=2))

        assert graph.is_complete is False
        assert graph.markings() == ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        assert graph.edges() == (
            _edge(choice_net, (1, 0, 0), 't1', (0, 1, 0)),
            _edge(choice_net, (1, 0, 0), 't2', (0, 0, 1)),
        )

    def test_the_results_are_tuples_of_markings_and_edges(
        self, choice_net: PetriNet
    ) -> None:
        """Like every result of the trees."""
        graph = MarkingGraph(ReachabilityTree(choice_net))

        assert isinstance(graph.markings(), tuple)
        assert isinstance(graph.edges(), tuple)
        assert all(
            isinstance(edge, MarkingGraphEdge) for edge in graph.edges()
        )

    def test_the_tree_is_left_as_it_was(self, choice_net: PetriNet) -> None:
        """Folding reads the tree and changes nothing in it."""
        tree = ReachabilityTree(choice_net)
        drawing = str(tree)
        size = len(tree)

        MarkingGraph(tree)

        assert str(tree) == drawing
        assert len(tree) == size
        assert tree.is_complete is True

    @pytest.mark.parametrize(
        'make_argument',
        [
            lambda net: net,
            lambda net: ReachabilityTree(net).nodes(),
            lambda net: None,
        ],
        ids=['a-net', 'the-nodes-of-a-tree', 'none'],
    )
    def test_something_that_is_not_a_tree_is_refused(
        self,
        choice_net: PetriNet,
        make_argument: typing.Callable[[PetriNet], object],
    ) -> None:
        """Only a finished tree can be folded."""
        with pytest.raises(TypeError):
            MarkingGraph(make_argument(choice_net))  # type: ignore[arg-type]


class TestWhatAGraphLeavesToTheTree:
    """What a tree offers and a graph does not.

    In a graph a marking is a state, reached in many ways, so the members
    that describe one occurrence on one path are not carried over: the
    levels, the leaves, and every member of a tree node. Whoever needs a
    path asks the tree.
    """

    @pytest.mark.parametrize(
        'name',
        [
            'levels',
            'leaves',
            'marking',
            'level',
            'label',
            'parent',
            'incoming_transition',
            'children',
            'is_root',
            'is_leaf',
            'path_from_root',
            'firing_sequence',
        ],
    )
    def test_no_graph_has_it(self, name: str) -> None:
        """Neither the base class nor either graph."""
        for cls in (
            MarkingGraph,
            masafi_sim_petri.analysis.ReachabilityGraph,
            masafi_sim_petri.analysis.CoverabilityGraph,
        ):
            assert not hasattr(cls, name), cls.__name__


class TestLabels:
    """Each marking keeps the label of the one node the tree expanded it at.

    A dead marking and a marking the level limit cut off both have no
    outgoing edge. Only the label tells them apart, so a drawing can show
    them differently.
    """

    def test_a_dead_and_a_cut_off_marking_are_told_apart(
        self, choice_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """The choice net cut at two levels.

        Neither ``(0, 1, 0)`` nor ``(0, 0, 1)`` has an outgoing edge, but
        only ``(0, 0, 1)`` is dead: ``(0, 1, 0)`` was never expanded.
        """
        graph = MarkingGraph(tree_class(choice_net, max_levels=2))

        assert {edge.source for edge in graph.edges()} == {(1, 0, 0)}
        assert graph.markings_labelled(NodeLabel.INTERNAL) == ((1, 0, 0),)
        assert graph.markings_labelled(NodeLabel.DEADLOCK) == ((0, 0, 1),)
        assert graph.markings_labelled(NodeLabel.TRUNCATED) == ((0, 1, 0),)
        assert graph.truncated_markings() == ((0, 1, 0),)

    def test_a_complete_graph_has_no_truncated_marking(
        self, choice_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """The whole choice net: two markings expanded, one dead."""
        graph = MarkingGraph(tree_class(choice_net))

        assert graph.markings_labelled(NodeLabel.INTERNAL) == (
            (1, 0, 0),
            (0, 1, 0),
        )
        assert graph.markings_labelled(NodeLabel.DEADLOCK) == ((0, 0, 1),)
        assert graph.markings_labelled(NodeLabel.TRUNCATED) == ()
        assert graph.truncated_markings() == ()

    def test_no_marking_is_old(
        self, choice_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """The old node became the edge ``t3`` back to ``(1, 0, 0)``."""
        graph = MarkingGraph(tree_class(choice_net))

        assert graph.markings_labelled(NodeLabel.OLD) == ()

    def test_a_net_that_cannot_fire_starts_dead(
        self, dead_root_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """The initial marking is the only one, and it is a deadlock."""
        graph = MarkingGraph(tree_class(dead_root_net))

        assert graph.markings_labelled(NodeLabel.DEADLOCK) == ((1,),)

    def test_a_marking_holding_omega_can_be_cut_off(
        self, unbounded_net: PetriNet
    ) -> None:
        """Cut at two levels, the coverability tree stops at ``(1, ω)``."""
        graph = MarkingGraph(CoverabilityTree(unbounded_net, max_levels=2))

        assert graph.truncated_markings() == ((1, OMEGA),)

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_a_marking_has_the_label_of_its_first_node(
        self,
        bounded_net: PetriNet,
        tree_class: TreeClass,
        max_levels: int | None,
    ) -> None:
        """On every bounded net and level limit, for every label but old.

        In the order the tree created the nodes.
        """
        tree = tree_class(bounded_net, max_levels=max_levels)
        graph = MarkingGraph(tree)

        for label in (
            NodeLabel.INTERNAL,
            NodeLabel.DEADLOCK,
            NodeLabel.TRUNCATED,
        ):
            assert graph.markings_labelled(label) == tuple(
                node.marking for node in tree.nodes_labelled(label)
            )
        assert graph.markings_labelled(NodeLabel.OLD) == ()

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_every_marking_has_exactly_one_label(
        self,
        bounded_net: PetriNet,
        tree_class: TreeClass,
        max_levels: int | None,
    ) -> None:
        """The labels split the markings, with none left over."""
        graph = MarkingGraph(tree_class(bounded_net, max_levels=max_levels))
        labelled = [
            marking
            for label in NodeLabel
            for marking in graph.markings_labelled(label)
        ]

        assert sorted(labelled) == sorted(graph.markings())

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_the_truncated_markings_are_those_labelled_so(
        self,
        bounded_net: PetriNet,
        tree_class: TreeClass,
        max_levels: int | None,
    ) -> None:
        """``truncated_markings()`` is a shorthand, as on the tree."""
        graph = MarkingGraph(tree_class(bounded_net, max_levels=max_levels))

        assert graph.truncated_markings() == graph.markings_labelled(
            NodeLabel.TRUNCATED
        )

    def test_the_results_are_tuples(self, choice_net: PetriNet) -> None:
        """Like every result of the trees."""
        graph = MarkingGraph(ReachabilityTree(choice_net, max_levels=2))

        assert isinstance(graph.markings_labelled(NodeLabel.DEADLOCK), tuple)
        assert isinstance(graph.truncated_markings(), tuple)


class TestDrawing:
    """The graph as text: each marking once, its outgoing edges below it.

    One line per marking, in the order of :meth:`MarkingGraph.markings`,
    with its label unless it was expanded, and under it one line per
    outgoing edge, indented by four spaces. No trailing newline, as for the
    tree.
    """

    def test_a_cycle(
        self, cycle_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """The last edge points back at the first marking."""
        graph = MarkingGraph(tree_class(cycle_net))

        assert str(graph) == (
            '(1, 0)\n'
            '    t1 -> (0, 1)\n'
            '(0, 1)\n'
            '    t2 -> (1, 0)'
        )

    def test_a_choice_with_a_dead_end(
        self, choice_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """A marking with no outgoing edge is a line of its own."""
        graph = MarkingGraph(tree_class(choice_net))

        assert str(graph) == (
            '(1, 0, 0)\n'
            '    t1 -> (0, 1, 0)\n'
            '    t2 -> (0, 0, 1)\n'
            '(0, 1, 0)\n'
            '    t3 -> (1, 0, 0)\n'
            '(0, 0, 1) [deadlock]'
        )

    def test_a_truncated_graph(
        self, choice_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """Cut at two levels: a cut-off marking and a dead one."""
        graph = MarkingGraph(tree_class(choice_net, max_levels=2))

        assert str(graph) == (
            '(1, 0, 0)\n'
            '    t1 -> (0, 1, 0)\n'
            '    t2 -> (0, 0, 1)\n'
            '(0, 1, 0) [truncated]\n'
            '(0, 0, 1) [deadlock]'
        )

    def test_a_marking_whose_edges_come_after_a_dead_one(
        self, old_across_branches_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """Each edge is drawn under its source, not under its target."""
        graph = MarkingGraph(tree_class(old_across_branches_net))

        assert str(graph) == (
            '(1, 0, 0)\n'
            '    t1 -> (0, 1, 0)\n'
            '    t2 -> (0, 0, 1)\n'
            '(0, 1, 0) [deadlock]\n'
            '(0, 0, 1)\n'
            '    t3 -> (0, 1, 0)'
        )

    def test_parallel_edges(
        self, old_beats_deadlock_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """Two lines with the same target, one per transition."""
        graph = MarkingGraph(tree_class(old_beats_deadlock_net))

        assert str(graph) == (
            '(1,)\n'
            '    t1 -> (0,)\n'
            '    t2 -> (0,)\n'
            '(0,) [deadlock]'
        )

    def test_a_self_loop(self, tree_class: TreeClass) -> None:
        """The edge's target is the marking above it."""
        graph = MarkingGraph(tree_class(_self_loop_net()))

        assert str(graph) == '(1,)\n    t1 -> (1,)'

    def test_a_net_that_cannot_fire(
        self, dead_root_net: PetriNet, tree_class: TreeClass
    ) -> None:
        """A single line."""
        graph = MarkingGraph(tree_class(dead_root_net))

        assert str(graph) == '(1,) [deadlock]'

    def test_omega_is_printed_as_in_the_tree(
        self, unbounded_net: PetriNet
    ) -> None:
        """The coverability graph of the producer."""
        graph = MarkingGraph(CoverabilityTree(unbounded_net))

        assert str(graph) == (
            '(1, 0)\n'
            '    produce -> (1, ω)\n'
            '(1, ω)\n'
            '    produce -> (1, ω)'
        )

    @pytest.mark.parametrize('max_levels', [1, 2, 3, None])
    def test_one_line_per_marking_and_one_per_edge(
        self,
        bounded_net: PetriNet,
        tree_class: TreeClass,
        max_levels: int | None,
    ) -> None:
        """On every bounded net and level limit.

        The lines that are not indented are the markings, in order, each
        with its label unless it was expanded.
        """
        graph = MarkingGraph(tree_class(bounded_net, max_levels=max_levels))
        lines = str(graph).split('\n')
        unindented = [line for line in lines if not line.startswith(' ')]
        labelled = {
            marking: f' [{label}]'
            for label in (NodeLabel.DEADLOCK, NodeLabel.TRUNCATED)
            for marking in graph.markings_labelled(label)
        }

        assert len(lines) == len(graph.markings()) + len(graph.edges())
        assert unindented == [
            f'{marking}{labelled.get(marking, "")}'
            for marking in graph.markings()
        ]


class TestRepr:
    """An unambiguous one-line summary."""

    def test_it_counts_markings_and_edges(
        self, choice_net: PetriNet
    ) -> None:
        """And says whether the graph is complete."""
        graph = MarkingGraph(ReachabilityTree(choice_net))

        assert repr(graph) == (
            'MarkingGraph(markings=3, edges=3, is_complete=True)'
        )

    def test_a_truncated_graph(self, choice_net: PetriNet) -> None:
        """Cut at two levels, the edge ``t3`` is missing."""
        graph = MarkingGraph(ReachabilityTree(choice_net, max_levels=2))

        assert repr(graph) == (
            'MarkingGraph(markings=3, edges=2, is_complete=False)'
        )

    def test_it_names_the_class_of_the_graph(
        self, choice_net: PetriNet
    ) -> None:
        """A subclass shows its own name, as the reachability graph will."""

        class SubGraph(MarkingGraph[tuple[int, ...]]):
            """A graph class of its own, for its name."""

        graph = SubGraph(ReachabilityTree(choice_net))

        assert repr(graph).startswith('SubGraph(')


@pytest.mark.parametrize('cls', [MarkingGraphEdge, MarkingGraph])
class TestTheMarkingType:
    """An edge and a graph are generic over their markings, like a tree.

    A reachability graph joins plain markings, and a coverability graph
    joins markings that may hold ω.
    """

    def test_it_takes_one_type_parameter(self, cls: type) -> None:
        """The marking type, and nothing else."""
        assert len(cls.__type_params__) == 1

    def test_a_marking_is_a_tuple_of_counts_or_omega(self, cls: type) -> None:
        """The bound admits both kinds of marking, as the tree's does."""
        (marking_type,) = cls.__type_params__

        assert marking_type.__bound__ == tuple[int | Omega, ...]

    def test_the_marking_type_can_be_given(self, cls: type) -> None:
        """``cls[tuple[int, ...]]`` holds plain markings."""
        alias = cls[tuple[int, ...]]

        assert typing.get_origin(alias) is cls
        assert typing.get_args(alias) == (tuple[int, ...],)


@pytest.mark.parametrize('name', ['MarkingGraphEdge', 'MarkingGraph'])
def test_it_is_exported(name: str) -> None:
    """Consumers import it from :mod:`masafi_sim_petri.analysis`."""
    module = masafi_sim_petri.analysis.marking_graph

    assert name in masafi_sim_petri.analysis.__all__
    assert getattr(masafi_sim_petri.analysis, name) is getattr(module, name)
