# ☁️ Cloud-Based Smart Parking Management System

A smart parking management web application built using **Python, Flask and Firebase Cloud Firestore**. This project helps users find and book parking slots while allowing administrators to manage parking availability, bookings and payments through a centralized cloud-based system.

## 🚀 Features

- **User Authentication:** Registration, login and profile management.
- **Admin Dashboard:** Manage users, parking slots and bookings.
- **Parking Slot Management:** Add, update, delete and monitor parking slots.
- **Online Booking:** Book available parking slots with time-based conflict checking.
- **Automatic Fee Calculation:** Calculate estimated and final parking charges.
- **QR Code Tickets:** Generate downloadable QR tickets for bookings.
- **Payment Management:** Track payment status and payment history.
- **Cloud Database:** Store application data using Firebase Cloud Firestore.
- **Sensor Simulation:** Simulate parking sensor events and availability updates.
- **Notifications:** Optional email and SMS notification integrations.

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| Firebase Firestore | Cloud database |
| HTML5 | Frontend structure |
| CSS3 | UI styling |
| JavaScript | Frontend interactions |
| QR Code | Digital parking tickets |
| Razorpay | Optional payment integration |

## 📂 Project Structure

```text
Cloud-Based-Smart-Parking-System/
│
├── app.py
├── requirements.txt
├── run_windows.bat
├── .env.example
├── .gitignore
├── README.md
├── FIRESTORE_STRUCTURE.md
│
├── templates/
│   ├── base.html
│   ├── home.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── admin.html
│   ├── book.html
│   ├── payment.html
│   └── profile.html
│
└── static/
    └── style.css
```

## ⚙️ Installation and Setup

**1. Clone the repository**

```bash
git clone https://github.com/pavisuryag-gif/Cloud-Based-Smart-Parking-System.git
```

**2. Navigate to the project folder**

```bash
cd Cloud-Based-Smart-Parking-System
```

**3. Create a virtual environment**

```bash
python -m venv venv
```

**4. Activate the environment**

Windows:

```bash
venv\Scripts\activate
```

**5. Install dependencies**

```bash
pip install -r requirements.txt
```

**6. Configure Firebase**

- Create a Firebase project.
- Enable Cloud Firestore.
- Generate a Firebase Admin SDK service
