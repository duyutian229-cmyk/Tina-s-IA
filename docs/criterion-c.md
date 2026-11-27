# Criterion C — System Overview

## System Overview

Implementation update: 27 November 2026. The program now implements five core tables, `Order` and `Track` objects, approved-library import, weighted recommendation, a single FIFO playback worker, live status polling, local staff controls and retry-safe submissions. Proposed ERD and target UML diagrams remain design references; they do not claim that every target class or field is implemented. Priority scheduling with aging, weather input and feedback are not implemented.

| Component | Implemented behavior |
| --- | --- |
| Customer page | Drink, required nickname, optional ambience; saved order, recommendation reason, match score and playback state |
| Staff page | Localhost-only speaker controls, FIFO queue and failed requests; customers on other devices cannot operate these endpoints |
| Recommendation | User-defined drink/tag mapping, explicit weights and deterministic tie-breaking; explanation saved when the order is created |
| Submission | A browser-generated UUID identifies one attempt; a SQLite transaction and unique index return the same order on retries |
| Playback | Full-track FIFO, playing/completed/failed states, one local worker lock, persistent off/resume control |
| Database | Schema v3 backs up existing data before adding nullable submission key and recommendation-decision JSON fields |


## Data and Database Design

The proposed database design contains five core tables: `DRINK`, `ORDERS`, `MUSIC_REQUEST`, `TRACK` and `TRACK_TAG`. These cover the drink menu, customer inputs, playback requests and music metadata. Each order stores one optional ambience value directly. `FEEDBACK` is an optional extension and is not required for the core system.

### Proposed Database Design — ERD

The following ERD remains the **proposed database design**. All five core tables now exist, but the implementation retains `orders.id` and the legacy drink text for compatibility, alongside `drink_id`. It also adds `orders.submission_key` (unique when present), `orders.recommendation_details` (a JSON decision snapshot), and `music_request.error_message`. These implementation details are not shown in the original target diagram. Historical records may have no submission key or explanation.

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

`TRACK_TAG` uses `(track_id, tag_name)` as its composite primary key, preventing duplicate tags for the same track. Only `track_id` is a foreign key; `tag_name` is stored as text. Tag names and allowed ambience values will be defined consistently in the application. All foreign keys must reference existing parent records. `ambience` and `weather_code` may be NULL when not supplied or unavailable. `started_at` and `completed_at` may be NULL before those playback stages. `nickname` must be non-empty after trimming, as required by SC1. Implemented requests use waiting, playing, completed and failed states. The recommendation must select only approved tracks.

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

Tina supplied calm/warm/bright ratings on a 0–2 scale; stored intensities divide these values by two. Latte uses warm and bright, Americano uses calm and bright, and Cold Brew uses calm. This ERD uses crow's-foot cardinalities; compare its notation with the actual textbook section 3.2 before final submission.

## Object-Oriented Design and UML

### Initial Prototype Classes — Historical Snapshot

An `Order` instance represents one database record. `OrderRepository` performs SQL and converts each retrieved row into an object through `Order.from_row()`. The Flask route asks the repository to create an order, then serialises that object for the existing customer page. No inheritance is needed for these responsibilities.

```mermaid
classDiagram
    class Order {
        +int order_id
        +str drink
        +str nickname
        +str created_at
        +from_row(row) Order
        +to_dict() dict
    }
    class OrderRepository {
        +database_path
        +create(drink, nickname) Order
        +get(order_id) Order_or_None
    }
    OrderRepository ..> Order : creates from database rows
```

*Figure C3. Initial prototype class structure in models.py and order_repository.py. The prototype uses drink text and the existing database column id; Order.order_id maps to that column.*

### Proposed Target Classes

