# Late dispatches at a small online retailer

**Effect:** 18% of orders missed the promised dispatch date in August

Fictional teaching example. Target: fewer than 5% late dispatches. Scope: warehouse acceptance through carrier handoff; excludes delivery transit.

Causes are hypotheses to investigate. Status reflects the recorded assessment; a diagram, a leaf cause, or an investigation priority does not establish causation.

## People

### cause-1: New staff cannot process exception orders

Status: hypothesis · Parent: cat-1 · Priority: 3 · Depth: 0

Mechanism: Exception handling requires a supervisor

Assessment: Not assessed

Evidence:

- None recorded.

Actions:

- None recorded.

## Machines

### cause-2: Label printer stalls during the afternoon peak

Status: inconclusive · Parent: cat-2 · Priority: 4 · Depth: 0

Mechanism: Print queues delay packed orders

Assessment: Stalls alone do not explain lateness; compare workload and queue duration.

Evidence:

- supports: Printer stalls occurred on four sampled days (source: Fictional maintenance log)
- contradicts: Two days with stalls had no late dispatches (source: Fictional dispatch log)

Actions:

- None recorded.

## Methods

### cause-3: Orders wait for a single end-of-day batch

Status: supported · Parent: cat-3 · Priority: 5 · Depth: 0

Mechanism: Late batches miss the carrier cutoff

Assessment: The timing pattern supports the proposed mechanism; a schedule trial is still needed.

Evidence:

- supports: Late orders clustered in the final release batch on 8 of 10 sampled days (source: Fictional warehouse event-log review, August sample)

Actions:

- None recorded.

### cause-7: Batch schedule predates the earlier carrier cutoff

Status: hypothesis · Parent: cause-3 · Priority: 5 · Depth: 1

Mechanism: The schedule was not revised when pickup changed

Assessment: Not assessed

Evidence:

- None recorded.

Actions:

- investigation [planned]: Trial hourly release batches for two weeks; owner: Warehouse lead; success criterion: Late dispatch rate below 5%, with order volume recorded; outcome: Pending

## Materials

### cause-4: Popular box sizes run out before replenishment

Status: hypothesis · Parent: cat-4 · Priority: 3 · Depth: 0

Mechanism: Packers wait for suitable packaging

Assessment: Not assessed

Evidence:

- None recorded.

Actions:

- None recorded.

## Measurement

### cause-5: Dashboard counts label creation as dispatch

Status: hypothesis · Parent: cat-5 · Priority: 4 · Depth: 0

Mechanism: Uncollected orders appear dispatched

Assessment: Not assessed

Evidence:

- None recorded.

Actions:

- investigation [planned]: Compare label timestamps with carrier acceptance scans; owner: Operations analyst; success criterion: Quantify the share misclassified as dispatched; outcome: Pending

## Environment

### cause-6: Loading bay is shared with inbound deliveries

Status: hypothesis · Parent: cat-6 · Priority: 2 · Depth: 0

Mechanism: Congestion blocks carrier access

Assessment: Not assessed

Evidence:

- None recorded.

Actions:

- None recorded.
