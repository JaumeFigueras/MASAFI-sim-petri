"""Tests for :mod:`masafi_sim_petri.analysis.coverability_tree`.

On a net where no ω appears the coverability tree must be the reachability
tree, node for node, since the same breadth-first walk with the same
conventions builds both. Where a marking strictly covers one on its path back
to the root, the places that grew become ω: which places, compared against
which ancestors, and what the tree then shows and hides. A complete tree then
answers questions about the net, and a truncated one answers none.
"""

import itertools
import types
from collections.abc import Callable

import pytest

import masafi_sim_petri.analysis
from masafi_sim_petri.analysis import (
    OMEGA,
    CoverabilityTree,
    MarkingTree,
    MarkingTreeNode,
    NodeLabel,
    Omega,
    ReachabilityTree,
    is_bounded,
    is_k_bounded,
)
from masafi_sim_petri.petri_net import Arc, PetriNet, Place, Transition

type _Weights = dict[str, int]


def _make_net(
    places: _Weights, transitions: dict[str, tuple[_Weights, _Weights]]
) -> PetriNet:
    """Build a net from what each transition takes and gives.

    Parameters
    ----------
    places : dict of str to int
        Each place and its initial marking, in the order of the marking.
    transitions : dict of str to (dict, dict)
        Each transition, with what it takes from each place and what it
        gives to each place. A place left out has no arc.

    Returns
    -------
    PetriNet
        The net.
    """
    net = PetriNet()
    for name, tokens in places.items():
        net.add_place(Place(name, initial_marking=tokens))
    for name, (takes, gives) in transitions.items():
        transition = net.add_transition(Transition(name))
        for place, weight in takes.items():
            net.add_arc(Arc(net.place(place), transition, weight=weight))
        for place, weight in gives.items():
            net.add_arc(Arc(transition, net.place(place), weight=weight))
    return net


def _node_at(tree: MarkingTree, *names: str) -> MarkingTreeNode:
    """Return the node reached from the root by firing the named transitions.

    Parameters
    ----------
    tree : MarkingTree
        The tree to walk down.
    *names : str
        The transitions, in firing order.

    Returns
    -------
    MarkingTreeNode
        The node at the end of that path.
    """
    node = tree.root
    for name in names:
        (node,) = [
            child
            for child in node.children
            if child.incoming_transition.name == name
        ]
    return node


def _drain_net() -> PetriNet:
    """Return a net whose one transition turns a token of ``a`` into three.

    The reachable markings are ``(2, 0)``, ``(1, 3)`` and ``(0, 6)``.

    Returns
    -------
    PetriNet
        Places ``a`` and ``b`` and one transition, from ``(2, 0)``.
    """
    return _make_net({'a': 2, 'b': 0}, {'t': ({'a': 1}, {'b': 3})})


def _textbook_net() -> PetriNet:
    """Return the net of the example in Jaume's textbook.

    ``t1`` puts a token in ``p2`` each time it fires and keeps the token of
    ``p1``; ``t2`` moves both to ``p3``; ``t3`` drains ``p2`` into ``p3``.

    Returns
    -------
    PetriNet
        Three places and three transitions, from ``(1, 0, 0)``.
    """
    return _make_net(
        {'p1': 1, 'p2': 0, 'p3': 0},
        {
            't1': ({'p1': 1}, {'p1': 1, 'p2': 1}),
            't2': ({'p1': 1, 'p2': 1}, {'p3': 1}),
            't3': ({'p2': 1, 'p3': 1}, {'p3': 1}),
        },
    )


def _hidden_deadlock_net() -> PetriNet:
    """Return the textbook net with ``t2`` taking two tokens from ``p2``.

    ``t1, t1, t2`` reaches ``(0, 0, 1)``, where nothing is enabled. But ``t2``
    cannot fire until ``t1`` has fired twice, and by then the tree has turned
    ``p2`` into ω.

    Returns
    -------
    PetriNet
        Three places and three transitions, from ``(1, 0, 0)``.
    """
    return _make_net(
        {'p1': 1, 'p2': 0, 'p3': 0},
        {
            't1': ({'p1': 1}, {'p1': 1, 'p2': 1}),
            't2': ({'p1': 1, 'p2': 2}, {'p3': 1}),
            't3': ({'p2': 1, 'p3': 1}, {'p3': 1}),
        },
    )


def _only_grown_net() -> PetriNet:
    """Return a net where one place grows and two keep their token.

    ``t1`` borrows the token of ``p1`` and adds one to ``p2``. ``p3`` has no
    arc at all.

    Returns
    -------
    PetriNet
        Three places and one transition, from ``(1, 0, 1)``.
    """
    return _make_net(
        {'p1': 1, 'p2': 0, 'p3': 1},
        {'t1': ({'p1': 1}, {'p1': 1, 'p2': 1})},
    )


