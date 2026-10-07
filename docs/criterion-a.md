# Criterion A

## Problem scenario

Background music is a key element of a coffee shop's atmosphere. To enhance the shop's uniqueness, this project proposes a system where the background music is determined by customers' beverage choices and other relevant factors. Customers submit their selections via mobile phones, and the system recommends music accordingly. When multiple orders arrive in quick succession, the system might suggest different songs for each, yet the shop relies on a single shared speaker. Consequently, the system must manage multiple requests, select music suited to the café environment, and ensure fair playback opportunities for waiting customers.

## Computational context

Customers participate via a browser connected to the café's local network, without installing an app. A Flask server handles requests from multiple mobile phones and controls the shared speaker system. SQLite stores linked data—including orders, song details, and music requests—ensuring records remain accessible after the program restarts. A weighted scoring algorithm recommends suitable music by comparing drink selections and available contextual information against song tags. A scheduling algorithm increases the priority of requests based on wait time, preventing new requests from repeatedly pushing older ones to the back of the queue. Selected music is played through the in-store speakers by the server. The music queue manages only the playback order, not drink preparation; likewise, the web interface does not handle payments.

## Success criteria

1. The system must accept a drink and a required nickname. It must reject an empty or whitespace-only nickname with a clear message while accepting other characters without a length limit.
2. It must accept five customer requests submitted within ten seconds on the same local network and give each order a unique identifier.
3. It must recommend a track from stored metadata using the drink and any supplied context, even when optional context is absent.
4. It must rank tracks using explicit weights and return a recommendation within two seconds on the demonstration laptop.
5. For five requests waiting together, each must receive a playback turn by the end of the fifth completed track.
6. Each customer's page must show the current track and their own queue position within three seconds of a server-side change.
7. The system must retain each order's input, selected track and timestamps in SQLite so these records remain available after a restart.
8. Only tracks in the café's approved music collection may play, and playback must come from the shared speaker.
