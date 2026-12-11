from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class RoleRecommendation:
    title: str
    domain: str
    suitability: float
    matched_skills: List[str] = field(default_factory=list)
    missing_skills: List[str] = field(default_factory=list)
    next_skills: List[str] = field(default_factory=list)
    summary: str = ""


ROLE_DATABASE: Dict[str, Dict[str, object]] = {
    "Python Developer": {
        "domain": "Software & Backend",
        "core": ["Python", "Django", "Flask", "FastAPI", "REST API", "SQL", "Git"],
        "supporting": ["Docker", "PostgreSQL", "Pytest", "Linux", "Redis", "Celery", "AWS"],
        "summary": "Builds backend services, automation pipelines, and APIs using Python ecosystems.",
    },
    "AI/ML Engineer": {
        "domain": "Artificial Intelligence",
        "core": ["Python", "Machine Learning", "Deep Learning", "PyTorch", "TensorFlow", "Scikit-Learn", "NLP"],
        "supporting": ["Computer Vision", "Docker", "MLOps", "SQL", "NumPy", "Pandas", "Hugging Face", "FastAPI"],
        "summary": "Designs, trains, and deploys machine learning and deep learning models into production.",
    },
    "Generative AI / LLM Engineer": {
        "domain": "Artificial Intelligence",
        "core": ["Python", "NLP", "Hugging Face", "LangChain", "RAG", "Prompt Engineering", "FastAPI"],
        "supporting": ["PyTorch", "Vector Databases", "Docker", "AWS", "REST API", "Fine-Tuning", "Git"],
        "summary": "Builds LLM-powered applications, RAG pipelines, and intelligent AI agents.",
    },
    "Data Analyst": {
        "domain": "Data & Analytics",
        "core": ["SQL", "Excel", "Python", "Tableau", "Power BI", "Data Visualization", "Statistics"],
        "supporting": ["Pandas", "NumPy", "R", "Data Cleaning", "A/B Testing", "ETL", "BigQuery"],
        "summary": "Transforms raw datasets into dashboards, KPI reports, and actionable business insights.",
    },
    "Data Scientist": {
        "domain": "Data & Analytics",
        "core": ["Python", "Machine Learning", "Statistics", "Pandas", "NumPy", "Scikit-Learn", "SQL"],
        "supporting": ["Deep Learning", "R", "Data Visualization", "Feature Engineering", "A/B Testing", "TensorFlow", "Jupyter"],
        "summary": "Applies statistical modeling and predictive machine learning to solve complex analytical problems.",
    },
    "Data Engineer": {
        "domain": "Data & Analytics",
        "core": ["Python", "SQL", "ETL", "Apache Spark", "Airflow", "Data Warehousing", "AWS"],
        "supporting": ["Kafka", "Docker", "Snowflake", "BigQuery", "PostgreSQL", "Linux", "Hadoop"],
        "summary": "Architects scalable data pipelines, streaming ingestion, and warehouse infrastructure.",
    },
    "Java Developer": {
        "domain": "Software & Backend",
        "core": ["Java", "Spring Boot", "Spring", "SQL", "REST API", "Git", "Maven"],
        "supporting": ["Microservices", "Hibernate", "Docker", "JUnit", "PostgreSQL", "Kafka", "AWS"],
        "summary": "Develops enterprise-grade backend applications and microservices using Java and Spring.",
    },
    "Full-Stack Web Developer": {
        "domain": "Web & Frontend",
        "core": ["HTML", "CSS", "JavaScript", "React", "Node.js", "REST API", "SQL"],
        "supporting": ["TypeScript", "Next.js", "MongoDB", "Express", "Git", "Docker", "Tailwind CSS"],
        "summary": "Builds end-to-end modern web applications across frontend interfaces and backend APIs.",
    },
    "Frontend Developer": {
        "domain": "Web & Frontend",
        "core": ["HTML", "CSS", "JavaScript", "React", "TypeScript", "Git", "Responsive Design"],
        "supporting": ["Next.js", "Vue", "Tailwind CSS", "Redux", "REST API", "Figma", "Webpack"],
        "summary": "Specializes in interactive user interfaces, web accessibility, and frontend performance.",
    },
    "Backend Developer": {
        "domain": "Software & Backend",
        "core": ["Node.js", "Python", "SQL", "REST API", "PostgreSQL", "Git", "Docker"],
        "supporting": ["Express", "FastAPI", "Redis", "Microservices", "MongoDB", "Linux", "AWS"],
        "summary": "Designs high-throughput server-side architectures, databases, and secure APIs.",
    },
    "Software Developer (SDE)": {
        "domain": "Software & Backend",
        "core": ["Python", "Java", "C++", "Data Structures", "Algorithms", "Git", "SQL"],
        "supporting": ["JavaScript", "Object-Oriented Programming", "REST API", "Docker", "Linux", "Unit Testing", "Agile"],
        "summary": "Designs, codes, tests, and maintains reliable software systems across core languages.",
    },
    "DevOps / Cloud Engineer": {
        "domain": "Cloud & Infrastructure",
        "core": ["Linux", "Docker", "Kubernetes", "AWS", "CI/CD", "Git", "Terraform"],
        "supporting": ["Python", "Bash", "Jenkins", "GitHub Actions", "Monitoring", "Networking", "Nginx"],
        "summary": "Automates build/deployment pipelines and manages resilient cloud infrastructure.",
    },
    "Cloud Solutions Architect": {
        "domain": "Cloud & Infrastructure",
        "core": ["AWS", "Azure", "Google Cloud", "Kubernetes", "Networking", "Microservices", "Terraform"],
        "supporting": ["Docker", "Linux", "Security", "CI/CD", "Serverless", "Python", "Monitoring"],
        "summary": "Designs scalable, fault-tolerant multi-cloud architectures and enterprise migrations.",
    },
    "Cybersecurity Analyst": {
        "domain": "Security & Networking",
        "core": ["Network Security", "Linux", "Networking", "Vulnerability Assessment", "Penetration Testing", "SIEM", "Cryptography"],
        "supporting": ["Python", "Bash", "Firewalls", "OWASP", "Incident Response", "Cloud Security", "Wireshark"],
        "summary": "Protects networks, applications, and cloud systems from threats and vulnerabilities.",
    },
    "QA / Software Test Engineer": {
        "domain": "Quality & Testing",
        "core": ["Software Testing", "Unit Testing", "Selenium", "API Testing", "Git", "SQL", "Agile"],
        "supporting": ["Python", "Java", "Pytest", "JUnit", "CI/CD", "Postman", "Jira"],
        "summary": "Ensures software reliability through manual verification and automated test suites.",
    },
    "Mobile App Developer (Android / Cross-Platform)": {
        "domain": "Mobile Development",
        "core": ["Flutter", "Dart", "React Native", "Android", "Kotlin", "REST API", "Git"],
        "supporting": ["Java", "Firebase", "Swift", "UI/UX", "SQLite", "JavaScript", "TypeScript"],
        "summary": "Builds high-performance native and cross-platform iOS/Android mobile applications.",
    },
    "UI/UX Designer": {
        "domain": "Design & Product",
        "core": ["Figma", "UI/UX", "Wireframing", "Prototyping", "Design Systems", "User Research", "Responsive Design"],
        "supporting": ["HTML", "CSS", "Adobe XD", "Accessibility", "Typography", "Usability Testing"],
        "summary": "Crafts intuitive digital product experiences, wireframes, and interactive prototypes.",
    },
    "Database Administrator (DBA)": {
        "domain": "Data & Analytics",
        "core": ["SQL", "PostgreSQL", "MySQL", "Database Design", "Performance Tuning", "Backup & Recovery", "Linux"],
        "supporting": ["MongoDB", "Redis", "Oracle", "ETL", "AWS", "Data Warehousing", "Bash"],
        "summary": "Manages database availability, query optimization, replication, and data integrity.",
    },
    "Network Engineer": {
        "domain": "Security & Networking",
        "core": ["Networking", "TCP/IP", "DNS", "Routing & Switching", "Firewalls", "Linux", "VPN"],
        "supporting": ["Network Security", "Wireshark", "AWS", "Python", "Bash", "Load Balancing"],
        "summary": "Configures, monitors, and troubleshoots enterprise network infrastructure.",
    },
    "Blockchain / Web3 Developer": {
        "domain": "Emerging Tech",
        "core": ["Solidity", "Blockchain", "Smart Contracts", "Ethereum", "JavaScript", "Web3.js", "Git"],
        "supporting": ["TypeScript", "React", "Node.js", "Cryptography", "Hardhat", "REST API"],
        "summary": "Develops decentralized applications (dApps) and auditable smart contracts.",
    },
    "Embedded / IoT Engineer": {
        "domain": "Systems & Hardware",
        "core": ["C", "C++", "Embedded Systems", "Microcontrollers", "IoT", "Linux", "RTOS"],
        "supporting": ["Python", "MQTT", "Raspberry Pi", "Arduino", "Networking", "Git"],
        "summary": "Builds firmware and connected edge devices integrating sensors and cloud telemetry.",
    },
    "IT Business / Product Analyst": {
        "domain": "Design & Product",
        "core": ["SQL", "Excel", "Agile", "Requirement Analysis", "Jira", "Data Visualization", "Stakeholder Management"],
        "supporting": ["Power BI", "Tableau", "Wireframing", "A/B Testing", "Python", "Documentation"],
        "summary": "Bridges business goals and engineering execution through data and clear specifications.",
    },
}

