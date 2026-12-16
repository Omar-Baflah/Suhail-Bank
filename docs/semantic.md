# Binding numbers to the right event

The earlier evaluation exposed three distinct failure modes. A historical policy was sent to the dataset coverage check, a complaint extension duration was used as a review deadline, and a reporting currency query retrieved card settlement rules. Those observations informed these changes. Treat reruns of those examples as regression checks.

The router must send policy questions to document retrieval even for dates outside the CSVs. Query expansion adds bilingual clause terms and currency codes. The evidence node also has a small local index built by `app/facts.py` from four approved sections. This is a second retrieval path. A direct citation can come from this index even when Dify returned no useful passages. The source digest must belong to the approved corpus.

* Complaint deadlines use the category row in policy v1 §2 or v2 §5, assigned by registration date. The previous policy began on 1 March 2023. The replacement took effect on 1 January 2025.
* A dissatisfied customer's review period uses v2 §7 across pages 2 and 3. It starts at closure. Extension and records retention involve different events. The generated-answer validator also checks selected review wording against that clause.
* Reporting FX uses the named currency row in handbook Appendix A. Units are SAR per one foreign currency unit. The table covers 2025 and 2026 subject to Finance amendments. It cannot establish a current market quote.

The evidence node returns a localized `direct` answer for supported single-rule lookups or a refusal when evidence is missing. For other topics it passes approved context to generation. Regenerate the workflow whenever source content changes. Date and intent recognition use bounded rules and can miss implicit dates, mixed intents and paraphrases. Numeric support alone does not establish every semantic claim.

Run `python -m pytest tests/test_semantic.py -q` for isolated checks. No live retrieval, routing, scoring or conversation tests were performed for this change.