```mermaid
classDiagram
    class Drink {
        +int drink_id
        +str name
    }
    class Order {
        +int order_id
        +int drink_id
        +str nickname
        +datetime created_at
        +str weather_code
        +str ambience
    }
    class MusicRequest {
        +int request_id
        +int order_id
        +int track_id
        +str status
        +float priority
        +datetime submitted_at
        +datetime started_at
        +datetime completed_at
        +effective_priority(now, aging_factor) float
    }
    class Track {
        +int track_id
        +str title
        +str artist
        +str file_path
        +bool is_approved
    }
    class TrackTag {
        +int track_id
        +str tag_name
        +float intensity
    }
    class RecommendationService {
        +recommend(order, tracks, tags) Track
    }
    class Scheduler {
        +choose_next(waiting_requests, now) MusicRequest
    }
    class AudioPlayer {
        +play(file_path)
        +is_busy() bool
    }
    Drink "1" -- "0..*" Order : selected in
    Order "1" -- "0..1" MusicRequest : produces
    Track "1" -- "0..*" MusicRequest : selected by
    Track "1" -- "0..*" TrackTag : described by
    RecommendationService ..> Order : reads input
    RecommendationService ..> Track : ranks approved candidates
    RecommendationService ..> TrackTag : reads metadata
    Scheduler ..> MusicRequest : ranks waiting objects
    Scheduler ..> AudioPlayer : controls playback
```

*Figure C4. Proposed target UML. The five data classes correspond to ERD records; service classes describe processing responsibilities and do not require database tables. These target classes and methods are not all implemented.*

The current implementation uses `OrderRepository` for order persistence, `MusicLibrary` for approved `Track` objects and tags, `RecommendationService` for scoring, `PlaybackRepository` for queue transactions and `PlaybackWorker`/`AudioPlayer` for the shared speaker. `Order` now includes ambience, drink ID and its saved recommendation. Menu and playback-query results still use dictionaries; the target `Drink`, `TrackTag`, `MusicRequest` and `Scheduler` classes are not all implemented. Both drink text and `drink_id` are stored for compatibility. The target UML above must therefore remain labelled proposed.

## System Flow and Module Detail

### Implemented Overall System Flow

```mermaid
flowchart TD
    Start([Start server]) --> Setup[Initialise database and one playback worker]
    Setup --> Submit[Receive order input and submission UUID]
    Submit --> Validate{Valid input?}
    Validate -->|No| Error[Return validation error]
    Validate -->|Yes| Recommend[Rank available approved tracks and prepare explanation]
    Recommend --> Transaction[Begin immediate database transaction]
    Transaction --> Exists{Submission UUID already saved?}
    Exists -->|Same input| Existing[Return existing order without creating another request]
    Exists -->|Different input| Conflict[Return conflict error]
    Exists -->|No| Save[Save order and explanation; create waiting request if track available]
    Save --> Result[Commit and return order]
    Existing --> Page[Customer page displays saved status and polls]
    Result --> Page
    Setup --> Worker{Player paused?}
    Worker -->|Yes| Delay[Wait and check again]
    Worker -->|No| Queue{FIFO request available?}
    Queue -->|No| Delay
    Queue -->|Yes| Play[Claim request; play once; record completed or failed]
    Play --> Worker
    Delay --> Worker
    Setup --> Staff[Local staff page: stop or resume shared player]
    Staff --> Worker
    Page --> Read[Read current song and own queue position without resubmitting]
```

*Figure C5. Implemented flow. Recommendation is prepared before the order/request transaction. The transaction checks the UUID again so simultaneous retries cannot create duplicates. Only the worker owns audio playback; stop/resume controls are restricted to the café computer.*

### Recommendation Module

```mermaid
flowchart TD
    Input([Validated drink and optional ambience]) --> Profile[Read drink tag profile and configured weights]
    Profile --> Tracks[Load available approved Track objects with tag values]
    Tracks --> Each[Calculate match score for each playable candidate]
    Each --> Rank[Rank by score descending]
    Rank --> Tie[Break score ties to 12 decimal places by lowest track ID]
    Tie --> Output([Return selected Track or no candidate])
```

*Figure C6. Implemented recommendation subflow. Drink score is the mean of its associated tag values. Without ambience, only drink score is used; with ambience, the initial weights are 0.5 drink and 0.5 ambience. The selected score, factor weights, candidate count, tie information and explanation are saved with the order. These are manual metadata matches, not learned probabilities. Weather is not included.*

### Scheduling and Playback Module

