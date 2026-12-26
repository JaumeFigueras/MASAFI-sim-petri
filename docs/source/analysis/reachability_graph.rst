The reachability graph
======================

.. currentmodule:: masafi_sim_petri.analysis.reachability_graph

The :doc:`reachability tree <reachability_tree>` shows a marking once for every
firing sequence that reaches it. The reachability graph shows it once. It is
the same exploration drawn another way: one node per marking, and one edge per
firing from one marking to another. Some people read a net more easily from the
tree, where every path is spelled out, and some from the graph, where every
state appears once and the cycles close. The library gives both.

The graph is not a new algorithm. It is the tree expressed as a graph: every
old node of the tree is united with the node where its marking first appeared.

The graph exists to be drawn. The library hands over what a drawing needs: the
markings, the edges, and what is special about a marking. The layout, the
positions and the colours belong to the application that draws it, as they do
for a net (:doc:`/io/pnml`).

From the tree to the graph
--------------------------

Take the net with a choice from the reachability tree page: the token in
``p1`` goes to ``p2``, from where ``t3`` brings it back, or to ``p3``, where
nothing is enabled.

.. doctest::

   >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
   >>> from masafi_sim_petri.analysis import (
   ...     NodeLabel,
   ...     ReachabilityGraph,
   ...     ReachabilityTree,
   ... )
   >>> net = PetriNet()
   >>> p1 = net.add_place(Place('p1', initial_marking=1))
   >>> p2 = net.add_place(Place('p2'))
   >>> p3 = net.add_place(Place('p3'))
   >>> t1 = net.add_transition(Transition('t1'))
   >>> t2 = net.add_transition(Transition('t2'))
   >>> t3 = net.add_transition(Transition('t3'))
   >>> for arc in (Arc(p1, t1), Arc(t1, p2), Arc(p1, t2), Arc(t2, p3),
   ...             Arc(p2, t3), Arc(t3, p1)):
   ...     _ = net.add_arc(arc)
   >>> tree = ReachabilityTree(net)
   >>> print(tree)
   (1, 0, 0)
   ├── t1 -> (0, 1, 0)
   │   └── t3 -> (1, 0, 0) [old]
   └── t2 -> (0, 0, 1) [deadlock]
   >>> graph = ReachabilityGraph(tree)
   >>> print(graph)
   (1, 0, 0)
       t1 -> (0, 1, 0)
       t2 -> (0, 0, 1)
   (0, 1, 0)
       t3 -> (1, 0, 0)
   (0, 0, 1) [deadlock]

The graph is made in one pass over the nodes of the tree, in the order the tree
created them:

- every node that is not old gives a marking, so the markings come in the
  order the tree found them, the initial marking first;
- every node but the root gives the edge from its parent's marking to its own.
  The edge into the old node :math:`(1, 0, 0)` now points back at the initial
  marking, and that closes the cycle ``t1``, ``t3``, which the tree could only
  mark as old.

Nothing is recomputed and nothing is lost: the graph has one marking per
distinct marking of the tree, and one edge fewer than the tree has nodes.

.. doctest::

   >>> len(tree), len(graph), len(graph.edges())
   (4, 3, 3)

This works because the tree decides *old* against the whole tree, not only
against the path back to the root (see :ref:`two-conventions`). Each marking
is then expanded at exactly one node, and the edges leaving it in the graph are
the children of that node.

``print(graph)`` writes one block per marking, in the order found. Under each
marking come its outgoing edges, indented, as ``t1 -> (0, 1, 0)``. A marking
that is a deadlock, or that was cut off by a level limit, carries the label
after it, ``[deadlock]`` or ``[truncated]``. No marking is ever old: every old
node of the tree has become an edge.

Building a graph
----------------

:class:`ReachabilityGraph(tree_or_net: ReachabilityTree | PetriNet, /, refuse_unbounded: bool = True, max_levels: int | None = None) <ReachabilityGraph>`
   The reachability graph of a tree already built, or of a net. Given a net,
   the graph first builds the tree with ``refuse_unbounded`` and
   ``max_levels``, then folds it.

