"""Analysis over a Petri net.

Structural and behavioural analysis, such as the reachability tree and the
coverability tree.
"""

from masafi_sim_petri.analysis.boundedness import (
    is_bounded,
    is_k_bounded,
    is_safe,
)
from masafi_sim_petri.analysis.conservation import is_strictly_conservative
from masafi_sim_petri.analysis.coverability_tree import CoverabilityTree
from masafi_sim_petri.analysis.marking_graph import MarkingGraphEdge
from masafi_sim_petri.analysis.marking_tree import (
    MarkingTree,
    MarkingTreeNode,
    NodeLabel,
    UnboundedNetError,
)
from masafi_sim_petri.analysis.omega import OMEGA, Omega
from masafi_sim_petri.analysis.reachability_tree import ReachabilityTree

__all__: list[str] = [
    'CoverabilityTree',
    'MarkingGraphEdge',
    'MarkingTree',
    'MarkingTreeNode',
    'NodeLabel',
    'OMEGA',
    'Omega',
    'ReachabilityTree',
    'UnboundedNetError',
    'is_bounded',
    'is_k_bounded',
    'is_safe',
    'is_strictly_conservative',
]
