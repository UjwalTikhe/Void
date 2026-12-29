# Open Knowledge Format (OKF v0.2) Bundle Index

**Bundle**: DataMentor AI Knowledge Catalog
**Domain**: Machine Learning, Digital Forensics, Tabular Data Science & Preprocessing
**Specification**: OKF v0.2 (Google Cloud Open Knowledge Format)

## Purpose & Architecture
This bundle addresses the fundamental vulnerability of naive vector RAG: **Cross-Page Exception Disconnect**. In traditional RAG, general directives located on early pages (e.g. Page 2) are indexed into isolated chunks. Exceptions, constraints, and overrides specified on later pages (e.g. Page 5 or 8) fail to match broad queries and are omitted from retrieval.

The **OKF Fusion Engine** parses this bundle, links primary rules with cross-page exceptions, and compiles **Fused Knowledge Objects ('Document X')** guaranteeing that exceptions travel alongside the rules they constrain.

## Directory Structure
- `preprocessing/`: Preprocessing rules (imputation, scaling, class imbalance, encoding).
- `algorithms/`: Model selection directives (Linear Models, Tree Ensembles, Gradient Boosting).
- `exceptions/`: Domain caveats, data leakage guardrails, and regulatory constraints.

## Trust & Provenance
Every concept in this bundle carries explicit `sources` with file paths and page numbers, enabling deterministic citation and groundedness verification.
