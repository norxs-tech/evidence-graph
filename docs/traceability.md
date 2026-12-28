# Traceability of evidence-graph

Evidence: 4 valid, 0 stale, 0 missing.

## Goal

| id | title | requirement |
|---|---|---|
| EVG-G01 | No outdated or missing evidence is taken for valid | EVG-R01, EVG-R02, EVG-R03, EVG-R05 |
| EVG-G02 | The effort after a change is known before the work starts | EVG-R04 |

## Requirement

| id | title | parents | design | test |
|---|---|---|---|---|
| EVG-R01 | Malformed input is refused with a message that names the place | EVG-G01 | EVG-D-model, EVG-D-check | EVG-T-model (valid), EVG-T-check (valid) |
| EVG-R02 | A missing, wrong or circular link is found | EVG-G01 | EVG-D-model, EVG-D-graph, EVG-D-check | EVG-T-check (valid) |
| EVG-R03 | A change of anything that a result depends on makes the result invalid | EVG-G01 | EVG-D-model, EVG-D-graph, EVG-D-check | EVG-T-check (valid), EVG-T-impact (valid) |
| EVG-R04 | The impact analysis names exactly the evidence that a change invalidates | EVG-G02 | EVG-D-model, EVG-D-graph, EVG-D-impact | EVG-T-impact (valid) |
| EVG-R05 | Reports show every link and the state of the evidence | EVG-G01 | EVG-D-report | EVG-T-report (valid) |
