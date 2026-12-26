"""Tests for :mod:`masafi_sim_petri.analysis.liveness`.

Liveness grades how much a transition can still fire. Peterson (1981) and
Murata (1989) give the same five levels, from dead (L0) to live (L4), and
from L1 upward they nest: a live transition is L3, an L3 transition is L2,
and an L2 transition is L1. These tests pin the enum that names the levels:
its members and their values, the order the values give, how a level prints,
and its export.
"""

import enum

import pytest

import masafi_sim_petri.analysis
from masafi_sim_petri.analysis.liveness import Liveness

LEVELS_IN_ORDER = [
    ('DEAD', 0),
    ('L1', 1),
    ('L2', 2),
    ('L3', 3),
    ('LIVE', 4),
]
"""Each level's name and value, from dead to live: Murata's L0 to L4."""


class TestTheLevels:
    """Murata's five levels, named and numbered as he numbers them."""

    def test_the_five_levels_in_order(self) -> None:
        """``DEAD``, ``L1``, ``L2``, ``L3`` and ``LIVE``, valued 0 to 4.

        L0 and L4 go by the authors' words, *dead* and *live*: an author who
        defines one level of liveness only defines L4, and calls it *live*.
        """
        assert [(level.name, level.value) for level in Liveness] == (
            LEVELS_IN_ORDER
        )

    def test_it_is_an_int_enum(self) -> None:
        """A level is a number, so the levels compare and sort."""
        assert issubclass(Liveness, enum.IntEnum)


class TestOrder:
    """A higher level means the transition can fire more."""

    def test_l3_is_above_l1(self) -> None:
        """An L3 transition can fire for ever, an L1 one at least once."""
        assert Liveness.L3 > Liveness.L1

    @pytest.mark.parametrize(
        ('lower', 'higher'),
        [('DEAD', 'L1'), ('L1', 'L2'), ('L2', 'L3'), ('L3', 'LIVE')],
    )
    def test_each_level_is_above_the_one_before(
        self, lower: str, higher: str
    ) -> None:
        """Each comparison, seen from both sides.

        The levels are given by name, so a missing member fails these tests
        alone instead of the collection of the whole module.

        Parameters
        ----------
        lower : str
            The name of a level.
        higher : str
            The name of the level right above it.
        """
        assert Liveness[lower] < Liveness[higher]
        assert Liveness[higher] > Liveness[lower]
        assert not Liveness[higher] <= Liveness[lower]

    def test_sorting_gives_the_levels_from_dead_to_live(self) -> None:
        """The order of the values is the order of definition."""
        assert sorted(reversed(list(Liveness))) == list(Liveness)

    def test_the_highest_of_two_levels_is_a_level(self) -> None:
        """``max`` keeps the member, so its answer still prints as a level."""
        highest = max(Liveness.L1, Liveness.L3)

        assert highest is Liveness.L3


class TestPrinting:
    """A level prints as its name, as decided in Analyze B4.

    An :class:`~enum.IntEnum` prints its number by default:
    ``print(Liveness.L3)`` would give ``3``. A level must read ``L3``
    wherever it is shown, alone or in a formatted table.
    """

    @pytest.mark.parametrize(('name', 'value'), LEVELS_IN_ORDER)
    def test_str_gives_the_name(self, name: str, value: int) -> None:
        """``str(Liveness.L3) == 'L3'``, and so on for every level.

        Parameters
        ----------
        name : str
            The level's name.
        value : int
            The level's value, which picks the member.
        """
        assert str(Liveness(value)) == name

    def test_print_shows_the_name(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """What a user sees when printing a level.

        Parameters
        ----------
        capsys : pytest.CaptureFixture[str]
            Captures what ``print`` writes.
        """
        print(Liveness.L3)

        assert capsys.readouterr().out == 'L3\n'

    @pytest.mark.parametrize(
        ('spec', 'expected'),
        [
            ('', 'L3'),
            ('>4', '  L3'),
            ('<4', 'L3  '),
            ('^6', '  L3  '),
            ('s', 'L3'),
        ],
    )
    def test_a_format_spec_formats_the_name(
        self, spec: str, expected: str
    ) -> None:
        """A format spec pads the name, not the number.

        With only ``__str__`` changed, an :class:`~enum.IntEnum` still
        formats its number: ``f'{Liveness.L3:>4}'`` would be ``'   3'``.

        Parameters
        ----------
        spec : str
            The format spec.
        expected : str
            What the level formats as.
        """
        assert format(Liveness.L3, spec) == expected

    def test_a_table_of_levels_lines_up(self) -> None:
        """Levels as a column of an f-string table, as a report shows them."""
        rows = [
            f'{name:<3}{level:>5}'
            for name, level in [('t1', Liveness.L3), ('t2', Liveness.LIVE)]
        ]

        assert rows == ['t1    L3', 't2  LIVE']


def test_it_is_exported() -> None:
    """Consumers import it from :mod:`masafi_sim_petri.analysis`."""
    module = masafi_sim_petri.analysis.liveness

    assert 'Liveness' in masafi_sim_petri.analysis.__all__
    assert masafi_sim_petri.analysis.Liveness is module.Liveness
