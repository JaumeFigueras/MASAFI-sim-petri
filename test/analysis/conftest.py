"""Nets shared by the analysis tests.

The reachability tree and the coverability tree are built from the same nets,
and on a bounded net they must agree node for node. The boundedness and
conservation tests use some of the same nets. They live here so that every
test module draws them from one place.
"""

from collections.abc import Callable

import pytest

from masafi_sim_petri.petri_net import Arc, PetriNet, Place, Transition


def _choice_net() -> PetriNet:
    """Return a net with a choice, a cycle and a dead end.

    ``t1`` moves the token to ``p2`` and ``t3`` brings it back, so that branch
    closes on a marking already seen. ``t2`` moves it to ``p3``, where nothing
    is enabled.

    Returns
    -------
    PetriNet
        A net with three places, three transitions and six arcs.
    """
    net = PetriNet()
    p1 = net.add_place(Place('p1', initial_marking=1))
    p2 = net.add_place(Place('p2'))
    p3 = net.add_place(Place('p3'))
    t1 = net.add_transition(Transition('t1'))
    t2 = net.add_transition(Transition('t2'))
    t3 = net.add_transition(Transition('t3'))
    net.add_arc(Arc(p1, t1))
    net.add_arc(Arc(t1, p2))
    net.add_arc(Arc(p1, t2))
    net.add_arc(Arc(t2, p3))
    net.add_arc(Arc(p2, t3))
    net.add_arc(Arc(t3, p1))
    return net


def _cycle_net() -> PetriNet:
    """Return a net in which one token goes round a cycle for ever.

    The net is ``idle -> t1 -> busy -> t2 -> idle``, with one token in
    ``idle``. Every transition takes one token and gives one back, so the
    net is safe: the token is in exactly one of the two places. Nothing ever
    dies, and the tree ends on a single old node.

    Returns
    -------
    PetriNet
        A net with two places, two transitions and four arcs.
    """
    net = PetriNet()
    idle = net.add_place(Place('idle', initial_marking=1))
    busy = net.add_place(Place('busy'))
    t1 = net.add_transition(Transition('t1'))
    t2 = net.add_transition(Transition('t2'))
    net.add_arc(Arc(idle, t1))
    net.add_arc(Arc(t1, busy))
    net.add_arc(Arc(busy, t2))
    net.add_arc(Arc(t2, idle))
    return net


def _weighted_net() -> PetriNet:
    """Return a net whose arcs carry weights 2 and 3.

    ``t1`` takes two tokens from ``p1`` and puts three in ``p2``; ``t2`` takes
    the three back and returns one. Read with every weight as one, the net
    would fire in a different order and die somewhere else, so a construction
    that ignores the weights draws a different tree.

    The tree is a single branch, ``(3, 0)``, ``(1, 3)``, ``(2, 0)``,
    ``(0, 3)``, and dies at ``(1, 0)``.

    Returns
    -------
    PetriNet
        A net with two places, two transitions and four arcs.
    """
    net = PetriNet()
    p1 = net.add_place(Place('p1', initial_marking=3))
    p2 = net.add_place(Place('p2'))
    t1 = net.add_transition(Transition('t1'))
    t2 = net.add_transition(Transition('t2'))
    net.add_arc(Arc(p1, t1, weight=2))
    net.add_arc(Arc(t1, p2, weight=3))
    net.add_arc(Arc(p2, t2, weight=3))
    net.add_arc(Arc(t2, p1))
    return net


def _dead_root_net() -> PetriNet:
    """Return a net that cannot fire at all.

    Returns
    -------
    PetriNet
        A net with one marked place and no transitions.
    """
    net = PetriNet()
    net.add_place(Place('p1', initial_marking=1))
    return net


def _old_beats_deadlock_net() -> PetriNet:
    """Return a net reaching the same dead marking down two branches.

    Both ``t1`` and ``t2`` empty the only place. The first occurrence of the
    dead marking is a deadlock, the second is old.

    Returns
    -------
    PetriNet
        A net with one place, two transitions and two arcs.
    """
    net = PetriNet()
    p1 = net.add_place(Place('p1', initial_marking=1))
    t1 = net.add_transition(Transition('t1'))
    t2 = net.add_transition(Transition('t2'))
    net.add_arc(Arc(p1, t1))
    net.add_arc(Arc(p1, t2))
    return net