def _two_ancestors_net() -> PetriNet:
    """Return a net whose marking after ``t1, t2`` covers two ancestors.

    ``t1`` moves the token of ``y`` to ``x``; ``t2`` has no input and adds a
    token to ``y``. After ``t1, t2`` the marking is ``(1, 1)``: it grew in
    ``x`` against the root ``(0, 1)`` and in ``y`` against its parent
    ``(1, 0)``.

    Returns
    -------
    PetriNet
        Places ``x`` and ``y`` and two transitions, from ``(0, 1)``.
    """
    return _make_net(
        {'x': 0, 'y': 1},
        {
            't1': ({'y': 1}, {'x': 1}),
            't2': ({}, {'y': 1}),
        },
    )


def _single_pass_net() -> PetriNet:
    """Return a net where a second comparison would add another ω.

    ``t1`` turns the token of ``y`` into two in ``x``; ``t2`` turns one token
    of ``x`` back into one in ``y``. After ``t1, t2`` the marking as fired is
    ``(1, 1)``. It covers the root ``(0, 1)``, so ``x`` becomes ω. The result
    ``(ω, 1)`` would then cover the parent ``(2, 0)`` too, but that is a
    comparison with the accelerated marking, which is not made.

    Returns
    -------
    PetriNet
        Places ``x`` and ``y`` and two transitions, from ``(0, 1)``.
    """
    return _make_net(
        {'x': 0, 'y': 1},
        {
            't1': ({'y': 1}, {'x': 2}),
            't2': ({'x': 1}, {'y': 1}),
        },
    )


def _pump_net(weight: int) -> PetriNet:
    """Return a net whose one transition adds ``weight`` tokens to ``p2``.

    Parameters
    ----------
    weight : int
        The weight of the arc into ``p2``.

    Returns
    -------
    PetriNet
        Two places and one transition, from ``(1, 0)``.
    """
    return _make_net(
        {'p1': 1, 'p2': 0},
        {'t1': ({'p1': 1}, {'p1': 1, 'p2': weight})},
    )


def _dead_end_with_omega_net() -> PetriNet:
    """Return a net with a dead end before and after ``p2`` becomes ω.

    ``t1`` pumps ``p2``; ``t2`` moves the token of ``p1`` to ``p3``, after
    which nothing is enabled.

    Returns
    -------
    PetriNet
        Three places and two transitions, from ``(1, 0, 0)``.
    """
    return _make_net(
        {'p1': 1, 'p2': 0, 'p3': 0},
        {
            't1': ({'p1': 1}, {'p1': 1, 'p2': 1}),
            't2': ({'p1': 1}, {'p3': 1}),
        },
    )


def _pump_twice_net() -> PetriNet:
    """Return a net whose dead end needs ``t1`` to fire twice first.

    ``t2`` takes two tokens from ``p2``, which ``t1`` adds one at a time.

    Returns
    -------
    PetriNet
        Three places and two transitions, from ``(1, 0, 0)``.
    """
    return _make_net(
        {'p1': 1, 'p2': 0, 'p3': 0},
        {
            't1': ({'p1': 1}, {'p1': 1, 'p2': 1}),
            't2': ({'p1': 1, 'p2': 2}, {'p3': 1}),
        },
    )


def _murata_net() -> PetriNet:
    """Return the net of Murata (1989), Fig. 16.

    ``t3`` pumps ``p2`` while keeping the token of ``p1``; ``t1`` moves it to
    ``p3``; ``t2`` drains ``p2`` into ``p3``. ``t0`` needs ``p1`` and ``p3``
    together, which never happens, so it never fires.

    Returns
    -------
    PetriNet
        Three places and four transitions, from ``(1, 0, 0)``.
    """
    return _make_net(
        {'p1': 1, 'p2': 0, 'p3': 0},
        {
            't0': ({'p1': 1, 'p3': 1}, {}),
            't1': ({'p1': 1}, {'p3': 1}),
            't2': ({'p2': 1, 'p3': 1}, {'p3': 1}),
            't3': ({'p1': 1}, {'p1': 1, 'p2': 1}),
        },
    )


