# Criterion B

## Problem Decomposition

## System Architecture

## Database ERD

The following ERD shows the proposed database for the completed system. It is a design diagram, not a diagram of the current prototype: the prototype currently has only an `orders` table containing an ID, drink text, nickname and creation time.

```mermaid
erDiagram
    DRINK ||--o{ ORDERS : selected_for
    ORDERS ||--o{ ORDER_AMBIENCE : has
    AMBIENCE_TAG ||--o{ ORDER_AMBIENCE : selected_as
    ORDERS ||--o| MUSIC_REQUEST : produces
    TRACK ||--o{ MUSIC_REQUEST : selected_for
    TRACK ||--o{ TRACK_TAG : has
    AMBIENCE_TAG ||--o{ TRACK_TAG : describes

    DRINK {
        int drink_id PK
        string name
    }

    ORDERS {
        int order_id PK
        int drink_id FK
        string nickname
        datetime created_at
        string weather_code
    }

    AMBIENCE_TAG {
        int tag_id PK
        string name
    }

    ORDER_AMBIENCE {
        int order_id PK, FK
        int tag_id PK, FK
    }

    TRACK {
        int track_id PK
        string title
        string artist
        string file_path
        boolean is_approved
    }

    TRACK_TAG {
        int track_id PK, FK
        int tag_id PK, FK
        float intensity
    }

    MUSIC_REQUEST {
        int request_id PK
        int order_id FK, UK
        int track_id FK
        string status
        datetime submitted_at
        datetime started_at
        datetime completed_at
    }
```

`DRINK` holds the menu; `ORDERS` holds each customer's drink, required nickname and submission time. `weather_code` is optional and remains empty when weather is unavailable. `ORDER_AMBIENCE` links an order to zero or more selected `AMBIENCE_TAG` values, so a customer can choose multiple preferences or none. `TRACK` holds the music collection; `TRACK_TAG` links each track to its ambience tags and match intensities. `MUSIC_REQUEST` records the selected track and playback status for an order. Each order can have at most one music request, while a track can be selected by many requests. Queue position and waiting-time priority are calculated from request status and timestamps rather than stored as permanent fields.

## UI Wireframes

## Progress Plan (Provisional)

This plan covers the whole IA project. Week numbers are estimates counted from the first full week after this planning stage; they are not school deadlines. The sequence follows the development order in `project-plan.md`. Actual dates, completed work and any changes to the plan will be recorded as development continues.

| Planned time | Task | Expected outcome or evidence |
| --- | --- | --- |
| Current stage | Review the existing Flask form, SQLite order storage and server-side audio prototype; prepare Criterion A and the proposed database ERD. | Working prototype and initial design documents. The full database, recommendation and scheduling systems are not implemented yet. |
| Week 1 | Test access from multiple devices on the café's local network; sketch the system architecture and customer pages. | LAN test notes and design sketches. |
| Weeks 2–3 | Implement the database schema, drink menu, approved track library and track tags; store optional multiple ambience preferences. | Orders, music metadata and selected preferences can be saved and retrieved. |
| Weeks 4–5 | Implement weighted track ranking with `score()` using the drink and available context. Test the result when optional context is absent. | Recommended tracks, explicit scoring weights and recommendation tests. |
| Week 6 | Create the music-request queue using FIFO first; replace the looping test audio with a finite playback turn for each request. | Multiple requests can receive separate playback turns through the shared speaker. |
| Weeks 7–8 | Add priority and waiting-time aging to the scheduler; compare its behaviour with FIFO. | Scheduling logic and a fairness test with five waiting requests. |
| Week 9 | Show the current track and each customer's queue position on the web page; test updates from multiple phones. | Working status page and update-time test results. |
| Week 10 | Add server-side weather retrieval as an optional context source. If retrieval fails, recommend music without a weather factor. | Successful and failed weather-request test results. |
| Weeks 11–12 | Integrate the modules, test all eight Criterion A success criteria and fix issues found. | Test evidence, bug fixes and a record of any unmet criteria. |
| Week 13 | Assemble Criteria B–E, the demonstration and final project evidence. | Submission-ready documentation and demonstration materials. |

Screenshots, test results and changes to the design should be recorded during each development stage, rather than collected only in Week 13. Customer feedback and online learning remain optional extensions; they are not dependencies for the core system or its success criteria.