def _old_across_branches_net() -> PetriNet:
    """Return a net reaching one marking on two different branches.

    ``t1`` reaches ``(0, 1, 0)`` directly and ``t2`` then ``t3`` reach it by
    way of ``p3``. The second occurrence is old although it is not on the
    path of the first, because old is decided against the whole tree.

    Returns
    -------
    PetriNet
        A net with three places, three transitions and six arcs.
    """
    net = PetriNet()
    p1 = net.add_place(Place('p1', initial_marking=1))
    p2 = net.add_place(Place('p2'))
    p3 = net.add_place(Place('p3'))
    t1 = net.add_transition(Transition('t1'))
    t2 = net.add_transition(Transition('t2'))
    t3 = net.add_transition(Transition('t3'))
    net.add_arc(Arc(p1, t1))
    net.add_arc(Arc(t1, p2))
    net.add_arc(Arc(p1, t2))
    net.add_arc(Arc(t2, p3))
    net.add_arc(Arc(p3, t3))
    net.add_arc(Arc(t3, p2))
    return net


def _dead_transition_net() -> PetriNet:
    """Return a net with a transition that can never fire.

    ``t1`` moves the token of ``p1`` to ``p2``. ``t2`` would take two tokens
    from ``p2`` back to ``p1``, but ``p2`` never holds more than one, so
    ``t2`` never fires and the net dies at ``(0, 1)``.

    Returns
    -------
    PetriNet
        A net with two places, two transitions and four arcs.
    """
    net = PetriNet()
    p1 = net.add_place(Place('p1', initial_marking=1))
    p2 = net.add_place(Place('p2'))
    t1 = net.add_transition(Transition('t1'))
    t2 = net.add_transition(Transition('t2'))
    net.add_arc(Arc(p1, t1))
    net.add_arc(Arc(t1, p2))
    net.add_arc(Arc(p2, t2, weight=2))
    net.add_arc(Arc(t2, p1))
    return net


_BOUNDED_NETS: dict[str, Callable[[], PetriNet]] = {
    'choice': _choice_net,
    'cycle': _cycle_net,
    'weights': _weighted_net,
    'dead-root': _dead_root_net,
    'old-beats-deadlock': _old_beats_deadlock_net,
    'old-across-branches': _old_across_branches_net,
    'dead-transition': _dead_transition_net,
}


@pytest.fixture
def choice_net() -> PetriNet:
    """Return a net with a choice, a cycle and a dead end.

    Returns
    -------
    PetriNet
        The net described in :func:`_choice_net`.
    """
    return _choice_net()


@pytest.fixture
def cycle_net() -> PetriNet:
    """Return a net in which one token goes round a cycle for ever.

    Returns
    -------
    PetriNet
        The net described in :func:`_cycle_net`.
    """
    return _cycle_net()


@pytest.fixture
def dead_transition_net() -> PetriNet:
    """Return a net with a transition that can never fire.

    Returns
    -------
    PetriNet
        The net described in :func:`_dead_transition_net`.
    """
    return _dead_transition_net()


@pytest.fixture
def dead_root_net() -> PetriNet:
    """Return a net that cannot fire at all.

    Returns
    -------
    PetriNet
        The net described in :func:`_dead_root_net`.
    """
    return _dead_root_net()


@pytest.fixture
def old_beats_deadlock_net() -> PetriNet:
    """Return a net reaching the same dead marking down two branches.

    Returns
    -------
    PetriNet
        The net described in :func:`_old_beats_deadlock_net`.
    """
    return _old_beats_deadlock_net()


@pytest.fixture
def old_across_branches_net() -> PetriNet:
    """Return a net reaching one marking on two different branches.

    Returns
    -------
    PetriNet
        The net described in :func:`_old_across_branches_net`.
    """
    return _old_across_branches_net()


@pytest.fixture
def unbounded_net() -> PetriNet:
    """Return a net whose ``buffer`` place grows without limit.

    ``produce`` borrows the token of ``running`` and gives it back, so it is
    enabled for ever, and every firing adds one token to ``buffer``.

    Returns
    -------
    PetriNet
        A net with two places, one transition and three arcs.
    """
    net = PetriNet()
    running = net.add_place(Place('running', initial_marking=1))
    buffer = net.add_place(Place('buffer'))
    produce = net.add_transition(Transition('produce'))
    net.add_arc(Arc(running, produce))
    net.add_arc(Arc(produce, running))
    net.add_arc(Arc(produce, buffer))
    return net


@pytest.fixture(params=list(_BOUNDED_NETS.values()), ids=list(_BOUNDED_NETS))
def bounded_net(request: pytest.FixtureRequest) -> PetriNet:
    """Return each bounded net in turn.

    A test using this fixture runs once per net. Between them the nets cover
    every way a branch of a complete tree can end: old on its own path, old
    across branches, a dead end, a dead root, and old beating deadlock. One
    of them carries arc weights, and one has a transition that never fires.

    Parameters
    ----------
    request : pytest.FixtureRequest
        Carries the function that builds the net.

    Returns
    -------
    PetriNet
        A fresh net, so a test may fire it without affecting the next one.
    """
    return request.param()
