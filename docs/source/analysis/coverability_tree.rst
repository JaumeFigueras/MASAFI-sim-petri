The coverability tree
=====================

.. currentmodule:: masafi_sim_petri.analysis.omega

The reachability tree of an unbounded net never ends. Every level reaches
markings that the levels above did not, and
:exc:`~masafi_sim_petri.analysis.marking_tree.UnboundedNetError` is how the
reachability tree says so. The coverability tree, due to Karp and Miller (1969),
is the construction that stays finite on every net. It is built the same way,
with one extra rule. When a new marking strictly covers a marking on the path
back to the root (at least as many tokens in every place, and more in some),
the places that grew are marked as unbounded with the symbol ω.

This page starts with that symbol, then builds the tree.

The symbol ω
------------

ω is defined by rules rather than by a value. Murata (1989) introduces "a
special symbol ω, which can be thought of as 'infinity'", with three rules for
every integer :math:`n`:

.. math::

   \omega > n, \qquad \omega \pm n = \omega, \qquad \omega \ge \omega.

The library writes it as :data:`OMEGA`, the one instance of :class:`Omega`,
and :data:`OMEGA` follows exactly those rules:

.. doctest::

   >>> from masafi_sim_petri.analysis import OMEGA, Omega
   >>> OMEGA > 10**100
   True
   >>> OMEGA + 3 is OMEGA, OMEGA - 3 is OMEGA
   (True, True)
   >>> OMEGA >= OMEGA, OMEGA > OMEGA
   (True, False)

Those rules are what the firing rule needs. A place holding ω enables any arc
weight, and firing leaves it at ω. So a marking that holds ω is fired with the
same expressions as a marking of plain counts:

.. doctest::

   >>> marking, pre, post = (1, OMEGA), (1, 2), (1, 0)
   >>> all(tokens >= weight for tokens, weight in zip(marking, pre))
   True
   >>> tuple(m - w_in + w_out for m, w_in, w_out in zip(marking, pre, post))
   (1, ω)

What ω means
~~~~~~~~~~~~

"Can be thought of as infinity" is an analogy, not a token count. No place
ever holds infinitely many tokens, because every marking a net reaches is a
vector of natural numbers. ω says that the count can be made as large as you
like. Karp and Miller's lemma makes this precise. For a node holding
:math:`(1, \omega)` and any bound :math:`n`, some reachable marking has exactly
1 token in the first place and at least :math:`n` in the second.

So a vector holding ω is not a marking. It stands for a set of markings, and
that set can include markings that are not reachable. If a transition puts two
tokens in ``p2`` each time it fires, the tree still writes
:math:`(1, \omega)`, although only even counts of ``p2`` are reachable.

This is why :data:`OMEGA` is not an :class:`int`. A vector that holds it has
its own type, ``tuple[int | Omega, ...]``, while
:attr:`PetriNet.marking <masafi_sim_petri.petri_net.petri_net.PetriNet.marking>`
stays ``tuple[int, ...]``.

What is left undefined
~~~~~~~~~~~~~~~~~~~~~~

The rules say nothing about ω − ω, and nothing needs it: firing only takes away
an arc weight, and a weight is finite. Rather than guess, it raises
:exc:`TypeError`, and so does :math:`n - \omega`:

.. doctest::

   >>> OMEGA - OMEGA
   Traceback (most recent call last):
       ...
   TypeError: ω - ω is undefined: two unbounded counts can differ by anything
   >>> 3 - OMEGA
   Traceback (most recent call last):
       ...
   TypeError: 3 - ω is undefined: the result would be below every count

ω + ω, on the other hand, is defined, and is ω.

Why a class, and not ``math.inf``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:data:`math.inf` has the same arithmetic for free, and it was the alternative
considered. It was turned down for four reasons:

* The type of a marking would become :class:`float`, which also admits 2.5.
* ``inf - inf`` gives ``nan`` silently. Since ``nan != nan``, a marking holding
  it would not equal the same marking computed again, and the tree could not
  recognise an old node.
