# Firestore database structure

This project uses Firebase Cloud Firestore. The app creates these collections and starter documents automatically when it first runs:

- `users`: user ID, full name, email, username, password hash, role, phone, created time.
- `parking_slots`: slot ID, slot number, vehicle type, status, hourly rate, zone.
- `bookings`: booking ID/reference, user ID, slot ID, reserved times, actual entry/exit, status, estimated/final fee.
- `payments`: payment ID, booking ID, amount, method, status, transaction reference.
- `parking_events`: event ID, sensor ID, slot ID, occupancy status, event time.
- `app_metadata`: counter document used to allocate numeric IDs for compatibility with existing Flask page URLs.

Firestore security is handled by the Firebase Admin SDK on the server. Never expose the service-account JSON to browsers, commit it to source control, or send it to anyone. The Admin SDK bypasses Firestore client security rules, so protect the server and credentials.

The first run creates 12 sample parking slots plus `admin` and `demo` demo accounts only if those records do not already exist. Change demo passwords before real deployment.
