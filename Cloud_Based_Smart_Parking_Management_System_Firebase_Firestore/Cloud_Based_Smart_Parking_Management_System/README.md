# Cloud-Based Smart Parking Management System — Firebase Firestore edition

This project keeps the existing Flask website features and stores application data in your **Firebase Cloud Firestore** database instead of SQLite/MySQL.

## Features retained

- User registration, login, logout, and profile
- Admin dashboard and user list
- Parking slot listing, add/update/delete, and availability status
- Time-based booking conflict checks and booking cancellation
- Automatic estimated fee and final fee calculation at checkout
- QR ticket download for each booking
- Payment history/status with a clearly labelled demo-payment fallback
- Optional Razorpay checkout when valid keys are configured
- Optional email notifications (SMTP) and SMS notifications (Twilio)
- Admin booking completion and sensor simulation
- Optional sensor endpoint at `/api/sensor`

## 1. Create/download the Firebase service-account key

1. Open https://console.firebase.google.com/ and select your existing Firebase project.
2. Open **Project settings → Service accounts → Firebase Admin SDK**.
3. Click **Generate new private key** and download the JSON file.
4. Put the JSON file in this project folder and rename it `serviceAccountKey.json`.
5. In Firebase Console, open **Firestore Database** and make sure Cloud Firestore has been created in this project.

**Keep the service-account JSON private. Never place it in `static/`, never commit it to GitHub, and never share it in screenshots or chat.** The app reads it on the server only. If you keep it somewhere else, set `FIREBASE_CREDENTIALS` in `.env` to its full path.

## 2. Run on Windows

1. Extract the ZIP file.
2. Confirm `serviceAccountKey.json` is inside the project folder.
3. Double-click `run_windows.bat`.
4. Wait for package installation and Flask startup.
5. Open http://127.0.0.1:5000 in your browser.

The batch file creates a virtual environment, installs dependencies, and starts the app. If Windows blocks the file, open Command Prompt in this folder and run `run_windows.bat`.

## 3. Demo accounts

- Admin: `admin` / `Admin@123`
- User: `demo` / `User@123`

Change these demo passwords before using the application beyond a classroom demo. New users can register through the website. The first run creates the sample accounts and 12 slots only if the corresponding Firestore collections are empty/records are missing.

## 4. Firestore collections

The app creates and uses `users`, `parking_slots`, `bookings`, `payments`, `parking_events`, and `app_metadata`. See `FIRESTORE_STRUCTURE.md` for fields and purpose. No SQLite database file or MySQL server is used by this version.

## 5. Optional services

Copy `.env.example` to `.env` and configure only the services you want:

- **Razorpay:** set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` to test credentials first. Without these, the app records a visibly labelled demo payment and does not charge money.
- **Email:** configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM`.
- **SMS:** configure Twilio account SID, auth token, and sender number.
- **Sensor API:** set `SENSOR_API_KEY` and pass it as the `X-API-Key` header.

If optional credentials are blank, the core parking app still works; the corresponding external notification or real payment is not performed.

## Important notes

- This is a student/demo project. The Admin SDK uses privileged server-side access to Firestore; protect the service-account key and server environment.
- Do not store plaintext passwords. The app stores Werkzeug password hashes.
- Booking conflict checks are performed by the app; for a public production system, add stronger transactional/concurrency controls, rate limiting, CSRF protection, and proper deployment security.
- Do not upload the service-account JSON with the ZIP when sharing the project.