* It reads as "infinitely many tokens", which is exactly the misreading above.
* :func:`json.dumps` writes it as ``Infinity``, which is not valid JSON.

ω does not mix with floats at all, :data:`math.inf` included:

.. doctest::

   >>> import math
   >>> OMEGA > math.inf
   Traceback (most recent call last):
       ...
   TypeError: '>' not supported between instances of 'Omega' and 'float'

There is one ω, so ``is`` recognises it. Calling the class, copying and
pickling all give back the same instance:

.. doctest::

   >>> import copy, pickle
   >>> Omega() is OMEGA
   True
   >>> copy.deepcopy((1, OMEGA))[1] is OMEGA
   True
   >>> pickle.loads(pickle.dumps(OMEGA)) is OMEGA
   True

Building the tree
-----------------

.. currentmodule:: masafi_sim_petri.analysis.coverability_tree

:class:`CoverabilityTree(net: PetriNet, max_levels: int | None = None) <CoverabilityTree>`
   The coverability tree of ``net``, from its initial marking. ``max_levels``
   caps the depth, the root counting as level one, exactly as for the
   reachability tree.

The tree is built the way the :doc:`reachability tree <reachability_tree>` is:
breadth first from :math:`M_0`, one child per enabled transition in natural
name order, and a branch ends when its marking is already in the tree (old) or
when nothing is enabled (deadlock). On a bounded net no marking ever strictly
covers an ancestor, so no ω appears, and the two trees are the same node for
node:

.. doctest::

   >>> from masafi_sim_petri import Arc, PetriNet, Place, Transition
   >>> from masafi_sim_petri.analysis import CoverabilityTree, ReachabilityTree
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
   >>> tree = CoverabilityTree(net)
   >>> print(tree)
   (1, 0, 0)
   ├── t1 -> (0, 1, 0)
   │   └── t3 -> (1, 0, 0) [old]
   └── t2 -> (0, 0, 1) [deadlock]
   >>> str(tree) == str(ReachabilityTree(net))
   True

The net is never fired. Once a marking holds ω it is not something
:attr:`PetriNet.marking <.PetriNet.marking>` can be set to, so the tree reads
once what each transition takes from each place and gives to it, and fires its
own tuples with the expressions shown above for ω. The reachability tree is
built by the same walk and fires the same way, and a net being simulated
elsewhere is never disturbed by either.

Two things differ from the reachability tree, and both come from ω.

- **There is no** ``refuse_unbounded``. With ω the tree is finite on every
  net, so there is nothing to refuse. Only ``max_levels`` is left, and it is
  never needed to make the tree finish.
- **There is no** ``deadlocks()``. A dead end the tree shows is real, but once
  ω appears a reachable dead marking can be hidden under a node that holds it.
  The dead ends shown are found with
  :meth:`~masafi_sim_petri.analysis.marking_tree.MarkingTree.nodes_labelled`:

.. doctest::

   >>> from masafi_sim_petri.analysis import NodeLabel
   >>> [node.marking for node in tree.nodes_labelled(NodeLabel.DEADLOCK)]
   [(0, 0, 1)]

Acceleration
------------

The one rule that sets the tree apart is Murata's Step 2.4.2. After firing a
transition at a node :math:`M` and reaching :math:`M'`:

   On the path from the root to :math:`M` if there exists a marking
   :math:`M''` such that :math:`M'(p) \ge M''(p)` for each place :math:`p`
   and :math:`M' \ne M''`, i.e., :math:`M''` is coverable, then replace
   :math:`M'(p)` by ω for each :math:`p` such that :math:`M'(p) > M''(p)`.

   — Murata (1989), *Petri Nets: Properties, Analysis and Applications*

The reason is monotonicity. The firings that led from :math:`M''` to
:math:`M'` only needed what :math:`M''` held, and :math:`M'` holds at least as
much, so they can be fired again, and each time they add the same tokens to the
places that grew. Those places can hold as many tokens as wanted, which is what
ω says.

