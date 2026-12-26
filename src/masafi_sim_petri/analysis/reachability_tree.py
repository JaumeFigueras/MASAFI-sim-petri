"""The reachability tree of a Petri net."""

from __future__ import annotations

from masafi_sim_petri.analysis.boundedness import _covers_strictly
from masafi_sim_petri.analysis.marking_tree import (
    MarkingTree,
    MarkingTreeNode,
    NodeLabel,
    UnboundedNetError,
    _natural_key,
    _walk,
)
from masafi_sim_petri.petri_net.petri_net import PetriNet
from masafi_sim_petri.petri_net.transition import Transition


class ReachabilityTree(MarkingTree[tuple[int, ...]]):
    """The reachability tree of a net, built from its initial marking.

    The root is :math:`M_0`. Every node is expanded by firing each of its
    enabled transitions in turn, one child per transition, ordered by
    transition name so that the tree drawn from this object is the tree drawn
    by hand. Construction is breadth first: a level is finished before the
    next one is begun.

    A branch stops for one of three reasons, and the node's
    :class:`~masafi_sim_petri.analysis.marking_tree.NodeLabel` says which: the
    marking is already in the tree (``OLD``), no transition is enabled
    (``DEADLOCK``), or the level limit was reached (``TRUNCATED``). The first
    two are properties of the net. The third is a property of the question
    asked, and :attr:`~masafi_sim_petri.analysis.marking_tree.MarkingTree.is_complete`
    reports whether it happened.

    Most of what the finished tree can be asked -- its nodes, its leaves, its
    drawing -- comes from
    :class:`~masafi_sim_petri.analysis.marking_tree.MarkingTree`, which the
    :class:`~masafi_sim_petri.analysis.coverability_tree.CoverabilityTree`
    shares too. Every node holds a marking the net reaches, so the markings
    are plain ``tuple[int, ...]``, the type of
    :attr:`PetriNet.marking <masafi_sim_petri.petri_net.petri_net.PetriNet.marking>`.
    That is also why :meth:`deadlocks` is asked here and nowhere else: a
    complete reachability tree shows every reachable marking, so it shows
    every deadlock. A tree cut short by ``max_levels`` does not, and the
    query raises :exc:`ValueError` instead.

    Parameters
    ----------
    net : PetriNet
        Net to build the tree of. It is never fired: its arcs are read once
        and the tree fires tuples of its own, so its marking is not touched.
    refuse_unbounded : bool, optional
        Whether to detect an unbounded net and raise instead of building a
        tree that could never be finished. Default ``True``.
    max_levels : int, optional
        The greatest number of levels to build, the root counting as one. A
        node that would have been expanded at that level is labelled
        ``TRUNCATED`` instead. Default ``None``, meaning no limit.

    Raises
    ------
    ValueError
        If ``max_levels`` is less than one, or if ``refuse_unbounded`` is
        ``False`` and no ``max_levels`` is given: with neither a refusal nor
        a limit, an unbounded net would be built for ever.
    UnboundedNetError
        If ``refuse_unbounded`` is ``True`` and the net is found to be
        unbounded.

    Notes
    -----
    **Old is decided against the whole tree, not against the path.** A
    marking is labelled ``OLD`` when it appears anywhere in the part of the
    tree already built, which is what makes every distinct reachable marking
    appear exactly once as an expanded node. Some presentations compare only
    against the path back to the root, which gives a larger tree with the
    same leaves; if that is the variant wanted, it is the one comparison in
    the construction that changes.

    **Old beats deadlock.** A dead marking reached twice is a deadlock the
    first time and old the second, so each dead marking is reported once.

    **Unboundedness is found by the covering rule**, the same one
    :func:`~masafi_sim_petri.analysis.boundedness.is_bounded` uses: a marking
    that strictly covers one of its own ancestors can be pumped for ever.
    With ``max_levels`` set, the limit may be reached before any such pair
    appears, in which case an unbounded net comes back truncated rather than
    raising.

    Examples
    --------
    A token going round a cycle gives a tree that closes on itself:

    >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
    >>> from masafi_sim_petri.analysis import ReachabilityTree
    >>> net = PetriNet()
    >>> idle = net.add_place(Place('idle', initial_marking=1))
    >>> busy = net.add_place(Place('busy'))
    >>> t1 = net.add_transition(Transition('t1'))
    >>> t2 = net.add_transition(Transition('t2'))
    >>> _ = net.add_arc(Arc(idle, t1))
    >>> _ = net.add_arc(Arc(t1, busy))
    >>> _ = net.add_arc(Arc(busy, t2))
    >>> _ = net.add_arc(Arc(t2, idle))
    >>> tree = ReachabilityTree(net)
    >>> print(tree)
    (1, 0)
    └── t1 -> (0, 1)
        └── t2 -> (1, 0) [old]
    >>> tree.is_complete
    True
    """

    def __init__(
        self,
        net: PetriNet,
        refuse_unbounded: bool = True,
        max_levels: int | None = None,
    ) -> None:
        if max_levels is not None and max_levels < 1:
            raise ValueError(
                f'A tree has at least one level, got max_levels={max_levels}'
            )
        if not refuse_unbounded and max_levels is None:
            raise ValueError(
                'Without max_levels, an unbounded net would be built for '
                'ever; either give a level limit or leave refuse_unbounded '
                'set'
            )
        rule = _refuse_strict_cover if refuse_unbounded else _keep
        nodes, is_complete = _walk(net, max_levels, rule)
        super().__init__(nodes, is_complete)
        # A transition that never fires is on no branch, so a graph folded
        # from this tree learns from here that the net has it.
        self._transitions: tuple[Transition, ...] = tuple(
            sorted(net.transitions, key=_natural_key)
        )

    def deadlocks(self) -> tuple[MarkingTreeNode[tuple[int, ...]], ...]:
        """Return the nodes whose marking enables no transition.

        A dead marking reached by several firing sequences appears once,
        since every later occurrence is labelled
        :attr:`~masafi_sim_petri.analysis.marking_tree.NodeLabel.OLD`. Each
        node's
        :meth:`~masafi_sim_petri.analysis.marking_tree.MarkingTreeNode.firing_sequence`
        is a sequence that kills the net.

        Returns
        -------
        tuple of MarkingTreeNode
            The deadlock nodes, in the order they were created. Empty when
            the net has no deadlock.

        Raises
        ------
        ValueError
            If the tree was cut short by ``max_levels``. A deadlock can lie
            below the cut, so ``()`` would not mean deadlock freedom, and a
            list of the dead ends found might not be the whole list. Those
            dead ends are still the nodes
            :meth:`~.MarkingTree.nodes_labelled` returns for
            ``NodeLabel.DEADLOCK``.

        Examples
        --------
        One firing moves the token to ``p2``, where nothing is enabled:

        >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
        >>> from masafi_sim_petri.analysis import ReachabilityTree
        >>> net = PetriNet()
        >>> p1 = net.add_place(Place('p1', initial_marking=1))
        >>> p2 = net.add_place(Place('p2'))
        >>> t1 = net.add_transition(Transition('t1'))
        >>> _ = net.add_arc(Arc(p1, t1))
        >>> _ = net.add_arc(Arc(t1, p2))
        >>> [node.marking for node in ReachabilityTree(net).deadlocks()]
        [(0, 1)]

        Cut at one level, the tree stops before that marking and does not
        answer:

        >>> ReachabilityTree(net, max_levels=1).deadlocks()
        Traceback (most recent call last):
            ...
        ValueError: A truncated tree answers no query; drop max_levels
        """
        self._require_complete()
        return self.nodes_labelled(NodeLabel.DEADLOCK)

    def markings(self) -> tuple[tuple[int, ...], ...]:
        """Return the distinct markings in the tree, first seen first.

        The same query as on every marking tree, documented again for what
        it means on this one: every node holds a marking the net reaches.

        Returns
        -------
        tuple of tuple of int
            Each marking once, however many nodes hold it. When the tree is
            complete this is the reachable set of the net.
        """
        return super().markings()


