# Criterion A — Problem Specification

## Problem scenario

Customers in a café may request different music after selecting their drinks, but the café has one shared speaker. The system must recommend approved tracks, manage simultaneous requests fairly and show each customer's playback status. It manages music requests rather than drink preparation or payments.

## Computational context

A Python Flask server accepts HTTP requests from phone browsers on the café's local network, allowing customers to participate without installing an app. It validates inputs and gives each order an identifier. SQLite is suitable because orders, track metadata and playback requests require relational queries and persistent storage, without a separate database server. A weighted scoring algorithm ranks approved tracks against the drink and available context; missing optional context does not prevent recommendation. A scheduler manages the single playback resource, using waiting-time aging to increase older requests' priority. The server uses pygame to play finite tracks through the shared speaker. JavaScript HTTP polling retrieves the current track and each customer's queue position. These mechanisms support multiple clients while keeping playback centrally controlled.

## Success criteria

1. The system must accept a drink and a required nickname, reject empty or whitespace-only nicknames with a clear message, and accept other characters without a length limit.
2. It must accept five customer requests within ten seconds on the same local network, assigning each order a unique identifier.
3. It must recommend a track using stored metadata, the drink and supplied context, including when optional context is absent.
4. It must rank tracks using explicit weights and return a recommendation within two seconds on the demonstration laptop.
5. For five requests waiting together, each must receive a playback turn by the end of the fifth completed track.
6. Each customer's page must show the current track and their own queue position within three seconds of a server-side change.
7. It must retain each order's input, selected track and timestamps in SQLite after a restart.
8. Only tracks in the café's approved collection may play, through the shared speaker.