Murata's own example, the net of his Fig. 16, gives the tree he draws in his
Fig. 18(a). Firing ``t3`` from :math:`(1, 0, 0)` gives :math:`(1, 1, 0)`,
which covers the root, so ``p2`` becomes ω:

.. doctest::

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
   >>> murata = CoverabilityTree(net)
   >>> print(murata)
   (1, 0, 0)
   ├── t1 -> (0, 0, 1) [deadlock]
   └── t3 -> (1, ω, 0)
       ├── t1 -> (0, ω, 1)
       │   └── t2 -> (0, ω, 1) [old]
       └── t3 -> (1, ω, 0) [old]

``t0`` labels no edge. It needs ``p1`` and ``p3`` together, which never
happens, so it can never fire. `What the tree answers`_ comes back to it.

Folded, with each marking once, the same tree is his Fig. 18(b), the
:doc:`coverability graph <coverability_graph>`.

The root is on the path
~~~~~~~~~~~~~~~~~~~~~~~

The path runs from the root to :math:`M`, both included. Every source checked
agrees: Murata, the later papers on the construction, and the course notes of
several universities. Some textbooks say the path "between" the root and the
node; read without its ends, that rule keeps the first covering marking and
introduces ω one level later. Both versions end, but the library follows the
literature. In this net ``t1`` keeps the token of ``p1`` and adds one to
``p2``, so its first firing already covers the root:

.. doctest::

   >>> net = PetriNet()
   >>> p1 = net.add_place(Place('p1', initial_marking=1))
   >>> p2 = net.add_place(Place('p2'))
   >>> p3 = net.add_place(Place('p3'))
   >>> t1, t2, t3 = [
   ...     net.add_transition(Transition(f't{i}')) for i in (1, 2, 3)
   ... ]
   >>> for arc in (Arc(p1, t1), Arc(t1, p1), Arc(t1, p2),
   ...             Arc(p1, t2), Arc(p2, t2), Arc(t2, p3),
   ...             Arc(p2, t3), Arc(p3, t3), Arc(t3, p3)):
   ...     _ = net.add_arc(arc)
   >>> tree = CoverabilityTree(net)
   >>> print(tree)
   (1, 0, 0)
   └── t1 -> (1, ω, 0)
       ├── t1 -> (1, ω, 0) [old]
       └── t2 -> (0, ω, 1)
           └── t3 -> (0, ω, 1) [old]

Read without the root, :math:`(1, 1, 0)` would stay at level 2 as a plain
marking, and ω would appear below it.

Several covered markings, compared once
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A new marking can cover more than one marking on its path, and grow against
each in different places. Every covered marking adds its places, so the result
does not depend on which one is looked at first. The comparison is made once,
with the marking as fired. The marking that results, now holding ω, may cover
yet another marking on the path, but it is not compared again: that is
Murata's order. Some later presentations repeat the comparison until nothing
changes, which can introduce an ω one level earlier.

Why the tree ends
~~~~~~~~~~~~~~~~~

