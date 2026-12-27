# Product case · AI-enabled enterprise design reuse
## Problem
One-off business UI patterns repeatedly emerge outside the standard design system. The organization pays repeatedly to discover, interpret and implement essentially similar solutions. Designers lack a lightweight way to capture intent and review reusable knowledge.
## Proposed solution
Capture evidence and a short statement, propose categories, identify related evidence, place candidates in an explicit review queue, and make reviewed assets searchable with context and limitations. Record subsequent real reuse separately.
## Product ownership and design choices
- A short submission replaces a lengthy asset-entry form; incomplete records can remain pending.
- Original evidence and audit history stay attached to the asset; approval is not a UI-only state.
- Exact evidence+description duplicates cannot enter the approved collection twice.
- The candidate assistant cannot autonomously approve an asset.
- One-off solutions remain distinct from mandatory design standards.
## Demo walkthrough
Use an original synthetic screenshot: capture an example task recovery pattern, check its suggested category, approve with review notes, retrieve with a keyword and record a second synthetic scenario. The demo illustrates mechanics, not actual business savings. 
## Roadmap / limitations
V0.1 covers the local loop using deterministic classification and optional local AI suggestions. The owner confirmed browser workflow and screenshot recognition on 2026-12-27; detailed inference logs and accuracy are not independently verified. Enterprise roles, semantic retrieval and separately tested components are roadmap items. Real-world accuracy, adoption and savings are not measured.
