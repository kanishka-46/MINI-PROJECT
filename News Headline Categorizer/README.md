# News Headline Categorizer & Daily Brief (Streamlit)

Run locally:
    pip install -r requirements.txt
    streamlit run app.py

Optional Groq AI: set GROQ_API_KEY (env var, .streamlit/secrets.toml, or Streamlit Cloud Secrets),
then tick "Use Groq AI" in the sidebar. Without a key, built-in keyword rules are used.

Deploy on Streamlit Community Cloud: push these files to a GitHub repo, then
share.streamlit.io > New app > choose the repo, branch main, main file path: app.py.
The data is illustrative sample content, not real news.