Karp and Miller's argument, in short. Down a branch, the set of places holding
ω can only grow, and it cannot grow more often than there are places, so a
branch that went on for ever would end in an endless stretch where that set
stays the same. In that stretch no ω is added, so no marking strictly covers
one before it on the path, and none repeats one either, since a repeat is old
and ends the branch. But among infinitely many vectors of counts there are
always two, the later covering the earlier (Dickson's lemma). So every branch
ends, and since each node has finitely many children, the tree is finite
(König's lemma).

What the tree does not show
---------------------------

ω buys a finite tree, and it pays in information. None of what follows is a
fault of the construction: any finite summary of an unbounded net loses
something.

**Which counts.** As shown in `What ω means`_, a transition that adds two
tokens at a time draws exactly like one that adds one: :math:`(1, \omega)`
covers :math:`(1, 1)`, which is not reachable.

**Some deadlocks.** In the net above, firing ``t1`` and then ``t2`` reaches
:math:`(0, 0, 1)`, where nothing is enabled. The tree never shows it: by the
time ``t2`` fires there, ``p2`` is already ω, and the node is
:math:`(0, \omega, 1)`, from which ``t3`` can still fire.

.. doctest::

   >>> for transition in (t1, t2):
   ...     net.fire(transition)
   >>> net.marking, net.enabled_transitions()
   ((0, 0, 1), ())
   >>> (0, 0, 1) in tree.markings()
   False
   >>> tree.nodes_labelled(NodeLabel.DEADLOCK)
   ()

The rule that leaves the root out would show this one, because it keeps
:math:`(1, 1, 0)` as a plain node. But make ``t2`` take two tokens from ``p2``
and it loses the deadlock too: the dead branch then begins only after ``t1``
has fired twice, and every rule must introduce ω at some point. This is why
the coverability tree has no ``deadlocks()``.

**The exact path.** Below a node holding ω, the path in the tree is not always
a firing sequence of the net. ω stands for as many tokens as wanted, and the
path leaves out the repetitions that produce them: a transition that takes two
tokens from a place made ω after one firing appears on the path, though on the
net it is enabled only after that firing is repeated.

What the tree answers
---------------------

ω loses counts, but never the fact that a count can grow. A complete tree
therefore still answers some questions about the net exactly, and they are
asked of the tree itself.

:meth:`is_bounded() -> bool <CoverabilityTree.is_bounded>`
   Does some bound hold every place, over every reachable marking? The net is
   unbounded exactly when ω appears in the tree. ω is written only where a
   firing sequence can be repeated for ever, and a tree with no ω is the
   reachability tree, which holds every reachable marking.

The net above pumps ``p2``:

.. doctest::

   >>> tree.is_bounded()
   False

**A truncated tree answers nothing.** Cut short by ``max_levels``, the tree
may not have reached the first ω yet. Cut at one level, the tree of the same
net is its root alone, and nothing in it says that ``p2`` grows:

.. doctest::

   >>> cut = CoverabilityTree(net, max_levels=1)
   >>> print(cut)
   (1, 0, 0) [truncated]
   >>> cut.is_bounded()
   Traceback (most recent call last):
       ...
   ValueError: A truncated tree answers no query; drop max_levels

The refusal is the same for every query and does not look at what the tree
already shows. Once ω has appeared, ``False`` would be a sound answer, but the
tree raises all the same: whether it is complete is then the one thing to check
before asking. :meth:`~.ReachabilityTree.deadlocks` refuses a truncated
reachability tree in the same way. The coverability tree always ends, so
``max_levels`` is never needed to get a complete one.

A producer that must wait for a free slot is bounded, and
:func:`~masafi_sim_petri.analysis.boundedness.is_bounded` agrees:

.. doctest::

   >>> from masafi_sim_petri.analysis import is_bounded
   >>> net = PetriNet()
   >>> free = net.add_place(Place('free', initial_marking=2))
   >>> buffer = net.add_place(Place('buffer'))
   >>> produce = net.add_transition(Transition('produce'))
   >>> consume = net.add_transition(Transition('consume'))
   >>> for arc in (Arc(free, produce), Arc(produce, buffer),
   ...             Arc(buffer, consume), Arc(consume, free)):
   ...     _ = net.add_arc(arc)
   >>> CoverabilityTree(net).is_bounded(), is_bounded(net)
   (True, True)

The function answers the same question without building a tree. It searches
depth first and stops at the first strict cover, so on an unbounded net it can
answer long before a tree would be finished. The method is for a tree that is
built anyway, to be drawn or asked something else. The two always agree.

:meth:`bounds() -> tuple[int | Omega, ...] <CoverabilityTree.bounds>`
   How many tokens can each place hold? One entry per place, in the order of
   a marking: ω for a place that grows without limit, and otherwise the
   largest count the place shows in any node.

That largest count is exact, not an upper limit. Every reachable marking is
covered by some node, so no reachable count is larger. And every count a node
shows in a place that is not ω is reached by some marking of the net, also in
a node that holds ω in other places. In the net of `The root is on the path`_,
``p3`` holds a token only in :math:`(0, \omega, 1)`, and its bound is 1:

.. doctest::

   >>> tree.bounds()
   (1, ω, 1)

The bounds are not a marking. Each place reaches its bound in some marking, but
not necessarily all of them in the same one. In the producer above, every token
is either a free slot or in the buffer, so the two places never hold two tokens
each at the same time:

.. doctest::

   >>> CoverabilityTree(net).bounds()
   (2, 2)
   >>> (2, 2) in ReachabilityTree(net).markings()
   False

The largest bound of a bounded net is the smallest :math:`k` for which
:func:`~masafi_sim_petri.analysis.boundedness.is_k_bounded` holds:

.. doctest::

   >>> from masafi_sim_petri.analysis import is_k_bounded
   >>> is_k_bounded(net, 2), is_k_bounded(net, 1)
   (True, False)

:meth:`is_coverable(marking: tuple[int, ...]) -> bool <CoverabilityTree.is_coverable>`
   Can the net reach a marking holding at least the counts of ``marking`` in
   every place? ``marking`` has one count per place, in place order. It is
   coverable exactly when some node covers it, ω covering any count.

Coverability is what ω keeps. In `What the tree does not show`_, the dead
marking :math:`(0, 0, 1)` is reachable but appears nowhere in the tree. The
node :math:`(0, \omega, 1)` covers it, so it is coverable all the same:

.. doctest::

   >>> (0, 0, 1) in tree.markings(), tree.is_coverable((0, 0, 1))
   (False, True)

Covering is decided node by node, not against the bounds. ``p1`` and ``p3``
each hold a token in some reachable marking, but never in the same one:

.. doctest::

   >>> tree.bounds(), tree.is_coverable((1, 0, 1))
   ((1, ω, 1), False)

The question is about counts, so ω is refused. Whether a place can hold as many
tokens as wanted is what :meth:`~CoverabilityTree.bounds` answers:

.. doctest::

   >>> tree.is_coverable((1, OMEGA, 0))
   Traceback (most recent call last):
       ...
   TypeError: A marking holds counts, got ω

The answer is a yes or no, with no firing sequence attached. The path to a node
that covers the marking would look like one, but below ω it is not always a
firing sequence of the net, as `What the tree does not show`_ explains.

:meth:`dead_transitions() -> tuple[Transition, ...] <CoverabilityTree.dead_transitions>`
   Which transitions can never fire? Murata calls such a transition dead, or
   L0-live. The answer lists the transitions that label no edge of the tree,
   in natural name order.

It is exact with or without ω. A transition fires from some reachable marking
exactly when what it takes is coverable, and then the tree fires it from the
node that covers it. In Murata's net, ``t0`` is the one:

.. doctest::

   >>> murata.dead_transitions()
   (Transition(name='t0'),)

This is the question about the net dying that the coverability tree can answer.
A deadlock is a marking, and a dead marking can lie under ω without being
drawn, which is why the tree has no ``deadlocks()``. A dead transition is one
that never fires at all, and a transition that fires anywhere fires somewhere
in the tree. The net of `The root is on the path`_ shows the difference: the
dead marking :math:`(0, 0, 1)` is hidden, yet no transition is dead, since
``t3`` fires from :math:`(0, \omega, 1)`:

.. doctest::

   >>> tree.dead_transitions()
   ()

Full API
--------

Every class and method, with its parameters and the exceptions it raises, is in
the API reference:

- the tree, in
  :doc:`coverability_tree </api/masafi_sim_petri.analysis.coverability_tree>`;
- ω, with the rules it follows and what it leaves undefined, in
  :doc:`omega </api/masafi_sim_petri.analysis.omega>`;
- the nodes, labels and shared queries, in
  :doc:`marking_tree </api/masafi_sim_petri.analysis.marking_tree>`.
