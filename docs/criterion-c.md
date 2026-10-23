# Criterion C — System Overview

## System Overview

Design revision: 23 October 2026, updating the database design, OOP/UML, module-level system flow and web wireframes. The ERD and target diagrams describe proposed features. The current prototype implements input submission, order persistence and fixed test audio only.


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

## Object-Oriented Design and UML

### Implemented Prototype Classes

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

*Figure C3. Implemented prototype class structure in models.py and order_repository.py. The prototype uses drink text and the existing database column id; Order.order_id maps to that column.*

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

The existing `OrderRepository` is the first persistence component. Retrieval of drinks, tracks, tags and music requests will also convert records into the corresponding objects when those tables are implemented. Their repository interfaces remain to be designed. Optional weather and ambience attributes may be None. Moving from prototype Order.drink to target Order.drink_id requires a future migration; this revision does not change the real database.

## System Flow and Module Detail

### Overall Proposed System Flow

```mermaid
flowchart TD
    Start([Start server]) --> Setup[Initialise database access and one playback worker]
    Setup --> Submit[Submission handler: receive order]
    Setup --> Worker[Playback worker: inspect queue]
    Setup --> Poll[Status handler: receive periodic browser query]
    Submit --> Validate{Valid required input and selections?}
    Validate -->|No| Error[Return clear error; retain form inputs]
    Validate -->|Yes| Save[Repository saves order and returns Order object]
    Save --> Recommend[[Recommendation module]]
    Recommend --> Available{Approved playable candidate available?}
    Available -->|No| NoTrack[Return unavailable message; do not queue unplayable music]
    Available -->|Yes| Request[Save MusicRequest with selected track, priority and waiting state]
    Request --> Result[Return order identifier and recommendation]
    Result --> Page[Browser displays status page and polls]
    Page --> Poll
    Worker --> Queue{Waiting request available?}
    Queue -->|No| Delay[Wait before checking again]
    Delay --> Worker
    Queue -->|Yes| Schedule[[Scheduling and playback module]]
    Schedule --> Worker
    Poll --> Read[Read current track and own request; calculate queue position]
    Read --> Reply[Return status for browser display]
```

*Figure C5. Proposed overall flow. HTTP submission and status handlers operate alongside a single playback worker; the status page does not wait for playback to finish. The worker is not implemented yet.*

### Recommendation Module

```mermaid
flowchart TD
    Input([Order object]) --> Profile[Map drink and available ambience or weather to a weighted profile]
    Profile --> Tracks[Load approved tracks and their TrackTag objects]
    Tracks --> Each[Calculate match score for each playable candidate]
    Each --> Rank[Rank by score descending]
    Rank --> Tie[Apply a defined deterministic tie-break rule]
    Tie --> Output([Return selected Track or no candidate])
```

*Figure C6. Proposed recommendation subflow. When optional context is absent, scoring uses the drink and remaining factors. Tag definitions, intensity scale, weights, drink mapping and tie-break rule must be finalised before implementation.*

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

*Figure C7. Proposed scheduling subflow. One worker must own playback; selection and state updates need safe database transactions. Recovery/retry rules for failed audio remain to be designed, including whether an additional failure state is required.*

FIFO will be implemented first as a baseline. Equal base priorities with one common aging factor produce arrival-order ranking, so meaningful priority differences require a justified base-priority rule. The formula alone does not demonstrate starvation prevention or SC5; both need tests. Queue positions use the same ordering and tie-break rules as the scheduler.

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

Proposed navigation: order form → successful submission → status view. Invalid input stays on the form. If no approved playable track is available, show the unavailable message rather than a queue position. The current prototype's Stop Test Audio button remains a development control and is not part of the target customer design. Polling cadence must allow for network and server time to meet the three-second update criterion.

## Testing Strategy

The initial OOP refactor is checked using a temporary SQLite database and mocked audio. Checks cover record-to-object conversion, persistence after reopening, unique IDs, a missing-record lookup, blank nickname rejection, unchanged response fields and the saved-order response when audio fails. These checks do not establish LAN access, real audio output or recommendation/scheduling success. Full SC1–8 tests will follow the implementation of the target system.