```mermaid
flowchart TD
    Input([Waiting requests]) --> Priorities[Calculate effective priority from base priority and waiting time]
    Priorities --> Rank[Rank descending; break ties by submission time then request ID]
    Rank --> Claim[Atomically claim next request and mark it playing]
    Claim --> Audio[Start finite server-side playback]
    Audio --> Started{Playback started successfully?}
    Started -->|No| Problem[Record error; release player and apply an agreed recovery rule]
    Started -->|Yes| Busy{Track still playing?}
    Busy -->|Yes| Wait[Wait before checking playback]
    Wait --> Busy
    Busy -->|No| Complete[Mark completed and save completion time]
    Complete --> End([Return to queue check])
    Problem --> End
```

*Figure C7. Proposed priority/aging subflow, not the current FIFO implementation. The implemented worker claims the earliest waiting request in a transaction, plays it once and marks it completed or failed. Missing, unapproved or undecodable files fail their own request and the queue continues. Turning music off returns an interrupted request to waiting; explicit resume restarts its song from the beginning. An unexpected worker failure is reported as unavailable and can be recovered by restarting the server.*

FIFO is implemented as the baseline, using submission time then request ID. Equal base priorities with one common aging factor produce arrival-order ranking, so meaningful priority differences require a justified base-priority rule. The formula alone does not demonstrate starvation prevention or SC5; both need tests. Queue positions use the same ordering and tie-break rules as the scheduler.

## User Interface Design

### Proposed Order Page

```text
+--------------------------------------------------+
| Café music                                       |
| Drink *       [Latte                     v]       |
| Nickname *    [___________________________]       |
| Ambience      [No preference             v]       |
|                Choose at most one; optional.      |
|                                                  |
| [Submit order]                                   |
| <Input error or submission connection message>    |
+--------------------------------------------------+
```

*Figure C8. Proposed order-page wireframe. Ambience options depend on the agreed labels. The current form has drink and nickname only.*

The drink must be a menu option; nickname cannot be empty or whitespace-only. Valid nickname characters and length remain unrestricted. Errors preserve entered values. Submission saves the order and requests recommendation, then opens the status view using the returned order ID. The page does not directly interrupt current playback. Weather, if added, is retrieved by the server.

### Proposed Customer Status Page

```text
+--------------------------------------------------+
| Order #<order_id>                                 |
| Drink: <drink>          Nickname: <nickname>       |
| Recommended music: <title>                        |
|                                                  |
| Currently playing: <title or idle>                |
| Your request: <waiting / playing / completed>     |
| Your position: <number when waiting>              |
| <Status update or connection error message>       |
+--------------------------------------------------+
```

*Figure C9. Proposed status view, reached after a successful recommendation. Polling updates status without resubmitting the order. Only waiting requests show a queue number; playing and completed requests show their state. There are no public stop, skip or replay controls.*

Implemented navigation: order form → saved order and live status in the same page. Invalid input stays on the form. With no available approved file, the order is saved without a music request. The customer page polls every second; the three-second success criterion still needs actual LAN measurement.

The same computer can open `/staff` through localhost to view up to 100 active/failed requests and use Turn off music / Resume music. LAN customer devices are denied access to the staff page and control endpoints; forwarded-address headers are not trusted. Local control POSTs also require a per-process token from the staff page, and requests with another Origin are rejected. This prototype uses local computer access rather than staff accounts. Refreshing an old staff tab after a server restart renews its control token.

A submission UUID is kept in the browser tab's session storage while the outcome is unknown. A failed response leaves the same attempt available for retry, including after a page refresh. Its fields stay locked to avoid changing the payload under the same UUID. The database transaction returns the original order for a repeated UUID and rejects changed inputs with HTTP 409. A confirmed order clears the pending attempt; a deliberately new order receives a new UUID. Older scripts without a UUID remain supported and do not receive this retry guarantee. If browser storage is blocked, the in-memory retry key survives only until the page is reloaded.

## Testing Strategy

Automated tests use temporary databases and fake audio to check object conversion, input validation, recommendation, FIFO completion, failure handling, exclusive worker ownership, persistent pause, migration backups, staff access boundaries, concurrent unique orders and concurrent retries. Browser integration uses short WAV files through pygame with SDL dummy output; this verifies state transitions rather than audible playback. Physical phone/LAN timing, actual speaker output, client acceptance and the future priority/aging policy still require separate evidence. Automated passing tests alone do not establish all SC1–8.
