"""Tests for :mod:`masafi_sim_petri.analysis.marking_graph`.

A marking graph is a tree expressed as a graph: every old node of the tree is
united with the node where its marking first appeared, and what was the edge
into it now points back at that marking. These tests start with the edge,
the one thing a graph holds that a tree does not.
"""

import typing

import pytest

import masafi_sim_petri.analysis
from masafi_sim_petri.analysis import OMEGA, Omega
from masafi_sim_petri.analysis.marking_graph import MarkingGraphEdge
from masafi_sim_petri.petri_net import Transition


@pytest.fixture
def t1() -> Transition:
    """Return a transition to label an edge.

    Returns
    -------
    Transition
        A transition named ``t1``, in no net: an edge only refers to it.
    """
    return Transition('t1')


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


class TestTheMarkingType:
    """An edge is generic over the type of its markings, like a tree.

    A reachability graph's edges join plain markings, and a coverability
    graph's edges join markings that may hold ω.
    """

    def test_it_takes_one_type_parameter(self) -> None:
        """The marking type, and nothing else."""
        assert len(MarkingGraphEdge.__type_params__) == 1

    def test_a_marking_is_a_tuple_of_counts_or_omega(self) -> None:
        """The bound admits both kinds of marking, as the tree's does."""
        (marking_type,) = MarkingGraphEdge.__type_params__

        assert marking_type.__bound__ == tuple[int | Omega, ...]

    def test_the_marking_type_can_be_given(self) -> None:
        """``MarkingGraphEdge[tuple[int, ...]]`` joins plain markings."""
        alias = MarkingGraphEdge[tuple[int, ...]]

        assert typing.get_origin(alias) is MarkingGraphEdge
        assert typing.get_args(alias) == (tuple[int, ...],)


def test_the_edge_is_exported() -> None:
    """Consumers import it from :mod:`masafi_sim_petri.analysis`."""
    assert 'MarkingGraphEdge' in masafi_sim_petri.analysis.__all__
    assert masafi_sim_petri.analysis.MarkingGraphEdge is MarkingGraphEdge
