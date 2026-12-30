"""AI-based service recommendation engine using TF-IDF + Cosine Similarity.

How it works (in 3 simple steps):
1. TF-IDF (Term Frequency-Inverse Document Frequency) converts the user's
   requirement and every service listing into numerical vectors based on
   how important each word (and 2-word phrase) is.
2. Cosine Similarity compares the angle between the user's query vector
   and each service vector (range: 0.0 to 1.0).
3. Services with similarity > 0 are ranked from highest to lowest.

Note: Cosine similarity is a text-ranking score, NOT a probability or
accuracy percentage (a score of 0.65 does NOT mean "65% accurate").
"""

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def _build_service_text(service):
    """Combine a service's key text fields into one searchable document.

    Repeating service_name once gives title matches slightly more weight
    than words that only appear deep in the description.
    """
    name = service.get("service_name", "")
    category = service.get("category", "")
    description = service.get("description", "")
    area = service.get("area", "")
    return f"{name} {name} {category} {description} {area}".strip()


def recommend_services(query, services, top_k=5):
    """Return up to `top_k` services ranked by TF-IDF cosine similarity.

    Input:
        query (str): Natural-language user requirement.
        services (list[dict]): Active service dictionaries from db.get_active_services().
        top_k (int): Maximum number of matching services to return.

    Output:
        list[dict]: Copies of matching service dicts, each with:
            - "score": float rounded to 2 decimal places (0.00 to 1.00)
    """
    cleaned_query = (query or "").strip()
    if not cleaned_query or not services or top_k <= 0:
        return []

    documents = [_build_service_text(service) for service in services]

    # stop_words="english" ignores common filler words like "the", "is", "to", "for".
    # ngram_range=(1, 2) lets the model match single words AND 2-word phrases
    # such as "computer tutor" or "home repair".
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))

    try:
        # Fit on all service documents + user query together so they share one vocabulary.
        tfidf_matrix = vectorizer.fit_transform(documents + [cleaned_query])
    except ValueError:
        # Raised if text contains only stopwords/punctuation (empty vocabulary).
        return []

    service_vectors = tfidf_matrix[:-1]
    query_vector = tfidf_matrix[-1]

    # Compute cosine similarity between the query and every service vector.
    scores = cosine_similarity(query_vector, service_vectors).flatten()

    ranked = []
    for service, score in zip(services, scores):
        score_value = float(score)
        if score_value <= 0.0:
            continue
        item = dict(service)
        item["score"] = round(score_value, 2)
        ranked.append(item)

    ranked.sort(key=lambda item: (-item["score"], item["service_name"]))
    return ranked[:top_k]
