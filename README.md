# 🎓 CampusOne – Student Management System

CampusOne is a web-based Student Management System designed to simplify and organize academic administration. It provides a modern dashboard for managing student records, courses, departments, attendance, and examinations.

## 📌 Project Overview

CampusOne aims to make student data management easier, faster, and more organized through a user-friendly web interface and a database-driven backend.

## ✨ Features

- 📊 Modern Dashboard
![CampusOne Dashboard](screenshots/dashboard.png)
- 👨‍🎓 Student Management
![Students Directory](screenshots/students.png)
- 📚 Course Management
![Course Management](screenshots/courses.png)
- 🏢 Department Management
![Department Management](screenshots/departments.png)
- 📅 Attendance Management
![Attendance Management](screenshots/attendance.png)
- 📝 Examination Management
![Examination Management](screenshots/examinations.png)
- Login Page
![Login Page](screenshots/login.png)
- 🔍 Student Record Search
- ✏️ Create, Read, Update, and Delete (CRUD) Operations
- 🗄️ MySQL Database Integration
- 📱 Responsive User Interface

## 🛠️ Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Django | Web framework |
| MySQL | Database management |
| HTML5 | Web page structure |
| CSS3 | Styling and responsive design |
| JavaScript | Frontend interactivity |
| Git & GitHub | Version control |

## 📂 Project Structure

```text
CampusOne/
│
├── backend/
│   ├── manage.py
│   ├── templates/
│   ├── static/
│   └── students/
│
├── .gitignore
└── README.md
```

*Note: The structure above is illustrative. Update it to match your actual folders.*

## ⚙️ Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/shreyas-1123/CampusOne.git
cd CampusOne
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

### 3. Activate Virtual Environment

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install Dependencies

```bash
pip install -r backend/requirements.txt
```

### 5. Configure MySQL Database

- Install and start MySQL Server.
- Create the required database.
- Configure database credentials using environment variables.
- Ensure credentials are not committed to GitHub.

### 6. Run Database Migrations

```bash
cd backend
python manage.py migrate
```

### 7. Start the Development Server

```bash
python manage.py runserver
```

Open in your browser:

http://127.0.0.1:8000/

## 🎯 Project Objective

The main objective of CampusOne is to provide a centralized platform for managing student-related academic information efficiently while reducing manual administrative work.

## 🔮 Future Scope

- Role-Based Access Control
- Student and Teacher Portals
- Email Notifications
- Online Result Generation
- Cloud Deployment
- Enhanced Security

## 👨‍💻 Developer

**Shreyas Mulik**

B.E. Information Technology

## 📄 License

This project was developed for academic and learning purposes.
