# Ishikawa workflow guide

Define the observed effect with a measure, population and period. Gather observations and incident evidence. Build candidate causes by category, use successive why questions to develop them, and record which evidence supports or contradicts each explanation.

The bundled late-dispatch example produces a reviewable report.

```bash
ishikawa --project-dir ./dispatch-study example
ishikawa --project-dir ./dispatch-study report --output ./dispatch-report.html
```

Inspect the fishbone diagram for missing alternatives and follow each proposed corrective action back to its cause and evidence. Label untested explanations as hypotheses and specify what observation could distinguish them.

[Package setup and reference](README.md)