So ``ReachabilityGraph(net, max_levels=3)`` is
``ReachabilityGraph(ReachabilityTree(net, max_levels=3))``. Building from the
tree is for when the tree is wanted too, for instance to show both:

.. doctest::

   >>> str(ReachabilityGraph(net)) == str(graph)
   True

The first parameter is given by position only, because it is either a tree or
a net, and neither name would fit both. With a tree, ``refuse_unbounded`` and
``max_levels`` keep their defaults: they say how to build a tree, and this one
is built already, so another value is refused rather than ignored.

.. doctest::

   >>> ReachabilityGraph(tree, max_levels=3)
   Traceback (most recent call last):
       ...
   ValueError: max_levels and refuse_unbounded build a tree, and this tree is built already

A :class:`~masafi_sim_petri.analysis.coverability_tree.CoverabilityTree` is
refused with :exc:`TypeError`: its markings may hold ω, and folding it gives
the :doc:`coverability graph <coverability_graph>` instead.

Either way the graph starts from the net's initial marking, and the net is
never fired, exactly as for the tree.

What a graph holds
------------------

.. currentmodule:: masafi_sim_petri.analysis.marking_graph

What the graph holds, it inherits from :class:`MarkingGraph`, which folds any
tree. The reachability graph's markings are plain counts,
``tuple[int, ...]``.

:attr:`initial_marking <MarkingGraph.initial_marking>`
   The marking the net starts from, :math:`M_0`, the root of the tree.

:meth:`markings() -> tuple[tuple[int, ...], ...] <MarkingGraph.markings>`
   Every marking once, in the order the tree found them. When the graph is
   complete, this is the reachable set of the net.

:meth:`edges() -> tuple[MarkingGraphEdge, ...] <MarkingGraph.edges>`
   Every edge, one per firing the tree drew, in the order the tree created
   them, so the edges leaving one marking come together.

A graph node is the marking itself. There is no node class, because in a graph
a marking appears once and is its own identity, so a drawing keys its nodes by
marking. An edge is a :class:`MarkingGraphEdge`, a named tuple of the marking
fired from, the transition, and the marking reached. The transition is the
net's own object:

.. doctest::

   >>> edge = graph.edges()[0]
   >>> edge.source, edge.transition.name, edge.target
   ((1, 0, 0), 't1', (0, 1, 0))
   >>> edge.transition is t1
   True

Every firing is kept. Two transitions with the same effect from the same
marking give two edges between the same two markings, one per transition, and
a transition that leaves the marking as it was gives an edge from the marking
to itself. A drawing that merged the two edges would lose a transition. Here
``t1`` and ``t2`` both move the token from ``p1`` to ``p2``:

.. doctest::

   >>> twins = PetriNet()
   >>> q1 = twins.add_place(Place('p1', initial_marking=1))
   >>> q2 = twins.add_place(Place('p2'))
   >>> u1 = twins.add_transition(Transition('t1'))
   >>> u2 = twins.add_transition(Transition('t2'))
   >>> for arc in (Arc(q1, u1), Arc(u1, q2), Arc(q1, u2), Arc(u2, q2)):
   ...     _ = twins.add_arc(arc)
   >>> print(ReachabilityGraph(twins))
   (1, 0)
       t1 -> (0, 1)
       t2 -> (0, 1)
   (0, 1) [deadlock]

:meth:`markings_labelled(label: NodeLabel) -> tuple[tuple[int, ...], ...] <MarkingGraph.markings_labelled>`
   The markings that carry ``label``, in the order found. A marking keeps the
   label of the one node the tree expanded it at, so ``INTERNAL`` gives the
   markings with outgoing edges, ``DEADLOCK`` and ``TRUNCATED`` the markings
   without, and ``OLD`` nothing at all.

.. doctest::

   >>> graph.markings_labelled(NodeLabel.DEADLOCK)
   ((0, 0, 1),)
   >>> graph.markings_labelled(NodeLabel.OLD)
   ()

