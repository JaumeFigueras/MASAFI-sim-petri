"""The symbol ω, which stands for an unbounded token count.

The coverability tree writes ω in a place whose token count can be made to
grow without bound. ω is defined by rules rather than by a value. Murata
(1989) introduces it as "a special symbol ω, which can be thought of as
'infinity'", with three rules for every integer n:

* ω > n,
* ω ± n = ω,
* ω ≥ ω.

:class:`Omega` implements those rules and nothing more. Its one instance is
:data:`OMEGA`.
"""

from __future__ import annotations

from typing import ClassVar, Final, final


@final
class Omega:
    """The unbounded token count of a coverability tree, written ω.

    ω follows the three rules of the literature: it is greater than every
    integer, adding or taking away an integer leaves it unchanged, and it is
    at least itself. That is exactly what the firing rule needs. A place
    holding ω enables any arc weight (``m >= w``), and firing
    (``m - pre + post``) leaves it at ω. The coverability tree can therefore
    fire a marking that holds ω with the same expressions it uses for plain
    counts.

    It is not a number of tokens. Every marking a net can reach is a vector of
    natural numbers, and a vector holding ω stands for a *set* of markings: for
    any bound you choose, some reachable marking agrees with it on the
    finite places and holds more than that bound in each ω place. That is why
    ω is not an :class:`int`. A marking that holds it has a type of its own,
    ``tuple[int | Omega, ...]``, and the net's own marking stays
    ``tuple[int, ...]``.

    There is a single instance, :data:`OMEGA`, so ``is`` recognises it.
    Calling the class returns that instance, and copying or unpickling it does
    too.

    Notes
    -----
    What the rules leave undefined raises :exc:`TypeError` instead of
    guessing:

    * ω − ω. Two unbounded counts can differ by anything. Firing never needs
      it, because what firing takes away is an arc weight, and a weight is
      finite.
    * n − ω. The result would be below every count, and no count is.
    * Anything with a :class:`float`, :data:`math.inf` included. Token counts
      are integers, and ω is not infinity: no place ever holds infinitely
      many tokens.

    ω + ω is defined, and is ω.

    Examples
    --------
    >>> from masafi_sim_petri.analysis import OMEGA
    >>> OMEGA > 10**100
    True
    >>> OMEGA - 2 is OMEGA
    True
    >>> (1, OMEGA)
    (1, ω)
    """

    __slots__ = ()

    _instance: ClassVar[Omega | None] = None

    def __new__(cls) -> Omega:
        """Return the one instance, creating it the first time.

        Returns
        -------
        Omega
            :data:`OMEGA`.
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __reduce__(self) -> str:
        """Tell :mod:`pickle` and :mod:`copy` to keep the one instance.

        A string means "the module global of this name". Pickle stores the
        name rather than the object, so unpickling looks :data:`OMEGA` up
        again. :func:`copy.copy` and :func:`copy.deepcopy` return the object
        itself.

        Returns
        -------
        str
            ``'OMEGA'``, the name of the instance in this module.
        """
        return 'OMEGA'

    def __lt__(self, other: object) -> bool:
        """ω < n is never true: no count exceeds ω, and ω does not exceed ω.

        Parameters
        ----------
        other : int or Omega
            The right-hand side.

        Returns
        -------
        bool
            ``False``, or :data:`NotImplemented` for any other type.
        """
        if isinstance(other, (int, Omega)):
            return False
        return NotImplemented

    def __le__(self, other: object) -> bool:
        """ω ≤ x only when x is ω.

        Parameters
        ----------
        other : int or Omega
            The right-hand side.

        Returns
        -------
        bool
            Whether ``other`` is ω, or :data:`NotImplemented` for a type
            that is neither int nor ω.
        """
        if isinstance(other, (int, Omega)):
            return other is self
        return NotImplemented

    def __gt__(self, other: object) -> bool:
        """ω > n for every integer n, but not ω > ω.

        Also answers ``n < ω``, which Python asks as ``ω > n``.

        Parameters
        ----------
        other : int or Omega
            The right-hand side.

        Returns
        -------
        bool
            Whether ``other`` is an int, or :data:`NotImplemented` for a type
            that is neither int nor ω.
        """
        if isinstance(other, (int, Omega)):
            return other is not self
        return NotImplemented

    def __ge__(self, other: object) -> bool:
        """ω ≥ n for every integer n, and ω ≥ ω.

        Also answers ``n <= ω``, which Python asks as ``ω >= n``.

        Parameters
        ----------
        other : int or Omega
            The right-hand side.

        Returns
        -------
        bool
            ``True``, or :data:`NotImplemented` for any other type.
        """
        if isinstance(other, (int, Omega)):
            return True
        return NotImplemented

    def __add__(self, other: object) -> Omega:
        """ω + n = ω, and ω + ω = ω.

        Parameters
        ----------
        other : int or Omega
            The tokens added.

        Returns
        -------
        Omega
            :data:`OMEGA`, or :data:`NotImplemented` for any other type.
        """
        if isinstance(other, (int, Omega)):
            return self
        return NotImplemented

    __radd__ = __add__

    def __sub__(self, other: object) -> Omega:
        """ω − n = ω. ω − ω is undefined.

        Parameters
        ----------
        other : int
            The tokens taken away.

        Returns
        -------
        Omega
            :data:`OMEGA`, or :data:`NotImplemented` for a type that is
            neither int nor ω.

        Raises
        ------
        TypeError
            If ``other`` is ω.
        """
        if isinstance(other, Omega):
            raise TypeError(
                'ω - ω is undefined: two unbounded counts can differ by '
                'anything'
            )
        if isinstance(other, int):
            return self
        return NotImplemented

    def __rsub__(self, other: object) -> Omega:
        """n − ω is undefined.

        Parameters
        ----------
        other : int
            The left-hand side.

        Returns
        -------
        Omega
            Never returns for an int. :data:`NotImplemented` for any other
            type.

        Raises
        ------
        TypeError
            If ``other`` is an int.
        """
        if isinstance(other, int):
            raise TypeError(
                f'{other} - ω is undefined: the result would be below every '
                f'count'
            )
        return NotImplemented

    def __repr__(self) -> str:
        """Return ``'ω'``, the symbol the literature writes.

        A tuple prints the ``repr`` of its items, so a marking holding ω
        prints as ``(1, ω)``. :func:`str` falls back to this as well.

        Returns
        -------
        str
            ``'ω'``.
        """
        return 'ω'


#: The one instance of :class:`Omega`. Recognise it with ``is``.
OMEGA: Final[Omega] = Omega()
