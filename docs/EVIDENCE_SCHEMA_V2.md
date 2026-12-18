# Evidence schema V2

## Scope and trust boundary

`engine/evidence_v2.py` creates internal evidence records alongside, rather than in place of, V1 evidence. The UI displays V2 in operator review and confirmed-finding details. V2 is not a customer-safe report representation, is not added to customer exports as a separate artifact and is not sent to any external service. Existing legacy fields and metadata still contain their prior raw values; they are internal and must not be treated as sanitized. Existing report renderers continue to consume their V1 inputs. Previously generated results and approvals require regeneration when the deterministic assessment differs.

The analyzer reads TMDL and the currently supported JSON layouts within a PBIP project directory or a directory containing these files. A `.pbip` file selects its parent directory. PBIX is not parsed. Direct `.pbir` files, arbitrary PBIR versions, model JSON schemas and multiline DAX are not comprehensively parsed. The existing JSON logic observes top-level `visualType` and selected page metadata; visual IDs are unknown unless `name` or `id` is present. Absence of a detection is not evidence that no issue exists.

## Record semantics

`schema_version` is `2.0`. Required fields include `evidence_id`, `rule_id`, `detection_mode`, `evidence_type`, `evidence_basis`, `detection_rationale`, `evidence_limitations` and `review_requirement`; validation rejects missing fields and IDs whose content hash does not match. Applicable fields may include object name/type, table, qualified measure, relationship endpoints/cardinality/filter/active metadata, page and visual identifiers, relative path, source line, minimized expression excerpt, observed property/value and additional required context. Missing optional fields are not applicable; explicit null values mean unknown. `availability` distinguishes known, unknown, not applicable and unavailable runtime evidence. A value is not invented to fill a missing field.

`review_requirement` marks automatic rules as eligible for the existing auto-confirmation policy and hybrid/manual rules as requiring expert confirmation; contextual interpretation still needs care. `evidence_basis` describes whether the item is directly observed metadata or a static heuristic; `detection_basis` describes the heuristic used to select the finding. Direct metadata does not establish that the finding is a defect. Expert-confirmed and customer-provided context are not fabricated into V2 records; existing expert decisions remain separately available. Runtime measurements are unavailable. Existing V1 `confidence` labels are inherited detector labels, not probabilities or calibrated statistical confidence; V2 does not invent confidence percentages.

Object paths are relative to the project root, not absolute machine paths. Measure and relationship line numbers refer to the parsed TMDL declaration; missing or unsupported locations are unknown. Relationship identifiers, properties and endpoints reflect the supported parser; an omitted active property remains unknown. A visual without an explicit identifier remains unidentified even if its JSON filename is known. A table name derived only from a filename by the legacy detector is not presented as a verified V2 table name.

## Deterministic identity and privacy

The `ev2_` ID is SHA-256 over canonical, sorted-key UTF-8 JSON of the minimized record excluding the ID. It contains no raw source data. Records for each rule are deduplicated and sorted by ID; distinct reported objects remain distinct. Identical redacted representations intentionally collapse. Relative paths and no timestamp or temporary directory make IDs stable across identical project copies with identical relative structure. A semantic change to evidence changes the ID and deterministic result, so existing approval cannot be silently reused.

The minimizer masks DAX double-quoted string literals, common credential assignments, bearer tokens, email addresses and obvious absolute paths; expressions are truncated. It does not collect data rows or unrelated expressions. Pattern-based redaction is incomplete: unusual encodings, comments, identifier names, formats and secrets can evade it. Operators must inspect internal evidence and must not assume arbitrary secrets or personal data are removed. Customer source files and internal result data must remain local and out of Git.

## Capability registry

`engine/evidence_capabilities_v2.json` derives one entry per existing rule from the 58-rule catalog. It records catalog detection mode, evidence requirements, whether a V1 detector exists, formats, metadata and context needs, runtime limitations and support status. `partial_static` means a detector exists but does not establish the full rule claim; `expert_context_required` means no static detector and a manual expert decision is required; `runtime_evidence_required` means the rule depends on unavailable runtime or cardinality evidence and has no current detector; `unsupported` means no implemented static detector for the rule. These are capability labels, not actual assessment coverage or a coverage score. In this version: 0 fully supported, 13 partial static, 15 expert-context required, 9 runtime-evidence required and 21 unsupported.

The existing detectors are REL-001/002, DAX-003–008, DMA-003/004, PERF-001 and GOV-001/003. Relationship characteristics may be intentional; a missing date-named table does not prove a time-intelligence requirement. COUNT is not universally equivalent to COUNTROWS; iterator presence proves neither high cardinality nor slowness. Visual count is not measured duration or query activity. GOV-003 currently observes the presence of measures, not whether descriptions are missing or measures are business-critical. Expert validation and any needed business/runtime evidence remain essential.

## Rule-by-rule catalog

The table is generated from the same registry used by tests. Required-evidence descriptions are catalog requirements, not claims that the analyzer has obtained them.

