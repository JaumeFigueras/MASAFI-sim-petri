"""The coverability tree of a Petri net."""

from __future__ import annotations

from masafi_sim_petri.analysis.marking_tree import (
    MarkingTree,
    _natural_key,
    _walk,
)
from masafi_sim_petri.analysis.omega import OMEGA, Omega
from masafi_sim_petri.petri_net.petri_net import PetriNet
from masafi_sim_petri.petri_net.transition import Transition


class CoverabilityTree(MarkingTree[tuple[int | Omega, ...]]):
    """The coverability tree of a net, built from its initial marking.

    The walk is the reachability tree's. The root is :math:`M_0`, every node
    is expanded by firing each of its enabled transitions in turn, one child
    per transition in natural name order, and the construction is breadth
    first. A branch stops for the same three reasons: the marking is already
    in the tree (``OLD``), no transition is enabled (``DEADLOCK``), or the
    level limit was reached (``TRUNCATED``). On a bounded net nothing more
    happens, and the tree is the reachability tree node for node.

    What makes it a coverability tree is the rule for a new marking that
    strictly covers a marking on the path from the root to its parent, both
    included: the places that grew are set to
    :data:`~masafi_sim_petri.analysis.omega.OMEGA`. The same firings could be
    repeated from there, each time adding to those places, so ω stands for as
    many tokens as wanted. With that rule the tree is finite on every net.

    The net itself is never fired. Its arcs are read once, and the tree fires
    its own tuples, because a marking holding ω could not be set on the net.
    The reachability tree is built by the same walk, so the same holds there.
    A net being simulated elsewhere is not disturbed.

    A complete tree answers questions about the net, such as
    :meth:`is_bounded`. A tree cut short by ``max_levels`` answers none of
    them and raises :exc:`ValueError` instead.

    Parameters
    ----------
    net : PetriNet
        Net to build the tree of.
    max_levels : int, optional
        The greatest number of levels to build, the root counting as one. A
        node that would have been expanded at that level is labelled
        ``TRUNCATED`` instead. Default ``None``, meaning no limit.

    Raises
    ------
    ValueError
        If ``max_levels`` is less than one.

    Notes
    -----
    **The rule is Murata's** (1989, Step 2.4.2), with the root on the path.
    When the new marking covers several markings on the path, every place
    that grew against any of them becomes ω. The comparison is made once,
    with the marking as fired: the marking after ω is not compared again.

    **The other conventions are the reachability tree's**, so that on a
    bounded net the two agree: old is decided against the whole tree, after
    ω has been introduced, and old beats deadlock.

    **A node holding ω is not a marking.** It stands for a set of markings,
    which may include some that are not reachable, and a reachable dead
    marking can lie under it without ever being drawn. The tree therefore
    has no ``deadlocks()``, though :meth:`dead_transitions`, which asks about
    transitions rather than markings, is exact. The path to a node holding
    ω is a path in the tree, which may need the firings that produced ω
    repeated before it can be fired on the net.

    Examples
    --------
    A token going round a cycle, which is bounded, gives the same tree as
    :class:`~masafi_sim_petri.analysis.reachability_tree.ReachabilityTree`:

    >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
    >>> from masafi_sim_petri.analysis import CoverabilityTree
    >>> net = PetriNet()
    >>> idle = net.add_place(Place('idle', initial_marking=1))
    >>> busy = net.add_place(Place('busy'))
    >>> t1 = net.add_transition(Transition('t1'))
    >>> t2 = net.add_transition(Transition('t2'))
    >>> _ = net.add_arc(Arc(idle, t1))
    >>> _ = net.add_arc(Arc(t1, busy))
    >>> _ = net.add_arc(Arc(busy, t2))
    >>> _ = net.add_arc(Arc(t2, idle))
    >>> print(CoverabilityTree(net))
    (1, 0)
    └── t1 -> (0, 1)
        └── t2 -> (1, 0) [old]

    A transition that keeps its token and adds one to ``buffer`` pumps it
    without limit, and ω is what lets the tree end:

    >>> net = PetriNet()
    >>> running = net.add_place(Place('running', initial_marking=1))
    >>> buffer = net.add_place(Place('buffer'))
    >>> produce = net.add_transition(Transition('produce'))
    >>> _ = net.add_arc(Arc(running, produce))
    >>> _ = net.add_arc(Arc(produce, running))
    >>> _ = net.add_arc(Arc(produce, buffer))
    >>> print(CoverabilityTree(net))
    (1, 0)
    └── produce -> (1, ω)
        └── produce -> (1, ω) [old]
    """

    def __init__(self, net: PetriNet, max_levels: int | None = None) -> None:
        if max_levels is not None and max_levels < 1:
            raise ValueError(
                f'A tree has at least one level, got max_levels={max_levels}'
            )
        nodes, is_complete = _walk(net, max_levels, _accelerate)
        super().__init__(nodes, is_complete)
        self._transitions: tuple[Transition, ...] = tuple(
            sorted(net.transitions, key=_natural_key)
        )

    def is_bounded(self) -> bool:
        """Test whether some bound holds every place of the net.

        The net is unbounded exactly when ω appears in the tree. ω is written
        only where a firing sequence can be repeated for ever, each time
        adding tokens to the places that became ω. A tree with no ω is the
        reachability tree, which holds every reachable marking, and there are
        finitely many of them.

        Returns
        -------
        bool
            ``True`` if no node holds ω.

        Raises
        ------
        ValueError
            If the tree is not complete. A tree cut short by ``max_levels``
            may not have reached the first ω yet, and it raises even when it
            has: a truncated tree answers no query.

        See Also
        --------
        masafi_sim_petri.analysis.boundedness.is_bounded : The same question,
            answered without building a tree.

        Examples
        --------
        A transition that keeps its token and adds one to ``buffer`` fills it
        without limit:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import CoverabilityTree
        >>> net = PetriNet()
        >>> running = net.add_place(Place('running', initial_marking=1))
        >>> buffer = net.add_place(Place('buffer'))
        >>> produce = net.add_transition(Transition('produce'))
        >>> _ = net.add_arc(Arc(running, produce))
        >>> _ = net.add_arc(Arc(produce, running))
        >>> _ = net.add_arc(Arc(produce, buffer))
        >>> CoverabilityTree(net).is_bounded()
        False

        Cut at one level, the tree is the root alone, which holds no ω. It
        would wrongly answer ``True``, so it does not answer:

        >>> CoverabilityTree(net, max_levels=1).is_bounded()
        Traceback (most recent call last):
            ...
        ValueError: A truncated tree answers no query; drop max_levels
        """
        self._require_complete()
        return not any(OMEGA in node.marking for node in self.nodes())

    def bounds(self) -> tuple[int | Omega, ...]:
        """Return the bound of each place, in place order.

        A place that is ω in some node has no bound, and its entry is ω. Any
        other place's entry is the largest count it shows in any node, and
        that bound is exact. Every reachable marking is covered by some node,
        so no reachable count is larger. And every count a node shows in a
        place that is not ω is reached by some marking of the net, also in a
        node that holds ω in other places.

        Returns
        -------
        tuple of int or Omega
            One entry per place, in the order of
            :attr:`PetriNet.marking <.PetriNet.marking>`.
            Unless it is ω, the largest entry is the smallest ``k`` for which
            the net is ``k``-bounded.

        Raises
        ------
        ValueError
            If the tree is not complete. A tree cut short by ``max_levels``
            may miss the marking where a place is largest.

        See Also
        --------
        is_bounded : ``False`` exactly when some entry is ω.
        masafi_sim_petri.analysis.boundedness.is_k_bounded
            Whether a given bound holds, answered without building a tree.

        Notes
        -----
        The bounds are not a marking. Each place reaches its bound in some
        marking, but not necessarily all in the same one, so the net may
        never reach the tuple as a whole.

        Examples
        --------
        ``t`` turns one token of ``a`` into three in ``b``. ``a`` is largest
        at the start and ``b`` at the end, so no marking holds both bounds:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import CoverabilityTree
        >>> net = PetriNet()
        >>> a = net.add_place(Place('a', initial_marking=2))
        >>> b = net.add_place(Place('b'))
        >>> t = net.add_transition(Transition('t'))
        >>> _ = net.add_arc(Arc(a, t))
        >>> _ = net.add_arc(Arc(t, b, weight=3))
        >>> tree = CoverabilityTree(net)
        >>> print(tree)
        (2, 0)
        └── t -> (1, 3)
            └── t -> (0, 6) [deadlock]
        >>> tree.bounds()
        (2, 6)
        """
        self._require_complete()
        return tuple(
            max(counts)
            for counts in zip(*(node.marking for node in self.nodes()))
        )

    def is_coverable(self, marking: tuple[int, ...]) -> bool:
        """Test whether the net can reach at least the given counts.

        ``marking`` is coverable when some reachable marking holds at least
        as many tokens in every place. That is the case exactly when some
        node covers it, ω covering any count. Every reachable marking is
        covered by some node, and every node's counts, with its ω made as
        large as wanted, are held by some reachable marking.

        Parameters
        ----------
        marking : tuple of int
            One count per place, in the order of
            :attr:`PetriNet.marking <.PetriNet.marking>`.

        Returns
        -------
        bool
            ``True`` if some reachable marking covers ``marking``.

        Raises
        ------
        ValueError
            If ``marking`` does not have one count per place, if a count is
            negative, or if the tree is not complete.
        TypeError
            If a count is not an integer, ω included. Whether a place can
            hold as many tokens as wanted is what :meth:`bounds` tells.

        See Also
        --------
        bounds : The largest count of each place on its own.

        Notes
        -----
        Coverability is what ω keeps. A reachable marking that no node holds,
        such as a dead marking hidden under ω, is still covered by some node,
        and is reported coverable.

        The answer is a yes or no, without a firing sequence. The path to a
        node that covers ``marking`` would look like one, but below ω it may
        need firings repeated before the net can follow it.

        Examples
        --------
        ``t`` turns one token of ``a`` into three in ``b``. ``(1, 1)`` is
        never reached, but ``(1, 3)`` is. ``(2, 1)`` is below the bounds
        ``(2, 6)``, yet ``a`` holds two tokens only before ``b`` holds any:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import CoverabilityTree
        >>> net = PetriNet()
        >>> a = net.add_place(Place('a', initial_marking=2))
        >>> b = net.add_place(Place('b'))
        >>> t = net.add_transition(Transition('t'))
        >>> _ = net.add_arc(Arc(a, t))
        >>> _ = net.add_arc(Arc(t, b, weight=3))
        >>> tree = CoverabilityTree(net)
        >>> tree.is_coverable((1, 1))
        True
        >>> tree.is_coverable((2, 1))
        False
        """
        places = len(self.root.marking)
        if len(marking) != places:
            raise ValueError(
                f'The net has {places} places, but the marking has '
                f'{len(marking)} entries'
            )
        for tokens in marking:
            if not isinstance(tokens, int):
                raise TypeError(f'A marking holds counts, got {tokens!r}')
            if tokens < 0:
                raise ValueError(
                    f'A count cannot be negative, got {tokens} in {marking}'
                )
        self._require_complete()
        return any(
            all(
                held >= asked
                for held, asked in zip(node.marking, marking, strict=True)
            )
            for node in self.nodes()
        )

    def dead_transitions(self) -> tuple[Transition, ...]:
        """Return the transitions that no reachable marking enables.

        A dead transition can never fire, whatever the net does; Murata calls
        it L0-live. It is dead exactly when it labels no edge of the tree. A
        transition fires from some reachable marking exactly when what it
        takes is coverable. Some node then covers that, and the first node
        holding the same marking is expanded and fires the transition.

        Returns
        -------
        tuple of Transition
            The dead transitions of the net, in natural name order, so that
            ``t2`` comes before ``t10``. Empty when every transition fires
            somewhere.

        Raises
        ------
        ValueError
            If the tree is not complete. A transition that fires only below
            the cut would be reported dead.

        See Also
        --------
        is_coverable : Dead exactly when what the transition takes is not
            coverable.

        Notes
        -----
        Unlike a deadlock, a dead transition is never hidden by ω. A dead
        marking can lie under a node holding ω without being drawn, but a
        transition that fires anywhere fires in the tree.

        The transitions are those the net had when the tree was built. One
        added later is not reported, since the tree cannot tell whether it
        fires.

        Examples
        --------
        ``t2`` takes two tokens from ``p2``, which only ever holds one:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import CoverabilityTree
        >>> net = PetriNet()
        >>> p1 = net.add_place(Place('p1', initial_marking=1))
        >>> p2 = net.add_place(Place('p2'))
        >>> t1 = net.add_transition(Transition('t1'))
        >>> t2 = net.add_transition(Transition('t2'))
        >>> _ = net.add_arc(Arc(p1, t1))
        >>> _ = net.add_arc(Arc(t1, p2))
        >>> _ = net.add_arc(Arc(p2, t2, weight=2))
        >>> _ = net.add_arc(Arc(t2, p1))
        >>> CoverabilityTree(net).dead_transitions()
        (Transition(name='t2'),)
        """
        self._require_complete()
        fired = {node.incoming_transition for node in self.nodes()}
        return tuple(
            transition
            for transition in self._transitions
            if transition not in fired
        )

    def _require_complete(self) -> None:
        """Refuse a query on a tree that the level limit cut short.

        Called by every query about the net before it reads a node. A
        truncated tree misses markings, so an answer read off it could be
        wrong without saying so.
        The refusal does not depend on the query or on what the tree already
        shows, so whether the tree is complete is the one thing to check
        before asking.

        Raises
        ------
        ValueError
            If the tree is not complete.
        """
        if not self.is_complete:
            raise ValueError(
                'A truncated tree answers no query; drop max_levels'
            )


