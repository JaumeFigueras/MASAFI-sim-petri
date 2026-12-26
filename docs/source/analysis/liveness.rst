Liveness
========

.. currentmodule:: masafi_sim_petri.analysis.reachability_graph

A system may go wrong without stopping. A net can go round for ever while part
of it has died: a machine that will never start again, a route that nothing can
take any more. *Liveness* asks about that. Whatever the net has done, can every
transition still fire?

It is the question to ask of a system that must always have a way out of the
state it is in. Not being in a deadlock is the least of it. Being live is all
of it: from any state the net can reach, every action is still possible sooner
or later.

The levels
----------

Between a transition that never fires and one that always can there is room for
more. Peterson (1981) and Murata (1989) grade a transition with the same five
levels, and :class:`~masafi_sim_petri.analysis.liveness.Liveness` names them:

``DEAD`` (L0)
   It can never fire.

``L1``
   It can fire at least once, in some firing sequence from the initial marking.

``L2``
   For any number *n*, some firing sequence fires it at least *n* times.

``L3``
   Some infinite firing sequence fires it infinitely often.

``LIVE`` (L4)
   From every reachable marking, some firing sequence fires it.

From ``L1`` upward each level includes the ones below it. A transition is given
the highest one it holds, which Murata calls being *strictly* L1, L2 or L3. The
levels compare as numbers and print as their names:

.. doctest::

   >>> from masafi_sim_petri.analysis import Liveness
   >>> Liveness.LIVE > Liveness.L3
   True
   >>> print(Liveness.L3)
   L3

A **net** is *live* when every one of its transitions is ``LIVE``. The authors
who define a single level define this one.

All of it depends on the initial marking. The same places, transitions and arcs
may be live with two tokens and dead with one.

Two senses of deadlock
~~~~~~~~~~~~~~~~~~~~~~

Peterson calls a *deadlock* a transition, or a set of them, that cannot fire.
Murata and most authors after him use the word for a *marking* in which no
transition is enabled. This library follows them: a deadlock is a marking, and
a transition that can never fire is a *dead transition*.

What the graph shows
--------------------

The definitions speak of every firing sequence, and there are infinitely many.
On a bounded net the :doc:`reachability graph <reachability_graph>` is finite,
and it holds the answer.

Group the markings that can all reach each other. These groups are the
*strongly connected components* of the graph. Inside a group the net can go
round for ever. Once it has left a group it can never come back, because the
two would then be one group. So the net moves from group to group, and never
back, until it enters one that no edge leaves: a *bottom component*. It may put
that off by going round in an earlier group, but from any marking it can reach a
bottom component, and there it stays.

The level of a transition is then read off the edges it labels:

.. list-table::
   :header-rows: 1
   :widths: 65 35

   * - The transition labels
     - Its level
   * - no edge
     - ``DEAD``
   * - an edge in every bottom component
     - ``LIVE``
   * - otherwise, an edge inside some component
     - ``L3``
   * - otherwise
     - ``L1``

An edge from a marking to itself is inside a component too: firing without
changing the marking is still firing.

``L2`` is not in the table. Suppose a transition can fire more times than the
net has markings. Then two of those firings leave from the same marking, and
what the net did between them can be repeated for ever. So on a bounded net a
transition that is L2 is also L3, and ``L2`` is never the answer. It takes an
unbounded net to tell the two apart, such as Murata's Fig. 16, on the
:doc:`coverability graph <coverability_graph>` page, where ``t2`` is L2 but not
L3.

Asking the graph
----------------

:meth:`liveness(transition: Transition) -> Liveness <ReachabilityGraph.liveness>`
   The level of ``transition``, which is the net's own object and not its name.

:meth:`is_live() -> bool <ReachabilityGraph.is_live>`
   Whether every transition of the net is ``LIVE``.

:meth:`is_deadlock_free() -> bool <ReachabilityGraph.is_deadlock_free>`
   Whether every reachable marking enables some transition.

:meth:`bottom_components() -> tuple[tuple[tuple[int, ...], ...], ...] <ReachabilityGraph.bottom_components>`
   The groups of markings the net can never leave.

The examples below are nets that Murata and Peterson draw, except the last one.
This function builds them from what each transition takes and gives, one token
on each arc:

.. doctest::

   >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
   >>> from masafi_sim_petri.analysis import ReachabilityGraph
   >>> def build(marking, transitions):
   ...     net = PetriNet()
   ...     for name, tokens in marking.items():
   ...         net.add_place(Place(name, initial_marking=tokens))
   ...     for name, (takes, gives) in transitions.items():
   ...         transition = net.add_transition(Transition(name))
   ...         for place in takes.split():
   ...             net.add_arc(Arc(net.place(place), transition))
   ...         for place in gives.split():
   ...             net.add_arc(Arc(transition, net.place(place)))
   ...     return net

