# 🤖 Social Media Automation Agent

**Built by Vinay Goswami**

An AI-powered social media automation tool that reads any file from Google Drive and automatically generates platform-specific content for LinkedIn, Twitter, Instagram, and Facebook — all from a single upload and a one-line natural language prompt.

---

## 🚀 What It Does

1. **Upload** any file to Google Drive (PDF, DOCX, XLSX, PPTX, TXT)
2. **Type** a natural language instruction like *"create a professional LinkedIn post and Twitter thread, schedule Monday 9am"*
3. **AI generates** unique content for each platform — tone, length, format, and hashtags all adapted
4. **Review and edit** content in the dashboard before anything goes live
5. **Publish** to all platforms with one click
6. **Track** performance with the built-in analytics dashboard

---

## 🏗️ Architecture

```
Google Drive (file upload)
        ↓
n8n (workflow orchestration — detects new files automatically)
        ↓
Flask Backend (Python)
        ↓
Groq AI / Llama 3.3 (content generation)
        ↓
SQLite Database (stores posts, status, schedule)
        ↓
React Dashboard (review, edit, approve, publish)
        ↓
Platform APIs (LinkedIn, Twitter, Instagram, Facebook)
```

---

## ✨ Features

- **Google Drive Integration** — single source of truth for all content
- **Multi-format File Reading** — PDF, DOCX, XLSX, PPTX, TXT support
- **AI Content Generation** — platform-specific tone, length, format, and hashtags
- **Natural Language Scheduling** — type "schedule Monday 9am" and it understands
- **Human Review Dashboard** — edit and approve before anything posts
- **One-click Publishing** — publish to all platforms simultaneously
- **Analytics Dashboard** — track posts by status and platform
- **n8n Orchestration** — fully automated pipeline, no manual triggers needed
- **SQLite Storage** — local database synced with workflow state

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, Flask, Flask-CORS |
| AI | Groq API (Llama 3.3 70B) |
| File Reading | PyPDF2, python-docx, openpyxl, python-pptx |
| Database | SQLite |
| Scheduler | APScheduler |
| Orchestration | n8n |
| Frontend | React.js |
| Drive Integration | Google Drive API v3 |
| Auth | Google OAuth2 |

---

## 📦 Project Structure

```
social-agent/
│
├── config/
│   └── credentials.json        # Google OAuth credentials
│
├── drive_reader/
│   ├── __init__.py
│   └── reader.py               # Reads all file formats from Drive
│
├── ai_generator/
│   ├── __init__.py
│   └── generator.py            # Groq AI content generation
│
├── database/
│   ├── __init__.py
│   └── db.py                   # SQLite CRUD operations
│
├── scheduler/
│   ├── __init__.py
│   └── scheduler.py            # Natural language scheduling
│
├── platforms/
│   ├── linkedin.py             # LinkedIn API posting
│   ├── twitter.py              # Twitter API posting
│   ├── instagram.py            # Instagram API posting
│   └── facebook.py             # Facebook API posting
│
├── analytics/
│   └── analytics.py            # Analytics tracking
│
├── n8n_webhook/
│   └── webhook.py              # n8n integration endpoints
│
├── dashboard/                  # React frontend
│   └── src/
│       ├── App.js
│       └── App.css
│
├── main.py                     # Flask app entry point
├── requirements.txt
└── .env                        # API keys (never commit this)
```

---

## ⚙️ Setup Instructions

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/social-media-automation-agent.git
cd social-media-automation-agent
```

### 2. Install Python dependencies

```bash
pip install -r requirements.txt
```

### 3. Set up Google Drive API

- Go to [console.cloud.google.com](https://console.cloud.google.com)
- Create a new project
- Enable **Google Drive API**
- Create **OAuth 2.0 Client ID** (Desktop app)
- Download `credentials.json` → place in `config/` folder

### 4. Get Groq API Key

- Go to [console.groq.com](https://console.groq.com)
- Create a free API key

### 5. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env`:
```
GROQ_API_KEY=your_groq_api_key
GOOGLE_CREDENTIALS_PATH=./config/credentials.json
GOOGLE_TOKEN_PATH=./config/token.json
```

### 6. Start the backend

```bash
python main.py
```

First run opens a browser for Google OAuth login.

### 7. Start the React dashboard

```bash
cd dashboard
npm install
npm start
```

Dashboard opens at `http://localhost:3000`

### 8. Start n8n (optional — for automated pipeline)

```bash
n8n start
```

n8n opens at `http://localhost:5678`

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Check server status |
| GET | `/files` | List Google Drive files |
| POST | `/generate` | Generate content from file |
| GET | `/posts` | Get all posts |
| GET | `/posts/<id>` | Get single post |
| PUT | `/posts/<id>` | Update post |
| DELETE | `/posts/<id>` | Delete post |
| PUT | `/posts/<id>/approve` | Approve post |
| PUT | `/posts/<id>/reject` | Reject post |
| POST | `/posts/<id>/publish` | Publish to all platforms |
| GET | `/analytics` | Get analytics summary |
| POST | `/webhook/n8n/generate` | n8n trigger endpoint |
| POST | `/webhook/n8n/status` | n8n status update |

---

## 🗺️ Roadmap

- [x] Google Drive file reader
- [x] AI content generation (LinkedIn, Twitter, Instagram, Facebook)
- [x] Review and edit dashboard
- [x] Natural language scheduling
- [x] n8n workflow orchestration
- [x] Analytics dashboard
- [x] Demo mode publishing
- [ ] Real LinkedIn API posting
- [ ] Real Twitter API posting
- [ ] YouTube content generation
- [ ] GitHub README generation
- [ ] Advanced analytics with engagement tracking

---

## 👨‍💻 Author

**Vinay Goswami**
- Email: goswamivinay742@gmail.com
- Built in 2 days as a full-stack AI automation project

---

## 📄 License

MIT License — feel free to use and modify.
