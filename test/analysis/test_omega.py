"""Tests for :mod:`masafi_sim_petri.analysis.omega`.

ω is the symbol the coverability tree writes in a place whose token count grows
without bound. It is defined by rules rather than by a value. Murata (1989)
gives three, for every integer n: ω > n, ω ± n = ω and ω ≥ ω. These tests pin
those rules, the operations the rules leave undefined, and the fact that there
is only one ω.
"""

import copy
import pickle
from collections.abc import Callable

import pytest

import masafi_sim_petri.analysis
from masafi_sim_petri.analysis import OMEGA, Omega

INTEGERS = [0, 1, 10**100]
"""Token counts to compare ω with: none, one, and more than any net holds."""


class TestTheSingleton:
    """There is one ω, so ``is`` is the way to recognise it."""

    def test_calling_the_class_gives_the_one_instance(self) -> None:
        """``Omega()`` does not make a second ω."""
        assert Omega() is OMEGA

    def test_a_copy_is_the_same_instance(self) -> None:
        """Copying a marking that holds ω must not split ω in two."""
        assert copy.copy(OMEGA) is OMEGA
        assert copy.deepcopy(OMEGA) is OMEGA
        assert copy.deepcopy((1, OMEGA))[1] is OMEGA

    @pytest.mark.parametrize('protocol', range(pickle.HIGHEST_PROTOCOL + 1))
    def test_pickling_gives_the_same_instance_back(self, protocol: int) -> None:
        """A tree sent to another process still recognises ω with ``is``.

        Parameters
        ----------
        protocol : int
            The pickle protocol, every one Python supports.
        """
        assert pickle.loads(pickle.dumps(OMEGA, protocol)) is OMEGA

    def test_it_works_as_a_dict_key(self) -> None:
        """A tree keeps its markings in a dict to find the old nodes."""
        seen = {(1, OMEGA): 'node'}
        assert seen[(1, Omega())] == 'node'

    def test_it_is_not_an_int(self) -> None:
        """A marking that holds ω is a different kind of thing from a marking.

        Every reachable marking is a vector of naturals. A vector holding ω
        describes a set of markings instead, and the type keeps the two apart.
        """
        assert not isinstance(OMEGA, int)


class TestOrder:
    """ω > n for every integer n, and ω ≥ ω."""

    @pytest.mark.parametrize('n', INTEGERS)
    def test_omega_is_greater_than_every_int(self, n: int) -> None:
        """Seen from either side of the comparison.

        Parameters
        ----------
        n : int
            The token count to compare with.
        """
        assert OMEGA > n
        assert OMEGA >= n
        assert n < OMEGA
        assert n <= OMEGA

    @pytest.mark.parametrize('n', INTEGERS)
    def test_no_int_reaches_omega(self, n: int) -> None:
        """The comparisons that must come out false.

        Parameters
        ----------
        n : int
            The token count to compare with.
        """
        assert not OMEGA < n
        assert not OMEGA <= n
        assert not n > OMEGA
        assert not n >= OMEGA

    @pytest.mark.parametrize('n', INTEGERS)
    def test_omega_equals_no_int(self, n: int) -> None:
        """However large the count, it is still a count.

        Parameters
        ----------
        n : int
            The token count to compare with.
        """
        assert OMEGA != n
        assert n != OMEGA

    def test_omega_is_at_least_itself_but_not_more(self) -> None:
        """ω ≥ ω, which is what lets a node holding ω cover another one."""
        assert OMEGA == OMEGA
        assert OMEGA >= OMEGA
        assert OMEGA <= OMEGA
        assert not OMEGA > OMEGA
        assert not OMEGA < OMEGA


