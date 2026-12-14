# DukaanIQ – AI-Powered Retail Intelligence Platform

DukaanIQ is an AI-powered retail analytics and inventory management platform designed to help small grocery stores and Kirana businesses make smarter, data-driven decisions.

It combines business analytics, inventory monitoring, sales insights, and an AI-powered assistant to help store owners understand their business performance and make better operational decisions.

## Overview

Small retail businesses often manage sales and inventory manually, making it difficult to identify profitable products, monitor stock levels, and understand sales trends.

DukaanIQ aims to simplify these operations through an interactive dashboard and an AI-powered business assistant that converts store data into meaningful insights.

## Key Features

### 1. Business Dashboard
- Monitor overall business performance.
- Track sales and revenue.
- View important business KPIs.
- Understand store performance through visualizations.

### 2. AI-Powered Business Assistant
- Ask questions about sales, revenue, profit, and inventory using natural language.
- Identify top-performing products.
- Analyze payment methods and customer activity.
- Discover peak sales hours and high-revenue weekdays.
- Receive AI-generated answers based on business data.

### 3. Daily Recommendations
- Get actionable business recommendations.
- Identify low-stock products.
- Understand product performance.
- Support better inventory and sales decisions.

### 4. Inventory Management
- Manage product information.
- Monitor available stock.
- Track product pricing and inventory details.

### 5. Daily Data Uploads
- Upload business documents and sales-related data.
- Process PDF-based purchase information.
- Extract relevant information using AI-assisted processing.
- Support data entry and inventory updates.

## Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React.js, Vite, JavaScript |
| Styling | CSS |
| Backend | Python, FastAPI |
| Database | Microsoft SQL Server |
| ORM | SQLAlchemy |
| AI Integration | Groq API, LangChain |
| Data Processing | Python |
| Data Visualization | Recharts |
| API Testing | Swagger UI |

## Project Architecture

```text
DukaanIQ/
│
├── Backend/
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── assistant_routes.py
│   ├── assistant_service.py
│   ├── recommendation_routes.py
│   ├── recommendation_service.py
│   ├── upload_routes.py
│   ├── pdf_processor.py
│   └── ...
│
├── public/
│
├── src/
│   ├── App.jsx
│   ├── App.css
│   ├── daily_uploads.jsx
│   ├── inventory_management.jsx
│   ├── recommendations.jsx
│   └── ...
│
├── index.html
├── package.json
├── vite.config.js
└── README.md
```

## Getting Started

### Prerequisites

Make sure you have installed:

- Python
- Node.js and npm
- Microsoft SQL Server
- Git
- Groq API key

### 1. Clone the Repository

```bash
git clone https://github.com/kumarankur210/-DukaanIQ.git
cd -DukaanIQ
```

### 2. Set Up the Backend

```bash
cd Backend

python -m venv venv
```

Activate the virtual environment on Windows:

```powershell
.\venv\Scripts\Activate
```

Install the required Python dependencies:

```bash
pip install -r requirements.txt
```

Configure your environment variables in `Backend/.env`:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
```

Configure your SQL Server database connection using the settings required by `Backend/database.py`.

### 3. Start the Backend

```bash
uvicorn main:app --reload
```

Backend API:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

### 4. Set Up the Frontend

Open another terminal:

```bash
cd frontend-project-folder
npm install
npm run dev
```

For this repository, the frontend is currently in the project root, so run these commands from the root directory instead:

```bash
npm install
npm run dev
```

Frontend:

```text
http://localhost:5173
```

## AI Assistant Example Questions

Users can ask DukaanIQ questions such as:

- Which product generated the highest profit?
- Which day of the week has the highest revenue?
- Which payment method generates the most revenue?
- Which time slot has the highest revenue?
- Which products need restocking?
- How is my store performing?

## Project Goals

DukaanIQ aims to make business intelligence more accessible to small retailers by combining:

- Data analytics
- AI-powered question answering
- Inventory intelligence
- Business recommendations
- Document processing and automation

## Future Enhancements

- Sales forecasting using machine learning.
- Product demand prediction.
- Stockout prediction and restocking suggestions.
- Multilingual AI assistant.
- Voice-based business queries.
- Multi-store analytics.
- Cloud deployment and scalable database infrastructure.

## Author

**Ankur Kumar**

B.Tech – Information Technology

GitHub: [@kumarankur210](https://github.com/kumarankur210)

---

*DukaanIQ – Turning retail data into smarter business decisions.*