SKILL_ALIASES: Dict[str, List[str]] = {
    "Python": ["python", "python3"],
    "Django": ["django"],
    "Flask": ["flask"],
    "FastAPI": ["fastapi", "fast api"],
    "REST API": ["rest api", "restful", "rest apis", "restful apis"],
    "SQL": ["sql", "tsql", "pl/sql"],
    "MySQL": ["mysql"],
    "SQLite": ["sqlite"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MongoDB": ["mongodb", "mongo"],
    "Oracle": ["oracle db", "oracle database"],
    "Git": ["git", "github", "gitlab"],
    "Docker": ["docker", "containerization"],
    "Kubernetes": ["kubernetes", "k8s"],
    "AWS": ["aws", "amazon web services", "ec2", "s3", "lambda"],
    "Azure": ["azure", "microsoft azure"],
    "Google Cloud": ["gcp", "google cloud", "google cloud platform"],
    "Linux": ["linux", "ubuntu", "debian", "unix"],
    "Pytest": ["pytest"],
    "Redis": ["redis"],
    "Celery": ["celery"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning", "neural networks", "cnn", "rnn", "transformers"],
    "PyTorch": ["pytorch"],
    "TensorFlow": ["tensorflow", "keras"],
    "Scikit-Learn": ["scikit-learn", "sklearn", "scikit learn"],
    "NLP": ["nlp", "natural language processing", "llm", "large language models", "text mining"],
    "Computer Vision": ["computer vision", "opencv", "image processing", "yolo"],
    "MLOps": ["mlops", "mlflow", "model deployment"],
    "NumPy": ["numpy"],
    "Pandas": ["pandas"],
    "Hugging Face": ["hugging face", "huggingface"],
    "LangChain": ["langchain", "langgraph"],
    "RAG": ["rag", "retrieval augmented generation", "retrieval-augmented generation"],
    "Prompt Engineering": ["prompt engineering"],
    "Vector Databases": ["vector database", "vector databases", "pinecone", "chroma", "chromadb", "faiss", "weaviate"],
    "Fine-Tuning": ["fine-tuning", "fine tuning", "lora", "qlora"],
    "Excel": ["excel", "ms excel", "microsoft excel", "pivot tables"],
    "Tableau": ["tableau"],
    "Power BI": ["power bi", "powerbi"],
    "Data Visualization": ["data visualization", "matplotlib", "seaborn", "plotly"],
    "Statistics": ["statistics", "statistical analysis", "hypothesis testing", "regression"],
    "R": ["r programming", "rstudio"],
    "Data Cleaning": ["data cleaning", "data wrangling", "data preprocessing"],
    "A/B Testing": ["a/b testing", "ab testing"],
    "ETL": ["etl", "data pipelines", "data pipeline"],
    "BigQuery": ["bigquery"],
    "Feature Engineering": ["feature engineering"],
    "Jupyter": ["jupyter", "jupyter notebook"],
    "Java": ["java", "core java", "j2ee"],
    "Spring Boot": ["spring boot", "springboot"],
    "Spring": ["spring framework", "spring mvc"],
    "Maven": ["maven", "gradle"],
    "Microservices": ["microservices", "microservice"],
    "Hibernate": ["hibernate", "jpa"],
    "JUnit": ["junit"],
    "Kafka": ["kafka", "apache kafka"],
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    "JavaScript": ["javascript", "es6", "ecmascript"],
    "React": ["react", "reactjs", "react.js"],
    "Node.js": ["node.js", "nodejs", "node js"],
    "TypeScript": ["typescript"],
    "Next.js": ["next.js", "nextjs"],
    "Tailwind CSS": ["tailwind", "tailwind css"],
    "Express": ["express", "express.js", "expressjs"],
    "Responsive Design": ["responsive design", "responsive web"],
    "C": ["c programming", "embedded c", "ansi c"],
    "C++": ["c++", "cpp"],
    "Data Structures": ["data structures", "dsa"],
    "Algorithms": ["algorithms", "algorithm design"],
    "Object-Oriented Programming": ["object-oriented programming", "oop", "oops"],
    "Software Testing": ["software testing", "qa testing", "manual testing", "test cases"],
    "Unit Testing": ["unit testing", "automated testing", "automation testing"],
    "Selenium": ["selenium", "playwright", "cypress"],
    "API Testing": ["api testing"],
    "Postman": ["postman"],
    "Jira": ["jira"],
    "Agile": ["agile", "scrum"],
    "Apache Spark": ["apache spark", "pyspark", "spark"],
    "Airflow": ["airflow", "apache airflow"],
    "Data Warehousing": ["data warehousing", "data warehouse"],
    "Snowflake": ["snowflake"],
    "Hadoop": ["hadoop"],
    "Vue": ["vue", "vue.js", "vuejs"],
    "Redux": ["redux"],
    "Figma": ["figma"],
    "Adobe XD": ["adobe xd"],
    "UI/UX": ["ui/ux", "ui ux", "user interface", "user experience"],
    "Wireframing": ["wireframing", "wireframes"],
    "Prototyping": ["prototyping", "prototypes"],
    "Design Systems": ["design systems", "design system"],
    "User Research": ["user research"],
    "Accessibility": ["accessibility", "wcag"],
    "Typography": ["typography"],
    "Usability Testing": ["usability testing"],
    "Webpack": ["webpack", "vite"],
    "CI/CD": ["ci/cd", "ci cd", "continuous integration", "continuous deployment"],
    "Terraform": ["terraform"],
    "Bash": ["bash", "shell scripting"],
    "Jenkins": ["jenkins"],
    "GitHub Actions": ["github actions"],
    "Monitoring": ["prometheus", "grafana", "monitoring"],
    "Networking": ["networking", "computer networks"],
    "TCP/IP": ["tcp/ip", "tcp ip"],
    "DNS": ["dns", "dhcp"],
    "Routing & Switching": ["routing", "switching", "bgp", "ospf", "vlan"],
    "Firewalls": ["firewall", "firewalls"],
    "VPN": ["vpn"],
    "Load Balancing": ["load balancing", "load balancer"],
    "Nginx": ["nginx"],
    "Network Security": ["network security", "cybersecurity", "cyber security", "information security"],
    "Vulnerability Assessment": ["vulnerability assessment", "vapt"],
    "Penetration Testing": ["penetration testing", "pen testing", "ethical hacking", "kali linux"],
    "SIEM": ["siem", "splunk"],
    "Cryptography": ["cryptography", "encryption", "ssl/tls"],
    "OWASP": ["owasp"],
    "Incident Response": ["incident response"],
    "Cloud Security": ["cloud security", "iam"],
    "Wireshark": ["wireshark", "nmap", "burp suite"],
    "Flutter": ["flutter"],
    "Dart": ["dart"],
    "React Native": ["react native"],
    "Android": ["android", "android studio"],
    "Kotlin": ["kotlin"],
    "Swift": ["swift", "ios"],
    "Firebase": ["firebase"],
    "Database Design": ["database design", "er diagram", "normalization"],
    "Performance Tuning": ["performance tuning", "query optimization", "indexing"],
    "Backup & Recovery": ["backup", "disaster recovery"],
    "Solidity": ["solidity"],
    "Blockchain": ["blockchain", "web3"],
    "Smart Contracts": ["smart contracts", "smart contract"],
    "Ethereum": ["ethereum", "evm"],
    "Web3.js": ["web3.js", "ethers.js"],
    "Hardhat": ["hardhat", "truffle"],
    "Embedded Systems": ["embedded systems", "firmware"],
    "Microcontrollers": ["microcontrollers", "stm32", "esp32", "arm"],
    "IoT": ["iot", "internet of things"],
    "RTOS": ["rtos", "freertos"],
    "MQTT": ["mqtt"],
    "Raspberry Pi": ["raspberry pi"],
    "Arduino": ["arduino"],
    "Serverless": ["serverless"],
    "Security": ["security"],
    "Requirement Analysis": ["requirement analysis", "requirements gathering", "brd", "srs"],
    "Stakeholder Management": ["stakeholder management"],
    "Documentation": ["technical documentation", "documentation"],
}


def extract_candidate_skills(resume_text: str) -> List[str]:
    text_lower = resume_text.lower()
    detected: List[str] = []

    for canonical, aliases in SKILL_ALIASES.items():
        for alias in aliases:
            pattern = r"(?<![a-z0-9_+#.])" + re.escape(alias) + r"(?![a-z0-9_+#.])"
            if re.search(pattern, text_lower):
                detected.append(canonical)
                break

    return detected


def recommend_job_roles(resume_text: str, top_n: int = 5) -> tuple[List[str], List[RoleRecommendation]]:
    extracted = extract_candidate_skills(resume_text)
    extracted_set = {s.lower() for s in extracted}

    recommendations: List[RoleRecommendation] = []

    for role_title, spec in ROLE_DATABASE.items():
        core_skills: List[str] = spec["core"]  # type: ignore[assignment]
        supporting_skills: List[str] = spec["supporting"]  # type: ignore[assignment]

        matched: List[str] = []
        missing_core: List[str] = []
        missing_supporting: List[str] = []

        earned_weight = 0.0
        total_weight = len(core_skills) * 2.0 + len(supporting_skills) * 1.0

        for skill in core_skills:
            if skill.lower() in extracted_set:
                matched.append(skill)
                earned_weight += 2.0
            else:
                missing_core.append(skill)

        for skill in supporting_skills:
            if skill.lower() in extracted_set:
                matched.append(skill)
                earned_weight += 1.0
            else:
                missing_supporting.append(skill)

        suitability = round((earned_weight / total_weight) * 100, 1) if total_weight > 0 else 0.0
        missing_all = missing_core + missing_supporting
        next_to_learn = (missing_core + missing_supporting)[:4]

        recommendations.append(
            RoleRecommendation(
                title=role_title,
                domain=str(spec["domain"]),
                suitability=suitability,
                matched_skills=matched,
                missing_skills=missing_all,
                next_skills=next_to_learn,
                summary=str(spec["summary"]),
            )
        )

    recommendations.sort(key=lambda r: (r.suitability, len(r.matched_skills)), reverse=True)
    return extracted, recommendations[:top_n]