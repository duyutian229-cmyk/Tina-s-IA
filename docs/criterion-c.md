# Criterion C — System Overview

## System Overview

## Data and Database Design

The proposed database design contains five core tables: `DRINK`, `ORDERS`, `MUSIC_REQUEST`, `TRACK` and `TRACK_TAG`. These cover the drink menu, customer inputs, playback requests and music metadata. Each order stores one optional ambience value directly. `FEEDBACK` is an optional extension and is not required for the core system.

### Proposed Database Design — ERD

The following ERD shows the proposed database for the completed system. It is a design diagram, not a diagram of the current prototype: the prototype currently has only an `orders` table containing an ID, drink text, nickname and creation time.

```mermaid
erDiagram
    direction LR
    DRINK ||--o{ ORDERS : selected_for
    ORDERS ||--o| MUSIC_REQUEST : produces
    MUSIC_REQUEST }o--|| TRACK : selects
    TRACK ||--o{ TRACK_TAG : has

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
        string ambience
    }

    MUSIC_REQUEST {
        int request_id PK
        int order_id FK, UK
        int track_id FK
        string status
        float priority
        datetime submitted_at
        datetime started_at
        datetime completed_at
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
        string tag_name PK
        float intensity
    }
```

*Figure C1. Proposed database design. The left-to-right reading order is `DRINK → ORDERS → MUSIC_REQUEST → TRACK → TRACK_TAG`; the relationship symbols show cardinalities, not execution order.*

`DRINK` holds the menu. `ORDERS` stores the selected drink, required nickname, creation time, optional weather and one optional ambience preference. `MUSIC_REQUEST` connects an order to its recommended track and stores playback status, priority and timestamps. `TRACK` stores approved-song details and file paths. `TRACK_TAG` stores each track's named metadata tags and their intensities without a separate tag catalogue.

### Relationships and Constraints

| Relationship | Cardinality and meaning |
| --- | --- |
| DRINK → ORDERS | One drink can appear in zero or many orders; each order selects exactly one drink. |
| ORDERS → MUSIC_REQUEST | An order has zero or one request; each request belongs to exactly one order. A unique order_id prevents duplicate requests for the same order. |
| MUSIC_REQUEST → TRACK | Each request selects exactly one track; a track can be selected by zero or many requests. |
| TRACK → TRACK_TAG | A track can have zero or many metadata records; each metadata record belongs to exactly one track. |

`TRACK_TAG` uses `(track_id, tag_name)` as its composite primary key, preventing duplicate tags for the same track. Only `track_id` is a foreign key; `tag_name` is stored as text. Tag names and allowed ambience values will be defined consistently in the application. All foreign keys must reference existing parent records. `ambience` and `weather_code` may be NULL when not supplied or unavailable. `started_at` and `completed_at` may be NULL before those playback stages. `nickname` must be non-empty after trimming, as required by SC1. Requests use waiting, playing and completed states. The recommendation must select only approved tracks.

### Priority Scheduling with Aging

`MUSIC_REQUEST.priority` stores the request's base priority. At each scheduling decision, the algorithm calculates an effective priority using its current waiting time:

```text
waiting_seconds = current_time - submitted_at
effective_priority = priority + waiting_seconds * aging_factor
```

The scheduler selects among waiting requests using effective priority. The base-priority rule, aging factor and tie-breaking rule still need to be defined and tested. Storing base priority separately from the calculated aging contribution avoids applying aging repeatedly to an already increased value. Queue position is calculated from the current scheduling order rather than stored permanently.

### Optional Extension — FEEDBACK

If feedback is implemented, it can be stored in a separate table connected to `MUSIC_REQUEST`. It is outside the five-table core and does not change the main ERD above.

```mermaid
erDiagram
    direction LR
    MUSIC_REQUEST ||--o{ FEEDBACK : may_receive
    FEEDBACK {
        int feedback_id PK
        int request_id FK
        int rating
        datetime created_at
    }
```

*Figure C2. Optional proposed feedback extension. Rating rules and submission limits remain to be decided. Feedback does not directly stop or skip public playback.*

Track labels, their intensity scale and the drink-to-tag mapping still need to be defined before recommendation is implemented. This ERD uses crow's-foot cardinalities; compare its notation with the actual textbook section 3.2 before final submission.

## Algorithm Design

## User Interface Design

## Testing Strategy