class TestArithmetic:
    """ω ± n = ω: adding or taking away finitely many tokens leaves ω."""

    @pytest.mark.parametrize('n', INTEGERS)
    def test_adding_an_int_gives_omega(self, n: int) -> None:
        """From either side, since firing adds the output weights.

        Parameters
        ----------
        n : int
            The number of tokens added.
        """
        assert OMEGA + n is OMEGA
        assert n + OMEGA is OMEGA

    @pytest.mark.parametrize('n', INTEGERS)
    def test_subtracting_an_int_gives_omega(self, n: int) -> None:
        """Firing takes the input weights away.

        Parameters
        ----------
        n : int
            The number of tokens taken away.
        """
        assert OMEGA - n is OMEGA

    def test_omega_plus_omega_is_omega(self) -> None:
        """The sum is defined in ℕ_ω, where ω absorbs whatever is added.

        Firing never needs it, but summing the tokens of a marking with two
        unbounded places does.
        """
        assert OMEGA + OMEGA is OMEGA


class TestWhatIsUndefined:
    """What the rules leave undefined raises instead of guessing."""

    def test_omega_minus_omega_is_undefined(self) -> None:
        """Two unbounded counts can differ by anything, so no answer is right.

        Firing never needs it: what it takes away is an arc weight, and a
        weight is finite.
        """
        with pytest.raises(TypeError):
            OMEGA - OMEGA

    def test_an_int_minus_omega_is_undefined(self) -> None:
        """The result would be below every count, and no count is."""
        with pytest.raises(TypeError):
            3 - OMEGA

    @pytest.mark.parametrize(
        'operation',
        [
            pytest.param(lambda: OMEGA + 1.5, id='omega + float'),
            pytest.param(lambda: 1.5 + OMEGA, id='float + omega'),
            pytest.param(lambda: OMEGA - 1.5, id='omega - float'),
            pytest.param(lambda: 1.5 - OMEGA, id='float - omega'),
            pytest.param(lambda: OMEGA > 1.5, id='omega > float'),
            pytest.param(lambda: OMEGA >= 1.5, id='omega >= float'),
            pytest.param(lambda: OMEGA < 1.5, id='omega < float'),
            pytest.param(lambda: OMEGA <= 1.5, id='omega <= float'),
            pytest.param(lambda: 1.5 < OMEGA, id='float < omega'),
            pytest.param(lambda: OMEGA > float('inf'), id='omega > inf'),
        ],
    )
    def test_it_does_not_mix_with_floats(
        self, operation: Callable[[], object]
    ) -> None:
        """Token counts are integers, so a float next to ω is a bug elsewhere.

        That includes ``math.inf``: ω is not infinity, it is a bound that is
        never reached, and the two are not compared.

        Parameters
        ----------
        operation : callable
            The operation mixing ω with a float.
        """
        with pytest.raises(TypeError):
            operation()


class TestFiring:
    """The firing rule reads the same with ω as with plain counts."""

    def test_enabling_compares_each_place_with_its_weight(self) -> None:
        """A place holding ω enables any finite weight."""
        marking = (1, OMEGA)
        pre = (1, 10**100)
        assert all(
            tokens >= weight
            for tokens, weight in zip(marking, pre, strict=True)
        )

    def test_firing_keeps_omega_and_counts_the_rest(self) -> None:
        """``m - pre + post``, written exactly as for a marking of ints."""
        marking, pre, post = (1, OMEGA), (1, 2), (1, 0)
        fired = tuple(
            tokens - consumed + produced
            for tokens, consumed, produced in zip(
                marking, pre, post, strict=True
            )
        )
        assert fired == (1, OMEGA)
        assert fired[1] is OMEGA


class TestText:
    """ω prints as the literature writes it."""

    def test_it_prints_as_omega(self) -> None:
        """Both forms, since a tuple prints the ``repr`` of its items."""
        assert repr(OMEGA) == 'ω'
        assert str(OMEGA) == 'ω'

    def test_a_marking_holding_it_prints_as_on_the_blackboard(self) -> None:
        """This is what every drawn coverability tree shows."""
        assert str((1, OMEGA, 0)) == '(1, ω, 0)'


def test_both_names_are_exported() -> None:
    """``OMEGA`` and ``Omega`` are public names of the analysis package."""
    assert 'OMEGA' in masafi_sim_petri.analysis.__all__
    assert 'Omega' in masafi_sim_petri.analysis.__all__