And this one prints the level of every transition:

.. doctest::

   >>> def print_levels(net):
   ...     graph = ReachabilityGraph(net)
   ...     for transition in net.transitions:
   ...         print(transition, graph.liveness(transition))

A live net
~~~~~~~~~~

In Murata's Fig. 17(g) every transition is live:

.. doctest::

   >>> live = build(
   ...     {'p1': 1, 'p2': 0, 'p3': 1, 'p4': 0, 'p5': 0},
   ...     {
   ...         't1': ('p1', 'p2'),
   ...         't2': ('p2 p3', 'p1 p5'),
   ...         't3': ('p4', 'p2'),
   ...         't4': ('p2 p5', 'p3 p4'),
   ...     },
   ... )
   >>> graph = ReachabilityGraph(live)
   >>> graph.is_live()
   True
   >>> print(graph)
   (1, 0, 1, 0, 0)
       t1 -> (0, 1, 1, 0, 0)
   (0, 1, 1, 0, 0)
       t2 -> (1, 0, 0, 0, 1)
   (1, 0, 0, 0, 1)
       t1 -> (0, 1, 0, 0, 1)
   (0, 1, 0, 0, 1)
       t4 -> (0, 0, 1, 1, 0)
   (0, 0, 1, 1, 0)
       t3 -> (0, 1, 1, 0, 0)

The net leaves its initial marking for good, and enters a cycle that holds the
four transitions. So a live net need not be able to go back to where it
started. The cycle is its one bottom component:

.. doctest::

   >>> for component in graph.bottom_components():
   ...     print(component)
   ((0, 1, 1, 0, 0), (1, 0, 0, 0, 1), (0, 1, 0, 0, 1), (0, 0, 1, 1, 0))

A deadlock between two processes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Peterson's Fig. 4.6 has two processes that share two resources, ``p4`` and
``p5``. Each needs both. The first takes ``p4`` and then ``p5``, with ``t1``
and ``t2``. The second takes them in the other order, with ``t4`` and ``t5``.
``t3`` and ``t6`` give both back.

.. doctest::

   >>> sharing = build(
   ...     {'p1': 1, 'p2': 0, 'p3': 0, 'p4': 1,
   ...      'p5': 1, 'p6': 1, 'p7': 0, 'p8': 0},
   ...     {
   ...         't1': ('p1 p4', 'p2'),
   ...         't2': ('p2 p5', 'p3'),
   ...         't3': ('p3', 'p1 p4 p5'),
   ...         't4': ('p6 p5', 'p7'),
   ...         't5': ('p7 p4', 'p8'),
   ...         't6': ('p8', 'p6 p4 p5'),
   ...     },
   ... )
   >>> graph = ReachabilityGraph(sharing)
   >>> graph.deadlocks()
   ((0, 1, 0, 0, 0, 0, 1, 0),)

After ``t1`` and ``t4`` each process holds one resource and waits for the other
one. Until that happens, either of them can go round as often as wished, so
every transition is L3. But it can always happen, so none is live:

.. doctest::

   >>> print_levels(sharing)
   t1 L3
   t2 L3
   t3 L3
   t4 L3
   t5 L3
   t6 L3

This is what L3 warns about. A simulation that never took ``t1`` and ``t4`` in
a row would run for ever and show nothing wrong.

Everything fires once
~~~~~~~~~~~~~~~~~~~~~

In Murata's Fig. 15 every transition can fire, in the order ``t2``, ``t4``,
``t5``, ``t1``, ``t3``, and none can fire twice:

.. doctest::

   >>> once = build(
   ...     {'p1': 1, 'p2': 0, 'p3': 0, 'p4': 1, 'p5': 0, 'p6': 0},
   ...     {
   ...         't1': ('p1', 'p2'),
   ...         't2': ('p1', 'p5'),
   ...         't3': ('p2 p3', 'p4'),
   ...         't4': ('p4 p5', 'p3 p6'),
   ...         't5': ('p6', 'p1'),
   ...     },
   ... )
   >>> print_levels(once)
   t1 L1
   t2 L1
   t3 L1
   t4 L1
   t5 L1

The net always ends in a deadlock, and there are three. Each is a bottom
component of one marking:

.. doctest::

   >>> for component in ReachabilityGraph(once).bottom_components():
   ...     print(component)
   ((0, 1, 0, 1, 0, 0),)
   ((0, 0, 1, 0, 1, 0),)
   ((0, 0, 0, 1, 0, 0),)

Deadlock-free is not live
-------------------------