def _refuse_strict_cover(
    fired: tuple[int, ...], path: tuple[tuple[int, ...], ...]
) -> tuple[int, ...]:
    """Keep a fired marking as it is, unless it shows the net is unbounded.

    The rule the walk is given when ``refuse_unbounded`` is set.

    Parameters
    ----------
    fired : tuple of int
        The marking reached by firing.
    path : tuple of tuple of int
        The markings from the root to the node that was fired, both
        included.

    Returns
    -------
    tuple of int
        ``fired`` itself.

    Raises
    ------
    UnboundedNetError
        If ``fired`` strictly covers a marking on the path.
    """
    if any(_covers_strictly(fired, earlier) for earlier in path):
        raise UnboundedNetError(
            f'Marking {fired} strictly covers an earlier marking on the same '
            f'path, so the net is unbounded and its reachability tree is '
            f'infinite'
        )
    return fired


def _keep(
    fired: tuple[int, ...], path: tuple[tuple[int, ...], ...]
) -> tuple[int, ...]:
    """Keep a fired marking as it is.

    The rule the walk is given when ``refuse_unbounded`` is not set, so that
    an unbounded net is built until the level limit stops it.

    Parameters
    ----------
    fired : tuple of int
        The marking reached by firing.
    path : tuple of tuple of int
        The markings from the root to the node that was fired. Not used.

    Returns
    -------
    tuple of int
        ``fired`` itself.
    """
    return fired
