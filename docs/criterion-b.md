# Criterion B — Planning

## Progress Plan

This revised plan is dated 15 October 2026. It records the current prototype separately from future work. Planned dates and hours below are estimates, not completed work. The school dates previously recorded in this project are 30 November 2026 for the written draft and 18 January 2027 for the final product and documentation; confirm them against the school's current instructions before submission.

### Current Progress

| Area | Completed work | Remaining work or evidence |
| --- | --- | --- |
| Prototype | Flask form, required-nickname validation, SQLite order storage and server-side test audio | Phone access on the LAN, five-request test and saved demonstration evidence |
| Criterion A | Problem scenario, computational context and eight measurable success criteria; revised for a stronger technical focus | Student review and teacher feedback |
| Database design | Proposed ERD with five core tables and an optional feedback extension, explained in Criterion C | Check textbook 3.2 notation; define metadata; implement schema |
| Recommendation and scheduling | Overall direction established | Scoring, queue, finite playback and priority/aging implementation |
| Documentation and testing | Initial development notes | Test records, implementation justification, evaluation and final demonstration |

### Planned Tasks, Dependencies and Deliverables

Hours are provisional working-time estimates. Approximately 6–8 hours per week are reserved; update the plan with actual dates and time as work proceeds.

| ID | Planned dates | Task | Dependency | Estimated hours | Expected deliverable |
| --- | --- | --- | --- | ---: | --- |
| P1 | 15–18 Oct 2026 | Revise Criterion A and explain database components and ERD | Existing prototype and eight success criteria | 4 | Reviewed A draft and proposed ERD |
| P2 | 19–25 Oct | Verify LAN access; agree track labels, input profiles and finite playback rules | P1 | 6 | Phone submission evidence and documented design decisions |
| P3 | 26 Oct–8 Nov | Implement the five core tables; import approved tracks and tags; store one optional ambience value per order and base priority per music request | P2 | 12 | Working schema and linked records; persistence checks |
| P4 | 9–22 Nov | Implement weighted ranking, absent-context handling and finite playback for one request | P3 | 12 | One-customer recommendation-to-playback demonstration; scoring and timing tests |
| P5 | 23–30 Nov | Review A and B, incorporate feedback and retain a buffer for P3–P4 issues | P1–P4 | 6 | Written draft and updated progress record by 30 Nov |
| P6 | 1–6 Dec | Extend the single-request flow into a multi-request queue; update playback states and implement FIFO scheduling | P4 | 6 | Five requests receive distinct playback turns |
| P7 | 7–13 Dec | Implement current-track and own-position polling | P6 | 6 | Customer status display and update-latency evidence |
| P8 | 14–20 Dec | Implement priority and aging; compare with FIFO and test concurrent submissions | P6; integrate P7 | 8 | Fairness results and working core-system demonstration |
| P9 | 21–27 Dec | Complete system-design documentation and integration tests; add optional weather only if the core is stable | P8 | 6 | Criterion C draft; integration results; weather-failure test if added |
| P10 | 28 Dec–3 Jan 2027 | Test all eight success criteria and fix failures | P8–P9 | 8 | Input, expected result, actual result and evidence for each criterion |
| P11 | 4–10 Jan | Write development justification and evaluation; record the demonstration | P10 and continuous development notes | 8 | Criteria D–E drafts and recorded demonstration |
| P12 | 11–17 Jan | Review all documents, verify the packaged program and organise references and source-code appendix | P11 | 8 | Submission-ready product and documentation |
| P13 | 18 Jan | Final completeness check and school submission | P12 | 2 | Final deliverables submitted |

Screenshots, actual test results, problems and reasons for implementation choices will be recorded during development. The status of each task must be updated honestly; planned work must not be marked completed without evidence. Feedback and online learning are optional extensions outside the eight current success criteria. If the core system is not demonstrable by 20 December, extensions will be deferred so testing and documentation can be completed.

## Actual Progress Record

| Date | Work recorded | Evidence or limitation |
| --- | --- | --- |
| 29 Sep 2026 | Earlier prototype experiments documented retrospectively: nickname checks, order storage, audio playback and stop control | See Plan/05_开发日志.md; this entry does not claim all experiments happened that day |
| 15 Oct 2026 | Criterion A revised for technical focus; proposed ERD simplified to five core tables, one optional ambience per order and stored base priority; feedback kept optional; progress plan rewritten with dates and dependencies | Document changes only; actual database unchanged; no new runtime features or tests completed |
