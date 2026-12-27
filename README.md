# 🌧️ AI-Based Early Warning and Landslide Risk Monitoring System

### An Intelligent Landslide Risk Monitoring and Early Response Prototype for North Eastern India

\<p align="center">
&#x20; \<a href="[https://landslide-early-warning-system-gold.vercel.app](https://landslide-early-warning-system-gold.vercel.app)">
&#x20;   \<strong>🚀 LIVE DEMO\</strong>
&#x20; \</a>
&#x20; \&nbsp; | \&nbsp;
&#x20; \<a href="[https://landslide-early-warning-system-x866.onrender.com/docs](https://landslide-early-warning-system-x866.onrender.com/docs)">
&#x20;   \<strong>📚 API DOCUMENTATION\</strong>
&#x20; \</a>
\</p>

\<p align="center">
&#x20; Developed by \<strong>Team Idea2Forge\</strong>
\</p>

---

## 📌 About the Project

Landslides are a major natural hazard in the North Eastern Region (NER) of India. Changing rainfall patterns, geographical conditions and environmental factors can increase landslide risks and create challenges for timely monitoring and emergency response.

**Idea2Forge** is an AI-powered prototype designed to demonstrate how machine learning, monitoring dashboards and simulated emergency response workflows can support landslide risk monitoring.

The platform uses a Random Forest classification model to demonstrate risk classification across simulated monitoring zones and provides a centralized dashboard for visualizing monitoring information, alerts and response workflows.

The project aims to demonstrate how intelligent monitoring systems can contribute to disaster preparedness and informed decision-making.

## 🎯 Problem Statement

Develop an AI-based early warning and landslide risk monitoring system for the North Eastern Region of India.

The proposed system focuses on:

- Monitoring landslide-prone zones.
- Identifying potential risk conditions.
- Classifying risk levels using machine learning.
- Visualizing monitoring information.
- Supporting structured incident and emergency response workflows.

## 💡 Our Solution

We developed a web-based monitoring platform combining:

1. A React-based frontend dashboard.
2. A FastAPI backend for application services.
3. A Random Forest machine learning classifier.
4. Simulated monitoring-zone data.
5. Risk visualization and alert workflows.
6. A scenario simulation environment.
7. Simulated emergency assistance and SOS workflows.

The system provides a unified interface to explore these capabilities.

## ✨ Key Features

| Feature                   | Description                                                              |
| ------------------------- | ------------------------------------------------------------------------ |
| 🗺️ Monitoring Dashboard  | Centralized overview of monitoring zones and risk information.           |
| 🤖 AI Risk Classification | Random Forest-based classification using the prototype's input features. |
| 📊 Risk Monitoring        | Visualization of risk conditions across simulated zones.                 |
| 🚨 Alert Management       | Demonstration of alert generation and monitoring workflows.              |
| 🧪 Scenario Lab           | Explore simulated scenarios and their potential risk implications.       |
| 📍 Zone Monitoring        | Monitor seeded demonstration zones through the application.              |
| 🆘 Emergency Assistance   | Demonstration of simulated SOS and emergency response workflows.         |
| 📋 Incident Management    | Explore incident-related monitoring and response functionality.          |

## 🖥️ Live Application

