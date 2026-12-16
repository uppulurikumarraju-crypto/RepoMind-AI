
import os
from datetime import datetime
from urllib.parse import urlparse

import chromadb

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session
)

from dotenv import load_dotenv
from git import GitCommandError
from flask_wtf.csrf import CSRFProtect

from database import db, init_database
from models import User, Conversation, Message

from auth import auth, init_oauth

from rag_engine import (
    index_repository,
    search_repository,
    generate_answer
)


# -----------------------------------------
# STEP 1: Load environment variables
# -----------------------------------------

load_dotenv()


# -----------------------------------------
# STEP 2: Create Flask application
# -----------------------------------------

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

if not app.config["SECRET_KEY"]:
    raise RuntimeError("SECRET_KEY is missing from .env")


# -----------------------------------------
# STEP 3: Configure secure sessions
# -----------------------------------------

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Enable this when deployed with HTTPS
app.config["SESSION_COOKIE_SECURE"] = (
    os.getenv("COOKIE_SECURE", "False").lower() == "true"
)


# -----------------------------------------
# STEP 4: Enable CSRF protection
# -----------------------------------------

csrf = CSRFProtect(app)


# -----------------------------------------
# STEP 5: Initialize database
# -----------------------------------------

init_database(app)


# -----------------------------------------
# STEP 6: Initialize Google OAuth
# -----------------------------------------

init_oauth(app)

app.register_blueprint(auth)


# Create database tables if they do not exist
with app.app_context():
    db.create_all()


# -----------------------------------------
# STEP 7: Get logged-in user
# -----------------------------------------

def get_current_user():

    user_id = session.get("user_id")

    if not user_id:
        return None

    return db.session.get(User, user_id)


# -----------------------------------------
# STEP 8: Check repository indexing
# -----------------------------------------

def is_repository_indexed(repo_url):

    repo_name = urlparse(
        repo_url.rstrip("/")
    ).path.strip("/").removesuffix(".git")

    repo_name = repo_name.replace("/", "_")

    db_path = os.path.join("chroma_db", repo_name)

    if not os.path.exists(db_path):
        return False

    try:

        client = chromadb.PersistentClient(
            path=db_path
        )

        collection = client.get_collection(
            name="repository_documents"
        )

        return collection.count() > 0

    except Exception as e:

        print("Index check error:", e)

        return False


# -----------------------------------------
# STEP 9: Validate GitHub URL
# -----------------------------------------

def validate_repository_url(repo_url):

    parsed_url = urlparse(repo_url)

    if (
        parsed_url.scheme != "https"
        or parsed_url.netloc.lower() != "github.com"
        or len(parsed_url.path.strip("/").split("/")) != 2
    ):

        raise ValueError(
            "Please enter a valid GitHub repository URL."
        )

    owner, repository = parsed_url.path.strip("/").split("/")

    if not owner or not repository:

        raise ValueError(
            "GitHub username and repository name are required."
        )

    if repository.endswith(".git"):

        repository = repository[:-4]

    if not repository:

        raise ValueError(
            "Please enter a valid repository name."
        )


# -----------------------------------------
# STEP 10: Login page
# -----------------------------------------

@app.route("/login")
def login():

    user = get_current_user()

    if user:
        return redirect(url_for("home"))

    return render_template("login.html")


# -----------------------------------------
# STEP 11: Main chat page
# -----------------------------------------

@app.route("/")
def home():

    user = get_current_user()

    if not user:

        session.clear()

        return redirect(url_for("login"))

    conversations = Conversation.query.filter_by(
        user_id=user.id
    ).order_by(
        Conversation.updated_at.desc()
    ).all()

    return render_template(
        "index.html",
        user=user,
        conversations=conversations,
        active_conversation=None,
        messages=[],
        repo_url="",
        question="",
        answer=None,
        error=None,
        sources=[],
        source_snippets=[]
    )


# -----------------------------------------
# STEP 12: Create new conversation
# -----------------------------------------

@app.route("/chat/new", methods=["POST"])
def new_chat():

    user = get_current_user()

    if not user:
        return redirect(url_for("login"))

    conversation = Conversation(
        title="New Chat",
        user_id=user.id
    )

    db.session.add(conversation)

    db.session.commit()

    return redirect(
        url_for(
            "open_chat",
            conversation_id=conversation.id
        )
    )


# -----------------------------------------
# STEP 13: Open previous conversation
# -----------------------------------------

