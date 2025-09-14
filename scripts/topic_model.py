# topic_model.py
import os
import psycopg2
import pandas as pd
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer
from bertopic import BERTopic

# Load environment variables
load_dotenv()
PGHOST = os.getenv("PGHOST")
PGPORT = os.getenv("PGPORT", 5432)
PGUSER = os.getenv("PGUSER")
PGPASSWORD = os.getenv("PGPASSWORD")
PGDATABASE = os.getenv("PGDATABASE")

def get_uncategorized_comments(limit=5000):
    """
    Get clean comments that are in English, non-toxic, 
    and have not been assigned a topic yet.
    """
    conn = psycopg2.connect(host=PGHOST, port=PGPORT, user=PGUSER, password=PGPASSWORD, dbname=PGDATABASE)
    cur = conn.cursor()
    
    # This query joins clean comments and scores, then filters
    # for comments that are English, not toxic, and not yet in the comment_topics table.
    cur.execute("""
      SELECT c.comment_id, c.text_clean 
      FROM comments_clean c
      LEFT JOIN toxicity_scores t ON c.comment_id = t.comment_id
      WHERE 
        c.comment_id NOT IN (SELECT comment_id FROM comment_topics)
        AND c.text_clean IS NOT NULL AND LENGTH(c.text_clean) > 15
        AND c.lang = 'en'
        AND (t.toxicity < 0.5 OR t.toxicity IS NULL) -- Filter out toxic comments
      LIMIT %s
    """, (limit,))
    
    rows = cur.fetchall()
    cur.close()
    conn.close()
    print(f"Found {len(rows)} new, clean comments to model.")
    return rows

def write_topics_to_db(results):
    """
    Write the topic assignments back to the database.
    """
    conn = psycopg2.connect(host=PGHOST, port=PGPORT, user=PGUSER, password=PGPASSWORD, dbname=PGDATABASE)
    cur = conn.cursor()
    
    for cid, topic_id, topic_score, topic_label in results:
        cur.execute("""
          INSERT INTO comment_topics (comment_id, topic_id, topic_label, topic_score)
          VALUES (%s,%s,%s,%s)
          ON CONFLICT (comment_id) DO UPDATE SET 
            topic_id = EXCLUDED.topic_id, 
            topic_label = EXCLUDED.topic_label, 
            topic_score = EXCLUDED.topic_score, 
            topic_at = now()
        """, (cid, int(topic_id), topic_label, float(topic_score)))
        
    conn.commit()
    cur.close()
    conn.close()

if __name__ == "__main__":
    rows = get_uncategorized_comments()
    
    if not rows:
        print("No new comments to model. Exiting.")
        exit(0)

    # Separate IDs and texts
    ids, texts = zip(*rows)

    # Load the embedding model. This will download the model files on the first run.
    print("Loading SentenceTransformer model... (This may take a moment on first run)")
    embed_model = SentenceTransformer("all-MiniLM-L6-v2")
    print("Embedding model loaded.")

    # Initialize BERTopic
    topic_model = BERTopic(embedding_model=embed_model, calculate_probabilities=True, verbose=True)

    # Fit the model and transform the texts to get topics
    print("Fitting BERTopic model. This will take some time...")
    topics, probs = topic_model.fit_transform(list(texts))
    print("Model fitting complete.")

    # Prepare results for database insertion
    results = []
    for cid, t, p_vector in zip(ids, topics, probs):
        label = topic_model.get_topic(t) # Get the words for the topic ID
        
        # Format the label as a string (e.g., "1_word1_word2_word3")
        topic_label_str = f"{t}_" + "_".join([word for word, score in label[:4]]) if label else f"{t}_unknown"
        
        # Get the probability score for the assigned topic
        prob_score = float(p_vector[t]) if t != -1 else 0.0 # Probability is 0 for outlier topics (-1)

        results.append((cid, t, prob_score, topic_label_str))

    # Write all topic assignments to the database
    if results:
        write_topics_to_db(results)
        print(f"Successfully wrote {len(results)} topic assignments to the database.")
    else:
        print("No topics generated.")