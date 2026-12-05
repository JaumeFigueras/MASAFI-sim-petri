MASAFI Sim Petri
================

Petri nets for discrete event simulation.

This library models, simulates and analyses Petri nets. It has no graphical
interface and no command-line entry point of its own, and it can be used in
three ways:

* **Stand-alone**, from a Python script or an interactive session: build a net
  in code, fire its transitions, analyse it, and read or write it as PNML.
* **Inside any application** that needs a Petri net engine: import the package
  and use the same public API.
* **Through** `MASAFI SimTwin <https://github.com/JaumeFigueras/MASAFI-SimTwin>`_,
  a discrete event simulator with a graphical editor and 3D visualisation,
  which uses this library to model, simulate and analyse its nets.

Nets are saved as standard PNML (see :doc:`io/index`), so a net drawn in
SimTwin can be loaded by a plain script, and the reverse.

Four classes of net are planned, each building on the previous one:

======================  ==========================================  =========================================
Net class               Adds                                        Status
======================  ==========================================  =========================================
Place/Transition        The base model: places, transitions, arcs   In progress (last commit |last_commit|)
Timed                   A notion of time, driven by SimPy           Planned
Coloured                Tokens that carry a value                   Planned
Coloured Timed          Both of the above                           Planned
======================  ==========================================  =========================================

.. Installation and the API reference are reached from the sidebar only:
   their toctrees are hidden so the front page lists just the user guide.

.. toctree::
   :maxdepth: 2
   :caption: User guide

   ptpn/index
   analysis/index
   io/index

.. toctree::
   :hidden:
   :caption: Installation

   installation

.. toctree::
   :hidden:
   :caption: API reference

   api/modules