@app.route("/chat/<int:conversation_id>")
def open_chat(conversation_id):

    user = get_current_user()

    if not user:
        return redirect(url_for("login"))

    # Check conversation ownership
    conversation = Conversation.query.filter_by(
        id=conversation_id,
        user_id=user.id
    ).first_or_404()

    conversations = Conversation.query.filter_by(
        user_id=user.id
    ).order_by(
        Conversation.updated_at.desc()
    ).all()

    return render_template(
        "index.html",
        user=user,
        conversations=conversations,
        active_conversation=conversation,
        messages=conversation.messages,
        repo_url=conversation.repo_url or "",
        question="",
        answer=None,
        error=None,
        sources=[],
        source_snippets=[]
    )


# -----------------------------------------
# STEP 14: Send message
# -----------------------------------------

@app.route(
    "/chat/<int:conversation_id>/message",
    methods=["POST"]
)
def send_message(conversation_id):

    user = get_current_user()

    if not user:
        return redirect(url_for("login"))

    # Verify conversation ownership
    conversation = Conversation.query.filter_by(
        id=conversation_id,
        user_id=user.id
    ).first_or_404()

    repo_url = request.form.get(
        "repo_url",
        ""
    ).strip()

    question = request.form.get(
        "question",
        ""
    ).strip()

    answer = None
    error = None

    sources = []
    source_snippets = []

    stage = "validation"

    try:

        if not repo_url or not question:

            raise ValueError(
                "Please enter both GitHub URL and question."
            )

        validate_repository_url(repo_url)

        # Save repository URL
        conversation.repo_url = repo_url

        # Generate title from first question
        if conversation.title == "New Chat":

            conversation.title = question[:55]

            if len(question) > 55:
                conversation.title += "..."

        # Save user message
        user_message = Message(
            role="user",
            content=question,
            conversation_id=conversation.id
        )

        db.session.add(user_message)

        conversation.updated_at = datetime.utcnow()

        db.session.commit()

        # Index repository if necessary
        stage = "indexing"

        if not is_repository_indexed(repo_url):

            print("\nIndexing repository...")

            index_repository(repo_url)

        else:

            print("\nRepository already indexed.")

        # Retrieve relevant documents
        stage = "retrieval"

        documents, sources, source_snippets = search_repository(
            repo_url,
            question
        )

        if not documents:

            raise ValueError(
                "No relevant information was found in this repository."
            )

        context = "\n\n".join(documents)

        # Generate AI answer
        stage = "generation"

        answer = generate_answer(
            question,
            context
        )

        if not answer:

            raise ValueError(
                "The AI could not generate an answer. Please try again."
            )

        # Save assistant answer
        assistant_message = Message(
            role="assistant",
            content=answer,
            conversation_id=conversation.id
        )

        db.session.add(assistant_message)

        conversation.updated_at = datetime.utcnow()

        db.session.commit()

    except ValueError as e:

        error = str(e)

        print("Validation error:", error)

    except GitCommandError as e:

        print("GitHub repository error:", e)

        error = (
            "Unable to download the repository. "
            "Please check that the repository is public, "
            "the URL is correct, and your internet connection is working."
        )

    except Exception as e:

        print("Application error:", e)

        if stage == "indexing":

            error = (
                "There was a problem downloading or indexing "
                "the repository. Please try again."
            )

        elif stage == "retrieval":

            error = (
                "There was a problem searching the repository. "
                "Please try again."
            )

        elif stage == "generation":

            error = (
                "The AI service could not generate an answer. "
                "Please try again later."
            )

        else:

            error = "Something went wrong. Please try again."

    # Reload conversation history
    conversations = Conversation.query.filter_by(
        user_id=user.id
    ).order_by(
        Conversation.updated_at.desc()
    ).all()

    return render_template(
        "index.html",
        user=user,
        conversations=conversations,
        active_conversation=conversation,
        messages=conversation.messages,
        repo_url=conversation.repo_url or repo_url,
        question="",
        answer=answer,
        error=error,
        sources=sources,
        source_snippets=source_snippets
    )


# -----------------------------------------
# STEP 15: Delete conversation
# -----------------------------------------

@app.route(
    "/chat/<int:conversation_id>/delete",
    methods=["POST"]
)
def delete_chat(conversation_id):

    user = get_current_user()

    if not user:
        return redirect(url_for("login"))

    # Only owner can delete the conversation
    conversation = Conversation.query.filter_by(
        id=conversation_id,
        user_id=user.id
    ).first_or_404()

    db.session.delete(conversation)

    db.session.commit()

    return redirect(url_for("home"))


# -----------------------------------------
# STEP 16: Start Flask application
# -----------------------------------------

if __name__ == "__main__":

    debug_mode = os.getenv(
        "FLASK_DEBUG",
        "False"
    ).lower() == "true"

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=debug_mode
    )