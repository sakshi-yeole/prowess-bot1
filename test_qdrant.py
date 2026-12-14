
import os
from dotenv import load_dotenv
from qdrant_client import QdrantClient, models

load_dotenv()

client = QdrantClient(
    url=os.getenv("QDRANT_URL"),
    api_key=os.getenv("QDRANT_API_KEY"),
    cloud_inference=True,
    timeout=60
)

results = client.query_points(
    collection_name="prowess",
    query=models.Document(
        text="WHO CAN JOIN PROWESS TRAINING PROGRAMS?",
        model="sentence-transformers/all-MiniLM-L6-v2"
    ),
    limit=3,
    with_payload=True
)

print("\nCloud Inference Search Results:\n")

for i, point in enumerate(results.points, start=1):
    print(f"\nResult {i}")
    print("Score:", point.score)
    print("Text:", point.payload.get("text", "")[:300])

print("\nCloud inference test completed!")
