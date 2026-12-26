"""Nets shared by the analysis tests.

The reachability tree and the coverability tree are built from the same nets,
and on a bounded net they must agree node for node. The boundedness and
conservation tests use some of the same nets. The nets whose coverability tree
needs ω, Murata's among them, are shared by the coverability tree and the
coverability graph. The liveness tests add the nets Murata and Peterson give
liveness answers for. They all live here so that every test module draws them
from one place.
"""

from collections.abc import Callable

import pytest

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


def _murata_fig15_net() -> PetriNet:
    """Return the net of Murata (1989), Fig. 15: each transition fires once.

    ``t2`` moves the token of ``p1`` to ``p5``; ``t4`` takes it with the
    token of ``p4`` and gives ``p3`` and ``p6``; ``t5`` puts a token back in
    ``p1``; ``t1`` moves it to ``p2``, and ``t3`` takes it with the token of
    ``p3`` into ``p4``. Murata calls the net strictly L1-live: every
    transition can fire once, in the order ``t2, t4, t5, t1, t3``, and none
    can fire twice. Firing ``t1`` first kills the net at once. The net is
    safe, with 8 reachable markings, 3 of them dead.

    Returns
    -------
    PetriNet
        Six places and five transitions, from ``(1, 0, 0, 1, 0, 0)``.
    """
    return _make_net(
        {'p1': 1, 'p2': 0, 'p3': 0, 'p4': 1, 'p5': 0, 'p6': 0},
        {
            't1': ({'p1': 1}, {'p2': 1}),
            't2': ({'p1': 1}, {'p5': 1}),
            't3': ({'p2': 1, 'p3': 1}, {'p4': 1}),
            't4': ({'p4': 1, 'p5': 1}, {'p3': 1, 'p6': 1}),
            't5': ({'p6': 1}, {'p1': 1}),
        },
    )


def _murata_fig17d_net() -> PetriNet:
    """Return the net of Murata (1989), Fig. 17(d), where nothing is live.

    A token goes round ``p1`` and ``p2``, by ``t2`` and back by ``t1``,
    until ``t3`` takes it from ``p2``, with the token of ``p3``, into
    ``p4``. ``t4`` then returns one token to ``p3``, and the net dies at
    ``(0, 0, 1, 0)``. So ``t1`` and ``t2`` can fire as often as wished
    before that (L3), and ``t3`` and ``t4`` only once (L1). 4 reachable
    markings, 1 of them dead.

    Returns
    -------
    PetriNet
        Four places and four transitions, from ``(1, 0, 1, 0)``.
    """
    return _make_net(
        {'p1': 1, 'p2': 0, 'p3': 1, 'p4': 0},
        {
            't1': ({'p2': 1}, {'p1': 1}),
            't2': ({'p1': 1}, {'p2': 1}),
            't3': ({'p2': 1, 'p3': 1}, {'p4': 1}),
            't4': ({'p4': 1}, {'p3': 1}),
        },
    )


def _murata_fig17f_net() -> PetriNet:
    """Return the net of Murata (1989), Fig. 17(f), with a dead transition.

    The one token leaves ``p1`` by ``t2`` into ``p2`` or by ``t3`` into
    ``p3``, and comes back by ``t4`` or ``t5``. ``t1`` needs ``p2`` and
    ``p3`` together, which one token never gives, so ``t1`` is dead while
    the other four are live, and the net never deadlocks. 3 reachable
    markings.

    Returns
    -------
    PetriNet
        Three places and five transitions, from ``(1, 0, 0)``.
    """
    return _make_net(
        {'p1': 1, 'p2': 0, 'p3': 0},
        {
            't1': ({'p2': 1, 'p3': 1}, {'p1': 1}),
            't2': ({'p1': 1}, {'p2': 1}),
            't3': ({'p1': 1}, {'p3': 1}),
            't4': ({'p2': 1}, {'p1': 1}),
            't5': ({'p3': 1}, {'p1': 1}),
        },
    )


def _murata_fig17g_net() -> PetriNet:
    """Return the net of Murata (1989), Fig. 17(g), a live net.

    ``t1`` moves the token of ``p1`` to ``p2``, which leads into a cycle of
    four markings: ``t2`` sends the token on to ``p1`` and ``p5`` with the
    token of ``p3``, ``t1`` moves it to ``p2`` again, ``t4`` takes it with
    ``p5`` into ``p3`` and ``p4``, and ``t3`` brings it back to ``p2``.
    Every transition is on that cycle, so every one is live, but the initial
    marking is never seen again. 5 reachable markings.

    Returns
    -------
    PetriNet
        Five places and four transitions, from ``(1, 0, 1, 0, 0)``.
    """
    return _make_net(
        {'p1': 1, 'p2': 0, 'p3': 1, 'p4': 0, 'p5': 0},
        {
            't1': ({'p1': 1}, {'p2': 1}),
            't2': ({'p2': 1, 'p3': 1}, {'p1': 1, 'p5': 1}),
            't3': ({'p4': 1}, {'p2': 1}),
            't4': ({'p2': 1, 'p5': 1}, {'p3': 1, 'p4': 1}),
        },
    )


