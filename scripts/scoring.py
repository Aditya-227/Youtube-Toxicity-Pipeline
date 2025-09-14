# scoring.py (Postgres)
import os, json
import psycopg2
from dotenv import load_dotenv
from detoxify import Detoxify
import requests
from time import sleep

load_dotenv()
PGHOST = os.getenv("PGHOST")
PGPORT = os.getenv("PGPORT", 5432)
PGUSER = os.getenv("PGUSER")
PGPASSWORD = os.getenv("PGPASSWORD")
PGDATABASE = os.getenv("PGDATABASE")
PERSPECTIVE_API_KEY = os.getenv("PERSPECTIVE_API_KEY")  # This is optional

PERSPECTIVE_URL = "https://commentanalyzer.googleapis.com/v1alpha1/comments:analyze"

# This loads the ML model into memory. 
# You can also use 'multilingual' or 'unbiased'
print("Loading Detoxify model... (This may take a moment on first run)")
detox = Detoxify('original')
print("Model loaded.")

def call_perspective(text):
    # returns dict of scores or None on failure
    data = {
      "comment": {"text": text},
      "languages": ["en"],
      "requestedAttributes": {
        "TOXICITY": {},
        "SEVERE_TOXICITY": {},
        "INSULT": {},
        "THREAT": {},
        "IDENTITY_ATTACK": {}
      }
    }
    params = {"key": PERSPECTIVE_API_KEY}
    resp = requests.post(PERSPECTIVE_URL, params=params, json=data, timeout=15)
    
    if resp.status_code == 200:
        respj = resp.json()
        scores = {}
        for k, v in respj.get("attributeScores", {}).items():
            scores[k.lower()] = v.get("summaryScore", {}).get("value")
        return {
            "toxicity": scores.get("toxicity"),
            "severe_toxicity": scores.get("severe_toxicity"),
            "insult": scores.get("insult"),
            "threat": scores.get("threat"),
            "identity_attack": scores.get("identity_attack")
        }
    else:
        return None

def score_comment(text):
    # This script tries Perspective API first, but only if you provided a key.
    # Since your key is empty, it will skip this and use the local 'detoxify' model.
    if PERSPECTIVE_API_KEY:
        try:
            res = call_perspective(text)
            if res:
                res['model'] = 'perspective'
                return res
        except Exception as e:
            print(f"Perspective API error: {e}")
            sleep(0.5) # Don't spam the API if it's failing

    # Fallback to the local Detoxify model
    d = detox.predict(text)
    # Detoxify returns keys: toxicity, severe_toxicity, insult, identity_attack, sexual_explicit, threat
    return {
        "toxicity": float(d.get('toxicity', 0.0)),
        "severe_toxicity": float(d.get('severe_toxicity', 0.0)),
        "insult": float(d.get('insult', 0.0)),
        "threat": float(d.get('threat', 0.0)),
        "identity_attack": float(d.get('identity_attack', 0.0)),
        "model": "detoxify-original"
    }

def run_scoring(batch_size=500):
    conn = psycopg2.connect(host=PGHOST, port=PGPORT, user=PGUSER, password=PGPASSWORD, dbname=PGDATABASE)
    cur = conn.cursor()
    
    cur.execute("""
      SELECT comment_id, text_clean FROM comments_clean
      WHERE lang = 'en' AND comment_id NOT IN (SELECT comment_id FROM toxicity_scores)
      LIMIT %s
    """, (batch_size,))
    
    rows = cur.fetchall()
    print(f"Found {len(rows)} unscored English comments.")
    
    scored_count = 0
    for cid, text in rows:
        if not text or len(text.strip()) < 10: # Skip very short/empty text
            continue
            
        # Truncate text to what the model can handle (common practice)
        scores = score_comment(text[:512]) 
        
        cur.execute("""
          INSERT INTO toxicity_scores (comment_id, toxicity, severe_toxicity, insult, threat, identity_attack, model_name)
          VALUES (%s,%s,%s,%s,%s,%s,%s)
          ON CONFLICT (comment_id) DO NOTHING;
        """, (
            cid,
            scores.get('toxicity'),
            scores.get('severe_toxicity'),
            scores.get('insult'),
            scores.get('threat'),
            scores.get('identity_attack'),
            scores.get('model')
        ))
        scored_count += 1

    conn.commit()
    cur.close()
    conn.close()
    print(f"Successfully scored and inserted {scored_count} comments.")

if __name__ == "__main__":
    run_scoring()