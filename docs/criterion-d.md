# Criterion D


## Initial OOP Refactor — 23 October 2026

The prototype now represents a saved order as an `Order` object. `OrderRepository.create()` inserts the input, reads the saved record (including its generated ID and timestamp) and calls `Order.from_row()`. `OrderRepository.get()` reconstructs an object from an existing record or returns None if the ID is absent. `Order.to_dict()` preserves the current customer response fields.

This separates database access from the HTTP handler and gives a concrete record-to-object conversion without introducing inheritance. The current class uses drink text to match the existing schema; the proposed drink_id-based model remains a future migration. Repository connections are explicitly closed after transactions.

Four automated checks use a temporary database and mocked audio to verify persistence/object reconstruction, valid submissions, rejected nicknames and saved orders when audio fails. These checks do not prove LAN behaviour or real speaker output. The proposed recommendation and scheduling classes are not implemented.