:func:`len` counts markings, where on the tree it counts nodes: 3 here, against
the tree's 4.

Deadlocks
---------

.. currentmodule:: masafi_sim_petri.analysis.reachability_graph

:meth:`deadlocks() -> tuple[tuple[int, ...], ...] <ReachabilityGraph.deadlocks>`
   The markings that enable no transition, in the order found. The graph asks
   its tree, so the answer is the markings of
   :meth:`ReachabilityTree.deadlocks() <.ReachabilityTree.deadlocks>`.

.. doctest::

   >>> graph.deadlocks()
   ((0, 0, 1),)

A complete reachability graph shows every reachable marking, so it shows every
deadlock. That is why only this graph has the query: the
:doc:`coverability graph <coverability_graph>` can hide a dead marking under ω.

A net may never stop and still lose part of what it could do. Whether it can
always go on, and what each transition can still do, are on the
:doc:`liveness <liveness>` page.

A truncated graph
-----------------

In the graph a dead marking has no outgoing edge. Neither has a marking that a
level limit cut off before it was expanded, and the two must not be confused,
so the graph keeps the label of each. Here is the producer from the
reachability tree page, cut at three levels:

.. doctest::

   >>> producer = PetriNet()
   >>> running = producer.add_place(Place('running', initial_marking=1))
   >>> buffer = producer.add_place(Place('buffer'))
   >>> produce = producer.add_transition(Transition('produce'))
   >>> for arc in (Arc(running, produce), Arc(produce, running),
   ...             Arc(produce, buffer)):
   ...     _ = producer.add_arc(arc)
   >>> cut = ReachabilityGraph(producer, refuse_unbounded=False, max_levels=3)
   >>> print(cut)
   (1, 0)
       produce -> (1, 1)
   (1, 1)
       produce -> (1, 2)
   (1, 2) [truncated]
   >>> cut.is_complete
   False
   >>> cut.truncated_markings()
   ((1, 2),)

As for the tree, what a truncated graph holds can be read, since it describes
the part that was built, but a question about the net is refused. The message
speaks of the tree because the graph asks its tree, and the tree is what was
cut short:

.. doctest::

   >>> cut.deadlocks()
   Traceback (most recent call last):
       ...
   ValueError: A truncated tree answers no query; drop max_levels

Without the limit the producer has no reachability graph at all. It reaches
infinitely many markings, and the graph refuses it as the tree does:

.. doctest::

   >>> ReachabilityGraph(producer)
   Traceback (most recent call last):
       ...
   masafi_sim_petri.analysis.reachability_tree.UnboundedNetError: Marking (1, 1) strictly covers an earlier marking on the same path, so the net is unbounded and its reachability tree is infinite

Every net, unbounded or not, has a :doc:`coverability graph
<coverability_graph>`.

The graph or the tree
---------------------

The graph keeps every marking and every firing of the tree, but not the paths.
It has no levels, no leaves, no parent of a marking and no firing sequence to a
marking: in the graph a marking is a state, and the ways of reaching it are
gone. When the path is what matters, for instance to show how the net reaches a
deadlock, ask the tree, with
:meth:`~masafi_sim_petri.analysis.marking_tree.MarkingTreeNode.firing_sequence`.
Both stay public, and a graph built from a tree leaves the tree unchanged.

:meth:`~masafi_sim_petri.analysis.marking_graph.MarkingGraph.markings` and
:meth:`~masafi_sim_petri.analysis.marking_graph.MarkingGraph.edges` are all a
graph library needs, if an application wants one for its layouts. The library
itself does not depend on one.

Full API
--------

Every class and method, with its parameters and the exceptions it raises, is in
the API reference: the construction and the queries in
:doc:`reachability_graph </api/masafi_sim_petri.analysis.reachability_graph>`,
the edge, the folding and what every graph holds in
:doc:`marking_graph </api/masafi_sim_petri.analysis.marking_graph>`.