**Frontend:**
[https://landslide-early-warning-system-gold.vercel.app](https://landslide-early-warning-system-gold.vercel.app)

**Backend:**
[https://landslide-early-warning-system-x866.onrender.com](https://landslide-early-warning-system-x866.onrender.com)

**API Documentation:**
[https://landslide-early-warning-system-x866.onrender.com/docs](https://landslide-early-warning-system-x866.onrender.com/docs)

> Note: The backend is hosted on Render's free instance. It may take some time to respond after a period of inactivity.

📸 Application Screenshots


<img width="1917" height="907" alt="Screenshot 2026-12-27 152828" src="https://github.com/user-attachments/assets/07f61400-4acd-40e5-9156-27576e3f26fe" />
<img width="1917" height="908" alt="Screenshot 2026-12-27 152844" src="https://github.com/user-attachments/assets/c132435b-983e-408c-b45a-5f106305eea8" />
<img width="1917" height="897" alt="Screenshot 2026-12-27 152901" src="https://github.com/user-attachments/assets/d62dac32-3b9b-43ba-9f7e-ac786116f2f5" />
<img width="1917" height="907" alt="Screenshot 2026-12-27 153000" src="https://github.com/user-attachments/assets/16353663-22b2-44a5-9efc-98c211e982a1" />
<img width="1917" height="907" alt="Screenshot 2026-12-27 153016" src="https://github.com/user-attachments/assets/652ef3d1-242f-467b-ab3c-ab53fc05772f" />

## 🏗️ System Architecture

```text
             USER
              |
              v
      REACT WEB APPLICATION
              |
              | HTTP / REST API
              v
        FASTAPI BACKEND
              |
       +------+------+
       |             |
       v             v
 DATA PROCESSING   APPLICATION
                   SERVICES
       |             |
       v             v
 RANDOM FOREST    MONITORING &
 CLASSIFIER       RESPONSE WORKFLOWS
       |             |
       +------+------+
              |
              v
       RISK CLASSIFICATION
              |
              v
       DASHBOARD & ALERTS
```

## ⚙️ Technology Stack

### Frontend

- React
- JavaScript
- Vite
- HTML
- CSS

### Backend

- Python
- FastAPI
- Uvicorn
- Pydantic

### Machine Learning & Data Processing

- Scikit-learn
- Random Forest Classifier
- NumPy
- Pandas
- Joblib

### Database

- MongoDB integration supported through PyMongo.
- In-memory storage used when MongoDB is not configured.

### Deployment

- Vercel – Frontend hosting.
- Render – Backend hosting.
- GitHub – Source code management.

## 🔄 How the System Works

1. The application loads simulated monitoring-zone information.
2. The backend processes the available demonstration inputs.
3. The Random Forest classifier performs risk classification.
4. The backend exposes monitoring information through REST API endpoints.
5. The React frontend retrieves and displays the information.
6. Users can explore monitoring dashboards, scenario simulations, alerts and response workflows.

## 📂 Project Structure

```text
Landslide-Early-Warning-System/
│
├── backend/
│   ├── app/
│   │   └── main.py
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── index.html
│
├── docs/
│
├── render.yaml
├── .gitignore
└── README.md
```

## 💻 Local Installation and Setup

### Prerequisites

- Python 3.12
- Node.js and npm
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/jahnavi-bodicherla/Landslide-Early-Warning-System.git

cd Landslide-Early-Warning-System
```

### 2. Start the Backend

```bash
cd backend

python -m venv .venv
```

Activate the virtual environment on Windows:

```cmd
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the FastAPI server:

```bash
uvicorn app.main:app --reload --port 8000
```

Backend:

`http://127.0.0.1:8000`

API documentation:

`http://127.0.0.1:8000/docs`

### 3. Start the Frontend

Open another terminal:

```bash
cd frontend

npm install
```

Create a `.env` file inside the frontend directory:

```env
VITE_API_URL=http://127.0.0.1:8000
```

Start the development server:

```bash
npm run dev
```

Frontend:

`http://localhost:5173`

## 🔌 API Documentation

The backend provides REST API services for the application's monitoring and response workflows.

Explore the available endpoints through the interactive Swagger interface:

[**Open API Documentation**](https://landslide-early-warning-system-x866.onrender.com/docs)

## ⚠️ Prototype Limitations and Disclaimer

This project is currently an academic prototype developed to demonstrate AI-assisted landslide risk monitoring concepts.

The following limitations must be considered:

- Monitoring-zone readings are simulated demonstration data.
- The platform does not currently consume verified real-time physical sensor feeds.
- The Random Forest classifier is a prototype model and has not been established as an operational forecasting system.
- Emergency alerts, SOS workflows and communication functions are simulated.
- The application is not connected to official disaster-management or emergency-response authorities.
- The system must not be used as the sole basis for real-world evacuation or safety decisions.
- The deployed backend currently uses in-memory storage when MongoDB is not configured. Demonstration data may reset after a restart.

**This platform is not an officially certified landslide early warning system.**

## 🚀 Future Enhancements

The project can be extended through:

- Integration of physical IoT-based environmental sensors.
- Verified rainfall and geological datasets.
- Real-time data ingestion pipelines.
- Model evaluation using field-validated historical datasets.
- Advanced geospatial risk analysis.
- Improved temporal risk prediction models.
- Persistent database integration.
- Integration with authorized disaster-management systems.
- Field testing and validation in landslide-prone regions.

## 👥 Team

### Team Idea2Forge

Developed as an academic innovation project focused on AI-assisted disaster monitoring and early response.

**Project Domain:** Artificial Intelligence | Machine Learning | Disaster Management | Web Development

---

\<p align="center">   \<strong>IDEA2FORGE\</strong>   \<br>   Building technology for smarter disaster preparedness. \</p>
