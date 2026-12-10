# A2UI v0.9 grounding examples

Sanitized copies of the official Gemini Enterprise A2UI v0.9 examples
(google/A2UI, `samples/community/agent/adk/gemini_enterprise/v0_9/examples/0.9/`,
Apache-2.0). `catalogId` is the GE composite catalog and `theme` is the Cymbal
teal theme. `vegachart_material.json` is a small Cymbal example of a
`VegaChart` whose `spec` is bound by `{"path"}` to a real Vega-Lite v5 object
in the data model.

They are used for prompt grounding (`app.a2ui_config.grounding_examples`) and
validated in `tests/unit/test_a2ui_config.py` with `validate_a2ui_messages`.