_ACCELERATING_NETS: dict[str, Callable[[], PetriNet]] = {
    'textbook': _textbook_net,
    'hidden-deadlock': _hidden_deadlock_net,
    'only-grown': _only_grown_net,
    'two-ancestors': _two_ancestors_net,
    'single-pass': _single_pass_net,
    'parity': lambda: _pump_net(2),
    'dead-end-with-omega': _dead_end_with_omega_net,
    'pump-twice': _pump_twice_net,
    'murata': _murata_net,
}


class TestWithoutOmega:
    """On a bounded net the coverability tree is the reachability tree.

    No marking strictly covers an ancestor, so nothing is accelerated and no
    node holds ω. What is left is the walk itself, and these tests are what
    show it is the same walk: the same order of branches, the same labels, old
    against the whole tree, old beating deadlock, and arc weights respected.
    """

    def test_it_draws_as_the_reachability_tree(
        self, bounded_net: PetriNet
    ) -> None:
        """The drawing is the quickest thing to compare, and to read."""
        assert str(CoverabilityTree(bounded_net)) == str(
            ReachabilityTree(bounded_net)
        )

    def test_node_by_node_it_is_the_reachability_tree(
        self, bounded_net: PetriNet
    ) -> None:
        """Marking, level, label and transition agree at every node.

        The transitions are compared by identity: both trees must name the
        net's own :class:`Transition` objects.
        """

        def summary(
            tree: MarkingTree,
        ) -> list[tuple[object, int, NodeLabel, object]]:
            """Return marking, level, label and transition of every node.

            Parameters
            ----------
            tree : MarkingTree
                The tree to summarise.

            Returns
            -------
            list of tuple
                One tuple per node, in the order of :meth:`MarkingTree.nodes`.
            """
            return [
                (
                    node.marking,
                    node.level,
                    node.label,
                    node.incoming_transition,
                )
                for node in tree.nodes()
            ]

        coverability = summary(CoverabilityTree(bounded_net))
        reachability = summary(ReachabilityTree(bounded_net))
        assert len(coverability) == len(reachability)
        for ours, theirs in zip(coverability, reachability):
            assert ours[:3] == theirs[:3]
            assert ours[3] is theirs[3]

    def test_it_is_complete(self, bounded_net: PetriNet) -> None:
        """Without a level limit, every branch ends for a reason of the net."""
        assert CoverabilityTree(bounded_net).is_complete is True


class TestTheRoot:
    """The node the tree starts from."""

    def test_the_root_holds_the_initial_marking(
        self, choice_net: PetriNet
    ) -> None:
        """The tree is of :math:`M_0`, not of wherever the net stands."""
        choice_net.fire(choice_net.transition('t1'))
        tree = CoverabilityTree(choice_net)
        assert tree.root.marking == (1, 0, 0)


