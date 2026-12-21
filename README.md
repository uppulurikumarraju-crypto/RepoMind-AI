# 🚀 RepoMind AI – AI-Powered GitHub Repository Assistant

**Understand any public GitHub codebase by asking questions in natural language.**

RepoMind AI is an AI-powered GitHub Repository Assistant that uses Retrieval-Augmented Generation (RAG) to help developers explore, understand, and navigate source code without manually reading every file.

🌐 **Live Demo:** [https://vectorhub-dtzg.onrender.com](https://vectorhub-dtzg.onrender.com)

📂 **GitHub Repository:** [RepoMind AI](https://github.com/uppulurikumarraju-crypto/RepoMind-AI)

---

## ✨ Features

- **GitHub Repository Analysis:** Enter a public GitHub repository URL to analyze its source code.
- **Natural Language Questions:** Ask questions about project architecture, functions, classes, and implementation.
- **Semantic Code Search:** Retrieve relevant code chunks using vector similarity search.
- **AI-Powered Answers:** Generate context-aware answers using a Large Language Model.
- **Code Understanding:** Explore execution flows, dependencies, APIs, and application logic.
- **Google Authentication:** Sign in using Google OAuth.
- **Conversation Management:** Store conversations and interact with repository context.

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Flask |
| AI / LLM | Groq |
| Embeddings | Google Gemini API |
| RAG Framework | LangChain |
| Vector Database | Supabase PostgreSQL |
| Vector Search | pgvector |
| ORM | SQLAlchemy |
| Authentication | Google OAuth |
| Repository Download | Git / GitPython |
| Deployment | Render |

## 🏗️ System Architecture

```text
             User
              |
              v
       RepoMind AI Web App
              |
              v
       Google Authentication
              |
              v
       GitHub Repository URL
              |
              v
       Download Repository
              |
              v
       Extract Source Files
              |
              v
       Split into Text Chunks
              |
              v
       Gemini Embeddings
              |
              v
       Supabase + pgvector
              |
              v
       User Asks a Question
              |
              v
       Semantic Similarity Search
              |
              v
       Retrieve Relevant Chunks
              |
              v
       Groq LLM
              |
              v
       AI-Generated Answer
```

## ⚙️ How It Works

RepoMind AI follows a Retrieval-Augmented Generation (RAG) pipeline.

### 1. Repository Download
The application accepts a public GitHub repository URL and downloads its source code.

### 2. Document Extraction
Supported source files are extracted from the downloaded repository.

### 3. Text Chunking
Large source files are divided into smaller text chunks to make retrieval more effective.

### 4. Embedding Generation
Google Gemini converts text chunks into numerical vector embeddings.

### 5. Vector Storage
The generated embeddings and associated content are stored in Supabase PostgreSQL using pgvector.

### 6. Semantic Retrieval
When a user asks a question, the application searches for relevant code chunks based on semantic similarity.

### 7. Answer Generation
The retrieved context is passed to the Groq LLM to generate an answer grounded in the repository content.

## 💻 Getting Started

### Prerequisites

- Python 3.10 or later
- Git
- Google Gemini API Key
- Groq API Key
- Supabase Project
- Google OAuth Credentials

### Installation

**1. Clone the repository**

```bash
git clone https://github.com/uppulurikumarraju-crypto/RepoMind-AI.git

cd RepoMind-AI
```

**2. Create a virtual environment**

Windows:

```powershell
py -m venv venv
```

**3. Activate the virtual environment**

```powershell
.\venv\Scripts\Activate.ps1
```

**4. Install dependencies**

```bash
pip install -r requirements.txt
```

**5. Configure environment variables**

Create a `.env` file in the project root directory.

Add the following variables with your own credentials:

```env
GEMINI_API_KEY=your_gemini_api_key
GROQ_API_KEY=your_groq_api_key

DATABASE_URL=your_supabase_database_url

GOOGLE_CLIENT_ID=your_google_client_id
GOOGLE_CLIENT_SECRET=your_google_client_secret

SECRET_KEY=your_flask_secret_key
```

Never upload your `.env` file or expose API keys and database credentials on GitHub.

**6. Run the application**

```powershell
python app.py
```

Open your browser:

```text
http://127.0.0.1:5000
```

## 📖 How to Use

1. Open the [RepoMind AI application](https://vectorhub-dtzg.onrender.com).
2. Sign in using Google.
3. Enter a public GitHub repository URL.
4. Wait for repository processing and indexing to complete.
5. Ask questions about the repository.
6. Review AI-generated explanations based on retrieved source code.

### Example Questions

```text
What is the overall project structure?

Explain the authentication flow.

How does the application handle exceptions?

Explain the execution flow of a specific function.

Which external dependencies does this project use?

How does conversation memory work?

Find the implementation of a particular method.
```

## 🔐 Security

- Keep API keys and credentials in environment variables.
- Do not commit `.env` files.
- Use appropriate database access controls.
- Keep OAuth credentials private.

## ⚠️ Limitations

- The application currently targets public GitHub repositories.
- Initial repository indexing may take time depending on repository size and API quotas.
- AI-generated answers may occasionally be inaccurate. Verify important code details against the original source.

## 🚀 Future Enhancements

- Support for private GitHub repositories through secure authentication.
- Improved indexing performance for large repositories.
- Support for additional programming languages and file formats.
- More advanced code navigation and dependency analysis.
- Improved retrieval accuracy and response evaluation.

## 👨‍💻 Author

**Uppuluri Kumar Raju**

B.Tech – Information Technology

GitHub: [uppulurikumarraju-crypto](https://github.com/uppulurikumarraju-crypto)

---

⭐ If you find RepoMind AI useful, consider starring the repository!

**Built to make understanding codebases easier with Generative AI and RAG.**
