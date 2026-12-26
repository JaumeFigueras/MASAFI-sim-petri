"""Analysis over a Petri net.

Structural and behavioural analysis, such as the reachability tree and the
coverability tree, the marking graphs that express a tree as a graph, and the
levels of liveness.
"""

from masafi_sim_petri.analysis.boundedness import (
    is_bounded,
    is_k_bounded,
    is_safe,
)
from masafi_sim_petri.analysis.conservation import is_strictly_conservative
from masafi_sim_petri.analysis.coverability_graph import CoverabilityGraph
from masafi_sim_petri.analysis.coverability_tree import CoverabilityTree
from masafi_sim_petri.analysis.liveness import Liveness
from masafi_sim_petri.analysis.marking_graph import (
    MarkingGraph,
    MarkingGraphEdge,
)
from masafi_sim_petri.analysis.marking_tree import (
    MarkingTree,
    MarkingTreeNode,
    NodeLabel,
    UnboundedNetError,
)
from masafi_sim_petri.analysis.omega import OMEGA, Omega
from masafi_sim_petri.analysis.reachability_graph import ReachabilityGraph
from masafi_sim_petri.analysis.reachability_tree import ReachabilityTree

__all__: list[str] = [
    'CoverabilityGraph',
    'CoverabilityTree',
    'Liveness',
    'MarkingGraph',
    'MarkingGraphEdge',
    'MarkingTree',
    'MarkingTreeNode',
    'NodeLabel',
    'OMEGA',
    'Omega',
    'ReachabilityGraph',
    'ReachabilityTree',
    'UnboundedNetError',
    'is_bounded',
    'is_k_bounded',
    'is_safe',
    'is_strictly_conservative',
]