def _peterson_fig4_6_net() -> PetriNet:
    """Return Peterson (1981), Fig. 4.6: two processes, two resources.

    ``p4`` and ``p5`` are the two resources, one token each. The first
    process, in ``p1``, ``p2`` and ``p3``, takes ``p4`` with ``t1``, then
    ``p5`` with ``t2``, and gives both back with ``t3``. The second, in
    ``p6``, ``p7`` and ``p8``, takes them in the other order, ``p5`` with
    ``t4`` and ``p4`` with ``t5``, and gives them back with ``t6``. After
    ``t1`` then ``t4`` each holds one resource and waits for the other: the
    one deadlock. Until then either process can go round as often as
    wished, so every transition is L3 and none is live. 6 reachable
    markings.

    Returns
    -------
    PetriNet
        Eight places and six transitions, from
        ``(1, 0, 0, 1, 1, 1, 0, 0)``.
    """
    return _make_net(
        {f'p{i}': int(i in (1, 4, 5, 6)) for i in range(1, 9)},
        {
            't1': ({'p1': 1, 'p4': 1}, {'p2': 1}),
            't2': ({'p2': 1, 'p5': 1}, {'p3': 1}),
            't3': ({'p3': 1}, {'p1': 1, 'p4': 1, 'p5': 1}),
            't4': ({'p6': 1, 'p5': 1}, {'p7': 1}),
            't5': ({'p7': 1, 'p4': 1}, {'p8': 1}),
            't6': ({'p8': 1}, {'p6': 1, 'p4': 1, 'p5': 1}),
        },
    )


def _two_cycles_net() -> PetriNet:
    """Return a net that ends in one of two cycles, never deadlocking.

    The token of ``start`` goes by ``t1`` into the cycle of ``left1`` and
    ``left2`` (``t3`` there, ``t4`` back), or by ``t2`` into the cycle of
    ``right1`` and ``right2`` (``t5`` and ``t6``), and never leaves it. The
    net never deadlocks, yet it is not live: ``t1`` and ``t2`` fire at most
    once, and the transitions of the cycle not chosen never fire again. 5
    reachable markings, ending in two cycles.

    Returns
    -------
    PetriNet
        Five places and six transitions, from ``(1, 0, 0, 0, 0)``.
    """
    return _make_net(
        {'start': 1, 'left1': 0, 'left2': 0, 'right1': 0, 'right2': 0},
        {
            't1': ({'start': 1}, {'left1': 1}),
            't2': ({'start': 1}, {'right1': 1}),
            't3': ({'left1': 1}, {'left2': 1}),
            't4': ({'left2': 1}, {'left1': 1}),
            't5': ({'right1': 1}, {'right2': 1}),
            't6': ({'right2': 1}, {'right1': 1}),
        },
    )


_BOUNDED_NETS: dict[str, Callable[[], PetriNet]] = {
    'choice': _choice_net,
    'cycle': _cycle_net,
    'weights': _weighted_net,
    'dead-root': _dead_root_net,
    'old-beats-deadlock': _old_beats_deadlock_net,
    'old-across-branches': _old_across_branches_net,
    'dead-transition': _dead_transition_net,
    'murata-15': _murata_fig15_net,
    'murata-17d': _murata_fig17d_net,
    'murata-17f': _murata_fig17f_net,
    'murata-17g': _murata_fig17g_net,
    'peterson-4-6': _peterson_fig4_6_net,
    'two-cycles': _two_cycles_net,
}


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
    together, which never happens, so it never fires. Murata draws its
    coverability tree in Fig. 18(a) and its coverability graph in Fig. 18(b).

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
def murata_fig15_net() -> PetriNet:
    """Return the net of Murata (1989), Fig. 15, which dies in three ways.

    Returns
    -------
    PetriNet
        The net described in :func:`_murata_fig15_net`.
    """
    return _murata_fig15_net()


@pytest.fixture
def murata_fig17d_net() -> PetriNet:
    """Return the net of Murata (1989), Fig. 17(d), where nothing is live.

    Returns
    -------
    PetriNet
        The net described in :func:`_murata_fig17d_net`.
    """
    return _murata_fig17d_net()


@pytest.fixture
def murata_fig17f_net() -> PetriNet:
    """Return the net of Murata (1989), Fig. 17(f), with a dead transition.

    Returns
    -------
    PetriNet
        The net described in :func:`_murata_fig17f_net`.
    """
    return _murata_fig17f_net()


