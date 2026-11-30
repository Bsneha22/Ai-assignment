
from flask import Flask, render_template, request
import fitz
import re
from difflib import get_close_matches

app = Flask(__name__, static_folder="templates/static")
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

knowledge_base = []
document_name = ""

STOP_WORDS = {
    "what", "is", "are", "the", "a", "an", "of", "in",
    "to", "and", "how", "why", "does", "do", "can",
    "explain", "tell", "me", "about", "for", "with",
    "which", "who", "where", "when", "define",
    "describe", "give", "write", "discuss"
}


# 1. Extract text from PDF or TXT
def extract_text(file):
    filename = file.filename.lower()

    if filename.endswith(".pdf"):
        pdf = fitz.open(stream=file.read(), filetype="pdf")
        pages = [page.get_text("text") for page in pdf]
        pdf.close()
        text = "\n".join(pages)

    elif filename.endswith(".txt"):
        text = file.read().decode("utf-8-sig", errors="ignore")

    else:
        return ""

    # Join words split by a hyphen at a line ending
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)

    return text


# 2. Construct the Knowledge Base

def create_knowledge_base(text):
    # Split by sentence endings and line breaks
    parts = re.split(r'(?<=[.!?])\s+|\n+', text)

    facts = []

    for part in parts:
        fact = " ".join(part.split())

        if len(fact) > 10:
            facts.append(fact)
    print("TOTAL FACTS:", len(facts))

    return facts



# 3. Extract keywords from a question or fact
def get_keywords(text):
    words = re.findall(r"\b[a-z0-9]+\b", text.lower())
    return [word for word in words if word not in STOP_WORDS]


# 4. Match words, including small spelling mistakes
def word_matches(question_word, fact_words):
    if question_word in fact_words:
        return True

    # Fuzzy matching for words with at least 5 characters
    if len(question_word) >= 5:
        close_words = get_close_matches(
            question_word,
            fact_words,
            n=1,
            cutoff=0.82
        )

        if close_words:
            return True

    return False


# 5. Generate an answer from the Knowledge Base

def generate_answer(question):

    print("\n--- DEBUG TEST ---")
    print("QUESTION:", question)
    print("KNOWLEDGE BASE COUNT:", len(knowledge_base))

    for i, fact in enumerate(knowledge_base):
        print(i, ":", fact)

    question_words = set(get_keywords(question))

    if not question_words:
        return "Please enter a meaningful question."

    question_lower = question.lower()
    scored_facts = []

    for index, fact in enumerate(knowledge_base):
        fact_words = set(get_keywords(fact))

        if not fact_words:
            continue

        matched_words = question_words.intersection(fact_words)
        score = len(matched_words) / len(question_words)

        if score >= 0.25:
            scored_facts.append((score, index, fact))

    if not scored_facts:
        return "Answer not found in document."

    scored_facts.sort(key=lambda item: item[0], reverse=True)

    return scored_facts[0][2]


# 6. Display homepage
@app.route("/")
def home():
    return render_template(
        "index.html",
        document_name=document_name,
        fact_count=len(knowledge_base)
    )


# 7. Upload document
@app.route("/upload", methods=["POST"])
def upload():
    global knowledge_base, document_name

    file = request.files.get("document")

    if not file or not file.filename:
        return render_template(
            "index.html",
            message="Please select a document."
        )

    try:
        text = extract_text(file)

        if not text.strip():
            return render_template(
                "index.html",
                message="No readable text found in the document."
            )

        new_knowledge_base = create_knowledge_base(text)
        

        if not new_knowledge_base:
            return render_template(
                "index.html",
                message="Could not create facts from this document."
            )

        knowledge_base = new_knowledge_base
        print("Total facts:", len(knowledge_base))
        print("Extracted facts:", knowledge_base)
        
        document_name = file.filename

        return render_template(
            "index.html",
            message="Document uploaded successfully!",
            document_name=document_name,
            fact_count=len(knowledge_base)
        )

    except Exception as error:
        print("Upload error:", error)

        return render_template(
            "index.html",
            message="Error processing document."
        )


# 8. Ask a question
@app.route("/ask", methods=["POST"])
def ask():
    question = request.form.get("question", "").strip()

    if not knowledge_base:
        answer = "Please upload a document first."

    elif not question:
        answer = "Please enter a question."

    else:
        answer = generate_answer(question)
        print("QUESTION:", question)
        print("NUMBER OF FACTS:", len(knowledge_base))
        print("ANSWER:", answer)

    return render_template(
        "index.html",
        answer=answer,
        question=question,
        document_name=document_name,
        fact_count=len(knowledge_base)
    )


# 9. Run the application
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
