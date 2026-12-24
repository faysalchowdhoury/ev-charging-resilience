"""Typed stage manifests for the EV access study, and the Figure 1 generator.

Stages 01-06 do not recompute results. Each reads the artifacts the analysis scripts already wrote
(tables under paper/tables, run manifests under reports/run_manifests), checks them, and writes a
stage manifest to reports/pipeline/. Stage 07 draws Figure 1 only from those stage manifests.
"""