@pytest.fixture
def murata_fig17g_net() -> PetriNet:
    """Return the live net of Murata (1989), Fig. 17(g).

    Returns
    -------
    PetriNet
        The net described in :func:`_murata_fig17g_net`.
    """
    return _murata_fig17g_net()


@pytest.fixture
def peterson_fig4_6_net() -> PetriNet:
    """Return Peterson (1981), Fig. 4.6: two processes, two resources.

    Returns
    -------
    PetriNet
        The net described in :func:`_peterson_fig4_6_net`.
    """
    return _peterson_fig4_6_net()


@pytest.fixture
def two_cycles_net() -> PetriNet:
    """Return a net that ends in one of two cycles.

    Returns
    -------
    PetriNet
        The net described in :func:`_two_cycles_net`.
    """
    return _two_cycles_net()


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

    Six more are the nets the liveness literature gives answers for, Murata's
    Figs. 15, 17(d), 17(f) and 17(g) and Peterson's Fig. 4.6, and one that
    ends in either of two cycles. Between them they show every liveness level
    a bounded net can have, deadlocks reached after a cycle, and an initial
    marking never seen again.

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


@pytest.fixture(
    params=[net for net in _BOUNDED_NETS.values() if net().transitions],
    ids=[name for name, net in _BOUNDED_NETS.items() if net().transitions],
)
def bounded_net_that_can_be_live(request: pytest.FixtureRequest) -> PetriNet:
    """Return each bounded net that has transitions, in turn.

    A net is live when all its transitions are, so a net without any has no
    liveness to decide. This leaves the dead root out of ``bounded_net``.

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


@pytest.fixture
def drain_net() -> PetriNet:
    """Return a net whose one transition turns a token of ``a`` into three.

    Returns
    -------
    PetriNet
        The net described in :func:`_drain_net`.
    """
    return _drain_net()


@pytest.fixture
def textbook_net() -> PetriNet:
    """Return the net of the example in Jaume's textbook.

    Returns
    -------
    PetriNet
        The net described in :func:`_textbook_net`.
    """
    return _textbook_net()


@pytest.fixture
def hidden_deadlock_net() -> PetriNet:
    """Return the textbook net with ``t2`` taking two tokens from ``p2``.

    Returns
    -------
    PetriNet
        The net described in :func:`_hidden_deadlock_net`.
    """
    return _hidden_deadlock_net()


@pytest.fixture
def only_grown_net() -> PetriNet:
    """Return a net where one place grows and two keep their token.

    Returns
    -------
    PetriNet
        The net described in :func:`_only_grown_net`.
    """
    return _only_grown_net()


@pytest.fixture
def two_ancestors_net() -> PetriNet:
    """Return a net whose marking after ``t1, t2`` covers two ancestors.

    Returns
    -------
    PetriNet
        The net described in :func:`_two_ancestors_net`.
    """
    return _two_ancestors_net()


@pytest.fixture
def single_pass_net() -> PetriNet:
    """Return a net where a second comparison would add another ω.

    Returns
    -------
    PetriNet
        The net described in :func:`_single_pass_net`.
    """
    return _single_pass_net()


@pytest.fixture
def dead_end_with_omega_net() -> PetriNet:
    """Return a net with a dead end before and after ``p2`` becomes ω.

    Returns
    -------
    PetriNet
        The net described in :func:`_dead_end_with_omega_net`.
    """
    return _dead_end_with_omega_net()


@pytest.fixture
def pump_twice_net() -> PetriNet:
    """Return a net whose dead end needs ``t1`` to fire twice first.

    Returns
    -------
    PetriNet
        The net described in :func:`_pump_twice_net`.
    """
    return _pump_twice_net()


@pytest.fixture
def murata_net() -> PetriNet:
    """Return the net of Murata (1989), Fig. 16.

    Returns
    -------
    PetriNet
        The net described in :func:`_murata_net`.
    """
    return _murata_net()


@pytest.fixture
def make_pump_net() -> Callable[[int], PetriNet]:
    """Return the function that builds a pump of a given weight.

    Returns
    -------
    callable
        :func:`_pump_net`, which takes the weight of the arc into ``p2``.
    """
    return _pump_net


@pytest.fixture
def make_net() -> Callable[
    [_Weights, dict[str, tuple[_Weights, _Weights]]], PetriNet
]:
    """Return the function that builds a net from what it takes and gives.

    Returns
    -------
    callable
        :func:`_make_net`, for a test that needs a net of its own.
    """
    return _make_net


@pytest.fixture(
    params=list(_ACCELERATING_NETS.values()), ids=list(_ACCELERATING_NETS)
)
def accelerating_net(request: pytest.FixtureRequest) -> PetriNet:
    """Return each net whose coverability tree needs ω, in turn.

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
