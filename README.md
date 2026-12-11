# ResumeIQ – AI-Powered Career Assistant

ResumeIQ is an AI-powered career assistance platform designed to help students and job seekers analyze their resumes, identify skill gaps, and make informed career decisions.

The platform combines Python-based resume analysis with AI-powered features to support users throughout their career preparation journey.

## Project Objective

The main objective of ResumeIQ is to help students and job seekers understand their current skills, identify suitable career opportunities, and improve their job readiness through intelligent resume analysis and personalized career guidance.

## Key Features

- **Resume Parsing:** Extract information from uploaded resumes.
- **Resume Analysis:** Analyze resume content and structure.
- **Job Matching:** Compare resumes with job descriptions.
- **Skill Gap Analysis:** Identify matching and missing skills.
- **Career Recommendations:** Suggest suitable career paths based on skills and qualifications.

## Technology Stack

- **Programming Language:** Python
- **Frontend:** Streamlit
- **Backend:** Python
- **Libraries:** PyMuPDF, python-docx
- **Development Environment:** Visual Studio Code
- **Version Control:** Git and GitHub

## Project Structure

```text
ResumeIQ/
│
├── app.py
├── requirements.txt
├── README.md
│
└── backend/
    ├── resume_parser.py
    ├── matcher.py
    ├── resume_insights.py
    ├── job_recommender.py
    ├── canva_detector.py
    └── document_forensics.py
```

## Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/mmalavika170-byte/ResumeIQ.git
```

### 2. Navigate to the Project Directory

```bash
cd ResumeIQ
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

### 4. Activate the Virtual Environment

For Windows:

```bash
venv\Scripts\activate
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the Application

```bash
streamlit run app.py
```

## Future Enhancements

- AI-powered resume improvement
- Personalized career roadmaps
- Advanced skill gap analysis
- Project recommendations based on skills
- AI-powered mock interview preparation
- Resume builder and export functionality
- Career progress tracking