class TestTheNetIsLeftAlone:
    """The tree is computed from the net, never by running it."""

    def test_the_marking_is_unchanged(self, choice_net: PetriNet) -> None:
        """The net stands where it stood before the tree was built."""
        choice_net.fire(choice_net.transition('t1'))
        marking = choice_net.marking
        CoverabilityTree(choice_net)
        assert choice_net.marking == marking

    def test_the_net_is_never_fired(
        self, choice_net: PetriNet, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """The tree fires its own tuples, not the net.

        It has to: once a marking holds ω it can no longer be set on the net,
        whose marking is a tuple of counts. So the tree reads the arcs once
        and never asks the net to fire. That also means a net being simulated
        elsewhere is never disturbed while its tree is built.
        """

        def refuse(*args: object, **kwargs: object) -> None:
            """Fail the test if called.

            Raises
            ------
            AssertionError
                Always.
            """
            raise AssertionError('the net was fired')

        monkeypatch.setattr(choice_net, 'fire', refuse)
        assert len(CoverabilityTree(choice_net)) == 4


class TestDeadEnds:
    """A coverability tree finds dead ends but promises no list of them."""

    def test_there_is_no_deadlocks_query(self, choice_net: PetriNet) -> None:
        """Only the reachability tree is asked for its deadlocks.

        Once ω appears, a reachable dead marking can be hidden under a node
        holding ω, so a ``deadlocks()`` here could miss one. The dead ends
        the tree does show are still found by their label.
        """
        tree = CoverabilityTree(choice_net)
        assert not hasattr(tree, 'deadlocks')
        assert [
            node.marking for node in tree.nodes_labelled(NodeLabel.DEADLOCK)
        ] == [(0, 0, 1)]

    def test_a_dead_end_can_hold_omega(self) -> None:
        """A dead end under ω is a family of dead markings.

        ``(0, ω, 1)`` stands for ``(0, n, 1)`` with ``n`` as large as wanted,
        and every one of them is dead: nothing is enabled without ``p1``.
        """
        tree = CoverabilityTree(_dead_end_with_omega_net())
        assert [
            node.marking for node in tree.nodes_labelled(NodeLabel.DEADLOCK)
        ] == [(0, 0, 1), (0, OMEGA, 1)]

    def test_the_path_to_a_dead_end_may_need_the_pump_repeated(self) -> None:
        """Under ω, the path in the tree is not a firing sequence of the net.

        The tree reaches ``(0, ω, 1)`` by ``t1, t2``. In the net, ``t2``
        takes two tokens from ``p2``, so after one ``t1`` it is not enabled:
        ``t1`` has to fire twice. ω means "as many as wanted", and the path
        leaves out the repetitions that produce them.
        """
        net = _pump_twice_net()
        tree = CoverabilityTree(net)
        (dead,) = tree.nodes_labelled(NodeLabel.DEADLOCK)
        assert dead.marking == (0, OMEGA, 1)
        assert [t.name for t in dead.firing_sequence()] == ['t1', 't2']
        net.fire(net.transition('t1'))
        assert not net.is_enabled(net.transition('t2'))
        net.fire(net.transition('t1'))
        net.fire(net.transition('t2'))
        assert net.marking == (0, 0, 1)
        assert net.enabled_transitions() == ()


class TestTheLevelLimit:
    """Stopping before the tree is finished, and saying so."""

    def test_a_limit_truncates_and_reports_it(
        self, choice_net: PetriNet
    ) -> None:
        """The nodes at the last level are left unexpanded."""
        tree = CoverabilityTree(choice_net, max_levels=2)
        assert tree.is_complete is False
        assert [node.marking for node in tree.truncated_nodes()] == [(0, 1, 0)]
        assert tree.levels == 2

    def test_a_limit_below_one_is_rejected(
        self, choice_net: PetriNet
    ) -> None:
        """A tree has a root, so it has at least one level."""
        with pytest.raises(ValueError):
            CoverabilityTree(choice_net, max_levels=0)


class TestTheMarkingType:
    """What kind of marking a coverability tree holds."""

    def test_a_coverability_tree_holds_markings_that_may_hold_omega(
        self,
    ) -> None:
        """A node may stand for markings with unboundedly many tokens.

        The type says so: the tree is a :class:`MarkingTree` of
        ``tuple[int | Omega, ...]``.
        """
        assert types.get_original_bases(CoverabilityTree) == (
            MarkingTree[tuple[int | Omega, ...]],
        )


class TestAcceleration:
    """Where a marking strictly covers an ancestor, what grew becomes ω.

    Murata (1989), Step 2.4.2: if a marking :math:`M''` on the path from the
    root to the parent is strictly covered by the new marking :math:`M`, then
    :math:`M(p)` is replaced by ω for each place :math:`p` with
    :math:`M(p) > M''(p)`.
    """

    def test_a_pumped_place_becomes_omega(
        self, unbounded_net: PetriNet
    ) -> None:
        """``produce`` adds a token to ``buffer`` for ever; the tree ends."""
        tree = CoverabilityTree(unbounded_net)
        assert str(tree) == (
            '(1, 0)\n'
            '└── produce -> (1, ω)\n'
            '    └── produce -> (1, ω) [old]'
        )
        assert tree.is_complete is True

    def test_the_root_is_compared_too(self) -> None:
        """``(1, 1, 0)`` covers the root, so it is never drawn.

        The path Murata compares against runs from the root to the parent,
        both included, and every source found agrees. Jaume's textbook reads
        "the path between the root and the node" without its ends: it would
        keep ``(1, 1, 0)`` at level 2 and introduce ω one level later.
        """
        tree = CoverabilityTree(_textbook_net())
        assert str(tree) == (
            '(1, 0, 0)\n'
            '└── t1 -> (1, ω, 0)\n'
            '    ├── t1 -> (1, ω, 0) [old]\n'
            '    └── t2 -> (0, ω, 1)\n'
            '        └── t3 -> (0, ω, 1) [old]'
        )

    def test_only_the_places_that_grew_become_omega(self) -> None:
        """``p1`` keeps its token and ``p3`` is never touched: both stay 1."""
        tree = CoverabilityTree(_only_grown_net())
        assert _node_at(tree, 't1').marking == (1, OMEGA, 1)

    def test_every_covered_ancestor_adds_its_places(self) -> None:
        """``(1, 1)`` grew in ``x`` against the root and in ``y`` against
        its parent, so both become ω.

        Taking only one covered ancestor would give ``(ω, 1)`` or ``(1, ω)``,
        depending on which one.
        """
        tree = CoverabilityTree(_two_ancestors_net())
        assert _node_at(tree, 't1', 't2').marking == (OMEGA, OMEGA)

    def test_the_comparison_is_made_once(self) -> None:
        """The marking as fired is compared, not the marking after ω.

        ``(1, 1)`` covers only the root, so the node is ``(ω, 1)``. Comparing
        again would find that ``(ω, 1)`` covers the parent ``(2, 0)`` and give
        ``(ω, ω)``; some later presentations do, Murata does not.
        """
        tree = CoverabilityTree(_single_pass_net())
        assert _node_at(tree, 't1', 't2').marking == (OMEGA, 1)


class TestMurataFigure16:
    """The worked example of Murata (1989), as the reference drawing."""

    def test_it_draws_as_in_the_paper(self) -> None:
        """The tree of Fig. 16, branches in name order.

        ``t0`` labels no edge: it is dead, which the tree shows without
        having been asked.
        """
        assert str(CoverabilityTree(_murata_net())) == (
            '(1, 0, 0)\n'
            '├── t1 -> (0, 0, 1) [deadlock]\n'
            '└── t3 -> (1, ω, 0)\n'
            '    ├── t1 -> (0, ω, 1)\n'
            '    │   └── t2 -> (0, ω, 1) [old]\n'
            '    └── t3 -> (1, ω, 0) [old]'
        )


class TestWhatOmegaLoses:
    """ω keeps the tree finite, and pays for it in information.

    These pin known limits of the coverability tree, not faults: no finite
    tree can avoid them on every net.
    """

    def test_the_parity_is_lost(self) -> None:
        """Adding two tokens at a time draws as adding one at a time.

        Only even counts of ``p2`` are reachable, yet ``(1, ω)`` covers
        ``(1, 1)`` as well. ω says "as many as wanted", not which ones.
        """
        assert str(CoverabilityTree(_pump_net(2))) == str(
            CoverabilityTree(_pump_net(1))
        )

    def test_a_reachable_deadlock_can_be_hidden(self) -> None:
        """``(0, 0, 1)`` is reachable and dead, and the tree never shows it.

        The dead branch begins only after ``t1`` has fired twice, and by then
        ``p2`` is ω. This is why the coverability tree has no ``deadlocks()``.
        Jaume's textbook rule, which introduces ω one level later, misses it
        too: the limit is the tree's, not the variant's.
        """
        net = _hidden_deadlock_net()
        tree = CoverabilityTree(net)
        assert tree.nodes_labelled(NodeLabel.DEADLOCK) == ()
        assert (0, 0, 1) not in tree.markings()
        for name in ('t1', 't1', 't2'):
            net.fire(net.transition(name))
        assert net.marking == (0, 0, 1)
        assert net.enabled_transitions() == ()


@pytest.fixture(
    params=list(_ACCELERATING_NETS.values()), ids=list(_ACCELERATING_NETS)
)
def accelerating_net(request: pytest.FixtureRequest) -> PetriNet:
    """Return each unbounded net of this module in turn.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Carries the function that builds the net.

    Returns
    -------
    PetriNet
        A fresh net.
    """
    return request.param()


class TestOnEveryUnboundedNet:
    """What holds of the tree of any net, whatever it pumps."""

    def test_it_is_finished_without_a_level_limit(
        self, accelerating_net: PetriNet
    ) -> None:
        """The construction terminates and leaves no node unexpanded."""
        assert CoverabilityTree(accelerating_net).is_complete is True

    def test_omega_is_never_lost_down_a_branch(
        self, accelerating_net: PetriNet
    ) -> None:
        """A place that is ω in a node is ω in all its children.

        Firing takes a finite weight from ω and adds a finite weight to it,
        and both leave it ω.
        """
        for node in CoverabilityTree(accelerating_net).nodes():
            for child in node.children:
                for tokens, child_tokens in zip(node.marking, child.marking):
                    if tokens is OMEGA:
                        assert child_tokens is OMEGA


class TestIsBounded:
    """Whether the net is bounded, read off a complete tree.

    A complete coverability tree holds ω exactly when the net is unbounded. ω
    is written only where a firing sequence can be repeated for ever, each
    time adding tokens; and a tree without ω is the reachability tree, which
    then holds every reachable marking, finitely many of them.
    """

    def test_a_tree_without_omega_is_bounded(
        self, bounded_net: PetriNet
    ) -> None:
        """No ω: every reachable marking is in the tree, finitely many."""
        assert CoverabilityTree(bounded_net).is_bounded() is True

    def test_a_tree_with_omega_is_unbounded(
        self, accelerating_net: PetriNet
    ) -> None:
        """ω: some place can be filled without limit."""
        assert CoverabilityTree(accelerating_net).is_bounded() is False

    def test_a_truncated_tree_does_not_answer(
        self, unbounded_net: PetriNet
    ) -> None:
        """Cut before ω appears, the tree would wrongly say bounded.

        With one level the tree is the root alone. It holds no ω, so an
        answer read off it would be ``True`` for a net that grows without
        limit. A tree that is not complete raises instead.
        """
        tree = CoverabilityTree(unbounded_net, max_levels=1)
        assert tree.is_complete is False
        with pytest.raises(ValueError):
            tree.is_bounded()

    def test_it_does_not_answer_even_once_omega_shows(
        self, unbounded_net: PetriNet
    ) -> None:
        """The rule is the same for every truncated tree.

        With two levels ω has already appeared, and ``False`` would be the
        right answer. The tree still raises: a truncated tree answers no
        query, so the one thing to check before asking is whether it is
        complete.
        """
        tree = CoverabilityTree(unbounded_net, max_levels=2)
        assert tree.is_complete is False
        assert tree.nodes()[-1].marking == (1, OMEGA)
        with pytest.raises(ValueError):
            tree.is_bounded()


class TestIsBoundedAgreesWithTheFunction:
    """The tree and :func:`is_bounded` answer one question in two ways.

    The function builds no tree: it searches depth first and stops at the
    first strict cover. The method reads the answer off a finished tree.
    Both are exact, so they must agree on every net.
    """

    def test_on_every_bounded_net(self, bounded_net: PetriNet) -> None:
        """Both say bounded."""
        tree = CoverabilityTree(bounded_net)
        assert tree.is_bounded() == is_bounded(bounded_net)

    def test_on_every_unbounded_net(
        self, accelerating_net: PetriNet
    ) -> None:
        """Both say unbounded."""
        tree = CoverabilityTree(accelerating_net)
        assert tree.is_bounded() == is_bounded(accelerating_net)


class TestBounds:
    """The bound of each place, read off a complete tree.

    The bound of a place that is never ω is the largest count it shows in
    any node, and that bound is exact. Every reachable marking is covered by
    some node, so no reachable count is larger; and every count a node shows
    in a place that is not ω is reached by some marking of the net.
    """

    def test_the_bound_is_the_largest_count_wherever_it_shows(self) -> None:
        """Each place has its own largest count, in place order.

        ``t`` moves one token of ``a`` into three of ``b``. ``a`` is largest
        at the root and ``b`` at the dead end, so the bounds are a marking
        that no node holds.
        """
        assert CoverabilityTree(_drain_net()).bounds() == (2, 6)

    def test_on_a_bounded_net_it_is_the_largest_reachable_count(
        self, bounded_net: PetriNet
    ) -> None:
        """Without ω, each bound is the largest count in the reachable set."""
        reachable = ReachabilityTree(bounded_net).markings()
        largest = tuple(max(counts) for counts in zip(*reachable))
        assert CoverabilityTree(bounded_net).bounds() == largest

    def test_a_pumped_place_is_omega_and_the_others_exact(self) -> None:
        """Only ``p2`` grows; ``p1`` and ``p3`` keep exact bounds.

        ``p3`` holds a token only in ``(0, ω, 1)``, so its bound is read off
        a node that holds ω. The count of a place that is not ω is still a
        count the net reaches.
        """
        tree = CoverabilityTree(_textbook_net())
        assert tree.bounds() == (1, OMEGA, 1)

    def test_an_unbounded_net_has_an_omega_bound(
        self, accelerating_net: PetriNet
    ) -> None:
        """Some place has no bound, and that is the place written ω."""
        assert OMEGA in CoverabilityTree(accelerating_net).bounds()

    def test_a_truncated_tree_does_not_answer(
        self, unbounded_net: PetriNet
    ) -> None:
        """Cut at the root, the tree would give ``(1, 0)``.

        ``buffer`` grows without limit, but the root holds no token in it.
        """
        tree = CoverabilityTree(unbounded_net, max_levels=1)
        with pytest.raises(ValueError):
            tree.bounds()


class TestBoundsAgreesWithKBoundedness:
    """The largest bound is the smallest ``k`` for which the net is bounded.

    :func:`is_k_bounded` answers for a ``k`` given in advance, by a search
    that stops at the first marking exceeding it. The largest bound of a
    bounded net must pass that test, and one less must fail it.
    """

    def test_on_every_bounded_net(self, bounded_net: PetriNet) -> None:
        """``k`` passes and ``k - 1`` fails."""
        k = max(CoverabilityTree(bounded_net).bounds())
        assert is_k_bounded(bounded_net, k) is True
        assert is_k_bounded(bounded_net, k - 1) is False


class TestIsCoverable:
    """Whether some reachable marking holds at least the given counts.

    A marking is coverable exactly when some node of a complete tree covers
    it, ω covering any count. Every reachable marking is covered by a node,
    and every node's counts, ω made as large as wanted, are held by a
    reachable marking.
    """

    def test_a_marking_below_a_node_is_coverable(self) -> None:
        """``(1, 3)`` is reachable, so ``(1, 1)`` is covered, unreached."""
        tree = CoverabilityTree(_drain_net())
        assert tree.is_coverable((1, 1)) is True
        assert (1, 1) not in ReachabilityTree(_drain_net()).markings()

    def test_a_marking_below_the_bounds_may_not_be(self) -> None:
        """``(2, 1)`` is below the bounds ``(2, 6)``, yet no node covers it.

        ``a`` holds two tokens only before ``t`` has put any in ``b``.
        """
        tree = CoverabilityTree(_drain_net())
        assert tree.is_coverable((2, 1)) is False

    def test_omega_covers_any_count(self) -> None:
        """``(1, ω, 0)`` and ``(0, ω, 1)`` cover any count in ``p2``."""
        tree = CoverabilityTree(_textbook_net())
        assert tree.is_coverable((1, 1000, 0)) is True
        assert tree.is_coverable((0, 1000, 1)) is True

    def test_omega_covers_nothing_in_the_other_places(self) -> None:
        """``p1`` and ``p3`` are never marked together.

        ``(1, 1, 1)`` is below the bounds ``(1, ω, 1)``, but the tokens of
        ``p1`` and ``p3`` come from different nodes.
        """
        tree = CoverabilityTree(_textbook_net())
        assert tree.is_coverable((1, 1, 1)) is False
        assert tree.is_coverable((2, 0, 0)) is False

    def test_a_deadlock_hidden_under_omega_is_coverable(self) -> None:
        """The tree does not show ``(0, 0, 1)``, but it covers it.

        ``t1, t1, t2`` reaches ``(0, 0, 1)``, which no node holds; the node
        ``(0, ω, 1)`` covers it. Coverability is what ω keeps.
        """
        tree = CoverabilityTree(_hidden_deadlock_net())
        assert (0, 0, 1) not in tree.markings()
        assert tree.is_coverable((0, 0, 1)) is True

    def test_on_a_bounded_net_it_is_exact(self, bounded_net: PetriNet) -> None:
        """Coverable exactly when some reachable marking covers it.

        Every marking with counts up to one above the largest reachable
        count of each place is tried against the reachable set.
        """
        tree = CoverabilityTree(bounded_net)
        reachable = ReachabilityTree(bounded_net).markings()
        largest = [max(counts) for counts in zip(*reachable)]
        for marking in itertools.product(*(range(k + 2) for k in largest)):
            covered = any(
                all(held >= asked for held, asked in zip(other, marking))
                for other in reachable
            )
            assert tree.is_coverable(marking) is covered, marking

    def test_a_marking_of_the_wrong_length_is_rejected(
        self, choice_net: PetriNet
    ) -> None:
        """A marking has one count per place."""
        with pytest.raises(ValueError):
            CoverabilityTree(choice_net).is_coverable((1, 0))

    def test_a_negative_count_is_rejected(self, choice_net: PetriNet) -> None:
        """A place holds no fewer than zero tokens."""
        with pytest.raises(ValueError):
            CoverabilityTree(choice_net).is_coverable((-1, 0, 0))

    def test_omega_is_rejected(self) -> None:
        """The question is about counts; ω is not one.

        Whether a place can hold as many tokens as wanted is answered by
        :meth:`CoverabilityTree.bounds`.
        """
        tree = CoverabilityTree(_textbook_net())
        with pytest.raises(TypeError):
            tree.is_coverable((1, OMEGA, 0))

    def test_a_truncated_tree_does_not_answer(
        self, unbounded_net: PetriNet
    ) -> None:
        """Cut at the root, the tree would say ``(1, 1)`` is not coverable.

        ``produce`` reaches it with one firing.
        """
        tree = CoverabilityTree(unbounded_net, max_levels=1)
        with pytest.raises(ValueError):
            tree.is_coverable((1, 1))


def _takes(net: PetriNet, transition: Transition) -> tuple[int, ...]:
    """Return what a transition takes from each place, in place order.

    Parameters
    ----------
    net : PetriNet
        The net the transition belongs to.
    transition : Transition
        The transition.

    Returns
    -------
    tuple of int
        The weight of the arc from each place into ``transition``, or zero
        where there is none: the smallest marking that enables it.
    """
    weights = {arc.place: arc.weight for arc in net.input_arcs(transition)}
    return tuple(weights.get(place, 0) for place in net.places)


class TestDeadTransitions:
    """The transitions that no reachable marking enables.

    A transition is dead exactly when it labels no edge of a complete tree.
    It can fire from some reachable marking exactly when what it takes is
    coverable, and then the node covering that is expanded and fires it.
    """

    def test_in_murata_figure_16_only_t0_is_dead(self) -> None:
        """``t0`` needs ``p1`` and ``p3`` together, which never happens.

        The answer is the net's own transition object, not its name.
        """
        net = _murata_net()
        assert CoverabilityTree(net).dead_transitions() == (
            net.transition('t0'),
        )

    def test_in_the_textbook_net_none_is_dead(self) -> None:
        """Every transition fires somewhere, ``t3`` below ω."""
        assert CoverabilityTree(_textbook_net()).dead_transitions() == ()

    def test_a_transition_waiting_for_tokens_that_never_come(
        self, dead_transition_net: PetriNet
    ) -> None:
        """``t2`` takes two tokens from ``p2``, which only ever holds one."""
        tree = CoverabilityTree(dead_transition_net)
        assert tree.dead_transitions() == (
            dead_transition_net.transition('t2'),
        )

    def test_they_come_in_natural_name_order(self) -> None:
        """``t2`` before ``t10``, whatever order the net holds them in."""
        net = _make_net(
            {'p': 0}, {'t10': ({'p': 1}, {}), 't2': ({'p': 1}, {})}
        )
        assert [t.name for t in net.transitions] == ['t10', 't2']
        dead = CoverabilityTree(net).dead_transitions()
        assert [t.name for t in dead] == ['t2', 't10']

    def test_on_a_bounded_net_it_is_exact(self, bounded_net: PetriNet) -> None:
        """Dead exactly when no reachable marking enables the transition."""
        tree = CoverabilityTree(bounded_net)
        fired = set()
        for marking in ReachabilityTree(bounded_net).markings():
            bounded_net.marking = marking
            fired.update(bounded_net.enabled_transitions())
        expected = set(bounded_net.transitions) - fired
        assert set(tree.dead_transitions()) == expected

    def test_it_answers_for_the_net_it_was_built_from(
        self, choice_net: PetriNet
    ) -> None:
        """A transition added after the tree is not reported dead.

        ``t4`` has no input arc, so it can always fire. A tree that read the
        net's transitions when asked, rather than when built, would report
        it dead, since it labels no edge.
        """
        tree = CoverabilityTree(choice_net)
        choice_net.add_transition(Transition('t4'))
        assert tree.dead_transitions() == ()

    def test_a_truncated_tree_does_not_answer(
        self, choice_net: PetriNet
    ) -> None:
        """Cut at two levels, ``t3`` labels no edge, yet it fires.

        It fires from ``(0, 1, 0)``, which the cut left unexpanded.
        """
        tree = CoverabilityTree(choice_net, max_levels=2)
        fired = {node.incoming_transition for node in tree.nodes()}
        assert choice_net.transition('t3') not in fired
        with pytest.raises(ValueError):
            tree.dead_transitions()


class TestDeadTransitionsAgreeWithCoverability:
    """A transition is dead exactly when what it takes is not coverable.

    :meth:`CoverabilityTree.is_coverable` asks about any marking, and the
    smallest marking enabling a transition is what it takes. The two queries
    must agree on every transition of every net.
    """

    def test_on_every_bounded_net(self, bounded_net: PetriNet) -> None:
        """Both agree when no ω appears."""
        tree = CoverabilityTree(bounded_net)
        dead = tree.dead_transitions()
        for transition in bounded_net.transitions:
            takes = _takes(bounded_net, transition)
            assert (transition in dead) is not tree.is_coverable(takes)

    def test_on_every_unbounded_net(
        self, accelerating_net: PetriNet
    ) -> None:
        """Both agree with ω in the tree."""
        tree = CoverabilityTree(accelerating_net)
        dead = tree.dead_transitions()
        for transition in accelerating_net.transitions:
            takes = _takes(accelerating_net, transition)
            assert (transition in dead) is not tree.is_coverable(takes)


def test_it_is_exported() -> None:
    """The tree is importable from the analysis package."""
    assert 'CoverabilityTree' in masafi_sim_petri.analysis.__all__
