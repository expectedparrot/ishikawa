"""Fictional example; all observations and sources are illustrative."""

from .models import Analysis


def example() -> Analysis:
    project = Analysis.new(
        "Late dispatches at a small online retailer",
        "18% of orders missed the promised dispatch date in August",
        context="Fictional teaching example. Target: fewer than 5% late dispatches. "
        "Scope: warehouse acceptance through carrier handoff; excludes delivery transit.",
    )
    labels = [
        (
            "New staff cannot process exception orders",
            "Exception handling requires a supervisor",
            3,
        ),
        ("Label printer stalls during the afternoon peak", "Print queues delay packed orders", 4),
        ("Orders wait for a single end-of-day batch", "Late batches miss the carrier cutoff", 5),
        (
            "Popular box sizes run out before replenishment",
            "Packers wait for suitable packaging",
            3,
        ),
        ("Dashboard counts label creation as dispatch", "Uncollected orders appear dispatched", 4),
        ("Loading bay is shared with inbound deliveries", "Congestion blocks carrier access", 2),
    ]
    for category, (label, mechanism, priority) in zip(project.categories, labels):
        project.add_cause(category.id, label, mechanism=mechanism, priority=priority)
    child = project.add_cause(
        "cat-3",
        "Batch schedule predates the earlier carrier cutoff",
        parent_id="cause-3",
        mechanism="The schedule was not revised when pickup changed",
        priority=5,
    )
    project.add_evidence(
        "cause-3",
        "Late orders clustered in the final release batch on 8 of 10 sampled days",
        "Fictional warehouse event-log review, August sample",
        relation="supports",
    )
    project.update(
        "causes",
        "cause-3",
        status="supported",
        rationale="The timing pattern supports the proposed mechanism; a schedule trial is still needed.",
    )
    project.add_evidence(
        "cause-2",
        "Printer stalls occurred on four sampled days",
        "Fictional maintenance log",
        relation="supports",
    )
    project.add_evidence(
        "cause-2",
        "Two days with stalls had no late dispatches",
        "Fictional dispatch log",
        relation="contradicts",
    )
    project.update(
        "causes",
        "cause-2",
        status="inconclusive",
        rationale="Stalls alone do not explain lateness; compare workload and queue duration.",
    )
    project.add_action(
        child.id,
        "Trial hourly release batches for two weeks",
        owner="Warehouse lead",
        success_criterion="Late dispatch rate below 5%, with order volume recorded",
    )
    project.add_action(
        "cause-5",
        "Compare label timestamps with carrier acceptance scans",
        owner="Operations analyst",
        success_criterion="Quantify the share misclassified as dispatched",
    )
    return project