A live net never deadlocks: in every marking some transition can still fire, so
some transition is enabled. The opposite does not hold, and there are two ways
to see it.

**A transition may be dead from the start.** In Murata's Fig. 17(f) one token
goes from ``p1`` to ``p2`` or to ``p3``, and back. ``t1`` needs both places at
once:

.. doctest::

   >>> dead = build(
   ...     {'p1': 1, 'p2': 0, 'p3': 0},
   ...     {
   ...         't1': ('p2 p3', 'p1'),
   ...         't2': ('p1', 'p2'),
   ...         't3': ('p1', 'p3'),
   ...         't4': ('p2', 'p1'),
   ...         't5': ('p3', 'p1'),
   ...     },
   ... )
   >>> print_levels(dead)
   t1 DEAD
   t2 LIVE
   t3 LIVE
   t4 LIVE
   t5 LIVE
   >>> graph = ReachabilityGraph(dead)
   >>> graph.is_deadlock_free(), graph.is_live()
   (True, False)

One transition is enough: four are live, and the net is not.

**The net may be trapped.** Here the token of ``start`` goes left or right, and
then goes round on that side for ever:

.. doctest::

   >>> trapped = build(
   ...     {'start': 1, 'left1': 0, 'left2': 0, 'right1': 0, 'right2': 0},
   ...     {
   ...         't1': ('start', 'left1'),
   ...         't2': ('start', 'right1'),
   ...         't3': ('left1', 'left2'),
   ...         't4': ('left2', 'left1'),
   ...         't5': ('right1', 'right2'),
   ...         't6': ('right2', 'right1'),
   ...     },
   ... )
   >>> print_levels(trapped)
   t1 L1
   t2 L1
   t3 L3
   t4 L3
   t5 L3
   t6 L3
   >>> graph = ReachabilityGraph(trapped)
   >>> graph.is_deadlock_free(), graph.is_live()
   (True, False)

Something always fires, yet whatever the net chooses, the other side is lost.
The two bottom components show the two traps:

.. doctest::

   >>> for component in graph.bottom_components():
   ...     print(component)
   ((0, 1, 0, 0, 0), (0, 0, 1, 0, 0))
   ((0, 0, 0, 1, 0), (0, 0, 0, 0, 1))

When there is no answer
-----------------------

A truncated graph
~~~~~~~~~~~~~~~~~

A graph cut short by ``max_levels`` answers none of these questions, as it does
not answer :meth:`~ReachabilityGraph.deadlocks`. A marking left unexpanded shows
no edge, so it would look like a marking the net never leaves:

.. doctest::

   >>> ReachabilityGraph(live, max_levels=2).is_live()
   Traceback (most recent call last):
       ...
   ValueError: A truncated tree answers no query; drop max_levels

An unbounded net
~~~~~~~~~~~~~~~~

An unbounded net has no reachability graph, and its :doc:`coverability graph
<coverability_graph>` does not have these queries. ω hides what they would need
to know. Peterson (1981, Figs. 4.23 and 4.24) gives two nets with the same
coverability tree, of which one is live and the other can deadlock.

What the coverability graph does tell exactly is whether a transition can fire
at all, that is, L0 against L1:

:meth:`dead_transitions() -> tuple[Transition, ...] <.CoverabilityGraph.dead_transitions>`
   The transitions that can never fire.

Liveness of an unbounded net can be decided in theory. It is as hard as deciding
whether a marking is reachable, and no practical algorithm is known.

A net with no transitions
~~~~~~~~~~~~~~~~~~~~~~~~~

Read to the letter, "every transition is live" is true of a net that has none,
although that net is dead from the start. The question is refused instead:

.. doctest::

   >>> still = build({'p1': 1}, {})
   >>> graph = ReachabilityGraph(still)
   >>> graph.is_live()
   Traceback (most recent call last):
       ...
   ValueError: A net with no transitions has no liveness to decide

The other two questions about the net have an answer, and keep it. Its one
marking is a deadlock, and it is never left:

.. doctest::

   >>> graph.is_deadlock_free()
   False
   >>> graph.bottom_components()
   (((1,),),)

Full API
--------

The levels are in
:doc:`liveness </api/masafi_sim_petri.analysis.liveness>`, and the queries, with
their parameters and the exceptions they raise, in
:doc:`reachability_graph </api/masafi_sim_petri.analysis.reachability_graph>`.

References
----------

- J. L. Peterson, *Petri Net Theory and the Modeling of Systems*,
  Prentice-Hall, 1981, chapters 4 and 5.
- T. Murata, "Petri Nets: Properties, Analysis and Applications", *Proceedings
  of the IEEE* 77(4), 541–580, 1989.