def _accelerate(
    fired: tuple[int | Omega, ...],
    path: tuple[tuple[int | Omega, ...], ...],
) -> tuple[int | Omega, ...]:
    """Set to ω every place in which a new marking outgrew a covered one.

    Murata (1989), Step 2.4.2: "On the path from the root to M if there
    exists a marking M'' such that M'(p) ≥ M''(p) for each place p and
    M' ≠ M'', i.e., M'' is coverable, then replace M'(p) by ω for each p
    such that M'(p) > M''(p)."

    Every covered marking on the path adds its places, so the result does
    not depend on the order of the path. Each comparison is with ``fired``,
    never with a marking already holding the new ω.

    Parameters
    ----------
    fired : tuple of int or Omega
        The marking reached by firing, before any new ω.
    path : tuple of tuple of int or Omega
        The markings from the root to the node that was fired, both
        included.

    Returns
    -------
    tuple of int or Omega
        ``fired`` with ω in every place that grew against a marking on the
        path it covers, or ``fired`` itself when it covers none strictly.
    """
    accelerated = list(fired)
    for earlier in path:
        if all(
            tokens >= other
            for tokens, other in zip(fired, earlier, strict=True)
        ):
            for place, (tokens, other) in enumerate(zip(fired, earlier)):
                if tokens > other:
                    accelerated[place] = OMEGA
    return tuple(accelerated)
