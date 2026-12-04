# AntiAgenda


##  Setup

### 1. Provide the following environment varibales through `.env`
```
SUPABASE_DB_URL=######

# Reddit Credentials for Masterlist and Respect Thread Scraper
REDDIT_USERNAME=sample.reddit.account@gmail.com
REDDIT_PASSWORD=@password123

GEMINI_API_KEY=######
SERP_API_KEY=######
```

### 2. Run the program 

- If using `uv` toolkit 
```
uv run streamlit run src/final_proj_chatbot/__init__.py 
```

- If already has the streamlit bin downloaded
```
streamlit run src/final_proj_chatbot/__init__.py 
```

### 3. Open the LocalHosted app
open the app through the browser
```
http://localhost:8501
```