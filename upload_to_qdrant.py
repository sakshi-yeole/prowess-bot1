
import os
from dotenv import load_dotenv
import chromadb

from qdrant_client import QdrantClient, models


load_dotenv()

QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

COLLECTION_NAME = "prowess"
VECTOR_SIZE = 384
BATCH_SIZE = 32


if not QDRANT_URL or not QDRANT_API_KEY:
    raise ValueError("QDRANT_URL or QDRANT_API_KEY missing in .env")


# Connect to existing local ChromaDB
print("Connecting to local ChromaDB...")

chroma_client = chromadb.PersistentClient(path="vector_db")
chroma_collection = chroma_client.get_collection(
    name=COLLECTION_NAME
)

total_documents = chroma_collection.count()

data = chroma_collection.get(
    limit=total_documents,
    include=["documents", "embeddings"]
)

documents = data["documents"]
embeddings = data["embeddings"]

if not documents or embeddings is None:
    raise ValueError("No documents or embeddings found in ChromaDB.")

if len(documents) != len(embeddings):
    raise ValueError("Documents and embeddings count mismatch.")

print("Documents found:", len(documents))
print("Embedding dimensions:", len(embeddings[0]))


# Connect to Qdrant Cloud
print("\nConnecting to Qdrant Cloud...")

qdrant = QdrantClient(
    url=QDRANT_URL,
    api_key=QDRANT_API_KEY
)

# Never overwrite an existing collection automatically
if qdrant.collection_exists(collection_name=COLLECTION_NAME):
    raise RuntimeError(
        f"Qdrant collection '{COLLECTION_NAME}' already exists. "
        "Migration stopped to prevent accidental overwrite."
    )

# Create collection
qdrant.create_collection(
    collection_name=COLLECTION_NAME,
    vectors_config=models.VectorParams(
        size=VECTOR_SIZE,
        distance=models.Distance.COSINE
    )
)

print("Qdrant collection created.")


# Upload existing embeddings in batches
for start in range(0, len(documents), BATCH_SIZE):

    end = min(start + BATCH_SIZE, len(documents))

    points = []

    for i in range(start, end):
        points.append(
            models.PointStruct(
                id=i,
                vector=embeddings[i].tolist(),
                payload={
                    "text": documents[i]
                }
            )
        )

    qdrant.upsert(
        collection_name=COLLECTION_NAME,
        points=points,
        wait=True
    )

    print(f"Uploaded {end}/{len(documents)} documents")


# Verify uploaded documents
result = qdrant.count(
    collection_name=COLLECTION_NAME,
    exact=True
)

print("\nMigration completed!")
print("ChromaDB documents:", total_documents)
print("Qdrant documents:", result.count)

if result.count != total_documents:
    raise RuntimeError("Document count verification failed.")

print("All documents successfully transferred!")
