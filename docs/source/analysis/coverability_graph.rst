The coverability graph
======================

.. currentmodule:: masafi_sim_petri.analysis.coverability_graph

The coverability graph is to the :doc:`coverability tree <coverability_tree>`
what the :doc:`reachability graph <reachability_graph>` is to the reachability
tree: the same exploration, with each marking once. Every old node of the tree
is united with the node where its marking first appeared, and the edge into it
points back there. How to read a graph, what it holds and how a truncated one
behaves are all as on the reachability graph page. This page covers what ω
changes.

Building the graph
------------------

:class:`CoverabilityGraph(tree_or_net: CoverabilityTree | PetriNet, /, max_levels: int | None = None) <CoverabilityGraph>`
   The coverability graph of a tree already built, or of a net. Given a net,
   the graph first builds the tree with ``max_levels``, then folds it. Given a
   tree, ``max_levels`` keeps its default.

Every coverability tree is finite, so every net has a coverability graph,
bounded or not, and there is no ``refuse_unbounded``. A
:class:`~masafi_sim_petri.analysis.reachability_tree.ReachabilityTree` is
refused with :exc:`TypeError`: folded, it is the reachability graph.

Murata (1989) draws the net of his Fig. 16, its coverability tree in Fig. 18(a)
and its coverability graph in Fig. 18(b). The library draws both:

.. doctest::

   >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
   >>> from masafi_sim_petri.analysis import (
   ...     CoverabilityGraph,
   ...     CoverabilityTree,
   ...     NodeLabel,
   ...     ReachabilityGraph,
   ... )
   >>> net = PetriNet()
   >>> p1 = net.add_place(Place('p1', initial_marking=1))
   >>> p2 = net.add_place(Place('p2'))
   >>> p3 = net.add_place(Place('p3'))
   >>> t0, t1, t2, t3 = [
   ...     net.add_transition(Transition(f't{i}')) for i in range(4)
   ... ]
   >>> for arc in (Arc(p1, t0), Arc(p3, t0),
   ...             Arc(p1, t1), Arc(t1, p3),
   ...             Arc(p2, t2), Arc(p3, t2), Arc(t2, p3),
   ...             Arc(p1, t3), Arc(t3, p1), Arc(t3, p2)):
   ...     _ = net.add_arc(arc)
   >>> tree = CoverabilityTree(net)
   >>> print(tree)
   (1, 0, 0)
   ├── t1 -> (0, 0, 1) [deadlock]
   └── t3 -> (1, ω, 0)
       ├── t1 -> (0, ω, 1)
       │   └── t2 -> (0, ω, 1) [old]
       └── t3 -> (1, ω, 0) [old]
   >>> graph = CoverabilityGraph(tree)
   >>> print(graph)
   (1, 0, 0)
       t1 -> (0, 0, 1)
       t3 -> (1, ω, 0)
   (0, 0, 1) [deadlock]
   (1, ω, 0)
       t1 -> (0, ω, 1)
       t3 -> (1, ω, 0)
   (0, ω, 1)
       t2 -> (0, ω, 1)

The tree holds :math:`(1, \omega, 0)` and :math:`(0, \omega, 1)` twice each,
the second time as old. In the graph each appears once, and the two old nodes
have become the self-loops by ``t3`` and by ``t2``.

On a bounded net no ω appears, the two trees are the same node for node, and so
are the two graphs. Here is the net with a choice from the reachability graph
page:

.. doctest::

   >>> choice = PetriNet()
   >>> q1 = choice.add_place(Place('p1', initial_marking=1))
   >>> q2 = choice.add_place(Place('p2'))
   >>> q3 = choice.add_place(Place('p3'))
   >>> u1 = choice.add_transition(Transition('t1'))
   >>> u2 = choice.add_transition(Transition('t2'))
   >>> u3 = choice.add_transition(Transition('t3'))
   >>> for arc in (Arc(q1, u1), Arc(u1, q2), Arc(q1, u2), Arc(u2, q3),
   ...             Arc(q2, u3), Arc(u3, q1)):
   ...     _ = choice.add_arc(arc)
   >>> str(CoverabilityGraph(choice)) == str(ReachabilityGraph(choice))
   True

Reading a graph with ω
----------------------

A graph with ω is read with three cautions, and all three come from ω standing
for as many tokens as wanted.

**An edge into ω is not a single firing.** The edge
:math:`(1, 0, 0) \xrightarrow{t_3} (1, \omega, 0)` does not mean that ``t3``
fired once. Fired once, ``t3`` reaches :math:`(1, 1, 0)`, which is not a
marking of the graph. The edge means ``t3`` fired as often as wanted, and
:math:`(1, 1, 0)` is one of the markings :math:`(1, \omega, 0)` covers:

.. doctest::

   >>> net.fire(t3)
   >>> net.marking
   (1, 1, 0)
   >>> net.marking in graph.markings(), graph.is_coverable(net.marking)
   (False, True)

The paths of the tree carry the same caution, as
:doc:`coverability_tree` explains in *What the tree does not show*.

**A marking holding ω is many markings.** So a dead marking can hide under one
that is not dead, and the graph has no ``deadlocks()``: an empty answer could
be wrong. The dead ends the graph does show are real, and
:meth:`~.MarkingGraph.markings_labelled` gives them:

.. doctest::

   >>> graph.markings_labelled(NodeLabel.DEADLOCK)
   ((0, 0, 1),)

**The graph depends on the order of exploration.** Which places become ω
depends on the path by which a marking is first reached, and which path comes
first depends on the order in which the tree explores. In this net ``t1`` takes
the token of ``p2``, ``t2`` moves the token of ``p3`` to ``p1``, and ``t3``
keeps the token of ``p1`` and adds one to ``p3``:

.. doctest::

   >>> pump = PetriNet()
   >>> r1 = pump.add_place(Place('p1'))
   >>> r2 = pump.add_place(Place('p2', initial_marking=1))
   >>> r3 = pump.add_place(Place('p3', initial_marking=1))
   >>> v1 = pump.add_transition(Transition('t1'))
   >>> v2 = pump.add_transition(Transition('t2'))
   >>> v3 = pump.add_transition(Transition('t3'))
   >>> for arc in (Arc(r2, v1), Arc(r3, v2), Arc(v2, r1),
   ...             Arc(r1, v3), Arc(v3, r1), Arc(v3, r3)):
   ...     _ = pump.add_arc(arc)
   >>> before = CoverabilityGraph(pump)

The tree first reaches :math:`(1, 0, 0)` by ``t1`` and then ``t2``, through
:math:`(0, 0, 1)`. Firing ``t3`` there gives :math:`(1, 0, 1)`, which covers
two markings on its path: :math:`(0, 0, 1)`, with more tokens in ``p1``, and
:math:`(1, 0, 0)`, with more in ``p3``. Both places become ω. Swap the names of
``t1`` and ``t2``, and the tree first reaches :math:`(1, 0, 0)` the other way,
through :math:`(1, 1, 0)`. On that path :math:`(1, 0, 1)` covers only
:math:`(1, 0, 0)`, and only ``p3`` becomes ω:

.. doctest::

   >>> pump.rename_transition(v1, 'swap')
   >>> pump.rename_transition(v2, 't1')
   >>> pump.rename_transition(v1, 't2')
   >>> after = CoverabilityGraph(pump)
   >>> len(before), len(after)
   (6, 7)
   >>> set(after.markings()) - set(before.markings())
   {(1, 0, ω)}

The library's order is fixed, as the tree's is: breadth first, and from each
marking in natural name order of the transitions. The same net with the same
names always gives the same graph. What the graph answers does not depend on
the order at all, since it is a fact about the net:

.. doctest::

   >>> before.bounds() == after.bounds()
   True

What the graph answers
----------------------

A complete coverability graph answers the four questions its tree answers. It
asks the tree, so each answer is the tree's, from one implementation, and why
each is exact is explained under *What the tree answers* in
:doc:`coverability_tree`.

:meth:`is_bounded() -> bool <CoverabilityGraph.is_bounded>`
   Does some bound hold every place? ``False`` exactly when ω appears.

:meth:`bounds() -> tuple[int | Omega, ...] <CoverabilityGraph.bounds>`
   How many tokens can each place hold? ω for a place that grows without
   limit, and the largest count it shows for any other.

:meth:`is_coverable(marking: tuple[int, ...]) -> bool <CoverabilityGraph.is_coverable>`
   Can the net reach a marking with at least the counts of ``marking`` in
   every place? ``marking`` has one count per place, in place order.

:meth:`dead_transitions() -> tuple[Transition, ...] <CoverabilityGraph.dead_transitions>`
   Which transitions can never fire? Those that label no edge, in natural name
   order.

In Murata's net, ``p2`` is pumped, ``p1`` and ``p3`` are never marked together,
and so ``t0``, which needs both, never fires:

.. doctest::

   >>> graph.is_bounded()
   False
   >>> graph.bounds()
   (1, ω, 1)
   >>> graph.is_coverable((0, 5, 1)), graph.is_coverable((1, 0, 1))
   (True, False)
   >>> graph.dead_transitions()
   (Transition(name='t0'),)

A graph cut short by ``max_levels`` answers none of them, even when ω already
shows and ``False`` would be a sound answer to
:meth:`~CoverabilityGraph.is_bounded`. Cut at two levels, Murata's graph shows
:math:`(1, \omega, 0)`, and still refuses:

.. doctest::

   >>> cut = CoverabilityGraph(net, max_levels=2)
   >>> print(cut)
   (1, 0, 0)
       t1 -> (0, 0, 1)
       t3 -> (1, ω, 0)
   (0, 0, 1) [deadlock]
   (1, ω, 0) [truncated]
   >>> cut.is_bounded()
   Traceback (most recent call last):
       ...
   ValueError: A truncated tree answers no query; drop max_levels

The graph starts from :math:`M_0`, so the firing of ``t3`` above does not
matter.

Full API
--------

Every class and method, with its parameters and the exceptions it raises, is in
the API reference: the construction and the four queries in
:doc:`coverability_graph </api/masafi_sim_petri.analysis.coverability_graph>`,
the edge, the folding and what every graph holds in
:doc:`marking_graph </api/masafi_sim_petri.analysis.marking_graph>`.
