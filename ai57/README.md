# News Headline Categorizer & Daily Brief (Streamlit)

Run locally:
    pip install -r requirements.txt
    streamlit run app.py

Optional Groq AI: set GROQ_API_KEY (env var, .streamlit/secrets.toml, or Streamlit Cloud Secrets),
then tick "Use Groq AI" in the sidebar. Without a key, built-in keyword rules are used.

Deploy on Streamlit Community Cloud: push these files to a GitHub repo, then
share.streamlit.io > New app > choose the repo, branch main, main file path: app.py.
The data is illustrative sample content, not real news.

## Environment setup
    python -m venv .venv
    .venv\Scripts\activate        (Windows)   |   source .venv/bin/activate   (Mac/Linux)
    pip install -r requirements.txt
    streamlit run app.py

Put your key in the `.env` file (GROQ_API_KEY=...). `.env` is git-ignored, so it will not
upload to GitHub. On Streamlit Cloud, add the key under App settings > Secrets instead:
    GROQ_API_KEY = "your-key"