| Rule | Category | Mode | Capability | Required evidence |
|---|---|---|---|---|
| BIZ-001 | business_kpi_alignment | manual | expert_context_required | KPI definitions, measure names, stakeholder context |
| BIZ-002 | business_kpi_alignment | manual | expert_context_required | Page content and stated audience/goals |
| BIZ-003 | business_kpi_alignment | manual | expert_context_required | KPI visual context |
| BIZ-004 | business_kpi_alignment | manual | expert_context_required | Audience statement and report pages |
| BIZ-005 | business_kpi_alignment | manual | expert_context_required | Drill-through, tooltips, decomposition paths |
| BIZ-006 | business_kpi_alignment | manual | expert_context_required | Documentation, source mapping, stakeholder input |
| UX-001 | dashboard_ux_visual_design | manual | expert_context_required | Screenshot/page review |
| UX-002 | dashboard_ux_visual_design | manual | expert_context_required | Screenshot/page grid review |
| UX-003 | dashboard_ux_visual_design | manual | expert_context_required | Theme, conditional formatting, screenshot |
| UX-004 | dashboard_ux_visual_design | manual | expert_context_required | Visual type, fields, stated business question |
| UX-005 | dashboard_ux_visual_design | manual | expert_context_required | Slicers, bookmarks, navigation elements |
| UX-006 | dashboard_ux_visual_design | manual | expert_context_required | Visual density and user task |
| DMA-001 | data_model_architecture | hybrid | unsupported | Table roles, columns, relationship cardinalities |
| DMA-002 | data_model_architecture | hybrid | unsupported | Fact table keys, sample rows, measure behavior |
| DMA-003 | data_model_architecture | hybrid | partial_static | Date columns, marked date table, relationships |
| DMA-004 | data_model_architecture | hybrid | partial_static | Model graph, table sizes, relationship chains |
| DMA-005 | data_model_architecture | automatic | runtime_evidence_required | Column usage, cardinality, size statistics |
| DMA-006 | data_model_architecture | hybrid | runtime_evidence_required | Cardinality and column usage |
| DMA-007 | data_model_architecture | hybrid | unsupported | Visual field bindings, measure metadata |
| DMA-008 | data_model_architecture | hybrid | unsupported | Calculated column expressions, usage |
| DAX-001 | dax_quality | automatic | unsupported | DAX parse tree / repeated subexpressions |
| DAX-002 | dax_quality | hybrid | unsupported | CALCULATE/CALCULATETABLE filter arguments |
| DAX-003 | dax_quality | automatic | partial_static | DAX operators and denominator patterns |
| DAX-004 | dax_quality | automatic | partial_static | DAX pattern matching |
| DAX-005 | dax_quality | hybrid | partial_static | DAX expression |
| DAX-006 | dax_quality | hybrid | partial_static | DAX COALESCE/IF patterns and visual behavior |
| DAX-007 | dax_quality | hybrid | partial_static | Iterator functions, table cardinality, performance traces |
| DAX-008 | dax_quality | automatic | partial_static | DAX complexity metrics |
| DAX-009 | dax_quality | hybrid | unsupported | Repeated numeric/text constants across measures |
| DAX-010 | dax_quality | manual | expert_context_required | Measure names and report context |
| GOV-001 | maintainability_governance | automatic | partial_static | Metadata naming patterns |
| GOV-002 | maintainability_governance | automatic | unsupported | Hidden property and dependency graph |
| GOV-003 | maintainability_governance | hybrid | partial_static | Measure description metadata |
| GOV-004 | maintainability_governance | automatic | unsupported | Dependency graph and visual usage |
| GOV-005 | maintainability_governance | hybrid | unsupported | Measure count and displayFolder metadata |
| GOV-006 | maintainability_governance | hybrid | unsupported | Power Query source strings and parameters |
| GOV-007 | maintainability_governance | hybrid | unsupported | Roles, DAX filters, relationship propagation |
| GOV-008 | maintainability_governance | manual | expert_context_required | Customer documentation / deployment context |
| PERF-001 | performance | automatic | partial_static | Visual count per page and Performance Analyzer |
| PERF-002 | performance | hybrid | runtime_evidence_required | Visual fields and cardinality |
| PERF-003 | performance | automatic | runtime_evidence_required | Dependency graph and model metadata |
| PERF-004 | performance | hybrid | runtime_evidence_required | Storage modes, source type, query patterns |
| PERF-005 | performance | hybrid | runtime_evidence_required | Performance Analyzer timings |
| PERF-006 | performance | hybrid | runtime_evidence_required | Model metadata / auto date tables |
| PERF-007 | performance | manual | runtime_evidence_required | Model size, refresh telemetry, data volume |
| PERF-008 | performance | manual | runtime_evidence_required | Edit interactions configuration and observed behavior |
| PQT-001 | power_query_transformation | hybrid | unsupported | M step order and folding state |
| PQT-002 | power_query_transformation | hybrid | unsupported | Connector type, native query/folding indicators |
| PQT-003 | power_query_transformation | hybrid | unsupported | M step order |
| PQT-004 | power_query_transformation | automatic | unsupported | M type steps and model column types |
| PQT-005 | power_query_transformation | manual | expert_context_required | M code complexity and query dependencies |
| PQT-006 | power_query_transformation | hybrid | unsupported | Repeated M fragments, source strings |
| REL-001 | relationships | hybrid | partial_static | Relationship cross-filter direction and model paths |
| REL-002 | relationships | hybrid | partial_static | Relationship cardinality and bridge tables |
| REL-003 | relationships | automatic | unsupported | Relationship graph and active paths |
| REL-004 | relationships | hybrid | unsupported | Relationship cardinality and table structure |
| REL-005 | relationships | hybrid | unsupported | Inactive relationships and USERELATIONSHIP references |
| REL-006 | relationships | automatic | unsupported | Key data types, relationship metadata |
