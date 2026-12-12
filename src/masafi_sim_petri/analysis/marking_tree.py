"""Trees whose nodes are markings.

The structure shared by the reachability tree and the coverability tree: the
nodes, the labels that say why a branch stopped, the queries over a finished
tree and the drawing of it, and the breadth-first walk that builds both. The
two trees differ in a single rule, which each subclass hands to the walk: what
a marking just reached by a firing becomes before it goes into the tree.

Both classes here are generic over the type of a marking. The reachability tree
holds plain markings, ``tuple[int, ...]``, and the coverability tree holds
markings in which a count may be
:data:`~masafi_sim_petri.analysis.omega.OMEGA`.
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Callable, Iterable
from enum import StrEnum

from masafi_sim_petri.analysis.omega import Omega
from masafi_sim_petri.petri_net.petri_net import PetriNet
from masafi_sim_petri.petri_net.transition import Transition


class UnboundedNetError(ValueError):
    """Raised when a net has no finite tree of the kind asked for.

    An unbounded net reaches infinitely many markings, so its reachability
    tree is an infinite object. Building one can only ever return part of it,
    and this exception says so rather than returning that part as though it
    were the whole. The coverability tree is the construction that does have
    an answer for such a net.
    """


class NodeLabel(StrEnum):
    """What a node of a marking tree is, and why it stopped there.

    ``INTERNAL`` is a node that was expanded: its children are every marking
    reachable from it in one firing, and it is the only label a node with
    children carries. The other three are the three reasons a branch ends.

    ``OLD`` is a marking already in the tree. Expanding it again would repeat
    a subtree that has been built once, and in a net with a cycle the branch
    would never end. This is what keeps the tree of a bounded net finite.

    ``DEADLOCK`` is a marking enabling no transition. The net has stopped.
    In a reachability tree the path from the root is a firing sequence that
    kills it. In a coverability tree a dead end may hold ω: it then stands
    for a family of dead markings, and its path may need the firings that
    produced ω repeated before the net can follow it.

    ``TRUNCATED`` is a node with enabled transitions and a new marking that
    was left unexpanded because the level limit was reached. It is the one
    label that describes the question rather than the net, and its presence
    is what makes :attr:`MarkingTree.is_complete` ``False``.
    """

    INTERNAL = 'internal'
    OLD = 'old'
    DEADLOCK = 'deadlock'
    TRUNCATED = 'truncated'


class MarkingTreeNode[M: tuple[int | Omega, ...]]:
    """One marking in a marking tree, and how it was reached.

    A node is created by the construction that owns it, never on its own: its
    label and its children are decided by that construction, and a node built
    by hand would have neither.

    The same marking may appear at several nodes, which is the whole
    difference between a tree and the reachability graph. In the tree a
    marking is an *occurrence*, identified by the firing sequence that
    reached it; in the graph it is a *state*, identified by its vector.

    The type parameter ``M`` is the type of the marking, bounded by
    ``tuple[int | Omega, ...]``: a tuple of counts, in which a count may also
    be ω in a coverability tree.

    Parameters
    ----------
    marking : M
        The marking at this node.
    level : int
        Depth in the tree, counting the root as level one.
    parent : MarkingTreeNode, optional
        The node this one was reached from. ``None`` at the root.
    incoming_transition : Transition, optional
        The transition whose firing reached this marking. ``None`` at the
        root.
    """

    def __init__(
        self,
        marking: M,
        level: int,
        parent: MarkingTreeNode[M] | None = None,
        incoming_transition: Transition | None = None,
    ) -> None:
        self._marking: M = marking
        self._level: int = level
        self._parent: MarkingTreeNode[M] | None = parent
        self._incoming_transition: Transition | None = incoming_transition
        self._children: list[MarkingTreeNode[M]] = []
        self._label: NodeLabel = NodeLabel.INTERNAL

    @property
    def marking(self) -> M:
        """M: The marking at this node."""
        return self._marking

    @property
    def level(self) -> int:
        """int: Depth in the tree, the root being level one."""
        return self._level

    @property
    def label(self) -> NodeLabel:
        """NodeLabel: What kind of node this is."""
        return self._label

    @property
    def parent(self) -> MarkingTreeNode[M] | None:
        """MarkingTreeNode or None: The node this one was reached from."""
        return self._parent

    @property
    def incoming_transition(self) -> Transition | None:
        """Transition or None: The transition that reached this marking."""
        return self._incoming_transition

    @property
    def children(self) -> tuple[MarkingTreeNode[M], ...]:
        """tuple of MarkingTreeNode: The successors, left to right.

        Ordered by transition name, so the leftmost child is the one reached
        by the first transition in natural order.
        """
        return tuple(self._children)

    @property
    def is_root(self) -> bool:
        """bool: Whether this node is the initial marking."""
        return self._parent is None

    @property
    def is_leaf(self) -> bool:
        """bool: Whether this node has no children."""
        return not self._children

    def path_from_root(self) -> tuple[MarkingTreeNode[M], ...]:
        """Return the nodes from the root down to this one, inclusive.

        Returns
        -------
        tuple of MarkingTreeNode
            The root first, this node last.
        """
        path: list[MarkingTreeNode[M]] = []
        node: MarkingTreeNode[M] | None = self
        while node is not None:
            path.append(node)
            node = node._parent
        return tuple(reversed(path))

    def firing_sequence(self) -> tuple[Transition, ...]:
        """Return the transitions fired to reach this node from the root.

        Returns
        -------
        tuple of Transition
            The firing sequence, in the order it was fired. Empty at the
            root.

        Notes
        -----
        In a reachability tree this is a firing sequence of the net, and
        firing it from :math:`M_0` reaches this node's marking. In a
        coverability tree that holds only until ω first appears on the path.
        ω stands for as many tokens as wanted, and the path leaves out the
        repetitions that would produce them: a transition taking two tokens
        from a place that became ω after one firing appears on the path,
        though on the net it is not enabled until that firing is repeated.
        """
        return tuple(
            node._incoming_transition
            for node in self.path_from_root()
            if node._incoming_transition is not None
        )

    def _set_label(self, label: NodeLabel) -> None:
        """Set the label of this node.

        Package internal: the label is decided by the construction, which is
        the only thing that knows why a node was not expanded.

        Parameters
        ----------
        label : NodeLabel
            The label to give this node.
        """
        self._label = label

    def _add_child(self, child: MarkingTreeNode[M]) -> None:
        """Append a child to this node.

        Package internal, for the same reason as :meth:`_set_label`.

        Parameters
        ----------
        child : MarkingTreeNode
            The node to append. Children are appended in transition order, so
            no sorting happens here.
        """
        self._children.append(child)

    def __str__(self) -> str:
        """Return the marking and, unless internal, the label.

        Returns
        -------
        str
            For example ``'(1, 0) [old]'``.
        """
        if self._label is NodeLabel.INTERNAL:
            return str(self._marking)
        return f'{self._marking} [{self._label}]'

    def __repr__(self) -> str:
        """Return an unambiguous representation of the node.

        Returns
        -------
        str
            The marking, the level and the label.
        """
        return (
            f'{type(self).__name__}(marking={self._marking!r}, '
            f'level={self._level!r}, label={self._label!s})'
        )


class MarkingTree[M: tuple[int | Omega, ...]]:
    """A finished tree of markings: what it holds and what it can be asked.

    This class is the result, not the construction. A subclass builds its
    nodes with the walk this module shares, giving it the one rule that makes
    it the tree it is, and hands the finished nodes over; everything here
    works on that outcome and is the same whether the markings came from the
    reachability tree or from the coverability tree.

    The type parameter ``M`` is the type of the markings, as for
    :class:`MarkingTreeNode`. A subclass fixes it: the reachability tree is a
    ``MarkingTree[tuple[int, ...]]``.

    There is no query for the deadlocks here. A dead end shown by either tree
    is a real one, but only the reachability tree shows every reachable
    marking, so only it can promise every deadlock. The query lives there, and
    :meth:`nodes_labelled` finds the dead ends of any tree.

    What a tree holds can always be read, but a question about the net needs
    the whole tree. A query a subclass adds about the net, such as
    :meth:`~.ReachabilityTree.deadlocks`, raises :exc:`ValueError` when
    :attr:`is_complete` is ``False``.

    Parameters
    ----------
    nodes : iterable of MarkingTreeNode of M
        Every node, in the order it was created. The construction is breadth
        first, so the root comes first and the levels follow one another.
    is_complete : bool
        Whether the tree is the whole tree, or was stopped by a level limit.

    Raises
    ------
    ValueError
        If no nodes are given. A tree has a root.
    """

    def __init__(
        self, nodes: Iterable[MarkingTreeNode[M]], is_complete: bool
    ) -> None:
        self._nodes: tuple[MarkingTreeNode[M], ...] = tuple(nodes)
        if not self._nodes:
            raise ValueError('A tree has a root, so it has at least one node')
        self._root: MarkingTreeNode[M] = self._nodes[0]
        self._is_complete: bool = is_complete

    @property
    def root(self) -> MarkingTreeNode[M]:
        """MarkingTreeNode: The node holding the initial marking."""
        return self._root

    @property
    def is_complete(self) -> bool:
        """bool: Whether the tree is the whole tree.

        ``False`` when some node was left unexpanded because the level limit
        was reached, which means the net has markings this tree does not
        show. The nodes in question are the ones :meth:`truncated_nodes`
        returns, and a query about the net raises :exc:`ValueError` rather
        than answer from the part that was built.
        """
        return self._is_complete

    @property
    def levels(self) -> int:
        """int: The number of levels the tree has, the root counting as one."""
        return max(node.level for node in self._nodes)

    def nodes(self) -> tuple[MarkingTreeNode[M], ...]:
        """Return every node, level by level.

        Returns
        -------
        tuple of MarkingTreeNode
            The root first, then each level in left-to-right order.
        """
        return self._nodes

    def leaves(self) -> tuple[MarkingTreeNode[M], ...]:
        """Return the nodes that were not expanded.

        Returns
        -------
        tuple of MarkingTreeNode
            Every node with no children, in the order they were created.
        """
        return tuple(node for node in self._nodes if node.is_leaf)

    def nodes_labelled(
        self, label: NodeLabel
    ) -> tuple[MarkingTreeNode[M], ...]:
        """Return every node carrying a given label.

        Parameters
        ----------
        label : NodeLabel
            The label to select.

        Returns
        -------
        tuple of MarkingTreeNode
            The matching nodes, in the order they were created.
        """
        return tuple(node for node in self._nodes if node.label is label)

    def truncated_nodes(self) -> tuple[MarkingTreeNode[M], ...]:
        """Return the nodes left unexpanded by the level limit.

        Returns
        -------
        tuple of MarkingTreeNode
            The truncated nodes, in the order they were created. Empty when
            :attr:`is_complete` is ``True``.
        """
        return self.nodes_labelled(NodeLabel.TRUNCATED)

    def markings(self) -> tuple[M, ...]:
        """Return the distinct markings held by the nodes, first seen first.

        Returns
        -------
        tuple of M
            Each marking once, however many nodes hold it.
        """
        seen: dict[M, None] = {}
        for node in self._nodes:
            seen.setdefault(node.marking, None)
        return tuple(seen)

    def _require_complete(self) -> None:
        """Refuse a query about the net on a tree the level limit cut short.

        Called by every query about the net, on either tree, before it reads
        a node. A truncated tree misses markings, so an answer read off it
        could be wrong without saying so.

        The refusal does not depend on the query or on what the tree already
        shows, so whether the tree is complete is the one thing to check
        before asking.

        Raises
        ------
        ValueError
            If the tree is not complete.
        """
        if not self._is_complete:
            raise ValueError(
                'A truncated tree answers no query; drop max_levels'
            )

    def __len__(self) -> int:
        """Return the number of nodes in the tree.

        Returns
        -------
        int
            The node count, occurrences and not distinct markings.
        """
        return len(self._nodes)

    def __str__(self) -> str:
        """Return the tree drawn as indented text.

        Each line but the root carries the transition that was fired, the
        marking it reached and, unless the node was expanded, its label.

        Returns
        -------
        str
            The drawing, without a trailing newline.
        """
        lines = [str(self._root)]
        self._draw(self._root, '', lines)
        return '\n'.join(lines)

    def _draw(
        self, node: MarkingTreeNode[M], prefix: str, lines: list[str]
    ) -> None:
        """Append the drawing of the children of a node to ``lines``.

        Parameters
        ----------
        node : MarkingTreeNode
            The node whose children are drawn.
        prefix : str
            The indentation carried down from the ancestors.
        lines : list of str
            The drawing so far, appended to in place.
        """
        children = node.children
        for position, child in enumerate(children):
            is_last = position == len(children) - 1
            transition = child.incoming_transition
            arrow = f'{transition.name} -> ' if transition is not None else ''
            lines.append(
                f'{prefix}{"└── " if is_last else "├── "}{arrow}{child}'
            )
            self._draw(child, f'{prefix}{"    " if is_last else "│   "}', lines)

    def __repr__(self) -> str:
        """Return an unambiguous representation of the tree.

        Returns
        -------
        str
            The node count, the number of levels and whether it is complete.
        """
        return (
            f'{type(self).__name__}(nodes={len(self._nodes)}, '
            f'levels={self.levels}, is_complete={self._is_complete!r})'
        )


def _natural_key(transition: Transition) -> tuple[tuple[int, int, str], ...]:
    """Return a sort key ordering names the way they are read.

    Splitting a name into runs of digits and runs of anything else, and
    comparing the digit runs as numbers, is what puts ``t2`` before ``t10``.
    Plain alphabetical order does not: it compares ``'2'`` with ``'1'`` and
    puts ``t10`` second.

    Package internal, shared by every tree construction so that a net drawn
    twice is drawn the same way.

    Parameters
    ----------
    transition : Transition
        The transition whose name is the key.

    Returns
    -------
    tuple
        A key comparing digit runs numerically and other runs as text. Each
        run is a triple so that numbers and text never have to be compared
        with each other.
    """
    return tuple(
        (0, int(run), '') if run.isdigit() else (1, 0, run)
        for run in re.split(r'(\d+)', transition.name)
        if run
    )


type _Step = tuple[Transition, tuple[int, ...], tuple[int, ...]]


def _read_steps(net: PetriNet) -> tuple[_Step, ...]:
    """Read what each transition takes and gives, place by place.

    These are the columns of the matrices usually written :math:`Pre` and
    :math:`Post`: for each place, the weight of the arc from it into the
    transition, and of the arc from the transition into it, or zero where
    there is no arc. A net allows at most one arc each way between a place
    and a transition, so each entry is one weight.

    Parameters
    ----------
    net : PetriNet
        Net to read.

    Returns
    -------
    tuple of (Transition, tuple of int, tuple of int)
        One triple per transition, in natural name order: the transition,
        what it takes from each place and what it gives to each place, both
        in the order of :attr:`PetriNet.marking`.
    """
    position = {place: index for index, place in enumerate(net.places)}
    steps: list[_Step] = []
    for transition in sorted(net.transitions, key=_natural_key):
        takes = [0] * len(position)
        gives = [0] * len(position)
        for arc in net.input_arcs(transition):
            takes[position[arc.place]] = arc.weight
        for arc in net.output_arcs(transition):
            gives[position[arc.place]] = arc.weight
        steps.append((transition, tuple(takes), tuple(gives)))
    return tuple(steps)


def _is_enabled(
    marking: tuple[int | Omega, ...], takes: tuple[int, ...]
) -> bool:
    """Test whether a marking holds what a transition takes.

    Parameters
    ----------
    marking : tuple of int or Omega
        The marking to test. A place holding ω holds any weight.
    takes : tuple of int
        What the transition takes from each place.

    Returns
    -------
    bool
        ``True`` if every place holds at least what is taken from it.
    """
    return all(
        tokens >= weight for tokens, weight in zip(marking, takes, strict=True)
    )


def _fire[M: tuple[int | Omega, ...]](
    marking: M, takes: tuple[int, ...], gives: tuple[int, ...]
) -> M:
    """Return the marking reached by firing an enabled transition.

    Parameters
    ----------
    marking : M
        The marking to fire from. A place holding ω still holds ω after.
    takes : tuple of int
        What the transition takes from each place.
    gives : tuple of int
        What the transition gives to each place.

    Returns
    -------
    M
        The successor marking. It has the type of ``marking``: plain counts
        stay plain counts, since what is taken and given is a plain count.
    """
    return tuple(
        tokens - taken + given
        for tokens, taken, given in zip(marking, takes, gives, strict=True)
    )


def _walk[M: tuple[int | Omega, ...]](
    net: PetriNet,
    max_levels: int | None,
    rule: Callable[[M, tuple[M, ...]], M],
) -> tuple[tuple[MarkingTreeNode[M], ...], bool]:
    """Build a marking tree, breadth first, from the initial marking of a net.

    This is the construction both trees share. A node enabling nothing is a
    ``DEADLOCK``; a node at the level limit is ``TRUNCATED``; any other node
    is expanded with one child per enabled transition, in natural name order.
    A child whose marking is already in the tree is ``OLD`` and is not
    expanded. Deadlock and truncation are decided before ``rule`` is called,
    so a node at the limit is truncated without its successors being looked
    at.

    The net is never fired. Its arcs are read once, and the walk fires
    tuples of its own, because a marking holding ω is not something
    :attr:`PetriNet.marking` can be set to.

    Parameters
    ----------
    net : PetriNet
        Net to build the tree of. Only its initial marking and its arcs are
        read.
    max_levels : int or None
        The greatest number of levels to build, the root counting as one.
        ``None`` means no limit.
    rule : callable
        What a marking just reached by a firing becomes in the tree. It is
        called with that marking and with the markings from the root to the
        node fired, both included, and returns the marking of the new child.
        It may raise, and the exception is not caught here.

    Returns
    -------
    tuple of MarkingTreeNode
        Every node, in the order it was created, so the root is first and the
        levels follow one another.
    bool
        Whether the tree is complete, that is whether the level limit left
        every node expanded.
    """
    steps = _read_steps(net)
    root: MarkingTreeNode[M] = MarkingTreeNode(net.initial_marking, 1)
    nodes = [root]
    seen = {root.marking}
    pending = deque([root])
    is_complete = True
    while pending:
        node = pending.popleft()
        enabled = [
            (transition, takes, gives)
            for transition, takes, gives in steps
            if _is_enabled(node.marking, takes)
        ]
        if not enabled:
            node._set_label(NodeLabel.DEADLOCK)
            continue
        if max_levels is not None and node.level >= max_levels:
            node._set_label(NodeLabel.TRUNCATED)
            is_complete = False
            continue
        path = tuple(ancestor.marking for ancestor in node.path_from_root())
        for transition, takes, gives in enabled:
            successor = rule(_fire(node.marking, takes, gives), path)
            child = MarkingTreeNode(
                successor, node.level + 1, node, transition
            )
            node._add_child(child)
            nodes.append(child)
            if successor in seen:
                child._set_label(NodeLabel.OLD)
            else:
                seen.add(successor)
                pending.append(child)
    return tuple(nodes), is_complete
